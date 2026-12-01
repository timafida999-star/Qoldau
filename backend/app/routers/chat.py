import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Query as SAQuery, Session, selectinload

from app.auth.dependencies import get_current_user
from app.auth.security import decode_access_token
from app.database.session import SessionLocal, get_db
from app.models.chat import Chat, ChatMessage
from app.models.listing import Listing
from app.models.notification import Notification, NotificationType
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.chat import ChatMessageOut, ChatOut, ChatSummaryOut
from app.schemas.notification import UnreadCount
from app.schemas.user import UserPublic
from app.utils.contacts import counterpart_phone
from app.utils.notifications import notify_new_message
from app.websocket.limits import MAX_MESSAGE_CHARS, message_limiter
from app.websocket.manager import manager

router = APIRouter(prefix="/chats", tags=["chat"])

WS_CLOSE_UNAUTHORIZED = 4401
WS_CLOSE_FORBIDDEN = 4403
WS_CLOSE_NOT_FOUND = 4404


def get_chat_or_404(chat_id: uuid.UUID, db: Session) -> Chat:
    chat = db.query(Chat).filter(Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found")
    return chat


def get_participant_ids(chat: Chat) -> tuple[uuid.UUID, uuid.UUID]:
    return chat.reservation.listing.owner_id, chat.reservation.requester_id


def ensure_participant(chat: Chat, user_id: uuid.UUID) -> None:
    owner_id, requester_id = get_participant_ids(chat)
    if user_id not in (owner_id, requester_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant of this chat")


def get_other_participant(chat: Chat, viewer_id: uuid.UUID) -> User:
    owner = chat.reservation.listing.owner
    requester = chat.reservation.requester
    return requester if viewer_id == owner.id else owner


def chat_link(chat_id: uuid.UUID) -> str:
    return f"/chats/{chat_id}"


def user_chats(db: Session, user_id: uuid.UUID) -> SAQuery:
    return (
        db.query(Chat)
        .join(Chat.reservation)
        .join(Reservation.listing)
        .filter(or_(Listing.owner_id == user_id, Reservation.requester_id == user_id))
    )


def unread_counts(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """Messages from the other side newer than the user's read marker, per chat."""
    is_owner = Listing.owner_id == user_id
    last_read = case((is_owner, Chat.owner_last_read_at), else_=Chat.requester_last_read_at)
    rows = (
        db.query(ChatMessage.chat_id, func.count(ChatMessage.id))
        .join(Chat, Chat.id == ChatMessage.chat_id)
        .join(Reservation, Reservation.id == Chat.reservation_id)
        .join(Listing, Listing.id == Reservation.listing_id)
        .filter(
            or_(is_owner, Reservation.requester_id == user_id),
            ChatMessage.sender_id != user_id,
            or_(last_read.is_(None), ChatMessage.created_at > last_read),
        )
        .group_by(ChatMessage.chat_id)
        .all()
    )
    return {chat_id: count for chat_id, count in rows}


def mark_read_up_to_latest(db: Session, chat: Chat, user_id: uuid.UUID) -> None:
    latest = db.query(func.max(ChatMessage.created_at)).filter(ChatMessage.chat_id == chat.id).scalar()
    if latest is None:
        return
    column = "owner_last_read_at" if user_id == chat.reservation.listing.owner_id else "requester_last_read_at"
    current = getattr(chat, column)
    if current is None or latest > current:
        setattr(chat, column, latest)


def listing_preview_url(listing: Listing) -> str | None:
    if not listing.images:
        return None
    first = listing.images[0]
    return first.thumb_url or first.image_url


@router.get("", response_model=List[ChatSummaryOut])
def list_chats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    listing_path = selectinload(Chat.reservation).selectinload(Reservation.listing)
    chats = (
        user_chats(db, current_user.id)
        .options(
            listing_path.selectinload(Listing.images),
            listing_path.selectinload(Listing.owner),
            selectinload(Chat.reservation).selectinload(Reservation.requester),
        )
        .all()
    )

    last_messages: dict[uuid.UUID, ChatMessage] = {}
    if chats:
        rows = (
            db.query(ChatMessage)
            .filter(ChatMessage.chat_id.in_([chat.id for chat in chats]))
            .distinct(ChatMessage.chat_id)
            .order_by(ChatMessage.chat_id, ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .all()
        )
        last_messages = {message.chat_id: message for message in rows}

    unread = unread_counts(db, current_user.id)

    summaries = []
    for chat in chats:
        listing = chat.reservation.listing
        last_message = last_messages.get(chat.id)
        summaries.append(
            ChatSummaryOut(
                id=chat.id,
                listing_id=listing.id,
                listing_title=listing.title,
                listing_image_url=listing_preview_url(listing),
                other_participant=UserPublic.model_validate(get_other_participant(chat, current_user.id)),
                last_message=ChatMessageOut.model_validate(last_message) if last_message else None,
                unread_count=unread.get(chat.id, 0),
                has_unread=unread.get(chat.id, 0) > 0,
                created_at=chat.created_at,
            )
        )

    summaries.sort(
        key=lambda summary: summary.last_message.created_at if summary.last_message else summary.created_at,
        reverse=True,
    )
    return summaries


@router.get("/unread-count", response_model=UnreadCount)
def unread_chats_count(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UnreadCount(count=len(unread_counts(db, current_user.id)))


@router.post("/{chat_id}/read", response_model=UnreadCount)
def mark_chat_read(chat_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chat = get_chat_or_404(chat_id, db)
    ensure_participant(chat, current_user.id)

    mark_read_up_to_latest(db, chat, current_user.id)
    # The bell's "new message" entry for this chat is read now too.
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.type == NotificationType.MESSAGE_RECEIVED,
        Notification.link == chat_link(chat.id),
        Notification.is_read.is_(False),
    ).update({Notification.is_read: True}, synchronize_session=False)
    db.commit()
    return UnreadCount(count=len(unread_counts(db, current_user.id)))


@router.get("/{chat_id}", response_model=ChatOut)
def get_chat(chat_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chat = get_chat_or_404(chat_id, db)
    ensure_participant(chat, current_user.id)

    return ChatOut(
        id=chat.id,
        reservation_id=chat.reservation_id,
        listing_title=chat.reservation.listing.title,
        other_participant=UserPublic.model_validate(get_other_participant(chat, current_user.id)),
        other_participant_phone=counterpart_phone(chat.reservation, current_user.id),
        created_at=chat.created_at,
    )


@router.get("/{chat_id}/messages", response_model=List[ChatMessageOut])
def get_messages(chat_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    chat = get_chat_or_404(chat_id, db)
    ensure_participant(chat, current_user.id)
    return chat.messages


ws_router = APIRouter(tags=["chat"])


async def reject_websocket(websocket: WebSocket, code: int) -> None:
    # Closing before accept() turns into a bare HTTP 403 on the handshake, and
    # the browser then only sees close code 1006. Accept first so the client
    # receives the application close code.
    await websocket.accept()
    await websocket.close(code=code)


@ws_router.websocket("/ws/chats/{chat_id}")
async def chat_websocket(websocket: WebSocket, chat_id: uuid.UUID, token: str = Query(...)):
    db = SessionLocal()
    try:
        raw_user_id = decode_access_token(token)
        user = None
        if raw_user_id:
            try:
                user = db.query(User).filter(User.id == uuid.UUID(raw_user_id)).first()
            except ValueError:
                user = None
        if not user:
            await reject_websocket(websocket, WS_CLOSE_UNAUTHORIZED)
            return

        chat = db.query(Chat).filter(Chat.id == chat_id).first()
        if not chat:
            await reject_websocket(websocket, WS_CLOSE_NOT_FOUND)
            return

        owner_id, requester_id = get_participant_ids(chat)
        if user.id not in (owner_id, requester_id):
            await reject_websocket(websocket, WS_CLOSE_FORBIDDEN)
            return

        await manager.connect(chat_id, websocket)
        try:
            while True:
                try:
                    data = await websocket.receive_json()
                except (ValueError, KeyError):
                    continue

                if not isinstance(data, dict):
                    continue

                content = (data.get("content") or "").strip()
                if not content or len(content) > MAX_MESSAGE_CHARS:
                    continue
                if not message_limiter.allow(user.id):
                    continue

                message = ChatMessage(chat_id=chat_id, sender_id=user.id, content=content)
                db.add(message)

                recipient_id = requester_id if user.id == owner_id else owner_id
                notify_new_message(
                    db,
                    user_id=recipient_id,
                    actor_name=user.full_name,
                    entity_title=chat.reservation.listing.title,
                    link=chat_link(chat_id),
                )

                db.commit()
                db.refresh(message)

                await manager.broadcast(
                    chat_id,
                    {
                        "id": str(message.id),
                        "chat_id": str(message.chat_id),
                        "sender_id": str(message.sender_id),
                        "content": message.content,
                        "created_at": message.created_at.isoformat(),
                    },
                )
        except WebSocketDisconnect:
            pass
        finally:
            manager.disconnect(chat_id, websocket)
    finally:
        db.close()

"""The chat inbox: listing a user's chats, unread state and marking a chat read.

Each participant has a read marker on the chat; messages from the other side
that are newer than it are unread. The helpers below also create the "new
message" notification, as the WebSocket handler does, so the bell side effects
can be checked too.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.chat import Chat, ChatMessage
from app.models.listing import ListingImage
from app.models.notification import Notification, NotificationType
from app.routers import chat as chat_router
from app.utils.notifications import notify_new_message

BASE_TIME = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def open_chat(client, make_user, make_listing):
    def _open_chat(owner=None, requester=None, title="Wooden chair"):
        owner = owner or make_user(full_name="Owner")
        requester = requester or make_user(full_name="Requester")
        listing = make_listing(owner, title=title)
        reservation = client.post(
            f"/listings/{listing['id']}/reservations", headers=requester["headers"]
        ).json()
        accepted = client.patch(
            f"/reservations/{reservation['id']}",
            headers=owner["headers"],
            json={"action": "accept"},
        ).json()
        return {"owner": owner, "requester": requester, "listing": listing, "chat_id": accepted["chat_id"]}

    return _open_chat


def send(db, room, sender, content, minutes=0):
    recipient = "requester" if sender == "owner" else "owner"
    chat_id = uuid.UUID(room["chat_id"])
    db.add(
        ChatMessage(
            chat_id=chat_id,
            sender_id=uuid.UUID(room[sender]["id"]),
            content=content,
            created_at=BASE_TIME + timedelta(minutes=minutes),
        )
    )
    notify_new_message(
        db,
        user_id=uuid.UUID(room[recipient]["id"]),
        actor_name=sender,
        entity_title=room["listing"]["title"],
        link=chat_router.chat_link(chat_id),
    )
    db.flush()


def inbox(client, user):
    resp = client.get("/chats", headers=user["headers"])
    assert resp.status_code == 200, resp.text
    return resp.json()


def unread_count(client, user):
    resp = client.get("/chats/unread-count", headers=user["headers"])
    assert resp.status_code == 200, resp.text
    return resp.json()["count"]


def test_endpoints_require_login(client, open_chat):
    room = open_chat()
    assert client.get("/chats").status_code == 401
    assert client.get("/chats/unread-count").status_code == 401
    assert client.post(f"/chats/{room['chat_id']}/read").status_code == 401


def test_inbox_is_empty_without_chats(client, make_user):
    user = make_user()
    assert inbox(client, user) == []
    assert unread_count(client, user) == 0


def test_both_participants_see_the_chat_with_each_other(client, open_chat):
    room = open_chat(title="Desk lamp")

    owner_view = inbox(client, room["owner"])
    requester_view = inbox(client, room["requester"])

    assert [c["id"] for c in owner_view] == [room["chat_id"]]
    assert [c["id"] for c in requester_view] == [room["chat_id"]]
    assert owner_view[0]["other_participant"]["id"] == room["requester"]["id"]
    assert requester_view[0]["other_participant"]["id"] == room["owner"]["id"]
    assert owner_view[0]["listing_title"] == "Desk lamp"
    assert owner_view[0]["listing_id"] == room["listing"]["id"]
    assert owner_view[0]["last_message"] is None
    assert owner_view[0]["has_unread"] is False


def test_inbox_does_not_expose_the_meeting_point(client, open_chat):
    room = open_chat()
    chat = inbox(client, room["requester"])[0]
    assert "latitude" not in chat and "longitude" not in chat


def test_outsiders_do_not_see_the_chat(client, open_chat, make_user):
    room = open_chat()
    outsider = make_user()

    assert inbox(client, outsider) == []
    assert client.post(f"/chats/{room['chat_id']}/read", headers=outsider["headers"]).status_code == 403


def test_marking_an_unknown_chat_read_is_404(client, make_user):
    user = make_user()
    assert client.post(f"/chats/{uuid.uuid4()}/read", headers=user["headers"]).status_code == 404


def test_new_message_is_unread_for_the_recipient_only(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "Is it still available?")

    owner_chat = inbox(client, room["owner"])[0]
    requester_chat = inbox(client, room["requester"])[0]

    assert owner_chat["has_unread"] is True
    assert owner_chat["last_message"]["content"] == "Is it still available?"
    assert owner_chat["last_message"]["sender_id"] == room["requester"]["id"]
    assert owner_chat["unread_count"] == 1
    assert requester_chat["has_unread"] is False
    assert requester_chat["unread_count"] == 0
    assert unread_count(client, room["owner"]) == 1
    assert unread_count(client, room["requester"]) == 0


def test_last_message_is_the_latest_one(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "first", minutes=1)
    send(db, room, "owner", "second", minutes=2)
    send(db, room, "requester", "third", minutes=3)

    assert inbox(client, room["owner"])[0]["last_message"]["content"] == "third"


def test_a_burst_of_messages_counts_as_one_unread_chat(client, db, open_chat):
    room = open_chat()
    for minute in range(3):
        send(db, room, "requester", f"message {minute}", minutes=minute)

    assert inbox(client, room["owner"])[0]["unread_count"] == 3
    assert unread_count(client, room["owner"]) == 1


def test_chats_are_ordered_by_latest_activity(client, db, open_chat, make_user):
    owner = make_user(full_name="Owner")
    quiet = open_chat(owner=owner, title="Quiet")
    busy = open_chat(owner=owner, title="Busy")
    send(db, quiet, "requester", "old", minutes=1)
    send(db, busy, "requester", "new", minutes=5)

    assert [c["listing_title"] for c in inbox(client, owner)] == ["Busy", "Quiet"]

    send(db, quiet, "requester", "newer", minutes=10)
    assert [c["listing_title"] for c in inbox(client, owner)] == ["Quiet", "Busy"]


def test_mark_read_clears_only_that_chat(client, db, open_chat, make_user):
    owner = make_user(full_name="Owner")
    first = open_chat(owner=owner, title="First")
    second = open_chat(owner=owner, title="Second")
    send(db, first, "requester", "hi", minutes=1)
    send(db, second, "requester", "hello", minutes=2)
    assert unread_count(client, owner) == 2

    resp = client.post(f"/chats/{first['chat_id']}/read", headers=owner["headers"])

    assert resp.status_code == 200
    assert resp.json() == {"count": 1}
    unread_by_title = {c["listing_title"]: c["has_unread"] for c in inbox(client, owner)}
    assert unread_by_title == {"First": False, "Second": True}


def test_mark_read_also_clears_the_bell(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "hi")
    bell_before = client.get("/notifications/unread-count", headers=room["owner"]["headers"]).json()["count"]

    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])

    bell_after = client.get("/notifications/unread-count", headers=room["owner"]["headers"]).json()["count"]
    assert bell_after == bell_before - 1


def test_mark_read_leaves_other_notifications_alone(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "hi")
    other_unread = (
        db.query(Notification)
        .filter(
            Notification.user_id == uuid.UUID(room["owner"]["id"]),
            Notification.type != NotificationType.MESSAGE_RECEIVED,
            Notification.is_read.is_(False),
        )
        .count()
    )

    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])

    still_unread = (
        db.query(Notification)
        .filter(
            Notification.user_id == uuid.UUID(room["owner"]["id"]),
            Notification.is_read.is_(False),
        )
        .count()
    )
    assert still_unread == other_unread


def test_mark_read_is_idempotent(client, open_chat):
    room = open_chat()
    for _ in range(2):
        resp = client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])
        assert resp.status_code == 200
        assert resp.json() == {"count": 0}


def test_clearing_the_bell_does_not_mark_chats_read(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "hi")

    client.post("/notifications/read-all", headers=room["owner"]["headers"])

    assert unread_count(client, room["owner"]) == 1
    assert inbox(client, room["owner"])[0]["has_unread"] is True


def test_messages_after_reading_are_unread_again(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "first", minutes=1)
    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])
    assert unread_count(client, room["owner"]) == 0

    send(db, room, "requester", "second", minutes=2)

    assert inbox(client, room["owner"])[0]["unread_count"] == 1


def test_own_messages_are_never_unread(client, db, open_chat):
    room = open_chat()
    send(db, room, "owner", "one", minutes=1)
    send(db, room, "owner", "two", minutes=2)

    assert unread_count(client, room["owner"]) == 0
    assert inbox(client, room["requester"])[0]["unread_count"] == 2


def test_read_markers_are_per_participant(client, db, open_chat):
    room = open_chat()
    send(db, room, "owner", "from owner", minutes=1)
    send(db, room, "requester", "from requester", minutes=2)

    client.post(f"/chats/{room['chat_id']}/read", headers=room["requester"]["headers"])

    assert unread_count(client, room["requester"]) == 0
    assert unread_count(client, room["owner"]) == 1


def test_read_marker_never_moves_back(client, db, open_chat):
    room = open_chat()
    send(db, room, "requester", "late", minutes=10)
    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])
    db.add(
        ChatMessage(
            chat_id=uuid.UUID(room["chat_id"]),
            sender_id=uuid.UUID(room["owner"]["id"]),
            content="backdated",
            created_at=BASE_TIME,
        )
    )
    db.flush()

    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])

    chat = db.get(Chat, uuid.UUID(room["chat_id"]))
    db.refresh(chat)
    assert chat.owner_last_read_at == BASE_TIME + timedelta(minutes=10)


@pytest.fixture
def ws_session(db, monkeypatch):
    class _NoCloseSession:
        def __getattr__(self, name):
            return getattr(db, name)

        def close(self):
            pass

    monkeypatch.setattr(chat_router, "SessionLocal", _NoCloseSession)
    return db


def test_websocket_message_is_unread_until_the_chat_is_read(client, open_chat, ws_session):
    room = open_chat()
    url = f"/ws/chats/{room['chat_id']}?token={room['requester']['token']}"
    with client.websocket_connect(url) as ws:
        ws.send_json({"content": "hello over the socket"})
        ws.receive_json()

    owner_chat = inbox(client, room["owner"])[0]
    assert owner_chat["unread_count"] == 1
    assert owner_chat["last_message"]["content"] == "hello over the socket"

    client.post(f"/chats/{room['chat_id']}/read", headers=room["owner"]["headers"])
    assert unread_count(client, room["owner"]) == 0


def test_listing_preview_prefers_the_thumbnail(client, db, open_chat):
    room = open_chat()
    assert inbox(client, room["owner"])[0]["listing_image_url"] is None

    listing_id = uuid.UUID(room["listing"]["id"])
    db.add(ListingImage(listing_id=listing_id, image_url="/uploads/full.jpg", thumb_url="/uploads/thumb.jpg", position=0))
    db.flush()
    db.expire_all()

    assert inbox(client, room["owner"])[0]["listing_image_url"] == "/uploads/thumb.jpg"


def test_route_order_keeps_unread_count_reachable(client, make_user):
    user = make_user()
    resp = client.get("/chats/unread-count", headers=user["headers"])
    assert resp.status_code == 200
    assert resp.json() == {"count": 0}

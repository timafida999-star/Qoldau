import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.exchange import ExchangeStatus


class ExchangeVerifyRequest(BaseModel):
    qr_uuid: uuid.UUID


class ExchangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reservation_id: uuid.UUID
    status: ExchangeStatus
    completed_at: Optional[datetime] = None
    created_at: datetime
    listing_id: uuid.UUID
    listing_title: str
    owner_id: uuid.UUID
    requester_id: uuid.UUID
    role: Optional[str] = None
    # The confirmation code as text, so the owner can read it out loud when the
    # recipient's camera fails. Only ever populated for the owner: giving it to
    # the recipient would let them complete the exchange without meeting.
    qr_code: Optional[str] = None
    # Shared only while the reservation is accepted; see utils/contacts.py.
    other_participant_phone: Optional[str] = None

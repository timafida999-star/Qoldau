import uuid
from typing import Optional

from app.models.reservation import Reservation, ReservationStatus


def counterpart_phone(reservation: Reservation, viewer_id: uuid.UUID) -> Optional[str]:
    """The other side's phone, shared only while the reservation is accepted."""
    if reservation.status != ReservationStatus.ACCEPTED:
        return None

    owner = reservation.listing.owner
    requester = reservation.requester
    if viewer_id == owner.id:
        other = requester
    elif viewer_id == requester.id:
        other = owner
    else:
        return None

    phone = (other.phone or "").strip()
    return phone or None

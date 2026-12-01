"""chats.owner_last_read_at, chats.requester_last_read_at

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01

"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

MARK_ALL_READ = """
    UPDATE chats AS c
    SET owner_last_read_at = latest.created_at,
        requester_last_read_at = latest.created_at
    FROM (SELECT chat_id, max(created_at) AS created_at FROM chat_messages GROUP BY chat_id) AS latest
    WHERE latest.chat_id = c.id
"""

KEEP_UNREAD = """
    UPDATE chats AS c
    SET {column} = (
        SELECT max(m.created_at) FROM chat_messages AS m
        WHERE m.chat_id = c.id AND m.sender_id = {participant}
    )
    FROM reservations AS r
    JOIN listings AS l ON l.id = r.listing_id
    WHERE r.id = c.reservation_id
      AND EXISTS (
        SELECT 1 FROM notifications AS n
        WHERE n.user_id = {participant}
          AND n.type = 'message_received'
          AND NOT n.is_read
          AND n.link = '/chats/' || c.id::text
      )
"""


def upgrade() -> None:
    op.add_column("chats", sa.Column("owner_last_read_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("chats", sa.Column("requester_last_read_at", sa.DateTime(timezone=True), nullable=True))
    # Existing conversations count as read, except where the participant still
    # has an unread "new message" notification: there, everything after their
    # own last message stays unread.
    op.execute(MARK_ALL_READ)
    op.execute(KEEP_UNREAD.format(column="owner_last_read_at", participant="l.owner_id"))
    op.execute(KEEP_UNREAD.format(column="requester_last_read_at", participant="r.requester_id"))


def downgrade() -> None:
    op.drop_column("chats", "requester_last_read_at")
    op.drop_column("chats", "owner_last_read_at")

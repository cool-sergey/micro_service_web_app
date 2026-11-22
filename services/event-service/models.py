import uuid
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, PrimaryKeyConstraint, Index, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base
import enum

class EventStatus(str, enum.Enum):
    DRAFT = 'DRAFT'
    ACTIVE = 'ACTIVE'
    CLOSED = 'CLOSED'

class Event(Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    created_by_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    min_present_cost: Mapped[int] = mapped_column(Integer, nullable=True)
    max_present_cost: Mapped[int] = mapped_column(Integer,nullable=True)

    status: Mapped[EventStatus] = mapped_column(
        Enum(EventStatus, name="event_status_enum"),
        default=EventStatus.DRAFT,
        server_default=EventStatus.DRAFT.value,
        nullable=False,
    )
    participants: Mapped[list["EventParticipant"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class EventParticipant(Base):
    __tablename__ = "event_participant"

    __table_args__ = (
        PrimaryKeyConstraint("event_id", "participant_id", name="pk_event_members"),
        Index("ix_event_participant_participant_id", "participant_id"),
    )

    event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
    )

    participant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    
    current_wishlist_id: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)

    santa_to_user: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    event: Mapped["Event"] = relationship(back_populates="participants")

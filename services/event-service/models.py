import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, PrimaryKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base

class Event(Base):
    __tablename__ = "events"
    
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    event_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    members: Mapped[list["EventMember"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan"
    )

class EventMember(Base):
    __tablename__ = "event_members"
    
    __table_args__ = (
        PrimaryKeyConstraint("event_id", "user_id", name="pk_event_members"),
    )
    
    event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False
    )
    
    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
    
    role: Mapped[str] = mapped_column(String(50), default="guest", nullable=False)
    
    event: Mapped["Event"] = relationship(back_populates="members")

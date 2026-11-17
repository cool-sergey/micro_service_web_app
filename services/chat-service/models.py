import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    String, Integer, BigInteger, DateTime, Enum, ForeignKey,
    UniqueConstraint, Index, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from database import Base


class ChatType(str, enum.Enum):
    PAIR = "pair"
    EVENT = "event"


class ChatRoom(Base):
    __tablename__ = "chat_rooms"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    event_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    type: Mapped[ChatType] = mapped_column(Enum(ChatType), nullable=False)

    user_a_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_b_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    messages: Mapped[list["Message"]] = relationship(
        back_populates="room", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("event_id", "user_a_id", "user_b_id", name="uq_pair_room"),
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    room_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_rooms.id", ondelete="CASCADE"), nullable=False
    )
    sender_id: Mapped[int] = mapped_column(Integer, nullable=False)   # только user_id!
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    room: Mapped["ChatRoom"] = relationship(back_populates="messages")

    __table_args__ = (
        Index("ix_messages_room_created", "room_id", "created_at"),
    )

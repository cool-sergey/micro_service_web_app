from datetime import datetime
from pydantic import BaseModel, Field


class PairRoomCreate(BaseModel):
    event_id: str


class MessageCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)


class MessageOut(BaseModel):
    id: int
    sender_id: int
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatRoomResponse(BaseModel):
    id: str
    event_id: str
    type: str
    user_a_id: int | None = None
    user_b_id: int | None = None

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    id: int
    sender_id: int
    body: str

    model_config = {"from_attributes": True}

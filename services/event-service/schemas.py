from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime



class EventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length = 255)
    event_date: datetime

class EventResponse(BaseModel):
    title: str    
    id: str
    event_date: datetime
    created_by_id: int

    model_config =  ConfigDict (from_attributes=True)

class ParticipantAdd(BaseModel):
    participant_id: str

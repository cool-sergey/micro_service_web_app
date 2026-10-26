from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import httpx


from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse,
)
from auth import get_current_user_data
from models import Event, EventParticipant

Base.metadata.create_all(bind=engine)
app = FastAPI(title='Event service')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

user_cache = {} # MUST BE CHANGE TO REDIS

def check_organizer(user_id: int, event: Event):
    if event.organizer_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail = 'Только организатор может выполнить это действие'
        )
@app.post(
    '/events',
    response_model=EventResponse,
    status_code=201
)
def create_event(
    event_data: EventCreate,
    user_data: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db) 
):
    event = Event(
        title = event_data.title,
        event_date = event_date.date,
        created_by_id = user_data['id']
    )
    db.add(event)
    db.flush()

    db.add(EventParticipant(
        event_id = event.id,
        participant_id = user_data['id'],
        role = 'organizer'
    ))
    db.commit()
    db.refresh(event)

    return event



# def check_event_availability(event_id: int, db:Session):
#     event = db.query(Event).filter(Event.id == event_id).first()
#     if not event:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail='Мероприятие не найдено'
#         )
#     return event



# async def get_user_from_service(
#     if user_id in user_cache:
#         return user_cache[user_id]
#     async with httpx.Async

# ):

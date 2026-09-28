from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import random
import httpx


from database import engine, Base, get_db
from schemas import (
    fdsfsdf,
)
from auth import get_current_user_id,get_current_user_role, oauth2_scheme

Base.metadata.create_all(bind=engine)
app = FastAPI(title='Event service')

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

user_cache = {} # MUST CHANGE TO REDIS

def chech_organizer(user_id: int, event: Event):
    if event.organizer_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail = 'Только организатор может выполнить это действие'
        )

def chech_event_access(event_id: int, user_id: int, db:Session):
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )
    return event
    
# async def get_user_from_service(
#     if user_id in user_cache:
#         return user_cache[user_id]
#     async with httpx.Async

# ):

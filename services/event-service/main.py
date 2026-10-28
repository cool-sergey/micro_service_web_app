from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from datetime import datetime
import httpx
from sqlalchemy.orm import Session



from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse, ParticipantAdd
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

user_cache = {} 
# MUST BE CHANGE TO REDIS
# Унифицировать все коды ошибок 
# Перейти на uuid
# сделать все async

def check_organizer(user_id: int, event: Event):
    if event.created_by_id != int(user_id):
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
        event_date = event_data.event_date,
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

@app.post(
    '/{event_id}/participants',
    status_code=201
)
def invite_participant(
    event_id: str,
    body: ParticipantAdd,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    event = db.get(Event,event_id)
    if not event:
        raise HTTPException(
            status_code=401,
            detail='Мероприятие не найдено'
        )
    check_organizer(user['id'], event)
    try:
        response =  httpx.Client().get(
            f'http://localhost:8001/users/{body.participant_id}',
            timeout=3.0
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=501,
            detail='Сервис пользователей не отвечает'
        )
    if response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail='Пользователь не найден'
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail= f'Ошибка сервиса пользователей {response.status_code}'
        )
    db.add(EventParticipant(
        event_id = event_id,
        participant_id = body.participant_id,
    ))
    db.commit()
    return {
        'ok': True
    }

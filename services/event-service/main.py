from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, NamedTuple
from datetime import datetime
import httpx
from sqlalchemy.orm import Session



from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse, ParticipantAdd,
    ResponseEventWithParticipants, 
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
class Invitation(NamedTuple):
    participant_id: str
    event_id: str
    title: str
    event_date: datetime

user_invitation_cache : set[Invitation] = set()
# MUST BE CHANGE TO REDIS
# Унифицировать все коды ошибок 
# Перейти на uuid
# сделать все async
# обернуть запрос в клиент
# все адреса через env
# перенести бд на postgre

@app.get('/')
async def hello():
    return {
        'new_web_app': 'Secret_santa',
        'current service':'Event_service',
        'to see other endpoints': 'add /docs'        
}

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
    try: # проверяет сущестует ли пользователь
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
    user_invitation_cache.add(
        Invitation(
            participant_id = body.participant_id,
            event_id = event_id,
            title = event.title,
            event_date = event.event_date
        )
    )

    return {
        'ok': True,
        'title': event.title,
        'event_id': event_id,
        'participant_id': body.participant_id
    }

@app.get(
    '/me/invitations',
)
def my_invitations(
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):
    # rows = (db.query(Event, EventParticipant).join(
    #     EventParticipant, EventParticipant.event_id == Event.id
    # ).filter(
    #     EventParticipant.participant_id == user['id']
    # ).order_by(Event.event_date).all())

    return [
        {
            'title': inv.title,
            'event_id': inv.event_id,
            'event_date': inv.event_date,
        }
        for inv in user_invitation_cache if inv.participant_id == user['id']
    ]

@app.post(
    '/{event_id}/accept'
)
def accept_ivitation(
    event_id: str,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    inv = next( ## перенсти в отдельную функцию 
    (i for i in user_invitation_cache
     if i.event_id == event_id and i.participant_id == user['id']),
    None
    )
    if inv is None:
        raise HTTPException(
            status_code=404,
            detail='Приглашение не найдено'
        )
    try:
        response =  httpx.Client().get(
            f'http://localhost:8002/wishlist/primary/{user['id']}',
            timeout=3.0
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=501,
            detail='Сервис пользователей не отвечает'
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail= f'Ошибка сервиса пользователей {response.status_code}'
        )
        
    db.add(EventParticipant(
        event_id = inv.event_id,
        participant_id = inv.participant_id,
        current_wishlist_id = response.json()
    ))
    db.commit()
    user_invitation_cache.discard(inv)

    return {
        'event': inv.event_id,
        'status': "accept"
    }

@app.get(
    '/events/{event_id}/participants',
    response_model=ResponseEventWithParticipants,
)
def get_event_participants(
    event_id: str,
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):
    event = (
        db.query(Event)
        .options(selectinload(Event.participants))
        .filter(Event.id == event_id)
        .first()
    )
    if not event or event.created_by_id != user['id']:
        raise HTTPException(
            status_code=403,
            detail='Мероприятие не найдено или вы не являетсь организатором данного мероприятия'
        )
    return event
    
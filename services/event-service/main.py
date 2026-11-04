from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, NamedTuple
from datetime import datetime
# import ge
import random
from sqlalchemy.orm import Session, selectinload



from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse, ParticipantAdd,
    ResponseEventWithParticipants, 
)
from auth import get_current_user_data
from models import Event, EventParticipant
from config import USERS_SERVICE_URL, WISHLIST_SERVICE_URL
from clients.user_client import get_user, UserNotFound, UsersServiceUnavailable
from clients.wishlist_client import get_primary_wishlist, WishlistServiceUnavailable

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
# Унифицировать все коды ошибок
# се адреса через env
# обернуть запрос в клиент или вообще в отдельную функцию


# MUST BE CHANGE TO REDIS x2
# сделать все async
# перенести бд на postgre (Alembic??)
# добавить обновлящий токен
# добавить nginx
# добавить еще один микросервис
# как скрыть ендпоинты которые юзают сервисы???

def check_organizer(user_id: int, event: Event):
    if event.created_by_id != int(user_id):
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail = 'Только организатор может выполнить это действие'
        )

@app.get('/')
async def hello():
    return {
        'new_web_app': 'Secret_santa',
        'current service':'Event_service',
        'to see other endpoints': 'add /docs'
}

@app.post(
    '/events',
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_event(
    event_data: EventCreate,
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db) 
):
    event = Event(
        title = event_data.title,
        event_date = event_data.event_date,
        created_by_id = user['id']
    )
    db.add(event)
    db.flush()
    try:
        target_user_wishlist =  get_primary_wishlist(user['id'])

    except WishlistServiceUnavailable:

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )
    if target_user_wishlist.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail= f'Ошибка сервиса списков желаний {target_user_wishlist.status_code}'
        )

    db.add(EventParticipant(
        event_id = event.id,
        participant_id = user['id'],
        current_wishlist_id = target_user_wishlist.json() if target_user_wishlist else None

    ))
    db.commit()
    db.refresh(event)

    return event

@app.post(
    '/{event_id}/participants',
    status_code=status.HTTP_201_CREATED
)
async def invite_participant(
    event_id: str,
    body: ParticipantAdd,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    event = db.get(Event,event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )
    check_organizer(user['id'], event)
    
    if event.draw_made_at:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Мепроприятие уже началось'
        )
    try: # проверяет сущестует ли пользователь
        response =  get_user(body.participant_id)
    except UsersServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис пользователей не отвечает'
        )
    except UserNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пользователь не найден'
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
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
async def accept_ivitation(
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Приглашение не найдено'
        )
    try:
        response =  get_primary_wishlist(user['id'])
    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail= f'Ошибка сервиса списков желаний {response.status_code}'
        )
        
    db.add(EventParticipant(
        event_id = inv.event_id,
        participant_id = inv.participant_id,
        current_wishlist_id = response.json()['id'] if response.json() else None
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
def get_event_with_participants(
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

    if not event or event.created_by_id != int(user['id']):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено или вы не являетсь организатором данного мероприятия'
        )
    return event

@app.post(
    '/event/{event_id}/make_draw'
)
def make_event_draw(
    event_id: str,
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):
    event = db.get(Event,event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )
    check_organizer(user['id'], event)
    if event.draw_made_at is not None:
        raise HTTPException(409, "Жеребьёвка уже проведена")

    participants = (
        db.query(EventParticipant)
        .filter(EventParticipant.event_id == event_id)
        .all()
    )
    ids = [p.participant_id for p in participants]

    if len(ids) < 2:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нужно минимум 2 участника")

    shuffled = ids[:]
    random.shuffle(shuffled)
    pairs = {
        shuffled[i]: shuffled[(i + 1) % len(shuffled)]
        for i in range(len(shuffled))
    }

    by_id = {p.participant_id: p for p in participants}
    for giver_id, receiver_id in pairs.items():
        by_id[giver_id].santa_to_user = receiver_id

    event.draw_made_at = datetime.now()

    db.commit()
    return {"ok": True, "participants_count": len(ids)}

@app.get(
    '/event/{event_id}/my_santa_target',
)
async def get_my_santa_target(
    event_id: str,
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):
    ep = (
        db.query(EventParticipant).
        filter(
            EventParticipant.event_id==event_id,
            EventParticipant.participant_id==user['id']
        ).first()
    )
    if not ep:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Вы не учавствуете в данном мероприятии'
        )
    if ep.santa_to_user is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Жеребьевка еще не проведена'
        )
    try:
        target_user_data =  get_user(ep.santa_to_user)
    except UsersServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис пользователей не отвечает'
        )
    except UserNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пользователь не найден'
        )
    if target_user_data.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail= f'Ошибка сервиса пользователей {target_user_data.status_code}'
        )
    try:
        target_user_wishlist =  get_primary_wishlist(user['id'])

    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )
    if target_user_wishlist.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail= f'Ошибка сервиса списков желаний {target_user_wishlist.status_code}'
        )
    return {
        'user':target_user_data.json(),
        'wishlist':target_user_wishlist.json()
        }
    

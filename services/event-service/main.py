from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, NamedTuple
from datetime import datetime
import random
from sqlalchemy.orm import Session, selectinload



from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse, ParticipantAdd,
    ResponseEventWithParticipants, 
)
from auth import get_current_user_data
from models import Event, EventParticipant
from config import settings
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
        target_user_wishlist = await get_primary_wishlist(user['id'])

    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )

    db.add(EventParticipant(
        event_id = event.id,
        participant_id = user['id'],
        current_wishlist_id = target_user_wishlist['id']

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
        response = await get_user(body.participant_id)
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
    inv = next(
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
        response =  await get_primary_wishlist(user['id'])
    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )

        
    db.add(EventParticipant(
        event_id = inv.event_id,
        participant_id = inv.participant_id,
        current_wishlist_id = response['id']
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
        target_user_data = await  get_user(ep.santa_to_user)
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
    try:
        target_user_wishlist = await get_primary_wishlist(user['id'])

    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )
    return {
        'user':target_user_data,
        'wishlist':target_user_wishlist
        }
    

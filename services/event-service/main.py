from fastapi import FastAPI, Depends, HTTPException, status, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from typing import List, Optional, NamedTuple
from datetime import datetime
import random
from sqlalchemy.orm import Session, selectinload

from database import engine, Base, get_db
from schemas import (
    EventCreate, EventResponse, ParticipantAdd,
    ResponseEventWithParticipants, AcceptInvitationBody,

)
from auth import get_current_user_data, UserRole, requir_organizer
from models import Event, EventParticipant, EventStatus
from config import settings
import redis
import json
from clients.user_client import get_user, UserNotFound, UsersServiceUnavailable
from clients.wishlist_client import (get_primary_wishlist, WishlistServiceUnavailable,
wishlist_belongs_to, _resolve_wishlist_id)

redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    decode_responses=True,
)

Base.metadata.create_all(bind=engine)
app = FastAPI(title='Event service')
internal_router = APIRouter()
app.include_router(internal_router, prefix="/internal", include_in_schema=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


def check_organizer_event(user_id: int, event: Event):
    if event.created_by_id != int(user_id):
        raise HTTPException(
            status_code = status.HTTP_403_FORBIDDEN,
            detail = 'Только организатор мероприятяи может выполнить это действие'
        )

@app.get('/')
async def redirect_to_swagger():
    return RedirectResponse(url='/docs')

@app.post(
    '/events',
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=['organizer']

)
async def create_event(
    event_data: EventCreate,
    user: dict = Depends(requir_organizer),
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
        # print(type(user['id']))
        target_user_wishlist = await get_primary_wishlist(user['id'])

    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )

    db.add(EventParticipant(
        event_id = event.id,
        participant_id = user['id'],
        current_wishlist_id = target_user_wishlist['id'] if target_user_wishlist else None

    ))
    db.commit()
    db.refresh(event)

    return event

@app.post(
    '/{event_id}/participants',
    status_code=status.HTTP_201_CREATED,
    tags=['organizer']

)
async def invite_participant(
    event_id: str,
    body: ParticipantAdd,
    db: Session = Depends(get_db),
    user: dict = Depends(requir_organizer)
):
    event = db.get(Event,event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )

    check_organizer_event(user['id'], event)
    
    if event.status != EventStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Мероприятие уже началось или закончилось'
        )
    try: # проверяем сущестует ли пользователь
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
    data = {
        'title': event.title,
        'event_date': event.event_date.isoformat(),
        'min_present_cost': event.min_present_cost,
        'max_present_cost': event.max_present_cost
    }
    redis_client.hset(f'invite:{body.participant_id}', event_id, json.dumps(data))
    redis_client.expire(f'invite:{body.participant_id}', 30 * 24 * 3600)

    return {
        'ok': True,
        'title': event.title,
        'event_id': event_id,
        'participant_id': body.participant_id
    }

@app.get(
    '/me/invitations',
    tags=['invitations']
)
def my_invitations(
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):
    raw = redis_client.hgetall(f"invite:{user['id']}")

    return [
        {'event_id': eid, **json.loads(v)}
        for eid, v in raw.items()
    ]

@app.post(
    '/{event_id}/accept',
    tags=['invitations']
)
async def accept_ivitation(
    event_id: str,
    body: AcceptInvitationBody | None = None,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    event = db.get(Event, event_id)
    if event is None or event.status != EventStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Мероприятие не найдено или не в статусе жеребьевки'
        )

    if redis_client.hexists(f'invite:{user['id']}', event_id) != 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Приглашение не найдено'
        )
    requested = body.wishlist_id if body else None
    try:
        wishlist_id = await _resolve_wishlist_id(user['id'], requested)
    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail='Сервис вишлистов не отвечает'
        )

    existing = db.query(EventParticipant).filter_by(
        event_id=event_id, participant_id=user["id"]
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail= "Вы уже участник мероприятия"
            )

    db.add(EventParticipant(
        event_id = event_id,
        participant_id = user['id'],
        current_wishlist_id = wishlist['id'] if wishlist_id else None
    ))
    db.commit()
    
    redis_client.hdel(f'invite:{user['id']}', event_id)

    return {
        'event': event_id,
        'status': "accept",
        'wishlist_id': wishlist_id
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
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )

    ids = [p.participant_id for p in event.participants]

    if int(user['id']) not in ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено или вы не являетсь участником данного мероприятия'
        )
    return event

@app.post(
    '/event/{event_id}/make_draw',
    tags=['organizer']
)
def make_event_draw(
    event_id: str,
    user: dict = Depends(requir_organizer),
    db: Session = Depends(get_db)
):
    event = db.get(Event,event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )
    check_organizer_event(user['id'], event)
    if event.status != EventStatus.DRAFT:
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

    event.status = EventStatus.ACTIVE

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
        target_user_wishlist = await get_primary_wishlist(target_user_data['id'])

    except WishlistServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис списков желаний не отвечает'
        )
    return {
        'user':target_user_data,
        'wishlist':target_user_wishlist
        }

@app.post(
    '/event/end_event/{event_id}',
    tags=['organizer']
)
def end_event(
    event_id: str,
    db: Session = Depends(get_db),
    organizer: dict = Depends(requir_organizer)
):
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Мероприятие не найдено'
        )
    check_organizer_event(organizer['id'], event)
    event.status = EventStatus.CLOSED
    db.commit()
    return {
        'status': 'Ok'
    }

    
@internal_router.get(
    '/events/{event_id}/is_active',
    tags=['Internal']
)
def internal_is_active(
    event_id: str,
    db: Session = Depends(get_db)
):
    event = db.get(Event, event_id)
    if not event:
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Событие не надено'
        )
    return{
        'active': event.status == EventStatus.ACTIVE
    }

@internal_router.get(
    '/events/{event_id}/is_participant/{user_id}',
    tags=['Internal']
)
def internal_is_participant(
    event_id: str,
    user_id: int,
    db: Session = Depends(get_db)
):
    ep = (
        db.query(EventParticipant)
        .filter_by(event_id==event_id, participant_id==user_id)
        .first()
    )
    return {'is_participant': ep is not None}

@internal_router.get(
    '/events/{event_id}/pairs_of/{user_id}',
    tags=['Internal']
)
async def internal_pair_of(
    event_id: str,
    user_id: int,
    db: Session = Depends(get_db)
):
    event = db.get(Event, event_id)
    print("До сюда дошло")

    if not event or event.status != EventStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пара не найдена'
        )

    as_santa = (
        db.query(EventParticipant)
        .filter_by(event_id=event_id, participant_id = user_id)
        .first()
    )
    if as_santa and as_santa.santa_to_user:
        return {'santa_id': user_id, 'target_id': as_santa.santa_to_user}
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='пара не надена'
        )
    
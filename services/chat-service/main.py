from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from sqlalchemy.orm import Session

from database import engine, Base, get_db
from schemas import (
    PairRoomCreate, ChatRoomResponse
)
from auth import get_current_user_data
from models import ChatRoom, Message, ChatType
from config import settings
from clients.event_client import get_pair_of, is_active, EventsServiceUnavailable, PairNotFound



Base.metadata.create_all(bind=engine)
app = FastAPI(title='Chat service')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

@app.post(
    '/chat/rooms/pair',
    tags=['chatroom'],
    status_code=201,
    response_model=ChatRoomResponse
)
async def create_pair_room(
    body: PairRoomCreate,
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db)
):

    try:
        pair = await get_pair_of(body.event_id, user['id'])
    except PairNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пара не найдена'
        )
    except EventsServiceUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Сервис мероприятий не доступен'
        )
    a, b = sorted([pair['santa_id'], pair['target_id']])
    chat_room = db.query(ChatRoom).filter_by(
        event_id=body.event_id,
        type=ChatType.PAIR,
        user_a_id=a, user_b_id=b
        ).first()
    if chat_room:
        return chat_room

    room = ChatRoom(
        event_id = body.event_id,
        type = ChatType.PAIR,
        user_a_id = a,
        user_b_id = b
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return room

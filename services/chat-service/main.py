from fastapi import FastAPI, Depends, HTTPException, status, Query, WebSocket,WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from sqlalchemy.orm import Session

from database import engine, Base, get_db
from schemas import (
    PairRoomCreate, ChatRoomResponse, MessageResponse
)
from ws_manager import manager
from auth import get_current_user_data, decode_jwt_raw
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


async def can_access_room(room: ChatRoom, user_id: int) -> bool:
    if room.type == ChatType.PAIR:
        return user_id in (room.user_a_id, room.user_b_id)
    if room.type == ChatType.EVENT:
        return False
    return False

@app.get('/')
async def redirect_to_swagger():
    return RedirectResponse(url='/docs')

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
            detail='Пара не найдена_chat'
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


@app.get(
    '/chat/rooms/{room_id}/messages',
    tags=['chatroom'],
    response_model=list[MessageResponse],
)
async def get_room_messages(
    room_id: str,
    before_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    user: dict = Depends(get_current_user_data),
    db: Session = Depends(get_db),
):
    chat_room = db.get(ChatRoom, room_id)
    if not chat_room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Комната не найдена')
    print(type(user['id']))
    if not await can_access_room(chat_room, int(user['id'])):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="У вас нет доступа к этой комнате"
        )

    query = db.query(Message).filter(Message.room_id == room_id)
    if before_id is not None:
        query = query.filter(Message.id < before_id)

    messages = (
        query
        .order_by(Message.id.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(messages))

@app.websocket("/ws/rooms/{room_id}")
async def ws_room(
    websocket: WebSocket,
    room_id: str,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        user = decode_jwt_raw(token)
    except HTTPException:
        await websocket.close()
        return

    chat_room = db.get(ChatRoom, room_id)
    if not chat_room:
        await websocket.close()
        return

    if not await can_access_room(chat_room, user["id"]):
        await websocket.close()
        return

    await manager.connect(room_id, websocket)

    try:
        while True:
            text = await websocket.receive_text()

            if not text.strip():
                continue

            msg = Message(
                room_id=room_id,
                sender_id=user["id"],
                body=text[:4000],
            )
            db.add(msg)
            db.commit()
            db.refresh(msg)

            await manager.broadcast(room_id, {
                "id": msg.id,
                "sender_id": msg.sender_id,
                "body": msg.body,
            })

    except WebSocketDisconnect:
        manager.disconnect(room_id, websocket)
    except Exception:
        manager.disconnect(room_id, websocket)
        try:
            await websocket.close()
        except Exception:
            pass

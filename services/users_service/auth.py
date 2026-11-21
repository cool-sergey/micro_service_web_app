import bcrypt
from datetime import datetime, timedelta
import jwt
from jwt import PyJWTError
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from database import get_db, SessionLocal
from typing import Dict, Optional
from models import User, UserRole
from config import settings
import redis
import secrets

security = HTTPBearer()

def get_password_hash(password: str)->str:
    if isinstance(password, (int,float)):
        password = str(password)
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str)->bool:
    if isinstance(plain_password, (int, float)):
        plain_password = str(plain_password)
    try:
        return bcrypt.checkpw(
            plain_password.encode('utf-8'),
            hashed_password.encode('utf-8')
        )
    except Exception:
        return False

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    user_id = data.get('sub')
    
    db = SessionLocal()
    user = db.query(User).filter(User.id == int(user_id)).first()
    if user:
        to_encode['role'] = user.role.value
    db.close()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({'exp': expire})
    encode_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encode_jwt

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get('sub')
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail='Не удалось подтвердить учетные данные'
            )
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Время токена истекло'
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Не удалось подтвердить учетные данные'
        )
    
    return user

def requir_admin(user: User = Depends(get_current_user)):
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Недостаточно прав'
        )
    return user

def create_refresh_token(user_id: int, redis_client: redis.Redis)->str:
    token = secrets.token_urlsafe(32)
    key = f'refresh:{token}'
    ttl_seconds = settings.REFRESH_TOKEN_LIFE_DAY*24*3600
    redis_client.set(key,str(user_id), ex = ttl_seconds)
    return token

def get_user_id_by_refresh(refresh_token: str, redis_client: redis.Redis)-> int | None:
    key = f'refresh:{refresh_token}'
    raw = redis_client.get(key)
    if raw is None:
        return None
    return int(raw)

def revoke_refresh(referesh_token: str, redis_client: redis.Redis)->bool:
    return redis_client.delete(f'refresh:{referesh_token}') == 1

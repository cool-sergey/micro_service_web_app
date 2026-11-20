from datetime import datetime, timedelta
from typing import Optional, Dict
import jwt
from jwt import PyJWTError
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer
from config import settings

security = HTTPBearer()

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail = 'Недействительный токен'
        )

def get_current_user_data(token: str = Depends(security)) -> int:
    
    payload = verify_token(token.credentials)
    user_id = payload.get('sub')
    user_role = payload.get('role')
    
    if not user_id or not user_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Не найдено информации в токене'
        )
    
    return {
        'id': user_id,
        'role': user_role
    }

def decode_jwt_raw(token: str) -> dict:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Токен не действителен'
        )

    sub = payload.get("sub")
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Токен не валиден'
        )
    return {"id": int(sub), "role": payload.get("role")}

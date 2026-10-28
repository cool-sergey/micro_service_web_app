from datetime import datetime, timedelta
from typing import Optional, Dict
import jwt
from jwt import PyJWTError
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer

SECRET_KEY = 'test-secret-key-for-development-only'
ALGORITHM = "HS256"

security = HTTPBearer()
blacklisted_tokens: Dict[str, datetime] = {}

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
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

def is_token_blacklisted(token: str) -> bool:
    if token in blacklisted_tokens:
        if datetime.now() > blacklisted_tokens[token]:
            del blacklisted_tokens[token]
            return False
        return True
    return False

from fastapi import (
    FastAPI, HTTPException, Depends,
    status, 

)
from schemas import (
    UserRegistration, VerifyCode, UserProfileResponse,

) 
from database import engine, Base, get_db
from models import UserRole, User
from sms_service import SMSService
from auth import get_password_hash, verify_password, create_access_token
from typing import Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

app = FastAPI(title="User Profile API")

Base.metadata.create_all(bind=engine)

sms_service = SMSService()

temp_storage: Dict[str, dict] = {} # must be switched to redis

@app.get('/')
async def hello():
    return {'new_web_app': "Secret_santa"}

@app.post('/register')
async def register(
    user_data: UserRegistration,
    db: Session = Depends(get_db),

):
    existing_user = db.query(User).filter(User.phone == user_data.phone).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number has already enrolled"
        )
    code  = sms_service.send_code(user_data.phone)
    hashed_password = get_password_hash(user_data.password)
    temp_storage[user_data.phone] = {
        'hashed_password': hashed_password,
        'code': code,
        'created_at': datetime.now()
    }
    
    return {
        'message': 'Verifications codes sent',
        'phone': user_data.phone
    }

@app.post('/verify')
async def verify(
    verify_data: VerifyCode,
    db: Session = Depends(get_db)
): 
    if verify_data.phone not in temp_storage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Сессия истекла. Начните регистрацию заново'
        )
    temp_data = temp_storage[verify_data.phone]

    time_diff = datetime.now() - temp_data['created_at']
    if time_diff > timedelta(minutes=5):
        del temp_storage[verify_data.phone]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Код истек. Запросите новый.'
        )
    if verify_data.code != temp_data['code']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный код'
        )
    new_user = User(
        phone=verify_data.phone,
        hashed_password=temp_data['hashed_password'],
        role=UserRole.USER
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    del temp_storage[verify_data.phone]
    access_token = create_access_token(
        data={'sub': str(new_user.id)},
        expires_delta=timedelta(minutes=30)
    )
    return {
        'message': 'Регистрация успешна',
        'access_token': access_token,
        'token_type': 'bearer',
        'user': UserProfileResponse.from_orm(new_user)
    }

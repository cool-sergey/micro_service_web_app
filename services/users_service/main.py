from fastapi import (
    FastAPI, HTTPException, Depends, 

)
from schemas import (
    UserRegistration,

) 
from database import engine, Base, get_db
from models import UserRole, Users
from sms_service import SMSService
from auth import get_password_hash, verify_password
from typing import Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

app = FastAPI(title="User Profile API")

Base.metadata.create_all(bind=engine)

sms_service = SMSService()

temp_storage: Dict[str, dict] = {}

@app.get('/')
async def hello():
    return {'message': "Hello"}

@app.post('/register')
async def register(
    user_data: UserRegistration,
    db: Session = Depends(get_db),

):
    existing_user = db.query(Users).filter(Users.phone == user_data.phone).first()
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
        'message': 'Код подтверждения отправлен',
        'phone': user_data.phone
    }

    

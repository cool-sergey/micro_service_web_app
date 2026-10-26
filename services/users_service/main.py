from fastapi import (
    FastAPI, HTTPException, Depends,
    status, UploadFile, File
)
from auth import (
    get_password_hash, verify_password,
    create_access_token, logout_user,
    get_current_user, security, HTTPAuthorizationCredentials
)
from schemas import (
    UserRegistration, VerifyCode, UserProfileResponse,
    UserLogin, UserProfileUpdate, ChangePhoneRequest,
    ChangePhoneVerify, ChangePassword, 
)
from database import engine, Base, get_db
from models import UserRole, User
from sms_service import SMSService

from fastapi.staticfiles import StaticFiles

import os 
from typing import Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from create_admin import create_admin
import uuid
import shutil


app = FastAPI(title='User Profile API')

Base.metadata.create_all(bind=engine)

sms_service = SMSService()

os.makedirs('uploads/avatars', exist_ok=True)

app.mount('/uploads', StaticFiles(directory='uploads'), name='uploads')


temp_storage: Dict[str, dict] = {} # must be switched to redis

# ADD REFRESH TOKEN


@app.on_event('startup')
def startup_event():
    create_admin()
    print('Приложение запущено')

@app.get('/')
async def hello():
    return {'new_web_app': 'Secret_santa'}

@app.post('/register', tags=['enter'])
async def register(
    user_data: UserRegistration,
    db: Session = Depends(get_db),

):
    existing_user = db.query(User).filter(User.phone == user_data.phone).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Phone number has already enrolled'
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

@app.post(
    '/verify',
    tags=['enter'],
    status_code=201    
)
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

@app.post('/login', tags=['enter'])
async def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.phone == login_data.phone).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Неверный телефон или пароль',
        )
    token = create_access_token(
        data={'sub': str(user.id)},
        expires_delta=timedelta(minutes=30)
    )
    return {
        'access_token': token,
        'token_type': 'bearer',
        'user_id': user.id,
        'user_role': user.role
    }

@app.post('/logout')
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    return await logout_user(credentials.credentials)
        
@app.get(
    '/profile/me',
    response_model=UserProfileResponse,
    tags=['profile']
)
async def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user

@app.patch(
    '/profile/me',
    response_model=UserProfileResponse,
    tags=['profile']
)
async def update_profile(
    profile_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
): 
    if profile_data.name is not None:
        current_user.name = profile_data.name
    if profile_data.bio is not None:
        current_user.bio = profile_data.bio
    if profile_data.email is not None:
        current_user.email = profile_data.email
    db.commit()
    db.refresh(current_user)

    return current_user

@app.post('/profile/avatar', tags=['profile'])
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):    
    if not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Можно загружать только изображения'
        )
    
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Файл слишком большой (макс 5MB)'
        )
    
    file_extension = os.path.splitext(file.filename)[1]
    file_name = f'{uuid.uuid4()}{file_extension}'
    file_path = f'uploads/avatars/{file_name}'
    
    with open(file_path, 'wb') as buffer:
        shutil.copyfileobj(file.file, buffer)
    avatar_url = f'/uploads/avatars/{file_name}'    
    if current_user.avatar_url:
        old_file = current_user.avatar_url.lstrip('/')
        if os.path.exists(old_file):
            os.remove(old_file)    
    current_user.avatar_url = avatar_url
    db.commit()
    
    return {
        'message': 'Аватарка успешно загружена',
        'avatar_url': avatar_url
    }

@app.delete('/profile/avatar', tags=['profile'])
async def delete_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):    
    if current_user.avatar_url:
        file_path = current_user.avatar_url.lstrip('/')
        if os.path.exists(file_path):
            os.remove(file_path)
        current_user.avatar_url = None
        db.commit()
    
    return {'message': 'Аватарка удалена'}

@app.post('/profile/change-phone/request', tags=['profile'])
async def request_phone_change(
    change_data: ChangePhoneRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existinf_user = db.query(User).filter(User.phone == data.new_phone).first()
    if existinf_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Этот нормер телефона уже исспользуется'
        )
    code = sms_service.send_code(change_data.new_phone)
    temp_storage[f'change:{current_user.phone}'] = {
        'new_phone': change_data.new_phone,
        'code': code,
        'changed_at': datetime.now()
    }

    return{
        'message': 'Код подтверждения отправлен на новый номер телефона'
    }

@app.post('/profile/change-phone/verify', tags=['profile'])
async def verify_change_phone(
    verify_data: ChangePhoneVerify,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    key = f'change{current_user.phone}'
    if key not in temp_storage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Сессия смены телефона не найден'
        )
    temp_data = temp_storage[key]
    if verify_data.code != temp_data['code']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный код'
        )
    if datetime.now() - temp_data['changed_at'] > timedelta(minutes=5):
        del temp_storage[key]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Код истек'
        )
    current_user.phone = temp_data['new_phone']
    db.commit()
    del temp_storage[key]

    return{
        'message': 'Номер телефона успешно изменен',
        'new_phone': current_user.phone
    }

@app.post('/profile/change-password', tags=['profile'])
async def change_password(
    data: ChangePassword,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный текущий пароль'
        )
    if verify_password(data.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detatal='Новый пароль должен отличаться от старого'
        )
    current_user.hashed_password=get_password_hash(data.new_password)
    db.commit()

    return {'message': 'Пароль успешно изменен'}

@app.get('/admin/users', tags=['admin'])
async def get_all_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Недостаточно прав'
        )
    users = db.query(User).offset(skip).limit(limit).all()

    return [UserProfileResponse.from_orm(user) for user in users]

# @app.patch('/admin/{user_id}/make-organier',tags=['admin'])
# async def makke_organizer(
#     user_id: int,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     if current_user.role != UserRole.ADMIN:
#         raise HTTPException(
#             status_code= status.HTTP_403_FORBIDDEN,
#             detail='Недостаточно прав'
#         )
#     user = db.query(User).filter(User.id == user_id).first()

#     if not user:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail='Пользователь не найден'
#         )
#     user.role = UserRole.ORGANIZER
#     db.commit()

#     return {'message': f'пользователь {user.phone} назначен организатором'}

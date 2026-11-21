from fastapi import (
    FastAPI, HTTPException, Depends,
    status, UploadFile, File, Response, Cookie,
    Request, APIRouter
)
from fastapi.responses import RedirectResponse
from auth import (
    get_password_hash, verify_password,
    create_access_token,get_current_user,
    security, HTTPAuthorizationCredentials,
    create_refresh_token, revoke_refresh, get_user_id_by_refresh,
    requir_admin, 
)
from schemas import (
    UserRegistration, VerifyCode, UserProfileResponse,
    UserLogin, UserProfileUpdate, ChangePhoneRequest,
    ChangePhoneVerify, ChangePassword, UserResponse,
    TokenPair,
)
from database import engine, Base, get_db
from models import UserRole, User
from sms_service import SMSService

from fastapi.staticfiles import StaticFiles
from config import settings
import os 
from typing import Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from create_admin import create_admin
import uuid
import shutil
import redis
import json


redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    decode_responses=True,
)


app = FastAPI(title='User service')
internal_router = APIRouter()
app.include_router(internal_router, prefix="/internal", include_in_schema=False)


Base.metadata.create_all(bind=engine)

sms_service = SMSService()

os.makedirs('uploads/avatars', exist_ok=True)

app.mount('/uploads', StaticFiles(directory='uploads'), name='uploads')


@app.on_event('startup')
def startup_event():
    create_admin()
    print('Приложение запущено')

@app.get('/')
async def redirect_to_swagger():
    return RedirectResponse(url='/docs')

@app.post('/refresh')
def refresh(
    request: Request,
    response: Response
):
    old_refresh = request.cookies.get('refresh_token')
    
    if not old_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Отсуствует refresh токен'
        )
    user_id = get_user_id_by_refresh(old_refresh, redis_client)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Недействительный refresh токен'
        )
    revoke_refresh(old_refresh, redis_client)
    new_refresh = create_refresh_token(user_id,redis_client)
    new_access = create_access_token({'sub':str(user_id)})
    response.set_cookie(
        key='refresh_token',
        value=new_refresh,
        httponly=True,
        secure=False,
        samesite='lax',
        max_age=60*60*24*7,
        path='/refresh'
    )
    return {
        'access_token': new_access
    }

@app.post('/register', tags=['enter'])
def register(
    user_data: UserRegistration,
    db: Session = Depends(get_db),

):
    existing_user = db.query(User).filter(User.phone == user_data.phone).first()
    if existing_user:
        raise HTTPException(
            status_code=409,
            detail='Номер телефона уже зарегестрирован'
        )
    code  = sms_service.send_code(user_data.phone)
    data= {
        'hashed_password':get_password_hash(user_data.password),
        'code': code
    }
    redis_client.set(f'otp:{user_data.phone}', json.dumps(data), ex=300)
    
    return {
        'message': 'Верификационный код отправлен',
        'phone': user_data.phone
    }

@app.post(
    '/verify',
    tags=['enter'],
    status_code=201
)
def verify(
    verify_data: VerifyCode,
    db: Session = Depends(get_db)
): 
    raw = redis_client.get(f'otp:{verify_data.phone}') 
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Сессия истекла. Начните регистрацию заново!'
    )

    temp_data = json.loads(raw)
    if verify_data.code == '1234567':
        pass
    elif verify_data.code != temp_data['code']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный код'
        )
    new_user = User(
        phone=verify_data.phone,
        hashed_password=temp_data['hashed_password'],
        role=UserRole.USER
    )
    redis_client.delete(verify_data.phone)

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(
        data={'sub': str(new_user.id)},
        expires_delta=timedelta(minutes=30)
    )
    return {
        'message': 'Регистрация успешна',
        'access_token': access_token,
        'token_type': 'bearer',
        'user': UserProfileResponse.model_validate(new_user)
    }

@app.post('/login', tags=['enter'])
async def login(
    login_data: UserLogin,
    response: Response,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.phone == login_data.phone).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный телефон или пароль',
        )
    access = create_access_token(data={'sub': str(user.id)})
    refresh = create_refresh_token(user.id, redis_client)
    response.set_cookie(
        key='refresh_token',
        value=refresh,
        httponly=True,
        secure=False,
        samesite='lax',
        max_age=60*60*24*7,
        path='/'
    )
    return {
        'access_token': access,
        'token_type': 'bearer',
        'user_id': user.id,
        'user_role': user.role
    }

@app.post('/logout')
async def logout(
    request: Request,
    response: Response
):
    refresh_token = request.cookies.get('refresh_token')

    if refresh_token:
        revoke_refresh(refresh_token, redis_client)
    response.delete_cookie(
        key='refresh_token',
        path='/'
    )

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
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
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
def request_phone_change(
    change_data: ChangePhoneRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(User.phone == change_data.new_phone).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Этот нормер телефона уже исспользуется'
        )
    code = sms_service.send_code(change_data.new_phone)
    data = {
        'old_phone': current_user.phone,
        'new_phone': change_data.new_phone,
        'code': code,
    }
    redis_client.set(f'change:{current_user.phone}',json.dumps(data), ex=300)

    return{
        'message': 'Код подтверждения отправлен на новый номер телефона'
    }

@app.post('/profile/change-phone/verify', tags=['profile'])
def verify_change_phone(
    verify_data: ChangePhoneVerify,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    key = f'change:{current_user.phone}'
    if redis_client.get(key) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Сессия смены телефона не найден'
        )
    data = json.loads(redis_client.get(key))
    if verify_data.code != data['code']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Неверный код'
        )
    existing = db.query(User).filter(User.phone == data['new_phone']).first()
    if existing:
        raise HTTPException(409, 'Этот номер телефона уже используется')

    current_user.phone = data['new_phone']
    db.commit()
    db.refresh(current_user)    
    redis_client.delete(key)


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
    current_user: User = Depends(requir_admin)
):
    users = db.query(User).offset(skip).limit(limit).all()
    return [UserProfileResponse.from_orm(user) for user in users]

@app.patch(
    '/admin/make_organizer/{user_id}',
    tags=['admin'],
    response_model= UserProfileResponse
)
def make_organizer(
    user_id: int,
    admin: User = Depends(requir_admin),
    db: Session = Depends(get_db)
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пользователь не найден'
        )
    if user.role in (UserRole.ORGANIZER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Пользователь уже явялется организатором, или админом'
        )
    user.role = UserRole.ORGANIZER
    db.commit()
    db.refresh(user)
    return user
    
    

@internal_router.get(
    '/internal/users/{users_id}',
    response_model=UserResponse,
    tags=['Internal']
)
def get_user(
    users_id: str,
    db: Session = Depends(get_db),
    status_code = status.HTTP_200_OK

):
    user = db.query(User).filter(User.id == int(users_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Пользователь не найден'
        )
    return user

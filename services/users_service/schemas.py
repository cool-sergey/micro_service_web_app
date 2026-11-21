from pydantic import BaseModel, Field, validator, ConfigDict, EmailStr
import re
from typing import Optional
from enum import Enum
from datetime import datetime

class UserRoleEnum(str, Enum):
    ADMIN = 'admin'
    USER = 'user'
    ORGANIZER = 'organizer'

class UserRegistration(BaseModel):
    phone: str
    password: str = Field(..., min_length=4)
    confirm_password: str

    @validator('confirm_password')
    def password_match(cls, v, values):
        if 'password' in values and values['password'] != v:
            raise ValueError('Пароли не совпадают')
        return v

    @validator('phone')
    def validate_phone(cls, v):
        phone = re.sub(r'\D', '', v)
        if len(phone) < 10:
            raise ValueError('Номер телефона должен иметь как минимум 10 цифр')
        return f'+{phone}'  

class VerifyCode(BaseModel):
    phone: str
    code: str = Field(..., min_length=6, max_length=7)

class UserProfileResponse(BaseModel):
    id: int
    phone: str
    name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    role: UserRoleEnum
    created_at: datetime 
    
    model_config = ConfigDict(from_attributes=True)

class UserLogin(BaseModel):
    phone: str
    password: str = Field(..., min_length=4)

    @validator('phone')
    def validate_phone(cls, v):
        phone = re.sub(r'\D', '', v)
        if len(phone) < 10:
            raise ValueError('Номер телефона должен иметь как минимум 10 цифр')
        return f'+{phone}'  

class UserProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    bio: Optional[str] = Field(None, max_length=500)
    email: Optional[EmailStr] = None

class ChangePhoneRequest(BaseModel):
    new_phone: str

    @validator('new_phone')
    def validate_phone(cls, v):
        phone = re.sub(r'\D', '', v)
        if len(phone) < 10:
            raise ValueError('Номер телефона должен иметь как минимум 10 цифр')
        return f'+{phone}'
class ChangePhoneVerify(BaseModel):
    new_phone: str
    code: str = Field(..., min_length=6, max_length=6)

class ChangePassword(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=4)
    confirm_password: str

    @validator('confirm_password')
    def password_match(cls, v, values):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Новые пароли не совпадают')
        return v

class UserResponse(BaseModel):
    id: int
    name: Optional[str] = None
    email: Optional[str] = None
    bio: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

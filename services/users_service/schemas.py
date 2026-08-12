from pydantic import BaseModel, Field, validator, ConfigDict
import re
from typing import Optional
from enum import Enum
from datetime import datetime

class UserRoleEnum(str, Enum):
    SUPERADMIN = "superadmin"
    ORGANIZER = "organizer"
    USER = "user"

class UserRegistration(BaseModel):
    phone: str
    password: str = Field(..., min_length=4)
    confirm_password: str

    @validator('confirm_password')
    def password_match(cls, v, values):
        if 'password' in values and values['password'] != v:
            raise ValueError('Password dont match')
        return v

    @validator('phone')
    def validate_phone(cls, v):
        phone = re.sub(r'\D', '', v)
        if len(phone) < 10:
            raise ValueError('Telephone number shoud have minimum 10 number')
        return f"+{phone}"  

class VerifyCode(BaseModel):
    phone: str
    code: str = Field(..., min_length=6, max_length=6)

class UserProfileResponse(BaseModel):
    id: int
    phone: str
    name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    role: UserRoleEnum
    created_at: datetime 
    
    model_config = ConfigDict(from_attributes=True)

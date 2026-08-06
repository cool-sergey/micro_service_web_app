from pydantic import BaseModel, Field, validator
import re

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

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from datetime import datetime

class WishlistCreate(BaseModel):
    name: str = Field(...,min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=100)


class WishlistCreateResponse(BaseModel):
    id: int
    name: str = Field(...,min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=100)

class WishlistItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    link: Optional[str] = None
    description: Optional[str] = Field(None, max_length=500)
    price: Optional[float] = Field(None, gt=0)

class WishlistItemResponse(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    id: int
    link: Optional[str] = None
    description: Optional[str] = Field(None, max_length=500)
    price: Optional[float] = Field(None, gt=0)

class WishlistResponse(BaseModel):
    name: str
    id: int
    description: Optional[str] = Field(None, max_length=500)
    items: List[WishlistItemResponse]
    
    model_config = ConfigDict(from_attributes=True)

class WishlistBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_primary: bool = False


class WishlistUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_primary: Optional[bool] = None

from sqlalchemy import (
    Column,Integer, String, Boolean,
    DateTime, ForeignKey, Float, Text
) 
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from database import Base

class Wishlist(Base):
    __tablename__ = 'wishlists'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index = True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    is_primary = Column(Boolean, default=False)

    items = relationship('WishlistItem', back_populates='wishlist', cascade='all, delete-orphan')

class WishlistItem(Base):
    __tablename__ = 'wishlist_items'

    id = Column(Integer, primary_key=True)
    wishlist_id = Column(Integer, ForeignKey('wishlists.id', ondelete='CASCADE'), nullable=False,)
    name = Column(String, nullable=False)
    link = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=True)

    wishlist = relationship('Wishlist', back_populates='items')

from sqlalchemy import (
    Column,Integer, String, Boolean,
    DateTime, ForeignKey, Float, Text
) 
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from database import Base

class Wishlist(Base):
    __tablename__ = 'wishlist'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index = True, nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    is_primary = Column(Boolean, default=False)

    created_at = column(DateTime(timezone=True), server_default=func.now())
    items = relationship('WishlistItem', back_populates='wishlist', cascade='all, delete-orphan')

class WishList(Base):
    __tablename__ = 'wishlist_items'

    id = Column(inteeger, primary_key=True, index=True)
    wishlist_id = Coli+umn(Integer, ForeignKey('wishlists.id', ondelete='CASCADE'))
    name = Column(String, nullable=False)
    link = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    wishlit = relationship('Wishlist', back_populates='items')

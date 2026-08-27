from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List

from auth import get_current_user, get_current_user_id
from database import engine, Base, get_db
from schemas import (
    WishlistItemResponse, WishListResponse, WishlistUpdate,
    
)
Base.metadata.create_all(bind=engine)

app = FastAPI(title='Wishlist Service')

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get('/wishlists', response_model=List[WishlistResponse])
def get_my_wishlists(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    wishlists = db.query(Wishlist).filter(Wishlist.user_id == user_id).all()
    return wishlists

@app.get('/wishlists/{wishlist_id}', response_model=WishListResponse)
def get_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user_id: int  = Depends(get_current_user_id)
):
    wishlist = db.query(wishlist).filter(
        wishlist.id == wishlist_id,
        Wishlist.user_id == user_id
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail='Wishlist не найден'
        )
    return wishlist

@app.patch('/wishlists/{wishlist_id}', response_model=WishListResponse)
def update_wishlist(
    wishlist_id: int,
    wishlist_data: WishlistUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    wishlist = db.query(wishlist).filter(
        wishlist.id == wishlist_id,
        wishlist.user_id == user_id
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Wishlist не найден'
        )
    if wishlist_data.is_primary:
        db.query(Wishlist).filter(
            Wishlist.user_id == user_id,
            Wishlist.id != wishlist_id,
            Wishlist.is_primary == True
        ).update({'is_primary': False})

    for field, value in wishlist_data.dict(exclude_unset=True).items():
        setattr(wishlist, field, value)

    db.commit()
    db.refresh(wishlist)
    return wishlist

@app.get('/wishlist/{wishlist_id}/public')
def get_wishlist_public(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    wishlist = db.query(Wishlist).filter(Wishlist.id == wishlist_id).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Вишлист не найден'
        )
    return {
        'id': wishlist.id,
        'name': wishlist.name,
        'descriprion': wishlist.description,
        'items':[
            {
                'id':item.id,
                'name':item.name,
                'description': item.description,
                'link': item.link,
                'price': item.price
            } for item in wishlist.item
        ]
    }

@app.delete('/wishlist/{wishlist_id}')
def delet_wishlist(
    wishlist: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    wishlist = db.query(Wishlit).filter(
        Wishlist.id == wishlit_id,
        Wishlist.user_id == user_id,
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Wishlist не найден'
        )
    db.delete(wishlist)
    db.commit()

    return {
        'message': 'Wishlist удален'
    }

@app.post('/wishlists/{wishlist_id}/items', response_model=WishlistItemResponse)
def create_item(
    wishlist_id: int,
    item_data: WishlistItemResponse,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user_id 
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail= 'Wishlist не найден'
        )
    item = WishlistItem(
        wishlist_id = wishlist_id,
        **item_data.dict()
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    
    return item

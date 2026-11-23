from fastapi import FastAPI, Depends, HTTPException, status, APIRouter
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
import datetime
from auth import get_current_user_data
from database import engine, Base, get_db
from models import Wishlist, WishlistItem
from schemas import (
    WishlistItemResponse, WishlistResponse, WishlistUpdate,
    WishlistCreate, WishlistCreateResponse,WishlistItemCreate
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title='Wishlist Service')
internal_router = APIRouter()
app.include_router(internal_router, prefix="/internal", include_in_schema=False)


app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

@app.get('/')
async def redirect_to_swagger():
    return RedirectResponse(url='/docs')

@app.post(
    '/wishlists',
    tags=['CRUD'],
    response_model = WishlistCreateResponse,
    status_code=status.HTTP_201_CREATED
)
def create_wishlist(
    data: WishlistCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.name == data.name,
        Wishlist.user_id == user['id']
        ).first()
    if wishlist:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='У вас уже есть вишлист с таким именем'
        )
    new_wishlist = Wishlist(
        user_id = user['id'],
        name = data.name,
        description = data.description,
    )
    db.add(new_wishlist)
    db.commit()
    
    return new_wishlist

    

@app.get(
    '/wishlists',
    response_model=List[WishlistResponse],
    tags=['CRUD']
)
def get_my_wishlists(
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlists = db.query(Wishlist).filter(Wishlist.user_id == user['id']).all()
    
    return wishlists


@app.get(
    '/wishlists/{wishlist_id}',
    response_model=WishlistResponse,
    tags=['CRUD']
)
def get_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user['id']
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail='Wishlist не найден'
        )
    return wishlist

@app.patch(
    '/wishlists/{wishlist_id}',
    response_model=WishlistResponse,
    tags=['CRUD']
)
def update_wishlist(
    wishlist_id: int,
    wishlist_data: WishlistUpdate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user['id']
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Wishlist не найден'
        )
    if wishlist_data.is_primary:
        db.query(Wishlist).filter(
            Wishlist.user_id == user['id'],
            Wishlist.id != wishlist_id,
            Wishlist.is_primary == True
        ).update({'is_primary': False})

    for field, value in wishlist_data.dict(exclude_unset=True).items():
        setattr(wishlist, field, value)

    db.commit()
    db.refresh(wishlist)
    return wishlist


#ручка для получение любого вишлиста всеми
@internal_router.get('/internal/wishlist/{wishlist_id}/public', tags=['Internal'])
def get_wishlist_public(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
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
            } for item in wishlist.items
        ]
    }

@app.delete(
    '/wishlist/{wishlist_id}',
    tags=['CRUD']
)
def delet_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user['id'],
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

@app.post(
    '/wishlists/{wishlist_id}/items',
    response_model=WishlistItemResponse,
    tags=['items']
)
def create_item(
    wishlist_id: int,
    item_data: WishlistItemCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user['id'] 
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

@app.patch(
    '/wishlists/items/{item_id}',
    response_model=WishlistItemResponse,
    tags=['items']
)
def update_item(
    item_id: int,
    item_data: WishlistItemCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    item = db.query(WishlistItem).join(Wishlist).filter(
        WishlistItem.id == item_id,
        Wishlist.user_id == user['id']
    ).first()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail = 'Item не найден'
        )
    for field, value in item_data.dict().items():
        setattr(item,field,value)

    db.commit()
    db.refresh(item)
    return item

@app.delete(
    '/wishlist/items/{items_id}',
    tags=['items']
)
def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    item = db.query(WishlistItem).join(Wishlist).filter(
        WishlistItem.id == item_id,
        Wishlist.user_id == user['id']
    ).first()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Item не найден'
        )
    db.delete(item)
    db.commit()

    return {'message': 'Item удален'}

@app.post(
    '/wishlist/{wishlist_id}/set_primary',
    tags=['CRUD']
)
def set_primary_wishlist(
    wishlist_id: int,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.id == wishlist_id, 
        Wishlist.user_id == user['id']
    ).first()
    print(wishlist)

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail = 'Wishlist не найден'
        )
    db.query(Wishlist).filter(
        Wishlist.user_id == user['id'],
        Wishlist.is_primary == True
    ).update({'is_primary':False})

    wishlist.is_primary = True
    db.commit()
    return {'message':'Основной wishlist установлен'}

@app.get(
    '/wishlist/primary',
    response_model=WishlistResponse,
    tags=['CRUD'])
def get_primary_wishlist(
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user_data)
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.user_id == int(user['id']),
        Wishlist.is_primary == True
    ).first()

    if not wishlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Основной вишлист не найден'
        )
    return wishlist

@internal_router.get(
    '/wishlist/primary/{user_id}',
    tags=['Internal'],
    response_model=WishlistResponse | None
)
def get_primary_wishlist(
    user_id: int,
    db: Session = Depends(get_db),
):
    wishlist = db.query(Wishlist).filter(
        Wishlist.user_id == user_id,
        Wishlist.is_primary == True
    ).first()

    return wishlist

@internal_router.get(
    "/wishlist/{wishlist_id}/belongs_to/{user_id}",
    tags=['Internal']    
)
def wishlist_belongs_to(
    wishlist_id: int,
    user_id: int, 
    db: Session = Depends(get_db)
):
    exists = db.query(Wishlist.id).filter(
        Wishlist.id == wishlist_id,
        Wishlist.user_id == user_id,
    ).first() is not None
    return {"belongs": exists}

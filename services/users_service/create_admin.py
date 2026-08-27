from database import SessionLocal, engine, Base
from models import User, UserRole
from auth import get_password_hash
import os

def create_admin():    
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == UserRole.SUPERADMIN).first()
        
        if superadmin:
            print("Админ уже существует:")
            print(f"   ID: {sadmin.id}")
            print(f"   Телефон: {admin.phone}")
            return admin
        
        admin_phone = "+79991112233"
        admin_password = "admin123456"
        
        hashed_password = get_password_hash(admin_password)
        
        admin = User(
            phone=admin_phone,
            hashed_password=hashed_password,
            role=UserRole.ADMIN,
            is_verified=True,
            is_active=True,
            name="Admin"
        )
        
        db.add(admin)
        db.commit()
        db.refresh(admin)
        
        print("\n" + "="*50)
        print("АДМИН СОЗДАН!")
        print("="*50)
        print(f"   ID: {admin.id}")
        print(f"   Телефон: {admin_phone}")
        print(f"   Пароль: {admin_password}")
        print("="*50 + "\n")
        
        return admin
        
    except Exception as e:
        print(f"Ошибка при создании админа: {e}")
        db.rollback()
        return None
        
    finally:
        db.close()

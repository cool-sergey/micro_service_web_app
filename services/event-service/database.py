# from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
# from sqlalchemy.orm import DeclarativeBase
# import os

# DATABASE_URL = 'sqlite+aiosqlite:///./events.db'

# engine = create_async_engine(
#     DATABASE_URL,
#     echo=True,
#     connect_args={'check_same_thread': False}
# )

# async_session_maker = async_sessionmaker(
#     engine,
#     class_=AsyncSession,
#     expire_on_commit=False
# )

# class Base(DeclarativeBase):
#     pass

# async def get_db() -> AsyncSession:
#     async with async_session_maker() as session:
#         yield session


from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = 'sqlite:///./events.db'

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={'check_same_thread': False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

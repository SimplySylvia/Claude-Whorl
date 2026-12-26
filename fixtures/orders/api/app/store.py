"""The way to the database."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

engine = create_async_engine("postgresql+asyncpg://db/orders")
make_session = async_sessionmaker(engine)


async def open_session():
    async with make_session() as session:
        yield session


Session = Annotated[AsyncSession, Depends(open_session)]

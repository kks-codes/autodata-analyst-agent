from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()
engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True, pool_recycle=300)

SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def get_tenant_session(tenant_id: str) -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, false)"),
            {"tenant_id": tenant_id},
        )
        try:
            yield session
        finally:
            try:
                await session.rollback()  # clear any failed transaction first
                await session.execute(text("SELECT set_config('app.current_tenant', '', false)"))
                await session.commit()    
            except Exception:
                await session.invalidate()  # if cleanup fails, throw the connection away
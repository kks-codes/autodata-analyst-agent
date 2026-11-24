from fastapi import Header, HTTPException
from sqlalchemy import text

from app.core.security import hash_key
from app.db.session import SessionLocal


async def get_current_tenant(x_api_key: str | None = Header(default=None)) -> str:
    """Find the tenant from the X-API-Key header. This is the ONLY place tenant_id comes from."""
    if not x_api_key or len(x_api_key) > 200:
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")

    async with SessionLocal() as session:
        result = await session.execute(
            text("SELECT lookup_tenant_by_key(:h)"), {"h": hash_key(x_api_key)}
        )
        tenant_id = result.scalar()

    if tenant_id is None:
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")
    return str(tenant_id)
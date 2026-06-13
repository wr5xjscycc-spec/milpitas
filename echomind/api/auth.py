from __future__ import annotations

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str | None = Security(api_key_scheme)) -> None:
    from echomind.config import Settings

    settings = Settings()
    if not settings.echomind_api_key:
        return
    if api_key != settings.echomind_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class AuthorizationResponse(BaseModel):
    id: int
    account_id: int
    shop_id: int | None
    provider: str
    status: str
    scopes: list[str]
    expires_at: datetime
    revoked_at: datetime | None
    last_verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
    access_token_masked: str | None

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.exceptions.domain import Unauthorized
from app.models.user import LoginSession
from app.schemas.auth import TokenPair

AUDIENCE = "product-catalog"
password_hasher = PasswordHash.recommended()


class TokenIdentity(BaseModel):
    sub: UUID
    sid: UUID
    type: Literal["access", "refresh"]
    jti: UUID


def issue_tokens(session: LoginSession, settings: Settings) -> TokenPair:
    now = datetime.now(UTC)
    claims = {"sub": str(session.user_id), "sid": str(session.id), "iat": now, "aud": AUDIENCE}
    key = settings.jwt_secret.get_secret_value()
    access_expiry = min(
        now + timedelta(minutes=settings.access_token_ttl_minutes), session.expires_at
    )
    return TokenPair(
        access_token=jwt.encode(
            {**claims, "type": "access", "jti": str(uuid4()), "exp": access_expiry},
            key,
            algorithm="HS256",
        ),
        refresh_token=jwt.encode(
            {
                **claims,
                "type": "refresh",
                "jti": str(session.refresh_jti),
                "exp": session.expires_at,
            },
            key,
            algorithm="HS256",
        ),
    )


def read_token(
    token: str, purpose: Literal["access", "refresh"], settings: Settings
) -> TokenIdentity:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            audience=AUDIENCE,
            options={"require": ["sub", "sid", "jti", "type", "iat", "exp", "aud"]},
        )
        identity = TokenIdentity.model_validate(payload)
    except (jwt.InvalidTokenError, ValidationError, TypeError, OverflowError) as exc:
        raise Unauthorized() from exc
    if identity.type != purpose:
        raise Unauthorized()
    return identity

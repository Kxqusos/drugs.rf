from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

from app.models import Session, User
from app.settings import Settings


class AuthSecurity:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.password_hasher = PasswordHasher(
            time_cost=settings.argon2_time_cost,
            memory_cost=settings.argon2_memory_cost_kib,
            parallelism=settings.argon2_parallelism,
        )

    def hash_password(self, password: str) -> str:
        return self.password_hasher.hash(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        return self._verify_argon2(password_hash, password)

    def hash_refresh_token(self, refresh_token: str) -> str:
        return self.password_hasher.hash(refresh_token)

    def verify_refresh_token(self, refresh_token: str, refresh_token_hash: str) -> bool:
        return self._verify_argon2(refresh_token_hash, refresh_token)

    def hash_email_code(self, user_id: UUID, code: str) -> str:
        secret = self.settings.auth_jwt_private_key_b64 or self.settings.auth_jwt_public_key_b64
        payload = f"{user_id}:{code}:{secret}".encode("utf-8")
        return f"sha256:{hashlib.sha256(payload).hexdigest()}"

    def verify_email_code(self, user_id: UUID, code: str, code_hash: str) -> bool:
        return secrets.compare_digest(self.hash_email_code(user_id, code), code_hash)

    def new_refresh_token(self) -> str:
        return f"drf_rt_{secrets.token_urlsafe(32)}"

    def create_access_token(self, user: User, session: Session, now: datetime) -> tuple[str, datetime]:
        expires_at = now + timedelta(seconds=self.settings.auth_access_token_ttl_seconds)
        payload = {
            "iss": self.settings.auth_jwt_issuer,
            "aud": self.settings.auth_jwt_audience,
            "sub": str(user.id),
            "sid": str(session.id),
            "typ": "access",
            "roles": user.roles,
            "scope": "search cart ai:chat",
            "iat": int(now.timestamp()),
            "nbf": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "jti": str(uuid4()),
        }
        return jwt.encode(payload, self._private_key(), algorithm="RS256", headers={"typ": "JWT", "kid": "active-key-id"}), expires_at

    def decode_access_token(self, access_token: str) -> dict[str, object]:
        return jwt.decode(
            access_token,
            self._public_key(),
            algorithms=["RS256"],
            issuer=self.settings.auth_jwt_issuer,
            audience=self.settings.auth_jwt_audience,
            options={"verify_exp": False, "verify_iat": False, "verify_nbf": False},
        )

    def _private_key(self) -> str:
        return base64.b64decode(self.settings.auth_jwt_private_key_b64).decode("utf-8")

    def _public_key(self) -> str:
        return base64.b64decode(self.settings.auth_jwt_public_key_b64).decode("utf-8")

    def _verify_argon2(self, hash_value: str, plain_value: str) -> bool:
        try:
            return self.password_hasher.verify(hash_value, plain_value)
        except (VerifyMismatchError, VerificationError):
            return False

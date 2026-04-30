from __future__ import annotations

import random
import re
from datetime import UTC, datetime, timedelta
from typing import Callable
from uuid import UUID

from app.mailer import Mailer
from app.models import EmailVerificationCode, LegalConsent, Session, User
from app.repository import InMemoryAuthRepository, normalize_email
from app.security import AuthSecurity
from app.settings import Settings

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


CodeGenerator = Callable[[int], str]


def random_numeric_code(length: int) -> str:
    return "".join(str(random.SystemRandom().randint(0, 9)) for _ in range(length))


class AuthService:
    def __init__(
        self,
        settings: Settings,
        repository: InMemoryAuthRepository,
        mailer: Mailer,
        clock: Clock,
        code_generator: CodeGenerator,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.mailer = mailer
        self.clock = clock
        self.code_generator = code_generator
        self.security = AuthSecurity(settings)

    def register(
        self,
        email: str,
        password: str,
        privacy_policy_accepted: bool,
        user_agreement_accepted: bool,
        legal_documents_version: str,
    ) -> dict[str, object]:
        self._validate_registration(email, password, privacy_policy_accepted, user_agreement_accepted)
        normalized_email = normalize_email(email)
        if self.repository.get_user_by_email(normalized_email) is not None:
            raise AuthError(409, "CONFLICT", "Email is already registered")

        now = self.clock.now()
        user = User(
            email=normalized_email,
            password_hash=self.security.hash_password(password),
            created_at=now,
        )
        self.repository.add_user(user)
        self.repository.add_legal_consent(
            LegalConsent(
                user_id=user.id,
                privacy_policy_accepted=privacy_policy_accepted,
                user_agreement_accepted=user_agreement_accepted,
                legal_documents_version=legal_documents_version,
                accepted_at=now,
            )
        )
        return self._send_verification_code(user, now)

    def verify_email(self, email: str, code: str) -> dict[str, object]:
        user = self._user_by_email_or_invalid(email)
        latest_code = self.repository.latest_email_code(user.id)
        now = self.clock.now()
        if (
            latest_code is None
            or latest_code.used_at is not None
            or latest_code.expires_at <= now
            or not self.security.verify_email_code(user.id, code, latest_code.code_hash)
        ):
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid email verification code")

        latest_code.used_at = now
        self.repository.mark_email_verified(user, now)
        return self._issue_tokens(user, now)

    def resend_verification_code(self, email: str) -> dict[str, object]:
        user = self._user_by_email_or_invalid(email)
        if user.email_verified_at is not None:
            raise AuthError(409, "CONFLICT", "Email is already verified")

        now = self.clock.now()
        latest_code = self.repository.latest_email_code(user.id)
        if latest_code is not None and latest_code.sent_at + timedelta(seconds=self.settings.email_verification_resend_cooldown_seconds) > now:
            raise AuthError(429, "RATE_LIMITED", "Verification code resend is rate limited")
        return self._send_verification_code(user, now)

    def login(self, email: str, password: str) -> dict[str, object]:
        user = self.repository.get_user_by_email(email)
        if user is None or not self.security.verify_password(password, user.password_hash):
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid email or password")
        if user.email_verified_at is None:
            raise AuthError(403, "AUTH_FORBIDDEN", "Email verification is required")
        return self._issue_tokens(user, self.clock.now())

    def refresh(self, refresh_token: str | None) -> dict[str, object]:
        if not refresh_token:
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Refresh token is missing")
        now = self.clock.now()
        for session in self.repository.active_sessions(now):
            if self.security.verify_refresh_token(refresh_token, session.refresh_token_hash):
                user = self.repository.get_user_by_id(session.user_id)
                if user is None:
                    break
                new_refresh_token = self.security.new_refresh_token()
                self.repository.replace_refresh_token_hash(session, self.security.hash_refresh_token(new_refresh_token))
                access_token, access_expires_at = self.security.create_access_token(user, session, now)
                return self._auth_response(user, access_token, access_expires_at, session.expires_at, new_refresh_token)
        raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid refresh token")

    def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        now = self.clock.now()
        for session in self.repository.active_sessions(now):
            if self.security.verify_refresh_token(refresh_token, session.refresh_token_hash):
                self.repository.revoke_session(session, now)
                return

    def current_user(self, access_token: str) -> dict[str, object]:
        try:
            claims = self.security.decode_access_token(access_token)
            user_id = UUID(str(claims["sub"]))
            session_id = UUID(str(claims["sid"]))
        except Exception as exc:
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid access token") from exc

        user = self.repository.get_user_by_id(user_id)
        session = self.repository.get_session(session_id)
        now = self.clock.now()
        if (
            user is None
            or session is None
            or session.revoked_at is not None
            or int(claims["exp"]) <= int(now.timestamp())
            or int(claims["nbf"]) > int(now.timestamp())
        ):
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid access token")
        return self._user_response(user)

    def _send_verification_code(self, user: User, now: datetime) -> dict[str, object]:
        code = self.code_generator(self.settings.email_verification_code_length)
        expires_at = now + timedelta(seconds=self.settings.email_verification_code_ttl_seconds)
        self.repository.add_email_code(
            EmailVerificationCode(
                user_id=user.id,
                code_hash=self.security.hash_email_code(user.id, code),
                expires_at=expires_at,
                sent_at=now,
            )
        )
        self.mailer.send_verification_code(user.email, code)
        return {
            "email": user.email,
            "email_verification_required": True,
            "code_expires_at": expires_at.isoformat(),
        }

    def _issue_tokens(self, user: User, now: datetime) -> dict[str, object]:
        refresh_token = self.security.new_refresh_token()
        refresh_expires_at = now + timedelta(seconds=self.settings.auth_refresh_token_ttl_seconds)
        session = Session(
            user_id=user.id,
            refresh_token_hash=self.security.hash_refresh_token(refresh_token),
            expires_at=refresh_expires_at,
            created_at=now,
        )
        self.repository.add_session(session)
        access_token, access_expires_at = self.security.create_access_token(user, session, now)
        return self._auth_response(user, access_token, access_expires_at, refresh_expires_at, refresh_token)

    def _auth_response(
        self,
        user: User,
        access_token: str,
        access_expires_at: datetime,
        refresh_expires_at: datetime,
        refresh_token: str,
    ) -> dict[str, object]:
        return {
            "user": self._user_response(user),
            "access_token": access_token,
            "access_token_expires_at": access_expires_at.isoformat(),
            "refresh_token": refresh_token,
            "refresh_token_expires_at": refresh_expires_at.isoformat(),
        }

    def _user_response(self, user: User) -> dict[str, object]:
        return {
            "id": str(user.id),
            "email": user.email,
            "email_verified": user.email_verified_at is not None,
            "roles": user.roles,
        }

    def _user_by_email_or_invalid(self, email: str) -> User:
        user = self.repository.get_user_by_email(email)
        if user is None:
            raise AuthError(401, "AUTH_INVALID_CREDENTIALS", "Invalid email or code")
        return user

    def _validate_registration(
        self,
        email: str,
        password: str,
        privacy_policy_accepted: bool,
        user_agreement_accepted: bool,
    ) -> None:
        details: list[dict[str, str]] = []
        if not EMAIL_PATTERN.match(email.strip()):
            details.append({"field": "email", "reason": "Must be a valid email address"})
        if len(password) < 12:
            details.append({"field": "password", "reason": "Must contain at least 12 characters"})
        if not privacy_policy_accepted:
            details.append({"field": "privacy_policy_accepted", "reason": "Must be accepted"})
        if not user_agreement_accepted:
            details.append({"field": "user_agreement_accepted", "reason": "Must be accepted"})
        if details:
            raise AuthError(422, "VALIDATION_ERROR", "Request validation failed", details)

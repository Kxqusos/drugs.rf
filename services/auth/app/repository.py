from collections import defaultdict
from datetime import datetime
from uuid import UUID

from app.models import EmailVerificationCode, LegalConsent, Session, User


class InMemoryAuthRepository:
    def __init__(self) -> None:
        self.users_by_email: dict[str, User] = {}
        self.users_by_id: dict[UUID, User] = {}
        self.legal_consents: dict[UUID, list[LegalConsent]] = defaultdict(list)
        self.email_codes: dict[UUID, list[EmailVerificationCode]] = defaultdict(list)
        self.sessions_by_user: dict[UUID, list[Session]] = defaultdict(list)
        self.sessions_by_id: dict[UUID, Session] = {}

    def add_user(self, user: User) -> None:
        normalized = normalize_email(user.email)
        user.email = normalized
        self.users_by_email[normalized] = user
        self.users_by_id[user.id] = user

    def get_user_by_email(self, email: str) -> User | None:
        return self.users_by_email.get(normalize_email(email))

    def get_user_by_id(self, user_id: UUID) -> User | None:
        return self.users_by_id.get(user_id)

    def add_legal_consent(self, consent: LegalConsent) -> None:
        self.legal_consents[consent.user_id].append(consent)

    def add_email_code(self, code: EmailVerificationCode) -> None:
        self.email_codes[code.user_id].append(code)

    def latest_email_code(self, user_id: UUID) -> EmailVerificationCode | None:
        codes = self.email_codes.get(user_id, [])
        if not codes:
            return None
        return codes[-1]

    def mark_email_verified(self, user: User, verified_at: datetime) -> None:
        user.email_verified_at = verified_at

    def add_session(self, session: Session) -> None:
        self.sessions_by_user[session.user_id].append(session)
        self.sessions_by_id[session.id] = session

    def active_sessions(self, now: datetime) -> list[Session]:
        return [
            session
            for session in self.sessions_by_id.values()
            if session.revoked_at is None and session.expires_at > now
        ]

    def get_session(self, session_id: UUID) -> Session | None:
        return self.sessions_by_id.get(session_id)

    def revoke_session(self, session: Session, revoked_at: datetime) -> None:
        session.revoked_at = revoked_at

    def replace_refresh_token_hash(self, session: Session, refresh_token_hash: str) -> None:
        session.refresh_token_hash = refresh_token_hash


def normalize_email(email: str) -> str:
    return email.strip().lower()

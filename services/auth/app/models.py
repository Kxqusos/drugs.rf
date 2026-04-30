from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4


@dataclass
class User:
    email: str
    password_hash: str
    id: UUID = field(default_factory=uuid4)
    roles: list[str] = field(default_factory=lambda: ["user"])
    email_verified_at: datetime | None = None
    created_at: datetime | None = None


@dataclass
class LegalConsent:
    user_id: UUID
    privacy_policy_accepted: bool
    user_agreement_accepted: bool
    legal_documents_version: str
    accepted_at: datetime
    id: UUID = field(default_factory=uuid4)


@dataclass
class EmailVerificationCode:
    user_id: UUID
    code_hash: str
    expires_at: datetime
    sent_at: datetime
    id: UUID = field(default_factory=uuid4)
    used_at: datetime | None = None


@dataclass
class Session:
    user_id: UUID
    refresh_token_hash: str
    expires_at: datetime
    id: UUID = field(default_factory=uuid4)
    created_at: datetime | None = None
    revoked_at: datetime | None = None

from pathlib import Path


SERVICE_ROOT = Path(__file__).resolve().parents[1]


def test_auth_service_uses_alembic_migrations():
    assert (SERVICE_ROOT / "alembic.ini").is_file()
    assert (SERVICE_ROOT / "migrations" / "env.py").is_file()
    versions = SERVICE_ROOT / "migrations" / "versions"
    assert versions.is_dir()
    assert list(versions.glob("*.py"))
    assert not list((SERVICE_ROOT / "migrations").glob("*.sql"))


def test_initial_alembic_revision_defines_upgrade_and_downgrade():
    revision = SERVICE_ROOT / "migrations" / "versions" / "0001_create_auth_schema.py"
    content = revision.read_text(encoding="utf-8")

    assert "def upgrade() -> None:" in content
    assert "def downgrade() -> None:" in content
    assert 'schema="auth"' in content
    assert '"users"' in content
    assert '"email_verification_codes"' in content
    assert '"legal_consents"' in content
    assert '"sessions"' in content

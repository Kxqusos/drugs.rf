from pathlib import Path


SERVICE_ROOT = Path(__file__).resolve().parents[1]


def test_ai_service_uses_alembic_migrations():
    assert (SERVICE_ROOT / "alembic.ini").is_file()
    assert (SERVICE_ROOT / "migrations" / "env.py").is_file()
    versions = SERVICE_ROOT / "migrations" / "versions"
    assert versions.is_dir()
    assert list(versions.glob("*.py"))
    assert not list((SERVICE_ROOT / "migrations").glob("*.sql"))


def test_initial_alembic_revision_defines_ai_tables():
    revision = SERVICE_ROOT / "migrations" / "versions" / "0001_create_ai_schema.py"
    content = revision.read_text(encoding="utf-8")

    assert "def upgrade() -> None:" in content
    assert "def downgrade() -> None:" in content
    assert 'schema="ai"' in content
    assert '"conversations"' in content
    assert '"messages"' in content

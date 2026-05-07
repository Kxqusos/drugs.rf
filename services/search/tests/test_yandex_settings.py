from app.settings import Settings


def test_search_settings_reads_single_yandex_api_key_alias() -> None:
    settings = Settings(YANDEX_API_KEY="test-key")

    assert settings.yandex_api_key == "test-key"

from app.settings import Settings


def test_settings_load_defaults_for_template():
    settings = Settings()

    assert settings.service_name == "service-template"
    assert settings.log_level == "DEBUG"
    assert settings.log_format == "json"

from app.core.config import Settings, get_settings


def test_settings_read_environment(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "homologacao")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("SECRET_KEY", "another-test-secret-123456")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.app_env == "homologacao"
        assert settings.debug is True
    finally:
        get_settings.cache_clear()

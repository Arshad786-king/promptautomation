"""
tests/test_config.py — Configuration loading tests
====================================================
Verifies that Settings loads from environment / .env correctly
and reports clear errors when the API key is missing.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import ConfigurationError, Settings, _ENV_FILE, _PROJECT_ROOT


class TestSettingsFromEnv:
    """Settings should load GOOGLE_API_KEY from environment variables."""

    def test_loads_key_from_env_var(self):
        """Settings accepts GOOGLE_API_KEY from the environment."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key_abc123"}, clear=False):
            s = Settings()
            assert s.google_api_key == "test_key_abc123"

    def test_rejects_placeholder_key(self):
        """Settings rejects the .env.example placeholder value."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "your_google_api_key_here"}, clear=False):
            with pytest.raises(Exception, match="GOOGLE_API_KEY is not set"):
                Settings()

    def test_rejects_empty_key(self):
        """Settings rejects an empty string."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": ""}, clear=False):
            with pytest.raises(Exception):
                Settings()

    def test_strips_whitespace_from_key(self):
        """Settings strips leading/trailing whitespace from the key."""
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "  key_with_spaces  "}, clear=False):
            s = Settings()
            assert s.google_api_key == "key_with_spaces"


class TestSettingsDefaults:
    """Non-secret fields should have sensible defaults."""

    def test_default_model(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"}, clear=False):
            s = Settings(_env_file=None)
            assert s.gemini_model == "gemini-3.5-flash-lite"

    def test_default_temperature(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"}, clear=False):
            s = Settings(_env_file=None)
            assert s.gemini_temperature == 0.3

    def test_default_log_level(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"}, clear=False):
            s = Settings(_env_file=None)
            assert s.log_level == "INFO"

    def test_default_db_path(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"}, clear=False):
            s = Settings(_env_file=None)
            assert s.db_path == "database/qaira.db"

    def test_db_path_resolved_anchors_to_project_root(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"}, clear=False):
            s = Settings(_env_file=None)
            assert s.db_path_resolved == (_PROJECT_ROOT / "database" / "qaira.db").resolve()


class TestGetSettingsError:
    """get_settings() should raise ConfigurationError with actionable hints."""

    def test_missing_key_raises_configuration_error(self, tmp_path):
        """When GOOGLE_API_KEY is not set and .env is missing, get_settings raises ConfigurationError."""
        import config
        from config import get_settings

        get_settings.cache_clear()
        missing_env = tmp_path / "nonexistent.env"
        env_without_key = {k: v for k, v in os.environ.items() if k != "GOOGLE_API_KEY"}
        with patch.dict(os.environ, env_without_key, clear=True), \
             patch.object(config, "_ENV_FILE", missing_env), \
             patch.object(config, "Settings", side_effect=lambda: Settings(_env_file=missing_env)):
            with pytest.raises(ConfigurationError) as exc_info:
                get_settings()
            msg = str(exc_info.value)
            assert "GOOGLE_API_KEY" in msg or ".env" in msg
            assert "aistudio.google.com" in msg

        get_settings.cache_clear()

    def test_error_message_does_not_contain_key_value(self):
        """Error messages and Settings repr must never leak the actual API key."""
        from config import get_settings

        get_settings.cache_clear()
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "secret_test_key_value"}, clear=False):
            s = Settings(_env_file=None)
            assert "secret_test_key_value" not in repr(s)
            assert "secret_test_key_value" not in str(ConfigurationError("test"))
        get_settings.cache_clear()


class TestEnvFileLocation:
    """The .env file path must be anchored to the project root."""

    def test_env_file_is_absolute(self):
        assert _ENV_FILE.is_absolute()

    def test_env_file_beside_config(self):
        assert _ENV_FILE.parent == _PROJECT_ROOT

    def test_project_root_contains_config_py(self):
        assert (_PROJECT_ROOT / "config.py").exists()

    def test_env_example_exists(self):
        assert (_PROJECT_ROOT / ".env.example").exists()

    def test_gitignore_excludes_env(self):
        gitignore = _PROJECT_ROOT / ".gitignore"
        assert gitignore.exists()
        content = gitignore.read_text()
        assert ".env" in content

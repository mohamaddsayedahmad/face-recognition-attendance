"""Settings: .env loading, and one key and one database for API and desktop app."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from cryptography.fernet import Fernet

from infrastructure.settings import load_env

ROOT = Path(__file__).resolve().parents[2]


def test_env_file_is_loaded(monkeypatch, tmp_path):
    monkeypatch.delenv("ATTENDANCE_SKIP_DOTENV")
    monkeypatch.setenv("ATTENDANCE_TEST_VALUE", "x")
    monkeypatch.delenv("ATTENDANCE_TEST_VALUE")
    env = tmp_path / ".env"
    env.write_text("ATTENDANCE_TEST_VALUE=from-file\n")
    assert load_env(env) is True
    assert os.environ.pop("ATTENDANCE_TEST_VALUE") == "from-file"


def test_real_environment_wins_over_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("ATTENDANCE_SKIP_DOTENV")
    monkeypatch.setenv("ATTENDANCE_TEST_VALUE", "from-environment")
    env = tmp_path / ".env"
    env.write_text("ATTENDANCE_TEST_VALUE=from-file\n")
    load_env(env)
    assert os.environ["ATTENDANCE_TEST_VALUE"] == "from-environment"


def test_skip_flag_disables_loading(tmp_path):
    env = tmp_path / ".env"
    env.write_text("ATTENDANCE_TEST_VALUE=from-file\n")
    assert load_env(env) is False
    assert "ATTENDANCE_TEST_VALUE" not in os.environ


def test_env_is_loaded_before_jwt_secret_is_read(tmp_path):
    """api.security reads the secret at import time, so order matters."""
    code = (
        "import infrastructure.settings as s, pathlib;"
        f"s.PROJECT_ROOT = pathlib.Path({str(tmp_path)!r});"
        "import api.security as sec; print(sec._SECRET)"
    )
    (tmp_path / ".env").write_text("ATTENDANCE_JWT_SECRET=secret-from-env-file\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("ATTENDANCE_")}
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert out.stdout.strip() == "secret-from-env-file", out.stderr


def test_desktop_app_and_api_share_one_key(encryption_service):
    from encrypt import decrypt_data, encrypt_data

    assert encryption_service.decrypt(encrypt_data("face")) == "face"
    assert decrypt_data(encryption_service.encrypt("face")) == "face"


def test_changed_key_is_reported(encryption_service):
    import pytest
    from core.exceptions import EncryptionError
    from infrastructure.security.encryption import FernetEncryptionService

    other = FernetEncryptionService(key=Fernet.generate_key())
    with pytest.raises(EncryptionError):
        other.decrypt(encryption_service.encrypt("face"))


def test_relative_db_path_is_resolved_from_project_root(monkeypatch, tmp_path):
    from infrastructure.database.connection import get_db_path

    monkeypatch.setenv("ATTENDANCE_DB_PATH", "./attendance.db")
    monkeypatch.chdir(tmp_path)
    assert Path(get_db_path()) == ROOT / "attendance.db"

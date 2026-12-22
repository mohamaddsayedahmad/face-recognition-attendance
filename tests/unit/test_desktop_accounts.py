"""Accounts must work in both the desktop app (database.py) and the API."""

from __future__ import annotations

import base64
import hashlib

import pytest

import database
from core.entities import Student
from infrastructure.database.connection import get_connection


@pytest.fixture(autouse=True)
def _schema():
    database.init_db()


def _make_legacy(username: str, password: str, encode) -> None:
    """Store a 200,000-iteration hash like the original desktop app did."""
    salt = b"0123456789abcdef"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    with get_connection() as conn:
        conn.execute(
            "UPDATE accounts SET password_hash=?, salt=?, iterations=200000 WHERE username=?",
            (encode(digest), encode(salt), username),
        )


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def test_desktop_account_works_in_api(auth_service):
    database.create_account("amy", "Passw0rd1", "teacher")
    assert auth_service.authenticate("amy", "Passw0rd1", "teacher").username == "amy"


def test_api_account_works_in_desktop(auth_service):
    auth_service.create_account("bob", "Passw0rd1", "teacher")
    assert database.authenticate("bob", "Passw0rd1", "teacher")
    assert database.authenticate("bob", "wrong", "teacher") is None


@pytest.mark.parametrize("encode", [_b64, bytes.hex])
def test_api_login_does_not_lock_user_out_of_desktop(auth_service, encode):
    database.create_account("amy", "Passw0rd1", "teacher")
    _make_legacy("amy", "Passw0rd1", encode)
    assert database.authenticate("amy", "Passw0rd1", "teacher")
    auth_service.authenticate("amy", "Passw0rd1", "teacher")  # upgrades the hash
    assert database.authenticate("amy", "Passw0rd1", "teacher")


def test_rehash_keeps_student_link(auth_service, student_repo):
    student_repo.save(Student(student_uid="S1", name="S1", email="s1@example.com"), None)
    database.create_account("stud", "Passw0rd1", "student", "S1")
    _make_legacy("stud", "Passw0rd1", _b64)
    assert auth_service.authenticate("stud", "Passw0rd1", "student").student_uid == "S1"
    assert auth_service.authenticate("stud", "Passw0rd1", "student").student_uid == "S1"


def test_rehash_keeps_name_and_email(auth_service):
    auth_service.create_account(
        "amy", "Passw0rd1", "teacher", name="Amy", email="amy@example.com"
    )
    _make_legacy("amy", "Passw0rd1", _b64)
    auth_service.authenticate("amy", "Passw0rd1", "teacher")
    account = auth_service.authenticate("amy", "Passw0rd1", "teacher")
    assert (account.name, account.email) == ("Amy", "amy@example.com")

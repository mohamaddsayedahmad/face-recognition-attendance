"""
Face-data encryption for the desktop app.

Delegates to the same service as the API, so both use one key:
ATTENDANCE_FERNET_KEY if set, otherwise the local secret.key file.
"""

from infrastructure.security.encryption import get_encryption_service


def encrypt_data(data: str) -> bytes:
    return get_encryption_service().encrypt(data)


def decrypt_data(data: bytes) -> str:
    return get_encryption_service().decrypt(data)

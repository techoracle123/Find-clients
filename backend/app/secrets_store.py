"""Secure local secret storage — Fernet encryption at rest for OAuth tokens.

Encryption key comes from CLIENTHUNTER_TOKEN_ENCRYPTION_KEY (never hardcoded).
If no key is configured, secrets cannot be stored (fail closed).
"""
from cryptography.fernet import Fernet, InvalidToken

from .config import settings


class SecretStoreError(RuntimeError):
    pass


def _fernet() -> Fernet:
    if not settings.token_encryption_key:
        raise SecretStoreError(
            "CLIENTHUNTER_TOKEN_ENCRYPTION_KEY is not set. Generate one with: "
            "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    try:
        return Fernet(settings.token_encryption_key.encode())
    except Exception as e:  # noqa: BLE001
        raise SecretStoreError(f"Invalid encryption key: {e}")


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as e:
        raise SecretStoreError("Token decryption failed — wrong encryption key or corrupted value") from e

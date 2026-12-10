"""Shared HTTP client factory.

Uses the operating-system trust store (via ``ssl.create_default_context``) instead
of a bundled CA list, so corporate/user-installed CAs and the standard
``SSL_CERT_FILE`` override work as expected. Certificate verification stays ON.
"""
import ssl
from typing import Optional

import httpx

DEFAULT_HEADERS = {"User-Agent": "CLIENTHUNTER-AI/1.0 (local discovery; owner-operated)"}


def _verify() -> ssl.SSLContext | bool:
    try:
        return ssl.create_default_context()
    except Exception:  # noqa: BLE001
        return True  # fall back to httpx's default verification


def make_client(timeout: float = 15.0, headers: Optional[dict] = None) -> httpx.Client:
    merged = dict(DEFAULT_HEADERS)
    if headers:
        merged.update(headers)
    return httpx.Client(timeout=timeout, follow_redirects=True, verify=_verify(), headers=merged)

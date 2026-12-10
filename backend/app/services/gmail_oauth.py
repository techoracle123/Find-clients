"""OAuth + encrypted local token management for the Gmail API.

Only the client ID/secret are read from CH_GMAIL_* environment variables.
Tokens are encrypted at rest with a local Fernet key stored outside Git in
`data/.gmail_token.key`. The key and token ciphertext must both remain private.
"""
from __future__ import annotations

import json
import logging
import os
import secrets
import stat
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken

from app.config import DATA_DIR, settings

log = logging.getLogger(__name__)
TOKEN_PATH = DATA_DIR / ".gmail_tokens.enc"
KEY_PATH = DATA_DIR / ".gmail_token.key"
AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"]


def oauth_config() -> dict:
    return {
        "client_id": os.getenv("CH_GMAIL_CLIENT_ID", "").strip(),
        "client_secret": os.getenv("CH_GMAIL_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.getenv("CH_GMAIL_REDIRECT_URI", "http://localhost:8000/api/settings/gmail-callback").strip(),
    }


def configured() -> bool:
    c = oauth_config()
    return bool(c["client_id"] and c["client_secret"] and c["redirect_uri"])


def authorization_url(state: str) -> str:
    c = oauth_config()
    if not c["client_id"]:
        raise RuntimeError("Set CH_GMAIL_CLIENT_ID in the environment first.")
    params = {
        "client_id": c["client_id"], "redirect_uri": c["redirect_uri"],
        "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true", "state": state,
    }
    return AUTH_ENDPOINT + "?" + urlencode(params)


def _fernet() -> Fernet:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not KEY_PATH.exists():
        key = Fernet.generate_key()
        # Exclusive create prevents concurrent startup from replacing the key.
        try:
            fd = os.open(KEY_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY, stat.S_IRUSR | stat.S_IWUSR)
            with os.fdopen(fd, "wb") as f:
                f.write(key)
        except FileExistsError:
            pass
    try:
        return Fernet(KEY_PATH.read_bytes().strip())
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Gmail token encryption key is invalid. Disconnect and re-authorize Gmail after restoring a valid key.") from exc


def save_tokens(tokens: dict) -> None:
    payload = json.dumps(tokens).encode("utf-8")
    ciphertext = _fernet().encrypt(payload)
    tmp = TOKEN_PATH.with_suffix(".tmp")
    fd = os.open(tmp, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "wb") as f:
        f.write(ciphertext)
    os.replace(tmp, TOKEN_PATH)


def delete_tokens() -> None:
    TOKEN_PATH.unlink(missing_ok=True)


def load_tokens() -> dict:
    if not TOKEN_PATH.exists():
        return {}
    try:
        return json.loads(_fernet().decrypt(TOKEN_PATH.read_bytes()).decode("utf-8"))
    except (InvalidToken, json.JSONDecodeError, OSError) as exc:
        log.error("Cannot decrypt/read Gmail token file: %s", exc)
        raise RuntimeError("Saved Gmail token could not be decrypted. Reconnect Gmail; tokens were not used.") from exc


def exchange_code(code: str) -> dict:
    c = oauth_config()
    if not configured():
        raise RuntimeError("Set CH_GMAIL_CLIENT_ID, CH_GMAIL_CLIENT_SECRET and CH_GMAIL_REDIRECT_URI before connecting Gmail.")
    with httpx.Client(timeout=20) as client:
        response = client.post(TOKEN_ENDPOINT, data={
            "code": code, "client_id": c["client_id"], "client_secret": c["client_secret"],
            "redirect_uri": c["redirect_uri"], "grant_type": "authorization_code",
        })
    if response.status_code != 200:
        log.warning("Google OAuth token exchange returned HTTP %s", response.status_code)
        raise RuntimeError(f"Google OAuth token exchange failed (HTTP {response.status_code}); Gmail remains disconnected.")
    token_data = response.json()
    if not token_data.get("access_token") or "gmail.send" not in token_data.get("scope", ""):
        raise RuntimeError("Google did not grant the required Gmail send scope. Gmail remains disconnected.")
    previous = load_tokens()
    token_data["expires_at"] = int(time.time()) + int(token_data.get("expires_in", 3600))
    # Google may omit refresh_token if this user already granted consent before.
    if not token_data.get("refresh_token") and previous.get("refresh_token"):
        token_data["refresh_token"] = previous["refresh_token"]
    if not token_data.get("refresh_token"):
        raise RuntimeError("Google supplied no refresh token. Revoke prior app consent in your Google Account and connect again.")
    save_tokens(token_data)
    return token_data


def access_token(force_refresh: bool = False) -> str:
    tokens = load_tokens()
    access = tokens.get("access_token", "")
    if not access:
        raise RuntimeError("Gmail has no stored OAuth access token.")
    if force_refresh or int(tokens.get("expires_at", 0)) <= int(time.time()) + 90:
        refresh = tokens.get("refresh_token")
        c = oauth_config()
        if not refresh or not c["client_id"] or not c["client_secret"]:
            raise RuntimeError("Gmail refresh token or OAuth client configuration is missing.")
        with httpx.Client(timeout=20) as client:
            response = client.post(TOKEN_ENDPOINT, data={
                "client_id": c["client_id"], "client_secret": c["client_secret"],
                "refresh_token": refresh, "grant_type": "refresh_token",
            })
        if response.status_code != 200:
            log.warning("Google OAuth refresh returned HTTP %s", response.status_code)
            raise RuntimeError(f"Gmail access token refresh failed (HTTP {response.status_code}); reconnect required.")
        fresh = response.json()
        tokens["access_token"] = fresh["access_token"]
        tokens["expires_at"] = int(time.time()) + int(fresh.get("expires_in", 3600))
        save_tokens(tokens)
        access = tokens["access_token"]
    return access


def gmail_request(method: str, endpoint: str, **kwargs) -> httpx.Response:
    token = access_token()
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(timeout=30) as client:
        response = client.request(method, f"https://gmail.googleapis.com/gmail/v1/users/me/{endpoint.lstrip('/')}", headers=headers, **kwargs)
    if response.status_code == 401:
        headers["Authorization"] = f"Bearer {access_token(force_refresh=True)}"
        with httpx.Client(timeout=30) as client:
            response = client.request(method, f"https://gmail.googleapis.com/gmail/v1/users/me/{endpoint.lstrip('/')}", headers=headers, **kwargs)
    return response


def verify_profile() -> dict:
    response = gmail_request("GET", "profile")
    if response.status_code != 200:
        raise RuntimeError(f"Gmail profile verification failed (HTTP {response.status_code}).")
    return response.json()

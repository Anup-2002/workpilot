"""
Google OAuth2 helper.

Loads credentials from the GOOGLE_CREDENTIALS_JSON env var (the full JSON string
from a downloaded credentials.json) and persists refreshed tokens to
GOOGLE_TOKEN_PATH inside the container.

If credentials are not configured the module is safe to import — every public
function returns None so callers can gracefully fall back to local tools.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/tasks",
]


def _credentials_dict() -> dict[str, Any] | None:
    """Return parsed credentials dict from env, or None if not set."""
    raw = os.getenv("GOOGLE_CREDENTIALS_JSON", "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("google_auth: GOOGLE_CREDENTIALS_JSON is not valid JSON")
        return None


def get_credentials():
    """
    Return a valid google.oauth2.credentials.Credentials object or None.

    Tries to load an existing token file first.  If the token is expired it is
    refreshed automatically.  If no token file exists and we have a credentials
    dict, we run the installed-app OAuth flow (non-interactive: fails if no
    browser) and save the resulting token.

    In a Docker environment you should pre-authorise once on your dev machine,
    copy the resulting google_token.json into the image / volume, and map it to
    GOOGLE_TOKEN_PATH.
    """
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        logger.warning("google_auth: google-auth libraries not installed")
        return None

    creds_dict = _credentials_dict()
    token_path = Path(os.getenv("GOOGLE_TOKEN_PATH", "/app/google_token.json"))

    creds: Credentials | None = None

    # Try loading existing token
    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), _SCOPES)
        except Exception as exc:
            logger.warning("google_auth: failed to load token file: %s", exc)

    # Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_path.write_text(creds.to_json())
        except Exception as exc:
            logger.warning("google_auth: token refresh failed: %s", exc)
            creds = None

    # First-time flow (only works if a browser / TTY is available)
    if not creds and creds_dict:
        try:
            flow = InstalledAppFlow.from_client_config(creds_dict, _SCOPES)
            creds = flow.run_local_server(port=0)
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json())
        except Exception as exc:
            logger.warning("google_auth: OAuth flow failed: %s", exc)
            return None

    return creds


def is_configured() -> bool:
    """Return True if Google credentials are available (token exists or creds JSON set)."""
    token_path = Path(os.getenv("GOOGLE_TOKEN_PATH", "/app/google_token.json"))
    creds_dict = _credentials_dict()
    return token_path.exists() or bool(creds_dict)


import os
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st
from supabase import Client, create_client

logger = logging.getLogger("ats_resume_scorer")


# --------------------------------------------------
# Load environment variables
# --------------------------------------------------

try:
    from dotenv import load_dotenv

    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(env_path)

except ImportError:
    pass


# --------------------------------------------------
# Read secrets from environment or Streamlit secrets
# --------------------------------------------------

def _secret(key: str, section: str = "supabase") -> str:
    """
    Read configuration in this order:
    1. Environment variables
    2. Streamlit secrets section
    3. Top-level Streamlit secrets
    """

    value = os.getenv(key, "")

    if value:
        return str(value).strip()

    try:
        if section in st.secrets:
            value = st.secrets[section].get(key, "")

            if value:
                return str(value).strip()

        value = st.secrets.get(key, "")

        if value:
            return str(value).strip()

    except Exception as exc:
        logger.debug("Unable to read secret %s: %s", key, exc)

    return ""


# --------------------------------------------------
# Supabase configuration
# --------------------------------------------------

SUPABASE_URL = _secret("SUPABASE_URL")
SUPABASE_ANON_KEY = _secret("SUPABASE_ANON_KEY")

OAUTH_REDIRECT_URL = (
    os.getenv("AUTH_REDIRECT_URL")
    or _secret("redirect_uri", "google_oauth")
    or "http://localhost:8501"
)


# --------------------------------------------------
# Configuration validation
# --------------------------------------------------

def _missing_config() -> Optional[str]:

    if not SUPABASE_URL:
        return "Missing SUPABASE_URL configuration."

    if not SUPABASE_ANON_KEY:
        return "Missing SUPABASE_ANON_KEY configuration."

    return None


# --------------------------------------------------
# Create cached Supabase client
# --------------------------------------------------

@st.cache_resource
def get_client() -> Optional[Client]:
    """
    Create one cached Supabase client.
    """

    if _missing_config():
        return None

    try:
        return create_client(
            SUPABASE_URL,
            SUPABASE_ANON_KEY
        )

    except Exception as exc:
        logger.exception(
            "Supabase client initialization failed: %s",
            exc
        )
        return None


def _get_configured_client():
    """
    Return a valid client or an error message.
    """

    error = _missing_config()

    if error:
        return None, error

    client = get_client()

    if client is None:
        return None, "Unable to initialize Supabase client."

    return client, None


# --------------------------------------------------
# Session response helper
# --------------------------------------------------

def _session_dict(session, user) -> Dict[str, Any]:

    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "user_id": user.id,
        "email": user.email,
    }


# --------------------------------------------------
# Sign in with email and password
# --------------------------------------------------

def sign_in_with_password(
    email: str,
    password: str
) -> Dict[str, Any]:

    client, error = _get_configured_client()

    if error:
        return {"error": error}

    try:
        response = client.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        if not response.session or not response.user:
            return {"error": "Invalid email or password."}

        return _session_dict(
            response.session,
            response.user
        )

    except Exception as exc:
        logger.exception("Sign-in failed: %s", exc)
        return {"error": _humanize(exc)}


# --------------------------------------------------
# Sign up with email and password
# --------------------------------------------------

def sign_up_with_password(
    email: str,
    password: str
) -> Dict[str, Any]:

    client, error = _get_configured_client()

    if error:
        return {"error": error}

    try:
        response = client.auth.sign_up({
            "email": email,
            "password": password
        })

        if response.session and response.user:
            return _session_dict(
                response.session,
                response.user
            )

        if response.user:
            return {
                "pending_confirmation": True,
                "email": email
            }

        return {"error": "Sign-up failed."}

    except Exception as exc:
        logger.exception("Sign-up failed: %s", exc)
        return {"error": _humanize(exc)}


# --------------------------------------------------
# Google OAuth URL
# --------------------------------------------------

def google_oauth_url() -> Dict[str, Any]:

    client, error = _get_configured_client()

    if error:
        return {"error": error}

    try:
        response = client.auth.sign_in_with_oauth({
            "provider": "google",
            "options": {
                "redirect_to": OAUTH_REDIRECT_URL
            }
        })

        return {"url": response.url}

    except Exception as exc:
        logger.exception(
            "Google OAuth URL generation failed: %s",
            exc
        )
        return {"error": _humanize(exc)}


# --------------------------------------------------
# Exchange OAuth authorization code for session
# --------------------------------------------------

def exchange_code_for_session(
    auth_code: str
) -> Dict[str, Any]:
    """
    Exchange OAuth authorization code for a session.
    """

    client, error = _get_configured_client()

    if error:
        return {"error": error}

    if not auth_code:
        return {"error": "Missing OAuth authorization code."}

    try:
        # FIX: Pass a dictionary instead of a string.
        response = client.auth.exchange_code_for_session({
            "auth_code": auth_code
        })

        if not response.session or not response.user:
            return {
                "error": "OAuth exchange returned no session."
            }

        return _session_dict(
            response.session,
            response.user
        )

    except Exception as exc:
        logger.exception(
            "OAuth code exchange failed: %s",
            exc
        )
        return {"error": _humanize(exc)}


# --------------------------------------------------
# Sign out
# --------------------------------------------------

def sign_out() -> None:

    client, error = _get_configured_client()

    if error:
        logger.warning(error)
        return

    try:
        client.auth.sign_out()

    except Exception as exc:
        logger.exception("Sign-out failed: %s", exc)


# --------------------------------------------------
# Convert technical errors into user-friendly messages
# --------------------------------------------------

def _humanize(exc: Exception) -> str:

    message = str(exc)
    lower_message = message.lower()

    if (
        "invalid_grant" in lower_message
        or "invalid login" in lower_message
        or "invalid_credentials" in lower_message
    ):
        return "Wrong email or password."

    if (
        "user already registered" in lower_message
        or "already been registered" in lower_message
    ):
        return (
            "An account with this email already exists. "
            "Please try signing in."
        )

    if "password should be at least" in lower_message:
        return (
            "Password is too short. "
            "Supabase requires at least 6 characters by default."
        )

    if "email not confirmed" in lower_message:
        return "Please confirm your email before signing in."

    return message

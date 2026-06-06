from __future__ import annotations

from dataclasses import dataclass

import requests


TOKEN_URL = "https://api.mercadolibre.com/oauth/token"


@dataclass(slots=True)
class OAuthTokens:
    access_token: str = ""
    refresh_token: str = ""


def build_auth_headers(access_token: str) -> dict[str, str]:
    if not access_token:
        return {}
    return {"Authorization": f"Bearer {access_token}"}


def refresh_access_token(
    app_id: str,
    client_secret: str,
    refresh_token: str,
    redirect_uri: str,
    timeout: int = 15,
) -> OAuthTokens:
    if not all([app_id, client_secret, refresh_token, redirect_uri]):
        raise ValueError("Missing OAuth configuration for token refresh.")

    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "client_id": app_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "redirect_uri": redirect_uri,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    return OAuthTokens(
        access_token=payload.get("access_token", ""),
        refresh_token=payload.get("refresh_token", refresh_token),
    )

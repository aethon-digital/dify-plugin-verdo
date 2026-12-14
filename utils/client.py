"""HTTP client for the Verdo API.

Every request goes to one fixed HTTPS host (verdo.ink), carries the API key only in the
X-Api-Key header, and times out after 15 seconds. Errors become plain sentences for the
agent: Verdo's own message when it sends one, never a stack trace and never the key.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import requests

BASE_URL = "https://verdo.ink/api"
TIMEOUT_SECONDS = 15
USER_AGENT = "dify-plugin-verdo/0.0.1"
MAX_MESSAGE_LENGTH = 500


class VerdoError(Exception):
    """A failed Verdo call, carrying a message that is safe to show the user."""

    def __init__(self, message: str, status: int | None = None, body: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.body = body or {}


def _fallback_message(status: int) -> str:
    if status == 401:
        return "Verdo rejected the API key. Check it in Verdo under Settings > API keys."
    if status == 403:
        return "Verdo refused this request for this API key or workspace."
    if status == 404:
        return "No decision with that ID in this workspace."
    if status == 429:
        return "Verdo's API limit for this workspace was reached. Try again later."
    if status >= 500:
        return f"Verdo had a problem (HTTP {status}). Try again in a few minutes."
    return f"Verdo could not complete the request (HTTP {status})."


class VerdoClient:
    def __init__(self, api_key: str, session: requests.Session | None = None):
        key = (api_key or "").strip()
        if not key:
            raise VerdoError("Add a Verdo API key to this plugin's credentials.")
        self._key = key
        self._session = session or requests.Session()
        self._session.headers.update({
            "X-Api-Key": key,
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })

    @staticmethod
    def decision_path(prefix: str, decision_id: str, suffix: str = "") -> str:
        ident = (decision_id or "").strip()
        if not ident:
            raise VerdoError("Give the decision's ID, for example the id that create_decision returned.")
        return f"{prefix}/{quote(ident, safe='')}{suffix}"

    def _safe(self, text: str) -> str:
        text = " ".join(str(text).split())[:MAX_MESSAGE_LENGTH]
        return text.replace(self._key, "[redacted]")

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        allow_status: tuple[int, ...] = (),
    ) -> tuple[int, dict[str, Any]]:
        """Send one request. Returns (status, JSON body) for 2xx and for any status in allow_status."""
        clean_params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        try:
            response = self._session.request(
                method,
                f"{BASE_URL}{path}",
                params=clean_params or None,
                json=body,
                timeout=TIMEOUT_SECONDS,
            )
        except requests.Timeout:
            raise VerdoError("Verdo did not answer within 15 seconds. Try again.") from None
        except requests.RequestException:
            raise VerdoError("Could not reach Verdo. Check the network and try again.") from None

        status = response.status_code
        try:
            data = response.json()
        except (ValueError, json.JSONDecodeError):
            data = {}
        if not isinstance(data, dict):
            data = {"data": data}

        if 200 <= status < 300 or status in allow_status:
            return status, data

        # A 404 on a decision route means the ID is unknown in this workspace; say exactly that.
        if status == 404:
            raise VerdoError(_fallback_message(404), status, data)
        server_message = data.get("message") if isinstance(data.get("message"), str) else None
        if status == 401:
            raise VerdoError(_fallback_message(401), status, data)
        raise VerdoError(self._safe(server_message) if server_message else _fallback_message(status), status, data)

"""Shared plumbing for the Verdo tools: one client per call and errors as plain text."""

from __future__ import annotations

from collections.abc import Callable, Generator, Mapping
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from utils.client import VerdoClient, VerdoError

Result = tuple[str, Mapping[str, Any] | list]


def run(tool: Tool, action: Callable[[VerdoClient], Result]) -> Generator[ToolInvokeMessage, None, None]:
    """Yield a one-line summary and the full response, or a plain-text error."""
    try:
        client = VerdoClient(tool.runtime.credentials.get("api_key", ""))
        summary, payload = action(client)
    except VerdoError as e:
        yield tool.create_text_message(f"Verdo error: {e.message}")
        return
    yield tool.create_text_message(summary)
    yield tool.create_json_message(payload)

"""Parsing helpers for Dify tool parameters, which arrive as scalars."""

from __future__ import annotations

import json
import re
from typing import Any

from utils.client import VerdoError

MIN_OPTIONS = 2
MAX_OPTIONS = 10
MAX_TITLE_LENGTH = 140


def text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def split_list(value: Any) -> list[str]:
    """Split a list parameter.

    Accepts a JSON array ('["A", "B"]'), one item per line, or comma-separated items. When the
    value has line breaks, each line is one item and commas inside a line are kept, so an option
    like "Yes, ship it" survives.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        items = [text(v) for v in value]
    else:
        raw = str(value).strip()
        items = None
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None
            if isinstance(parsed, list):
                items = [text(v) for v in parsed]
        if items is None:
            items = re.split(r"\r?\n", raw) if re.search(r"\r?\n", raw) else raw.split(",")
    return [item.strip() for item in items if item and item.strip()]


def parse_options(value: Any) -> list[str]:
    options = split_list(value)
    if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
        raise VerdoError(
            f"Give {MIN_OPTIONS} to {MAX_OPTIONS} options, one per line or separated by commas "
            f"(got {len(options)})."
        )
    return options


def check_title(value: Any, *, required: bool) -> str:
    title = text(value)
    if required and not title:
        raise VerdoError("Give the question to decide.")
    if len(title) > MAX_TITLE_LENGTH:
        raise VerdoError(f"Shorten the question to {MAX_TITLE_LENGTH} characters or fewer.")
    return title


def bounded_int(value: Any, name: str, low: int, high: int) -> int | None:
    if value is None or text(value) == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise VerdoError(f"{name} must be a whole number from {low} to {high}.") from None
    if not number.is_integer() or not low <= number <= high:
        raise VerdoError(f"{name} must be a whole number from {low} to {high}.")
    return int(number)

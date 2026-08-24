"""Output & formatting helpers. No API logic here."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import NoReturn


def _err(msg: str) -> None:
    """Print a warning/notice to stderr."""
    print(msg, file=sys.stderr)


def _die(msg: str, code: int = 1) -> NoReturn:
    """Print an error to stderr and exit."""
    print(msg, file=sys.stderr)
    sys.exit(code)


def _output_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def _truncate(text: str | None, max_len: int = 40) -> str:
    if not text:
        return "---"
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def _fmt_pct(value: float | None) -> str:
    """Format a 0..1 rate as percentage."""
    if value is None:
        return "---"
    return f"{value * 100:.1f}%"


def _fmt_dt(iso: str | None) -> str:
    """Format an ISO timestamp as 'YYYY-MM-DD HH:MM' (best effort)."""
    if not iso:
        return "---"
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso

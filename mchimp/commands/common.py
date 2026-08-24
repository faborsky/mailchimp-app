"""Helpers shared across command modules. No shared mutable state."""

from __future__ import annotations

import argparse
import os

from mchimp.formatting import _die


def read_html_file(path: str) -> str:
    """Read an HTML file; dies on missing or empty file."""
    filepath = os.path.expanduser(path)
    if not os.path.exists(filepath):
        _die(f"ERROR: File not found: {filepath}")
    with open(filepath, encoding="utf-8") as f:
        html = f.read()
    if not html.strip():
        _die("ERROR: HTML file is empty.")
    return html


def parse_folder_id(args: argparse.Namespace) -> int | None:
    """--folder-id flag → int (or None); dies cleanly on non-numeric input."""
    raw = getattr(args, "folder_id", None)
    if not raw:
        return None
    if not str(raw).isdigit():
        _die(f"ERROR: --folder-id must be numeric, got '{raw}' "
             f"(list folders with the 'folders' command).")
    return int(raw)

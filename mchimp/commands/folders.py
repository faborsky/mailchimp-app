"""Folder listings: campaign, template and File Manager folders — the ids
that campaign-create/template-upload/image-upload --folder-id expect."""

from __future__ import annotations

import argparse
from typing import Any

from mchimp import api
from mchimp.formatting import _output_json

FOLDER_ENDPOINTS = {
    "campaign": "/campaign-folders",
    "template": "/template-folders",
    "file": "/file-manager/folders",
}


def _fetch_folders(kind: str) -> list[dict[str, Any]]:
    folders = api.paginate(FOLDER_ENDPOINTS[kind], "folders")
    return [{
        "id": f.get("id"),
        "name": f.get("name", ""),
        # campaign/template folders report "count", File Manager "file_count"
        "count": f.get("count", f.get("file_count", 0)),
    } for f in folders]


def cmd_folders(args: argparse.Namespace) -> None:
    """List folders (campaign/template/file); default shows all three kinds."""
    kinds = [args.type] if args.type else list(FOLDER_ENDPOINTS)
    result = {kind: _fetch_folders(kind) for kind in kinds}
    if args.json:
        _output_json(result)
        return
    for kind in kinds:
        rows = result[kind]
        print(f"{kind.capitalize()} folders ({len(rows)}):")
        if not rows:
            print("  (none)")
        for r in rows:
            print(f"  {str(r['id']):>10}  {r['name']}  ({r['count']} items)")
        print()

"""File Manager: image upload (single + HTML batch) and file listing."""

from __future__ import annotations

import argparse
import base64
import os
import re

from mchimp import api
from mchimp.commands.common import parse_folder_id
from mchimp.formatting import _die, _err, _fmt_dt, _output_json, _truncate


def upload_image(filepath: str, folder_id: int | None = None) -> dict[str, str]:
    """Upload an image to File Manager. Returns {id, name, full_size_url}."""
    filepath = os.path.expanduser(filepath)
    if not os.path.exists(filepath):
        _die(f"ERROR: Image file not found: {filepath}")

    with open(filepath, "rb") as f:
        file_data = base64.b64encode(f.read()).decode("ascii")

    payload: dict = {"name": os.path.basename(filepath), "file_data": file_data}
    if folder_id is not None:
        payload["folder_id"] = folder_id

    result = api.api_post("/file-manager/files", payload)
    return {
        "id": str(result.get("id", "")),
        "name": result.get("name", os.path.basename(filepath)),
        "full_size_url": result.get("full_size_url", ""),
    }


def process_html_images(html: str, images_dir: str, folder_id: int | None = None) -> str:
    """Find relative image src paths in HTML, upload them, replace with URLs."""
    images_dir = os.path.expanduser(images_dir)
    if not os.path.isdir(images_dir):
        _die(f"ERROR: Images directory not found: {images_dir}")

    src_pattern = re.compile(r'(src=["\'])([^"\']+)(["\'])')
    uploaded: dict[str, str] = {}

    def replace_src(match: re.Match[str]) -> str:
        prefix, src, suffix = match.group(1), match.group(2), match.group(3)
        # Skip absolute URLs, data URIs, and Mailchimp merge tags
        if src.startswith(("http://", "https://", "data:", "*|")):
            return match.group(0)
        if src in uploaded:
            return f"{prefix}{uploaded[src]}{suffix}"
        local_path = os.path.join(images_dir, src)
        if not os.path.exists(local_path):
            _err(f"WARNING: Image not found, skipping: {local_path}")
            return match.group(0)
        info = upload_image(local_path, folder_id)
        uploaded[src] = info["full_size_url"]
        print(f"  Uploaded: {src} -> {info['full_size_url']}")
        return f"{prefix}{info['full_size_url']}{suffix}"

    result = src_pattern.sub(replace_src, html)
    print(f"  Total: {len(uploaded)} image(s) uploaded." if uploaded
          else "  No relative images found in HTML.")
    return result


def cmd_image_upload(args: argparse.Namespace) -> None:
    """Upload a single image to File Manager (direct write)."""
    info = upload_image(args.file, parse_folder_id(args))
    if args.json:
        _output_json(info)
    else:
        print("Image uploaded successfully.")
        print(f"  File ID: {info['id']}")
        print(f"  Name: {info['name']}")
        print(f"  URL: {info['full_size_url']}")


def cmd_files(args: argparse.Namespace) -> None:
    """List File Manager files (read-only)."""
    data = api.api_get("/file-manager/files", {
        "count": args.count,
        "sort_field": "added_date",
        "sort_dir": "DESC",
        "fields": "files.id,files.name,files.type,files.size,files.full_size_url,files.created_at,total_items",
    })
    files = data.get("files", [])
    rows = [{
        "id": f.get("id"), "name": f.get("name", ""), "type": f.get("type", ""),
        "size_kb": round((f.get("size", 0) or 0) / 1024, 1),
        "created_at": f.get("created_at", ""), "url": f.get("full_size_url", ""),
    } for f in files]
    if args.json:
        _output_json(rows)
        return
    print(f"File Manager — {len(rows)} newest files (total {data.get('total_items', '?')}):")
    print(f"{'Name':<40} {'Type':<6} {'KB':>8} {'Created':<17} URL")
    print("-" * 110)
    for r in rows:
        print(f"{_truncate(r['name'], 40):<40} {r['type']:<6} {r['size_kb']:>8} "
              f"{_fmt_dt(r['created_at']):<17} {r['url']}")

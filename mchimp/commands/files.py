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


# Relative image references that end up in an email: <img src>, the legacy
# `background=` table/td attribute, and CSS `url(...)` (inline style or
# <style> block, e.g. a CTA button background-image).
_ATTR_IMG = re.compile(r'(\b(?:src|background)\s*=\s*(["\']))([^"\']+)(\2)', re.IGNORECASE)
_CSS_URL = re.compile(r'(url\(\s*(["\']?))([^"\')]+?)(\2\s*\))', re.IGNORECASE)
_SKIP_PREFIXES = ("http://", "https://", "//", "data:", "cid:", "*|", "#", "mailto:")
# Only image files are ever uploaded: a template referencing ../../contract.pdf
# must not publish that document on Mailchimp's public CDN.
_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp")


def _local_image(ref: str, root: str) -> str | None:
    """Map an HTML image reference to a real file INSIDE `root` (the
    --images-dir, already realpath'd). Remote/merge-tag refs → None silently;
    absolute paths, escapes out of `root` (../, symlinks), non-image files
    and missing files → None with a warning on stderr."""
    if ref.lower().startswith(_SKIP_PREFIXES):
        return None
    if os.path.isabs(ref) or ref.startswith("~"):
        _err(f"WARNING: Absolute image path refused, skipping: {ref}")
        return None
    real = os.path.realpath(os.path.join(root, ref))
    if os.path.commonpath([real, root]) != root:
        _err(f"WARNING: Image path outside --images-dir refused, skipping: {ref}")
        return None
    if not real.lower().endswith(_IMAGE_EXTS):
        _err(f"WARNING: Not an image file ({', '.join(_IMAGE_EXTS)}), skipping: {ref}")
        return None
    if not os.path.isfile(real):
        _err(f"WARNING: Image not found, skipping: {real}")
        return None
    return real


def _images_root(images_dir: str) -> str:
    images_dir = os.path.expanduser(images_dir)
    if not os.path.isdir(images_dir):
        _die(f"ERROR: Images directory not found: {images_dir}")
    return os.path.realpath(images_dir)


def find_html_images(html: str, images_dir: str) -> list[str]:
    """Local image files the HTML would upload — no network (for dry-run plans)."""
    root = _images_root(images_dir)
    found: list[str] = []
    for rx in (_ATTR_IMG, _CSS_URL):
        for m in rx.finditer(html):
            path = _local_image(m.group(3).strip(), root)
            if path and path not in found:
                found.append(path)
    return found


def process_html_images(html: str, images_dir: str, folder_id: int | None = None) -> str:
    """Upload every relative image referenced by the HTML (src=, background=,
    CSS url(...)) to File Manager and rewrite the references to CDN URLs.

    Only image files inside `images_dir` are uploaded (see _local_image).
    Progress goes to stderr so `--json` stdout stays parseable.
    """
    root = _images_root(images_dir)

    uploaded: dict[str, str] = {}

    def _resolve(ref: str) -> str | None:
        if ref in uploaded:
            return uploaded[ref]
        local_path = _local_image(ref, root)
        if local_path is None:
            return None
        info = upload_image(local_path, folder_id)
        uploaded[ref] = info["full_size_url"]
        _err(f"  Uploaded: {ref} -> {info['full_size_url']}")
        return info["full_size_url"]

    def _replace(match: re.Match[str]) -> str:
        url = _resolve(match.group(3).strip())
        if url is None:
            return match.group(0)
        return f"{match.group(1)}{url}{match.group(4)}"

    result = _CSS_URL.sub(_replace, _ATTR_IMG.sub(_replace, html))
    _err(f"  Total: {len(uploaded)} image(s) uploaded." if uploaded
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

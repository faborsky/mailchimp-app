"""Template commands: list, upload, update, delete."""

from __future__ import annotations

import argparse
import os

from mchimp import api
from mchimp.commands.common import parse_folder_id, read_html_file
from mchimp.commands.files import find_html_images, process_html_images
from mchimp.formatting import _die, _err, _fmt_dt, _output_json, _truncate


def cmd_templates(args: argparse.Namespace) -> None:
    """List user templates (read-only)."""
    data = api.api_get("/templates", {
        "count": args.count,
        "type": "user",
        "sort_field": "date_edited",
        "sort_dir": "DESC",
        "fields": "templates.id,templates.name,templates.date_edited,templates.date_created,total_items",
    })
    rows = [{
        "template_id": t.get("id"),
        "name": t.get("name", ""),
        "date_created": t.get("date_created", ""),
        "date_edited": t.get("date_edited", ""),
    } for t in data.get("templates", [])]
    if args.json:
        _output_json(rows)
        return
    print(f"Templates — {len(rows)} newest (total {data.get('total_items', '?')}):")
    print(f"{'Name':<50} {'ID':>10} {'Edited':<17}")
    print("-" * 79)
    for r in rows:
        print(f"{_truncate(r['name'], 50):<50} {r['template_id']:>10} {_fmt_dt(r['date_edited']):<17}")


def cmd_template_upload(args: argparse.Namespace) -> None:
    """Upload HTML file as a NEW template (direct write)."""
    html = read_html_file(args.file)
    if args.images_dir:
        _err("Processing images...")
        html = process_html_images(html, args.images_dir, parse_folder_id(args))

    result = api.api_post("/templates", {"name": args.name, "html": html})
    output = {"template_id": result.get("id"), "name": result.get("name", args.name),
              "status": "created"}
    if args.json:
        _output_json(output)
    else:
        print("Template uploaded successfully.")
        print(f"  Template ID: {output['template_id']}")
        print(f"  Name: {output['name']}")


def cmd_template_update(args: argparse.Namespace) -> None:
    """Replace an existing template's HTML and/or name."""
    if not args.file and not args.name:
        _die("ERROR: pass --file and/or --name — nothing to update.")
    patch: dict = {}
    html = read_html_file(args.file) if args.file else None
    # Images are listed in the plan but uploaded only after --confirm:
    # a dry-run must not publish anything on the CDN.
    images = find_html_images(html, args.images_dir) if html and args.images_dir else []
    if args.name:
        patch["name"] = args.name

    plan = (f"  PATCH /templates/{args.template_id}\n"
            f"    New HTML: {args.file or '(unchanged)'}\n"
            + (f"    Images to upload ({len(images)}): "
               + ", ".join(os.path.basename(p) for p in images) + "\n" if images else "")
            + f"    New name: {args.name or '(unchanged)'}\n"
            f"    ⚠ Draft campaigns built on this template keep their own copy —\n"
            f"      re-apply the template to refresh them.")
    if not api.gate(args, plan):
        return
    if html is not None:
        if args.images_dir:
            html = process_html_images(html, args.images_dir, parse_folder_id(args))
        patch["html"] = html
    result = api.api_patch(f"/templates/{args.template_id}", patch)
    output = {"template_id": result.get("id"), "name": result.get("name", ""),
              "status": "updated"}
    if args.json:
        _output_json(output)
    else:
        print(f"Template {output['template_id']} updated ({output['name']!r}).")


def cmd_template_delete(args: argparse.Namespace) -> None:
    """Delete a template (campaigns already built from it are unaffected)."""
    plan = f"  DELETE /templates/{args.template_id}"
    if not api.gate(args, plan):
        return
    api.api_delete(f"/templates/{args.template_id}")
    output = {"template_id": args.template_id, "status": "deleted"}
    if args.json:
        _output_json(output)
    else:
        print(f"Template {args.template_id} deleted.")

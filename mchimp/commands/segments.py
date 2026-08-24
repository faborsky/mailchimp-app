"""Segment CRUD + static-segment membership.

CAREFUL: tags ARE static segments. segment-create --static creates a tag;
segment-delete on a static segment deletes that tag from every member
(hence the --force requirement there). Saved (condition-based) segments
re-evaluate automatically and are safe to recreate.
"""

from __future__ import annotations

import argparse
from typing import Any

from mchimp import api
from mchimp.commands.targeting import build_segment_from_args
from mchimp.formatting import _die, _output_json
from mchimp.segmentation import describe_segment_opts


def _get_segment(list_id: str, segment_id: str) -> dict[str, Any]:
    return api.api_get(f"/lists/{list_id}/segments/{segment_id}")


def _split_emails(raw: str | None) -> list[str]:
    return [e.strip() for e in (raw or "").split(",") if e.strip()]


def _condition_flags_used(args: argparse.Namespace) -> bool:
    return any([getattr(args, "tag", None), getattr(args, "not_tag", None),
                getattr(args, "group", None), getattr(args, "not_group", None)])


def cmd_segment_create(args: argparse.Namespace) -> None:
    """Create a segment: --static (= a new TAG, optionally pre-filled with
    members) or condition flags (--tag/--group…, a saved segment)."""
    if args.static and _condition_flags_used(args):
        _die("ERROR: --static cannot be combined with condition flags "
             "(--tag/--not-tag/--group/--not-group).")
    if not args.static and not _condition_flags_used(args):
        _die("ERROR: pass --static (new tag) or condition flags "
             "(--tag/--not-tag/--group/--not-group) for a saved segment.")
    if args.email and not args.static:
        _die("ERROR: --email only makes sense with --static (initial members).")

    list_id = api.resolve_audience(args.audience)
    body: dict[str, Any] = {"name": args.name}
    if args.static:
        emails = _split_emails(args.email)
        body["static_segment"] = emails
        detail = (f"    Type: STATIC segment — this creates a new TAG {args.name!r}\n"
                  f"    Initial members: {len(emails)}"
                  + (f" ({', '.join(emails)})" if emails else " (empty)"))
    else:
        segment_opts = build_segment_from_args(args, list_id)
        if "saved_segment_id" in (segment_opts or {}):
            _die("ERROR: --segment is not valid here — conditions only.")
        body["options"] = segment_opts
        detail = (f"    Type: saved segment (auto-updating)\n"
                  f"    Conditions: {describe_segment_opts(segment_opts)}")

    plan = (f"  POST /lists/{list_id}/segments\n"
            f"    Name: {args.name}\n"
            f"{detail}")
    if not api.gate(args, plan):
        return

    result = api.api_post(f"/lists/{list_id}/segments", body)
    output = {"segment_id": result.get("id"), "name": result.get("name", args.name),
              "type": result.get("type", ""), "member_count": result.get("member_count", 0)}
    if args.json:
        _output_json(output)
    else:
        print(f"Segment created: {output['name']!r} (id {output['segment_id']}, "
              f"type {output['type']}, {output['member_count']} members).")


def cmd_segment_update(args: argparse.Namespace) -> None:
    """Rename a segment and/or replace a saved segment's conditions."""
    if not args.name and not _condition_flags_used(args):
        _die("ERROR: pass --name and/or condition flags — nothing to update.")

    list_id = api.resolve_audience(args.audience)
    current = _get_segment(list_id, args.segment_id)
    if _condition_flags_used(args) and current.get("type") == "static":
        _die("ERROR: static segments (tags) have no conditions to update — "
             "manage membership with segment-members-add/remove.")

    body: dict[str, Any] = {}
    if args.name:
        body["name"] = args.name
    segment_opts = None
    if _condition_flags_used(args):
        segment_opts = build_segment_from_args(args, list_id)
        body["options"] = segment_opts

    plan = (f"  PATCH /lists/{list_id}/segments/{args.segment_id}\n"
            f"    Current: {current.get('name', '')!r} (type {current.get('type', '')}, "
            f"{current.get('member_count', 0)} members)\n"
            f"    New name: {args.name or '(unchanged)'}\n"
            f"    New conditions: "
            f"{describe_segment_opts(segment_opts) if segment_opts else '(unchanged)'}")
    if not api.gate(args, plan):
        return

    result = api.api_patch(f"/lists/{list_id}/segments/{args.segment_id}", body)
    output = {"segment_id": result.get("id"), "name": result.get("name", ""),
              "type": result.get("type", ""), "status": "updated"}
    if args.json:
        _output_json(output)
    else:
        print(f"Segment {output['segment_id']} updated ({output['name']!r}).")


def cmd_segment_delete(args: argparse.Namespace) -> None:
    """Delete a segment. STATIC segments are tags — deleting one removes the
    tag from every member, so it needs --force on top of --confirm."""
    list_id = api.resolve_audience(args.audience)
    seg = _get_segment(list_id, args.segment_id)
    is_static = seg.get("type") == "static"
    if is_static and not args.force:
        _die(f"ERROR: Segment {seg.get('name', '')!r} is STATIC — it is a TAG. "
             f"Deleting it removes the tag from all {seg.get('member_count', 0)} "
             f"member(s), irreversibly. Pass --force (with --confirm) if you "
             f"really mean it.")

    warning = ("    ⚠ STATIC segment = TAG — deleting removes the tag from all members!\n"
               if is_static else "")
    plan = (f"  DELETE /lists/{list_id}/segments/{args.segment_id}\n"
            f"{warning}"
            f"    Segment: {seg.get('name', '')!r} (type {seg.get('type', '')}, "
            f"{seg.get('member_count', 0)} members)")
    if not api.gate(args, plan):
        return

    api.api_delete(f"/lists/{list_id}/segments/{args.segment_id}")
    output = {"segment_id": args.segment_id, "name": seg.get("name", ""),
              "status": "deleted"}
    if args.json:
        _output_json(output)
    else:
        print(f"Segment {args.segment_id} ({seg.get('name', '')!r}) deleted.")


def _segment_members_change(args: argparse.Namespace, add: bool) -> None:
    emails = _split_emails(args.email)
    if not emails:
        _die("ERROR: pass --email with one or more comma-separated addresses.")
    list_id = api.resolve_audience(args.audience)
    seg = _get_segment(list_id, args.segment_id)
    if seg.get("type") != "static":
        _die(f"ERROR: Segment {seg.get('name', '')!r} is type "
             f"'{seg.get('type', '')}' — membership can only be edited on "
             f"STATIC segments (tags). Saved segments update from their conditions.")

    verb = "ADD to" if add else "REMOVE from"
    plan = (f"  POST /lists/{list_id}/segments/{args.segment_id}\n"
            f"    Segment: {seg.get('name', '')!r} ({seg.get('member_count', 0)} members)\n"
            f"    {verb} segment: {len(emails)} member(s) — {', '.join(emails)}")
    if not api.gate(args, plan):
        return

    key = "members_to_add" if add else "members_to_remove"
    result = api.api_post(f"/lists/{list_id}/segments/{args.segment_id}", {key: emails})
    errors = result.get("errors", [])
    output = {
        "segment_id": args.segment_id,
        "added": result.get("total_added", 0),
        "removed": result.get("total_removed", 0),
        "error_count": result.get("error_count", len(errors)),
        "errors": errors,
    }
    if args.json:
        _output_json(output)
        return
    action = "added" if add else "removed"
    count = output["added"] if add else output["removed"]
    print(f"Segment {args.segment_id}: {count} member(s) {action}.")
    for e in errors:
        print(f"  ERROR: {', '.join(e.get('email_addresses', []))} — {e.get('error', '')}")


def cmd_segment_members_add(args: argparse.Namespace) -> None:
    """Bulk-add members to a static segment (tag)."""
    _segment_members_change(args, add=True)


def cmd_segment_members_remove(args: argparse.Namespace) -> None:
    """Bulk-remove members from a static segment (tag)."""
    _segment_members_change(args, add=False)

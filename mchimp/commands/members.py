"""Member commands — export, lookup, tagging, add, archive.

The bulk `members` export is READ-ONLY and used for base-growth tracking
and subscriber → customer attribution. Output contains e-mail addresses
(PII) — keep local, don't commit. It deliberately DROPS merge_fields
(which include the signed PREFTOKEN).
"""

from __future__ import annotations

import argparse
from collections import Counter
from typing import Any

from mchimp import api
from mchimp.formatting import _die, _fmt_dt, _fmt_pct, _output_json

MEMBER_FIELDS = (
    "members.email_address,members.status,members.timestamp_opt,members.tags,total_items"
)


def _shape_member(m: dict[str, Any]) -> dict[str, Any]:
    """Reduce a raw Mailchimp member to the fields we care about.

    Deliberately DROPS merge_fields (which include the signed PREFTOKEN) — the
    export is for base/attribution analysis, not for leaking tokens.
    """
    return {
        "email": m.get("email_address", ""),
        "status": m.get("status", ""),
        "opt_in": m.get("timestamp_opt") or None,
        "tags": [t.get("name", "") for t in (m.get("tags") or [])],
    }


def _fetch_all_members(list_id: str, page_fn=None, page_size: int = 1000) -> list[dict[str, Any]]:
    """Fetch ALL raw members, paginating past Mailchimp's 1000-row cap."""
    return api.paginate(
        f"/lists/{list_id}/members", "members",
        {"fields": MEMBER_FIELDS}, page_fn=page_fn, page_size=page_size,
    )


def _filter_by_tag(members: list[dict[str, Any]], tag: str | None) -> list[dict[str, Any]]:
    """Keep only shaped members carrying `tag` (None = no filter)."""
    if not tag:
        return members
    return [m for m in members if tag in m.get("tags", [])]


def cmd_members(args: argparse.Namespace) -> None:
    """List audience members (read-only) with opt-in date + tags."""
    list_id = api.resolve_audience(args.audience)
    shaped = [_shape_member(m) for m in _fetch_all_members(list_id)]
    shaped = _filter_by_tag(shaped, args.tag)

    if args.json:
        _output_json({"count": len(shaped), "members": shaped})
        return

    tag_counts = Counter(t for m in shaped for t in m["tags"])
    label = f" (tag: {args.tag})" if args.tag else ""
    print(f"Members: {len(shaped)}{label}")
    if tag_counts:
        print("Tag breakdown:")
        for t, c in tag_counts.most_common(20):
            print(f"  {c:>6}  {t}")
    print("\nUse --json for the full list incl. opt-in dates (timestamp_opt).\n"
          "Output contains e-mail addresses (PII) — keep local, do not commit.")


def cmd_member_get(args: argparse.Namespace) -> None:
    """Look up one member by email — in one audience or across all."""
    if args.activity and not args.audience:
        _die("ERROR: --activity requires --audience.")
    if args.audience:
        list_id = api.resolve_audience(args.audience)
        m = api.api_get(f"/lists/{list_id}/members/{api.subscriber_hash(args.email)}")
        matches = [(args.audience, m)]
    else:
        found = api.api_get("/search-members", {"query": args.email})
        members = found.get("exact_matches", {}).get("members", [])
        if not members:
            _die(f"No member found for '{args.email}'.")
        matches = [(m.get("list_id", ""), m) for m in members]

    rows = []
    for list_ref, m in matches:
        row = {
            "email": m.get("email_address", ""),
            "audience": list_ref,
            "status": m.get("status", ""),
            "opt_in": m.get("timestamp_opt") or None,
            "last_changed": m.get("last_changed", ""),
            "member_rating": m.get("member_rating"),
            "avg_open_rate": m.get("stats", {}).get("avg_open_rate"),
            "avg_click_rate": m.get("stats", {}).get("avg_click_rate"),
            "tags": [t.get("name", "") for t in (m.get("tags") or [])],
        }
        rows.append(row)

    if args.activity:
        list_id = api.resolve_audience(args.audience)
        feed = api.api_get(
            f"/lists/{list_id}/members/{api.subscriber_hash(args.email)}/activity-feed",
            {"count": 20},
        )
        rows[0]["activity"] = [{
            "type": a.get("activity_type", ""),
            "time": a.get("created_at_timestamp", ""),
        } for a in feed.get("activity", [])]

    if args.json:
        _output_json(rows)
        return
    for r in rows:
        print(f"{r['email']} — audience {r['audience']}")
        print(f"  Status: {r['status']}   Rating: {r['member_rating']}")
        print(f"  Opt-in: {_fmt_dt(r['opt_in'])}   Last change: {_fmt_dt(r['last_changed'])}")
        if r["avg_open_rate"] is not None or r["avg_click_rate"] is not None:
            print(f"  Avg open: {_fmt_pct(r['avg_open_rate'])}   "
                  f"Avg click: {_fmt_pct(r['avg_click_rate'])}")
        print(f"  Tags: {', '.join(r['tags']) or '(none)'}")
        for a in r.get("activity", []):
            print(f"    {a['time']}  {a['type']}")


def cmd_member_tag(args: argparse.Namespace) -> None:
    """Add (or with --remove, remove) tag(s) on member(s)."""
    list_id = api.resolve_audience(args.audience)
    emails = [e.strip() for e in args.email.split(",") if e.strip()]
    status = "inactive" if args.remove else "active"
    action = "REMOVE from" if args.remove else "ADD to"

    plan = (f"  POST /lists/{list_id}/members/<hash>/tags — {len(emails)} member(s)\n"
            f"    Tags to {action} members: {', '.join(args.tag)}\n"
            f"    Members: {', '.join(emails)}")
    if not api.gate(args, plan):
        return

    body = {"tags": [{"name": t, "status": status} for t in args.tag]}
    for email in emails:
        api.api_post(f"/lists/{list_id}/members/{api.subscriber_hash(email)}/tags", body)

    output = {"audience": args.audience, "emails": emails, "tags": args.tag,
              "action": "removed" if args.remove else "added"}
    if args.json:
        _output_json(output)
    else:
        print(f"Tags {output['action']}: {', '.join(args.tag)} — {len(emails)} member(s).")


def cmd_member_add(args: argparse.Namespace) -> None:
    """Add a member to an audience (upsert; never downgrades existing status)."""
    list_id = api.resolve_audience(args.audience)
    merge_fields = {}
    for pair in args.merge or []:
        if "=" not in pair:
            _die(f"ERROR: --merge expects KEY=value, got '{pair}'")
        key, value = pair.split("=", 1)
        merge_fields[key.strip().upper()] = value.strip()

    plan = (f"  PUT /lists/{list_id}/members/<hash>\n"
            f"    Email: {args.email}\n"
            f"    Status if new: {args.status}"
            + (f"\n    Merge fields: {merge_fields}" if merge_fields else "")
            + (f"\n    Tags: {', '.join(args.tag)}" if args.tag else ""))
    if not api.gate(args, plan):
        return

    body: dict = {"email_address": args.email, "status_if_new": args.status}
    if merge_fields:
        body["merge_fields"] = merge_fields
    result = api.api_put(f"/lists/{list_id}/members/{api.subscriber_hash(args.email)}", body)

    if args.tag:
        api.api_post(
            f"/lists/{list_id}/members/{api.subscriber_hash(args.email)}/tags",
            {"tags": [{"name": t, "status": "active"} for t in args.tag]},
        )

    output = {"email": args.email, "audience": args.audience,
              "status": result.get("status", ""), "tags": args.tag or []}
    if args.json:
        _output_json(output)
    else:
        print(f"Member {args.email} upserted — status: {output['status']}"
              + (f", tags: {', '.join(args.tag)}" if args.tag else ""))


def cmd_member_archive(args: argparse.Namespace) -> None:
    """Archive a member (removes from audience; reversible by re-adding).

    Permanent deletion is intentionally NOT implemented — use the Mailchimp UI
    for GDPR erasure requests.
    """
    list_id = api.resolve_audience(args.audience)
    plan = (f"  DELETE /lists/{list_id}/members/<hash>\n"
            f"    Email: {args.email}\n"
            f"    Effect: archived (no more sends; re-add to restore)")
    if not api.gate(args, plan):
        return
    api.api_delete(f"/lists/{list_id}/members/{api.subscriber_hash(args.email)}")
    output = {"email": args.email, "audience": args.audience, "status": "archived"}
    if args.json:
        _output_json(output)
    else:
        print(f"Member {args.email} archived from '{args.audience}'.")


def cmd_merge_fields(args: argparse.Namespace) -> None:
    """List an audience's merge fields (the KEYs for member-add --merge)."""
    list_id = api.resolve_audience(args.audience)
    fields = api.paginate(
        f"/lists/{list_id}/merge-fields", "merge_fields",
        {"fields": "merge_fields.merge_id,merge_fields.tag,merge_fields.name,"
                   "merge_fields.type,merge_fields.required,merge_fields.public,"
                   "merge_fields.default_value,total_items"},
    )
    rows = [{
        "merge_id": f.get("merge_id"),
        "tag": f.get("tag", ""),
        "name": f.get("name", ""),
        "type": f.get("type", ""),
        "required": f.get("required", False),
        "public": f.get("public", False),
        "default_value": f.get("default_value", ""),
    } for f in fields]
    if args.json:
        _output_json(rows)
        return
    print(f"Merge fields on '{args.audience}' ({len(rows)}):")
    print(f"{'Tag':<14} {'Name':<28} {'Type':<10} {'Req':<4} {'Default':<20}")
    print("-" * 78)
    for r in rows:
        print(f"{r['tag']:<14} {r['name']:<28} {r['type']:<10} "
              f"{'yes' if r['required'] else '-':<4} {str(r['default_value']):<20}")
    print("\nUse in member-add: --merge TAG=value (e.g. --merge FNAME=Jana).")

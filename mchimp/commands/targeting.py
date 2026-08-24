"""Targeting data: tags, interest groups, saved segments — the building
blocks for campaign-create/update segment flags."""

from __future__ import annotations

import argparse
from typing import Any

from mchimp import api
from mchimp.formatting import _die, _fmt_dt, _output_json, _truncate
from mchimp.segmentation import (
    SegmentationError,
    build_segment_opts,
    resolve_group,
    resolve_tag_id,
)

SEGMENT_FIELDS = "segments.id,segments.name,segments.member_count,segments.type,segments.updated_at,total_items"


def fetch_static_segments(list_id: str) -> list[dict[str, Any]]:
    """All static segments (= tags) on an audience."""
    return api.paginate(
        f"/lists/{list_id}/segments", "segments",
        {"type": "static", "fields": SEGMENT_FIELDS},
    )


def fetch_all_segments(list_id: str) -> list[dict[str, Any]]:
    """All segments regardless of type (static/saved/fuzzy)."""
    return api.paginate(
        f"/lists/{list_id}/segments", "segments", {"fields": SEGMENT_FIELDS},
    )


def fetch_group_catalog(list_id: str) -> list[dict[str, Any]]:
    """Flat catalog of interest groups:
    [{category_id, category_title, interest_id, interest_name, subscriber_count}]."""
    catalog: list[dict[str, Any]] = []
    cats = api.api_get(
        f"/lists/{list_id}/interest-categories",
        {"count": 60, "fields": "categories.id,categories.title,categories.type"},
    ).get("categories", [])
    for cat in cats:
        interests = api.api_get(
            f"/lists/{list_id}/interest-categories/{cat['id']}/interests",
            {"count": 60, "fields": "interests.id,interests.name,interests.subscriber_count"},
        ).get("interests", [])
        for i in interests:
            catalog.append({
                "category_id": cat["id"],
                "category_title": cat.get("title", ""),
                "category_type": cat.get("type", ""),
                "interest_id": i["id"],
                "interest_name": i.get("name", ""),
                "subscriber_count": i.get("subscriber_count", ""),
            })
    return catalog


def resolve_segment_ref(list_id: str, ref: str) -> int:
    """Saved-segment reference (numeric id or name) → segment id."""
    if ref.isdigit():
        return int(ref)
    segments = fetch_all_segments(list_id)
    for seg in segments:
        if seg.get("name", "").lower() == ref.lower():
            return int(seg["id"])
    available = ", ".join(sorted(s.get("name", "") for s in segments))
    _die(f"ERROR: Segment '{ref}' not found. Available: {available or '(none)'}")


def build_segment_from_args(args: argparse.Namespace, list_id: str) -> dict[str, Any] | None:
    """Resolve --tag/--not-tag/--group/--not-group/--match/--segment flags
    into segment_opts (or None when untargeted)."""
    tags = getattr(args, "tag", None) or []
    not_tags = getattr(args, "not_tag", None) or []
    groups = getattr(args, "group", None) or []
    not_groups = getattr(args, "not_group", None) or []
    saved_ref = getattr(args, "segment", None)

    if not any([tags, not_tags, groups, not_groups, saved_ref]):
        return None

    try:
        saved_id = resolve_segment_ref(list_id, saved_ref) if saved_ref else None

        static_segments = fetch_static_segments(list_id) if (tags or not_tags) else []
        tag_ids = [resolve_tag_id(t, static_segments) for t in tags]
        not_tag_ids = [resolve_tag_id(t, static_segments) for t in not_tags]

        catalog = fetch_group_catalog(list_id) if (groups or not_groups) else []
        group_refs = [resolve_group(g, catalog) for g in groups]
        not_group_refs = [resolve_group(g, catalog) for g in not_groups]

        return build_segment_opts(
            tag_ids=tag_ids,
            not_tag_ids=not_tag_ids,
            groups=group_refs,
            not_groups=not_group_refs,
            match=getattr(args, "match", "all"),
            saved_segment_id=saved_id,
        )
    except SegmentationError as exc:
        _die(f"ERROR: {exc}")


def cmd_tags(args: argparse.Namespace) -> None:
    """List tags (static segments) with member counts."""
    list_id = api.resolve_audience(args.audience)
    segments = fetch_static_segments(list_id)
    rows = sorted(
        ({"id": int(s["id"]), "name": s.get("name", ""),
          "member_count": s.get("member_count", 0)} for s in segments),
        key=lambda r: r["member_count"], reverse=True,
    )
    if args.json:
        _output_json(rows)
        return
    print(f"Tags on '{args.audience}' ({len(rows)}):")
    print(f"{'Tag':<40} {'Segment ID':>11} {'Members':>8}")
    print("-" * 61)
    for r in rows:
        print(f"{_truncate(r['name'], 40):<40} {r['id']:>11} {r['member_count']:>8}")


def cmd_groups(args: argparse.Namespace) -> None:
    """List interest groups (category/group) with ids and subscriber counts."""
    list_id = api.resolve_audience(args.audience)
    catalog = fetch_group_catalog(list_id)
    if args.json:
        _output_json(catalog)
        return
    if not catalog:
        print(f"No interest groups on '{args.audience}'.")
        return
    print(f"Interest groups on '{args.audience}' ({len(catalog)}):")
    print(f"{'Category':<24} {'Group':<30} {'Subscribers':>11}")
    print("-" * 68)
    for g in catalog:
        print(f"{_truncate(g['category_title'], 24):<24} "
              f"{_truncate(g['interest_name'], 30):<30} {str(g['subscriber_count']):>11}")
    print("\nUse in campaigns: --group \"Group\" or --group \"Category/Group\".")


def cmd_segments(args: argparse.Namespace) -> None:
    """List saved/fuzzy segments (tags excluded — see 'tags')."""
    list_id = api.resolve_audience(args.audience)
    segments = [s for s in fetch_all_segments(list_id) if s.get("type") != "static"]
    rows = [{
        "id": int(s["id"]), "name": s.get("name", ""), "type": s.get("type", ""),
        "member_count": s.get("member_count", 0), "updated_at": s.get("updated_at", ""),
    } for s in segments]
    if args.json:
        _output_json(rows)
        return
    if not rows:
        print(f"No saved segments on '{args.audience}' (tags are listed by 'tags').")
        return
    print(f"Segments on '{args.audience}' ({len(rows)}):")
    print(f"{'Segment':<40} {'ID':>8} {'Type':<7} {'Members':>8} {'Updated':<17}")
    print("-" * 84)
    for r in rows:
        print(f"{_truncate(r['name'], 40):<40} {r['id']:>8} {r['type']:<7} "
              f"{r['member_count']:>8} {_fmt_dt(r['updated_at']):<17}")
    print("\nUse in campaigns: --segment \"<name>\" or --segment <id>.")


def cmd_tag_search(args: argparse.Namespace) -> None:
    """Prefix-search tags by name on an audience."""
    list_id = api.resolve_audience(args.audience)
    data = api.api_get(f"/lists/{list_id}/tag-search",
                       {"name": args.name} if args.name else None)
    tags = data.get("tags", [])
    if args.json:
        _output_json(tags)
        return
    if not tags:
        print(f"No tags matching {args.name!r} on '{args.audience}'.")
        return
    print(f"Tags matching {args.name!r} on '{args.audience}' ({len(tags)}):")
    for t in tags:
        print(f"  {t.get('id'):>11}  {t.get('name', '')}")

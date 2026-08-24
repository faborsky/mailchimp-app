"""Campaign recipient segmentation — pure logic, no HTTP.

Builds `recipients.segment_opts` for POST/PATCH /campaigns from resolved
IDs. Condition schemas verified against the official docs (2026-07):

- StaticSegment (tags are backed by static segments):
    {condition_type: "StaticSegment", field: "static_segment",
     op: "static_is" | "static_not", value: <segment id, number>}
- Interests (groups):
    {condition_type: "Interests", field: "interests-<grouping_id>",
     op: "interestcontains" | "interestcontainsall" | "interestnotcontains",
     value: [<interest id strings>]}
- Combined via segment_opts.match: "any" | "all".
- Alternatively segment_opts.saved_segment_id targets a saved segment
  (cannot be combined with ad-hoc conditions).
"""

from __future__ import annotations

from typing import Any


class SegmentationError(ValueError):
    """Raised on unresolvable names or invalid flag combinations."""


def resolve_tag_id(tag_name: str, static_segments: list[dict[str, Any]]) -> int:
    """Tag name → backing static-segment id (case-insensitive).

    `static_segments` items: {"id": int, "name": str} (from
    GET /lists/{id}/segments?type=static).
    """
    for seg in static_segments:
        if seg.get("name", "").lower() == tag_name.lower():
            return int(seg["id"])
    available = ", ".join(sorted(s.get("name", "") for s in static_segments))
    raise SegmentationError(
        f"Tag '{tag_name}' not found on this audience. Available: {available or '(none)'}"
    )


def resolve_group(group_ref: str, catalog: list[dict[str, Any]]) -> tuple[str, str]:
    """Group reference → (grouping_id, interest_id).

    `group_ref` is either "Group Name" or "Category/Group Name" (both
    case-insensitive). `catalog` items:
    {"category_id": str, "category_title": str, "interest_id": str, "interest_name": str}.
    """
    ref = group_ref.strip()
    cat_filter = None
    if "/" in ref:
        cat_filter, ref = (part.strip() for part in ref.split("/", 1))

    matches = [
        g for g in catalog
        if g["interest_name"].lower() == ref.lower()
        and (cat_filter is None or g["category_title"].lower() == cat_filter.lower())
    ]
    if not matches:
        available = ", ".join(
            sorted(f"{g['category_title']}/{g['interest_name']}" for g in catalog)
        )
        raise SegmentationError(
            f"Group '{group_ref}' not found. Available: {available or '(none)'}"
        )
    if len(matches) > 1:
        options = ", ".join(f"{g['category_title']}/{g['interest_name']}" for g in matches)
        raise SegmentationError(
            f"Group '{group_ref}' is ambiguous — use 'Category/Group'. Matches: {options}"
        )
    return matches[0]["category_id"], matches[0]["interest_id"]


def build_segment_opts(
    *,
    tag_ids: list[int] | None = None,
    not_tag_ids: list[int] | None = None,
    groups: list[tuple[str, str]] | None = None,
    not_groups: list[tuple[str, str]] | None = None,
    match: str = "all",
    saved_segment_id: int | None = None,
) -> dict[str, Any] | None:
    """Assemble segment_opts. Returns None when no targeting was requested.

    `groups` / `not_groups` items are (grouping_id, interest_id) tuples.
    """
    has_conditions = any([tag_ids, not_tag_ids, groups, not_groups])

    if saved_segment_id is not None:
        if has_conditions:
            raise SegmentationError(
                "--segment (saved segment) cannot be combined with --tag/--group conditions."
            )
        return {"saved_segment_id": saved_segment_id}

    if not has_conditions:
        return None

    if match not in ("any", "all"):
        raise SegmentationError(f"match must be 'any' or 'all', got '{match}'")

    conditions: list[dict[str, Any]] = []
    for seg_id in tag_ids or []:
        conditions.append({
            "condition_type": "StaticSegment",
            "field": "static_segment",
            "op": "static_is",
            "value": int(seg_id),
        })
    for seg_id in not_tag_ids or []:
        conditions.append({
            "condition_type": "StaticSegment",
            "field": "static_segment",
            "op": "static_not",
            "value": int(seg_id),
        })
    for grouping_id, interest_id in groups or []:
        conditions.append({
            "condition_type": "Interests",
            "field": f"interests-{grouping_id}",
            "op": "interestcontains",
            "value": [str(interest_id)],
        })
    for grouping_id, interest_id in not_groups or []:
        conditions.append({
            "condition_type": "Interests",
            "field": f"interests-{grouping_id}",
            "op": "interestnotcontains",
            "value": [str(interest_id)],
        })

    return {"match": match, "conditions": conditions}


def describe_segment_opts(opts: dict[str, Any] | None) -> str:
    """Human-readable one-liner for plans and confirmations."""
    if not opts:
        return "whole audience (no segment)"
    if "saved_segment_id" in opts:
        return f"saved segment id {opts['saved_segment_id']}"
    parts = []
    for c in opts.get("conditions", []):
        if c["condition_type"] == "StaticSegment":
            neg = "NOT " if c["op"] == "static_not" else ""
            parts.append(f"{neg}tag-segment #{c['value']}")
        elif c["condition_type"] == "Interests":
            neg = "NOT " if c["op"] == "interestnotcontains" else ""
            parts.append(f"{neg}group {c['field']}={','.join(c['value'])}")
    joiner = " AND " if opts.get("match") == "all" else " OR "
    return joiner.join(parts)

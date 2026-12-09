"""Audience commands: ping, audiences, growth-history."""

from __future__ import annotations

import argparse

from mchimp import api
from mchimp.formatting import _output_json


def cmd_ping(args: argparse.Namespace) -> None:
    """API health + key check."""
    data = api.api_get("/ping")
    if args.json:
        _output_json(data)
    else:
        print(f"Mailchimp API OK — {data.get('health_status', '?')} (server {api.SERVER})")


def cmd_audiences(args: argparse.Namespace) -> None:
    """List all audiences with stats; refreshes the slug cache."""
    slug_map, lists = api.refresh_audience_cache(extra_fields="lists.stats")
    if not lists:
        if args.json:
            _output_json([])
        else:
            print("No audiences found.")
        return

    slug_by_id = {entry["id"]: slug for slug, entry in slug_map.items()}
    rows = []
    for lst in lists:
        stats = lst.get("stats", {})
        defaults = lst.get("campaign_defaults") or {}
        rows.append({
            "list_id": lst["id"],
            "name": lst["name"],
            "slug": slug_by_id.get(lst["id"], ""),
            "member_count": stats.get("member_count", 0),
            "avg_open_rate": stats.get("open_rate", 0),
            "avg_click_rate": stats.get("click_rate", 0),
            "default_from_name": defaults.get("from_name", ""),
            "default_from_email": defaults.get("from_email", ""),
        })

    if args.json:
        _output_json(rows)
        return

    print(f"{'Name':<30} {'Slug':<12} {'List ID':<14} {'Members':>8} {'Open%':>7} {'Click%':>7}")
    print("-" * 82)
    for r in rows:
        print(f"{r['name']:<30} {r['slug']:<12} {r['list_id']:<14} "
              f"{r['member_count']:>8} {r['avg_open_rate']:>6.1f}% {r['avg_click_rate']:>6.1f}%")
    print(f"\nAudience map cached ({len(slug_map)} entries). "
          f"Campaign defaults (from name/email) come from Mailchimp audience settings.")


def cmd_growth_history(args: argparse.Namespace) -> None:
    """Monthly audience growth. API's `subscribed` is the month's TOTAL
    subscriber count (cumulative), not the monthly gain — the delta is ours."""
    list_id = api.resolve_audience(args.audience)
    data = api.api_get(
        f"/lists/{list_id}/growth-history",
        {"count": args.months + 1, "sort_field": "month", "sort_dir": "DESC"},
    )
    months = data.get("history", [])
    rows = [{
        "month": m.get("month", ""),
        "total_subscribed": m.get("subscribed", 0),
        "unsubscribed": m.get("unsubscribed", 0),
        "cleaned": m.get("cleaned", 0),
    } for m in months]
    for i, r in enumerate(rows):
        prev_total = rows[i + 1]["total_subscribed"] if i + 1 < len(rows) else None
        r["delta"] = (r["total_subscribed"] - prev_total) if prev_total is not None else None
    rows = rows[: args.months]

    if args.json:
        _output_json(rows)
        return

    print(f"Growth history — {args.audience} (last {len(rows)} months)")
    print(f"{'Month':<10} {'Total':>7} {'Δ':>6} {'-Unsubs':>8} {'-Cleaned':>9}")
    print("-" * 44)
    for r in rows:
        delta = f"{r['delta']:+d}" if r["delta"] is not None else "?"
        print(f"{r['month']:<10} {r['total_subscribed']:>7} {delta:>6} "
              f"{r['unsubscribed']:>8} {r['cleaned']:>9}")


def cmd_account(args: argparse.Namespace) -> None:
    """Account snapshot from the API root (plan, totals, contact)."""
    data = api.api_get("/", {
        "fields": "account_name,email,username,role,member_since,"
                  "pricing_plan_type,pro_enabled,total_subscribers,contact.company",
    })
    output = {
        "account_name": data.get("account_name", ""),
        "username": data.get("username", ""),
        "email": data.get("email", ""),
        "role": data.get("role", ""),
        "company": data.get("contact", {}).get("company", ""),
        "member_since": data.get("member_since", ""),
        "pricing_plan_type": data.get("pricing_plan_type", ""),
        "pro_enabled": data.get("pro_enabled", False),
        "total_subscribers": data.get("total_subscribers", 0),
    }
    if args.json:
        _output_json(output)
        return
    print(f"Account: {output['account_name']} ({output['username']})")
    print(f"  Contact e-mail: {output['email']}   Role: {output['role']}")
    if output["company"]:
        print(f"  Company: {output['company']}")
    print(f"  Member since: {output['member_since']}")
    print(f"  Plan: {output['pricing_plan_type']}"
          + ("  (Pro enabled)" if output["pro_enabled"] else ""))
    print(f"  Total subscribers (all audiences): {output['total_subscribers']}")

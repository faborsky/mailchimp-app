"""Reporting commands: campaign list stats, single-campaign detail,
per-URL clicks, unsubscribes, domain performance, abuse reports."""

from __future__ import annotations

import argparse
from typing import Any

from mchimp import api
from mchimp.formatting import _die, _fmt_dt, _fmt_pct, _output_json, _truncate

CLICK_FIELDS = (
    "urls_clicked.id,urls_clicked.url,urls_clicked.total_clicks,"
    "urls_clicked.unique_clicks,urls_clicked.click_percentage,total_items"
)

PII_NOTE = "\nOutput contains e-mail addresses (PII) — keep local, do not commit."


def _shape_click(u: dict[str, Any]) -> dict[str, Any]:
    return {
        "link_id": u.get("id", ""),
        "url": u.get("url", ""),
        "total_clicks": u.get("total_clicks", 0),
        "unique_clicks": u.get("unique_clicks", 0),
        "click_pct": u.get("click_percentage", 0.0),
    }


def _fetch_click_details(campaign_id: str, page_fn=None, page_size: int = 1000) -> list[dict[str, Any]]:
    """Fetch ALL clicked URLs for a campaign, paginating."""
    return api.paginate(
        f"/reports/{campaign_id}/click-details", "urls_clicked",
        {"fields": CLICK_FIELDS}, page_fn=page_fn, page_size=page_size,
    )


def _sorted_clicks(campaign_id: str) -> list[dict[str, Any]]:
    """Shaped click rows for a campaign, most-clicked first."""
    return sorted(
        (_shape_click(u) for u in _fetch_click_details(campaign_id)),
        key=lambda x: x["total_clicks"], reverse=True,
    )


def _latest_sent_campaign_id(list_id: str) -> str | None:
    """Most recently SENT campaign for a list (for --latest)."""
    data = api.api_get(
        "/campaigns",
        {"count": 20, "sort_field": "send_time", "sort_dir": "DESC",
         "status": "sent", "list_id": list_id},
    )
    campaigns = data.get("campaigns", [])
    return campaigns[0]["id"] if campaigns else None


def _resolve_campaign_ref(args: argparse.Namespace) -> str:
    """--campaign-id, or --latest --audience → campaign id."""
    if getattr(args, "latest", False):
        if not args.audience:
            _die("ERROR: --latest requires --audience")
        cid = _latest_sent_campaign_id(api.resolve_audience(args.audience))
        if not cid:
            _die("No sent campaign found for that audience.")
        return cid
    if not args.campaign_id:
        _die("ERROR: pass --campaign-id or --latest --audience")
    return args.campaign_id


def cmd_reports(args: argparse.Namespace) -> None:
    """Show recent sent campaigns with headline stats."""
    params: dict = {
        "count": args.count,
        "sort_field": "send_time",
        "sort_dir": "DESC",
        "status": "sent",
    }
    if args.audience:
        params["list_id"] = api.resolve_audience(args.audience)

    campaigns = api.api_get("/campaigns", params).get("campaigns", [])
    results = []
    for camp in campaigns:
        report = api.api_get(f"/reports/{camp['id']}")
        emails_sent = report.get("emails_sent", 0)
        results.append({
            "campaign_id": camp["id"],
            "subject": camp.get("settings", {}).get("subject_line", ""),
            "list_name": camp.get("recipients", {}).get("list_name", ""),
            "send_time": camp.get("send_time", ""),
            "emails_sent": emails_sent,
            "open_rate": report.get("opens", {}).get("open_rate", 0),
            "click_rate": report.get("clicks", {}).get("click_rate", 0),
            "bounce_rate": (
                (report.get("bounces", {}).get("hard_bounces", 0)
                 + report.get("bounces", {}).get("soft_bounces", 0))
                / max(emails_sent, 1)
            ),
            "unsubscribes": report.get("unsubscribed", 0),
        })

    if args.json:
        _output_json(results)
        return
    if not results:
        print("No sent campaigns found.")
        return
    print(f"{'Date':<17} {'Subject':<40} {'List':<15} {'Sent':>6} {'Open%':>7} {'Click%':>7} {'Unsub':>6}")
    print("-" * 104)
    for r in results:
        print(f"{_fmt_dt(r['send_time']):<17} {_truncate(r['subject'], 40):<40} "
              f"{_truncate(r['list_name'], 15):<15} {r['emails_sent']:>6} "
              f"{_fmt_pct(r['open_rate']):>7} {_fmt_pct(r['click_rate']):>7} "
              f"{r['unsubscribes']:>6}")


def cmd_report(args: argparse.Namespace) -> None:
    """Full report for one campaign, incl. top clicked URLs."""
    cid = _resolve_campaign_ref(args)
    report = api.api_get(f"/reports/{cid}")
    top_urls = _sorted_clicks(cid)[:10]

    opens = report.get("opens", {})
    clicks = report.get("clicks", {})
    bounces = report.get("bounces", {})
    output = {
        "campaign_id": cid,
        "subject": report.get("subject_line", ""),
        "list_name": report.get("list_name", ""),
        "send_time": report.get("send_time", ""),
        "emails_sent": report.get("emails_sent", 0),
        "opens_unique": opens.get("unique_opens", 0),
        "open_rate": opens.get("open_rate", 0),
        "clicks_unique": clicks.get("unique_subscriber_clicks", 0),
        "click_rate": clicks.get("click_rate", 0),
        "hard_bounces": bounces.get("hard_bounces", 0),
        "soft_bounces": bounces.get("soft_bounces", 0),
        "unsubscribed": report.get("unsubscribed", 0),
        "abuse_reports": report.get("abuse_reports", 0),
        "forwards": report.get("forwards", {}).get("forwards_count", 0),
        "top_urls": top_urls,
    }
    if args.json:
        _output_json(output)
        return
    print(f"Report — {output['subject']!r} ({output['list_name']}, sent {_fmt_dt(output['send_time'])})")
    print(f"  Emails sent:  {output['emails_sent']}")
    print(f"  Opens:        {output['opens_unique']} unique ({_fmt_pct(output['open_rate'])})")
    print(f"  Clicks:       {output['clicks_unique']} unique subscribers ({_fmt_pct(output['click_rate'])})")
    print(f"  Bounces:      {output['hard_bounces']} hard / {output['soft_bounces']} soft")
    print(f"  Unsubscribed: {output['unsubscribed']}   Abuse: {output['abuse_reports']}   Forwards: {output['forwards']}")
    if top_urls:
        print("  Top links:")
        for u in top_urls:
            print(f"    {u['total_clicks']:>5}  ({u['unique_clicks']:>4} uniq)  {u['url']}")


def cmd_click_details(args: argparse.Namespace) -> None:
    """Per-URL click stats for a campaign (read-only)."""
    cid = _resolve_campaign_ref(args)
    urls = _sorted_clicks(cid)
    if args.json:
        _output_json({"campaign_id": cid, "count": len(urls), "urls": urls})
        return
    print(f"Click details — campaign {cid} ({len(urls)} URLs, by total clicks):")
    for u in urls:
        print(f"  {u['total_clicks']:>5}  ({u['unique_clicks']:>4} uniq)  {u['url']}")


def cmd_unsubscribes(args: argparse.Namespace) -> None:
    """Who unsubscribed from a campaign + their stated reason (PII — keep local)."""
    cid = _resolve_campaign_ref(args)
    members = api.paginate(
        f"/reports/{cid}/unsubscribed", "unsubscribes",
        {"fields": "unsubscribes.email_address,unsubscribes.timestamp,unsubscribes.reason,total_items"},
    )
    rows = [{
        "email": m.get("email_address", ""),
        "timestamp": m.get("timestamp", ""),
        "reason": m.get("reason", ""),
    } for m in members]
    if args.json:
        _output_json({"campaign_id": cid, "count": len(rows), "unsubscribes": rows})
        return
    print(f"Unsubscribes — campaign {cid} ({len(rows)}):")
    for r in rows:
        print(f"  {_fmt_dt(r['timestamp'])}  {r['email']}  {r['reason'] or ''}")
    if rows:
        print(PII_NOTE)


def cmd_domain_performance(args: argparse.Namespace) -> None:
    """Deliverability by recipient domain (gmail.com, seznam.cz, ...)."""
    cid = _resolve_campaign_ref(args)
    data = api.api_get(f"/reports/{cid}/domain-performance")
    rows = [{
        "domain": d.get("domain", ""),
        "emails_sent": d.get("emails_sent", 0),
        "delivered": d.get("delivered", 0),
        "bounces": d.get("bounces", 0),
        "opens": d.get("opens", 0),
        "clicks": d.get("clicks", 0),
        "unsubs": d.get("unsubs", 0),
    } for d in data.get("domains", [])]
    rows.sort(key=lambda r: r["emails_sent"], reverse=True)
    if args.json:
        _output_json({"campaign_id": cid, "domains": rows})
        return
    print(f"Domain performance — campaign {cid}:")
    print(f"{'Domain':<24} {'Sent':>6} {'Delivered':>9} {'Bounce':>7} {'Opens':>6} {'Clicks':>7} {'Unsub':>6}")
    print("-" * 70)
    for r in rows:
        print(f"{_truncate(r['domain'], 24):<24} {r['emails_sent']:>6} {r['delivered']:>9} "
              f"{r['bounces']:>7} {r['opens']:>6} {r['clicks']:>7} {r['unsubs']:>6}")


def cmd_abuse_reports(args: argparse.Namespace) -> None:
    """Spam complaints for a campaign (deliverability health)."""
    cid = _resolve_campaign_ref(args)
    data = api.api_get(f"/reports/{cid}/abuse-reports")
    rows = [{
        "email": a.get("email_address", ""),
        "date": a.get("date", ""),
    } for a in data.get("abuse_reports", [])]
    if args.json:
        _output_json({"campaign_id": cid, "count": len(rows), "abuse_reports": rows})
        return
    if not rows:
        print(f"No abuse (spam) reports for campaign {cid}.")
        return
    print(f"Abuse reports — campaign {cid} ({len(rows)}):")
    for r in rows:
        print(f"  {_fmt_dt(r['date'])}  {r['email']}")
    print(PII_NOTE)


# ---------------------------------------------------------------------------
# Per-recipient drill-downs (PII — keep local)
# ---------------------------------------------------------------------------

def _resolve_link_id(cid: str, args: argparse.Namespace) -> str:
    """--link-id wins; otherwise --url substring must match exactly one link."""
    if args.link_id:
        return args.link_id
    if not args.url:
        _die("ERROR: pass --link-id or --url (see click-details for the links).")
    matches = [c for c in _sorted_clicks(cid) if args.url in c["url"]]
    if not matches:
        _die(f"ERROR: no clicked URL contains {args.url!r} — run click-details "
             f"to see the campaign's links.")
    if len(matches) > 1:
        listing = "\n".join(f"    {m['link_id']}  {m['url']}" for m in matches)
        _die(f"ERROR: --url {args.url!r} is ambiguous ({len(matches)} links) — "
             f"use --link-id:\n{listing}")
    return matches[0]["link_id"]


def cmd_link_clickers(args: argparse.Namespace) -> None:
    """WHO clicked a specific link in a campaign (PII — keep local)."""
    cid = _resolve_campaign_ref(args)
    link_id = _resolve_link_id(cid, args)
    members = api.paginate(
        f"/reports/{cid}/click-details/{link_id}/members", "members",
        {"fields": "members.email_address,members.clicks,total_items"},
    )
    rows = sorted(({
        "email": m.get("email_address", ""),
        "clicks": m.get("clicks", 0),
    } for m in members), key=lambda r: r["clicks"], reverse=True)
    if args.json:
        _output_json({"campaign_id": cid, "link_id": link_id,
                      "count": len(rows), "members": rows})
        return
    print(f"Clickers — campaign {cid}, link {link_id} ({len(rows)} members):")
    for r in rows:
        print(f"  {r['clicks']:>4}  {r['email']}")
    if rows:
        print(PII_NOTE)


def cmd_open_details(args: argparse.Namespace) -> None:
    """WHO opened a campaign, with open counts (PII — keep local)."""
    cid = _resolve_campaign_ref(args)
    members = api.paginate(
        f"/reports/{cid}/open-details", "members",
        {"fields": "members.email_address,members.opens_count,"
                   "members.contact_status,total_items"},
    )
    rows = sorted(({
        "email": m.get("email_address", ""),
        "opens": m.get("opens_count", 0),
        "contact_status": m.get("contact_status", ""),
    } for m in members), key=lambda r: r["opens"], reverse=True)
    if args.json:
        _output_json({"campaign_id": cid, "count": len(rows), "members": rows})
        return
    print(f"Openers — campaign {cid} ({len(rows)} members):")
    for r in rows:
        print(f"  {r['opens']:>4}  {r['email']}")
    if rows:
        print(PII_NOTE)


def cmd_sent_to(args: argparse.Namespace) -> None:
    """WHO a campaign was sent to, with delivery status (PII — keep local)."""
    cid = _resolve_campaign_ref(args)
    rows_raw = api.paginate(
        f"/reports/{cid}/sent-to", "sent_to",
        {"fields": "sent_to.email_address,sent_to.status,sent_to.open_count,"
                   "sent_to.last_open,total_items"},
    )
    rows = [{
        "email": m.get("email_address", ""),
        "status": m.get("status", ""),
        "open_count": m.get("open_count", 0),
        "last_open": m.get("last_open", ""),
    } for m in rows_raw]
    if args.json:
        _output_json({"campaign_id": cid, "count": len(rows), "sent_to": rows})
        return
    print(f"Sent-to — campaign {cid} ({len(rows)} recipients):")
    print(f"{'Status':<10} {'Opens':>6}  {'Last open':<17} Email")
    print("-" * 70)
    for r in rows:
        print(f"{r['status']:<10} {r['open_count']:>6}  "
              f"{_fmt_dt(r['last_open']):<17} {r['email']}")
    if rows:
        print(PII_NOTE)


def cmd_email_activity(args: argparse.Namespace) -> None:
    """Per-recipient event timeline (opens/clicks/bounces) for a campaign;
    --email narrows to one member (PII — keep local)."""
    cid = _resolve_campaign_ref(args)
    params: dict[str, Any] = {
        "fields": "emails.email_address,emails.activity,total_items",
    }
    if args.since:
        params["since"] = args.since
    if args.email:
        data = api.api_get(
            f"/reports/{cid}/email-activity/{api.subscriber_hash(args.email)}",
            {"since": args.since} if args.since else None,
        )
        emails = [data]
    else:
        emails = api.paginate(f"/reports/{cid}/email-activity", "emails", params)

    rows = [{
        "email": e.get("email_address", ""),
        "activity": [{
            "action": a.get("action", ""),
            "timestamp": a.get("timestamp", ""),
            "url": a.get("url", ""),
        } for a in (e.get("activity") or [])],
    } for e in emails]
    if args.json:
        _output_json({"campaign_id": cid, "count": len(rows), "emails": rows})
        return
    print(f"Email activity — campaign {cid} ({len(rows)} recipients"
          + (f", since {args.since}" if args.since else "") + "):")
    for r in rows:
        if not r["activity"]:
            continue
        print(f"  {r['email']}")
        for a in r["activity"]:
            url = f"  {a['url']}" if a["url"] else ""
            print(f"    {_fmt_dt(a['timestamp'])}  {a['action']}{url}")
    if rows:
        print(PII_NOTE)


def cmd_sub_reports(args: argparse.Namespace) -> None:
    """Per-variant results of an A/B (variate) campaign."""
    cid = _resolve_campaign_ref(args)
    data = api.api_get(f"/reports/{cid}/sub-reports")
    rows = [{
        "campaign_id": r.get("id", ""),
        "subject": r.get("subject_line", ""),
        "emails_sent": r.get("emails_sent", 0),
        "open_rate": r.get("opens", {}).get("open_rate", 0),
        "click_rate": r.get("clicks", {}).get("click_rate", 0),
        "unsubscribed": r.get("unsubscribed", 0),
    } for r in data.get("reports", [])]
    if args.json:
        _output_json({"campaign_id": cid, "variants": rows})
        return
    if not rows:
        print(f"No sub-reports for campaign {cid} (not an A/B campaign, or not sent yet).")
        return
    print(f"A/B variants — campaign {cid} ({len(rows)}):")
    print(f"{'Subject':<44} {'Sent':>6} {'Open%':>7} {'Click%':>7} {'Unsub':>6}")
    print("-" * 74)
    for r in rows:
        print(f"{_truncate(r['subject'], 44):<44} {r['emails_sent']:>6} "
              f"{_fmt_pct(r['open_rate']):>7} {_fmt_pct(r['click_rate']):>7} "
              f"{r['unsubscribed']:>6}")

"""Campaign lifecycle: list/detail, create/update/delete drafts, content,
replicate, resend, test email, send-checklist, and the HARD-GATED send
and schedule.

SAFETY: campaigns are always created as DRAFT. Sending happens ONLY via
`campaign-send` and deferred sending ONLY via `campaign-schedule` — both
refuse unless --confirm-subject matches the real subject line and
Mailchimp's send-checklist is ready. The stop verbs (campaign-unschedule,
campaign-cancel-send) only ever prevent delivery.
"""

from __future__ import annotations

import argparse
import os
import re
import time
from datetime import datetime, timedelta, timezone
from html import unescape
from typing import Any

from mchimp import api
from mchimp.commands.common import parse_folder_id, read_html_file
from mchimp.commands.files import process_html_images
from mchimp.commands.targeting import build_segment_from_args
from mchimp.formatting import _die, _err, _fmt_dt, _output_json, _truncate
from mchimp.segmentation import describe_segment_opts

CAMPAIGN_STATUSES = ["save", "paused", "schedule", "sending", "sent"]
RESEND_TYPES = ["to_non_openers", "to_new_subscribers", "to_non_clickers", "to_non_purchasers"]

VARIATE_WINNERS = ["opens", "clicks", "manual"]
_GA_SLUG_MAX_BYTES = 50  # Mailchimp limit on tracking.google_analytics


def add_segment_args(sp: argparse.ArgumentParser, include_saved: bool = True) -> None:
    sp.add_argument("--tag", action="append",
                    help="Only members WITH this tag (repeatable)")
    sp.add_argument("--not-tag", action="append", dest="not_tag",
                    help="Only members WITHOUT this tag (repeatable)")
    sp.add_argument("--group", action="append",
                    help="Only members in this interest group: 'Group' or 'Category/Group' (repeatable)")
    sp.add_argument("--not-group", action="append", dest="not_group",
                    help="Only members NOT in this interest group (repeatable)")
    sp.add_argument("--match", choices=["all", "any"], default="all",
                    help="Combine conditions with 'all' (AND, default) or 'any' (OR)")
    if include_saved:
        sp.add_argument("--segment",
                        help="Target an existing saved segment (name or id; excludes --tag/--group)")


def _validate_ga_slug(slug: str) -> str:
    """tracking.google_analytics slug — max 50 bytes per the API schema."""
    if len(slug.encode("utf-8")) > _GA_SLUG_MAX_BYTES:
        _die(f"ERROR: --ga-slug exceeds Mailchimp's {_GA_SLUG_MAX_BYTES}-byte limit "
             f"({len(slug.encode('utf-8'))} bytes): {slug!r}")
    return slug


def _get_campaign(campaign_id: str) -> dict[str, Any]:
    return api.api_get(f"/campaigns/{campaign_id}")


def _campaign_subjects(camp: dict[str, Any]) -> list[str]:
    """Every subject line the campaign can go out under.

    Regular campaigns have settings.subject_line; variate (A/B) campaigns
    have variate_settings.subject_lines instead — the send/schedule gates
    must accept any of them.
    """
    subjects = []
    subject = camp.get("settings", {}).get("subject_line", "")
    if subject:
        subjects.append(subject)
    subjects += (camp.get("variate_settings") or {}).get("subject_lines", [])
    return subjects


def _campaign_summary(camp: dict[str, Any]) -> dict[str, Any]:
    settings = camp.get("settings", {})
    recipients = camp.get("recipients", {})
    variate = camp.get("variate_settings") or {}
    tracking = camp.get("tracking") or {}
    summary = {
        "campaign_id": camp.get("id", ""),
        "web_id": camp.get("web_id", ""),
        "status": camp.get("status", ""),
        "type": camp.get("type", ""),
        "subject": settings.get("subject_line", "")
                   or " / ".join(variate.get("subject_lines", [])),
        "preview_text": settings.get("preview_text", ""),
        "from_name": settings.get("from_name", ""),
        "reply_to": settings.get("reply_to", ""),
        "template_id": settings.get("template_id"),
        "list_id": recipients.get("list_id", ""),
        "list_name": recipients.get("list_name", ""),
        "segment_text": recipients.get("segment_text", ""),
        "recipient_count": recipients.get("recipient_count"),
        "create_time": camp.get("create_time", ""),
        "send_time": camp.get("send_time", ""),
        "ui_link": api.campaign_edit_url(camp.get("web_id", "")),
    }
    if variate:
        summary["variate_subjects"] = variate.get("subject_lines", [])
        summary["variate_winner_criteria"] = variate.get("winner_criteria", "")
    if tracking.get("google_analytics"):
        summary["ga_tracking"] = tracking["google_analytics"]
    return summary


def _print_summary(s: dict[str, Any]) -> None:
    print(f"  Campaign ID: {s['campaign_id']}")
    print(f"  Status: {s['status']}")
    print(f"  Subject: {s['subject']}")
    if s.get("variate_subjects"):
        print(f"  A/B variants: {len(s['variate_subjects'])} "
              f"(winner by {s.get('variate_winner_criteria') or '?'})")
        for i, subj in enumerate(s["variate_subjects"], 1):
            print(f"    {i}. {subj}")
    if s.get("preview_text"):
        print(f"  Preview text: {s['preview_text']}")
    print(f"  From: {s['from_name']} (reply-to {s['reply_to']})")
    print(f"  Audience: {s['list_name']} ({s['list_id']})")
    if s.get("segment_text"):
        print(f"  Segment: {s['segment_text']}")
    if s.get("recipient_count") is not None:
        print(f"  Recipients: {s['recipient_count']}")
    if s.get("template_id"):
        print(f"  Template ID: {s['template_id']}")
    if s.get("ga_tracking"):
        print(f"  GA tracking slug: {s['ga_tracking']}")
    if s.get("ui_link"):
        print(f"  Mailchimp UI: {s['ui_link']}")


def _require_draft(camp: dict[str, Any], action: str, force: bool = False) -> None:
    status = camp.get("status", "")
    if status not in ("save", "paused") and not force:
        _die(f"ERROR: Campaign status is '{status}', refusing to {action}. "
             f"Only drafts ('save'/'paused') are safe to {action}."
             + (" Pass --force to override." if action == "delete" else ""))


# ---------------------------------------------------------------------------
# Read-only
# ---------------------------------------------------------------------------

def cmd_campaigns(args: argparse.Namespace) -> None:
    """List campaigns (all statuses; filter with --status/--audience)."""
    params: dict = {
        "count": args.count,
        "sort_field": "create_time",
        "sort_dir": "DESC",
    }
    if args.status:
        params["status"] = args.status
    if args.audience:
        params["list_id"] = api.resolve_audience(args.audience)

    campaigns = api.api_get("/campaigns", params).get("campaigns", [])
    rows = [_campaign_summary(c) for c in campaigns]

    if args.json:
        _output_json(rows)
        return
    if not rows:
        print("No campaigns found.")
        return
    print(f"{'Created':<17} {'Status':<8} {'Subject':<42} {'List':<14} {'Rcpts':>7}")
    print("-" * 93)
    for r in rows:
        count = r["recipient_count"] if r["recipient_count"] is not None else "-"
        print(f"{_fmt_dt(r['create_time']):<17} {r['status']:<8} "
              f"{_truncate(r['subject'], 42):<42} {_truncate(r['list_name'], 14):<14} {count:>7}")
    print("\nDetail: campaign-get --campaign-id <id>")


def cmd_campaign_get(args: argparse.Namespace) -> None:
    """Show one campaign in detail."""
    s = _campaign_summary(_get_campaign(args.campaign_id))
    if args.json:
        _output_json(s)
        return
    print("Campaign detail:")
    _print_summary(s)
    if s["send_time"]:
        print(f"  Sent: {_fmt_dt(s['send_time'])}")


def cmd_send_checklist(args: argparse.Namespace) -> None:
    """Show Mailchimp's send-readiness checklist for a campaign (read-only)."""
    camp = _get_campaign(args.campaign_id)
    checklist = api.api_get(f"/campaigns/{args.campaign_id}/send-checklist")
    recipients = camp.get("recipients", {})
    output = {
        "campaign_id": args.campaign_id,
        "status": camp.get("status", ""),
        "subject": camp.get("settings", {}).get("subject_line", ""),
        "list_name": recipients.get("list_name", ""),
        "segment_text": recipients.get("segment_text", ""),
        "recipient_count": recipients.get("recipient_count"),
        "is_ready": checklist.get("is_ready", False),
        "items": checklist.get("items", []),
    }
    if args.json:
        _output_json(output)
        return
    print(f"Send checklist for campaign {args.campaign_id}")
    print(f"  Status: {output['status']}")
    print(f"  Subject: {output['subject']}")
    print(f"  Audience: {output['list_name']} (recipients: {output['recipient_count']})")
    if output["segment_text"]:
        print(f"  Segment: {output['segment_text']}")
    print(f"  Ready to send: {'YES' if output['is_ready'] else 'NO'}")
    for item in output["items"]:
        marker = {"success": "✓", "warning": "!", "error": "✗"}.get(item.get("type", ""), "-")
        print(f"    [{marker}] {item.get('heading', '')}: {item.get('details', '')}")


def cmd_campaign_content_get(args: argparse.Namespace) -> None:
    """Fetch campaign HTML content; --out saves it to a file."""
    content = api.api_get(f"/campaigns/{args.campaign_id}/content")
    html = content.get("html", "")
    if args.out:
        out = os.path.expanduser(args.out)
        with open(out, "w", encoding="utf-8") as f:
            f.write(html)
        if args.json:
            _output_json({"campaign_id": args.campaign_id, "out": out, "html_chars": len(html)})
        else:
            print(f"HTML content ({len(html)} chars) written to {out}")
        return
    if args.json:
        _output_json({"campaign_id": args.campaign_id, "html": html,
                      "plain_text": content.get("plain_text", "")})
        return
    print(f"HTML content: {len(html)} chars (use --out file.html to save, --json for full dump)")


# ---------------------------------------------------------------------------
# Draft writes (gated by --confirm)
# ---------------------------------------------------------------------------

def _validate_variate_flags(args: argparse.Namespace) -> list[str]:
    """Subject XOR variate-subjects validation (pure, before any API call).
    Returns the variate subject list ([] = regular campaign)."""
    variate_subjects = args.variate_subject or []
    if args.subject and variate_subjects:
        _die("ERROR: pass either --subject (regular) or --variate-subject (A/B test), not both.")
    if not args.subject and not variate_subjects:
        _die("ERROR: pass --subject, or 2-8 repeatable --variate-subject flags for an A/B test.")
    if variate_subjects and not 2 <= len(variate_subjects) <= 8:
        _die(f"ERROR: an A/B test needs 2-8 --variate-subject flags, got {len(variate_subjects)}.")
    if variate_subjects:
        if args.variate_winner != "manual" and not args.variate_wait_hours:
            _die("ERROR: --variate-winner opens/clicks needs --variate-wait-hours (>= 1) "
                 "so Mailchimp knows when to pick the winner.")
        if args.variate_winner == "manual" and args.variate_wait_hours:
            _die("ERROR: --variate-wait-hours has no effect with --variate-winner manual "
                 "(manual = you pick the winner yourself; wait time is 0).")
        if not 10 <= args.variate_test_size <= 100:
            _die("ERROR: --variate-test-size must be between 10 and 100 (percent).")
    return variate_subjects


def cmd_campaign_create(args: argparse.Namespace) -> None:
    """Create a DRAFT campaign (regular or A/B variate). NEVER sends."""
    variate_subjects = _validate_variate_flags(args)
    ga_slug = _validate_ga_slug(args.ga_slug) if args.ga_slug else None

    list_id = api.resolve_audience(args.audience)

    default_from_name, default_from_email = api.get_audience_defaults(args.audience)
    from_name = args.from_name or default_from_name
    reply_to = args.reply_to or default_from_email
    if not from_name or not reply_to:
        _die("ERROR: audience has no campaign defaults (from name / from email). "
             "Pass --from-name and --reply-to explicitly, or set the defaults in "
             "Mailchimp (Audience → Settings → Campaign defaults).")
    sender_source = ("explicit flags" if args.from_name or args.reply_to
                     else "audience campaign defaults")

    recipients: dict = {"list_id": list_id}
    segment_opts = build_segment_from_args(args, list_id)
    if segment_opts:
        recipients["segment_opts"] = segment_opts

    settings: dict[str, Any] = {"from_name": from_name, "reply_to": reply_to}
    if args.preview_text:
        settings["preview_text"] = args.preview_text
    if args.template_id:
        settings["template_id"] = int(args.template_id)

    campaign_data: dict[str, Any] = {
        "type": "variate" if variate_subjects else "regular",
        "recipients": recipients,
        "settings": settings,
    }
    if variate_subjects:
        campaign_data["variate_settings"] = {
            "winner_criteria": args.variate_winner,
            "test_size": args.variate_test_size,
            "wait_time": (args.variate_wait_hours or 0) * 60,  # API takes minutes
            "subject_lines": variate_subjects,
        }
    else:
        settings["subject_line"] = args.subject
    # MAILCHIMP_TRACKING=off: links are not rewritten to Mailchimp redirects
    # and GA tagging stays empty (own UTM); opens stay on. --ga-slug is the
    # deliberate exception. Unset → Mailchimp defaults (+ optional GA slug).
    if api.tracking_off():
        campaign_data["tracking"] = {
            "opens": True,
            "html_clicks": False,
            "text_clicks": False,
            "google_analytics": ga_slug or "",
        }
    elif ga_slug:
        campaign_data["tracking"] = {"google_analytics": ga_slug}

    if variate_subjects:
        subject_lines = "\n".join(f"      {i}. {s}" for i, s in enumerate(variate_subjects, 1))
        wait_desc = (f"winner by {args.variate_winner} after {args.variate_wait_hours}h"
                     if args.variate_winner != "manual" else "winner picked manually")
        subject_plan = (f"    A/B variate ({args.variate_test_size}% test, {wait_desc}):\n"
                        f"{subject_lines}")
    else:
        subject_plan = f"    Subject: {args.subject}"
    plan = (f"  POST /campaigns — DRAFT campaign\n"
            f"    Audience: {args.audience} ({list_id})\n"
            f"    Targeting: {describe_segment_opts(segment_opts)}\n"
            f"{subject_plan}\n"
            f"    From: {from_name} (reply-to {reply_to}) [{sender_source}]\n"
            + (f"    GA tracking slug: {ga_slug}\n" if ga_slug else "")
            + ("    Tracking: opens on, Mailchimp click tracking OFF (MAILCHIMP_TRACKING=off)\n"
               if api.tracking_off() else "")
            + f"    Template: {args.template_id or '(none — set content later)'}")
    if not api.gate(args, plan):
        return

    result = api.api_post("/campaigns", campaign_data)
    # Re-fetch: recipient_count is computed server-side after creation.
    s = _campaign_summary(_get_campaign(result.get("id", "")))
    if args.json:
        _output_json(s)
        return
    print("Draft campaign created successfully (NOT sent).")
    _print_summary(s)
    if s["recipient_count"] == 0 and segment_opts:
        print("  NOTE: recipient count may still be calculating — check send-checklist.")


def cmd_campaign_update(args: argparse.Namespace) -> None:
    """Update a draft campaign's settings and/or retarget its recipients."""
    # Pure arg validation first — before any API call resolves tags/groups.
    has_segment_flags = any([getattr(args, "tag", None), getattr(args, "not_tag", None),
                             getattr(args, "group", None), getattr(args, "not_group", None),
                             getattr(args, "segment", None)])
    if args.clear_segment and has_segment_flags:
        _die("ERROR: --clear-segment cannot be combined with segment flags.")
    if args.template_id is not None:
        _die(_TEMPLATE_ID_UNSUPPORTED)

    camp = _get_campaign(args.campaign_id)
    _require_draft(camp, "update")
    list_id = camp.get("recipients", {}).get("list_id", "")

    settings_patch: dict = {}
    for flag, key in [("subject", "subject_line"), ("preview_text", "preview_text"),
                      ("from_name", "from_name"), ("reply_to", "reply_to")]:
        value = getattr(args, flag, None)
        if value is not None:
            settings_patch[key] = value

    segment_opts = build_segment_from_args(args, list_id)
    patch: dict = {}
    if settings_patch:
        # PATCH replaces the whole settings object semantics per-key; keep
        # required keys present by merging over current values.
        current = camp.get("settings", {})
        merged = {
            "subject_line": current.get("subject_line", ""),
            "from_name": current.get("from_name", ""),
            "reply_to": current.get("reply_to", ""),
        }
        if current.get("preview_text"):
            merged["preview_text"] = current["preview_text"]
        if current.get("template_id"):
            merged["template_id"] = current["template_id"]
        merged.update(settings_patch)
        patch["settings"] = merged
    if segment_opts or args.clear_segment:
        recipients: dict = {"list_id": list_id}
        if segment_opts:
            recipients["segment_opts"] = segment_opts
        patch["recipients"] = recipients

    if args.ga_slug is not None:
        patch["tracking"] = {"google_analytics": _validate_ga_slug(args.ga_slug)}

    if not patch:
        _die("ERROR: nothing to update — pass at least one settings/segment/tracking flag.")

    seg_desc = ("(unchanged)" if "recipients" not in patch
                else describe_segment_opts(segment_opts) if segment_opts else "whole audience (segment cleared)")
    ga_desc = ("(unchanged)" if "tracking" not in patch
               else patch["tracking"]["google_analytics"] or "(disabled)")
    plan = (f"  PATCH /campaigns/{args.campaign_id}\n"
            f"    Settings: {settings_patch or '(unchanged)'}\n"
            f"    Targeting: {seg_desc}\n"
            f"    GA tracking slug: {ga_desc}")
    if not api.gate(args, plan):
        return

    api.api_patch(f"/campaigns/{args.campaign_id}", patch)
    s = _campaign_summary(_get_campaign(args.campaign_id))
    if args.json:
        _output_json(s)
        return
    print("Campaign updated.")
    _print_summary(s)


_TEMPLATE_ID_UNSUPPORTED = (
    "ERROR: campaign-update --template-id is not supported.\n"
    "  Mailchimp applies a template ONLY to a campaign that has no content yet.\n"
    "  On an existing draft (incl. every replica) both PATCH settings.template_id\n"
    "  and PUT /content {template} are accepted but the content stays unchanged\n"
    "  (verified live 2026-11-24).\n"
    "  Instead:\n"
    "    • new body for this draft:  campaign-content-set --campaign-id ID --file new.html --confirm\n"
    "    • fresh draft from template: campaign-create ... --template-id T --confirm"
)


def _visible_words(html: str) -> list[str]:
    """Lower-cased words of the rendered text (no head/style/script/tags)."""
    body = re.sub(r"(?is)<(head|style|script)\b[^>]*>.*?</\1>", " ", html)
    text = unescape(re.sub(r"(?s)<[^>]+>", " ", body))
    return re.findall(r"\w{3,}", text.lower())


def _html_applied(sent: str, before: str, got: str) -> bool:
    """Did Mailchimp really store `sent`? It appends its own footer and may
    rewrite markup, so compare rendered words, not bytes."""
    if sent.strip() == before.strip():
        return True  # nothing to change — read-back can't tell, and needn't
    if got == before:
        return False
    sent_words = set(_visible_words(sent))
    if not sent_words:
        return got.strip() != before.strip()
    got_words = set(_visible_words(got))
    return len(sent_words & got_words) / len(sent_words) >= 0.9


_CONTENT_SETTLE_SECONDS = 8  # template re-render reverted HTML within ~4 s (live probe)

_TEMPLATE_CONTENT_SET_UNSUPPORTED = (
    "ERROR: campaign {cid} is built on template {tid} —\n"
    "  refusing campaign-content-set. Mailchimp accepts PUT /content {{html}} on such\n"
    "  a campaign, returns the new HTML for ~1 s, then re-renders it from the\n"
    "  template: the HTML silently reverts, only the plain text keeps the new\n"
    "  copy (verified live 2026-11-24). Re-applying a template does not help either.\n"
    "  Working routes (both start a NEW draft; delete this one afterwards):\n"
    "    A) HTML campaign:  campaign-create --audience SLUG [targeting] --subject ... --confirm\n"
    "                       (no --template-id), then campaign-content-set --file new.html --confirm\n"
    "    B) template route: template-upload --file new.html --name ...  →\n"
    "                       campaign-create ... --template-id <new id> --confirm\n"
    "  An HTML campaign can then be replicated and content-set freely."
)


def _visible_words(html: str) -> list[str]:
    """Lower-cased words of the rendered text (no head/style/script/tags)."""
    body = re.sub(r"(?is)<(head|style|script)\b[^>]*>.*?</\1>", " ", html)
    text = unescape(re.sub(r"(?s)<[^>]+>", " ", body))
    return re.findall(r"\w{3,}", text.lower())


def _html_applied(sent: str, before: str, got: str) -> bool:
    """Did Mailchimp really keep `sent`? It appends its own footer and may
    rewrite markup, so compare rendered words, not bytes."""
    if sent.strip() == before.strip():
        return True  # nothing to change — read-back can't tell, and needn't
    if got == before:
        return False
    sent_words, got_words = _visible_words(sent), set(_visible_words(got))
    if not sent_words:
        return got.strip() != before.strip()
    if set(sent_words) != set(_visible_words(before)):
        # The text changed: every new word must be there (catches one-word edits).
        new_words = set(sent_words) - set(_visible_words(before))
        if not new_words <= got_words:
            return False
    return len(set(sent_words) & got_words) / len(set(sent_words)) >= 0.9


def cmd_campaign_content_set(args: argparse.Namespace) -> None:
    """Replace an HTML draft's body from a file, verified by a delayed
    read-back. Refuses template-based drafts (Mailchimp reverts them)."""
    camp = _get_campaign(args.campaign_id)
    _require_draft(camp, "set content on")
    template_id = camp.get("settings", {}).get("template_id")
    # template_id, not content_type: a brand-new empty draft also reports
    # content_type "template" but takes HTML fine (live probe).
    if template_id:
        _die(_TEMPLATE_CONTENT_SET_UNSUPPORTED.format(cid=args.campaign_id, tid=template_id))
    html = read_html_file(args.file)

    plan = (f"  PUT /campaigns/{args.campaign_id}/content\n"
            f"    HTML: {args.file} ({len(html)} chars)\n"
            f"    Plain text: regenerated by Mailchimp from the new HTML\n"
            f"    Images dir: {args.images_dir or '(none)'}\n"
            f"    Then: read-back after {_CONTENT_SETTLE_SECONDS} s that the content really changed")
    if not api.gate(args, plan):
        return

    if args.images_dir:
        _err("Processing images...")
        html = process_html_images(html, args.images_dir, parse_folder_id(args))

    before = api.api_get(f"/campaigns/{args.campaign_id}/content")
    # plain_text "" makes Mailchimp regenerate it from the new HTML.
    api.api_put(f"/campaigns/{args.campaign_id}/content", {"html": html, "plain_text": ""})
    # Read back only after async processing had a chance to undo the write.
    time.sleep(_CONTENT_SETTLE_SECONDS)
    after = api.api_get(f"/campaigns/{args.campaign_id}/content")

    before_html, got_html = before.get("html", ""), after.get("html", "")
    problems = []
    if not _html_applied(html, before_html, got_html):
        problems.append("HTML on the campaign is not the uploaded file")
    text_changed = set(_visible_words(html)) != set(_visible_words(before_html))
    if text_changed and after.get("plain_text", "") == before.get("plain_text", ""):
        problems.append("plain-text part was not regenerated (still the old text)")
    if problems:
        _die("ERROR: Mailchimp accepted the PUT, but the read-back shows:\n"
             + "".join(f"    • {p}\n" for p in problems)
             + f"  Campaign {args.campaign_id} must NOT be tested/sent as is.\n"
             + "  Check it in the UI: " + api.campaign_edit_url(camp.get("web_id", "")))

    output = {"campaign_id": args.campaign_id, "html_chars": len(got_html),
              "plain_text_chars": len(after.get("plain_text", "")),
              "verified": True, "status": "content set"}
    if args.json:
        _output_json(output)
    else:
        print(f"Content set on campaign {args.campaign_id} — verified by read-back "
              f"(HTML {len(got_html)} chars, plain text {output['plain_text_chars']} chars).")


def cmd_campaign_replicate(args: argparse.Namespace) -> None:
    """Duplicate a campaign into a new DRAFT."""
    source = _campaign_summary(_get_campaign(args.campaign_id))
    plan = (f"  POST /campaigns/{args.campaign_id}/actions/replicate\n"
            f"    Source: {source['subject']!r} ({source['status']})\n"
            f"    Result: new DRAFT copy (content + settings + targeting)")
    if not api.gate(args, plan):
        return
    result = api.api_post(f"/campaigns/{args.campaign_id}/actions/replicate")
    s = _campaign_summary(result)
    if args.json:
        _output_json(s)
        return
    print("Campaign replicated — new DRAFT created.")
    _print_summary(s)


def cmd_campaign_resend(args: argparse.Namespace) -> None:
    """Create a resend DRAFT (non-openers by default) from a sent campaign."""
    source = _campaign_summary(_get_campaign(args.campaign_id))
    if source["status"] != "sent":
        _die(f"ERROR: Campaign status is '{source['status']}' — resend drafts "
             f"can only be created from sent campaigns.")
    body = {"shortcut_type": args.type} if args.type else {}
    plan = (f"  POST /campaigns/{args.campaign_id}/actions/create-resend\n"
            f"    Source: {source['subject']!r} (sent {_fmt_dt(source['send_time'])})\n"
            f"    Type: {args.type or 'to_non_openers (default)'}\n"
            f"    Result: new DRAFT — nothing is sent")
    if not api.gate(args, plan):
        return
    result = api.api_post(f"/campaigns/{args.campaign_id}/actions/create-resend", body)
    s = _campaign_summary(result)
    if args.json:
        _output_json(s)
        return
    print("Resend DRAFT created (NOT sent).")
    _print_summary(s)


def cmd_campaign_delete(args: argparse.Namespace) -> None:
    """Delete a campaign. Drafts only unless --force (sent = reports lost!)."""
    camp = _get_campaign(args.campaign_id)
    s = _campaign_summary(camp)
    _require_draft(camp, "delete", force=args.force)
    warning = ("    ⚠ Campaign is NOT a draft — deleting removes its REPORTS forever!\n"
               if s["status"] not in ("save", "paused") else "")
    plan = (f"  DELETE /campaigns/{args.campaign_id}\n"
            f"{warning}"
            f"    Subject: {s['subject']!r} (status {s['status']})")
    if not api.gate(args, plan):
        return
    api.api_delete(f"/campaigns/{args.campaign_id}")
    output = {"campaign_id": args.campaign_id, "subject": s["subject"], "status": "deleted"}
    if args.json:
        _output_json(output)
    else:
        print(f"Campaign {args.campaign_id} ({s['subject']!r}) deleted.")


# ---------------------------------------------------------------------------
# Test email (direct write — benign) and the HARD-GATED send
# ---------------------------------------------------------------------------

# MAILCHIMP_TRACKING=off: Mailchimp click tracking + GA tagging OFF (own UTM).
# campaign-create stores it that way, but the UI "Settings & Tracking" dialog
# pre-ticks GA link tracking and a Save there persists it — so the delivery
# verbs re-check right before acting.
_TRACKING_OFF: dict[str, Any] = {"html_clicks": False, "text_clicks": False,
                                 "google_analytics": ""}


def _tracking_drift(camp: dict[str, Any]) -> dict[str, Any]:
    t = camp.get("tracking") or {}
    return {k: t.get(k) for k, off in _TRACKING_OFF.items() if t.get(k, off) != off}


def _enforce_tracking_off(camp: dict[str, Any], keep: bool, action: str) -> None:
    """Turn GA tagging + Mailchimp click tracking off on a draft before
    `action` (only with MAILCHIMP_TRACKING=off); --keep-tracking leaves a deliberate setup (e.g. --ga-slug) alone.
    Verified by read-back — dies if Mailchimp did not take the change."""
    if not api.tracking_off():
        return
    drift = _tracking_drift(camp)
    if not drift:
        return
    cid = camp.get("id", "")
    if keep:
        _err(f"NOTE: tracking left as set (--keep-tracking): {drift}")
        return
    current = camp.get("settings", {})
    settings = {k: current[k] for k in ("subject_line", "from_name", "reply_to")
                if current.get(k)}
    patch: dict[str, Any] = {"tracking": dict(_TRACKING_OFF)}
    if settings:
        patch["settings"] = settings
    api.api_patch(f"/campaigns/{cid}", patch)
    left = _tracking_drift(_get_campaign(cid))
    if left:
        _die(f"ERROR: could not turn tracking off before {action} (still {left}). "
             f"Refusing to {action}; fix Settings & Tracking or pass --keep-tracking.")
    _err(f"Tracking turned OFF before {action} (was {drift}) — own UTM only. "
         f"Pass --keep-tracking to keep a deliberate setup.")


def cmd_test_email(args: argparse.Namespace) -> None:
    """Send test email(s) for a campaign (direct write)."""
    camp = _get_campaign(args.campaign_id)
    if camp.get("status") in ("save", "paused"):
        _enforce_tracking_off(camp, args.keep_tracking, "test-email")
    emails = [e.strip() for e in args.email.split(",")]
    api.api_post(f"/campaigns/{args.campaign_id}/actions/test",
                 {"test_emails": emails, "send_type": "html"})
    output = {"campaign_id": args.campaign_id, "test_emails": emails, "status": "sent"}
    if args.json:
        _output_json(output)
    else:
        print("Test email sent successfully.")
        print(f"  Campaign ID: {args.campaign_id}")
        print(f"  Sent to: {', '.join(emails)}")


def _confirm_subject_gate(camp: dict[str, Any], confirm_subject: str, action: str) -> str:
    """Hard gate: --confirm-subject must exactly match one of the campaign's
    real subject lines (any variant for A/B campaigns). Returns the matched
    subject; dies on mismatch."""
    subjects = _campaign_subjects(camp)
    for subject in subjects:
        if confirm_subject.strip() == subject.strip():
            return subject
    expected = " | ".join(repr(s) for s in subjects) or "(no subject set)"
    _die(f"ERROR: --confirm-subject does not match the campaign's real subject line.\n"
         f"  Expected: {expected}\n"
         f"  Got:      {confirm_subject!r}\n"
         f"  Refusing to {action}. Pass the exact subject line to confirm.")


def _checklist_gate(campaign_id: str, force: bool, action: str) -> None:
    """Mailchimp's own send-checklist must pass; --force overrides ONLY this."""
    checklist = api.api_get(f"/campaigns/{campaign_id}/send-checklist")
    if not checklist.get("is_ready", False) and not force:
        _err(f"ERROR: Campaign is NOT ready to {action} per Mailchimp send-checklist:")
        for item in checklist.get("items", []):
            if item.get("type") in ("error", "warning"):
                _err(f"    [{item.get('type')}] {item.get('heading', '')}: {item.get('details', '')}")
        _die("  Fix the issues, or pass --force to override (not recommended).")


def cmd_campaign_send(args: argparse.Namespace) -> None:
    """Send a draft campaign. HARD-GATED — requires --confirm-subject match."""
    camp = _get_campaign(args.campaign_id)
    status = camp.get("status", "")
    subject = camp.get("settings", {}).get("subject_line", "") \
        or " / ".join(_campaign_subjects(camp))
    recipients = camp.get("recipients", {})

    if status not in ("save", "paused"):
        _die(f"ERROR: Campaign status is '{status}', refusing to send. "
             f"Only draft campaigns ('save') can be sent by this command.")

    _confirm_subject_gate(camp, args.confirm_subject, "send")
    _enforce_tracking_off(camp, args.keep_tracking, "send")
    _checklist_gate(args.campaign_id, args.force, "send")

    api.api_post(f"/campaigns/{args.campaign_id}/actions/send")

    output = {
        "campaign_id": args.campaign_id,
        "subject": subject,
        "list_name": recipients.get("list_name", ""),
        "segment_text": recipients.get("segment_text", ""),
        "recipient_count": recipients.get("recipient_count"),
        "status": "sending",
    }
    if args.json:
        _output_json(output)
        return
    print("Campaign SENT.")
    print(f"  Campaign ID: {args.campaign_id}")
    print(f"  Subject: {subject}")
    print(f"  Audience: {output['list_name']} (recipients: {output['recipient_count']})")
    if output["segment_text"]:
        print(f"  Segment: {output['segment_text']}")
    print("  Mailchimp is now delivering the campaign.")


# ---------------------------------------------------------------------------
# Scheduling: HARD-GATED schedule + the stop verbs (unschedule, cancel-send)
# ---------------------------------------------------------------------------

def _parse_schedule_time(raw: str) -> datetime:
    """--schedule-time → aware UTC datetime on a quarter-hour boundary.

    Mailchimp only accepts :00/:15/:30/:45; the timezone must be explicit
    so a CET timestamp is never silently mistaken for UTC.
    """
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        _die(f"ERROR: --schedule-time is not a valid ISO 8601 timestamp: {raw!r} "
             f"(example: 2026-09-01T18:00:00+02:00 or ...T16:00:00Z)")
    if dt.tzinfo is None:
        _die("ERROR: --schedule-time must include a timezone (Z or +HH:MM) — "
             "Mailchimp schedules in UTC and a bare local time is ambiguous.")
    utc = dt.astimezone(timezone.utc)
    if utc <= datetime.now(timezone.utc):
        _die(f"ERROR: --schedule-time is in the past (UTC {utc.isoformat()}).")
    if utc.minute % 15 != 0 or utc.second != 0 or utc.microsecond != 0:
        floor = utc.replace(minute=utc.minute - utc.minute % 15, second=0, microsecond=0)
        _die("ERROR: Mailchimp only schedules on quarter-hours (:00/:15/:30/:45 UTC).\n"
             f"  Requested: {utc.isoformat()}\n"
             f"  Nearest slots: {floor.isoformat()} or "
             f"{(floor + timedelta(minutes=15)).isoformat()}")
    return utc


def cmd_campaign_schedule(args: argparse.Namespace) -> None:
    """Schedule a draft for a future send. HARD-GATED like campaign-send:
    exact --confirm-subject + draft status + send-checklist must pass
    (--force overrides the checklist ONLY)."""
    when = _parse_schedule_time(args.schedule_time)

    if args.timewarp and (args.batch_count or args.batch_delay):
        _die("ERROR: --timewarp and batch delivery are mutually exclusive.")
    if bool(args.batch_count) != bool(args.batch_delay):
        _die("ERROR: batch delivery needs BOTH --batch-count and --batch-delay.")

    camp = _get_campaign(args.campaign_id)
    status = camp.get("status", "")
    if status not in ("save", "paused"):
        _die(f"ERROR: Campaign status is '{status}', refusing to schedule. "
             f"Only draft campaigns can be scheduled "
             f"(already scheduled? see campaign-unschedule).")

    subject = _confirm_subject_gate(camp, args.confirm_subject, "schedule")
    _enforce_tracking_off(camp, args.keep_tracking, "schedule")
    _checklist_gate(args.campaign_id, args.force, "schedule")

    body: dict[str, Any] = {"schedule_time": when.isoformat()}
    if args.timewarp:
        body["timewarp"] = True
    if args.batch_count:
        body["batch_delivery"] = {"batch_count": args.batch_count,
                                  "batch_delay": args.batch_delay}

    api.api_post(f"/campaigns/{args.campaign_id}/actions/schedule", body,
                 error_hints={400: "Timewarp and batch delivery are paid-plan features."})

    recipients = camp.get("recipients", {})
    output = {
        "campaign_id": args.campaign_id,
        "subject": subject,
        "list_name": recipients.get("list_name", ""),
        "recipient_count": recipients.get("recipient_count"),
        "schedule_time_utc": when.isoformat(),
        "status": "schedule",
    }
    if args.json:
        _output_json(output)
        return
    print("Campaign SCHEDULED.")
    print(f"  Campaign ID: {args.campaign_id}")
    print(f"  Subject: {subject}")
    print(f"  Sends at: {when.isoformat()} (UTC)")
    print(f"  Audience: {output['list_name']} (recipients: {output['recipient_count']})")
    print("  Undo anytime before the send: campaign-unschedule --campaign-id "
          f"{args.campaign_id} --confirm")


def cmd_campaign_unschedule(args: argparse.Namespace) -> None:
    """Cancel a scheduled send — the campaign returns to draft. Stop verb:
    only ever PREVENTS delivery."""
    camp = _get_campaign(args.campaign_id)
    s = _campaign_summary(camp)
    if s["status"] != "schedule":
        _die(f"ERROR: Campaign status is '{s['status']}' — only scheduled "
             f"campaigns can be unscheduled.")
    plan = (f"  POST /campaigns/{args.campaign_id}/actions/unschedule\n"
            f"    Subject: {s['subject']!r}\n"
            f"    Currently scheduled for: {_fmt_dt(s['send_time']) or '?'}\n"
            f"    Effect: send cancelled, campaign back to DRAFT")
    if not api.gate(args, plan):
        return
    api.api_post(f"/campaigns/{args.campaign_id}/actions/unschedule")
    output = {"campaign_id": args.campaign_id, "subject": s["subject"], "status": "save"}
    if args.json:
        _output_json(output)
    else:
        print(f"Campaign {args.campaign_id} unscheduled — back to draft, nothing will send.")


def cmd_campaign_cancel_send(args: argparse.Namespace) -> None:
    """Halt an in-flight send (Mailchimp Pro feature). Stop verb: only ever
    PREVENTS delivery — recipients already sent to keep their copy."""
    camp = _get_campaign(args.campaign_id)
    s = _campaign_summary(camp)
    plan = (f"  POST /campaigns/{args.campaign_id}/actions/cancel-send\n"
            f"    Subject: {s['subject']!r} (status {s['status']})\n"
            f"    Effect: halts remaining deliveries of an in-flight send\n"
            f"    NOTE: requires Mailchimp Pro; already-delivered emails stay delivered")
    if not api.gate(args, plan):
        return
    api.api_post(f"/campaigns/{args.campaign_id}/actions/cancel-send",
                 error_hints={403: "cancel-send is a Mailchimp Pro feature — "
                                   "this account's plan cannot halt an in-flight send."})
    output = {"campaign_id": args.campaign_id, "subject": s["subject"], "status": "canceled"}
    if args.json:
        _output_json(output)
    else:
        print(f"Campaign {args.campaign_id} send canceled — remaining deliveries halted.")


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def cmd_search_campaigns(args: argparse.Namespace) -> None:
    """Full-text campaign search (subject, content) across the account."""
    data = api.api_get("/search-campaigns", {"query": args.query})
    rows = [_campaign_summary(r.get("campaign", {})) for r in data.get("results", [])]
    if args.json:
        _output_json(rows)
        return
    if not rows:
        print(f"No campaigns matching {args.query!r}.")
        return
    print(f"Campaigns matching {args.query!r} ({len(rows)}):")
    print(f"{'Created':<17} {'Status':<9} {'Subject':<44} {'ID':<12}")
    print("-" * 84)
    for r in rows:
        print(f"{_fmt_dt(r['create_time']):<17} {r['status']:<9} "
              f"{_truncate(r['subject'], 44):<44} {r['campaign_id']:<12}")

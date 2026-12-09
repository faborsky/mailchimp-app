"""Argparse wiring + dispatch. Every subcommand is registered by exactly one
_cmd() call that both adds the parser and binds the handler — parser/dispatch
parity by construction.

Writes default to a DRY-RUN plan; add --confirm to execute. The exception is
campaign-send, which has its own stricter gate (--confirm-subject + Mailchimp
send-checklist) — see commands/campaigns.py.
"""

from __future__ import annotations

import argparse
import os
import signal
import sys

from mchimp import __version__, api
from mchimp.commands.audiences import (
    cmd_account,
    cmd_audiences,
    cmd_growth_history,
    cmd_ping,
)
from mchimp.commands.campaigns import (
    CAMPAIGN_STATUSES,
    RESEND_TYPES,
    VARIATE_WINNERS,
    add_segment_args,
    cmd_campaign_cancel_send,
    cmd_campaign_content_get,
    cmd_campaign_content_set,
    cmd_campaign_create,
    cmd_campaign_delete,
    cmd_campaign_get,
    cmd_campaign_replicate,
    cmd_campaign_resend,
    cmd_campaign_schedule,
    cmd_campaign_send,
    cmd_campaign_unschedule,
    cmd_campaign_update,
    cmd_campaigns,
    cmd_search_campaigns,
    cmd_send_checklist,
    cmd_test_email,
)
from mchimp.commands.files import cmd_files, cmd_image_upload
from mchimp.commands.folders import cmd_folders
from mchimp.commands.members import (
    cmd_member_add,
    cmd_member_archive,
    cmd_member_get,
    cmd_member_tag,
    cmd_members,
    cmd_merge_fields,
)
from mchimp.commands.reports import (
    cmd_abuse_reports,
    cmd_click_details,
    cmd_domain_performance,
    cmd_email_activity,
    cmd_link_clickers,
    cmd_open_details,
    cmd_report,
    cmd_reports,
    cmd_sent_to,
    cmd_sub_reports,
    cmd_unsubscribes,
)
from mchimp.commands.segments import (
    cmd_segment_create,
    cmd_segment_delete,
    cmd_segment_members_add,
    cmd_segment_members_remove,
    cmd_segment_update,
)
from mchimp.commands.targeting import cmd_groups, cmd_segments, cmd_tag_search, cmd_tags
from mchimp.commands.templates import (
    cmd_template_delete,
    cmd_template_update,
    cmd_template_upload,
    cmd_templates,
)


# ---------------------------------------------------------------------------
# Visual signature — humans only. Printed ONLY when stdout is a TTY and the
# run isn't --json, so pipes, scripts and agent tool-calls always get clean,
# token-free output.
# ---------------------------------------------------------------------------

_ART = [
    " ██████╗ ██╗  ██╗ ██╗ ███╗   ███╗ ██████╗ ",
    "██╔════╝ ██║  ██║ ██║ ████╗ ████║ ██╔══██╗",
    "██║      ███████║ ██║ ██╔████╔██║ ██████╔╝",
    "██║      ██╔══██║ ██║ ██║╚██╔╝██║ ██╔═══╝ ",
    "╚██████╗ ██║  ██║ ██║ ██║ ╚═╝ ██║ ██║     ",
    " ╚═════╝ ╚═╝  ╚═╝ ╚═╝ ╚═╝     ╚═╝ ╚═╝     ",
]


def _print_banner() -> None:
    if not sys.stdout.isatty() or "--json" in sys.argv:
        return
    use_color = "NO_COLOR" not in os.environ
    yellow = "\033[38;5;220m" if use_color else ""   # Mailchimp Cavendish yellow
    dim = "\033[2m" if use_color else ""
    bold = "\033[1m" if use_color else ""
    reset = "\033[0m" if use_color else ""
    info = [
        "",
        f"{bold}Mailchimp CLI{reset} v{__version__}",
        f"{dim}kampaně · šablony · členové · segmenty · reporty{reset}",
        f"{dim}./run.sh <příkaz> --help · drafts-first, send hard-gated{reset}",
        f"{dim}by Jindřich Fáborský · AIFirst.cz{reset}",
        "",
    ]
    for art_line, info_line in zip(_ART, info):
        print(f"{yellow}{art_line}{reset}   {info_line}")
    print()


def _cmd(sub, name: str, func, help_: str, *, write: bool = False):
    """Add a subcommand; writes get --confirm (default = dry-run plan)."""
    sp = sub.add_parser(name, help=help_ + (" [write]" if write else ""))
    if write:
        sp.add_argument("--confirm", action="store_true",
                        help="Actually write (default: dry-run plan)")
    sp.add_argument("--json", action="store_true", help="JSON output")
    sp.add_argument("--account", default=argparse.SUPPRESS,
                    help="Named account (MAILCHIMP_API_KEY_<NAME> in .env); default key if omitted")
    sp.set_defaults(func=func)
    return sp


def _audience_arg(sp, required: bool = True,
                  help_: str = "Audience slug (list them with 'audiences')") -> None:
    sp.add_argument("--audience", required=required, help=help_)


def _campaign_ref_args(sp) -> None:
    """--campaign-id / --latest --audience selector for report commands."""
    sp.add_argument("--campaign-id", help="Campaign ID (or use --latest)")
    sp.add_argument("--latest", action="store_true",
                    help="Use the most recent sent campaign for --audience")
    sp.add_argument("--audience", help="Audience slug (with --latest)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mailchimp_cli",
        description="Mailchimp CLI — campaigns, templates, members, segments, reports. "
                    "Writes default to dry-run; add --confirm to execute.",
        epilog="SAFETY: campaigns are always created as DRAFT. Sending is possible only "
               "via the hard-gated 'campaign-send', deferred sending only via the equally "
               "hard-gated 'campaign-schedule' (both require --confirm-subject matching "
               "the real subject line).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--account", default=None,
                        help="Named account (MAILCHIMP_API_KEY_<NAME> in .env), e.g. 'mf'. "
                             "Also via MAILCHIMP_ACCOUNT. Default: MAILCHIMP_API_KEY")
    sub = parser.add_subparsers(dest="command", required=True)

    # ----- Setup & audiences ----------------------------------------------
    _cmd(sub, "ping", cmd_ping, "API health + key check")
    _cmd(sub, "account", cmd_account, "Account snapshot (plan, totals, contact)")
    _cmd(sub, "audiences", cmd_audiences, "List audiences with stats (refreshes slug cache)")

    sp = _cmd(sub, "growth-history", cmd_growth_history, "Monthly audience growth")
    _audience_arg(sp)
    sp.add_argument("--months", type=int, default=12, help="Months back (default 12)")

    # ----- Targeting data -------------------------------------------------
    sp = _cmd(sub, "tags", cmd_tags, "List tags (static segments) with member counts")
    _audience_arg(sp)

    sp = _cmd(sub, "groups", cmd_groups, "List interest groups (category/group) with ids")
    _audience_arg(sp)

    sp = _cmd(sub, "segments", cmd_segments, "List saved segments (tags excluded)")
    _audience_arg(sp)

    sp = _cmd(sub, "tag-search", cmd_tag_search, "Search tags by name on an audience")
    _audience_arg(sp)
    sp.add_argument("--name", required=True, help="Tag name (or its beginning) to search for")

    # ----- Segment CRUD ---------------------------------------------------
    sp = _cmd(sub, "segment-create", cmd_segment_create,
              "Create a segment: --static (= new tag) or condition flags", write=True)
    _audience_arg(sp)
    sp.add_argument("--name", required=True, help="Segment name")
    sp.add_argument("--static", action="store_true",
                    help="Create a STATIC segment (= a new tag)")
    sp.add_argument("--email", help="Initial members for --static (comma-separated)")
    add_segment_args(sp, include_saved=False)

    sp = _cmd(sub, "segment-update", cmd_segment_update,
              "Rename a segment / replace a saved segment's conditions", write=True)
    _audience_arg(sp)
    sp.add_argument("--segment-id", required=True)
    sp.add_argument("--name", help="New segment name")
    add_segment_args(sp, include_saved=False)

    sp = _cmd(sub, "segment-delete", cmd_segment_delete,
              "Delete a segment (static = TAG: needs --force!)", write=True)
    _audience_arg(sp)
    sp.add_argument("--segment-id", required=True)
    sp.add_argument("--force", action="store_true",
                    help="Required for STATIC segments — deleting one deletes the tag")

    sp = _cmd(sub, "segment-members-add", cmd_segment_members_add,
              "Bulk-add members to a static segment (tag)", write=True)
    _audience_arg(sp)
    sp.add_argument("--segment-id", required=True)
    sp.add_argument("--email", required=True, help="Email address(es), comma-separated")

    sp = _cmd(sub, "segment-members-remove", cmd_segment_members_remove,
              "Bulk-remove members from a static segment (tag)", write=True)
    _audience_arg(sp)
    sp.add_argument("--segment-id", required=True)
    sp.add_argument("--email", required=True, help="Email address(es), comma-separated")

    # ----- Campaigns ------------------------------------------------------
    sp = _cmd(sub, "campaigns", cmd_campaigns, "List campaigns incl. drafts")
    sp.add_argument("--status", choices=CAMPAIGN_STATUSES, help="Filter by status")
    sp.add_argument("--audience", help="Filter by audience slug")
    sp.add_argument("--count", type=int, default=20, help="Number of campaigns (default 20)")

    sp = _cmd(sub, "campaign-get", cmd_campaign_get, "Campaign detail")
    sp.add_argument("--campaign-id", required=True)

    sp = _cmd(sub, "campaign-create", cmd_campaign_create,
              "Create a DRAFT campaign (regular or A/B)", write=True)
    _audience_arg(sp)
    sp.add_argument("--subject", help="Email subject line (or use --variate-subject for A/B)")
    sp.add_argument("--variate-subject", action="append", dest="variate_subject",
                    help="A/B test subject variant (repeat 2-8x; excludes --subject)")
    sp.add_argument("--variate-winner", choices=VARIATE_WINNERS, default="manual",
                    help="How the A/B winner is picked (default manual = you decide)")
    sp.add_argument("--variate-wait-hours", type=int, default=0,
                    help="Hours before the winner sends to the rest (opens/clicks only)")
    sp.add_argument("--variate-test-size", type=int, default=50,
                    help="Percent of recipients in the test phase, 10-100 (default 50)")
    sp.add_argument("--preview-text", default="", help="Preview/preheader text")
    sp.add_argument("--from-name", default=None,
                    help="Sender name (default: the audience's campaign defaults)")
    sp.add_argument("--reply-to", default=None,
                    help="Reply-to email (default: the audience's campaign defaults)")
    sp.add_argument("--template-id", help="Template ID to use")
    sp.add_argument("--ga-slug", dest="ga_slug", default=None,
                    help="Google Analytics tracking slug for this campaign (max 50 bytes)")
    add_segment_args(sp)

    sp = _cmd(sub, "campaign-update", cmd_campaign_update,
              "Update a draft's settings and/or retarget recipients", write=True)
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--subject", default=None)
    sp.add_argument("--preview-text", default=None)
    sp.add_argument("--from-name", default=None)
    sp.add_argument("--reply-to", default=None)
    sp.add_argument("--template-id", default=None,
                    help="NOT SUPPORTED (Mailchimp ignores it on drafts with content) — "
                         "use campaign-content-set; kept only to fail loudly")
    sp.add_argument("--ga-slug", dest="ga_slug", default=None,
                    help="Google Analytics tracking slug ('' disables GA tracking)")
    sp.add_argument("--clear-segment", action="store_true",
                    help="Remove segment targeting (whole audience)")
    add_segment_args(sp)

    sp = _cmd(sub, "campaign-content-get", cmd_campaign_content_get, "Fetch campaign HTML")
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--out", help="Write HTML to this file")

    sp = _cmd(sub, "campaign-content-set", cmd_campaign_content_set,
              "Replace an HTML draft's body from a file (read-back verified; refuses template drafts)", write=True)
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--file", required=True, help="Path to HTML file")
    sp.add_argument("--images-dir", help="Directory with images (replaces relative src paths)")
    sp.add_argument("--folder-id", help="File Manager folder ID for uploaded images")

    sp = _cmd(sub, "campaign-replicate", cmd_campaign_replicate,
              "Duplicate a campaign into a new DRAFT", write=True)
    sp.add_argument("--campaign-id", required=True)

    sp = _cmd(sub, "campaign-resend", cmd_campaign_resend,
              "Create a resend DRAFT from a sent campaign (non-openers default)", write=True)
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--type", choices=RESEND_TYPES, default=None,
                    help="Resend audience (default to_non_openers)")

    sp = _cmd(sub, "campaign-delete", cmd_campaign_delete, "Delete a campaign (drafts only)", write=True)
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--force", action="store_true",
                    help="Delete even sent campaigns (their REPORTS are lost!)")

    sp = _cmd(sub, "test-email", cmd_test_email, "Send test email for a campaign (direct write)")
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--email", required=True, help="Test email address(es), comma-separated")
    sp.add_argument("--keep-tracking", action="store_true",
                    help="With MAILCHIMP_TRACKING=off: keep GA tagging / click "
                         "tracking as set instead of turning it OFF")

    sp = _cmd(sub, "send-checklist", cmd_send_checklist, "Send-readiness checklist (read-only)")
    sp.add_argument("--campaign-id", required=True)

    # campaign-send has its own stricter gate — no generic --confirm.
    sp = _cmd(sub, "campaign-send", cmd_campaign_send,
              "SEND a draft campaign (hard-gated: exact --confirm-subject required)")
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--confirm-subject", required=True,
                    help="Exact subject line of the campaign, as a safety confirmation")
    sp.add_argument("--force", action="store_true",
                    help="Override a NOT-ready send-checklist (not recommended)")
    sp.add_argument("--keep-tracking", action="store_true",
                    help="With MAILCHIMP_TRACKING=off: keep GA tagging / click "
                         "tracking as set instead of turning it OFF")

    # campaign-schedule shares campaign-send's hard gate — no generic --confirm.
    sp = _cmd(sub, "campaign-schedule", cmd_campaign_schedule,
              "SCHEDULE a draft for a future send (hard-gated like campaign-send)")
    sp.add_argument("--campaign-id", required=True)
    sp.add_argument("--schedule-time", required=True,
                    help="ISO 8601 with timezone, quarter-hours only "
                         "(e.g. 2026-09-01T18:00:00+02:00)")
    sp.add_argument("--confirm-subject", required=True,
                    help="Exact subject line of the campaign, as a safety confirmation")
    sp.add_argument("--timewarp", action="store_true",
                    help="Deliver at the recipient's local time (paid feature; "
                         "excludes batch delivery)")
    sp.add_argument("--batch-count", type=int, default=None,
                    help="Split the send into N batches (paid feature; with --batch-delay)")
    sp.add_argument("--batch-delay", type=int, default=None,
                    help="Minutes between batches (with --batch-count)")
    sp.add_argument("--force", action="store_true",
                    help="Override a NOT-ready send-checklist (not recommended)")
    sp.add_argument("--keep-tracking", action="store_true",
                    help="With MAILCHIMP_TRACKING=off: keep GA tagging / click "
                         "tracking as set instead of turning it OFF")

    sp = _cmd(sub, "campaign-unschedule", cmd_campaign_unschedule,
              "Cancel a scheduled send — campaign returns to draft", write=True)
    sp.add_argument("--campaign-id", required=True)

    sp = _cmd(sub, "campaign-cancel-send", cmd_campaign_cancel_send,
              "Halt an in-flight send (Mailchimp Pro only)", write=True)
    sp.add_argument("--campaign-id", required=True)

    sp = _cmd(sub, "search-campaigns", cmd_search_campaigns,
              "Full-text campaign search across the account")
    sp.add_argument("--query", required=True, help="Search term (subject, content)")

    # ----- Templates ------------------------------------------------------
    sp = _cmd(sub, "templates", cmd_templates, "List user templates")
    sp.add_argument("--count", type=int, default=25)

    sp = _cmd(sub, "template-upload", cmd_template_upload, "Upload HTML as NEW template (direct write)")
    sp.add_argument("--file", required=True, help="Path to HTML file")
    sp.add_argument("--name", required=True, help="Template name in Mailchimp")
    sp.add_argument("--images-dir", help="Directory with images (replaces relative src paths)")
    sp.add_argument("--folder-id", help="File Manager folder ID for uploaded images")

    sp = _cmd(sub, "template-update", cmd_template_update, "Replace template HTML/name", write=True)
    sp.add_argument("--template-id", required=True)
    sp.add_argument("--file", help="Path to new HTML file")
    sp.add_argument("--name", help="New template name")
    sp.add_argument("--images-dir", help="Directory with images (replaces relative src paths)")
    sp.add_argument("--folder-id", help="File Manager folder ID for uploaded images")

    sp = _cmd(sub, "template-delete", cmd_template_delete, "Delete a template", write=True)
    sp.add_argument("--template-id", required=True)

    # ----- Members --------------------------------------------------------
    sp = _cmd(sub, "members", cmd_members, "Export audience members (read-only, PII — keep local)")
    _audience_arg(sp)
    sp.add_argument("--tag", default=None, help="Filter to members carrying this tag")

    sp = _cmd(sub, "member-get", cmd_member_get, "Look up one member by email")
    sp.add_argument("--email", required=True)
    sp.add_argument("--audience", help="Audience slug (omit to search across audiences)")
    sp.add_argument("--activity", action="store_true",
                    help="Include recent activity feed (requires --audience)")

    sp = _cmd(sub, "member-tag", cmd_member_tag, "Add/remove tag(s) on member(s)", write=True)
    sp.add_argument("--audience", required=True)
    sp.add_argument("--email", required=True, help="Email address(es), comma-separated")
    sp.add_argument("--tag", action="append", required=True, help="Tag name (repeatable)")
    sp.add_argument("--remove", action="store_true", help="Remove the tag(s) instead of adding")

    sp = _cmd(sub, "member-add", cmd_member_add, "Add a member to an audience", write=True)
    sp.add_argument("--audience", required=True)
    sp.add_argument("--email", required=True)
    sp.add_argument("--status", required=True, choices=["subscribed", "pending"],
                    help="'pending' sends a double opt-in confirmation email")
    sp.add_argument("--merge", action="append", help="Merge field KEY=value (repeatable)")
    sp.add_argument("--tag", action="append", help="Tag to apply (repeatable)")

    sp = _cmd(sub, "member-archive", cmd_member_archive,
              "Archive a member (reversible; permanent delete not implemented)", write=True)
    sp.add_argument("--audience", required=True)
    sp.add_argument("--email", required=True)

    sp = _cmd(sub, "merge-fields", cmd_merge_fields,
              "List an audience's merge fields (KEYs for member-add --merge)")
    _audience_arg(sp)

    # ----- Reports --------------------------------------------------------
    sp = _cmd(sub, "reports", cmd_reports, "Recent sent campaigns with headline stats")
    sp.add_argument("--count", type=int, default=10, help="Number of campaigns (default 10)")
    sp.add_argument("--audience", help="Filter by audience slug")

    sp = _cmd(sub, "report", cmd_report, "Full report for one campaign incl. top links")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "click-details", cmd_click_details, "Per-URL click stats for a campaign")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "unsubscribes", cmd_unsubscribes, "Who unsubscribed + reason (PII — keep local)")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "domain-performance", cmd_domain_performance,
              "Deliverability by recipient domain")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "abuse-reports", cmd_abuse_reports, "Spam complaints for a campaign")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "link-clickers", cmd_link_clickers,
              "WHO clicked a specific link (PII — keep local)")
    _campaign_ref_args(sp)
    sp.add_argument("--link-id", help="Link id (see click-details --json)")
    sp.add_argument("--url", help="Or: URL substring matching exactly one link")

    sp = _cmd(sub, "open-details", cmd_open_details,
              "WHO opened a campaign (PII — keep local)")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "sent-to", cmd_sent_to,
              "WHO received a campaign + delivery status (PII — keep local)")
    _campaign_ref_args(sp)

    sp = _cmd(sub, "email-activity", cmd_email_activity,
              "Per-recipient event timeline (PII — keep local)")
    _campaign_ref_args(sp)
    sp.add_argument("--since", help="Only events after this ISO 8601 timestamp")
    sp.add_argument("--email", help="Narrow to one member's timeline")

    sp = _cmd(sub, "sub-reports", cmd_sub_reports,
              "Per-variant results of an A/B (variate) campaign")
    _campaign_ref_args(sp)

    # ----- File Manager ---------------------------------------------------
    sp = _cmd(sub, "image-upload", cmd_image_upload, "Upload image to File Manager (direct write)")
    sp.add_argument("--file", required=True, help="Path to image file")
    sp.add_argument("--folder-id", help="File Manager folder ID")

    sp = _cmd(sub, "files", cmd_files, "List File Manager files")
    sp.add_argument("--count", type=int, default=25)

    sp = _cmd(sub, "folders", cmd_folders,
              "List folders (campaign/template/file) with their ids")
    sp.add_argument("--type", choices=["campaign", "template", "file"],
                    help="Only one folder kind (default: all three)")

    return parser


def main() -> None:
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)

    _print_banner()
    # parse_args first: --help/--version must work before .env is filled in.
    parser = build_parser()
    args = parser.parse_args()
    api.select_account(args.account or os.getenv("MAILCHIMP_ACCOUNT", ""))
    api.check_config()
    try:
        args.func(args)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()

"""Behavioural tests for the v3.0.0 command additions: hard-gated
scheduling, stop verbs, A/B variate campaigns, GA tracking, segment CRUD,
link-clickers resolution and folders."""

import pytest

from mchimp import api
from mchimp.cli import build_parser
from mchimp.commands.campaigns import (
    cmd_campaign_create,
    cmd_campaign_schedule,
    cmd_campaign_send,
    cmd_campaign_unschedule,
)
from mchimp.commands.folders import cmd_folders
from mchimp.commands.reports import cmd_link_clickers
from mchimp.commands.segments import (
    cmd_segment_create,
    cmd_segment_delete,
    cmd_segment_members_add,
)


LISTS = {"lists": [
    {"id": "l1", "name": "Newsletter",
     "campaign_defaults": {"from_name": "Newsletter", "from_email": "news@example.com"}},
]}

DRAFT = {
    "id": "c1", "status": "save", "web_id": 111,
    "settings": {"subject_line": "Zářijové novinky"},
    "recipients": {"list_id": "l1", "list_name": "Newsletter", "recipient_count": 100},
}

VARIATE_DRAFT = {
    "id": "c2", "status": "save", "web_id": 222, "type": "variate",
    "settings": {},
    "variate_settings": {"subject_lines": ["Varianta A", "Varianta B"],
                         "winner_criteria": "manual"},
    "recipients": {"list_id": "l1", "list_name": "Newsletter", "recipient_count": 100},
}

READY = {"is_ready": True, "items": []}
NOT_READY = {"is_ready": False,
             "items": [{"type": "error", "heading": "Content", "details": "missing"}]}


def _args(argv):
    return build_parser().parse_args(argv)


def _schedule_args(*extra, time="2030-09-01T18:00:00Z", subject="Zářijové novinky"):
    return _args(["campaign-schedule", "--campaign-id", "c1",
                  "--schedule-time", time, "--confirm-subject", subject, *extra])


# ---------------------------------------------------------------------------
# campaign-schedule gate matrix
# ---------------------------------------------------------------------------

def _route_draft(fake_api, camp=DRAFT, checklist=READY):
    fake_api.route("GET", f"/campaigns/{camp['id']}/send-checklist", checklist)
    fake_api.route("GET", f"/campaigns/{camp['id']}", camp)
    return fake_api


def test_schedule_happy_path_posts_quarter_hour_utc(fake_api, capsys):
    _route_draft(fake_api)
    cmd_campaign_schedule(_schedule_args())
    posts = fake_api.calls_for("POST", "/campaigns/c1/actions/schedule")
    assert len(posts) == 1
    assert posts[0][2] == {"schedule_time": "2030-09-01T18:00:00+00:00"}
    assert "SCHEDULED" in capsys.readouterr().out


def test_schedule_converts_cet_to_utc(fake_api):
    _route_draft(fake_api)
    cmd_campaign_schedule(_schedule_args(time="2030-09-01T18:00:00+02:00"))
    posts = fake_api.calls_for("POST", "/campaigns/c1/actions/schedule")
    assert posts[0][2]["schedule_time"] == "2030-09-01T16:00:00+00:00"


def test_schedule_rejects_non_quarter_hour_with_slot_hints(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args(time="2030-09-01T18:07:00Z"))
    err = capsys.readouterr().err
    assert "quarter-hours" in err
    assert "18:00:00" in err and "18:15:00" in err
    assert fake_api.calls == []  # died before any API traffic


def test_schedule_rejects_naive_timestamp(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args(time="2030-09-01T18:00:00"))
    assert "timezone" in capsys.readouterr().err


def test_schedule_rejects_past_time(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args(time="2020-01-01T10:00:00Z"))
    assert "past" in capsys.readouterr().err


def test_schedule_refuses_non_draft(fake_api, capsys):
    _route_draft(fake_api, {**DRAFT, "status": "sent"})
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args())
    assert "refusing to schedule" in capsys.readouterr().err


def test_schedule_refuses_wrong_subject(fake_api, capsys):
    _route_draft(fake_api)
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args(subject="Jiný předmět"))
    err = capsys.readouterr().err
    assert "does not match" in err
    assert fake_api.calls_for("POST") == []


def test_schedule_blocked_by_checklist_and_force_overrides_only_that(fake_api, capsys):
    _route_draft(fake_api, checklist=NOT_READY)
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args())
    assert fake_api.calls_for("POST") == []
    capsys.readouterr()

    cmd_campaign_schedule(_schedule_args("--force"))
    assert len(fake_api.calls_for("POST", "/campaigns/c1/actions/schedule")) == 1
    # --force must NOT bypass the subject gate:
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args("--force", subject="Spatny"))


def test_schedule_timewarp_and_batch_are_exclusive(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args(
            "--timewarp", "--batch-count", "3", "--batch-delay", "10"))
    assert "mutually exclusive" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cmd_campaign_schedule(_schedule_args("--batch-count", "3"))
    assert "BOTH" in capsys.readouterr().err


def test_schedule_batch_delivery_body(fake_api):
    _route_draft(fake_api)
    cmd_campaign_schedule(_schedule_args("--batch-count", "3", "--batch-delay", "15"))
    body = fake_api.calls_for("POST", "/campaigns/c1/actions/schedule")[0][2]
    assert body["batch_delivery"] == {"batch_count": 3, "batch_delay": 15}


def test_unschedule_requires_schedule_status(fake_api, capsys):
    fake_api.route("GET", "/campaigns/c1", DRAFT)  # status save
    with pytest.raises(SystemExit):
        cmd_campaign_unschedule(_args(
            ["campaign-unschedule", "--campaign-id", "c1", "--confirm"]))
    assert "only scheduled" in capsys.readouterr().err

    fake_api.routes.clear()
    fake_api.route("GET", "/campaigns/c1", {**DRAFT, "status": "schedule"})
    cmd_campaign_unschedule(_args(
        ["campaign-unschedule", "--campaign-id", "c1", "--confirm"]))
    assert len(fake_api.calls_for("POST", "/campaigns/c1/actions/unschedule")) == 1


# ---------------------------------------------------------------------------
# Variate (A/B) campaigns + the variate-aware send gate
# ---------------------------------------------------------------------------

def _create_argv(*extra):
    return ["campaign-create", "--audience", "newsletter", *extra]


def test_variate_create_payload(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/campaigns", {"id": "c9"})
    fake_api.route("GET", "/campaigns/c9", {**VARIATE_DRAFT, "id": "c9"})
    cmd_campaign_create(_args(_create_argv(
        "--variate-subject", "Varianta A", "--variate-subject", "Varianta B",
        "--variate-winner", "opens", "--variate-wait-hours", "4",
        "--variate-test-size", "30", "--confirm")))
    body = fake_api.calls_for("POST", "/campaigns")[0][2]
    assert body["type"] == "variate"
    assert body["variate_settings"] == {
        "winner_criteria": "opens", "test_size": 30, "wait_time": 240,
        "subject_lines": ["Varianta A", "Varianta B"],
    }
    assert "subject_line" not in body["settings"]


def test_variate_manual_forces_zero_wait(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/campaigns", {"id": "c9"})
    fake_api.route("GET", "/campaigns/c9", {**VARIATE_DRAFT, "id": "c9"})
    cmd_campaign_create(_args(_create_argv(
        "--variate-subject", "A", "--variate-subject", "B", "--confirm")))
    body = fake_api.calls_for("POST", "/campaigns")[0][2]
    assert body["variate_settings"]["wait_time"] == 0
    assert body["variate_settings"]["winner_criteria"] == "manual"


@pytest.mark.parametrize("argv, msg", [
    (["--subject", "S", "--variate-subject", "A", "--variate-subject", "B"], "not both"),
    ([], "pass --subject"),
    (["--variate-subject", "A"], "2-8"),
    (["--variate-subject", "A", "--variate-subject", "B",
      "--variate-winner", "opens"], "--variate-wait-hours"),
    (["--variate-subject", "A", "--variate-subject", "B",
      "--variate-wait-hours", "4"], "manual"),
])
def test_variate_flag_validation(fake_api, capsys, argv, msg):
    with pytest.raises(SystemExit):
        cmd_campaign_create(_args(_create_argv(*argv)))
    assert msg in capsys.readouterr().err
    assert fake_api.calls == []  # validation is pure — no API traffic


def test_send_gate_accepts_any_variate_subject(fake_api):
    fake_api.route("GET", "/campaigns/c2/send-checklist", READY)
    fake_api.route("GET", "/campaigns/c2", VARIATE_DRAFT)
    cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c2",
                             "--confirm-subject", "Varianta B"]))
    assert len(fake_api.calls_for("POST", "/campaigns/c2/actions/send")) == 1


def test_send_gate_rejects_non_variant_subject(fake_api, capsys):
    fake_api.route("GET", "/campaigns/c2/send-checklist", READY)
    fake_api.route("GET", "/campaigns/c2", VARIATE_DRAFT)
    with pytest.raises(SystemExit):
        cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c2",
                                 "--confirm-subject", "Varianta C"]))
    assert "does not match" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# GA tracking
# ---------------------------------------------------------------------------

def test_create_with_ga_slug_sets_tracking(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/campaigns", {"id": "c9"})
    fake_api.route("GET", "/campaigns/c9", DRAFT)
    cmd_campaign_create(_args(_create_argv(
        "--subject", "S", "--ga-slug", "zarijovy-newsletter", "--confirm")))
    body = fake_api.calls_for("POST", "/campaigns")[0][2]
    assert body["tracking"] == {"google_analytics": "zarijovy-newsletter"}


def test_create_default_leaves_mailchimp_tracking(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/campaigns", {"id": "c9"})
    fake_api.route("GET", "/campaigns/c9", DRAFT)
    cmd_campaign_create(_args(_create_argv("--subject", "S", "--confirm")))
    assert "tracking" not in fake_api.calls_for("POST", "/campaigns")[0][2]


def test_create_tracking_off_env(fake_api, monkeypatch):
    monkeypatch.setenv("MAILCHIMP_TRACKING", "off")
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/campaigns", {"id": "c9"})
    fake_api.route("GET", "/campaigns/c9", DRAFT)
    cmd_campaign_create(_args(_create_argv(
        "--subject", "S", "--ga-slug", "zarijovy-newsletter", "--confirm")))
    body = fake_api.calls_for("POST", "/campaigns")[0][2]
    assert body["tracking"] == {"opens": True, "html_clicks": False, "text_clicks": False,
                                "google_analytics": "zarijovy-newsletter"}


def test_ga_slug_over_50_bytes_dies(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_campaign_create(_args(_create_argv(
            "--subject", "S", "--ga-slug", "x" * 51)))
    assert "50-byte" in capsys.readouterr().err
    assert fake_api.calls == []


# ---------------------------------------------------------------------------
# Segment CRUD
# ---------------------------------------------------------------------------

def test_segment_create_static_body(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("POST", "/lists/l1/segments",
                   {"id": 9, "name": "VIP", "type": "static", "member_count": 2})
    cmd_segment_create(_args([
        "segment-create", "--audience", "newsletter", "--name", "VIP",
        "--static", "--email", "a@example.com, b@example.com", "--confirm"]))
    body = fake_api.calls_for("POST", "/lists/l1/segments")[0][2]
    assert body == {"name": "VIP", "static_segment": ["a@example.com", "b@example.com"]}


def test_segment_create_conditions_body(fake_api):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("GET", "/lists/l1/segments",
                   {"segments": [{"id": 7, "name": "VIP"}], "total_items": 1})
    fake_api.route("POST", "/lists/l1/segments",
                   {"id": 10, "name": "VIP kopie", "type": "saved", "member_count": 0})
    cmd_segment_create(_args([
        "segment-create", "--audience", "newsletter", "--name", "VIP kopie",
        "--tag", "VIP", "--confirm"]))
    body = fake_api.calls_for("POST", "/lists/l1/segments")[0][2]
    assert body["name"] == "VIP kopie"
    assert body["options"]["conditions"][0]["value"] == 7


def test_segment_create_static_and_conditions_conflict(fake_api, capsys):
    with pytest.raises(SystemExit):
        cmd_segment_create(_args([
            "segment-create", "--audience", "newsletter", "--name", "X",
            "--static", "--tag", "VIP"]))
    assert "cannot be combined" in capsys.readouterr().err
    assert fake_api.calls == []


def test_segment_delete_static_requires_force(fake_api, capsys):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("GET", "/lists/l1/segments/9",
                   {"id": 9, "name": "VIP", "type": "static", "member_count": 42})
    with pytest.raises(SystemExit):
        cmd_segment_delete(_args([
            "segment-delete", "--audience", "newsletter",
            "--segment-id", "9", "--confirm"]))
    assert "TAG" in capsys.readouterr().err
    assert fake_api.calls_for("DELETE") == []

    cmd_segment_delete(_args([
        "segment-delete", "--audience", "newsletter",
        "--segment-id", "9", "--confirm", "--force"]))
    assert len(fake_api.calls_for("DELETE", "/lists/l1/segments/9")) == 1


def test_segment_members_add_payload_and_errors(fake_api, capsys):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("GET", "/lists/l1/segments/9",
                   {"id": 9, "name": "VIP", "type": "static", "member_count": 1})
    fake_api.route("POST", "/lists/l1/segments/9", {
        "total_added": 1, "total_removed": 0, "error_count": 1,
        "errors": [{"email_addresses": ["bad@example.com"], "error": "not a member"}],
    })
    cmd_segment_members_add(_args([
        "segment-members-add", "--audience", "newsletter", "--segment-id", "9",
        "--email", "ok@example.com,bad@example.com", "--confirm"]))
    body = fake_api.calls_for("POST", "/lists/l1/segments/9")[0][2]
    assert body == {"members_to_add": ["ok@example.com", "bad@example.com"]}
    out = capsys.readouterr().out
    assert "1 member(s) added" in out
    assert "bad@example.com" in out


def test_segment_members_add_refuses_saved_segments(fake_api, capsys):
    fake_api.route("GET", "/lists", LISTS)
    fake_api.route("GET", "/lists/l1/segments/7",
                   {"id": 7, "name": "Aktivni", "type": "saved"})
    with pytest.raises(SystemExit):
        cmd_segment_members_add(_args([
            "segment-members-add", "--audience", "newsletter", "--segment-id", "7",
            "--email", "a@example.com", "--confirm"]))
    assert "STATIC" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# link-clickers URL resolution
# ---------------------------------------------------------------------------

CLICKS = {"urls_clicked": [
    {"id": "lnk1", "url": "https://example.com/clanek-a", "total_clicks": 10},
    {"id": "lnk2", "url": "https://example.com/clanek-b", "total_clicks": 5},
], "total_items": 2}


def test_link_clickers_resolves_unique_url(fake_api):
    fake_api.route("GET", "/reports/c1/click-details/lnk1/members",
                   {"members": [{"email_address": "a@example.com", "clicks": 3}],
                    "total_items": 1})
    fake_api.route("GET", "/reports/c1/click-details", CLICKS)
    cmd_link_clickers(_args(["link-clickers", "--campaign-id", "c1",
                             "--url", "clanek-a"]))
    assert len(fake_api.calls_for("GET", "/reports/c1/click-details/lnk1/members")) == 1


def test_link_clickers_ambiguous_url_dies_listing_candidates(fake_api, capsys):
    fake_api.route("GET", "/reports/c1/click-details", CLICKS)
    with pytest.raises(SystemExit):
        cmd_link_clickers(_args(["link-clickers", "--campaign-id", "c1",
                                 "--url", "clanek"]))
    err = capsys.readouterr().err
    assert "ambiguous" in err and "lnk1" in err and "lnk2" in err


def test_link_clickers_no_match_dies(fake_api, capsys):
    fake_api.route("GET", "/reports/c1/click-details", CLICKS)
    with pytest.raises(SystemExit):
        cmd_link_clickers(_args(["link-clickers", "--campaign-id", "c1",
                                 "--url", "neexistuje"]))
    assert "no clicked URL" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# folders
# ---------------------------------------------------------------------------

def test_folders_type_filter_hits_one_endpoint(fake_api):
    fake_api.route("GET", "/template-folders",
                   {"folders": [{"id": "f1", "name": "Newslettery", "count": 3}],
                    "total_items": 1})
    cmd_folders(_args(["folders", "--type", "template"]))
    assert len(fake_api.calls) == 1
    assert fake_api.calls[0][1] == "/template-folders"


def test_folders_default_lists_all_three_kinds(fake_api, capsys):
    fake_api.route("GET", "/campaign-folders", {"folders": [], "total_items": 0})
    fake_api.route("GET", "/template-folders", {"folders": [], "total_items": 0})
    fake_api.route("GET", "/file-manager/folders", {"folders": [], "total_items": 0})
    cmd_folders(_args(["folders"]))
    endpoints = {c[1] for c in fake_api.calls}
    assert endpoints == {"/campaign-folders", "/template-folders", "/file-manager/folders"}

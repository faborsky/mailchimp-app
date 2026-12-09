"""Tracking guard (MAILCHIMP_TRACKING=off): test-email / campaign-send / campaign-schedule turn GA
tagging + Mailchimp click tracking OFF on a draft right before delivery.
The UI "Settings & Tracking" dialog pre-ticks GA link tracking (live check
2026-12-09) and a Save there persists it — the guard undoes that."""

import pytest

from mchimp.cli import build_parser
from mchimp.commands.campaigns import (cmd_campaign_schedule, cmd_campaign_send,
                                       cmd_test_email)

OFF = {"opens": True, "html_clicks": False, "text_clicks": False, "google_analytics": ""}
GA_ON = {**OFF, "html_clicks": True, "google_analytics": "EMAIL_CAMPAIGN_2026_12_09"}
DRAFT = {
    "id": "c1", "status": "save",
    "settings": {"subject_line": "Novinky", "from_name": "AI First", "reply_to": "a@b.cz"},
    "recipients": {"list_id": "l1", "list_name": "AI FIRST", "recipient_count": 10},
}


@pytest.fixture(autouse=True)
def tracking_policy_off(monkeypatch):
    monkeypatch.setenv("MAILCHIMP_TRACKING", "off")


def _args(argv):
    return build_parser().parse_args(argv)


def _campaign_route(fake, tracking, fixed=OFF):
    """GET /campaigns/c1 returns `tracking` until a PATCH happened, then `fixed`."""
    def get(endpoint, payload):
        t = fixed if fake.calls_for("PATCH", "/campaigns/c1") else tracking
        return {**DRAFT, "tracking": t}
    fake.route("GET", "/campaigns/c1", get)
    fake.route("GET", "/campaigns/c1/send-checklist", {"is_ready": True, "items": []})


def test_send_turns_ga_and_clicks_off_before_sending(fake_api, capsys):
    _campaign_route(fake_api, GA_ON)
    cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c1",
                             "--confirm-subject", "Novinky"]))
    patches = fake_api.calls_for("PATCH", "/campaigns/c1")
    assert len(patches) == 1
    body = patches[0][2]
    assert body["tracking"] == {"html_clicks": False, "text_clicks": False,
                                "google_analytics": ""}
    assert body["settings"]["subject_line"] == "Novinky"
    methods = [(m, e) for m, e, _ in fake_api.calls if m != "GET"]
    assert methods.index(("PATCH", "/campaigns/c1")) < \
        methods.index(("POST", "/campaigns/c1/actions/send"))
    assert "Tracking turned OFF" in capsys.readouterr().err


def test_send_untouched_when_tracking_already_off(fake_api):
    _campaign_route(fake_api, OFF)
    cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c1",
                             "--confirm-subject", "Novinky"]))
    assert fake_api.calls_for("PATCH") == []
    assert fake_api.calls_for("POST", "/campaigns/c1/actions/send")


def test_keep_tracking_leaves_deliberate_ga(fake_api, capsys):
    _campaign_route(fake_api, GA_ON)
    cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c1",
                             "--confirm-subject", "Novinky", "--keep-tracking"]))
    assert fake_api.calls_for("PATCH") == []
    assert "--keep-tracking" in capsys.readouterr().err


def test_send_refused_when_patch_does_not_stick(fake_api):
    _campaign_route(fake_api, GA_ON, fixed=GA_ON)
    with pytest.raises(SystemExit) as e:
        cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c1",
                                 "--confirm-subject", "Novinky"]))
    assert e.value.code == 1
    assert not fake_api.calls_for("POST", "/campaigns/c1/actions/send")


def test_schedule_turns_tracking_off(fake_api):
    _campaign_route(fake_api, GA_ON)
    cmd_campaign_schedule(_args(["campaign-schedule", "--campaign-id", "c1",
                                 "--schedule-time", "2099-01-01T10:00:00Z",
                                 "--confirm-subject", "Novinky"]))
    assert len(fake_api.calls_for("PATCH", "/campaigns/c1")) == 1
    assert fake_api.calls_for("POST", "/campaigns/c1/actions/schedule")


def test_test_email_turns_tracking_off_on_draft(fake_api):
    _campaign_route(fake_api, GA_ON)
    cmd_test_email(_args(["test-email", "--campaign-id", "c1", "--email", "x@y.cz"]))
    assert len(fake_api.calls_for("PATCH", "/campaigns/c1")) == 1
    assert fake_api.calls_for("POST", "/campaigns/c1/actions/test")


def test_test_email_skips_guard_on_sent_campaign(fake_api):
    fake_api.route("GET", "/campaigns/c1", {**DRAFT, "status": "sent", "tracking": GA_ON})
    cmd_test_email(_args(["test-email", "--campaign-id", "c1", "--email", "x@y.cz"]))
    assert fake_api.calls_for("PATCH") == []


def test_guard_inactive_without_env(fake_api, monkeypatch):
    monkeypatch.delenv("MAILCHIMP_TRACKING")
    _campaign_route(fake_api, GA_ON)
    cmd_campaign_send(_args(["campaign-send", "--campaign-id", "c1",
                             "--confirm-subject", "Novinky"]))
    assert fake_api.calls_for("PATCH") == []

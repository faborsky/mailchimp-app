"""Safety-property tests added in the v3.0.0 hardening pass: secret
redaction, atomic cache writes, common helpers, and fixed command bugs."""

import argparse
import json
import os

import pytest

from mchimp import api
from mchimp.commands.common import parse_folder_id, read_html_file
from mchimp.commands.members import cmd_member_get
from mchimp.commands.campaigns import cmd_campaign_update


# ---------------------------------------------------------------------------
# Secret redaction
# ---------------------------------------------------------------------------

def test_api_key_redacted_in_connection_errors(monkeypatch, capsys):
    def raise_with_key(*a, **kw):
        raise api.requests.ConnectionError(f"auth failed for {api.API_KEY} at host")

    monkeypatch.setattr(api._session, "request", raise_with_key)
    with pytest.raises(SystemExit):
        api.api_get("/ping")
    err = capsys.readouterr().err
    assert api.API_KEY not in err
    assert "REDACTED" in err


def test_api_key_redacted_in_non_json_error_body(monkeypatch, dummy_resp, capsys):
    resp = dummy_resp(None, status_code=400, text=f"<html>key {api.API_KEY} rejected</html>")
    resp.content = b"<html>"  # non-empty so the 2xx branch is not taken
    monkeypatch.setattr(api._session, "request", lambda *a, **kw: resp)
    with pytest.raises(SystemExit):
        api.api_get("/ping")
    err = capsys.readouterr().err
    assert api.API_KEY not in err
    assert "REDACTED" in err


def test_error_hints_appended_for_matching_status(monkeypatch, dummy_resp, capsys):
    resp = dummy_resp({"title": "Forbidden"}, status_code=403)
    monkeypatch.setattr(api._session, "request", lambda *a, **kw: resp)
    with pytest.raises(SystemExit):
        api.api_post("/campaigns/x/actions/cancel-send",
                     error_hints={403: "cancel-send requires a paid plan."})
    assert "requires a paid plan" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Atomic cache write
# ---------------------------------------------------------------------------

def test_save_audience_map_is_atomic_and_valid():
    api.save_audience_map({"slug": {"id": "x1"}})
    path = api._cache_path()
    assert os.path.exists(path)
    assert not os.path.exists(f"{path}.tmp")
    with open(path) as f:
        assert json.load(f) == {"slug": {"id": "x1"}}


# ---------------------------------------------------------------------------
# Common helpers
# ---------------------------------------------------------------------------

def test_parse_folder_id_accepts_numeric_and_none():
    assert parse_folder_id(argparse.Namespace(folder_id="42")) == 42
    assert parse_folder_id(argparse.Namespace(folder_id=None)) is None
    assert parse_folder_id(argparse.Namespace()) is None


def test_parse_folder_id_dies_on_non_numeric(capsys):
    with pytest.raises(SystemExit):
        parse_folder_id(argparse.Namespace(folder_id="abc"))
    assert "--folder-id must be numeric" in capsys.readouterr().err


def test_read_html_file_missing_and_empty(tmp_path, capsys):
    with pytest.raises(SystemExit):
        read_html_file(str(tmp_path / "missing.html"))
    empty = tmp_path / "empty.html"
    empty.write_text("   \n")
    with pytest.raises(SystemExit):
        read_html_file(str(empty))
    ok = tmp_path / "ok.html"
    ok.write_text("<p>hi</p>")
    assert read_html_file(str(ok)) == "<p>hi</p>"


# ---------------------------------------------------------------------------
# Fixed command bugs
# ---------------------------------------------------------------------------

def _member_get_args(**over):
    base = {"email": "a@b.cz", "audience": "news", "activity": False, "json": False}
    base.update(over)
    return argparse.Namespace(**base)


def test_member_get_survives_none_click_rate(fake_api, capsys):
    fake_api.route("GET", "/lists", {"lists": [
        {"id": "l1", "name": "News",
         "campaign_defaults": {"from_name": "News", "from_email": "n@example.com"}},
    ]})
    fake_api.route("GET", "/lists/l1/members/", {
        "email_address": "a@b.cz", "status": "subscribed",
        "stats": {"avg_open_rate": 0.5, "avg_click_rate": None},
    })
    cmd_member_get(_member_get_args(audience="news"))
    out = capsys.readouterr().out
    assert "50.0%" in out
    assert "---" in out  # None click rate renders as placeholder, no crash


def test_member_get_activity_requires_audience(capsys):
    with pytest.raises(SystemExit):
        cmd_member_get(_member_get_args(audience=None, activity=True))
    assert "--activity requires --audience" in capsys.readouterr().err


def test_campaign_update_clear_segment_conflict_dies_before_api_calls(fake_api, capsys):
    args = argparse.Namespace(
        campaign_id="c1", subject=None, preview_text=None, from_name=None,
        reply_to=None, template_id=None, clear_segment=True,
        tag=["Zakaznici"], not_tag=None, group=None, not_group=None,
        match="all", segment=None, confirm=False, json=False,
    )
    with pytest.raises(SystemExit):
        cmd_campaign_update(args)
    assert "--clear-segment cannot be combined" in capsys.readouterr().err
    assert fake_api.calls == []  # died before any API traffic

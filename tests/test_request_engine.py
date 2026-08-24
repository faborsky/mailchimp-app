"""Behavioural tests for the request engine (_request retry/back-off/error
shaping), the dry-run gate and audience resolution. No network — the HTTP
seam (api._session.request) is replaced per-test."""

import argparse
import json
import os

import pytest

from mchimp import api


def _respond_with(monkeypatch, responses, record=None):
    """Replace the HTTP seam with a canned response sequence."""

    def fake_request(method, url, **kwargs):
        if record is not None:
            record.append((method, url, kwargs))
        if not responses:
            raise AssertionError("more HTTP calls than canned responses")
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(api._session, "request", fake_request)


def _sleep_recorder(monkeypatch):
    delays = []
    monkeypatch.setattr(api.time, "sleep", delays.append)
    return delays


# ---------------------------------------------------------------------------
# _request
# ---------------------------------------------------------------------------

def test_success_returns_json(monkeypatch, dummy_resp):
    _respond_with(monkeypatch, [dummy_resp({"ok": True})])
    assert api.api_get("/ping") == {"ok": True}


def test_204_and_empty_content_return_empty_dict(monkeypatch, dummy_resp):
    _respond_with(monkeypatch, [dummy_resp(None, status_code=204)])
    assert api.api_delete("/campaigns/x") == {}
    _respond_with(monkeypatch, [dummy_resp(None, status_code=200)])
    assert api.api_get("/ping") == {}


def test_429_retries_and_honors_retry_after(monkeypatch, dummy_resp, capsys):
    delays = _sleep_recorder(monkeypatch)
    _respond_with(monkeypatch, [
        dummy_resp({"title": "Too Many Requests"}, status_code=429,
                   headers={"Retry-After": "30"}),
        dummy_resp({"ok": True}),
    ])
    assert api.api_get("/ping") == {"ok": True}
    # Retry-After (30) beats the first backoff step (2).
    assert delays == [30]


def test_5xx_retries_then_dies(monkeypatch, dummy_resp, capsys):
    delays = _sleep_recorder(monkeypatch)
    _respond_with(monkeypatch,
                  [dummy_resp({"title": "boom"}, status_code=500)] * 4)
    with pytest.raises(SystemExit):
        api.api_get("/ping")
    assert delays == api._RETRY_DELAYS
    assert "after retries" in capsys.readouterr().err


def test_400_dies_immediately_with_field_errors(monkeypatch, dummy_resp, capsys):
    _respond_with(monkeypatch, [dummy_resp({
        "title": "Invalid Resource",
        "detail": "The resource submitted could not be validated.",
        "errors": [{"field": "recipients.list_id", "message": "Required"}],
    }, status_code=400)], record := [])
    with pytest.raises(SystemExit):
        api.api_post("/campaigns", {})
    err = capsys.readouterr().err
    assert "Invalid Resource" in err
    assert "recipients.list_id" in err
    assert len(record) == 1  # no retry on client errors


def test_connection_error_retries_then_dies(monkeypatch, capsys):
    delays = _sleep_recorder(monkeypatch)
    _respond_with(monkeypatch,
                  [api.requests.ConnectionError("no route to host")] * 4)
    with pytest.raises(SystemExit):
        api.api_get("/ping")
    assert delays == api._RETRY_DELAYS
    assert "no route to host" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# gate()
# ---------------------------------------------------------------------------

def test_gate_without_confirm_prints_plan_and_blocks(capsys):
    args = argparse.Namespace(confirm=False)
    assert api.gate(args, "  POST /x — the plan") is False
    out = capsys.readouterr().out
    assert "DRY RUN" in out
    assert "the plan" in out
    assert "--confirm" in out


def test_gate_with_confirm_executes_silently(capsys):
    args = argparse.Namespace(confirm=True)
    assert api.gate(args, "plan") is True
    assert capsys.readouterr().out == ""


# ---------------------------------------------------------------------------
# resolve_audience + cache
# ---------------------------------------------------------------------------

def test_resolve_audience_miss_fetches_and_caches(fake_api):
    fake_api.route("GET", "/lists", {"lists": [
        {"id": "abc123", "name": "Newsletter",
         "campaign_defaults": {"from_name": "Newsletter", "from_email": "news@example.com"}},
    ]})
    assert api.resolve_audience("newsletter") == "abc123"
    assert len(fake_api.calls_for("GET", "/lists")) == 1
    assert os.path.exists(api._cache_path())
    with open(api._cache_path()) as f:
        assert "abc123" in json.dumps(json.load(f))


def test_resolve_audience_cache_hit_makes_no_calls(fake_api):
    fake_api.route("GET", "/lists", {"lists": [
        {"id": "abc123", "name": "Newsletter",
         "campaign_defaults": {"from_name": "Newsletter", "from_email": "news@example.com"}},
    ]})
    api.resolve_audience("newsletter")          # warm the cache
    fake_api.calls.clear()
    assert api.resolve_audience("newsletter") == "abc123"
    assert fake_api.calls == []


def test_resolve_audience_unknown_slug_dies_listing_available(fake_api, capsys):
    fake_api.route("GET", "/lists", {"lists": [
        {"id": "abc123", "name": "Newsletter",
         "campaign_defaults": {"from_name": "Newsletter", "from_email": "news@example.com"}},
    ]})
    with pytest.raises(SystemExit):
        api.resolve_audience("nonexistent")
    assert "newsletter" in capsys.readouterr().err

"""Genericized audience handling: slug generation, cache v2 with
campaign_defaults, and the campaign-create sender fallback chain."""

import pytest

from mchimp import api
from mchimp.cli import build_parser
from mchimp.commands.campaigns import cmd_campaign_create


LISTS_PAYLOAD = {"lists": [
    {"id": "l1", "name": "Můj Newsletter",
     "campaign_defaults": {"from_name": "Můj Newsletter",
                           "from_email": "news@example.com"}},
    {"id": "l2", "name": "Zákazníci",
     "campaign_defaults": {"from_name": "Firma s.r.o.",
                           "from_email": "info@example.com"}},
]}


# ---------------------------------------------------------------------------
# Slug generation
# ---------------------------------------------------------------------------

def test_slug_lowercases_strips_diacritics_and_spaces():
    assert api.slug_for_list("Můj Newsletter") == "mujnewsletter"
    assert api.slug_for_list("Zákazníci") == "zakaznici"
    assert api.slug_for_list("Moje Firma 2026!") == "mojefirma2026"
    assert api.slug_for_list("---") == "audience"


def test_build_audience_map_handles_slug_collisions():
    mapping = api._build_audience_map([
        {"id": "a", "name": "News", "campaign_defaults": {}},
        {"id": "b", "name": "news!", "campaign_defaults": {}},
        {"id": "c", "name": "NEWS", "campaign_defaults": {}},
    ])
    assert set(mapping) == {"news", "news-2", "news-3"}
    assert {m["id"] for m in mapping.values()} == {"a", "b", "c"}


# ---------------------------------------------------------------------------
# Cache v2 + v1 migration
# ---------------------------------------------------------------------------

def test_v1_string_cache_is_treated_as_stale(fake_api):
    api._write_json_atomic(api._cache_path(), {"mujnewsletter": "old-list-id"})
    fake_api.route("GET", "/lists", LISTS_PAYLOAD)
    assert api.resolve_audience("mujnewsletter") == "l1"
    assert len(fake_api.calls_for("GET", "/lists")) == 1  # refreshed exactly once


def test_defaults_served_from_cache_without_http(fake_api):
    fake_api.route("GET", "/lists", LISTS_PAYLOAD)
    api.resolve_audience("zakaznici")  # warm the cache
    fake_api.calls.clear()
    assert api.get_audience_defaults("zakaznici") == ("Firma s.r.o.", "info@example.com")
    assert fake_api.calls == []


# ---------------------------------------------------------------------------
# campaign-create sender fallback
# ---------------------------------------------------------------------------

def _create_args(*extra):
    return build_parser().parse_args(
        ["campaign-create", "--audience", "mujnewsletter", "--subject", "Testovací předmět",
         *extra])


def test_campaign_create_plan_uses_audience_defaults(fake_api, capsys):
    fake_api.route("GET", "/lists", LISTS_PAYLOAD)
    cmd_campaign_create(_create_args())  # no --confirm → dry-run plan only
    out = capsys.readouterr().out
    assert "From: Můj Newsletter (reply-to news@example.com)" in out
    assert "[audience campaign defaults]" in out
    assert fake_api.calls_for("POST") == []  # nothing written


def test_campaign_create_explicit_flags_override_defaults(fake_api, capsys):
    fake_api.route("GET", "/lists", LISTS_PAYLOAD)
    cmd_campaign_create(_create_args("--from-name", "Custom", "--reply-to", "x@example.com"))
    out = capsys.readouterr().out
    assert "From: Custom (reply-to x@example.com) [explicit flags]" in out


def test_campaign_create_dies_when_no_defaults_and_no_flags(fake_api, capsys):
    fake_api.route("GET", "/lists", {"lists": [
        {"id": "l9", "name": "Bare List", "campaign_defaults": {}},
    ]})
    args = build_parser().parse_args(
        ["campaign-create", "--audience", "barelist", "--subject", "S"])
    with pytest.raises(SystemExit):
        cmd_campaign_create(args)
    assert "no campaign defaults" in capsys.readouterr().err

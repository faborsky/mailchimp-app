"""Named accounts: --account NAME → MAILCHIMP_API_KEY_<NAME>, own cache."""

import pytest

from mchimp import api


def test_select_named_account(monkeypatch):
    monkeypatch.setenv("MAILCHIMP_API_KEY_MF", "mfkey-us11")
    monkeypatch.setattr(api, "ACCOUNT", "")
    api.select_account("mf")
    assert api.API_KEY == "mfkey-us11"
    assert api.SERVER == "us11"
    assert api.BASE_URL == "https://us11.api.mailchimp.com/3.0"
    assert api._cache_path().endswith(".audience_cache.mf.json")
    monkeypatch.setattr(api, "ACCOUNT", "")


def test_default_account_untouched(monkeypatch):
    monkeypatch.setattr(api, "ACCOUNT", "")
    api.select_account(None)
    api.select_account("default")
    assert api.API_KEY == "faketestkey-us99"
    assert api._cache_path().endswith(".audience_cache.json")


def test_unknown_account_dies(monkeypatch):
    monkeypatch.delenv("MAILCHIMP_API_KEY_NOPE", raising=False)
    with pytest.raises(SystemExit):
        api.select_account("nope")

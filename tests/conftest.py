"""Shared fixtures: no test may ever touch the real API, .env or the
audience cache. The autouse fixtures fake the credentials, redirect all
persistent state to a temp dir and block real HTTP outright."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mchimp import api  # noqa: E402


class DummyResp:
    """Minimal stand-in for requests.Response."""

    def __init__(self, payload=None, headers=None, status_code=200, text=""):
        self._payload = payload
        self.headers = headers or {}
        self.status_code = status_code
        self.text = text
        # _request checks resp.content before calling .json()
        self.content = b"" if payload is None else json.dumps(payload).encode()

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


@pytest.fixture
def dummy_resp():
    return DummyResp


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    """Fake the credentials and redirect the audience cache to a temp dir.

    api.py loads the real .env at import time — this fixture is the only
    thing standing between the tests and a live account. Never remove it.
    """
    monkeypatch.setattr(api, "API_KEY", "faketestkey-us99")
    monkeypatch.setattr(api, "SERVER", "us99")
    monkeypatch.setattr(api, "BASE_URL", "https://us99.api.mailchimp.com/3.0")
    monkeypatch.setattr(api, "BASE_DIR", str(tmp_path))
    # Tests never inherit the developer's tracking policy from the real .env.
    monkeypatch.delenv("MAILCHIMP_TRACKING", raising=False)
    # No test sleeps for real.
    monkeypatch.setattr(api.time, "sleep", lambda s: None)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Hard kill-switch: any un-mocked HTTP attempt fails the test."""

    def _blocked(*args, **kwargs):
        raise AssertionError(
            "test hit the network — monkeypatch api._session.request or use fake_api"
        )

    monkeypatch.setattr(api._session, "request", _blocked)


class FakeAPI:
    """Route table replacing the api_get/post/patch/put/delete seam.

    Command handlers call these module-level functions, so patching them
    lets a whole command run end-to-end offline. Routes match by method +
    endpoint prefix, the LONGEST matching prefix wins; every call is
    recorded.
    """

    def __init__(self):
        self.routes = []
        self.calls = []  # (method, endpoint, params_or_body)

    def route(self, method, endpoint_prefix, result):
        """`result` is a payload dict, or a callable (endpoint, payload) -> dict."""
        self.routes.append((method.upper(), endpoint_prefix, result))
        return self

    def calls_for(self, method, endpoint_prefix=""):
        return [c for c in self.calls
                if c[0] == method.upper() and c[1].startswith(endpoint_prefix)]

    def _dispatch(self, method, endpoint, payload):
        self.calls.append((method, endpoint, payload))
        matches = [(m, prefix, result) for m, prefix, result in self.routes
                   if m == method and endpoint.startswith(prefix)]
        if matches:
            _, _, result = max(matches, key=lambda r: len(r[1]))
            return result(endpoint, payload) if callable(result) else result
        return {}


@pytest.fixture
def fake_api(monkeypatch):
    fake = FakeAPI()
    monkeypatch.setattr(api, "api_get",
                        lambda endpoint, params=None: fake._dispatch("GET", endpoint, params))
    monkeypatch.setattr(api, "api_post",
                        lambda endpoint, data=None, **kw: fake._dispatch("POST", endpoint, data))
    monkeypatch.setattr(api, "api_patch",
                        lambda endpoint, data: fake._dispatch("PATCH", endpoint, data))
    monkeypatch.setattr(api, "api_put",
                        lambda endpoint, data, **kw: fake._dispatch("PUT", endpoint, data))
    monkeypatch.setattr(api, "api_delete",
                        lambda endpoint: fake._dispatch("DELETE", endpoint, None))
    return fake

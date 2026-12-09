"""API engine: config, authenticated requests with retry, pagination,
audience resolution, and the dry-run gate for write commands.

Mailchimp Marketing API v3.0. Auth is HTTP Basic (anything:api_key); the
server prefix (usXX) comes from MAILCHIMP_SERVER or is derived from the
API key suffix ("...-us21").
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import unicodedata
from typing import Any, Callable

import requests
from dotenv import load_dotenv

from mchimp.formatting import _die, _err

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

API_KEY = os.getenv("MAILCHIMP_API_KEY", "")
SERVER = os.getenv("MAILCHIMP_SERVER", "")
# Named account ("" = default). Extra accounts live in the same .env as
# MAILCHIMP_API_KEY_<NAME> (+ optional MAILCHIMP_SERVER_<NAME>) and get their
# own audience cache. Selected via --account NAME or MAILCHIMP_ACCOUNT.
ACCOUNT = ""

_RETRY_DELAYS = [2, 5, 15]  # seconds; used for 429/5xx


def derive_server(api_key: str, server: str = "") -> str:
    """Server prefix: explicit MAILCHIMP_SERVER wins, else API key suffix."""
    if server and server != "us00":
        return server
    if "-" in api_key:
        candidate = api_key.rsplit("-", 1)[-1]
        if candidate.startswith("us") and candidate[2:].isdigit():
            return candidate
    return ""


SERVER = derive_server(API_KEY, SERVER)
BASE_URL = f"https://{SERVER}.api.mailchimp.com/3.0"


def _env_suffix(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name.upper())


def configured_accounts() -> list[str]:
    """Names of the extra accounts present in the environment (lowercase)."""
    prefix = "MAILCHIMP_API_KEY_"
    return sorted(k[len(prefix):].lower() for k, v in os.environ.items()
                  if k.startswith(prefix) and v)


def select_account(name: str | None) -> None:
    """Switch the module config to a named account (None/"" = default key)."""
    global API_KEY, SERVER, BASE_URL, ACCOUNT
    name = (name or "").strip().lower()
    if not name or name == "default":
        return
    suffix = _env_suffix(name)
    key = os.getenv(f"MAILCHIMP_API_KEY_{suffix}", "")
    if not key:
        known = ", ".join(configured_accounts()) or "none"
        _die(f"ERROR: unknown account '{name}' — MAILCHIMP_API_KEY_{suffix} not set in .env "
             f"(configured extra accounts: {known}).")
    ACCOUNT = name
    API_KEY = key
    SERVER = derive_server(key, os.getenv(f"MAILCHIMP_SERVER_{suffix}", ""))
    BASE_URL = f"https://{SERVER}.api.mailchimp.com/3.0"


def tracking_off() -> bool:
    """MAILCHIMP_TRACKING=off (in .env) → campaigns keep Mailchimp click
    tracking + GA tagging OFF (for teams measuring with their own UTM links):
    campaign-create stores it that way and the delivery verbs re-check it.
    Unset → Mailchimp's own defaults, untouched."""
    return os.getenv("MAILCHIMP_TRACKING", "").strip().lower() == "off"


def check_config() -> None:
    if not API_KEY or API_KEY == "your-api-key-here":
        _die("ERROR: MAILCHIMP_API_KEY not set. Copy .env.example to .env and add your key.")
    if not SERVER:
        _die("ERROR: server prefix unknown. Set MAILCHIMP_SERVER (e.g. us21) — "
             "or use an API key with the usual '-usXX' suffix.")


# ---------------------------------------------------------------------------
# Request engine
# ---------------------------------------------------------------------------

_session = requests.Session()


def _redact(text: str) -> str:
    """Strip the API key value from any text headed for the terminal."""
    if API_KEY and API_KEY in text:
        return text.replace(API_KEY, "REDACTED")
    return text


def _format_api_error(resp: requests.Response) -> str:
    """Shape a Mailchimp problem+json error into a readable message."""
    try:
        data = resp.json()
    except ValueError:
        return _redact(f"API returned {resp.status_code}: {resp.text[:500]}")
    msg = f"API returned {resp.status_code}: {data.get('title', '')} — {data.get('detail', '')}"
    for e in data.get("errors", []) or []:
        msg += f"\n    field '{e.get('field', '?')}': {e.get('message', '')}"
    return msg


def _request(
    method: str,
    endpoint: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int = 60,
    error_hints: dict[int, str] | None = None,
) -> dict[str, Any]:
    """Authenticated request with retry on 429/5xx. Dies on API errors.

    `error_hints` maps an HTTP status code to an extra explanation line
    appended to the error message (e.g. 403 → "requires a paid plan").
    """
    url = f"{BASE_URL}/{endpoint.lstrip('/')}"
    last_error = ""
    for attempt in range(len(_RETRY_DELAYS) + 1):
        try:
            resp = _session.request(
                method, url,
                auth=("anystring", API_KEY),
                params=params or {},
                json=json_body,
                timeout=timeout,
            )
        except requests.RequestException as exc:
            last_error = _redact(f"Request failed: {exc}")
            if attempt < len(_RETRY_DELAYS):
                _err(f"  {last_error} — retrying in {_RETRY_DELAYS[attempt]}s")
                time.sleep(_RETRY_DELAYS[attempt])
                continue
            break

        if resp.status_code in (200, 201, 204):
            if resp.status_code == 204 or not resp.content:
                return {}
            return resp.json()

        if resp.status_code == 429 or resp.status_code >= 500:
            last_error = _format_api_error(resp)
            if attempt < len(_RETRY_DELAYS):
                delay = _RETRY_DELAYS[attempt]
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    delay = max(delay, int(retry_after))
                _err(f"  {last_error} — retrying in {delay}s")
                time.sleep(delay)
                continue
            break

        hint = (error_hints or {}).get(resp.status_code, "")
        _die(f"ERROR: {_format_api_error(resp)}" + (f"\n  {hint}" if hint else ""))

    _die(f"ERROR: {last_error} (after retries)")


def api_get(endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    return _request("GET", endpoint, params=params)


def api_post(endpoint: str, data: dict[str, Any] | None = None, *, timeout: int = 120,
             error_hints: dict[int, str] | None = None) -> dict[str, Any]:
    return _request("POST", endpoint, json_body=data or {}, timeout=timeout,
                    error_hints=error_hints)


def api_patch(endpoint: str, data: dict[str, Any]) -> dict[str, Any]:
    return _request("PATCH", endpoint, json_body=data)


def api_put(endpoint: str, data: dict[str, Any], *, timeout: int = 120) -> dict[str, Any]:
    return _request("PUT", endpoint, json_body=data, timeout=timeout)


def api_delete(endpoint: str) -> dict[str, Any]:
    return _request("DELETE", endpoint)


def paginate(endpoint: str, collection_key: str, params: dict[str, Any] | None = None,
             page_fn: Callable[[int, int], dict[str, Any]] | None = None,
             page_size: int = 1000) -> list[dict[str, Any]]:
    """Fetch ALL items past Mailchimp's 1000-row page cap.

    `page_fn(offset, count)` returns the raw API page dict; defaults to the
    live API. Injectable so pagination logic is unit-testable without HTTP.
    """
    if page_fn is None:

        def page_fn(offset: int, count: int) -> dict[str, Any]:
            merged = dict(params or {})
            merged.update({"count": count, "offset": offset})
            return api_get(endpoint, merged)

    out: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = page_fn(offset, page_size)
        batch = data.get(collection_key, [])
        out.extend(batch)
        total = data.get("total_items", len(out))
        offset += len(batch)
        if not batch or offset >= total:
            break
    return out


# ---------------------------------------------------------------------------
# Audience cache & resolution
# ---------------------------------------------------------------------------

def _cache_path() -> str:
    name = f".audience_cache.{_env_suffix(ACCOUNT).lower()}.json" if ACCOUNT else ".audience_cache.json"
    return os.path.join(BASE_DIR, name)


def _write_json_atomic(path: str, data: object) -> None:
    """Write JSON atomically (temp file + rename) so a crash can't corrupt it."""
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def load_audience_map() -> dict[str, Any]:
    if os.path.exists(_cache_path()):
        with open(_cache_path()) as f:
            return json.load(f)
    return {}


def save_audience_map(mapping: dict[str, Any]) -> None:
    _write_json_atomic(_cache_path(), mapping)


def slug_for_list(name: str) -> str:
    """Audience name → slug: lowercased, diacritics stripped, alphanumerics only."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = "".join(ch for ch in ascii_name.lower() if ch.isalnum())
    return slug or "audience"


def _build_audience_map(lists: list[dict[str, Any]]) -> dict[str, Any]:
    """Slug → {id, name, from_name, from_email}; slug collisions get -2, -3…"""
    mapping: dict[str, Any] = {}
    for lst in lists:
        base = slug_for_list(lst.get("name", ""))
        slug, n = base, 2
        while slug in mapping:
            slug, n = f"{base}-{n}", n + 1
        defaults = lst.get("campaign_defaults") or {}
        mapping[slug] = {
            "id": lst["id"],
            "name": lst.get("name", ""),
            "from_name": defaults.get("from_name", ""),
            "from_email": defaults.get("from_email", ""),
        }
    return mapping


def refresh_audience_cache(extra_fields: str = "") -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Fetch /lists (incl. campaign_defaults), rebuild + save the slug cache.

    Returns (mapping, raw lists) so callers needing more fields (e.g. stats)
    can request them via `extra_fields` without a second API call.
    """
    fields = "lists.id,lists.name,lists.campaign_defaults"
    if extra_fields:
        fields += f",{extra_fields}"
    data = api_get("/lists", {"count": 100, "fields": fields})
    lists = data.get("lists", [])
    mapping = _build_audience_map(lists)
    save_audience_map(mapping)
    return mapping, lists


def _audience_entry(slug: str) -> dict[str, Any]:
    """Cache entry for a slug; refreshes on miss or stale v1-format cache."""
    mapping = load_audience_map()
    stale = not all(isinstance(v, dict) and "id" in v for v in mapping.values())
    if stale or slug not in mapping:
        mapping, _ = refresh_audience_cache()
    if slug in mapping:
        return mapping[slug]
    _die(f"ERROR: Unknown audience '{slug}'. Available: "
         f"{', '.join(sorted(mapping)) or '(none)'}")


def resolve_audience(slug: str) -> str:
    """Resolve audience slug to list_id; auto-refreshes the cache on miss."""
    return _audience_entry(slug)["id"]


def get_audience_defaults(slug: str) -> tuple[str, str]:
    """Audience campaign defaults (from_name, from_email) as set in Mailchimp
    (Audience → Settings → Campaign defaults)."""
    entry = _audience_entry(slug)
    return entry.get("from_name", ""), entry.get("from_email", "")


def subscriber_hash(email: str) -> str:
    """Mailchimp member id = MD5 of the lowercase email address (protocol
    requirement, not a security use — hence usedforsecurity=False)."""
    return hashlib.md5(email.strip().lower().encode(), usedforsecurity=False).hexdigest()


def admin_url(path: str) -> str:
    return f"https://{SERVER}.admin.mailchimp.com/{path.lstrip('/')}"


def campaign_edit_url(web_id: int | str | None) -> str:
    return admin_url(f"campaigns/edit?id={web_id}") if web_id else ""


# ---------------------------------------------------------------------------
# Dry-run gate for write commands
# ---------------------------------------------------------------------------

def gate(args, plan: str) -> bool:
    """Write-command gate: without --confirm print the plan and skip execution.

    Mailchimp has no server-side validate_only, so the dry-run is a local
    plan printout. Returns True when the caller may execute.
    """
    if getattr(args, "confirm", False):
        return True
    if getattr(args, "json", False):
        # --json promises machine-readable stdout, dry-run included.
        print(json.dumps({"dry_run": True, "plan": plan.strip("\n"),
                          "hint": "Add --confirm to execute."}, ensure_ascii=False, indent=2))
        return False
    print("DRY RUN — nothing written. Plan:")
    print(plan)
    print("\nAdd --confirm to execute.")
    return False

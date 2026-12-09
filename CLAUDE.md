# Mailchimp App — CLI for the Mailchimp Marketing API

Python CLI (API v3.0) for campaigns, templates, members, segmentation and
reports. Built to be driven by a human **and** by Claude Code: structured
`--json` I/O, dry-run-by-default writes, hard-gated sending and scheduling.
Used as the engine behind the `/mailchimp` skill. User docs: README.md
(English, canonical) + README.cs.md (Czech, full) + i18n/ (short); this
file + skill + code are English; CHANGELOG + docs/api-notes.md are Czech.

## Setup

```bash
./run.sh <command> [flags]
# or: source .venv/bin/activate && python mailchimp_cli.py <command> [flags]
```

## Code structure

The implementation is a package under `mchimp/`; `mailchimp_cli.py` is a thin
entrypoint.

- `mchimp/api.py` — **engine**: `.env` config (server prefix derived from the
  API key's `-usXX` suffix), request runner with retry/back-off on 429/5xx,
  API-key redaction in error paths, problem+json error shaping, `paginate()`
  (past the 1000-row cap, injectable page_fn for tests), audience slug cache
  v2 (slug → {id, name, campaign defaults}, atomic writes), `subscriber_hash`,
  the `gate()` dry-run guard.
- `mchimp/segmentation.py` — pure segment_opts logic (no HTTP): condition
  builders + name→id resolvers, schemas verified against official docs.
- `mchimp/formatting.py` — output helpers (`_die` (NoReturn), `_output_json`,
  tables).
- `mchimp/commands/*.py` — one module per domain (`audiences`, `targeting`,
  `segments`, `campaigns`, `templates`, `members`, `reports`, `files`,
  `folders`) + `common.py` shared helpers. No shared mutable module state.
- `mchimp/cli.py` — argparse wiring via `_cmd()` (one call = parser + handler
  → parity by construction; `write=True` auto-adds `--confirm`).

## Accounts

Default key = `MAILCHIMP_API_KEY`. Extra accounts = `MAILCHIMP_API_KEY_<NAME>`
(+ optional `MAILCHIMP_SERVER_<NAME>`) in the same `.env`, selected by
`--account NAME` (top-level or per subcommand) or `MAILCHIMP_ACCOUNT`;
`api.select_account()` swaps the module config before `check_config()`.
Each named account has its own cache `.audience_cache.<name>.json`.

## Audiences

Generic — works with any Mailchimp account. Slugs are generated from
audience names (lowercase, diacritics stripped: "Můj Newsletter" →
`mujnewsletter`; collisions get `-2`, `-3`). Slug→{id, campaign defaults}
cache in `.audience_cache.json` (gitignored) auto-refreshes on miss or stale
format. Campaign-create's default from-name/reply-to come from the
audience's **campaign defaults** set in Mailchimp (Audience → Settings);
with neither defaults nor explicit flags it dies rather than invent a sender.

## Commands (53, grouped)

**Full flag reference + examples: [README.md](README.md).** Index:

- **Setup/account:** `ping`, `account`, `audiences`, `growth-history`
- **Targeting data:** `tags`, `tag-search`, `groups`, `segments`
- **Segments CRUD:** `segment-create`, `segment-update`, `segment-delete`,
  `segment-members-add`, `segment-members-remove`
- **Campaigns:** `campaigns`, `campaign-get`, `campaign-create` (incl. A/B
  variate + `--ga-slug`), `campaign-update`, `campaign-content-get`,
  `campaign-content-set`, `campaign-replicate`, `campaign-resend`,
  `campaign-delete`, `test-email`, `send-checklist`, `search-campaigns`,
  `campaign-send`
- **Scheduling:** `campaign-schedule`, `campaign-unschedule`,
  `campaign-cancel-send`
- **Templates:** `templates`, `template-upload`, `template-update`,
  `template-delete`
- **Members:** `members`, `member-get`, `member-tag`, `member-add`,
  `member-archive`, `merge-fields`
- **Reports:** `reports`, `report`, `click-details`, `sub-reports`,
  `unsubscribes`, `domain-performance`, `abuse-reports`
- **Per-recipient reports (PII):** `link-clickers`, `open-details`,
  `sent-to`, `email-activity`
- **Files:** `image-upload`, `files`, `folders`

## Safety

- **Campaigns are always created as DRAFT.** Nothing sends automatically.
- **Writes default to a dry-run plan**; `--confirm` executes. Direct-write
  exceptions (benign + frequent): `template-upload`, `image-upload`,
  `test-email`.
- **Sending is ONLY `campaign-send`**, hard-gated: `--confirm-subject` must
  match the exact subject line (any variant for A/B campaigns), campaign
  must be a draft, Mailchimp send-checklist must pass (`--force` overrides
  checklist only). Per the skill, it runs only after the user's explicit
  in-session approval.
- **Tracking policy `MAILCHIMP_TRACKING=off`** (`.env`, opt-in, all
  accounts): `campaign-create` stores click tracking + GA tagging OFF, and
  `test-email` (drafts), `campaign-send`, `campaign-schedule` turn them OFF
  again right before acting (PATCH + read-back, refuse on failure) — the UI
  Settings & Tracking dialog pre-ticks GA and a Save persists it.
  `--keep-tracking` opts out. Unset = Mailchimp defaults, guard inactive.
- **Scheduling is `campaign-schedule`** — the SAME hard gate as send, plus
  local time validation (explicit timezone required, UTC quarter-hours only,
  future only). Same explicit-approval rule as send. The stop verbs
  `campaign-unschedule` (drafts the campaign again) and
  `campaign-cancel-send` (Pro only, 403 otherwise) only ever PREVENT
  delivery.
- **Member exports and per-recipient reports contain PII** (emails) — keep
  local, never commit; the member export drops merge_fields so the signed
  PREFTOKEN can't leak.
- `member-add` never downgrades an existing member's status (upsert with
  `status_if_new`); permanent member deletion is intentionally not
  implemented (`member-delete` does not exist — GDPR erasure via UI).
- `campaign-delete` refuses non-drafts without `--force` (reports are lost).
- `segment-delete` on a STATIC segment requires `--force` — static segments
  ARE tags; deleting one strips the tag from every member.
- API key never reaches stdout/stderr (redaction in the request engine).

## ⚠️ Critical for automation (read before scripting writes)

- **Tags ARE static segments** — targeting a tag means resolving its backing
  segment id first (the CLI does this; names are case-insensitive).
- **Tag negation** = `static_not`; **group filters** = `Interests` conditions
  with `field: interests-<category_id>` and interest-id **arrays**.
- `--segment` (saved_segment_id) cannot combine with `--tag`/`--group`.
- `recipient_count` computes **asynchronously** after create/update — 0 right
  after creation is normal; `send-checklist` has the true number.
- `PATCH /campaigns` works on drafts only; the CLI merges settings over
  current values (subject/from/reply-to must stay present).
- **Variate (A/B) campaigns have NO `settings.subject_line`** — subjects live
  in `variate_settings.subject_lines`; the send/schedule gates match against
  all of them. `wait_time` is minutes; `manual` winner forces wait 0.
- **`schedule_time` accepts quarter-hours only** (:00/:15/:30/:45 UTC);
  `timewarp` XOR `batch_delivery`, both paid features. `unschedule` works
  only on status `schedule`.
- Template updates do NOT propagate to drafts built from the template.
- **A template applies only to a campaign with NO content yet.** On a
  template-based draft (incl. any replica) `PUT /content {html}` silently
  reverts ~4 s later → `campaign-content-set` refuses `template_id` ≠ 0,
  `campaign-update --template-id` always refuses. Content-set read-backs
  after 8 s. New body from a template = `template-upload` → fresh
  `campaign-create --template-id`.
- `--json` ⇒ stdout is pure JSON (dry-run plan too); progress → stderr.
- `growth-history.subscribed` is the cumulative month total, not the gain —
  the CLI computes the delta.
- Resend drafts (`campaign-resend`) require a fully **sent** source campaign.
- GA tracking is per-campaign (`tracking.google_analytics`, ≤50 bytes); the
  account-wide auto-track toggle is UI-only, not in the API.
- Rate limits: 10 concurrent connections; CLI retries 429/5xx with back-off.

Full API behaviour and quirks: **[docs/api-notes.md](docs/api-notes.md)**.

## Testing

```bash
source .venv/bin/activate
python -m pytest tests/ -q               # 131 offline tests, no HTTP
python scripts/check_docs_consistency.py # CLI ↔ docs ↔ skill consistency
```

`tests/conftest.py` fakes credentials, blocks real HTTP outright and
provides `fake_api` (route table over the api_get/post/… seam) — command
handlers are testable end-to-end offline. No test may ever touch the real
API or `.env`.

## Release checklist

Bump `__version__` in `mchimp/__init__.py` → update README.md + README.cs.md
(version line, 🆕 section, command tables; `i18n/` only when the quick start,
main features or name change), CLAUDE.md (command count/index), CHANGELOG.md
(new `## [x.y.z] — YYYY-MM-DD` entry), bundled skill → run
`python scripts/check_docs_consistency.py` (must pass) → run
`python -m pytest tests/ -q` (must pass) → commit → tag `vX.Y.Z` → GitHub
Release.

## Documentation map

- **[README.md](README.md)** — full command reference, flags, worked examples (English, canonical); **[README.cs.md](README.cs.md)** — full Czech version. Read when changing commands/flags: both full READMEs change in the same commit.
- **[docs/api-notes.md](docs/api-notes.md)** — how the Mailchimp API actually behaves.
- **[CHANGELOG.md](CHANGELOG.md)** — version history.
- **`skill/mailchimp/`** — the bundled Claude Code skill (`/mailchimp`),
  single canonical GENERIC copy (SKILL.md + `mailchimp-campaign-playbook.md`);
  never put the maintainer's accounts, audiences or house rules there.
  Install: `skill/INSTALL.md`.

# Mailchimp App

**🇬🇧 English** · [🇨🇿 Čeština](README.cs.md) · [🇪🇸 Español](i18n/README.es.md) · [🇧🇷 Português](i18n/README.pt-BR.md) · [🇩🇪 Deutsch](i18n/README.de.md) · [🇫🇷 Français](i18n/README.fr.md) · [🇨🇳 简体中文](i18n/README.zh-CN.md) · [🇯🇵 日本語](i18n/README.ja.md) · [🇸🇪 Svenska](i18n/README.sv.md) · [🇳🇴 Norsk](i18n/README.nb.md) · [🇩🇰 Dansk](i18n/README.da.md)

A Python CLI for managing Mailchimp (campaigns, templates, members, segmentation, reports) through the Marketing API v3.0. For marketers and founders who want to run their newsletters through an AI agent (Claude Code) or their own scripts instead of clicking around Mailchimp.

Author: [Jindřich Fáborský](https://www.faborsky.com)

> 🆕 Current version **3.1.0**, release history in **[CHANGELOG.md](CHANGELOG.md)**. Want to hear about new versions? Set the repo to **Watch → Custom → Releases**.

> [!TIP]
> **The app is free and it's yours.** Clone it, use it, rebuild it your way.
>
> Want to build tools like this for your own marketing? That's what I teach: **[faborsky.com](https://www.faborsky.com)**.

## 🆕 What's new (3.1.0)

- **Several Mailchimp accounts in one `.env`**: `MAILCHIMP_API_KEY_<NAME>`, switched with `--account name` (see [Several Mailchimp accounts](#several-mailchimp-accounts)).
- **Optional tracking policy `MAILCHIMP_TRACKING=off`** for teams that measure with their own UTM links: new campaigns without Mailchimp click tracking and GA tagging, plus a guard before test emails, sends and schedules (the Mailchimp UI pre-ticks GA on its own). See [Tracking](#google-analytics-and-tracking).
- **`campaign-content-set` no longer reports a false success**: it verifies by read-back that the HTML really stuck, and refuses template-based drafts (Mailchimp would silently restore the template HTML a few seconds later).
- **Images from `--images-dir`** are also uploaded from `background="…"` and CSS `url(...)`; `--json` always prints pure JSON on stdout.
- **Tests**: 105 → 131.

## What was new in 3.0.0

The first public release: works with any Mailchimp account (audience slugs from names, sender from the audience's *campaign defaults*), 35 → 53 commands incl. scheduling (`campaign-schedule`), A/B subject tests, segment CRUD and per-recipient reports, API-key redaction and an MIT license.

Full list of changes: [CHANGELOG.md](CHANGELOG.md).

## Two ways to use the app

**A) Orchestration through Claude Code (recommended).** An AI agent drives the app and you give it tasks in plain language. Copy this prompt into Claude Code:

> Clone the repo `https://github.com/faborsky/mailchimp-app.git` into `~/dev/mailchimp-app`, run `./setup.sh`, install the skill following `skill/INSTALL.md` and walk me through filling in `.env` (I need a Mailchimp API key; the steps are in the README under "Getting an API key"). Then check that it works with `./run.sh ping` and `./run.sh audiences`.

The `/mailchimp` skill then handles the whole newsletter workflow (template → draft → test → approval → send) with built-in safety rules (drafts first, dry-run, send/schedule only after explicit approval).

**B) Your own automations.** The CLI has stable `--json` output, dry-run by default and retry logic, so you can safely call it from scripts, cron jobs or your own agents:

```bash
./run.sh reports --count 5 --json | jq '.[].open_rate'
./run.sh members --audience newsletter --json > members.json     # PII, keep it local
./run.sh campaign-create --audience newsletter --subject "Test"           # dry-run plan
./run.sh campaign-create --audience newsletter --subject "Test" --confirm # write
```

## Requirements

- Python 3.9+
- A Mailchimp account (the free plan covers everything except `campaign-cancel-send`)

## Installation

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh            # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see below)
./run.sh ping         # smoke test
./run.sh audiences    # first read + audience slug cache
```

### Windows

`setup.sh`/`run.sh` are bash scripts. On Windows use **Git Bash** (part of [Git for Windows](https://git-scm.com/download/win)) or **WSL** and the steps above work unchanged. Plain PowerShell alternative:

```powershell
git clone https://github.com/faborsky/mailchimp-app.git; cd mailchimp-app
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # fill in the API key
python mailchimp_cli.py ping
```

## Getting an API key, step by step

Mailchimp has the simplest authentication you'll find among marketing APIs: **one API key that never expires**. No OAuth, no app review, no token refresh.

1. Log in to [Mailchimp](https://admin.mailchimp.com) → click your **profile icon** (bottom left) → **Account & billing**.
2. **Extras → API keys** → **Create A Key** → name it (e.g. "CLI") and copy the value. **It is shown only once.**
3. Put the key into `.env` as `MAILCHIMP_API_KEY`. Done. The CLI derives the server prefix (`us1`–`us21`…, your account's data center) from the key's suffix (`...-usXX`); set `MAILCHIMP_SERVER` only in the unusual case that your key has no suffix.
4. The default sender (from name + reply-to) comes from **Audience → Settings → Campaign defaults**. Set it there once and `campaign-create` won't ask for it again.

### Several Mailchimp accounts

Another account = another line in `.env`: `MAILCHIMP_API_KEY_<NAME>=…` (e.g. `MAILCHIMP_API_KEY_SHOP`). Select it with `--account shop` (before or after the command: `./run.sh --account shop reports`, `./run.sh reports --account shop`) or with the env var `MAILCHIMP_ACCOUNT=shop`. Without the flag the default `MAILCHIMP_API_KEY` is used. Each account has its own slug cache (`.audience_cache.<name>.json`).

### Tracking (optional)

`MAILCHIMP_TRACKING=off` in `.env` (applies to all accounts) = campaigns without Mailchimp click tracking and GA tagging; opens are still tracked. Useful when you measure with your own UTM links. Without the variable, Mailchimp's defaults apply. Details in [Google Analytics and tracking](#google-analytics-and-tracking).

> **Security:** the API key belongs **only in `.env`** (it's in `.gitignore`, setup sets its permissions to 600). Never put it in code, git or a chat. The key has full access to the account; if it leaks, revoke it right away under Account & billing → API keys.

## Safety model

1. **Campaigns are ALWAYS created as drafts.** Nothing is sent automatically.
2. **Writes default to a dry-run**: they print a plan and do nothing. Only `--confirm` executes. Exceptions (direct writes, because they are benign and frequent): `template-upload`, `image-upload`, `test-email`.
3. **Sending = the single command `campaign-send`** with a hard gate: it needs `--confirm-subject` with the campaign's EXACT subject line, the campaign must be a draft and it must pass Mailchimp's send checklist (`--force` overrides the checklist only, never the subject).
4. **Scheduled sending = `campaign-schedule`**: the same hard gate as send (exact subject + draft + checklist) plus a time check (UTC, quarter-hours only). The stop verbs `campaign-unschedule` and `campaign-cancel-send` only ever stop delivery.
5. Member exports and per-recipient reports contain email addresses (PII). Keep them local, never commit them.
6. Destructive steps have extra brakes: `campaign-delete` deletes a non-draft only with `--force` (you'd lose its reports), `segment-delete` on a static segment requires `--force` (a static segment is a tag!). Permanent member deletion intentionally doesn't exist (GDPR erasure belongs in the UI).

### Rate limits

Mailchimp allows **10 concurrent connections**; on 429/5xx the CLI retries with 2/5/15 s back-off and honours `Retry-After`. The server times out requests after 120 s. Large reads (member exports) are paginated automatically 1000 rows at a time and trimmed with `fields` so no data is transferred needlessly.

## Commands (53)

### Setup & account

| Command | Description |
|---------|-------------|
| `ping` | API + key health check |
| `account` | Account snapshot (plan, total contacts) |
| `audiences` | Audiences with stats; refreshes the slug cache |
| `growth-history --audience <slug> [--months N]` | Monthly list growth (total + delta) |

### Targeting data (segmentation building blocks)

| Command | Description |
|---------|-------------|
| `tags --audience <slug>` | Tags (static segments) with member counts and ids |
| `tag-search --audience <slug> --name "vip"` | Search tags by name |
| `groups --audience <slug>` | Interest groups (category/group) with ids and counts |
| `segments --audience <slug>` | Saved segments (without tags) |

### Segments (CRUD)

| Command | Description |
|---------|-------------|
| `segment-create --audience <slug> --name "X" --static [--email a@b.com,…]` [write] | New STATIC segment (= a new tag), optionally with members |
| `segment-create --audience <slug> --name "X" --tag VIP --not-group "News"` [write] | New saved segment from conditions (same flags as campaign targeting) |
| `segment-update --audience <slug> --segment-id N [--name "Y"] [conditions]` [write] | Rename / new conditions for a saved segment |
| `segment-delete --audience <slug> --segment-id N [--force]` [write] | Delete a segment. **Static = tag, needs `--force`!** |
| `segment-members-add --audience <slug> --segment-id N --email a@b.com,…` [write] | Bulk-add members to a static segment (tag) |
| `segment-members-remove --audience <slug> --segment-id N --email a@b.com,…` [write] | Bulk-remove members from a static segment |

### Campaigns

| Command | Description |
|---------|-------------|
| `campaigns [--status save\|paused\|schedule\|sending\|sent] [--audience <slug>] [--count N]` | Campaigns incl. drafts |
| `campaign-get --campaign-id ID` | Campaign detail (incl. segment_text, GA tracking and A/B variants) |
| `campaign-create` [write] | Creates a DRAFT (regular or A/B), see Targeting and A/B below |
| `campaign-update` [write] | Change a draft's subject/from/reply-to/targeting/GA; `--clear-segment` removes the segment. `--template-id` exits with an error: Mailchimp won't switch the template on a draft that has content (see below) |
| `campaign-content-get --campaign-id ID [--out file.html]` | Download the campaign HTML |
| `campaign-content-set --campaign-id ID --file x.html [--images-dir dir]` [write] | Replace a draft's HTML (plain text is regenerated) and verify it by read-back after 8 s. Refuses a template-based draft (incl. its replica): Mailchimp would silently restore the template HTML a few seconds later |
| `campaign-replicate --campaign-id ID` [write] | Duplicate a campaign as a new draft |
| `campaign-resend --campaign-id ID [--type to_non_openers\|to_new_subscribers\|to_non_clickers\|to_non_purchasers]` [write] | Create a resend DRAFT from a sent campaign |
| `campaign-delete --campaign-id ID [--force]` [write] | Delete a draft (sent only with `--force`, and you lose the reports!) |
| `test-email --campaign-id ID --email a@b.com[,c@d.com] [--keep-tracking]` | Test email (direct write); with `MAILCHIMP_TRACKING=off` it first turns GA and click tracking off on a draft |
| `send-checklist --campaign-id ID` | Send-readiness checklist (read-only) |
| `search-campaigns --query "text"` | Full-text campaign search |
| `campaign-send --campaign-id ID --confirm-subject "<exact subject>" [--force] [--keep-tracking]` | **SENDS the campaign**, hard-gated; with `MAILCHIMP_TRACKING=off` it first turns GA and click tracking off (`--keep-tracking` leaves them) |

### Scheduling

| Command | Description |
|---------|-------------|
| `campaign-schedule --campaign-id ID --schedule-time 2026-09-01T18:00:00+02:00 --confirm-subject "…" [--timewarp \| --batch-count N --batch-delay MIN] [--force] [--keep-tracking]` | **SCHEDULES the send**, same hard gate as send; time with a timezone, quarter-hours only (:00/:15/:30/:45 UTC) |
| `campaign-unschedule --campaign-id ID` [write] | Cancel a scheduled send → the campaign goes back to draft |
| `campaign-cancel-send --campaign-id ID` [write] | Stop a delivery in progress (Mailchimp Pro only) |

#### New content for an existing draft

`campaign-content-set` works only on an HTML draft (`template_id` 0: a new
empty draft or a draft whose HTML was already set by content-set, and their
replicas). On a template-based draft Mailchimp accepts the PUT, returns the
new HTML for ~1 s and then regenerates it from the template; re-assigning the
template (`PUT {template}` or `PATCH settings.template_id`) does nothing on a
draft that has content. To get a new newsletter body from a template:

```bash
./run.sh template-upload --file new.html --name "Newsletter 2026-12" --images-dir ./images --json
./run.sh campaign-create --audience <slug> --template-id <new id> --subject "…" [targeting] --confirm
```

`--json` always prints pure JSON on stdout (the dry-run plan too: `{"dry_run": true, "plan": …}`);
progress messages (image uploads) go to stderr.

#### Campaign targeting (campaign-create / campaign-update / segment-create)

```bash
# Only members with a tag:
./run.sh campaign-create --audience newsletter --subject "…" --tag Customer --confirm

# Members with tag A who do NOT have tag B (negation):
… --tag Customer --not-tag opted-out-of-promos

# Interest group, with its category when ambiguous:
… --group "Weekly news"
… --group "What you want to receive/Product news"

# Combination, OR instead of AND:
… --tag A --tag B --match any

# Saved segment (can't be combined with --tag/--group):
… --segment "Active readers"    # or --segment 12345
```

`--tag/--not-tag/--group/--not-group` are repeatable; `--match all` (default) = AND, `--match any` = OR. The dry-run plan prints the resolved conditions; check them before `--confirm`. After creating the campaign the CLI prints `recipient_count` (it takes a moment to compute; `send-checklist` has the reliable number).

#### A/B subject test (variate campaign)

```bash
# 2-8 subject variants; default: 50% of the list gets the test, you pick the winner manually
./run.sh campaign-create --audience newsletter \
  --variate-subject "News from the world of AI" \
  --variate-subject "5 things you missed this week" --confirm

# Automatic winner by opens after 4 hours, test on 30% of the list:
… --variate-winner opens --variate-wait-hours 4 --variate-test-size 30

# Variant results after sending:
./run.sh sub-reports --campaign-id abc123
```

For an A/B campaign, `campaign-send`/`campaign-schedule` accept any of the variants in `--confirm-subject`.

#### Google Analytics and tracking

```bash
# Per campaign, the slug shows up in utm_campaign:
./run.sh campaign-create … --ga-slug "september-newsletter"
./run.sh campaign-update --campaign-id ID --ga-slug ""      # turns GA tracking off
```

The global "auto-tag all campaigns" switch exists only in the account UI (Integrations → Google Analytics). The API can't set it; `--ga-slug` controls tracking per campaign.

**`MAILCHIMP_TRACKING=off`** (in `.env`): `campaign-create` creates campaigns with click tracking (`html_clicks`/`text_clicks`) off and an empty GA tag; opens stay on. The Settings & Tracking dialog in the Mailchimp UI, however, pre-ticks GA on every campaign by itself (even with the GA integration disconnected), and clicking Save there stores it. That's why `test-email` (on a draft), `campaign-send` and `campaign-schedule` turn tracking off again right before acting and verify it by read-back; if that fails, they refuse. `--keep-tracking` keeps tracking you set on purpose (`--ga-slug`).

### Templates

| Command | Description |
|---------|-------------|
| `templates [--count N]` | User templates |
| `template-upload --file x.html --name "X" [--images-dir dir] [--folder-id ID]` | New template (direct write); with `--images-dir` it uploads the images and rewrites relative paths in `src=`, `background=` and CSS `url(...)`. Only image files inside `--images-dir` are uploaded; anything else is skipped with a warning |
| `template-update --template-id ID [--file x.html] [--name "X"]` [write] | Replace a template's HTML/name (drafts built from the template are not updated) |
| `template-delete --template-id ID` [write] | Delete a template |

### Members

| Command | Description |
|---------|-------------|
| `members --audience <slug> [--tag X]` | Member export with opt-in date + tags (read-only, PII) |
| `member-get --email a@b.com [--audience <slug>] [--activity]` | Member detail; without `--audience` it searches all audiences |
| `member-tag --audience <slug> --email a@b.com[,…] --tag X [--tag Y] [--remove]` [write] | Add/remove tag(s) on members |
| `member-add --audience <slug> --email a@b.com --status subscribed\|pending [--merge FNAME=Jane] [--tag X]` [write] | Upsert a member (`pending` = double opt-in; never overwrites an existing member's status) |
| `member-archive --audience <slug> --email a@b.com` [write] | Archive a member (reversible; permanent deletion intentionally doesn't exist) |
| `merge-fields --audience <slug>` | The audience's merge fields (KEYs for `member-add --merge`) |

### Reports

| Command | Description |
|---------|-------------|
| `reports [--count N] [--audience <slug>]` | Recent sent campaigns with key metrics |
| `report --campaign-id ID` \| `report --latest --audience <slug>` | Full report for one campaign incl. top links |
| `click-details --campaign-id ID` \| `--latest --audience <slug>` | Clicks per URL (section performance via utm_content) |
| `sub-reports --campaign-id ID` | A/B variant results (open/click rate per variant) |
| `unsubscribes --campaign-id ID` \| `--latest --audience <slug>` | Who unsubscribed + reason (PII) |
| `domain-performance --campaign-id ID` \| `--latest --audience <slug>` | Deliverability per domain (gmail.com, outlook.com…) |
| `abuse-reports --campaign-id ID` \| `--latest --audience <slug>` | Spam complaints (PII) |

### Per-recipient reports (PII, keep local)

| Command | Description |
|---------|-------------|
| `link-clickers --campaign-id ID --url "article-a"` (or `--link-id`) | **WHO clicked** a specific link, ideal for tagging them afterwards |
| `open-details --campaign-id ID` | Who opened + how many times |
| `sent-to --campaign-id ID` | Who received the campaign + delivery status |
| `email-activity --campaign-id ID [--since ISO] [--email a@b.com]` | Event timeline (open/click/bounce) per recipient |

### File Manager

| Command | Description |
|---------|-------------|
| `image-upload --file x.png [--folder-id ID]` | Upload an image, returns the CDN URL (direct write) |
| `files [--count N]` | Files in the File Manager |
| `folders [--type campaign\|template\|file]` | Folders with ids (for `--folder-id` flags) |

## Typical workflow: newsletter

```bash
# 1. Upload the template (images are uploaded and rewritten automatically)
./run.sh template-upload --file newsletter.html --name "Newsletter 2026-09" --images-dir ./images --json

# 2. Create a draft targeted at a group (dry-run → check → --confirm)
./run.sh campaign-create --audience newsletter --subject "…" --preview-text "…" \
  --template-id 12345 --group "Weekly news" --ga-slug "newsletter-2026-09"
./run.sh campaign-create … --confirm --json

# 3. Test email + checklist
./run.sh test-email --campaign-id abc123 --email test@example.com
./run.sh send-checklist --campaign-id abc123

# 4. Send now (only after explicit approval!) …
./run.sh campaign-send --campaign-id abc123 --confirm-subject "…exact subject…"
#    … or schedule it for Tuesday 6 pm Prague time:
./run.sh campaign-schedule --campaign-id abc123 --schedule-time 2026-09-01T18:00:00+02:00 \
  --confirm-subject "…exact subject…"

# 5. Next day: performance + who clicked the main article
./run.sh report --latest --audience newsletter
./run.sh link-clickers --latest --audience newsletter --url "main-article"
```

## Claude Code skill (/mailchimp)

`skill/mailchimp/` contains an operator skill with the newsletter workflow, a campaign playbook and safety rules (drafts first, dry-run, send and schedule only after explicit approval in the conversation). Installation: [skill/INSTALL.md](skill/INSTALL.md).

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/
```

The suite (131 tests) covers the safety mechanisms (API-key redaction, the send/schedule hard gates incl. A/B variants, the dry-run gate, the tracking guard, retry policy, member PII shaping). It runs fully offline, without credentials.

## Documentation

- [CHANGELOG.md](CHANGELOG.md): version history (follow via Watch → Custom → Releases)
- [docs/api-notes.md](docs/api-notes.md): how the Marketing API actually behaves, incl. live-verified quirks (segmentation schemas, limits, templates)
- [skill/mailchimp/mailchimp-campaign-playbook.md](skill/mailchimp/mailchimp-campaign-playbook.md): campaign playbook for an AI agent (targeting, testing, sending, measuring)
- [CLAUDE.md](CLAUDE.md): orientation for AI agents (code structure, safety, release checklist)

## Bugs and ideas

If something is broken or missing, open a **GitHub Issue**. Pull requests are welcome; the repo is primarily for learning. Match the style of the surrounding code and include a test.

## License

[MIT](LICENSE) © 2026 Jindřich Fáborský

## Author

[Jindřich Fáborský](https://www.faborsky.com), marketer and educator from Brno, Czech Republic. I teach marketers to build their own tools with AI.

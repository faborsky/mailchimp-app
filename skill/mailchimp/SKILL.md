---
name: mailchimp
description: Manage Mailchimp campaigns, templates, members, segments, and analytics via the mailchimp-app CLI. Draft-first, hard-gated sending and scheduling.
argument-hint: "[command] [parameters]"
allowed-tools: Bash, Read, Glob
---

# Mailchimp Skill

Manage Mailchimp via the CLI app at `<MAILCHIMP_APP_DIR>`.

## Run

```bash
<MAILCHIMP_APP_DIR>/run.sh <command> [flags]
```

Use `--json` whenever you parse output programmatically.

If `<MAILCHIMP_APP_DIR>` is still literally in this file, STOP and ask the
user for the app path (the install step was skipped).

## SAFETY — READ FIRST

- Campaigns are always **created as DRAFT**. Nothing goes out automatically.
- **Writes default to a dry-run plan** — run without `--confirm` first, show
  the plan to the user, and only after their approval re-run with `--confirm`.
  Direct writes without `--confirm` (benign): `template-upload`,
  `image-upload`, `test-email`.
- The CLI **CAN send a campaign**, but ONLY via the hard-gated `campaign-send`
  command — and ONLY after the user **explicitly approves the send in this
  session**. "Prepare / upload / create a campaign" ≠ "send it". When unsure
  whether the user meant *send*, ask.
- **Scheduling (`campaign-schedule`) follows the exact same rule as sending**:
  it commits real delivery at a future time, so it runs ONLY after the user's
  explicit in-session approval, with the same checklist review. A scheduled
  send can be undone with `campaign-unschedule` — mention that in your report.
- `campaign-send`/`campaign-schedule` refuse to run unless
  `--confirm-subject "<exact subject>"` matches the campaign's real subject
  line (for A/B campaigns: any of the variants), and they verify Mailchimp's
  send-checklist first. Schedule times need an explicit timezone and land on
  UTC quarter-hours (:00/:15/:30/:45).
- `segment-delete` on a static segment deletes a TAG from all members — the
  CLI requires `--force`; treat it as destructive and confirm with the user.
- Member exports and per-recipient reports contain e-mail addresses (PII) —
  keep local, never commit.

## Load Reference Documents

- `mailchimp-campaign-playbook.md` (this folder) — read it before creating
  a campaign: account gate, targeting (tags = state, groups = preference),
  templates, A/B tests, test → approve → send, measurement (Mailchimp click
  tracking vs own UTM), list hygiene, brief template.
- Your own know-how files in this folder (audiences, tags, tone, templates),
  if you added any — see `skill/INSTALL.md`.

## Commands overview

Full reference: `<MAILCHIMP_APP_DIR>/README.md`. API behaviour:
`<MAILCHIMP_APP_DIR>/docs/api-notes.md`. Read them when unsure — this skill
deliberately does not duplicate flags.

- **Read-only:** `ping`, `account`, `audiences`, `growth-history`, `tags`,
  `tag-search`, `groups`, `segments`, `campaigns`, `campaign-get`,
  `campaign-content-get`, `send-checklist`, `search-campaigns`, `templates`,
  `members`, `member-get`, `merge-fields`, `reports`, `report`,
  `click-details`, `sub-reports`, `unsubscribes`, `domain-performance`,
  `abuse-reports`, `link-clickers`, `open-details`, `sent-to`,
  `email-activity`, `files`, `folders`
- **Writes (dry-run → --confirm):** `campaign-create`, `campaign-update`,
  `campaign-content-set`, `campaign-replicate`, `campaign-resend`,
  `campaign-delete`, `campaign-unschedule`, `campaign-cancel-send`,
  `template-update`, `template-delete`, `member-tag`, `member-add`,
  `member-archive`, `segment-create`, `segment-update`, `segment-delete`,
  `segment-members-add`, `segment-members-remove`
- **Direct writes:** `template-upload`, `image-upload`, `test-email`
- **Hard-gated (explicit user approval REQUIRED):** `campaign-send`,
  `campaign-schedule`

## Campaign targeting

`campaign-create` / `campaign-update` / `segment-create` accept repeatable
segment flags:

```bash
--tag X            # members WITH tag X
--not-tag X        # members WITHOUT tag X (negation)
--group "G"        # members in interest group G ("Category/G" if ambiguous)
--not-group "G"    # members NOT in group G
--match all|any    # AND (default) / OR
--segment NAME|ID  # saved segment (campaigns only; not with --tag/--group)
```

Discover available values first with `tags --audience <slug>` and
`groups --audience <slug>`. The dry-run plan prints the resolved conditions —
verify them before `--confirm`.

## Workflows

### Write command

1. Run the command WITHOUT `--confirm` → show the printed plan to the user.
2. After explicit approval, re-run WITH `--confirm`.
3. Report results (IDs, links, recipient counts).

### Upload-and-create (newsletter)

1. `template-upload --file x.html --name "…" --images-dir <dir>` → template_id
2. `campaign-create --audience <slug> --template-id … --subject "…"`
   (dry-run → approve → `--confirm`) → campaign_id
3. `test-email --campaign-id … --email <user's email>`
4. Report template_id, campaign_id, Mailchimp UI link. The campaign is NOT sent.

### New body for an existing draft (campaign-content-set)

- `campaign-content-set` works only on HTML drafts (`template_id` 0). It
  refuses template-based drafts — including a **replica** of a template
  newsletter: Mailchimp silently reverts the HTML from the template within
  ~4 s. `campaign-update --template-id` refuses too (no-op on drafts with content).
- New body for a template newsletter = `template-upload` the new HTML →
  `campaign-create --template-id <new id>` with the same targeting →
  test-email → delete the old replica (dry-run → approve).
- Success = `"verified": true` (read-back after 8 s). A read-back error
  means: do NOT test or send that draft.

### Send (EXPLICIT approval only)

Triggered ONLY when the user explicitly says to send. Never infer it.

1. Recommend a test email first if none was sent.
2. `send-checklist --campaign-id <id> --json` → show the user a final summary:
   audience + **recipient_count**, subject, from-name, segment, `is_ready`.
3. Ask for final approval: sending is immediate and irreversible.
4. Only then: `campaign-send --campaign-id <id> --confirm-subject "<exact subject>"`.
5. Report: sent, to whom, how many recipients.

If `is_ready` is false, do NOT send — list the failing checklist items and let
the user decide (`--force` only on their explicit request).

### Schedule (EXPLICIT approval only)

Same rules as Send — a scheduled campaign WILL go out without further human
action.

1. Steps 1–2 as in Send (test email recommendation + checklist summary),
   plus the exact delivery time converted to the user's timezone.
2. Ask for final approval of campaign + time.
3. Only then: `campaign-schedule --campaign-id <id> --schedule-time <ISO+tz>
   --confirm-subject "<exact subject>"` (quarter-hours only — the CLI
   suggests the nearest valid slots on mismatch).
4. Report: what is scheduled, for when (user's timezone AND UTC), and that
   `campaign-unschedule --campaign-id <id> --confirm` undoes it.

## Notes

- Audience slugs are cached on first `audiences` run; use slugs in all
  commands (`--audience <slug>`).
- From-name and reply-to default to the audience's campaign defaults set in
  Mailchimp — override only when asked.
- `recipient_count` right after create may be 0 (computes async) —
  `send-checklist` has the true number.
- A/B testing: `campaign-create --variate-subject "A" --variate-subject "B"`;
  results via `sub-reports` after sending.
- GA tracking per campaign: `--ga-slug` (account-wide auto-track is UI-only).
- `MAILCHIMP_TRACKING=off` in the app's `.env` = the user measures with own
  UTM links: new campaigns get click tracking + GA tagging OFF, and
  `test-email` / `campaign-send` / `campaign-schedule` turn them off again
  before acting (the UI dialog pre-ticks GA and a Save stores it). Pass
  `--keep-tracking` only for a deliberate `--ga-slug` campaign. Click reports
  (`click-details`, `link-clickers`) are empty for such campaigns.
- Next-day performance: `report --latest --audience <slug>`; who clicked a
  specific link: `link-clickers --url <substring>` (then e.g. `member-tag`).

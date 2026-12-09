# Mailchimp — campaign playbook (how to run a newsletter campaign well)

Distilled from the Mailchimp Marketing API reference and live-verified
behaviour recorded in `<MAILCHIMP_APP_DIR>/docs/api-notes.md` (the source of
truth when the two disagree). Use it to turn "send a newsletter about X to
Y" into a safe, measurable campaign: audience → targeting → content → test →
approval → send → read the results.

## 0. Before the first campaign — account gate

| # | Layer | What must be true | How to verify |
|---|---|---|---|
| 1 | **Key + account** | `ping` works; the right account is selected (`--account NAME` for extra keys) | `ping`, `account` |
| 2 | **Audience** | You know which audience the user means; slugs come from audience names | `audiences` |
| 3 | **Sender** | The audience has **campaign defaults** (from name + reply-to) set in Mailchimp → Audience → Settings. Without them and without `--from-name`/`--reply-to`, `campaign-create` refuses rather than invent a sender | `audiences` (defaults are cached), dry-run plan shows the sender + its source |
| 4 | **Sending domain** | The from-address domain is verified and authenticated in Mailchimp (SPF/DKIM). Unauthenticated domains hurt deliverability | Mailchimp UI → Domains (not in this CLI); `send-checklist` before every send |
| 5 | **Measurement** | Decide how clicks are measured: Mailchimp click tracking (default) **or** your own UTM links with `MAILCHIMP_TRACKING=off` in `.env` (§5) | `.env`, `campaign-get` (tracking) |

## 1. Targeting — tags are state, groups are preference

- **Tags** (static segments) describe *what is true about a contact*:
  customer, attended an event, bought product X. Your systems set them
  (`member-tag`, `segment-members-add`), people don't. Target with
  `--tag` / `--not-tag`.
- **Interest groups** describe *what the contact asked to receive* (signup
  form checkboxes). Respect them: a weekly digest goes to the digest group,
  not to everyone. Target with `--group` / `--not-group`.
- Combine: customer-only product update = `--tag Customer`; acquisition
  content = the whole audience minus customers = `--not-tag Customer`.
- **Saved segments** (`--segment`) are for conditions the CLI doesn't build
  (activity, dates, merge fields). They can't be mixed with `--tag/--group`.
- Always read the resolved conditions in the dry-run plan before
  `--confirm`, then check the real `recipient_count` in `send-checklist`
  (it is computed asynchronously, 0 right after create is normal).
- When the target is ambiguous ("send it to the newsletter people"), ask.
  The wrong segment is the most expensive mistake after a wrong send.

## 2. Content — templates are applied once

- New newsletter body = `template-upload` (with `--images-dir`, local images
  are uploaded and paths rewritten) → `campaign-create --template-id`.
- **A template is applied only to a campaign that has no content yet.**
  Changing the template of an existing draft (incl. every replica) does
  nothing, and `PUT /content {html}` on a template-based draft is silently
  reverted ~4 s later. The CLI refuses both; the fix is always a fresh
  `campaign-create` from the new template, then delete the old draft.
- Template updates (`template-update`) do NOT propagate to drafts already
  built from the template.
- `campaign-content-set` is for HTML drafts only (`template_id` 0) and
  reports success only after an 8 s read-back (`"verified": true`). A
  read-back error = don't test or send that draft.
- Preview text (`--preview-text`) is the second subject line in most inboxes;
  set it every time.

## 3. Subject lines and A/B tests

- A/B test subject lines with `--variate-subject` (2–8 variants). Test only
  one variable at a time; the CLI tests subjects.
- Pick the winner metric deliberately: `opens` is noisy since Apple Mail
  Privacy Protection inflates opens; prefer `clicks` when the email has a
  clear call to action. `manual` = you pick after reading `sub-reports`.
- Small lists: a 50/50 test of the whole list (`--variate-test-size 100`
  with manual winner) gives more signal than a 20 % test phase.
- A/B campaigns have no single subject: the send/schedule gate accepts any
  of the variants in `--confirm-subject`.

## 4. Test → approve → send (or schedule)

1. `test-email` to the user (and ideally a second client, e.g. Gmail +
   Outlook). Ask them to click every link.
2. `send-checklist` → show audience, segment text, **recipient count**,
   subject, from-name, `is_ready`. Not ready = stop and list the items.
3. Ask for explicit approval with the number of recipients in the sentence.
   Sending is immediate and irreversible.
4. `campaign-send --confirm-subject "<exact subject>"`, or
   `campaign-schedule` (UTC quarter-hours; state the time in the user's
   timezone AND UTC; `campaign-unschedule` undoes it).
- **Never** send on your own initiative. "Prepare / upload / create" is not
  "send".
- Resend to non-openers (`campaign-resend`) only from a fully sent campaign,
  ~24 h later, with a different subject line.

## 5. Measurement

- Mailchimp click tracking rewrites every link to a Mailchimp redirect and
  feeds `click-details` / `link-clickers` (who clicked what — useful for
  tagging interested people).
- Teams that measure in their own analytics use **UTM parameters in the
  links** (`utm_source=newsletter&utm_medium=email&utm_campaign=<issue>&
  utm_content=<section>`) and set `MAILCHIMP_TRACKING=off`: clicks are then
  not rewritten, GA tagging is empty, and the CLI turns both off again right
  before test/send/schedule (the Mailchimp UI pre-ticks GA in its Settings &
  Tracking dialog and a Save there stores it). Trade-off: Mailchimp's
  per-link and per-person click reports stay empty.
- `--ga-slug` turns on Mailchimp's own GA tagging for one campaign
  (`utm_campaign` = slug, max 50 bytes). With `MAILCHIMP_TRACKING=off`, keep it
  with `--keep-tracking` on test/send/schedule.
- Next day: `report --latest --audience <slug>` (opens, clicks, unsubscribes,
  bounces), `domain-performance` (a provider with a low delivery rate is a
  deliverability problem, not a content one), `unsubscribes` (reasons).
  Open rates are 0..1 in JSON.

## 6. List hygiene and privacy

- `member-add` never downgrades an existing member's status; use `pending`
  (double opt-in) for contacts without recorded consent.
- `member-archive` is reversible. Permanent deletion is deliberately not in
  the CLI (a permanently deleted address can never be re-added) — GDPR
  erasure belongs in the Mailchimp UI.
- Deleting a static segment deletes that tag from every member (`--force`).
- Exports and per-recipient reports contain email addresses: keep them
  local, never commit them, delete them when done.

## 7. Brief template (ask for what's missing)

```
Audience:        <slug>               Account: <default | NAME>
Targeting:       whole audience | --tag … | --group … | --segment …
Goal / CTA:      what should a reader do?
Subject:         "…"   (A/B? variants + winner metric)
Preview text:    "…"
Content:         template HTML path (+ images dir) | existing template id
Measurement:     Mailchimp click tracking | own UTM (MAILCHIMP_TRACKING=off) | --ga-slug
Test recipients: …
Send:            now | schedule at <local time + timezone> | draft only
```

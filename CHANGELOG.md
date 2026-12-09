# Changelog

Formát vychází z [Keep a Changelog](https://keepachangelog.com/), verzování
[SemVer](https://semver.org/). Verze žije v `mchimp/__init__.py`.

## [3.1.0] — 2026-12-09 — víc účtů, volitelný tracking, ověřený obsah 🔒

### Přidáno

- **Víc Mailchimp účtů v jednom `.env`**: `MAILCHIMP_API_KEY_<JMENO>`
  (+ volitelně `MAILCHIMP_SERVER_<JMENO>`), výběr přes `--account JMENO`
  (před i za příkazem) nebo `MAILCHIMP_ACCOUNT`. Každý účet má vlastní cache
  slugů `.audience_cache.<jmeno>.json`.
- **Volitelná politika trackingu `MAILCHIMP_TRACKING=off`** (v `.env`, platí
  pro všechny účty) pro týmy, které měří vlastními UTM: `campaign-create`
  zakládá kampaně s vypnutým měřením prokliků a GA tagy (otevření zůstávají)
  a `test-email` (u draftu), `campaign-send` a `campaign-schedule` to těsně
  před akcí znovu vypnou — dialog Settings & Tracking v UI Mailchimpu GA sám
  předvyplní a klik na Save ho uloží. Změnu ověří read-backem, jinak akci
  odmítnou. `--keep-tracking` vědomý tracking (např. `--ga-slug`) zachová.
  Bez proměnné se chování nemění (výchozí nastavení Mailchimpu).

### Bezpečnost

- **Šablona už nemůže nahrát cizí soubor z disku.** `--images-dir`
  (`template-upload`, `template-update`, `campaign-content-set`) nahrává
  jen soubory s příponou obrázku, které leží uvnitř zadané složky. Odkazy
  s `../`, absolutní cestou, symlinkem ven nebo na dokument (PDF, CSV…)
  přeskočí s varováním. Dřív by HTML od cizího autora mohlo nahrát
  libovolný soubor na veřejné CDN Mailchimpu.
- **`template-update` nahrává obrázky až po `--confirm`.** Dry-run je jen
  vypíše v plánu; dřív je nahrál už při náhledu.

### Opravy

- **`campaign-content-set` už nehlásí falešný úspěch.** Na draftu postaveném
  na šabloně (typicky replika newsletteru) Mailchimp HTML za ~4 s potichu
  vrátil ze šablony a test e-mail odešel se starým tělem. Příkaz takový
  draft teď odmítne s návodem (template-upload → nový `campaign-create
  --template-id`); na HTML draftu posílá `plain_text: ""` (přegenerování
  plain textu) a po 8 s ověří read-backem, že HTML i plain text opravdu
  sedí — jinak skončí chybou.
- **`campaign-update --template-id` skončí chybou** místo tichého PATCH,
  který obsah draftu nikdy nezměnil.
- **Obrázky z `--images-dir`** se nahrávají i z `background="…"` a CSS
  `url(...)` (inline style i `<style>`), nejen z `<img src>`.
- **`--json` = čisté JSON na stdoutu** u všech příkazů: dry-run plán jako
  `{"dry_run": true, "plan": …}`, průběh uploadu obrázků a výpis
  send-checklist chyb na stderr, `campaign-content-get --out --json` a
  prázdné `audiences --json` vrací JSON.

## [3.0.0] — 2026-08-24 — první veřejná verze 🌍

Kompletní příprava na open-source: generalizace na libovolný Mailchimp účet,
rozšíření 35 → 53 příkazů podle aktuální API reference (v3.0.91),
bezpečnostní hardening a testovací suite 43 → 105 testů. Git historie repa
začíná touto verzí nanovo (pre-release historie obsahovala interní data).

### Breaking changes

- **Výchozí odesílatel se bere z audience campaign defaults** (Audience →
  Settings → Campaign defaults v Mailchimpu) místo dosavadních hodnot
  zadrátovaných v kódu. Když audience defaults nemá a nedáš
  `--from-name`/`--reply-to`, `campaign-create` skončí chybou (dřív potichu
  doplnil vestavěný fallback).
- **Slugy audiencí jsou nově generické**: název audience → lowercase bez
  diakritiky a mezer („Můj Newsletter" → `mujnewsletter`), kolize dostávají
  sufix `-2`, `-3`. Cache `.audience_cache.json` má nový formát (v2, nese i
  campaign defaults) — stará cache se automaticky obnoví, ale skripty
  spoléhající na konkrétní slugy si je musí ověřit přes `audiences`.
- **Scheduling nově existuje** (`campaign-schedule`) — změna dosavadní
  politiky „plánování záměrně není". Drží stejnou tvrdou bránu jako
  `campaign-send` (přesný `--confirm-subject`, draft-only, send-checklist).
- `campaign-create --subject` už není povinný na úrovni argparse (kvůli
  `--variate-subject`) — chybějící subject hlásí handler.

### Přidáno

- **Plánování**: `campaign-schedule` (hard-gated; UTC čtvrthodiny, timewarp
  XOR batch delivery), stop verby `campaign-unschedule` a
  `campaign-cancel-send` (Pro-only, srozumitelná hláška na 403).
- **A/B (variate) kampaně**: `campaign-create --variate-subject` (2–8
  variant), `--variate-winner opens|clicks|manual`, `--variate-wait-hours`,
  `--variate-test-size`; brány send/schedule přijímají kteroukoli variantu;
  výsledky přes nový `sub-reports`.
- **Google Analytics tracking**: `--ga-slug` na campaign-create/update
  (`tracking.google_analytics`, validace 50 bajtů); `campaign-get` tracking
  zobrazuje. Globální auto-tracking účtu přes API nastavit nejde (jen UI) —
  zdokumentováno.
- **Segmenty CRUD**: `segment-create` (statický = nový tag, nebo podmínkový
  ze stejných flagů jako cílení kampaní), `segment-update`, `segment-delete`
  (statický vyžaduje `--force` — je to tag!), `segment-members-add/remove`
  (hromadně, s reportem chyb).
- **Per-příjemce reporty**: `link-clickers` (kdo klikl na odkaz; `--url`
  substring nebo `--link-id`), `open-details`, `sent-to`, `email-activity`
  (`--since`, `--email`).
- **Drobné**: `account` (snapshot účtu), `merge-fields`, `folders`
  (campaign/template/file), `search-campaigns`, `tag-search`.

### Bezpečnost

- API klíč se rediguje ze všech chybových výstupů (connection errory,
  ne-JSON odpovědi serveru).
- `setup.sh` nastavuje `.env` práva 600; atomické zápisy cache souboru.
- `--help`/`--version` fungují bez vyplněného `.env`; Ctrl-C končí čistě
  (exit 130) místo tracebacku.
- `hashlib.md5(..., usedforsecurity=False)` — funguje i na FIPS systémech.
- Přidána MIT licence; závislosti pinnuté (`requests>=2.32,<3`,
  `python-dotenv>=1.0,<2`).

### Opraveno

- `member-get` spadl na TypeError, když měl člen `avg_open_rate` a chybějící
  `avg_click_rate`.
- `member-get --activity` bez `--audience` se tiše ignoroval — teď hlásí
  chybu.
- `campaign-update --clear-segment` v konfliktu se segment flagy se validuje
  PŘED API voláními (dřív stihl rozřešit tagy/skupiny).
- Nečíselné `--folder-id` dává čistou chybu místo tracebacku.

### Testy & vývoj

- 43 → **105 offline testů**: nový conftest (fake credentials, network
  kill-switch, `fake_api` route tabulka) zpřístupnil testům celé handlery —
  pokryté jsou brány send/schedule (vč. A/B variant a čtvrthodinové
  validace), request engine (retry, Retry-After, redakce), audience cache
  v2, segmenty i resolvace odkazů v `link-clickers`.
- `scripts/check_docs_consistency.py` rozšířen o nové prefixy příkazů.

## [2.0.0] — 2026-07-19

Kompletní restrukturalizace do produkční podoby + zásadní rozšíření funkcí.

### Architektura
- Jednosouborové CLI (870 řádků) → balíček `mchimp/` (`api.py` engine,
  `segmentation.py`, `formatting.py`, `commands/*` per doména, `cli.py`
  wiring přes `_cmd()`); `mailchimp_cli.py` je tenký entrypoint.
- Request engine: retry s back-off na 429/5xx (respektuje `Retry-After`),
  problem+json chyby vč. per-field detailů, sdílená `paginate()`.
- `run.sh` + `setup.sh`, venv → `.venv`, server prefix se derivuje z API
  klíče.
- Zápisy defaultně **dry-run plán**, provádí až `--confirm` (výjimky:
  template-upload, image-upload, test-email — přímé benigní zápisy).
  campaign-send drží tvrdou bránu `--confirm-subject` + send-checklist.

### Nové cílení kampaní (campaign-create/update)
- `--tag` opakovatelně + **`--not-tag` (negace)** — StaticSegment
  `static_is`/`static_not`.
- **`--group` / `--not-group`** — interest groups (Interests
  `interestcontains`/`interestnotcontains`), zápis `"Skupina"` nebo
  `"Kategorie/Skupina"`.
- `--match all|any` (AND/OR), `--segment` (saved segment podle jména/id).
- Schémata podmínek ověřená proti oficiálním docs; dry-run vypisuje
  rozřešené podmínky, po vytvoření se hlásí recipient_count.

### Nové příkazy
- Targeting data: `tags`, `groups`, `segments`.
- Kampaně: `campaigns` (vč. draftů), `campaign-get`, `campaign-update`,
  `campaign-content-get/set` (HTML bez šablony), `campaign-replicate`,
  `campaign-resend` (create-resend draft), `campaign-delete`.
- Šablony: `templates`, `template-update`, `template-delete`.
- Členové: `member-get` (vč. cross-audience search a activity feedu),
  `member-tag` (add/remove), `member-add` (upsert, double opt-in),
  `member-archive` (vratné; permanent delete záměrně chybí).
- Reporty: `report` (detail vč. top odkazů), `unsubscribes`,
  `domain-performance`, `abuse-reports`; `growth-history` (správně počítaná
  meziměsíční delta z kumulativního `subscribed`).
- Ostatní: `ping`, `files`.

### Vizuální podpis
- ASCII banner („CHIMP" v mailchimpí žluté + verze a tagline) — vypíše se
  jen člověku v terminálu (TTY bez `--json`); pipe, skripty a agentní
  tool-cally dostávají čistý výstup. Respektuje `NO_COLOR`. Přidán
  `--version` flag.

### Dokumentace & kvalita
- README.md (kompletní reference), docs/api-notes.md (chování API vč.
  ověřených segmentačních schémat), bundled skill v `skill/mailchimp/`,
  `scripts/check_docs_consistency.py`.
- Testy 2 → 5 souborů, 43 testů.

## [1.x] — 2025-11 až 2026-07

Jednosouborové CLI: audiences, reports, template-upload, campaign-create
(--tag), test-email, send-checklist, gated campaign-send, members export,
click-details, image-upload.

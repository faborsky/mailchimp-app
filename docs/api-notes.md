# Mailchimp Marketing API — jak se doopravdy chová

Poznámky k API v3.0 ověřené proti oficiální dokumentaci a OpenAPI specifikaci
(v3.0.91, 08/2026) a živému účtu. Tohle je zdroj pravdy pro chování API;
příkazy CLI popisuje README.md.

## Základy

- **Base URL**: `https://{server}.api.mailchimp.com/3.0` — `server` je `usXX`
  prefix z konce API klíče (`...-us21`). CLI ho derivuje automaticky,
  `MAILCHIMP_SERVER` v `.env` má přednost.
- **Auth**: HTTP Basic, username libovolný, heslo = API klíč. API klíč
  nevyprší; OAuth 2 je potřeba jen pro přístup k cizím účtům. **v3.0 je
  aktuální verze** — žádná v4 neexistuje, v2.0 je mrtvá.
- **Chyby**: problem+json — `{type, title, status, detail, instance}`,
  u validací navíc `errors: [{field, message}]`. CLI je vypisuje celé.
- **Rate limits**: max **10 souběžných spojení**; žádný oficiální request/s
  limit, ale 429 se může objevit — CLI retryuje s back-off (2/5/15 s,
  respektuje `Retry-After`). Timeout requestu je 120 s na straně Mailchimpu.
- **Stránkování**: `count` (max **1000**) + `offset`; `total_items` v odpovědi.
  CLI stránkuje automaticky přes `paginate()`.
- **`fields` parametr** výrazně zrychluje velké odpovědi (members export,
  per-příjemce reporty).
- `GET /` (API root) vrací snapshot účtu: plán, celkový počet kontaktů,
  kontaktní údaje (`account` příkaz).

## Kampaně — lifecycle

- Statusy: `save` (draft) → `paused` / `schedule` / `sending` → `sent`.
- `POST /campaigns` vytváří **vždy draft** — samo o sobě nic neposílá.
- `recipient_count` se počítá **asynchronně** — hned po vytvoření může být 0,
  send-checklist už má správné číslo.
- **Poslání**: `POST /campaigns/{id}/actions/send` → 204, okamžité a NEVRATNÉ.
  V CLI hard-gated (`--confirm-subject` + checklist), viz README.
- `PATCH /campaigns/{id}` funguje jen na draftech; settings posílat jako
  merge přes aktuální hodnoty (subject_line/from_name/reply_to jsou de facto
  povinné klíče objektu settings).
- **Obsah**: buď `settings.template_id`, nebo přímo `PUT /campaigns/{id}/content`
  s `{html}`. Content nastavený přes template se při pozdější změně template
  NEaktualizuje sám (kampaň drží kopii).
- **Šablona se aplikuje jen JEDNOU — na kampaň bez obsahu** (ověřeno živě
  2026-11-24, MF účet). Na draftu s obsahem (vč. každé repliky) se
  `PUT /content {"template": {"id"}}` i `PATCH settings.template_id` přijmou,
  `template_id` se změní, ale HTML zůstane staré.
- **`PUT /content {html}` na kampani s `template_id` ≠ 0 se tiše vrátí**:
  odpověď i GET hned po PUT ukážou nové HTML, za ~4 s ho Mailchimp
  přegeneruje ze šablony. Plain text (pokud se přegeneroval) zůstane nový —
  proto „úspěch" vypadá věrohodně a test e-mail přijde se starým HTML.
  Na HTML kampani (`content_type: html`, `template_id` 0) i její replice
  HTML drží. Nová prázdná kampaň hlásí `content_type: "template"` i bez
  šablony — rozhoduje `template_id`.
- **Plain text**: bez `plain_text` v PUT ho Mailchimp na template kampani
  nepřegeneruje; `"plain_text": ""` vynutí přegenerování z nového HTML
  (`null` = 400).
- **Replikace**: `POST /campaigns/{id}/actions/replicate` → nový draft se vším
  (obsah, settings, targeting).
- **Resend** (`/actions/create-resend`): jen ze **sent** kampaně; vytvoří
  draft. `shortcut_type`: `to_non_openers` (default), `to_new_subscribers`,
  `to_non_clickers`, `to_non_purchasers`. Mailchimp vynucuje eligibility
  (kampaň musí být dorozeslaná; non-openers dává smysl po ~24 h od rozeslání).
- **Smazání** (`DELETE /campaigns/{id}`): smazání odeslané kampaně ZNIČÍ
  její reporty — CLI bez `--force` maže jen drafty.
- `GET /search-campaigns?query=` — full-text napříč účtem (subject i obsah).

## Plánování odeslání

- `POST /campaigns/{id}/actions/schedule` s tělem
  `{schedule_time, timewarp?, batch_delivery?}` → 204.
- **`schedule_time` je ISO 8601 v UTC a bere JEN čtvrthodiny**
  (:00/:15/:30/:45) — jiný čas API odmítne. CLI validuje lokálně a vyžaduje
  explicitní timezone (naivní čas je nebezpečně dvojznačný).
- `timewarp` (doručení v lokálním čase příjemce) a `batch_delivery`
  (`{batch_count, batch_delay}` v minutách) se **vzájemně vylučují**; obojí
  jsou placené featury.
- `POST /campaigns/{id}/actions/unschedule` — funguje jen na statusu
  `schedule`, kampaň se vrátí do draftu.
- `POST /campaigns/{id}/actions/cancel-send` — zastaví probíhající rozesílku;
  **jen Mailchimp Pro** (jinak 403). Už doručené e-maily zůstávají doručené.
- U variate kampaní testujících send time a u RSS kampaní se místo
  `schedule` používá `send` — CLI tyhle typy nevytváří.

## A/B testy (variate kampaně)

- `POST /campaigns` s `type: "variate"` +
  `variate_settings: {winner_criteria, wait_time, test_size, subject_lines[],
  send_times[], from_names[], reply_to_addresses[]}`.
- `winner_criteria` (povinné): `opens` | `clicks` | `total_revenue` | `manual`.
- `wait_time` je v **minutách**; `0` = vítěze vybíráš ručně (vynucené u
  `manual`). `test_size` = procento báze v testovací fázi (10–100).
- Variate kampaň **nemá `settings.subject_line`** — subjecty žijí v
  `variate_settings.subject_lines`. (Proto brány send/schedule v CLI matchují
  proti všem variantám.)
- `tracking.opens` nejde u variate vypnout.
- Výsledky per varianta: `GET /reports/{id}/sub-reports` (pole `reports`,
  každý má vlastní `opens`/`clicks`).
- Legacy `type: "absplit"` v enumu pořád je — nepoužívat, `variate` je
  nástupce.

## Segmentace příjemců (`recipients.segment_opts`)

Ověřená schémata podmínek (z oficiálních docs, sekce Segment condition
schemas):

```json
{
  "list_id": "...",
  "segment_opts": {
    "match": "all",            // "all" = AND, "any" = OR
    "conditions": [
      { "condition_type": "StaticSegment",
        "field": "static_segment",
        "op": "static_is",     // nebo "static_not" (negace!)
        "value": 12345 },      // id statického segmentu (číslo)
      { "condition_type": "Interests",
        "field": "interests-<grouping_id>",   // id KATEGORIE skupin
        "op": "interestcontains",  // interestcontainsall | interestnotcontains
        "value": ["<interest_id>"] }  // pole id skupin (stringy)
    ]
  }
}
```

- **Tagy jsou staticky backované segmenty** — tag nemá vlastní API objekt pro
  targeting; cílí se přes `StaticSegment` podmínku s id segmentu, který tag
  nese (`GET /lists/{id}/segments?type=static`, jméno segmentu = jméno tagu).
- **Negace tagu** = `op: "static_not"`.
- **Skupiny (interest groups)**: `field` je `interests-` + **id kategorie**
  (grouping), `value` je pole **id skupin**. `interestcontains` = má aspoň
  jednu, `interestcontainsall` = má všechny, `interestnotcontains` = nemá
  žádnou z nich.
- Místo podmínek lze cílit uložený segment: `segment_opts: {saved_segment_id: N}`
  — nejde kombinovat s ad-hoc podmínkami.
- Mailchimp podporuje i další condition_types (Aim/kampaňová aktivita, Date,
  Language, MemberRating, SignupSource, VIP, IPGeo*, EcommCategory, merge
  fieldy…) — CLI implementuje tagy + skupiny + saved segment; další přidávat
  podle potřeby do `mchimp/segmentation.py`.
- `segment_text` v odpovědi kampaně je lidsky čitelný popis segmentu (hodí se
  do potvrzení před odesláním).

## Segmenty — CRUD

- `POST /lists/{id}/segments` — `name` je jediné povinné pole. S
  `static_segment: [emaily]` vznikne **statický segment = nový TAG**
  (prázdné pole = prázdný tag); s `options: {match, conditions}` vznikne
  uložený (auto-aktualizující se) segment.
- `PATCH /lists/{id}/segments/{sid}` — přejmenování / nové podmínky.
  Statickému segmentu podmínky nastavit nejdou.
- `DELETE /lists/{id}/segments/{sid}` — **POZOR: smazání statického segmentu
  smaže tag všem členům** (CLI proto chce `--force`).
- `POST /lists/{id}/segments/{sid}` s `{members_to_add: [...]}` /
  `{members_to_remove: [...]}` — hromadná úprava členství statického
  segmentu; odpověď nese `total_added`/`total_removed` + `errors`
  (per e-mail důvody). Jen statické segmenty.
- `GET /lists/{id}/tag-search?name=` — prefix-hledání tagů podle jména.

## Členové

- Id člena = **MD5 hash lowercase e-mailu** (`subscriber_hash`).
- `PUT /lists/{id}/members/{hash}` je upsert; `status_if_new` nastaví status
  jen novým (existujícím ho to NEpřepíše — bezpečné pro member-add).
  `status: pending` = double opt-in (pošle potvrzovací mail).
- Tagy člena: `POST /lists/{id}/members/{hash}/tags` s
  `{"tags":[{"name":"X","status":"active"|"inactive"}]}` → 204.
  `inactive` = odebrat. Neexistující tag se při `active` založí.
- `DELETE /lists/{id}/members/{hash}` = **archivace** (vratné, člen se dá
  znovu přidat). Permanentní smazání (`/actions/delete-permanent`) je záměrně
  NEimplementované (`member-delete` neexistuje) — GDPR výmazy dělej v UI;
  permanentně smazaný e-mail se už NIKDY nedá do audience vrátit.
- `GET /search-members?query=` hledá napříč všemi audiencemi (exact +
  full-text).
- Members export: `merge_fields` obsahují podepsaný PREFTOKEN — export ho
  záměrně vynechává, ať neuniká.
- `GET /lists/{id}/merge-fields` — katalog merge fieldů (tag, typ, required);
  KEYe pro `member-add --merge`.

## Reporty

- `GET /reports/{id}` — souhrn (opens/clicks/bounces/unsubs/abuse/forwards).
- `open_rate`/`click_rate` jsou **0..1** (CLI zobrazuje %).
- `click-details` — kliky per URL; každý odkaz má `id` (link_id) pro
  drill-down. Newsletterové odkazy s `utm_content` ⇒ kliky per URL ≈ výkon
  rubrik.
- **Per-příjemce endpointy** (všechno PII):
  `GET /reports/{id}/click-details/{link_id}/members` (kdo klikl na odkaz),
  `/open-details` (kdo otevřel, `opens_count`), `/sent-to` (kdo dostal +
  delivery status), `/email-activity` (+ `/{subscriber_hash}` pro jednoho;
  timeline open/click/bounce, parametr `since`). Na velkých audiencích
  vracejí tisíce řádků — vždy `fields` + stránkování.
- `unsubscribed`, `abuse-reports`, `domain-performance` — read-only pod
  `/reports/{id}/…`; unsubscribes obsahují e-maily (PII, držet lokálně).
- `growth-history`: pole `subscribed` je **kumulativní total** daného měsíce,
  ne měsíční přírůstek (deprecated pole `existing`/`optins`/`imports` vracejí
  0) — meziměsíční deltu počítá CLI.

## Google Analytics tracking

- Per kampaň: `tracking.google_analytics` (string slug, **max 50 bajtů**) na
  POST/PATCH /campaigns — zapne GA tagování odkazů kampaně, slug se
  propisuje do `utm_campaign`. Prázdný string tracking vypne.
- **Globální přepínač účtu „auto-tag všech kampaní" přes API NEEXISTUJE** —
  žádný account-settings endpoint není; nastavuje se jen v UI
  (Integrations → Google Analytics; jeho odpojení předvyplňování v dialogu
  nezastaví, viz níže). Když je globál zapnutý, per-kampaň pole
  ho pro danou kampaň přepíše.
- **UI dialog Settings & Tracking GA sám předvyplní** (ověřeno živě
  2026-12-09, i s ODPOJENOU GA integrací — příčina v UI neznámá, vypnout
  to nejde): draft uložený přes API s
  `google_analytics: ""` ukáže v dialogu zaškrtnuté „Google Analytics link
  tracking" s názvem vygenerovaným v čase otevření dialogu
  (`<titulek>12_9_2026_7_28`). API dál vrací `""` — uloží se to až klikem
  na Save. Click tracking dialog nechá vypnutý. Proto s `MAILCHIMP_TRACKING=off`
  `test-email`, `campaign-send` a `campaign-schedule` tracking těsně před
  akcí znovu vypnou (PATCH + read-back), pokud nedostanou `--keep-tracking`.
- Sousední pole `tracking`: `opens`/`html_clicks`/`text_clicks` (defaultně
  true), `ecomm360`; `goal_tracking`, `salesforce`, `capsule`, `clicktale`
  jsou deprecated.

## Šablony a soubory

- `POST /templates` s `{name, html}`; `PATCH /templates/{id}` přepíše HTML.
  Draft kampaně postavené na šabloně drží vlastní kopii — update šablony je
  neaktualizuje.
- File Manager: `POST /file-manager/files` s base64 `file_data`; vrací
  `full_size_url` (CDN mcusercontent.com). CLI tím nahrazuje relativní
  `src` cesty v HTML šablon.
- Složky: `GET /campaign-folders`, `/template-folders`,
  `/file-manager/folders` — všechny vracejí kolekci `folders`; File Manager
  má počet položek v `file_count`, ostatní v `count`.

## Záměrně vynechané oblasti

| Oblast | Proč |
|--------|------|
| Permanentní mazání členů | Nevratné, GDPR výmazy patří do UI |
| Automations/Customer Journeys | Classic automations je legacy; nové journeys API je jen jediný trigger endpoint (journey se staví v UI) |
| Batch operations (`/batches`) | Async, výsledky jako gzip tar; přidat až bude reálný hromadný use-case |
| List/audience CRUD | `DELETE /lists/{id}` je nejdestruktivnější call celého API; audience se zakládají v UI |
| E-commerce, Landing pages, SMS, Facebook Ads | Mimo use-case CLI |
| Conversations | Oficiálně deprecated (náhrada Inbox API nemá) |
| Audiences BETA (omni-channel) | Explicitně beta, Intuit ji může kdykoli změnit |

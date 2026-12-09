# Mailchimp App

[🇬🇧 English](README.md) · **🇨🇿 Čeština** · [🇪🇸 Español](i18n/README.es.md) · [🇧🇷 Português](i18n/README.pt-BR.md) · [🇩🇪 Deutsch](i18n/README.de.md) · [🇫🇷 Français](i18n/README.fr.md) · [🇨🇳 简体中文](i18n/README.zh-CN.md) · [🇯🇵 日本語](i18n/README.ja.md) · [🇸🇪 Svenska](i18n/README.sv.md) · [🇳🇴 Norsk](i18n/README.nb.md) · [🇩🇰 Dansk](i18n/README.da.md)

Python CLI pro správu Mailchimpu (kampaně, šablony, členové, segmentace, reporty) přes Marketing API v3.0. Pro marketéry a foundery, kteří chtějí newslettery řídit přes AI agenta (Claude Code) nebo vlastními skripty, místo klikání v Mailchimpu.

Autor: [Jindřich Fáborský](https://www.faborsky.cz) · kurz [AI First](https://aifirst.cz)

> 🆕 Aktuální verze **3.1.0**, historie verzí: **[CHANGELOG.md](CHANGELOG.md)**. Chceš vědět o nových verzích? Dej repu **Watch → Custom → Releases**.

> [!TIP]
> **Appka je zdarma a je tvoje.** Naklonuj si ji, používej ji, přestav si ji po svém.
>
> Nevíš, jak ji rozjet? Nebo chceš AI v marketingu používat systematicky: řídit z jednoho místa všechny kanály, automatizovat rutinu, postavit si vlastní znalostní bázi a vibe codovat si nástroje na míru své firmě? To učím v kurzu **[AI First](https://aifirst.cz)**. Tahle appka je v něm vysvětlená i s tím, jak si postavit vlastní.

## 🆕 Co je nového (3.1.0)

- **Víc Mailchimp účtů v jednom `.env`**: `MAILCHIMP_API_KEY_<JMENO>` a přepínání flagem `--account jmeno` (viz [Víc Mailchimp účtů](#víc-mailchimp-účtů)).
- **Volitelný tracking `MAILCHIMP_TRACKING=off`** pro ty, kdo měří vlastními UTM: nové kampaně bez měření prokliků a GA tagů Mailchimpu a pojistka před test e-mailem, odesláním i naplánováním (dialog v UI Mailchimpu GA sám předvyplňuje). Viz [Tracking](#google-analytics-a-tracking).
- **`campaign-content-set` už nehlásí falešný úspěch**: po zápisu ověří read-backem, že HTML opravdu sedí, a draft postavený na šabloně odmítne (Mailchimp by HTML za pár sekund potichu vrátil ze šablony).
- **Obrázky z `--images-dir`** se nahrávají i z `background="…"` a CSS `url(...)`; `--json` dává na stdout vždy čisté JSON.
- **Testy**: 105 → 131.

## Co bylo nové v 3.0.0

První veřejná verze: funguje s libovolným Mailchimp účtem (slugy audiencí z názvů, odesílatel z *campaign defaults*), 35 → 53 příkazů včetně plánování (`campaign-schedule`), A/B testů subjectů, CRUD segmentů a per-příjemce reportů, redakce API klíče a MIT licence.

Kompletní seznam změn: [CHANGELOG.md](CHANGELOG.md).

## Dva způsoby, jak appku používat

**A) Orchestrace přes Claude Code (doporučeno)** — appku řídí AI agent, ty zadáváš úkoly česky. Zkopíruj si tento prompt do Claude Code:

> Naklonuj si repo `https://github.com/faborsky/mailchimp-app.git` do `~/dev/mailchimp-app`, spusť `./setup.sh`, nainstaluj skill podle `skill/INSTALL.md` a proveď mě vyplněním `.env` (potřebuju Mailchimp API klíč — postup je v README v sekci „Získání API klíče"). Pak ověř funkčnost přes `./run.sh ping` a `./run.sh audiences`.

Skill `/mailchimp` pak umí celý newsletter workflow (šablona → draft → test → schválení → odeslání) se zabudovanými bezpečnostními pravidly (drafty-first, dry-run, send/schedule jen po explicitním schválení).

**B) Vlastní automatizace** — CLI má stabilní `--json` výstupy, dry-run default a retry logiku, takže jde bezpečně volat ze skriptů, cronů nebo vlastních agentů:

```bash
./run.sh reports --count 5 --json | jq '.[].open_rate'
./run.sh members --audience newsletter --json > members.json     # PII — drž lokálně
./run.sh campaign-create --audience newsletter --subject "Test"           # dry-run plán
./run.sh campaign-create --audience newsletter --subject "Test" --confirm # zápis
```

## Požadavky

- Python 3.9+
- Mailchimp účet (free tarif stačí na všechno kromě `campaign-cancel-send`)

## Instalace

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh            # vytvoří .venv, nainstaluje závislosti, založí .env
# vyplň MAILCHIMP_API_KEY v .env (viz níže)
./run.sh ping         # test funkčnosti
./run.sh audiences    # první čtení + cache slugů audiencí
```

### Windows

Skripty `setup.sh`/`run.sh` jsou bashové — na Windows použij **Git Bash** (součást [Git for Windows](https://git-scm.com/download/win)) nebo **WSL** a postup výše funguje beze změny. Alternativně čistý PowerShell:

```powershell
git clone https://github.com/faborsky/mailchimp-app.git; cd mailchimp-app
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # vyplň API klíč
python mailchimp_cli.py ping
```

## Získání API klíče krok za krokem

Mailchimp má nejjednodušší autentizaci, jakou u marketingových API potkáš: **jeden API klíč, který nevyprší**. Žádné OAuth, žádné schvalování, žádná obnova tokenů.

1. Přihlas se do [Mailchimpu](https://admin.mailchimp.com) → klikni na **ikonu profilu** (vlevo dole) → **Account & billing**.
2. **Extras → API keys** → **Create A Key** → pojmenuj ho (např. „CLI") a zkopíruj hodnotu — **zobrazí se jen jednou**.
3. Vlož klíč do `.env` jako `MAILCHIMP_API_KEY`. Hotovo — server prefix (`us1`–`us21`… datacentrum tvého účtu) si CLI odvodí automaticky z koncovky klíče (`...-usXX`); `MAILCHIMP_SERVER` vyplňuj jen v netypickém případě, kdy klíč koncovku nemá.
4. Výchozí odesílatel (from name + reply-to) se bere z **Audience → Settings → Campaign defaults** — nastav si je tam jednou a `campaign-create` je pak nebude chtít opakovat.

### Víc Mailchimp účtů

Další účet = další řádek v `.env`: `MAILCHIMP_API_KEY_<JMENO>=…` (např. `MAILCHIMP_API_KEY_MF`). Vybíráš ho flagem `--account mf` (před i za příkazem: `./run.sh --account mf reports`, `./run.sh reports --account mf`) nebo env `MAILCHIMP_ACCOUNT=mf`. Bez flagu jede výchozí `MAILCHIMP_API_KEY`. Každý účet má vlastní cache slugů (`.audience_cache.<jmeno>.json`).

### Tracking (volitelné)

`MAILCHIMP_TRACKING=off` v `.env` (platí pro všechny účty) = kampaně bez měření prokliků a GA tagů Mailchimpu, otevření se měří dál. Hodí se, když měříš vlastními UTM v odkazech. Bez proměnné platí výchozí nastavení Mailchimpu. Detaily v sekci [Google Analytics a tracking](#google-analytics-a-tracking).

> **Bezpečnost:** API klíč patří **výhradně do `.env`** (je v `.gitignore`, setup mu nastaví práva 600). Nikdy ho nedávej do kódu, gitu ani chatu. Klíč má plná práva k účtu — kdyby unikl, v Account & billing → API keys ho okamžitě revokuj.

## Bezpečnostní model

1. **Kampaně vznikají VŽDY jako draft.** Nic se neposílá automaticky.
2. **Zápisy jedou defaultně jako dry-run** — vypíší plán a nic neprovedou. Provádí až `--confirm`. Výjimky (přímý zápis, protože jsou benigní a časté): `template-upload`, `image-upload`, `test-email`.
3. **Odeslání = jediný příkaz `campaign-send`** s tvrdou bránou: musí dostat `--confirm-subject` s PŘESNÝM subjectem kampaně, kampaň musí být draft a musí projít Mailchimp send-checklistem (`--force` přebije jen checklist, nikdy subject).
4. **Plánované odeslání = `campaign-schedule`** — stejná tvrdá brána jako send (přesný subject + draft + checklist) plus kontrola času (UTC, jen čtvrthodiny). Stop verby `campaign-unschedule` a `campaign-cancel-send` odeslání jen zastavují.
5. Exporty členů a per-příjemce reporty obsahují e-maily (PII) — držet lokálně, necommitovat.
6. Destruktivní kroky mají brzdy navíc: `campaign-delete` smaže ne-draft jen s `--force` (přišel bys o reporty), `segment-delete` statického segmentu chce `--force` (statický segment = tag!). Permanentní mazání členů záměrně neexistuje (GDPR výmazy patří do UI).

### Rate limity

Mailchimp povoluje **10 souběžných spojení**; při 429/5xx CLI opakuje s back-offem 2/5/15 s a respektuje `Retry-After`. Server má timeout 120 s na request. Velké čtení (export členů) CLI stránkuje automaticky po 1000 řádcích a ořezává přes `fields`, ať zbytečně nepřenáší data.

## Příkazy (53)

### Setup & účet

| Příkaz | Popis |
|--------|-------|
| `ping` | Health check API + klíče |
| `account` | Snapshot účtu (plán, celkový počet kontaktů) |
| `audiences` | Seznam audiencí se statistikami; obnoví cache slugů |
| `growth-history --audience <slug> [--months N]` | Měsíční růst báze (total + delta) |

### Targeting data (stavební kameny segmentace)

| Příkaz | Popis |
|--------|-------|
| `tags --audience <slug>` | Tagy (statické segmenty) s počty členů a id |
| `tag-search --audience <slug> --name "vip"` | Hledání tagů podle názvu |
| `groups --audience <slug>` | Interest groups (kategorie/skupina) s id a počty |
| `segments --audience <slug>` | Uložené segmenty (bez tagů) |

### Segmenty (CRUD)

| Příkaz | Popis |
|--------|-------|
| `segment-create --audience <slug> --name "X" --static [--email a@b.cz,…]` [write] | Nový STATICKÝ segment (= nový tag), volitelně rovnou s členy |
| `segment-create --audience <slug> --name "X" --tag VIP --not-group "Novinky"` [write] | Nový uložený segment z podmínek (stejné flagy jako cílení kampaní) |
| `segment-update --audience <slug> --segment-id N [--name "Y"] [podmínky]` [write] | Přejmenování / nové podmínky uloženého segmentu |
| `segment-delete --audience <slug> --segment-id N [--force]` [write] | Smazání segmentu — **statický = tag, chce `--force`!** |
| `segment-members-add --audience <slug> --segment-id N --email a@b.cz,…` [write] | Hromadné přidání členů do statického segmentu (tagu) |
| `segment-members-remove --audience <slug> --segment-id N --email a@b.cz,…` [write] | Hromadné odebrání členů ze statického segmentu |

### Kampaně

| Příkaz | Popis |
|--------|-------|
| `campaigns [--status save\|paused\|schedule\|sending\|sent] [--audience <slug>] [--count N]` | Seznam kampaní vč. draftů |
| `campaign-get --campaign-id ID` | Detail kampaně (vč. segment_text, GA trackingu a A/B variant) |
| `campaign-create` [write] | Založí DRAFT (regular či A/B) — viz Cílení a A/B níže |
| `campaign-update` [write] | Změna subjectu/from/reply-to/cílení/GA draftu; `--clear-segment` zruší segment. `--template-id` skončí chybou — Mailchimp šablonu na draftu s obsahem nepřepne (viz níže) |
| `campaign-content-get --campaign-id ID [--out file.html]` | Stáhne HTML kampaně |
| `campaign-content-set --campaign-id ID --file x.html [--images-dir dir]` [write] | Přepíše HTML draftu (plain text se přegeneruje) a ověří to read-backem po 8 s. Draft postavený na šabloně (i jeho replika) odmítne — Mailchimp by HTML za pár sekund potichu vrátil ze šablony |
| `campaign-replicate --campaign-id ID` [write] | Duplikát kampaně jako nový draft |
| `campaign-resend --campaign-id ID [--type to_non_openers\|to_new_subscribers\|to_non_clickers\|to_non_purchasers]` [write] | Vytvoří resend DRAFT ze sent kampaně |
| `campaign-delete --campaign-id ID [--force]` [write] | Smaže draft (sent jen s `--force` — přijdeš o reporty!) |
| `test-email --campaign-id ID --email a@b.cz[,c@d.cz] [--keep-tracking]` | Testovací e-mail (přímý zápis); s `MAILCHIMP_TRACKING=off` u draftu předtím vypne GA a měření prokliků |
| `send-checklist --campaign-id ID` | Send-readiness checklist (read-only) |
| `search-campaigns --query "text"` | Full-textové hledání kampaní |
| `campaign-send --campaign-id ID --confirm-subject "<přesný subject>" [--force] [--keep-tracking]` | **ODEŠLE kampaň** — tvrdá brána; s `MAILCHIMP_TRACKING=off` předtím vypne GA a měření prokliků (`--keep-tracking` je nechá) |

### Plánování odeslání

| Příkaz | Popis |
|--------|-------|
| `campaign-schedule --campaign-id ID --schedule-time 2026-09-01T18:00:00+02:00 --confirm-subject "…" [--timewarp \| --batch-count N --batch-delay MIN] [--force] [--keep-tracking]` | **NAPLÁNUJE odeslání** — stejná tvrdá brána jako send; čas s timezone, jen čtvrthodiny (:00/:15/:30/:45 UTC) |
| `campaign-unschedule --campaign-id ID` [write] | Zruší naplánované odeslání → kampaň zpět na draft |
| `campaign-cancel-send --campaign-id ID` [write] | Zastaví probíhající rozesílku (jen Mailchimp Pro) |

#### Nový obsah pro existující draft

`campaign-content-set` funguje jen na HTML draftu (`template_id` 0 — nový
prázdný draft nebo draft, kterému už HTML nastavil content-set, i jejich
repliky). Na draftu postaveném na šabloně Mailchimp PUT přijme, ~1 s vrací
nové HTML a pak ho přegeneruje ze šablony; znovu-přiřazení šablony
(`PUT {template}` i `PATCH settings.template_id`) na draftu s obsahem nedělá
nic. Postup pro nové tělo newsletteru ze šablony:

```bash
./run.sh template-upload --file new.html --name "Newsletter 2026-12" --images-dir ./images --json
./run.sh campaign-create --audience <slug> --template-id <nové id> --subject "…" [cílení] --confirm
```

`--json` dává na stdout vždy čisté JSON (i dry-run plán: `{"dry_run": true, "plan": …}`);
průběhové hlášky (upload obrázků) jdou na stderr.

#### Cílení kampaně (campaign-create / campaign-update / segment-create)

```bash
# Jen členové s tagem:
./run.sh campaign-create --audience newsletter --subject "…" --tag Zakaznik --confirm

# Členové s tagem A, kteří NEmají tag B (negace):
… --tag Zakaznik --not-tag odhlaseni-akci

# Skupina (interest group), s kategorií při nejednoznačnosti:
… --group "Týdenní novinky"
… --group "Co vám má chodit/Novinky z produktu"

# Kombinace, OR místo AND:
… --tag A --tag B --match any

# Uložený segment (nelze kombinovat s --tag/--group):
… --segment "Aktivní čtenáři"    # nebo --segment 12345
```

Flagy `--tag/--not-tag/--group/--not-group` jsou opakovatelné; `--match all` (default) = AND, `--match any` = OR. Dry-run plán vypíše rozřešené podmínky — zkontroluj před `--confirm`. Po vytvoření CLI vypíše `recipient_count` (chvíli se dopočítává; jistotu dá `send-checklist`).

#### A/B test subjectu (variate kampaň)

```bash
# 2-8 variant subjectu; default: 50% báze dostane test, vítěze vybereš ručně
./run.sh campaign-create --audience newsletter \
  --variate-subject "Novinky ze světa AI" \
  --variate-subject "5 věcí, které vám tento týden utekly" --confirm

# Automatický vítěz podle openů po 4 hodinách, test na 30 % báze:
… --variate-winner opens --variate-wait-hours 4 --variate-test-size 30

# Výsledky variant po odeslání:
./run.sh sub-reports --campaign-id abc123
```

`campaign-send`/`campaign-schedule` u A/B kampaně přijmou v `--confirm-subject` kteroukoli z variant.

#### Google Analytics a tracking

```bash
# Per kampaň — slug se objeví v utm_campaign:
./run.sh campaign-create … --ga-slug "zarijovy-newsletter"
./run.sh campaign-update --campaign-id ID --ga-slug ""      # vypne GA tracking
```

Globální „auto-tag všech kampaní" je jen v UI účtu (Integrations → Google Analytics) — API ho neumí nastavit; `--ga-slug` řídí tracking per kampaň.

**`MAILCHIMP_TRACKING=off`** (v `.env`): `campaign-create` zakládá kampaně s vypnutým měřením prokliků (`html_clicks`/`text_clicks`) a prázdným GA tagem, otevření zůstávají. Dialog Settings & Tracking v UI Mailchimpu ale GA u každé kampaně sám předvyplní (i s odpojenou GA integrací) a klik na Save ho uloží. Proto `test-email` (u draftu), `campaign-send` a `campaign-schedule` tracking těsně před akcí znovu vypnou a ověří read-backem; když se to nepovede, akci odmítnou. Vědomě nastavený tracking (`--ga-slug`) zachová `--keep-tracking`.

### Šablony

| Příkaz | Popis |
|--------|-------|
| `templates [--count N]` | Seznam user šablon |
| `template-upload --file x.html --name "X" [--images-dir dir] [--folder-id ID]` | Nová šablona (přímý zápis); s `--images-dir` nahraje obrázky a přepíše relativní cesty v `src=`, `background=` i CSS `url(...)`. Nahrávají se jen obrázky uvnitř `--images-dir`, ostatní odkazy přeskočí s varováním |
| `template-update --template-id ID [--file x.html] [--name "X"]` [write] | Přepíše HTML/jméno šablony (drafty postavené na šabloně se samy neaktualizují) |
| `template-delete --template-id ID` [write] | Smaže šablonu |

### Členové

| Příkaz | Popis |
|--------|-------|
| `members --audience <slug> [--tag X]` | Export členů s opt-in datem + tagy (read-only, PII) |
| `member-get --email a@b.cz [--audience <slug>] [--activity]` | Detail člena; bez `--audience` hledá napříč audiencemi |
| `member-tag --audience <slug> --email a@b.cz[,…] --tag X [--tag Y] [--remove]` [write] | Přidá/odebere tag(y) členům |
| `member-add --audience <slug> --email a@b.cz --status subscribed\|pending [--merge FNAME=Jana] [--tag X]` [write] | Upsert člena (`pending` = double opt-in; existujícím status nepřepisuje) |
| `member-archive --audience <slug> --email a@b.cz` [write] | Archivuje člena (vratné; permanentní mazání záměrně není) |
| `merge-fields --audience <slug>` | Merge fieldy audience (KEYe pro `member-add --merge`) |

### Reporty

| Příkaz | Popis |
|--------|-------|
| `reports [--count N] [--audience <slug>]` | Poslední sent kampaně s klíčovými metrikami |
| `report --campaign-id ID` \| `report --latest --audience <slug>` | Kompletní report jedné kampaně vč. top odkazů |
| `click-details --campaign-id ID` \| `--latest --audience <slug>` | Kliky per URL (výkon rubrik přes utm_content) |
| `sub-reports --campaign-id ID` | Výsledky A/B variant (open/click rate per varianta) |
| `unsubscribes --campaign-id ID` \| `--latest --audience <slug>` | Kdo se odhlásil + důvod (PII) |
| `domain-performance --campaign-id ID` \| `--latest --audience <slug>` | Doručitelnost per doména (gmail.com, seznam.cz…) |
| `abuse-reports --campaign-id ID` \| `--latest --audience <slug>` | Spam stížnosti (PII) |

### Per-příjemce reporty (PII — držet lokálně)

| Příkaz | Popis |
|--------|-------|
| `link-clickers --campaign-id ID --url "clanek-a"` (nebo `--link-id`) | **KDO klikl** na konkrétní odkaz — ideální pro následné tagování |
| `open-details --campaign-id ID` | Kdo otevřel + kolikrát |
| `sent-to --campaign-id ID` | Kdo kampaň dostal + stav doručení |
| `email-activity --campaign-id ID [--since ISO] [--email a@b.cz]` | Časová osa událostí (open/click/bounce) per příjemce |

### File Manager

| Příkaz | Popis |
|--------|-------|
| `image-upload --file x.png [--folder-id ID]` | Nahraje obrázek, vrátí CDN URL (přímý zápis) |
| `files [--count N]` | Seznam souborů ve File Manageru |
| `folders [--type campaign\|template\|file]` | Složky s id (pro `--folder-id` flagy) |

## Typický workflow: newsletter

```bash
# 1. Nahraj šablonu (obrázky se nahrají a přepíšou automaticky)
./run.sh template-upload --file newsletter.html --name "Newsletter 2026-09" --images-dir ./images --json

# 2. Založ draft cílený na skupinu (dry-run → zkontroluj → --confirm)
./run.sh campaign-create --audience newsletter --subject "…" --preview-text "…" \
  --template-id 12345 --group "Týdenní novinky" --ga-slug "newsletter-2026-09"
./run.sh campaign-create … --confirm --json

# 3. Testovací e-mail + checklist
./run.sh test-email --campaign-id abc123 --email test@example.com
./run.sh send-checklist --campaign-id abc123

# 4. Odeslání hned (jen po explicitním schválení!) …
./run.sh campaign-send --campaign-id abc123 --confirm-subject "…přesný subject…"
#    … nebo naplánované na úterý 18:00 českého času:
./run.sh campaign-schedule --campaign-id abc123 --schedule-time 2026-09-01T18:00:00+02:00 \
  --confirm-subject "…přesný subject…"

# 5. Druhý den: výkon + kdo klikl na hlavní článek
./run.sh report --latest --audience newsletter
./run.sh link-clickers --latest --audience newsletter --url "hlavni-clanek"
```

## Skill pro Claude Code (/mailchimp)

V `skill/mailchimp/` je operátorský skill s newsletter workflow, playbookem kampaní a bezpečnostními pravidly (drafty-first, dry-run, send i schedule jen po explicitním schválení v konverzaci). Instalace: [skill/INSTALL.md](skill/INSTALL.md).

## Testy

```bash
pip install -r requirements-dev.txt
python -m pytest tests/
```

Suite (131 testů) pokrývá bezpečnostní mechanismy (redakce API klíče, tvrdé brány send/schedule vč. A/B variant, dry-run gate, retry politiku, PII shaping členů) — běží kompletně offline, bez credentials.

## Dokumentace

- [CHANGELOG.md](CHANGELOG.md): historie verzí (sleduj přes Watch → Custom → Releases)
- [docs/api-notes.md](docs/api-notes.md): reálné chování Marketing API vč. živě ověřených quirků (segmentační schémata, limity, šablony)
- [skill/mailchimp/mailchimp-campaign-playbook.md](skill/mailchimp/mailchimp-campaign-playbook.md): playbook kampaní pro AI agenta (cílení, test, odeslání, měření)
- [CLAUDE.md](CLAUDE.md): orientace pro AI agenty (struktura kódu, safety, release checklist)

## Chyby a náměty

Když něco nefunguje nebo chybí, založ **GitHub Issue**. Pull requesty vítám, repo je primárně výukové. Drž se stylu okolního kódu a přilož test.

## Licence

[MIT](LICENSE) © 2026 Jindřich Fáborský

## Autor

[Jindřich Fáborský](https://www.faborsky.cz), marketér a lektor. Vibe coding a AI v marketingu učím v kurzu [AI First](https://aifirst.cz).

Další appky pro foundery a marketéry najdeš na **[faborsky.cz/appky](https://www.faborsky.cz/appky)**.

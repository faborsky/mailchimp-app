# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · **🇳🇴 Norsk** · [🇩🇰 Dansk](README.da.md)

Et Python-CLI for å styre Mailchimp (kampanjer, maler, kontakter, segmentering, rapporter) via Marketing API v3.0. For markedsførere og gründere som vil drive nyhetsbrevene sine via en AI-agent (Claude Code) eller egne skript i stedet for å klikke seg rundt i Mailchimp.

Mailchimp-grensesnittet er tregt for repeterende arbeid, og det rå API-et krever kode. Dette CLI-et gir en AI-agent eller skriptene dine trygg tilgang til kontoen: kampanjer opprettes alltid som utkast, hver skriving er først en prøvekjøring (dry-run), og bare en låst kommando som krever den nøyaktige emnelinjen kan sende eller planlegge, så ingenting når abonnentene ved en feil.

Forfatter: [Jindřich Fáborský](https://www.faborsky.com)

## Hva det gjør

- 53 kommandoer for kampanjer, maler, kontakter, segmentering og rapporter, inkludert A/B-testing av emnelinjer og rapporter per mottaker.
- Trygt som standard: kampanjer opprettes alltid som utkast, uten `--confirm` er hver skriving bare en dry-run, og utsending eller planlegging skjer kun via låste kommandoer som krever den nøyaktige emnelinjen.
- Segmentering på tagger og interessegrupper, også med ekskludering, og flere Mailchimp-kontoer i samme `.env`.
- Med skillen `/mailchimp` for Claude Code og stabil `--json`-utdata for egne skript.

## Hurtigstart

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

Den fullstendige dokumentasjonen (API-nøkkel trinn for trinn, alle kommandoer, sikkerhetsregler) er på engelsk: **[README.md](../README.md)**.

## Lisens

MIT · [LICENSE](../LICENSE)

## Forfatter

[Jindřich Fáborský](https://www.faborsky.com), markedsfører og underviser fra Brno i Tsjekkia. Jeg lærer markedsførere å bygge egne verktøy med AI.

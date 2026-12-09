# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · **🇸🇪 Svenska** · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

Ett Python-CLI för att hantera Mailchimp (kampanjer, mallar, kontakter, segmentering, rapporter) via Marketing API v3.0. För marknadsförare och grundare som vill sköta sina nyhetsbrev via en AI-agent (Claude Code) eller egna skript i stället för att klicka runt i Mailchimp.

Mailchimps gränssnitt är långsamt för återkommande arbete, och det råa API:et kräver kod. Det här CLI:t ger en AI-agent eller dina skript säker åtkomst till kontot: kampanjer skapas alltid som utkast, varje skrivning är först en provkörning (dry-run), och bara ett låst kommando som kräver den exakta ämnesraden kan skicka eller schemalägga, så inget når prenumeranterna av misstag.

Författare: [Jindřich Fáborský](https://www.faborsky.com)

## Vad det gör

- 53 kommandon för kampanjer, mallar, kontakter, segmentering och rapporter, inklusive A/B-tester av ämnesrader och rapporter per mottagare.
- Säkert som standard: kampanjer skapas alltid som utkast, utan `--confirm` är varje skrivning bara en dry-run, och utskick eller schemaläggning går bara via låsta kommandon som kräver den exakta ämnesraden.
- Segmentering på taggar och intressegrupper, även med uteslutning, och flera Mailchimp-konton i samma `.env`.
- Med skillen `/mailchimp` för Claude Code och stabil `--json`-utdata för dina egna skript.

## Snabbstart

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

Den fullständiga dokumentationen (API-nyckel steg för steg, alla kommandon, säkerhetsregler) finns på engelska: **[README.md](../README.md)**.

## Licens

MIT · [LICENSE](../LICENSE)

## Författare

[Jindřich Fáborský](https://www.faborsky.com), marknadsförare och utbildare från Brno i Tjeckien. Jag lär marknadsförare att bygga egna verktyg med AI.

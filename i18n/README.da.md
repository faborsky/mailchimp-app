# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · **🇩🇰 Dansk**

Et Python-CLI til at styre Mailchimp (kampagner, skabeloner, kontakter, segmentering, rapporter) via Marketing API v3.0. Til marketingfolk og iværksættere, der vil køre deres nyhedsbreve via en AI-agent (Claude Code) eller egne scripts i stedet for at klikke rundt i Mailchimp.

Mailchimps brugerflade er langsom til gentaget arbejde, og det rå API kræver kode. Dette CLI giver en AI-agent eller dine scripts sikker adgang til kontoen: kampagner oprettes altid som kladde, hver skrivning er først en prøvekørsel (dry-run), og kun en låst kommando, der kræver den nøjagtige emnelinje, kan sende eller planlægge, så intet når abonnenterne ved en fejl.

Forfatter: [Jindřich Fáborský](https://www.faborsky.com)

## Hvad det gør

- 53 kommandoer til kampagner, skabeloner, kontakter, segmentering og rapporter, inklusive A/B-test af emnelinjer og rapporter pr. modtager.
- Sikkert som standard: kampagner oprettes altid som kladde, uden `--confirm` er hver skrivning kun en dry-run, og udsendelse eller planlægning sker kun via låste kommandoer, der kræver den nøjagtige emnelinje.
- Segmentering på tags og interessegrupper, også med udelukkelse, og flere Mailchimp-konti i samme `.env`.
- Med skillen `/mailchimp` til Claude Code og stabilt `--json`-output til dine egne scripts.

## Hurtig start

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

Den fulde dokumentation (API-nøgle trin for trin, alle kommandoer, sikkerhedsregler) er på engelsk: **[README.md](../README.md)**.

## Licens

MIT · [LICENSE](../LICENSE)

## Forfatter

[Jindřich Fáborský](https://www.faborsky.com), marketingmand og underviser fra Brno i Tjekkiet. Jeg lærer marketingfolk at bygge deres egne værktøjer med AI.

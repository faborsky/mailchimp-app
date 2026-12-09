# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · **🇩🇪 Deutsch** · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

Python-CLI zur Verwaltung von Mailchimp (Kampagnen, Vorlagen, Kontakte, Segmentierung, Berichte) über die Marketing API v3.0. Für Marketer und Gründer, die ihre Newsletter über einen KI-Agenten (Claude Code) oder eigene Skripte steuern wollen, statt sich durch Mailchimp zu klicken.

Die Mailchimp-Oberfläche ist für wiederkehrende Arbeit zu langsam, und die rohe API verlangt Programmierung. Dieses CLI gibt einem KI-Agenten oder deinen Skripten sicheren Zugriff auf das Konto: Kampagnen entstehen immer als Entwurf, jeder Schreibvorgang ist zunächst ein Probelauf (Dry-Run), und versenden oder planen kann nur ein abgesicherter Befehl, der die exakte Betreffzeile verlangt. So landet nichts versehentlich bei den Abonnenten.

Autor: [Jindřich Fáborský](https://www.faborsky.com)

## Was es kann

- 53 Befehle für Kampagnen, Vorlagen, Kontakte, Segmentierung und Berichte, inkl. A/B-Tests von Betreffzeilen und Berichten pro Empfänger.
- Standardmäßig sicher: Kampagnen entstehen immer als Entwurf, ohne `--confirm` ist jeder Schreibvorgang nur ein Dry-Run, und Versand oder Planung laufen ausschließlich über abgesicherte Befehle, die die exakte Betreffzeile verlangen.
- Segmentierung nach Tags und Interessengruppen, auch mit Ausschluss, und mehrere Mailchimp-Konten in einer `.env`.
- Mit dem Skill `/mailchimp` für Claude Code und stabiler `--json`-Ausgabe für eigene Skripte.

## Schnellstart

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

Die vollständige Dokumentation (API-Key Schritt für Schritt, alle Befehle, Sicherheitsregeln) gibt es auf Englisch: **[README.md](../README.md)**.

## Lizenz

MIT · [LICENSE](../LICENSE)

## Autor

[Jindřich Fáborský](https://www.faborsky.com), Marketer und Dozent aus Brno, Tschechien. Ich bringe Marketern bei, mit KI eigene Tools zu bauen.

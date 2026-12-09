# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · **🇪🇸 Español** · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

CLI en Python para gestionar Mailchimp (campañas, plantillas, contactos, segmentación e informes) a través de la Marketing API v3.0. Para marketers y founders que quieren llevar sus newsletters con un agente de IA (Claude Code) o con sus propios scripts, en lugar de hacer clic por Mailchimp.

La interfaz de Mailchimp es lenta para el trabajo repetitivo y la API pura exige escribir código. Este CLI da a un agente de IA o a tus scripts un acceso seguro a la cuenta: las campañas se crean siempre como borrador, cada escritura es primero una simulación (dry-run) y solo un comando con candado, que exige el asunto exacto, puede enviar o programar, así que nada llega a los suscriptores por error.

Autor: [Jindřich Fáborský](https://www.faborsky.com)

## Qué hace

- 53 comandos para campañas, plantillas, contactos, segmentación e informes, incluidos tests A/B de asunto e informes por destinatario.
- Seguro por defecto: las campañas nacen como borrador, sin `--confirm` cada escritura es solo un dry-run, y enviar o programar solo es posible con comandos protegidos que exigen el asunto exacto.
- Segmentación por etiquetas y grupos de intereses, también en negativo, y varias cuentas de Mailchimp en un mismo `.env`.
- Incluye el skill `/mailchimp` para Claude Code y una salida `--json` estable para tus propios scripts.

## Inicio rápido

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

La documentación completa (cómo obtener la API key paso a paso, todos los comandos, reglas de seguridad) está en inglés: **[README.md](../README.md)**.

## Licencia

MIT · [LICENSE](../LICENSE)

## Autor

[Jindřich Fáborský](https://www.faborsky.com), marketer y formador de Brno, República Checa. Enseño a los marketers a crear sus propias herramientas con IA.

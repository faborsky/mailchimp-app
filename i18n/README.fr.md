# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · **🇫🇷 Français** · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

CLI en Python pour gérer Mailchimp (campagnes, modèles, contacts, segmentation, rapports) via la Marketing API v3.0. Pour les marketeurs et fondateurs qui veulent piloter leurs newsletters avec un agent IA (Claude Code) ou leurs propres scripts, au lieu de cliquer dans Mailchimp.

L'interface de Mailchimp est lente pour le travail répétitif, et l'API brute demande de coder. Ce CLI donne à un agent IA ou à tes scripts un accès sûr au compte : les campagnes sont toujours créées en brouillon, chaque écriture est d'abord une simulation (dry-run), et seule une commande verrouillée, qui exige l'objet exact, peut envoyer ou programmer, donc rien ne part vers les abonnés par erreur.

Auteur: [Jindřich Fáborský](https://www.faborsky.com)

## Ce qu'il fait

- 53 commandes pour les campagnes, modèles, contacts, la segmentation et les rapports, y compris les tests A/B d'objet et les rapports par destinataire.
- Sûr par défaut : les campagnes naissent en brouillon, sans `--confirm` chaque écriture n'est qu'un dry-run, et l'envoi ou la programmation passent uniquement par des commandes verrouillées qui exigent l'objet exact.
- Segmentation par tags et groupes d'intérêts, y compris par exclusion, et plusieurs comptes Mailchimp dans un même `.env`.
- Fourni avec le skill `/mailchimp` pour Claude Code et une sortie `--json` stable pour tes propres scripts.

## Démarrage rapide

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

La documentation complète (obtenir la clé API pas à pas, toutes les commandes, règles de sécurité) est en anglais : **[README.md](../README.md)**.

## Licence

MIT · [LICENSE](../LICENSE)

## Auteur

[Jindřich Fáborský](https://www.faborsky.com), marketeur et formateur à Brno, en République tchèque. J'apprends aux marketeurs à créer leurs propres outils avec l'IA.

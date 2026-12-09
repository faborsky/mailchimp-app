# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · **🇧🇷 Português** · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

CLI em Python para gerenciar o Mailchimp (campanhas, templates, contatos, segmentação e relatórios) pela Marketing API v3.0. Para profissionais de marketing e founders que querem tocar as newsletters com um agente de IA (Claude Code) ou com seus próprios scripts, em vez de ficar clicando no Mailchimp.

A interface do Mailchimp é lenta para trabalho repetitivo e a API pura exige programação. Este CLI dá a um agente de IA ou aos seus scripts um acesso seguro à conta: as campanhas sempre nascem como rascunho, toda escrita é primeiro uma simulação (dry-run) e só um comando travado, que exige o assunto exato, consegue enviar ou agendar, então nada chega aos assinantes por engano.

Autor: [Jindřich Fáborský](https://www.faborsky.com)

## O que ele faz

- 53 comandos para campanhas, templates, contatos, segmentação e relatórios, incluindo testes A/B de assunto e relatórios por destinatário.
- Seguro por padrão: campanhas são sempre criadas como rascunho, sem `--confirm` toda escrita é só um dry-run, e enviar ou agendar só é possível com comandos protegidos que exigem o assunto exato.
- Segmentação por tags e grupos de interesse, inclusive por exclusão, e várias contas do Mailchimp no mesmo `.env`.
- Vem com o skill `/mailchimp` para o Claude Code e uma saída `--json` estável para os seus scripts.

## Início rápido

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

A documentação completa (como obter a API key passo a passo, todos os comandos, regras de segurança) está em inglês: **[README.md](../README.md)**.

## Licença

MIT · [LICENSE](../LICENSE)

## Autor

[Jindřich Fáborský](https://www.faborsky.com), profissional de marketing e educador de Brno, República Tcheca. Ensino profissionais de marketing a criar suas próprias ferramentas com IA.

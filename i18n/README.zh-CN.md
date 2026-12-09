# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · **🇨🇳 简体中文** · [🇯🇵 日本語](README.ja.md) · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

一个用 Python 写的命令行工具，通过 Marketing API v3.0 管理 Mailchimp（邮件活动、模板、联系人、细分和报告）。适合想用 AI 代理（Claude Code）或自己的脚本来运营邮件通讯、而不是在 Mailchimp 里一个个点的营销人员和创业者。

Mailchimp 界面做重复工作太慢，直接调用 API 又得写代码。这个 CLI 让 AI 代理或你的脚本安全地操作账户：邮件活动一律先建成草稿，每次写入默认先做模拟（dry-run），只有要求输入完整邮件主题的受保护命令才能发送或定时发送，不会误发给订阅者。

作者：[Jindřich Fáborský](https://www.faborsky.com)

## 功能

- 53 个命令，覆盖邮件活动、模板、联系人、细分和报告，包括邮件主题 A/B 测试和按收件人的报告。
- 默认安全：邮件活动一律建成草稿，不加 `--confirm` 的写入只做 dry-run，发送和定时发送只能通过要求完整邮件主题的受保护命令。
- 按标签和兴趣组细分（也支持排除），一个 `.env` 里可配置多个 Mailchimp 账户。
- 自带 Claude Code 的 `/mailchimp` 技能，并提供稳定的 `--json` 输出，方便接入你自己的脚本。

## 快速开始

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

完整文档（逐步获取 API key、全部命令、安全规则）为英文：**[README.md](../README.md)**。

## 许可证

MIT · [LICENSE](../LICENSE)

## 作者

[Jindřich Fáborský](https://www.faborsky.com)，来自捷克布尔诺的营销人和讲师，教营销人员用 AI 自己做工具。

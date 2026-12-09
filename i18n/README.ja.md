# Mailchimp App

[🇬🇧 English](../README.md) · [🇨🇿 Čeština](../README.cs.md) · [🇪🇸 Español](README.es.md) · [🇧🇷 Português](README.pt-BR.md) · [🇩🇪 Deutsch](README.de.md) · [🇫🇷 Français](README.fr.md) · [🇨🇳 简体中文](README.zh-CN.md) · **🇯🇵 日本語** · [🇸🇪 Svenska](README.sv.md) · [🇳🇴 Norsk](README.nb.md) · [🇩🇰 Dansk](README.da.md)

Marketing API v3.0 経由で Mailchimp（キャンペーン、テンプレート、メンバー、セグメント、レポート）を管理する Python 製 CLI です。Mailchimp の画面でクリックを繰り返す代わりに、AI エージェント（Claude Code）や自作スクリプトでニュースレターを運用したいマーケターや創業者向け。

Mailchimp の画面は繰り返し作業には遅く、API を直接使うにはコードが必要です。この CLI は AI エージェントやスクリプトに安全なアカウント操作を提供します。キャンペーンは常に下書きとして作成され、書き込みはまずドライランで検証され、送信や予約配信は件名の完全一致を求める保護付きコマンドでしか行えないので、誤って購読者に届くことはありません。

作者：[Jindřich Fáborský](https://www.faborsky.com)

## できること

- キャンペーン、テンプレート、メンバー、セグメント、レポートをカバーする 53 のコマンド（件名の A/B テストと受信者別レポートを含む）。
- デフォルトで安全：キャンペーンは常に下書き、`--confirm` なしの書き込みはドライランのみ、送信と予約配信は件名の完全一致を求める保護付きコマンドだけ。
- タグや興味グループによるセグメント（除外条件も可）、1 つの `.env` で複数の Mailchimp アカウントに対応。
- Claude Code 用の `/mailchimp` スキルと、自作スクリプト向けの安定した `--json` 出力付き。

## クイックスタート

```bash
git clone https://github.com/faborsky/mailchimp-app.git
cd mailchimp-app
./setup.sh          # creates .venv, installs dependencies, creates .env
# fill in MAILCHIMP_API_KEY in .env (see the full English docs)
./run.sh ping       # smoke test
```

完全なドキュメント（API キー取得の手順、全コマンド、安全ルール）は英語です：**[README.md](../README.md)**

## ライセンス

MIT · [LICENSE](../LICENSE)

## 作者

[Jindřich Fáborský](https://www.faborsky.com)、チェコ・ブルノ在住のマーケター・講師。マーケターが AI で自分のツールを作れるよう教えています。

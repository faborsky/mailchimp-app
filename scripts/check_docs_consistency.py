#!/usr/bin/env python3
"""Mechanická kontrola konzistence CLI ↔ dokumentace ↔ bundled skill.

Spouštět před každým releasem (a klidně v CI):

    python scripts/check_docs_consistency.py

Kontroluje:
  1. každý příkaz z mchimp/cli.py (_cmd wiring) je zmíněný v README.md
     (anglické, kanonické) i README.cs.md (plná česká verze)
  2. počet příkazů deklarovaný v CLAUDE.md ("## Commands (N, ...)") sedí
  3. verze v mchimp/__init__.py je v README.md, README.cs.md i CHANGELOG.md
  4. žádný dokument/skill nezmiňuje neexistující příkaz (fantom po přejmenování)

Parser/dispatch parita je zaručená konstrukcí (_cmd() = parser + handler v
jednom volání), takže se zvlášť nekontroluje.

Exit 0 = vše OK; exit 1 = aspoň jeden nález (vypsané na stderr).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Kebab tokeny záměrně zmiňované jako NEexistující příkazy (docs vysvětlují,
# že takový příkaz není) — nejsou to fantomy.
ALLOWED_NON_COMMANDS = {
    "member-delete",       # permanent delete je záměrně vynechaný (GDPR → UI)
    "delete-permanent",    # název API akce, ne příkazu
    "cancel-send",         # název API akce (příkaz je campaign-cancel-send)
    "create-resend",       # název API akce (příkaz je campaign-resend)
}

# Fantomy hledáme jen u tokenů s těmito prefixy (jinak by pravidlo chytalo
# běžná slovní spojení).
COMMAND_PREFIXES = (
    "campaign-", "template-", "member-", "click-", "send-", "test-",
    "domain-", "abuse-", "growth-", "image-", "segment-", "link-",
    "open-", "sent-", "email-", "merge-", "tag-", "search-", "sub-",
)

FULL_READMES = ["README.md", "README.cs.md"]

DOC_FILES = [
    *FULL_READMES,
    "CLAUDE.md",
    "docs/api-notes.md",
    "skill/INSTALL.md",
    *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "skill" / "mailchimp").glob("*.md")),
]


def main() -> int:
    errors: list[str] = []

    cli_src = (ROOT / "mchimp" / "cli.py").read_text()
    commands = set(re.findall(r'_cmd\(sub,\s*"([a-z][a-z0-9-]*)"', cli_src))
    if not commands:
        errors.append("mchimp/cli.py: nenašel jsem žádné _cmd() registrace — změnil se wiring?")

    # 1. každý příkaz zdokumentovaný v obou plných README
    readmes = {rel: (ROOT / rel).read_text() for rel in FULL_READMES if (ROOT / rel).exists()}
    for rel, text in readmes.items():
        undocumented = sorted(c for c in commands if f"`{c}`" not in text and f"`{c} " not in text)
        if undocumented:
            errors.append(f"{rel}: nezdokumentované příkazy: {undocumented}")

    # 2. počet příkazů v CLAUDE.md
    claude = (ROOT / "CLAUDE.md").read_text()
    m = re.search(r"## Commands \((\d+)", claude)
    if not m:
        errors.append('CLAUDE.md: chybí nadpis "## Commands (N, ...)"')
    elif int(m.group(1)) != len(commands):
        errors.append(f"CLAUDE.md: deklaruje {m.group(1)} příkazů, cli.py jich má {len(commands)}")

    # 3. konzistence verze
    version = re.search(r'__version__ = "([^"]+)"',
                        (ROOT / "mchimp" / "__init__.py").read_text()).group(1)
    for rel, text in readmes.items():
        if version not in text:
            errors.append(f"{rel}: nezmiňuje aktuální verzi {version}")
    if version not in (ROOT / "CHANGELOG.md").read_text():
        errors.append(f"CHANGELOG.md: nemá záznam pro verzi {version}")

    # 4. fantomové příkazy v docs/skillu
    for rel in DOC_FILES:
        path = ROOT / rel
        if not path.exists():
            errors.append(f"{rel}: soubor chybí")
            continue
        text = path.read_text()
        for snippet in re.findall(r"`([^`\n]+)`", text):
            token = snippet.split()[0] if snippet.split() else ""
            if token.startswith("--") or "." in token or "/" in token:
                continue
            if not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)+", token):
                continue
            if not token.startswith(COMMAND_PREFIXES):
                continue
            if token not in commands and token not in ALLOWED_NON_COMMANDS:
                errors.append(f"{rel}: zmiňuje neexistující příkaz `{token}`")

    if errors:
        print(f"KONZISTENCE: {len(errors)} nález(ů):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(f"OK: {len(commands)} příkazů, dokumentace i skill konzistentní (verze {version}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

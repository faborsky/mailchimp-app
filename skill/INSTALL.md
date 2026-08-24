# Instalace skillu `/mailchimp` do Claude Code

Tahle složka obsahuje **skill pro Claude Code**, který obaluje CLI aplikaci
v tomhle repu a přidává pravidla práce s Mailchimpem (draft-first workflow,
dry-run → confirm, tvrdá brána na odeslání kampaně). Po instalaci ho v Claude
Code vyvoláš jako `/mailchimp`.

> Skill bez aplikace nefunguje — nejdřív zprovozni samotnou appku podle
> hlavního `README.md` (`./setup.sh` + API klíč v `.env` + `./run.sh ping`).

## Krok za krokem

Předpokládejme klon v `~/dev/mailchimp-app` (uprav cesty podle sebe).

### 1) Zkopíruj skill do své Claude Code složky se skilly

```bash
mkdir -p ~/.claude/skills
cp -R ~/dev/mailchimp-app/skill/mailchimp ~/.claude/skills/mailchimp
```

### 2) Nastav skillu cestu k appce

Skill volá aplikaci přes placeholder `<MAILCHIMP_APP_DIR>`. Nahraď ho
**absolutní cestou** ke svému klonu:

```bash
# macOS — uprav cestu za = na svoji
APP_DIR="$HOME/dev/mailchimp-app"
sed -i '' "s#<MAILCHIMP_APP_DIR>#$APP_DIR#g" ~/.claude/skills/mailchimp/SKILL.md
# na Linuxu: sed -i "s#<MAILCHIMP_APP_DIR>#$APP_DIR#g" ~/.claude/skills/mailchimp/SKILL.md
```

### 3) Ověř

Otevři Claude Code a napiš `/mailchimp`. Zkus třeba „ukaž mi poslední
reporty" — čtení jede rovnou; každý zápis jede nejdřív jako dry-run plán
a nic se nezapíše bez `--confirm`. Odeslání i naplánování kampaně má navíc
vlastní tvrdou bránu (`--confirm-subject` s přesným subjectem) a skill je
spouští jen po tvém výslovném schválení.

## Doplň si skill o své vlastní know-how (doporučeno!)

Skill je **schválně univerzální**. Největší hodnotu dostaneš, když si do
`~/.claude/skills/mailchimp/` přidáš vlastní referenční dokument (např.
`moje-audience.md`): svoje audience slugy a k čemu slouží, tagy a jejich
význam, skupiny, pravidla from-name, tón subjectů. Odkaž na něj ze `SKILL.md`.

## Aktualizace skillu

Když stáhneš novější verzi repa, zopakuj krok 1 (přepíše starou verzi)
a krok 2 (znovu nastav cestu).

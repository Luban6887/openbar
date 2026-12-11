#!/usr/bin/env python3
"""Install the OpenBar plugin into the global OpenCode config.

Installs as a directory plugin at ~/.config/opencode/plugins/openbar/
(package.json + index.js) and registers "./plugins/openbar" in both
the V1 "plugin" array and the V2 "plugins" array of
~/.config/opencode/opencode.jsonc (idempotent, backs up first).
Config reloads automatically; use /reload in the TUI to force it.
"""
import re
import shutil
import sys
from pathlib import Path

HOME = Path.home()
SRC_DIR = Path(__file__).resolve().parent / "plugin"
DEST_DIR = HOME / ".config" / "opencode" / "plugins" / "openbar"
DEST_FILE = HOME / ".config" / "opencode" / "plugins" / "openbar.js"
CONFIG = HOME / ".config" / "opencode" / "opencode.jsonc"
ENTRY = "./plugins/openbar"
OLD_ENTRY = "./plugins/openbar.js"

if not (SRC_DIR / "index.js").exists():
    print(f"missing plugin source: {SRC_DIR / 'index.js'}")
    sys.exit(1)

DEST_DIR.mkdir(parents=True, exist_ok=True)
for name in ("index.js", "package.json"):
    shutil.copyfile(SRC_DIR / name, DEST_DIR / name)
    print(f"copied {name} -> {DEST_DIR / name}")
_wsrc = SRC_DIR / "widget" / "openbar.py"
if _wsrc.exists():
    (DEST_DIR / "widget").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_wsrc, DEST_DIR / "widget" / "openbar.py")
    print(f"copied widget/openbar.py -> {DEST_DIR / 'widget' / 'openbar.py'}")

# Also install the openbar skill when running from a repo clone.
_skills_src = Path(__file__).resolve().parent / "skills" / "openbar" / "SKILL.md"
if _skills_src.exists():
    _skill_dest = HOME / ".config" / "opencode" / "skills" / "openbar" / "SKILL.md"
    _skill_dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_skills_src, _skill_dest)
    print(f"copied skill -> {_skill_dest}")
if DEST_FILE.exists():
    DEST_FILE.unlink()
    print(f"removed legacy single-file plugin {DEST_FILE}")

if not CONFIG.exists():
    print(f"global config not found: {CONFIG} (plugin directory copied only)")
    sys.exit(0)

text = CONFIG.read_text(encoding="utf-8")
backup = CONFIG.with_suffix(".jsonc.pre-openbar.bak")
shutil.copyfile(CONFIG, backup)
print(f"backup -> {backup}")

# Migrate any old file-form entries to the directory form.
if OLD_ENTRY in text:
    text = text.replace(OLD_ENTRY, ENTRY)
    print(f"migrated {OLD_ENTRY} -> {ENTRY}")

changed = ENTRY in text
if ENTRY not in text:
    m = re.search(r'"plugin"\s*:\s*\[[^\]]*\]', text)
    if m:
        block = m.group(0)
        new_block = block[:-1].rstrip()
        if new_block.endswith(","):
            new_block += f'\n    "{ENTRY}"\n  '
        elif new_block.endswith("["):
            new_block += f'"{ENTRY}"\n  '
        else:
            new_block += f',\n    "{ENTRY}"\n  '
        new_block += "]"
        text = text[:m.start()] + new_block + text[m.end():]
        changed = True
        print("registered in V1 \"plugin\" array")
    if '"plugins"' not in text:
        m2 = re.search(r'"plugin"\s*:\s*\[[^\]]*\],', text)
        if m2:
            insert = f'\n  "plugins": ["{ENTRY}"],'
            text = text[:m2.end()] + insert + text[m2.end():]
            changed = True
            print("registered in V2 \"plugins\" array")
        else:
            print("WARNING: could not find \"plugin\" array to extend; add manually:")
            print(f'  "plugins": ["{ENTRY}"]')

CONFIG.write_text(text, encoding="utf-8")
print("config updated" if changed or OLD_ENTRY else "config already contained openbar")
print("done. Reload OpenCode (/reload) if the plugin does not appear.")

# OpenBar

A tiny always-on-top text-only widget that shows OpenCode session
progress while you work on other things. Semi-transparent dark
purple glass, with one small text row per active session (first
word + percent only, no progress bar), stacked docked above the
Windows taskbar. No popup, no mascot, no taskbar button, and no
visible branding text.

![OpenBar rows docked above the taskbar](docs/screenshots/openbar-rows.png)

![Two session rows](docs/screenshots/openbar-multi.png)

## Features

- **Automatic:** install the plugin (below) and every OpenCode
  session shows its own row automatically. No call needed.
- **Minimal:** each row is just `<first-word> <pct>%`, newest
  activity on top, up to 6 rows then `+N more`.
- **Auto vanish:** a row disappears 3 seconds after its session
  is properly done, and immediately when the session closes.
- **Toggle:** right-click the text for Toggle on/off, Animation,
  Reset position, Exit. Toggle off collapses to a dim `off`.
- **Draggable:** drag the stack anywhere; position is remembered.
  Default dock is flush above the Windows taskbar, bottom-right.

Launch manually: Desktop shortcut **OpenBar**,
`launch_openbar.bat`, `start_openbar.ps1`, or
`pythonw openbar.py` (+ `--auto-off-done 60`, `--demo` for a
demo cycle).

## Install the OpenCode plugin

`plugin/index.js` (dual V1+V2) auto-starts the widget, registers
every session on its prompts (no call needed), mirrors agent
progress blocks and tool activity into per-session status files,
and deletes a session's file when the session closes. On load it
also auto-installs the tracker widget (bundled copy) if missing.
Percent
100 alone never marks a session done mid-turn; only session idle
with percent>=100 does.

```powershell
git clone https://github.com/Luban6887/openbar.git Desktop\OpenBar
cd Desktop\OpenBar
python install_plugin.py
```

> The commands above assume the clone path
> `~/Desktop/OpenBar` (the widget's default location). If you
> clone elsewhere, set the `OPENBAR_DIR` environment variable to
> the clone path, or pass `widgetDir` in the plugin options in
> your global `opencode.jsonc`:
>
> ```jsonc
> "plugins": [{ "package": "./plugins/openbar", "options": { "widgetDir": "C:/path/to/OpenBar" } }]
> ```

`install_plugin.py` copies the plugin to
`~/.config/opencode/plugins/openbar/` and registers
`./plugins/openbar` in both the V1 `plugin` and V2 `plugins`
arrays of the global `opencode.jsonc` (backup made first).
OpenCode reloads config automatically (or run `/reload`).

## Install via an agent prompt

Copy this prompt into OpenCode and the agent installs OpenBar
for you:

```text
Install OpenBar (https://github.com/Luban6887/openbar) for me:
1. Clone the repo to ~/Desktop/OpenBar if it is not there (on
   Windows: C:\Users\Admin\Desktop\OpenBar). If it is already
   there, run git pull in it.
2. In that folder run: python install_plugin.py
   This installs the OpenCode plugin into
   ~/.config/opencode/plugins/openbar/, registers it in the
   global config, and installs the openbar skill. On plugin
   load it auto-installs and auto-starts the tracker widget and
   registers every session automatically - no call needed.
3. Verify: node --check plugin/index.js passes;
   ~/.config/opencode/plugins/openbar/ exists; run
   start_openbar.ps1 and confirm exactly one openbar.py
   process; check the OpenCode log for
   "loading plugin ... openbar".
4. Report the repo URL and what you verified. Do not ask me to
   call anything - after install it works in every session by
   itself.
```

Full prompt file: [AGENT_INSTALL_PROMPT.md](AGENT_INSTALL_PROMPT.md)

## How the agent updates it

The widget polls per-session status files `status_<session-id>.json`
in this folder every 600 ms. Each agent session derives its id
from the last 6 alphanumeric characters of
`$env:OPENCODE_SESSION_ID` (same rule as the plugin) and writes
only its own file at each progress step, matching the detailed
progress bar shown in chat. Every active session is displayed
automatically; see `example_status.json`. Schema:

```json
{
  "task": "Full task name (first word labels the row)",
  "percent": 60,
  "state": "running",
  "detail": "Current step detail",
  "steps": [
    {"label": "Step 1", "status": "done"},
    {"label": "Step 2", "status": "current"},
    {"label": "Step 3", "status": "pending"}
  ],
  "elapsed_sec": 240,
  "eta_sec": 180,
  "updated_at": "just now"
}
```

- `state`: `running`, `done`, `idle`, or `error`.
- `percent`: 0-100, or `null` for indeterminate while running.
- Rows for done sessions auto-vanish 3 seconds after proper
  completion; running files stale for over 30 minutes hide.

## Auto-run at task start, auto-off at task end

The agent follows this rule for every task (see the `openbar`
skill for the full protocol):

1. **Start:** run `start_openbar.ps1` (launches the widget with
   `--auto-off-done 60` if it is not already running; the plugin
   also auto-starts it) and write the current task to this
   session's own `status_<session-id>.json`.
2. **During:** update only this session's file at each progress step.
3. **End:** only after verification is complete and no more tool
   calls remain, set this session's file to done/100. Its row
   vanishes 3 seconds later; when no running sessions remain
   the widget exits by itself. Run `stop_openbar.ps1` to stop
   it immediately.

## Files

- `openbar.py` — the widget (Python + Tkinter, no extra installs)
- `plugin/index.js` + `plugin/package.json` — OpenCode plugin
- `install_plugin.py` — install/update the plugin in global config
- `status_<session-id>.json` — per-session status the widget polls
- `openbar_config.json` — saved position + on/off (automatic)
- `start_openbar.ps1` / `stop_openbar.ps1` — auto-run / stop scripts
- `launch_openbar.bat` — one-click launcher
- `shot.py` — screenshot helper used during development

Design: ui-ux-pro-max tokens in a SquirrelDisk-inspired dark purple
glass theme (deep plum `#21162E`, card `#2D213F`, primary purple
`#8B7CF6`, amber `#F5B544` current, lime `#A3E635` done; solid
surfaces + DPI-aware crisp text, dense layout, subtle motion).

## License

MIT — see [LICENSE](LICENSE).

---
name: openbar
description: "OpenBar system: a tiny always-on-top glass widget (Tk, SquirrelDisk-inspired dark purple glass theme) with only tiny text rows (session first word + percent, one per active OpenCode session) docked above the Windows taskbar and no bar/popup/icon. There is no popup at all: hovering rows does nothing. Right-click toggles the rows off/on. Includes an OpenCode plugin (V1+V2) that auto-starts the widget, registers every session automatically (no call needed), pins nothing, mirrors agent progress blocks into per-session status files, and deletes a session's file when the session closes. Use at the start/end of any task, when the user asks about openbar/on/off, or when building/fixing/testing the widget or plugin in Desktop\\OpenBar. Display rule: every active session is shown automatically; a row vanishes 3 seconds after proper completion and immediately when its session closes."
---

# OpenBar

A tiny text-only desktop widget that mirrors each OpenCode
session's detailed progress while the user works on other things.
Only small glass text rows float docked above the Windows
taskbar: one row per active session, newest activity on top, each
showing just the session's first word and percent. There is no
popup at all: hovering rows does nothing. No progress-bar
graphic, mascot, chip background or taskbar button. Drag the
stack to move it, right-click for a menu (toggle on/off,
animation, reset, exit).

App location: `C:\Users\Admin\Desktop\OpenBar\`
(`openbar.py` Tk glass widget, `start_openbar.ps1`,
`stop_openbar.ps1`, `launch_openbar.bat`, `README.md`,
`plugin/index.js` + `plugin/package.json`, `install_plugin.py`,
`status_<id>.json` session files, legacy `status.json` fallback
only when no session files exist).

## When to use

- Start and end of every task (auto-run / auto-off protocol).
- User asks about openbar, says to keep it on/off, or asks why
  it is/isn't showing something.
- User asks to fix, redesign, test, install, or launch the
  widget or plugin.
- Designing widget UI changes: also load `ui-ux-pro-max`, then
  apply the glass tokens below. Plugin/API questions: load the
  `opencode` skill and follow the V2 plugins guide (this app
  targets the installed V1 runtime too, via a dual V1/V2 plugin).

## Session identity (per-session status)

1. Derive this conversation's short session id from the real
   OpenCode session id: last 6 alphanumeric characters of
   `$env:OPENCODE_SESSION_ID` (shell tool env), lowercased.
   Example: `ses_...O1DzjO` -> `o1dzjo`. The plugin uses the same
   derivation, so agent and plugin share one file per session.
2. If the env var is unavailable, choose a short 6-char id once,
   state it in the first progress block (chat label only), and
   reuse it all conversation.
3. This session's status file:
   `C:\Users\Admin\Desktop\OpenBar\status_<session-id>.json`.
   Never write another session's file. Never use legacy shared
   `status.json` for new tasks.

## Protocol

### Task start (auto-run, all sessions)

1. Ensure the widget is running: run `start_openbar.ps1`
   (single instance via port lock in `openbar.py`, launches with
   `--auto-off-done 60`). Rows dock bottom-right above the
   taskbar. With the plugin installed this also happens
   automatically on plugin load / first prompt.
2. Write this session's status file: `state:"running"`, percent
   and steps mirroring the chat progress bar. No call or pin is
   needed for display: every active session gets a row (first
   word + percent, newest activity on top). Read the existing
   file first and preserve its percent/steps when rewriting
   unless this step boundary changes them.

### Step updates

Rewrite this session's file at every progress step boundary.
Same steps/percent as the chat progress bar. Schema:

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

`state`: `running | done | idle | error`. Omit elapsed/eta
(null) when unknown; never invent measured values. The plugin
also merges parsed chat progress blocks and tool activity into
the same file; agent writes and plugin writes must both
preserve each other's fields (read-modify-write).

### Task end (proper done, then vanish)

- Set own file done/100 ONLY after verification is complete
  and no more tool calls remain. This session's row
  auto-vanishes 3 seconds after proper completion (state
  `"done"`, by file mtime). Percent 100 alone while still
  running (state `"running"`) never vanishes mid-work.
- If no running sessions remain, the widget exits itself
  (launched with `--auto-off-done`) or sits idle blank (manual
  launch without auto-off). Run `stop_openbar.ps1` to stop now.
- Interim progress blocks may show 100% steps; keep the status
  file state `"running"` until the task is truly done (the
  plugin marks done only on session idle with percent>=100).

### Session close (auto-close)

- The plugin deletes a session's status file on
  session deleted/archived/removed/closed events, so its row
  vanishes immediately and the widget exits if no running
  sessions remain.
- Without the plugin, run `stop_openbar.ps1` at task end; stale
  running files untouched for over 30 minutes are hidden by
  the widget automatically.

### Right-click toggle

Menu "Toggle on/off" hides the rows to a single dim `off` text
(process stays alive, polling continues); toggle again to bring
rows back. Persisted in `openbar_config.json` (`enabled`).

## Plugin (plugin/index.js, dual V1+V2)

Installed by `install_plugin.py` to
`~/.config/opencode/plugins/openbar/` (directory form) and
registered as `./plugins/openbar` in both the V1 `plugin` and
V2 `plugins` arrays of the global `opencode.jsonc` (backup made
first). Config reloads automatically; `/reload` forces it.
Once installed it applies to EVERY session automatically; no
per-session call or pin is needed.

Behavior (all defensive try/catch; never break OpenCode):
- On load (V2 `setup` / V1 `server`): ensure the widget is
  running (spawn `pythonw openbar.py --auto-off-done 60`
  detached; widget port lock prevents duplicates). If the widget
  file is missing in the widget dir, the bundled copy
  (plugin/widget/openbar.py) is copied there first, so installing
  the plugin auto-installs the tracker.
- Prompt hook / `chat.message`: register/update this session's
  file on every prompt (`state:"running"`, task = prompt first
  line if unset; a done file revives at percent 0 for a new
  turn). Session id derived from the real sessionID with the
  last-6 rule.
- Message events: parse assistant progress blocks
  (`Task:` line, `Progress: [...] N% (a/b steps done)`,
  `[x]/[>]/[ ]` checklist) and merge percent/steps/task into
  the session file. Percent 100 alone never marks done
  mid-turn; `session.idle` with percent>=100 is what sets
  `state:"done"`.
- Tool hook: touch the session file detail with the last tool
  name (only if the file already exists and is not done).
- Session close: deleted/archived/removed/closed events delete
  this session's status file so its row vanishes immediately.

Known limit: percent is agent-declared (plugin parses the
agent's own progress blocks at message completion; live
mid-turn updates still come from the agent writing its session
file at step boundaries, per the protocol above).

## Widget UI (glass Tk theme)

Implementation: Python + Tkinter canvas (`openbar.py`),
DPI-aware (`SetProcessDpiAwareness(2)` at import) so text stays
crisp on scaled displays. Solid surfaces + drawn shadow; window
alpha ~0.86-0.88 over dark acrylic blur is acceptable ONLY with
this dark theme (light-theme alpha washed text pale).

- Theme (SquirrelDisk-inspired dark purple): window `#21162E`,
  card `#2D213F`, edge `#5B4A7A`, shadow `#140B1E`, radius 22
  (dormant popup code) / 20 (legacy badge code)
- Rounded windows: `-transparentcolor` with the glass background
  color so corners outside the radius are see-through.
- No popup (user preference): hovering or clicking rows does
  nothing. Do not re-enable hover popups/tooltips without the
  user asking. Popup code paths are dormant/unused.
- Transparency: window alpha ~0.86-0.88 over dark acrylic blur
  for a frosted glass look. Keep dark-theme ink/muted colors so
  text stays readable; never use light-theme alpha.
- Text: ink `#F5F1FF`, muted `#B9AECB`, faint `#9A8FB3`
- Primary purple `#8B7CF6`, light purple `#B7A6FF` (percent),
  amber `#F5B544` (current), lime `#A3E635` (done), pink
  `#FB7185` (error), track `#17101F`
- Text-only by default: no progress-bar graphic, mascot, badge,
  chip background, popup or taskbar button, and no visible
  branding text. One text row per active session showing only
  `<first-word> <pct>%`, newest first, docked flush above the
  Windows taskbar; height grows with session count (max 6
  rows, then "+N more"). Rows vanish 3s after proper done;
  running files stale over 30 minutes are hidden.
- Layout: font `metrics("linespace")` for row heights; airy
  spacing (row height 20px). Menu labels: "Animation",
  "Reset pos.", "Exit".
- Subtle motion only: running percent pulse; respect the
  Animation toggle. No emojis as icons.

Interactions: drag the stack to move it (saved to
`openbar_config.json`); hover/click rows do nothing;
right-click menu (toggle on/off, animation, reset position,
exit). Polls active session files every 600ms; redraws on
change.

## Scripts

- `start_openbar.ps1` — start if not running (`--auto-off-done 60`)
- `stop_openbar.ps1` — stop now
- `install_plugin.py` — install/update the OpenCode plugin
- `launch_openbar.bat` / Desktop shortcut `OpenBar` — manual launch
- `pythonw openbar.py --demo` — demo cycle (`status_demo.json`;
  delete after demo use)
- `python shot.py` — screenshot of bottom-right screen area

## Verification

1. `python -m py_compile openbar.py` and `node --check` the plugin.
2. Launch normally, screenshot with `shot.py`, read the image:
   text rows docked above taskbar, readable, no bar/popup.
3. Multi-session test: two running session files show two rows
   (first word + percent each) with no call needed; setting one
   `state:"done"` (percent 100) removes only its row after 3s
   while a percent-100 `state:"running"` row stays visible.
4. Gating test: unpinned/legacy-only setup shows idle blank;
   a running session file displays within a second.
5. Auto-off test in an isolated copy folder (own status files):
   done + no running sessions + `--auto-off-done 3` exits by
   itself. Never test by overwriting another live session file.
6. Plugin load: after install, `opencode.log` shows
   `loading plugin ... openbar` with no openbar load failure.
7. Check exactly one `openbar.py` pythonw process after
   `start_openbar.ps1`.

## Troubleshooting

- Row not showing this task: status file for THIS session
  missing, state is done and over 3s old, file stale over
  30 minutes, or widget process not running. Check all four.
- Blurry/pale text: DPI awareness missing, or light-theme
  alpha reintroduced. Keep alpha only with the dark theme.
- Widget off-screen: delete `openbar_config.json` and restart
  (default dock recomputes from the work area).
- Two widgets visible: run `stop_openbar.ps1`, then
  `start_openbar.ps1` once (port lock prevents duplicates).
- Row lingers after closing a session: plugin not loaded
  (check opencode.log) or the close event was missed; run
  `/reload`, or delete that session's status file manually.

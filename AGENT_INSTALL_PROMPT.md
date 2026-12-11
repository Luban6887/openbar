# Install OpenBar via an agent prompt

Copy everything inside the block below and paste it to your
OpenCode agent. The agent will clone the repo, install the
plugin (which auto-installs and auto-starts the tracker widget),
and verify the installation.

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

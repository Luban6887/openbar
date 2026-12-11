import { Plugin } from "@opencode/plugin"
import { spawn } from "node:child_process"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import { fileURLToPath } from "node:url"

// OpenBar plugin: ensures the OpenBar widget is running and keeps
// per-session status files (status_<short-id>.json in Desktop\OpenBar)
// up to date from OpenCode activity. Display gating (@pet) is handled
// here for prompts and by the agent protocol for live percents:
// - Every user prompt registers that session automatically
//   (no @pet call needed); session close deletes its file.
// - Assistant progress blocks ("Progress: [...] N% (a/b steps done)"
//   plus [x]/[>]/[ ] checklist + "Task:" line) are parsed and merged
//   into the session file without clearing keep_on.

function resolveWidgetDir() {
  if (process.env.OPENBAR_DIR) return process.env.OPENBAR_DIR
  const homeDefault = path.join(os.homedir(), "Desktop", "OpenBar")
  try {
    if (fs.existsSync(path.join(homeDefault, "openbar.py"))) return homeDefault
  } catch {}
  try {
    const here = path.dirname(fileURLToPath(import.meta.url))
    const rel = path.resolve(here, "..", "..", "..", "..", "Desktop", "OpenBar")
    if (fs.existsSync(path.join(rel, "openbar.py"))) return rel
    const repoRoot = path.resolve(here, "..")
    if (fs.existsSync(path.join(repoRoot, "openbar.py"))) return repoRoot
  } catch {}
  return homeDefault
}

let DIR = resolveWidgetDir()

function shortId(sessionID) {
  const c = String(sessionID || "").replace(/[^a-z0-9]/gi, "").toLowerCase()
  return c.slice(-6) || "unknown"
}

function statusPath(id) {
  return path.join(DIR, `status_${id}.json`)
}

function readStatus(id) {
  try {
    return JSON.parse(fs.readFileSync(statusPath(id), "utf8"))
  } catch {
    return null
  }
}

function writeStatus(id, patch) {
  try {
    fs.mkdirSync(DIR, { recursive: true })
    const cur = readStatus(id) || {
      task: "Session",
      percent: 0,
      state: "running",
      steps: [{ label: "Working", status: "current" }],
      updated_at: "",
    }
    const next = { ...cur, ...patch }
    next.updated_at = new Date().toLocaleTimeString("en-GB")
    fs.writeFileSync(statusPath(id), JSON.stringify(next, null, 2))
  } catch {}
}

function ensureWidget() {
  try {
    // Auto-install the tracker widget if missing: copy the bundled
    // copy shipped with the plugin (plugin/widget/openbar.py) into
    // the widget dir, then spawn it. Single-instance port lock in
    // the widget prevents duplicates.
    if (!fs.existsSync(path.join(DIR, "openbar.py"))) {
      const bundled = path.join(
        path.dirname(fileURLToPath(import.meta.url)),
        "widget",
        "openbar.py",
      )
      if (!fs.existsSync(bundled)) return
      fs.mkdirSync(DIR, { recursive: true })
      fs.copyFileSync(bundled, path.join(DIR, "openbar.py"))
    }
    const child = spawn("pythonw", [path.join(DIR, "openbar.py"), "--auto-off-done", "60"], {
      cwd: DIR,
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    })
    child.unref()
  } catch {}
}

function textOfParts(parts) {
  return (parts || [])
    .filter((p) => p && p.type === "text" && typeof p.text === "string")
    .map((p) => p.text)
    .join("\n")
}

function parseProgress(text) {
  if (!text) return null
  const pctM = text.match(/Progress:\s*\[[^\]]*\]\s*(\d+)%\s*\((\d+)\/(\d+) steps done\)/)
  const taskM = text.match(/^Task:\s*(.+)$/m)
  const steps = [...text.matchAll(/^\[(x|>| )\] (.+)$/gm)].map((m) => ({
    label: m[2].trim(),
    status: m[1] === "x" ? "done" : m[1] === ">" ? "current" : "pending",
  }))
  if (!pctM && steps.length === 0) return null
  return {
    percent: pctM ? Number(pctM[1]) : undefined,
    task: taskM ? taskM[1].trim() : undefined,
    steps: steps.length ? steps : undefined,
  }
}

function applyPrompt(sessionID, promptText) {
  if (!sessionID || !promptText) return
  ensureWidget()
  const id = shortId(sessionID)
  const t = String(promptText)
  const cur = readStatus(id)
  const firstLine = t.trim().split("\n")[0].slice(0, 80)
  const patch = { state: "running" }
  if (!cur || !cur.task || cur.task === "Session") patch.task = firstLine || "Session"
  if (cur && cur.state === "done") {
    patch.percent = 0
    patch.steps = [{ label: "Working", status: "current" }]
    patch.detail = "New turn"
  }
  writeStatus(id, patch)
}

function applyAssistant(sessionID, text) {
  if (!sessionID || !text) return
  const parsed = parseProgress(text)
  if (!parsed) return
  ensureWidget()
  const id = shortId(sessionID)
  const patch = {}
  if (parsed.task) patch.task = parsed.task
  if (parsed.steps) patch.steps = parsed.steps
  if (parsed.percent !== undefined) {
    patch.percent = parsed.percent
    // Percent 100 alone is NOT done (mid-turn progress blocks can
    // show 100% steps while tools still run). Only session.idle
    // with percent>=100 marks state done (see handleEvent).
    if (parsed.percent < 100) patch.state = "running"
  }
  writeStatus(id, patch)
}

function applyTool(sessionID, tool) {
  if (!sessionID || !tool) return
  const id = shortId(sessionID)
  const cur = readStatus(id)
  if (!cur || cur.state === "done") return
  writeStatus(id, { detail: `Last tool: ${tool}` })
}

function handleEvent(event) {
  try {
    const type = event?.type || ""
    const props = event?.properties || {}
    const sid =
      props.sessionID || props.info?.sessionID || props.message?.sessionID || props.session?.id
    if (
      type.includes("session") &&
      (type.includes("deleted") ||
        type.includes("archived") ||
        type.includes("removed") ||
        type.includes("closed"))
    ) {
      try {
        fs.unlinkSync(statusPath(shortId(sid)))
      } catch {}
      return
    }
    if (type.includes("session") && type.includes("idle")) {
      const id = shortId(sid)
      const cur = readStatus(id)
      if (cur && cur.percent >= 100 && cur.state !== "done") {
        writeStatus(id, { state: "done", detail: cur.detail || "Done" })
      }
      return
    }
    if (!sid || !type.includes("message")) return
    const parts = props.parts || props.info?.parts || []
    const role = props.info?.role || props.message?.role
    if (role && role !== "assistant") return
    applyAssistant(sid, textOfParts(parts))
  } catch {}
}

const core = {
  prompt: applyPrompt,
  assistant: applyAssistant,
  tool: applyTool,
}

export default {
  ...Plugin.define({
    id: "openbar",
    async setup(ctx) {
      if (ctx.options && typeof ctx.options.widgetDir === "string" && ctx.options.widgetDir) {
        DIR = ctx.options.widgetDir
      }
      ensureWidget()
      try {
        await ctx.session.hook("prompt", (event) => {
          core.prompt(event.sessionID, event.prompt?.text || "")
        })
      } catch {}
      try {
        await ctx.tool.hook("execute.after", (event) => {
          core.tool(event.sessionID, event.tool)
        })
      } catch {}
      const controller = new AbortController()
      ;(async () => {
        try {
          for await (const event of ctx.event.subscribe({ signal: controller.signal })) {
            handleEvent(event)
          }
        } catch {}
      })()
      return () => controller.abort()
    },
  }),
  // V1 support (installed OpenCode 1.x loads server()).
  async server() {
    ensureWidget()
    return {
      "chat.message": async (input, output) => {
        core.prompt(input.sessionID, textOfParts(output?.parts))
      },
      "tool.execute.after": async (input) => {
        core.tool(input.sessionID, input.tool)
      },
      event: async ({ event }) => {
        handleEvent(event)
      },
    }
  },
}

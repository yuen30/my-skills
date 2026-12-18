#!/usr/bin/env python3
# SessionStart hook: inject <project>/.agents/memory/MEMORY.md as additionalContext. Never fails the session (always exit 0).
import json, os, subprocess, sys

MAX = 4000
HEADER = "Project memory (.agents/memory/MEMORY.md) — open only the progress files relevant to the request; check against git before trusting:"


def project_root(cwd):
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return cwd


def run():
    try:
        cwd = json.load(sys.stdin).get("cwd")
    except Exception:
        return
    root = project_root(cwd if isinstance(cwd, str) and cwd else os.getcwd())
    with open(os.path.join(root, ".agents", "memory", "MEMORY.md"), encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        return
    if len(text) > MAX:
        text = text[:MAX] + "\n[truncated: MEMORY.md exceeds %d chars; read the file for the rest]" % MAX
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": HEADER + "\n" + text}}
    print(json.dumps(out, ensure_ascii=False))


try:
    sys.stdout.reconfigure(encoding="utf-8")
    run()
except BaseException:
    pass
sys.exit(0)

#!/usr/bin/env python3
# SessionStart hook: inject <project>/.agents/memory/MEMORY.md and an index of <project>/.agents/skills/*/SKILL.md as additionalContext. Never fails the session (always exit 0).
import json, os, subprocess, sys

MAX = 4000
DESC_MAX = 300
MEMORY_HEADER = "Project memory (.agents/memory/MEMORY.md) — open only the progress files relevant to the request; check against git before trusting:"
SKILLS_HEADER = "Project skills (.agents/skills/) — before working in an area, read the matching SKILL.md; record new reusable lessons there per project-memory:"


def project_root(cwd):
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return cwd


def memory_section(root):
    try:
        with open(os.path.join(root, ".agents", "memory", "MEMORY.md"), encoding="utf-8") as f:
            text = f.read().strip()
    except Exception:
        return ""
    if not text:
        return ""
    if len(text) > MAX:
        text = text[:MAX] + "\n[truncated: MEMORY.md exceeds %d chars; read the file for the rest]" % MAX
    return MEMORY_HEADER + "\n" + text


def frontmatter(path):
    meta = {}
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    if not lines or lines[0].strip() != "---":
        return meta
    block = None  # key whose value continues on indented lines (YAML > | or empty)
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line[:1].isspace() or (block and not line):
            if block and line.strip():
                meta[block] = (meta[block] + " " + line.strip()).strip()
            continue
        block = None
        key, sep, val = line.partition(":")
        if sep and key.strip() in ("name", "description"):
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                val = val[1:-1]
            elif val in ("", ">", "|", ">-", "|-", ">+", "|+"):
                val, block = "", key.strip()
            meta[key.strip()] = val
    return meta


def skills_section(root):
    base = os.path.join(root, ".agents", "skills")
    try:
        folders = sorted(os.listdir(base))
    except Exception:
        return ""
    rows = []
    for folder in folders:
        path = os.path.join(base, folder, "SKILL.md")
        if not os.path.isfile(path):
            continue
        try:
            meta = frontmatter(path)
        except Exception:
            meta = {}
        desc = " ".join(meta.get("description", "").split())
        if len(desc) > DESC_MAX:
            desc = desc[:DESC_MAX] + "..."
        rows.append("- %s: %s (.agents/skills/%s/SKILL.md)" % (meta.get("name") or folder, desc, folder))
    if not rows:
        return ""
    text = "\n".join(rows)
    if len(text) > MAX:
        text = text[:MAX] + "\n[truncated: skills list exceeds %d chars; list .agents/skills/ for the rest]" % MAX
    return SKILLS_HEADER + "\n" + text


def run():
    try:
        cwd = json.load(sys.stdin).get("cwd")
    except Exception:
        return
    root = project_root(cwd if isinstance(cwd, str) and cwd else os.getcwd())
    sections = [x for x in (memory_section(root), skills_section(root)) if x]
    if not sections:
        return
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(sections)}}
    print(json.dumps(out, ensure_ascii=False))


try:
    sys.stdout.reconfigure(encoding="utf-8")
    run()
except BaseException:
    pass
sys.exit(0)

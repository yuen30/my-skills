#!/usr/bin/env python3
"""Register the SessionStart memory hook in a settings.json. Prints: added | present | invalid."""
import json, os, shutil, sys

CMD = 'python3 "$HOME/.claude/hooks/session_memory.py"'


def register(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict):
            return "invalid"
        ss = d.get("hooks", {}).get("SessionStart", [])
        if not isinstance(ss, list):
            return "invalid"
        # non-dict entries / non-list hooks are skipped in the scan and kept untouched
        if any(isinstance(h, dict) and h.get("command") == CMD
               for e in ss if isinstance(e, dict) and isinstance(e.get("hooks"), list) for h in e["hooks"]):
            return "present"
        ss.append({"hooks": [{"type": "command", "command": CMD}]})
        d.setdefault("hooks", {})["SessionStart"] = ss
        out = json.dumps(d, indent=2, ensure_ascii=False) + "\n"
        shutil.copy(p, p + ".bak")  # overwrites any previous .bak
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(out)
        os.replace(tmp, p)
        return "added"
    except Exception:
        return "invalid"


if __name__ == "__main__":
    print(register(sys.argv[1]))

#!/usr/bin/env python3
"""Add token-optimizer-opencode to the opencode config in <config_dir>. Prints: added | present | bundle | invalid."""
import json, os, shutil, sys

PKG = "token-optimizer-opencode"


def listed(v):
    return isinstance(v, list) and any(e == PKG or (isinstance(e, dict) and e.get("package") == PKG) for e in v)


def write(p, d):
    tmp = p + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
        if os.path.exists(p):
            shutil.copymode(p, tmp)  # keep e.g. 600
        os.replace(tmp, p)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def register(cfg):
    try:
        # offline bundle already loads the plugin: an npm entry would double-load it
        if os.path.exists(os.path.join(cfg, "plugins", "token-optimizer.js")):
            return "bundle"
        jsonc, js = os.path.join(cfg, "opencode.jsonc"), os.path.join(cfg, "opencode.json")
        p = jsonc if os.path.exists(jsonc) else js if os.path.exists(js) else None
        if p is None:
            if os.path.islink(jsonc) or os.path.islink(js):  # dangling dotfile link: never replace it
                return "invalid"
            write(jsonc, {"plugin": [PKG]})
            return "added"
        p = os.path.realpath(p)  # symlinked config (dotfiles): edit the real file
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return "invalid"
        if listed(d.get("plugin")) or listed(d.get("plugins")):
            return "present"
        key = "plugins" if "plugins" in d else "plugin"
        lst = d.get(key, [])
        if not isinstance(lst, list):
            return "invalid"
        d[key] = lst + [PKG]
        shutil.copy(p, p + ".bak")  # overwrites any previous .bak
        write(p, d)
        return "added"
    except Exception:
        return "invalid"


if __name__ == "__main__":
    print(register(sys.argv[1]))

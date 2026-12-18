#!/usr/bin/env python3
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from register_opencode_plugin import register, PKG

root = tempfile.TemporaryDirectory()
n = 0


def cfg(files=None):
    global n
    n += 1
    d = os.path.join(root.name, str(n))
    os.makedirs(d)
    for name, raw in (files or {}).items():
        p = os.path.join(d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False))
    return d


def load(d, name="opencode.jsonc"):
    with open(os.path.join(d, name), encoding="utf-8") as f:
        return json.load(f)


# no file: creates jsonc
d = cfg()
assert register(d) == "added" and load(d) == {"plugin": [PKG]}
assert register(d) == "present" and load(d) == {"plugin": [PKG]}
# existing jsonc: appended, .bak, others kept, non-ascii ok
d = cfg({"opencode.jsonc": {"name": "ไทย", "plugin": ["caveman"]}})
assert register(d) == "added"
assert load(d) == {"name": "ไทย", "plugin": ["caveman", PKG]}
assert os.path.exists(os.path.join(d, "opencode.jsonc.bak")) and not os.path.exists(os.path.join(d, "opencode.jsonc.tmp"))
assert register(d) == "present" and load(d)["plugin"].count(PKG) == 1
# V2 plugins key used
d = cfg({"opencode.jsonc": {"plugins": ["a"], "plugin": ["b"]}})
assert register(d) == "added" and load(d) == {"plugins": ["a", PKG], "plugin": ["b"]}
# object form detected
d = cfg({"opencode.jsonc": {"plugins": [{"package": PKG, "options": {}}]}})
assert register(d) == "present" and not os.path.exists(os.path.join(d, "opencode.jsonc.bak"))
# comments / bad shapes: invalid, unchanged, no .bak
for raw in ['{\n // c\n "plugin": []\n}', '{"plugin": [],}', "[]", '{"plugin": "x"}']:
    d = cfg({"opencode.jsonc": raw})
    assert register(d) == "invalid"
    assert open(os.path.join(d, "opencode.jsonc"), encoding="utf-8").read() == raw
    assert not os.path.exists(os.path.join(d, "opencode.jsonc.bak"))
# bundle: nothing written
d = cfg({"plugins/token-optimizer.js": "//", "opencode.jsonc": {"plugin": []}})
assert register(d) == "bundle" and load(d) == {"plugin": []}
d = cfg({"plugins/token-optimizer.js": "//"})
assert register(d) == "bundle" and not os.path.exists(os.path.join(d, "opencode.jsonc"))
# opencode.json used when no jsonc
d = cfg({"opencode.json": {"plugin": ["x"]}})
assert register(d) == "added" and load(d, "opencode.json")["plugin"] == ["x", PKG]
assert not os.path.exists(os.path.join(d, "opencode.jsonc"))
# mode 600 preserved; symlink stays a symlink, real file edited
d = cfg({"opencode.jsonc": {"plugin": []}})
os.chmod(os.path.join(d, "opencode.jsonc"), 0o600)
assert register(d) == "added" and os.stat(os.path.join(d, "opencode.jsonc")).st_mode & 0o777 == 0o600
d = cfg({"real/o.jsonc": {"plugin": []}})
os.symlink(os.path.join(d, "real", "o.jsonc"), os.path.join(d, "opencode.jsonc"))
assert register(d) == "added" and os.path.islink(os.path.join(d, "opencode.jsonc"))
assert load(d, "real/o.jsonc") == {"plugin": [PKG]}
print("ok")

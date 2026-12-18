#!/usr/bin/env python3
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from register_session_hook import register, CMD

tmp = tempfile.TemporaryDirectory()


def mk(name, raw):
    p = os.path.join(tmp.name, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False))
    return p


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def count(p):
    return sum(h.get("command") == CMD for e in load(p)["hooks"]["SessionStart"] for h in e["hooks"])


# fresh + .bak + other keys/hooks preserved + non-ascii ok
other = {"hooks": [{"type": "command", "command": "x"}]}
p = mk("a.json", {"name": "ไทย", "hooks": {"SessionStart": [other], "Stop": []}})
assert register(p) == "added"
d = load(p)
assert d["name"] == "ไทย" and d["hooks"]["Stop"] == [] and d["hooks"]["SessionStart"][0] == other
assert count(p) == 1 and os.path.exists(p + ".bak") and not os.path.exists(p + ".tmp")
# repeat: no duplicate
assert register(p) == "present" and count(p) == 1
# no hooks key at all
p = mk("b.json", {"k": 1})
assert register(p) == "added" and count(p) == 1
# invalid JSON / non-dict top level / bad shapes: unchanged, no .bak
for i, raw in enumerate(["{bad", "[]", '{"hooks": []}', '{"hooks": {"SessionStart": {}}}']):
    p = mk(f"c{i}.json", raw)
    assert register(p) == "invalid" and open(p, encoding="utf-8").read() == raw and not os.path.exists(p + ".bak")
# junk entries tolerated and kept
p = mk("d.json", {"hooks": {"SessionStart": [{"hooks": None}, "str", None, {"hooks": [1, None]}]}})
assert register(p) == "added" and load(p)["hooks"]["SessionStart"][:4] == [{"hooks": None}, "str", None, {"hooks": [1, None]}]
assert register(p) == "present"
# mode 600 preserved; symlink stays a symlink, real file edited
p = mk("m.json", {"k": 1})
os.chmod(p, 0o600)
assert register(p) == "added" and os.stat(p).st_mode & 0o777 == 0o600
real = mk("real.json", {"k": 1})
link = os.path.join(tmp.name, "link.json")
os.symlink(real, link)
assert register(link) == "added" and os.path.islink(link) and count(real) == 1
print("ok")

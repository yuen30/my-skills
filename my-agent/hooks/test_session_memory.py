#!/usr/bin/env python3
import json, os, subprocess, sys, tempfile

# temp dirs must not resolve to an enclosing git repo even if TMPDIR sits inside one
ENV = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.realpath(tempfile.gettempdir())}
_tmps = []

hook = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_memory.py")


def run(stdin):
    r = subprocess.run([sys.executable, hook], input=stdin, capture_output=True, text=True, env=ENV)
    assert r.returncode == 0, ("must exit 0", r.returncode, r.stderr)
    return r.stdout


def ctx(d):
    out = run(json.dumps({"cwd": d}))
    return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""


def project(content=None, skills=None):
    t = tempfile.TemporaryDirectory()
    _tmps.append(t)  # kept alive until exit, then cleaned
    d = t.name
    if content is not None:
        os.makedirs(os.path.join(d, ".agents", "memory"), exist_ok=True)
        with open(os.path.join(d, ".agents", "memory", "MEMORY.md"), "w", encoding="utf-8") as f:
            f.write(content)
    for folder, body in (skills or {}).items():  # body None = folder without SKILL.md
        os.makedirs(os.path.join(d, ".agents", "skills", folder), exist_ok=True)
        if body is not None:
            with open(os.path.join(d, ".agents", "skills", folder, "SKILL.md"), "w", encoding="utf-8") as f:
                f.write(body)
    return d


c = ctx(project("- in-flight: foo\n"))
assert c.startswith("Project memory") and c.endswith("- in-flight: foo"), c
assert json.loads(run(json.dumps({"cwd": project("x")})))["hookSpecificOutput"]["hookEventName"] == "SessionStart"
assert ctx(project()) == ""  # missing
assert ctx(project("  \n")) == ""  # empty
t = ctx(project("a" * 5000))
assert "truncated" in t and ("a" * 4000 + "\n[truncated") in t and "a" * 4001 not in t, len(t)
assert "truncated" not in ctx(project("a" * 4000))
c = ctx(project(skills={"b-api": "---\nname: api-rules\ndescription: REST rules\n---\nbody", "a-db": "---\nname: db\ndescription: DB notes\n---\n"}))
assert c.startswith("Project skills") and "Project memory" not in c, c
assert c.index("- db: DB notes (.agents/skills/a-db/SKILL.md)") < c.index("- api-rules: REST rules (.agents/skills/b-api/SKILL.md)"), c
c = ctx(project("mem-body", {"x": "---\nname: x\ndescription: dx\n---"}))
assert c.index("Project memory") < c.index("mem-body") < c.index("Project skills") < c.index("- x: dx"), c
assert ctx(project("", {})) == ""  # neither has content
assert ctx(project("m")).count("Project skills") == 0  # no skills dir
c = ctx(project(skills={"plain": "no frontmatter here"}))
assert c.endswith("- plain:  (.agents/skills/plain/SKILL.md)"), c
c = ctx(project(skills={"q": '---\nname: "qn"\ndescription: \'quoted desc: ok\'\n---'}))
assert c.endswith("- qn: quoted desc: ok (.agents/skills/q/SKILL.md)"), c
c = ctx(project(skills={"empty": None, "real": "---\nname: real\ndescription: d\n---"}))
assert "empty" not in c and "- real: d" in c, c
assert ctx(project(skills={"only": None})) == ""
c = ctx(project(skills={"long": "---\nname: long\ndescription: " + "z" * 500 + "\n---"}))
assert "z" * 300 + "..." in c and "z" * 301 not in c, len(c)
many = {"s%03d" % i: "---\nname: s%03d\ndescription: %s\n---" % (i, "w" * 200) for i in range(40)}
c = ctx(project(skills=many))
assert "truncated: skills list" in c and "s039" not in c and "s000" in c, len(c)
c = ctx(project(skills={"f": "---\nname: f\ndescription: >\n  one\n  two\n\n  three\nother: x\n---"}))
assert c.endswith("- f: one two three (.agents/skills/f/SKILL.md)"), c
c = ctx(project(skills={"l": "---\nname: l\ndescription: |-\n  alpha\n  beta\n---"}))
assert c.endswith("- l: alpha beta (.agents/skills/l/SKILL.md)"), c
c = ctx(project(skills={"e": "---\ndescription:\n  gamma\n  delta\nname: en\n---"}))
assert c.endswith("- en: gamma delta (.agents/skills/e/SKILL.md)"), c
c = ctx(project(skills={"k": "---\ndescription: >\n  x\nname: kn\n---"}))
assert c.endswith("- kn: x (.agents/skills/k/SKILL.md)"), c
# subdir of a git repo resolves to the repo root
g = project("root-mem")
subprocess.run(["git", "-C", g, "init", "-q"], check=True)
os.makedirs(os.path.join(g, "sub"))
assert ctx(os.path.join(g, "sub")).endswith("root-mem")
for bad in ("{not json", "", "[]", '{"cwd": 5}'):
    run(bad)
print("ok")

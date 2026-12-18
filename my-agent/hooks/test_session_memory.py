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


def project(content=None):
    t = tempfile.TemporaryDirectory()
    _tmps.append(t)  # kept alive until exit, then cleaned
    d = t.name
    if content is not None:
        os.makedirs(os.path.join(d, ".agents", "memory"))
        with open(os.path.join(d, ".agents", "memory", "MEMORY.md"), "w", encoding="utf-8") as f:
            f.write(content)
    return d


c = ctx(project("- in-flight: foo\n"))
assert c.startswith("Project memory") and c.endswith("- in-flight: foo"), c
assert json.loads(run(json.dumps({"cwd": project("x")})))["hookSpecificOutput"]["hookEventName"] == "SessionStart"
assert ctx(project()) == ""  # missing
assert ctx(project("  \n")) == ""  # empty
t = ctx(project("a" * 5000))
assert "truncated" in t and ("a" * 4000 + "\n[truncated") in t and "a" * 4001 not in t, len(t)
assert "truncated" not in ctx(project("a" * 4000))
# subdir of a git repo resolves to the repo root
g = project("root-mem")
subprocess.run(["git", "-C", g, "init", "-q"], check=True)
os.makedirs(os.path.join(g, "sub"))
assert ctx(os.path.join(g, "sub")).endswith("root-mem")
for bad in ("{not json", "", "[]", '{"cwd": 5}'):
    run(bad)
print("ok")

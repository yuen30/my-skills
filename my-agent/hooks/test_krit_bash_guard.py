#!/usr/bin/env python3
import json, os, subprocess, sys

guard = os.path.join(os.path.dirname(os.path.abspath(__file__)), "krit_bash_guard.py")


def run(stdin):
    return subprocess.run([sys.executable, guard], input=stdin, capture_output=True, text=True).returncode


def cmd(c):
    return run(json.dumps({"tool_input": {"command": c}}))


ALLOW = ["git diff", "git diff HEAD~1 -- a.md", "git show 9624d95 --stat", "git log --oneline -5",
         "git status --short", "grep -rn foo my-agent", "rg foo", "ls -la", "cat a.md | head -20",
         "wc -l a.md", "cd my-agent && git diff", 'grep -E "a|b" a.md', "git diff --no-ext-diff",
         'grep -rn "=>" src', 'rg "->"', "git log --grep=committee", "rg steel", "ls tee.txt", "ls *.md"]
BLOCK = ["echo x > f", "cat a >> b", "git diff --output=f", "git diff --outp=f", "git -c core.pager=sh diff",
         "rg --pre sh foo", "sed -i s/a/b/ f", "tee f", "ls $(touch x)", "ls `touch x`", "rm -rf x",
         "git commit -m x", "git checkout .", "python3 -c 'open(1)'", "git diff && rm x", "git difftool",
         "git diff --ext-diff", "ls |& rm x", "ls\nrm x", "FOO=1 ls", "cd a b", "ls; ", "cd /tmp; touch x",
         "git diff --out{put=/tmp/x,}", "git diff --${X:-output}=f", "git diff $'\\055\\055output=f'", "ls a#; touch f",
         "git -C x log", "git --git-dir=x log", "git diff --ext", "git show --textconv", "rg --hostname-bin=x foo",
         "git log -ofile", "rg -z foo", "rg -iz foo", "rg --search-zip foo", "ls a #x", "git diff --out*", "git diff 2>&1"]

for c in ALLOW:
    assert cmd(c) == 0, ("should allow", c)
for c in BLOCK:
    assert cmd(c) == 2, ("should block", c)
for bad in ("{not json", "", "{}", '{"tool_input": []}', '{"tool_input": {"command": 5}}'):
    assert run(bad) == 2, ("should block malformed", bad)
# internal error (not malformed input) must exit 2, not Python's default 1
crash = "import runpy, shlex; shlex.shlex = None; runpy.run_path(%r, run_name='__main__')" % guard
r = subprocess.run([sys.executable, "-c", crash], input='{"tool_input": {"command": "ls"}}', capture_output=True, text=True)
assert r.returncode == 2, ("internal error should exit 2", r.returncode, r.stderr)
print("ok")

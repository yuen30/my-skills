#!/usr/bin/env python3
"""Measure whether headless Claude Code routes a prompt to the expected persona subagent.

Ask design: all tools are disabled and the model is asked to answer PERSONA=<name>.
A first Agent/Task tool_use (if any) is a fallback signal and kills the process.
Never prints prompt text. Stdlib only.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

DEFAULT_CASES = str(Path.home() / ".agents/evals/routing/kept.jsonl")  # private data, keep out of the repo
DENIED = [
    "Bash", "Edit", "Write", "NotebookEdit", "WebFetch", "WebSearch", "Agent", "Task",
    "Glob", "Grep", "Read", "Skill",
    "mcp__claude-artifacts__*", "mcp__flock__*", "mcp__easel__*",
]
SUFFIX = ("\n\n---\nEVAL MODE: do not do the work and do not call any tool. Assume the relevant "
          "project is open in the current directory. Reply with only one line: PERSONA=<the persona "
          "subagent you would delegate this to first>, or PERSONA=none if you would handle it yourself.")
PERSONA_RE = re.compile(r"PERSONA\s*=\s*([a-z][\w:-]*)", re.I)
DELEGATE_TOOLS = ("Agent", "Task")


def scan_line(line, skills):
    """Return subagent_type if line holds a delegation tool_use, else None. Appends Skill names."""
    try:
        ev = json.loads(line)
    except ValueError:
        return None
    if not isinstance(ev, dict) or ev.get("type") != "assistant":
        return None
    for block in (ev.get("message") or {}).get("content") or []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        name, inp = block.get("name"), block.get("input") or {}
        if name == "Skill":
            skills.append(inp.get("skill") or inp.get("name") or "?")
        elif name in DELEGATE_TOOLS:
            return str(inp.get("subagent_type") or "general-purpose")
    return None


def parse_persona(text):
    """Return persona name from a PERSONA=<name> line; 'none' and no match give None."""
    m = PERSONA_RE.search(re.sub(r"[^\w\s=:-]", "", text or ""))
    name = m.group(1).lower() if m else None
    return None if name == "none" else name


def parse_stream(lines):
    skills, result = [], None
    for line in lines:
        got = scan_line(line, skills)
        if got is not None:
            return got, skills
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "result":
            result = ev.get("result")
    return parse_persona(result), skills


def run_case(prompt, timeout, model):
    cwd = tempfile.mkdtemp(prefix="routing-eval-")
    cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose",
           "--no-session-persistence", "--tools", "", "--disallowedTools", *DENIED]
    if model:
        cmd += ["--model", model]
    proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, start_new_session=True)

    def kill():
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # group already gone (macOS EPERM)
            pass

    timer = threading.Timer(timeout, kill)
    timer.start()
    try:
        proc.stdin.write(prompt + SUFFIX)
        proc.stdin.close()
        got, skills = parse_stream(proc.stdout)
    finally:
        timer.cancel()
        kill()
        proc.wait()
        shutil.rmtree(cwd, ignore_errors=True)
    return got, skills


def self_test():
    ev = lambda *blocks: json.dumps({"type": "assistant", "message": {"content": list(blocks)}})
    skill = {"type": "tool_use", "name": "Skill", "input": {"skill": "abe-framework"}}
    agent = {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "boy"}}
    text = {"type": "text", "text": "hi"}
    assert parse_stream(['{"type":"system"}', ev(skill), ev(agent)]) == ("boy", ["abe-framework"])
    res = lambda t: json.dumps({"type": "result", "result": t})
    assert parse_stream(["not json", ev(text), '{"type":"result"}']) == (None, [])
    assert parse_stream([ev(text), res("PERSONA=boy")]) == ("boy", [])
    assert parse_stream([res("`PERSONA=` \u2699\ufe0f `Boy`")]) == ("boy", [])
    assert parse_stream([res("PERSONA=none")]) == (None, [])
    assert parse_stream([res("PERSONA=caveman:cavecrew-investigator")]) == ("caveman:cavecrew-investigator", [])
    assert parse_stream([res("I would just do it.")]) == (None, [])
    assert accepted_personas("Boy") == ["boy"] and accepted_personas(["keng", "Safe"]) == ["keng", "safe"]
    assert judge("safe", ["keng", "safe"]) == "pass" and judge("boy", ["keng", "safe"]) == "fail"
    assert judge(None, ["boy"]) == "none" and judge(None, ["boy", "none"]) == "pass"
    print("self-test ok")


def accepted_personas(expected):
    """`expected_persona` is a name or a list of acceptable names; 'none' means Boss handles it."""
    return [p.lower() for p in ([expected] if isinstance(expected, str) else expected)]


def judge(got, accepted):
    # shortcut: got=None covers both PERSONA=none and an unparsable reply; record raw reply if that matters.
    if got is None:
        return "pass" if "none" in accepted else "none"
    return "pass" if got.lower() in accepted else "fail"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=DEFAULT_CASES)
    ap.add_argument("--ids")
    ap.add_argument("--model")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    ids = {int(i) for i in args.ids.split(",")} if args.ids else None
    rows = [json.loads(l) for l in Path(args.cases).read_text().splitlines() if l.strip()]
    rows = [r for r in rows if ids is None or r["id"] in ids]
    out = Path(args.out) if args.out else Path(args.cases).with_name("results.jsonl")

    stats = defaultdict(lambda: [0, 0])
    with out.open("w") as fh:
        for r in rows:
            accepted, start = accepted_personas(r["expected_persona"]), time.time()
            exp = "|".join(accepted)
            try:
                got, skills = run_case(r["prompt"], args.timeout, args.model)
                verdict = judge(got, accepted)
            except Exception as e:  # boundary: record and continue
                got, skills, verdict = None, [], "error"
                print(f"  error type={type(e).__name__}")
            secs = round(time.time() - start, 1)
            fh.write(json.dumps({"id": r["id"], "expected": exp, "got": got, "skills": skills,
                                 "verdict": verdict, "seconds": secs}) + "\n")
            fh.flush()
            stats[accepted[0]][1] += 1  # group by the primary (first) persona
            stats[accepted[0]][0] += verdict == "pass"
            print(f"id={r['id']} expected={exp} got={got} verdict={verdict} {secs}s")

    print(f"\n{'persona':<10}{'pass':>5}{'total':>7}")
    for p, (ok, n) in sorted(stats.items()):
        print(f"{p:<10}{ok:>5}{n:>7}")
    ok, n = sum(v[0] for v in stats.values()), sum(v[1] for v in stats.values())
    print(f"overall   {ok}/{n} = {ok / n:.1%}" if n else "no cases")


if __name__ == "__main__":
    main()

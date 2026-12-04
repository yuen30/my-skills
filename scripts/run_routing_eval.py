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
from collections import Counter, defaultdict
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
SKILLS_SUFFIX = ("\n\n---\nEVAL MODE: do not do the work and do not call any tool. Assume the relevant "
                 "project is open in the current directory. Reply with only one line: SKILLS=<comma-separated "
                 "names of the skills you would load before starting, exactly as listed in your Skills "
                 "section>, or SKILLS=none if you would load none.")
SKILLS_RE = re.compile(r"SKILLS\s*=([^\n]*)", re.I)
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
    """Return persona name from a PERSONA=<name> line ('none' is explicit); None if no match."""
    m = PERSONA_RE.search(re.sub(r"[^\w\s=:-]", "", text or ""))
    return m.group(1).lower() if m else None


def parse_skills(text):
    """Sorted lowercased skill names from a SKILLS=<a,b> line; ['none'] if explicit; None if no line."""
    m = SKILLS_RE.search(text or "")
    if not m:
        return None
    names = {re.sub(r"[^\w:-]", "", n).lower() for n in m.group(1).split(",")} - {""}
    return sorted(names) if names else None


def parse_stream(lines, parse=parse_persona):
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
    return parse(result), skills


def build_prompt(row, with_stack=False, with_context=False):
    hint = f"Project stack: {row['stack']}\n\n" if with_stack and row.get("stack") else ""
    ctx = row.get("context")
    if with_context and ctx:
        return f"{hint}Previous assistant message (for context):\n<<<\n{ctx}\n>>>\n\nUser message:\n{row['prompt']}"
    return hint + row["prompt"]


def run_case(prompt, timeout, model, agent=None):
    cwd = tempfile.mkdtemp(prefix="routing-eval-")
    cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose",
           "--no-session-persistence", "--tools", "", "--disallowedTools", *DENIED]
    if model:
        cmd += ["--model", model]
    if agent:  # skills mode: run as the case's primary persona
        cmd += ["--agent", agent]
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
        proc.stdin.write(prompt + (SKILLS_SUFFIX if agent else SUFFIX))
        proc.stdin.close()
        got, skills = parse_stream(proc.stdout, parse_skills if agent else parse_persona)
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
    assert parse_stream([res("PERSONA=none")]) == ("none", [])
    assert parse_stream([res("PERSONA=caveman:cavecrew-investigator")]) == ("caveman:cavecrew-investigator", [])
    assert parse_stream([res("I would just do it.")]) == (None, [])
    assert accepted_personas("Boy") == ["boy"] and accepted_personas(["keng", "Safe"]) == ["keng", "safe"]
    assert judge("safe", ["keng", "safe"]) == "pass" and judge("boy", ["keng", "safe"]) == "fail"
    assert judge("none", ["boy"]) == "fail" and judge("none", ["boy", "none"]) == "pass"
    assert judge(None, ["boy"]) == "unparsed" and judge(None, ["boy", "none"]) == "unparsed"
    assert majority(["a"]) == "a" and majority(["a", "b", "b"]) == "b"
    assert majority(["a", "b"]) == "a" and majority(["b", "a", "a", "b"]) == "a"  # tie: first to reach top count
    assert majority([None, "none", None]) is None
    assert parse_skills("SKILLS=b-skill, `A-skill`") == ["a-skill", "b-skill"]
    assert parse_skills("SKILLS=none") == ["none"] and parse_skills("`SKILLS=` \u2699\ufe0f none") == ["none"]
    assert parse_skills("I would load nothing") is None and parse_skills("SKILLS=") is None
    assert parse_skills("SKILLS=ponytail:ponytail-review") == ["ponytail:ponytail-review"]
    assert parse_stream([res("SKILLS=x,y")], parse_skills) == (["x", "y"], [])
    assert judge_skills(["a", "x"], ["x"]) == "pass" and judge_skills(["a"], ["x"]) == "fail"
    assert judge_skills(["none"], ["x", "none"]) == "pass" and judge_skills(["none"], ["x"]) == "fail"
    assert judge_skills(None, ["x"]) == "unparsed"
    r = {"prompt": "P", "context": "C", "stack": "S"}
    assert build_prompt(r) == "P" and build_prompt({"prompt": "P", "context": ""}, False, True) == "P"
    assert build_prompt(r, False, True) == "Previous assistant message (for context):\n<<<\nC\n>>>\n\nUser message:\nP"
    assert build_prompt(r, True, True).startswith("Project stack: S\n\nPrevious assistant")
    print("self-test ok")


def accepted_personas(expected):
    """`expected_persona` is a name or a list of acceptable names; 'none' means Boss handles it."""
    return [p.lower() for p in ([expected] if isinstance(expected, str) else expected)]


def majority(gots):
    """Most common answer; ties go to the first answer to reach the top count in run order."""
    top, seen = max(Counter(gots).values()), Counter()
    for g in gots:
        seen[g] += 1
        if seen[g] == top:
            return g


def judge(got, accepted):
    if got is None:
        return "unparsed"
    return "pass" if got.lower() in accepted else "fail"


def judge_skills(got, expected):
    if got is None:
        return "unparsed"
    return "pass" if any(g in expected for g in got) else "fail"


def primary_agent(accepted):
    """First persona name that is not 'none', or None."""
    return next((p for p in accepted if p != "none"), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=DEFAULT_CASES)
    ap.add_argument("--ids")
    ap.add_argument("--model")
    ap.add_argument("--out")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--target", choices=["persona", "skills"], default="persona")
    ap.add_argument("--with-stack", action="store_true", help="prefix each prompt with the case's `stack` field")
    ap.add_argument("--with-context", action="store_true", help="prepend the row's previous assistant message")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    ids = {int(i) for i in args.ids.split(",")} if args.ids else None
    rows = [json.loads(l) for l in Path(args.cases).read_text().splitlines() if l.strip()]
    rows = [r for r in rows if ids is None or r["id"] in ids]
    out = Path(args.out) if args.out else Path(args.cases).with_name("results.jsonl")

    skills_mode = args.target == "skills"
    stats, unstable, total_extras = defaultdict(lambda: [0, 0]), 0, 0
    with out.open("w") as fh:
        for r in rows:
            accepted, start = accepted_personas(r["expected_persona"]), time.time()
            exp = "|".join(accepted)
            agent = primary_agent(accepted) if skills_mode else None
            if skills_mode and agent is None:
                fh.write(json.dumps({"id": r["id"], "expected": exp, "verdict": "skipped"}) + "\n")
                print(f"id={r['id']} verdict=skipped")
                continue
            exp_skills = [s.lower() for s in r.get("expected_skills") or []]
            gots, skills, errors = [], [], 0
            for _ in range(args.runs):
                try:
                    g, skills = run_case(build_prompt(r, args.with_stack, args.with_context), args.timeout, args.model, agent)
                except Exception as e:  # boundary: record and continue
                    g, errors = None, errors + 1
                    print(f"  error type={type(e).__name__}")
                gots.append(tuple(g) if skills_mode and g else g)
            got = majority(gots)
            agree = gots.count(got)
            if skills_mode:
                got = list(got) if got else got
                gots = [list(g) if g else g for g in gots]
                verdict = "error" if errors == args.runs else judge_skills(got, exp_skills)
                extras = [g for g in got or [] if g != "none" and g not in exp_skills]
                total_extras += len(extras)
            else:
                verdict = "error" if errors == args.runs else judge(got, accepted)
            unstable += agree < args.runs
            secs = round(time.time() - start, 1)
            row = {"id": r["id"], "expected": exp, "got": got, "gots": gots,
                   "agree": agree, "skills": skills, "verdict": verdict, "seconds": secs}
            if skills_mode:
                row.update(expected_skills=exp_skills, extras=extras)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            stats[accepted[0]][1] += 1  # group by the primary (first) persona
            stats[accepted[0]][0] += verdict == "pass"
            print(f"id={r['id']} expected={exp}{' skills=' + ','.join(exp_skills) if skills_mode else ''} got={got} agree={agree}/{args.runs} verdict={verdict} {secs}s")

    print(f"\n{'persona':<10}{'pass':>5}{'total':>7}")
    for p, (ok, n) in sorted(stats.items()):
        print(f"{p:<10}{ok:>5}{n:>7}")
    ok, n = sum(v[0] for v in stats.values()), sum(v[1] for v in stats.values())
    print(f"overall   {ok}/{n} = {ok / n:.1%}" if n else "no cases")
    print(f"unstable (agree < {args.runs}): {unstable}")
    if skills_mode:
        print(f"extras total: {total_extras}")


if __name__ == "__main__":
    main()

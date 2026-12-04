#!/usr/bin/env python3
"""Extract routing eval cases (persona/skill use per user prompt) from Claude Code transcripts."""
import argparse, collections, json, re, sys
from pathlib import Path

DEFAULT_OUT = str(Path.home() / ".agents/evals/routing/cases.jsonl")  # private data, keep out of the repo
SKIP_PREFIX = ("<system-reminder", "<command-", "<local-command", "<bash-", "<task-notification",
               "<user-prompt-submit-hook", "Caveat: The messages below")
SKILL_PATH = re.compile(r"/skills/([^/]+)/SKILL\.md$")


def user_text(ev):
    """Real user prompt text, or None for tool_result/injected/empty messages."""
    if ev.get("isMeta"):
        return None
    c = (ev.get("message") or {}).get("content")
    if isinstance(c, list):
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(c, str) or not c.strip():
        return None
    t = c.strip()
    return None if t.startswith(SKIP_PREFIX) else t


def uses(ev):
    """(personas, skills) from tool_use blocks of an assistant event."""
    c = (ev.get("message") or {}).get("content")
    p, s = [], []
    for b in c if isinstance(c, list) else []:
        if not isinstance(b, dict) or b.get("type") != "tool_use":
            continue
        inp = b.get("input") or {}
        n = b.get("name")
        if n in ("Agent", "Task") and inp.get("subagent_type"):
            p.append(inp["subagent_type"])
        elif n == "Skill" and inp.get("skill"):
            s.append(inp["skill"])
        elif n == "Read":
            m = SKILL_PATH.search(str(inp.get("file_path", "")))
            if m:
                s.append(m.group(1))
    return p, s


def assistant_text(ev):
    c = (ev.get("message") or {}).get("content")
    if isinstance(c, str):
        return [c] if c.strip() else []
    return [b["text"] for b in c if isinstance(b, dict) and b.get("type") == "text" and (b.get("text") or "").strip()] \
        if isinstance(c, list) else []


def cases_from_lines(lines, fname):
    cur = None
    last_text, run, in_run = "", [], False  # last_text = final visible reply of the previous assistant turn

    def flush():
        if cur and (cur["personas"] or cur["skills"]):
            return {**cur, "personas": list(dict.fromkeys(cur["personas"])),
                    "skills": list(dict.fromkeys(cur["skills"]))}

    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        t = ev.get("type")
        if t == "user":
            in_run = False
            txt = user_text(ev)
            if txt is None:
                continue
            out = flush()
            if out:
                yield out
            cur = {"file": fname, "session_id": ev.get("sessionId"), "timestamp": ev.get("timestamp"),
                   "sidechain": bool(ev.get("isSidechain")), "prompt": txt[:2000],
                   "context": last_text[-2000:], "personas": [], "skills": []}
            last_text = ""
        elif t == "assistant":
            if not in_run:
                run, in_run = [], True
            run += assistant_text(ev)
            if run:
                last_text = "\n".join(run)
            if cur is not None:
                p, s = uses(ev)
                cur["personas"] += p
                cur["skills"] += s
    out = flush()
    if out:
        yield out


def self_test():
    def L(o): return json.dumps(o)
    tu = lambda n, i: {"type": "tool_use", "name": n, "input": i}
    lines = [
        L({"type": "user", "sessionId": "s1", "timestamp": "t", "message": {"content": "do thing"}}),
        L({"type": "user", "message": {"content": "<system-reminder>x</system-reminder>"}}),
        "not json{",
        L({"type": "assistant", "message": {"content": [tu("Agent", {"subagent_type": "boy"}),
                                                        tu("Skill", {"skill": "abe-data"})]}}),
        L({"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}),
        L({"type": "assistant", "message": {"content": [
            tu("Read", {"file_path": "/h/.claude/skills/ci-cd/SKILL.md"}), tu("Agent", {"subagent_type": "boy"})]}}),
        L({"type": "user", "message": {"content": [{"type": "text", "text": "no tools here"}]}}),
    ]
    got = list(cases_from_lines(lines, "f"))
    assert len(got) == 1, got
    c = got[0]
    assert c["personas"] == ["boy"] and c["skills"] == ["abe-data", "ci-cd"], c
    assert c["prompt"] == "do thing" and c["session_id"] == "s1" and c["sidechain"] is False
    lines = [
        L({"type": "assistant", "message": {"content": [{"type": "text", "text": "Plan: 1) API 2) UI"}]}}),
        L({"type": "user", "message": {"content": "do 1 and 2"}}),
        L({"type": "assistant", "message": {"content": [tu("Skill", {"skill": "x"})]}}),
    ]
    got = list(cases_from_lines(lines, "f"))
    assert len(got) == 1 and got[0]["context"].endswith("2) UI"), got
    assert c["context"] == ""
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--root", default="~/.claude/projects")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    root = Path(a.root).expanduser()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    n, pc, sc = 0, collections.Counter(), collections.Counter()
    with out.open("w", encoding="utf-8") as w:
        for f in sorted(root.rglob("*.jsonl")):
            try:
                with f.open(encoding="utf-8", errors="replace") as fh:
                    for c in cases_from_lines(fh, str(f)):
                        w.write(json.dumps(c, ensure_ascii=False) + "\n")
                        n += 1
                        pc.update(c["personas"])
                        sc.update(c["skills"])
            except OSError as e:
                print(f"skip {f}: {e}", file=sys.stderr)
    print(f"cases: {n}\nout: {out}")
    print("personas:", dict(pc.most_common()))
    print("skills:", dict(sc.most_common()))


if __name__ == "__main__":
    main()

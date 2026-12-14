#!/usr/bin/env python3
# Krit read-only Bash guard: allowlist, fail closed. Exit 0 = allow, exit 2 = block (stderr shown to model).
# Attached only via the `hooks:` frontmatter of my-agent/agents/krit.md (subagent-scoped), not globally.
import json, shlex, sys

GIT_OK = {"diff", "show", "log", "status", "blame"}
CMD_OK = {"grep", "rg", "ls", "cat", "head", "wc"}
OPS = {"&&", "||", ";", "|", "&"}
# git accepts abbreviated long options, so match by prefix of these.
GIT_BAD = ("--output", "--ext-diff", "--textconv")
RG_BAD = ("--pre", "--hostname-bin", "--search-zip")


def block(why):
    print("krit_bash_guard: blocked: " + why, file=sys.stderr)
    sys.exit(2)


def check(seg):
    w = seg[0]
    if w == "cd":  # cd only changes cwd, writes nothing; allow exactly one path arg
        if len(seg) != 2:
            block("cd takes exactly one path")
        return
    if w not in CMD_OK | {"git"}:
        block("command not allowed: " + w)
    if w == "git":
        if len(seg) < 2 or seg[1] not in GIT_OK:
            block("git subcommand not allowed (diff/show/log/status/blame only)")
        for t in seg[2:]:
            name = t.split("=")[0]
            if t.startswith("-o") or (t.startswith("--") and len(name) > 2 and any(b.startswith(name) for b in GIT_BAD)):
                block("git option not allowed: " + t)
    if w == "rg" and any(t.startswith(RG_BAD) or (t[:1] == "-" and t[1:2] != "-" and "z" in t) for t in seg[1:]):
        block("rg --pre/--hostname-bin/-z/--search-zip not allowed")  # -z (also in clusters like -iz) runs decompressors
    # A glob in an option could expand to a --output=... filename; block it. Globs in non-option words stay allowed.
    if any(t[:1] == "-" and any(c in t for c in "*?[") for t in seg[1:]):
        block("glob characters not allowed in options")


def run():
    try:
        cmd = json.load(sys.stdin)["tool_input"]["command"]
        if not isinstance(cmd, str):
            raise TypeError
    except Exception:
        block("malformed hook input")
    # $ { } \\ block variable/brace/escape expansion that could build options; # blocks comments (hides a following command).
    # Unquoted > < are rejected by the lexer below; tee is not allowlisted. Cost: quoted regexes with $ { } # are refused.
    for bad in ("<(", "$", "`", "{", "}", "\\", "#", "\n", "\r"):
        if bad in cmd:
            block("forbidden syntax: " + repr(bad))
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""  # shlex would treat mid-word # as a comment; the shell does not
        toks = list(lex)
    except ValueError:
        block("unparseable command")
    seg = []
    for t in toks + [";"]:
        if t in OPS:
            if not seg:
                block("empty command segment")
            check(seg)
            seg = []
        elif set(t) <= set("();<>|&"):
            block("shell operator not allowed: " + t)  # catches |&, ;;, (, <
        else:
            seg.append(t)
    sys.exit(0)


def main():
    try:
        sys.stderr.reconfigure(errors="replace")
        run()
    except SystemExit:
        raise
    except BaseException as e:  # Claude Code only blocks on exit 2; any other code (e.g. 1) would fail open
        block("internal error: " + type(e).__name__)


main()

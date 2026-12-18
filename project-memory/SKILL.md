---
name: project-memory
description: Records what is being worked on, how far it has got, the user's answers to ask-first rules (DECISIONS.md), and reusable project knowledge as project skills (.agents/skills/), stored inside each project, so the next session resumes without re-deriving, re-asking, or repeating mistakes. Use when starting, pausing, or finishing multi-step work in a project, when asked where work stands, before asking the user a project-level question, or when a gotcha is found or the user corrects the agent.
---

# Project Memory

Keep a short, current note of **what is being worked on and how far it has got**, plus decisions and reusable learnings, inside the project itself. Not a backup, not a preference store.

## Location

```
<project-root>/.agents/memory/MEMORY.md          # index: one line per task
<project-root>/.agents/memory/DECISIONS.md       # answers to ask-first rules, per project
<project-root>/.agents/memory/archive.md         # done tasks, one line each; not read by default
<project-root>/.agents/memory/<task>_progress.md # one file per task
<project-root>/.agents/skills/<topic>/SKILL.md   # project skills: reusable lessons, one folder per topic
```

Create the folders on first use. Commit them with the project's own repo, never to my-skills.

## Read — at the start of non-trivial work

1. Read `MEMORY.md`; open only the progress file(s) relevant to the request.
2. Open the project skill(s) whose description matches the task. Claude: the SessionStart hook lists them (name, description, path). Codex/opencode: list `.agents/skills/` yourself.
3. Check it is still true: compare with `git log --oneline -10` and `git status --short`. If the code moved on, trust git and fix the note.
4. Tell the user in one line what you are resuming from. Do not redo steps marked done.

## Write — when any of these happens

- A step or milestone of the task is finished.
- Work pauses or the session is about to end with work unfinished.
- A blocker or a decision that changes the plan appears.

## Decisions — ask once per project

Skills say "ask the user" for project-level choices. Before asking, read `DECISIONS.md`:

- Answer recorded: use it, say "using recorded decision: <key>", do not ask again.
- Missing: ask, then add the answer with the date right away.
- The user changes an answer: update the line. Never change an answer without the user saying so.
- Only project-wide choices go here; a one-off answer for a single task stays in its progress file.

```markdown
# Decisions
- company: TOA | Captain                      (abe-ui colors) — <YYYY-MM-DD>
- primary_key: ULID | UUID                    (abe-data) — <date>
- document_numbers: yes | no; format <e.g. REC+YYMM+SEQ> (abe-data) — <date>
- vat_rounding: per line | per document       (thai-business) — <date>
- fiscal_year_start: <month>                  (thai-business) — <date>
- date_era: ค.ศ. | พ.ศ.                         (frontend-conventions) — <date>
- log_retention: <days>                       (ci-cd operations) — <date>
- rpo_rto: <values>                           (ci-cd operations) — <date>
```

Add other keys the same way (`key: answer (source rule) — date`).

## Project skills — reusable project knowledge

Progress says where work stands; DECISIONS holds answers; project skills hold lessons that stay true for later tasks: gotchas, correct build/test commands, conventions, mistakes not to repeat, user corrections.

- Layout: `<project>/.agents/skills/<topic>/SKILL.md`, one folder per topic in kebab-case (`build-and-test`, `billing-rules`). Frontmatter: `name` (same as the folder) and `description` (what it covers and when to use it; one line, max ~300 chars, because the hook cuts there; the hook shows only these two fields).
- Prefer about 10 broad topics or fewer; merge before creating a new one.
- Body: short rules, one line per lesson (~200 chars max), ~100 lines max per skill. Line format: `- YYYY-MM-DD <lesson> (<where it applies>)`.
- Owner: Boss adds or updates lines in an existing topic skill from the personas' `Learnings:` lines. A new topic skill or a restructuring goes to Note (boss.md step 9). In Codex/opencode the single agent does both.
- Bar: only lessons reusable beyond this task. Task-specific facts go in the progress file.
- Write when: a gotcha is found; a non-obvious root cause is fixed; a command differs from the obvious one; the user corrects the agent. Record user corrections and gotchas even on trivial work.
- Add to an existing topic skill rather than creating a new one; merge duplicates; prune stale lines.
- A lesson that held 3+ times, or is a hard rule: promote it to the project's `CLAUDE.md`/`AGENTS.md` and delete it from the skill.
- Never store secrets, tokens, or credentials.

## Progress file template

```markdown
# <Task name>
Status: in-progress | blocked | done — updated <YYYY-MM-DD>

## Goal
<one or two lines>

## Done
- <step> (<commit sha or file>)

## Now
- <what is in flight right now>

## Next
- <next concrete step>

## Blockers / Decisions
- <only if any>
```

Index line in `MEMORY.md`:

```markdown
- [<Task name>](<task>_progress.md) — <status>: <one-line where it stands>
```

## Rules

- Write all memory files (`MEMORY.md`, progress files, `archive.md`, `DECISIONS.md`, project skills) in English to save tokens, even when the user chats in Thai. Keep Thai data verbatim (names, document text, values such as ค.ศ./พ.ศ.).
- Keep each progress file under ~40 lines. Rewrite stale lines; do not append history.
- Record facts that are expensive to re-discover (what is done, where, what is next). Do not paste code, diffs, or logs.
- When a task is done: set `Status: done`, keep a one-line summary in the index, delete the details once no longer useful.
- When `MEMORY.md` passes ~30 lines, move done-task lines to `archive.md` as `- <YYYY-MM-DD> <Task name> — <one-line result> (<commit sha>)` and delete their progress files; git holds the details.
- Read `archive.md` only when the user asks about past work or a new task builds on an archived one. Do not load it at session start.
- `DECISIONS.md` keeps no history: each line carries its date and changes only when the user says so.
- One task per file; name it `<task>_progress.md` in snake_case.

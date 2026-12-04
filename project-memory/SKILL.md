---
name: project-memory
description: Records what is being worked on, how far it has got, and the user's answers to ask-first rules (DECISIONS.md), stored inside each project, so the next session resumes without re-deriving or re-asking. Use when starting, pausing, or finishing multi-step work in a project, when asked where work stands, or before asking the user a project-level question.
---

# Project Memory — Work Progress per Project

Keep a short, current note of **what is being worked on and how far it has got**, inside the project itself. Not a backup, not a preference store.

## Location

```
<project-root>/.agents/memory/MEMORY.md          # index: one line per task
<project-root>/.agents/memory/DECISIONS.md       # answers to ask-first rules, per project
<project-root>/.agents/memory/archive.md         # done tasks, one line each; not read by default
<project-root>/.agents/memory/<task>_progress.md # one file per task
```

Create the folder on first use. Commit it with the project's own repo, never to my-skills.

## Read — at the start of non-trivial work

1. Read `MEMORY.md`; open only the progress file(s) relevant to the request.
2. Check it is still true: compare with `git log --oneline -10` and `git status --short`. If the code moved on, trust git and fix the note.
3. Tell the user in one line what you are resuming from. Do not redo steps marked done.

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

- Write all memory files (`MEMORY.md`, progress files, `archive.md`, `DECISIONS.md`) in English to save tokens, even when the user chats in Thai. Keep Thai data verbatim (names, document text, values such as ค.ศ./พ.ศ.).
- Keep each progress file under ~40 lines. Rewrite stale lines; do not append history.
- Record facts that are expensive to re-discover (what is done, where, what is next). Do not paste code, diffs, or logs.
- When a task is done: set `Status: done`, keep a one-line summary in the index, delete the details once no longer useful.
- When `MEMORY.md` passes ~30 lines, move done-task lines to `archive.md` as `- <YYYY-MM-DD> <Task name> — <one-line result> (<commit sha>)` and delete their progress files; git holds the details.
- Read `archive.md` only when the user asks about past work or a new task builds on an archived one. Do not load it at session start.
- `DECISIONS.md` keeps no history: each line carries its date and changes only when the user says so.
- One task per file; name it `<task>_progress.md` in snake_case.

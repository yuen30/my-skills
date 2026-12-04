# Persona routing eval
Status: in progress — updated 2026-12-04

## Goal
Measure whether Boss delegates a user prompt to the right persona, using real prompts from Claude transcripts.

## Done
- scripts/extract_cases.py: pulls prompt → personas/skills cases from ~/.claude/projects/*.jsonl (300 cases; --self-test).
- scripts/run_routing_eval.py: headless `claude -p --tools ""` in an empty temp dir; prompt suffix asks for `PERSONA=<name>`; expected_persona may be a list, "none" = Boss handles it (--self-test).
- Empty-dir delegation design failed: Boss inspected the empty dir and answered itself. Ask design works.
- 30 curated cases (main-session, single persona). Run 1: 20/30; after relabeling ambiguous cases: 26/30.
- Docs split rule (Boss step 9, Note scope, commit 4242f84): doc cases 12/12 to Note over 3 runs; full run 29/30, no non-doc case pulled to Note.
- --runs N majority vote + `unparsed` verdict (commit f021b96). 30 cases x 3 runs: 29/30, 4 unstable (#14, #34, #39, #46); doc cases incl. #17 now 3/3 Note.
- Investigator rule (Boss step 3): investigator only locates code; judgement goes to the owning persona even when read-only (security risk assessment to Safe). #39 went from none/investigator/safe to safe 3/3; cases 9, 12, 14, 38, 40 unchanged.
- Toey writes test code incl. e2e/Playwright, never feature code; Claude toey.md gained Write/Edit (commit 65becef). #46 went from toey/none/note to toey 3/3.
- Full 30x3 after both rules: 29/30, 2 unstable; #17 schema doc regressed to keng 3/3 (judgement rule read schema as Keng's). Fix (commit 0814e9f): writing a doc is not judgement; domain docs (schema/ERD, API) go to Note. Rerun of 9 doc/keng/safe cases x3: 9/9, #17 note 3/3.

## Open
- Cases and results live in ~/.agents/evals/routing/ (kept.jsonl = current labels, kept.v1.jsonl = original labels, cases.jsonl = all 300 raw cases); private data, keep out of the repo. Script defaults point there.
- Use --runs 3 before trusting a change; single runs vary.
- No full 30x3 run since commit 0814e9f (only 9 affected cases). #39 safe 2/3, #24 note 2/3 in the last full run.
- Run ./install.sh so codex/opencode Toey live copies match the repo.
- Skill selection is not measured (too few skill loads in transcripts, most for removed skills).

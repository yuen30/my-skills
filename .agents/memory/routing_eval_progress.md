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
- Full 30x3 after commit 0977a53: 29/30; #46 split none/note/none, relabeled toey|none|note (ambiguous prompt).
- Skill-selection mode (commit b008688): `--target skills` runs as the expected persona (`--agent`), asks `SKILLS=...`, any-of `expected_skills`, counts extras; `--with-stack` prefixes the real project stack (from transcript cwd). Labels are Boss's judgement.
- abe-framework covers Laravel and Filament too, so it is a valid load on Laravel and Next.js cases.
- Stack hints did not cut needless loads (25 -> 27), so the cause was persona wording, not the empty-dir eval.
- project-memory only for decisions/multi-session progress (Boss unchanged), Oat Docker skills only for Dockerfile/compose/containers (commit 0977a53): needless loads 19 -> 7, project-memory 11 -> 0, skills 28/30.

## Open
- Cases and results live in ~/.agents/evals/routing/ (kept.jsonl = current labels, kept.v1.jsonl = original labels, cases.jsonl = all 300 raw cases); private data, keep out of the repo. Script defaults point there.
- Use --runs 3 before trusting a change; single runs vary.
- Oat still loads ci-cd (#31 logging) and docker-build-strategies (#32 install script) on non-CI/Docker tasks.
- 11 of 30 skill cases unstable across 3 runs.

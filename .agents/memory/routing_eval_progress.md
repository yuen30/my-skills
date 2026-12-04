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

## Open
- Cases live only in scratchpad (kept.jsonl, kept.v1.jsonl = original labels); private data, keep out of the repo. Move them somewhere durable to rerun.
- Results vary run to run (3 strict cases flipped once); score each case over 3 runs before trusting a change.
- #17 schema markdown: Note 3 of 4 runs, Keng once (Keng/Note overlap).
- Runner cannot tell `PERSONA=none` from an unparsable reply.
- Skill selection is not measured (too few skill loads in transcripts, most for removed skills).
- Run ./install.sh so codex/opencode live copies match the repo.

# Project memory write + project skills
Status: in progress — updated 2026-12-18

## Goal
Make personas actually record project-memory at the end of work, load it at session start, and keep reusable per-project lessons.

## Done
- Root cause: persona prompts only read project-memory; commit 0977a53 narrowed loads, and no step wrote at the end. Fix: Boss step 7, dev-loop §5, Codex/opencode AGENTS.md write .agents/memory/ before the final report (commit 1c36dff).
- SessionStart hook my-agent/hooks/session_memory.py injects MEMORY.md; install.sh registers it in ~/.claude/settings.json via my-agent/scripts/register_session_hook.py (idempotent, .bak, atomic) (commit 1c36dff).
- LEARNINGS.md design dropped by the user in favor of tool-neutral project skills `<project>/.agents/skills/<topic>/SKILL.md`. Personas end summaries with a `Learnings:` line; Boss merges into an existing topic, Note creates new topics. Hook lists project skills (name, description, path) because Claude Code only discovers .claude/skills (commit 4fcc5e5).

## Next
- Confirm in a new Claude Code session that SessionStart additionalContext shows MEMORY.md and the project skills list.
- Not verified: Codex/opencode native discovery of .agents/skills; routing eval impact of the new end-of-work step.

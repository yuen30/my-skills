# Project memory write + project skills
Status: in progress — updated 2026-12-18 (late)

## Goal
Make personas actually record project-memory at the end of work, load it at session start, and keep reusable per-project lessons.

## Done
- Root cause: persona prompts only read project-memory; commit 0977a53 narrowed loads, and no step wrote at the end. Fix: Boss step 7, dev-loop §5, Codex/opencode AGENTS.md write .agents/memory/ before the final report (commit 1c36dff).
- SessionStart hook my-agent/hooks/session_memory.py injects MEMORY.md; install.sh registers it in ~/.claude/settings.json via my-agent/scripts/register_session_hook.py (idempotent, .bak, atomic) (commit 1c36dff).
- LEARNINGS.md design dropped by the user in favor of tool-neutral project skills `<project>/.agents/skills/<topic>/SKILL.md`. Personas end summaries with a `Learnings:` line; Boss merges into an existing topic, Note creates new topics. Hook lists project skills (name, description, path) because Claude Code only discovers .claude/skills (commit 4fcc5e5).
- install.sh auto-adds token-optimizer-opencode to the opencode config (register_opencode_plugin.py); both register scripts keep file mode, write through symlinks, never replace a dangling link (commit a75af8a).
- README fully Thai, terminal SVGs from real output, Mermaid dev-loop flow; release v1.0.0 with CHANGELOG, repo description and topics (commits 68f0971, 684847a).
- Issue-first workflow: Note opens a labeled Thai issue after plan approval, commits carry Refs #N, Note comments and closes after verification (commit cda04c4, issue #33). /ship uses the session attribution line (bb3b758).
- First project skill: .agents/skills/repo-maintenance/SKILL.md holds this repo's reusable lessons.

## Next
- Confirm in a new Claude Code session that SessionStart additionalContext shows MEMORY.md and the project skills list.
- Not verified: Codex/opencode native discovery of .agents/skills; opencode loading token-optimizer-opencode (no opencode binary here); GitHub rendering of the README Mermaid/SVGs; routing eval impact of the new end-of-work step.

---
name: repo-maintenance
description: Gotchas for maintaining the my-skills repo: editing skills, persona prompts, README, install.sh, hooks, SVG/Mermaid docs, and releases. Use before changing any file in this repo or running its checks.
---

# Repo maintenance (my-skills)

Lessons from past work on this repo. Check them before editing.

## Checks and commits

- 2026-12-18 scripts/check.py flags backticked bare words on lines that mention "skill" in persona docs as unknown skill refs; write plain text instead (my-agent/agents/*.md)
- 2026-12-18 pre-commit check.py fails on untracked files in skill folders; git add new skill files before committing (any skill folder)
- 2026-12-18 check.py only warns on live copy drift; run ./install.sh to sync ~/.claude, ~/.codex, ~/.config/opencode (install)
- 2026-12-18 Krit's PreToolUse Bash guard blocks python3 (allowlist is read-only commands); run tests through Toey or Boss (my-agent/agents/krit.md)

## Skills and links

- 2026-12-18 install.sh discovers */SKILL.md dynamically, so README skill tables drift silently; check every skill folder when syncing README (README.md, install.sh)
- 2026-12-18 relative links in a SKILL.md resolve from the skill folder (dev-loop/ uses ../my-agent/...), not the repo root (any SKILL.md)
- 2026-12-18 reference persona rules by name, not step number, so renumbering does not break pointers (my-agent/agents/*.md)

## README and Mermaid

- 2026-12-18 Mermaid in README: quote every label (Thai text), write # as #35; and never change node ids (README.md Dev Loop Flow)
- 2026-12-18 qlmanage crops wide SVGs and collapses spaces; check SVGs with headless Chrome, and use NBSP for spaces in SVG text (docs/images/*.svg)

## Releases

- 2026-12-18 first-release CHANGELOG: group highlights from git log by theme, do not list every commit (CHANGELOG.md)

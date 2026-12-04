---
name: my-agent
description: Backs up and restores Claude Code personas (~/.claude/agents), plus Codex CLI and opencode persona configs. Use when restoring or syncing personas after a machine reset, or when parking or unparking a persona.
---

# my-agent: Persona Backup and Restore

`<repo>` below means the root of this `my-skills` clone.

Backs up Claude Code personas (`my-agent/agents/`, parked ones in `my-agent/agents-disabled/`), plus Codex CLI and opencode configs. Restore (Claude Code, plus Codex/opencode if installed): `cd <repo> && ./install.sh`, then start a new session.

## Roster and skills

- Roster, scopes and model tiers: [PERSONAS_TABLE.md](PERSONAS_TABLE.md). The frontmatter in each persona file is the source of truth.
- Each persona file names the skills it loads in its `## Skills` section.
- After install, run `python3 my-agent/scripts/check_installed.py` to confirm every skill those personas name is available (exit 1 lists the missing ones). A missing skill only means that persona loads without its context.

## Slash commands

The `/ship` slash command is backed up at `my-agent/commands/ship.md` and restored by `install.sh` to `~/.claude/commands/`.

## Park and unpark a persona

Parked personas live in `~/.claude/agents-disabled/` so Claude Code does not load them.

```bash
mv ~/.claude/agents/<name>.md ~/.claude/agents-disabled/      # park
mv ~/.claude/agents-disabled/<name>.md ~/.claude/agents/      # unpark
```

Start a new session afterwards. To make it permanent in the backup, move the file between `my-agent/agents/` and `my-agent/agents-disabled/` in the repo and update the `## Personas` table in `~/.claude/CLAUDE.md`.

Full restore for Codex CLI and opencode, what each path maps to, and backup maintenance: [references/restore.md](references/restore.md)

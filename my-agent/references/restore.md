# my-agent: Restore, Codex/opencode, and Maintenance

Detail for the my-agent backup. Read on demand; the core steps are in SKILL.md.

## What it backs up

| Platform | Repo path | Live location | Restored by |
|---|---|---|---|
| Claude Code, 11 active personas | `my-agent/agents/*.md` | `~/.claude/agents/` | `install.sh` |
| Claude Code, 4 parked personas | `my-agent/agents-disabled/*.md` | `~/.claude/agents-disabled/` | `install.sh` |
| Codex CLI (one unified file) | `my-agent/codex/AGENTS.md` | `~/.codex/AGENTS.md` and `~/.agents/agents/AGENTS.md` (keep identical) | `install.sh` via `restore_personas.sh` |
| Claude Code slash commands | `my-agent/commands/*.md` | `~/.claude/commands/` | `install.sh` |
| Claude Code persona hooks (Krit Bash guard; tests excluded) | `my-agent/hooks/*.py` | `~/.claude/hooks/` | `install.sh` |
| opencode | `my-agent/opencode/AGENTS.md`, `my-agent/opencode/agents/*.md` | `~/.config/opencode/` | `install.sh` via `restore_personas.sh` |

- Active: boss, art, boy, toey, krit, oat, keng, joy, safe, poo, note.
- Parked: nine, fah, bank, khun-abe. Never activated by `install.sh`.
- opencode mirror has the 10 active personas (Boss is the orchestrator in `AGENTS.md`, so it has no agent file), the 3 parked ones (`nine`, `fah`, `bank`, with `disable: true`), plus 3 cavecrew helpers (`cavecrew-builder`, `-investigator`, `-reviewer`). It is a reference, not a copy of the Claude set.
- `PERSONAS_TABLE.md`: roster and scopes; frontmatter in `agents/` and `agents-disabled/` is authoritative for model tiers.

## Restore

### Claude Code (skills and personas)

```bash
cd <repo> && ./install.sh
```

- Skills: each `<repo>/*/SKILL.md` folder replaces `~/.agents/skills/<name>/` and `~/.claude/skills/<name>` becomes a symlink to it; stale entries are pruned from both via the manifest `~/.claude/skills/.my-skills-installed`.
- Personas: `my-agent/agents/*.md` goes to `~/.claude/agents/`; `my-agent/agents-disabled/*.md` goes to `~/.claude/agents-disabled/`.
- Safe to re-run. Start a new Claude Code session afterwards; agents are scanned at startup.
- Persona files are overwritten: copy local edits in `~/.claude/agents/` back into the repo before restoring.

Verify:

```bash
ls ~/.claude/agents          # 11 files
ls ~/.claude/agents-disabled # 4 files
```

### Codex CLI and opencode

`install.sh` runs `my-agent/scripts/restore_personas.sh --force`, which restores each tool only if it is on PATH or its config dir exists (else prints "skip ..."). Force targets with `restore_personas.sh codex opencode`. Missing files are created, identical ones untouched. A differing live file is overwritten: `install.sh` passes `--force`, which saves `<file>.bak` first (slash commands in `~/.claude/commands/` get the same treatment). Run `restore_personas.sh` without `--force` to skip differing files instead. Files not in the repo are never deleted. Restart opencode afterwards.

Manual fallback:

```bash
mkdir -p ~/.codex ~/.agents/agents ~/.config/opencode/agents
cp <repo>/my-agent/codex/AGENTS.md ~/.codex/AGENTS.md
cp <repo>/my-agent/codex/AGENTS.md ~/.agents/agents/AGENTS.md
cp <repo>/my-agent/opencode/AGENTS.md ~/.config/opencode/AGENTS.md
cp <repo>/my-agent/opencode/agents/*.md ~/.config/opencode/agents/   # 16 files
```

## Keeping the backup current

After editing a live persona or config, copy it back into the repo and commit:

```bash
cp ~/.claude/agents/<name>.md <repo>/my-agent/agents/<name>.md
cp ~/.codex/AGENTS.md <repo>/my-agent/codex/AGENTS.md              # then sync ~/.agents/agents/AGENTS.md
cp ~/.config/opencode/AGENTS.md <repo>/my-agent/opencode/AGENTS.md
cp ~/.config/opencode/agents/*.md <repo>/my-agent/opencode/agents/
```

Parked personas: copy from `~/.claude/agents-disabled/` into `my-agent/agents-disabled/`.

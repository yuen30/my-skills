#!/usr/bin/env bash
#
# install.sh - Restore Claude Code skills + persona agents from this repo backup
#              onto a fresh machine (or after an OS reset).
#
# Scope: Claude Code skills + personas, then (via my-agent/scripts/restore_personas.sh)
#   Codex (~/.codex, ~/.agents/agents) and opencode (~/.config/opencode) personas,
#   each only if that tool is installed. A differing live file is overwritten; the old one is kept as <file>.bak.
#
# Skills layout: canonical copy in ~/.agents/skills/<name> (also read by Codex /
#   `npx skills`); ~/.claude/skills/<name> is a relative symlink to it.
#   Only names this repo owns (or owned, per manifest) are touched.
#
# Idempotent: safe to re-run any time; always converges to the same state.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- UI helpers (colors only on a TTY with NO_COLOR unset) ---
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  C_B=$'\033[1m' C_D=$'\033[2m' C_R=$'\033[0m'
  C_CY=$'\033[36m' C_GR=$'\033[32m' C_YE=$'\033[33m' C_RE=$'\033[31m'
else
  C_B="" C_D="" C_R="" C_CY="" C_GR="" C_YE="" C_RE=""
fi
TOTAL_STEPS=10
STEP_N=0
step() { STEP_N=$((STEP_N + 1)); printf '\n%s[%d/%d]%s %s%s%s\n' "$C_CY$C_B" "$STEP_N" "$TOTAL_STEPS" "$C_R" "$C_B" "$*" "$C_R"; }
ok()   { printf '  %s✔%s %s\n' "$C_GR" "$C_R" "$*"; }
warn() { printf '  %s⚠%s %s\n' "$C_YE" "$C_R" "$*"; }
fail() { printf '  %s✖%s %s\n' "$C_RE" "$C_R" "$*"; }
banner() {
  # Box only ASCII lines; Thai lines get a left bar (combining marks break right borders)
  printf '%s+----------------------------------------+\n|          my-skills installer           |\n+----------------------------------------+%s\n' "$C_CY$C_B" "$C_R"
  printf '%s|%s พัฒนาโดย คุณเอฟ ทวีชัย\n' "$C_CY" "$C_R"
  printf '%s|%s %sDeveloped by F Taweechai%s\n' "$C_CY" "$C_R" "$C_D" "$C_R"
}
row() { printf '%s|%s %-28s %9s %s|%s\n' "$C_CY" "$C_R" "$1" "$2" "$C_CY" "$C_R"; }
summary_box() { # summary_box <rows as "label|value" ...>
  local line="+----------------------------------------+" r
  printf '\n%s%s%s\n' "$C_CY$C_B" "$line" "$C_R"
  for r in "$@"; do row "${r%%|*}" "${r#*|}"; done
  printf '%s%s%s\n' "$C_CY$C_B" "$line" "$C_R"
}

banner

SKILLS_DEST="$HOME/.claude/skills"
CANON_DEST="$HOME/.agents/skills"
AGENTS_DEST="$HOME/.claude/agents"
AGENTS_SRC="$SCRIPT_DIR/my-agent/agents"

mkdir -p "$SKILLS_DEST" "$CANON_DEST" "$AGENTS_DEST"

# --- 1. Restore skills (repo -> ~/.agents/skills/<name>/, symlinked from ~/.claude/skills/<name>) ---
step "Skills"
skill_count=0
current_skills=" "
for skill_md in "$SCRIPT_DIR"/*/SKILL.md; do
  [ -e "$skill_md" ] || continue
  skill_dir="$(dirname "$skill_md")"
  name="$(basename "$skill_dir")"

  # Exclude non-skill top-level dirs even if they somehow contain a SKILL.md
  case "$name" in
    docs) continue ;;
  esac

  # Replace, not overlay, so files deleted from the repo disappear too
  rm -rf "${CANON_DEST:?}/$name"
  mkdir -p "$CANON_DEST/$name"
  cp -R "$skill_dir/." "$CANON_DEST/$name/"
  # A real dir (older install) must go first, else ln -sfn would link inside it
  [ -L "$SKILLS_DEST/$name" ] || rm -rf "${SKILLS_DEST:?}/$name"
  ln -sfn "../../.agents/skills/$name" "$SKILLS_DEST/$name"
  current_skills="$current_skills$name "
  skill_count=$((skill_count + 1))
done

ok "$skill_count skills copied to $CANON_DEST (symlinked from $SKILLS_DEST)"

# --- 1b. Prune skills this repo installed before but no longer ships ---
# Candidates come from the manifest of the previous run, so plugin, app-managed
# (synced/) or skills installed later by `npx skills` are never touched.
# First run without a manifest: fall back to names that ever had a top-level
# SKILL.md in this repo's git history.
step "Prune old skills"
MANIFEST="$SKILLS_DEST/.my-skills-installed"
pruned=0
if [ -f "$MANIFEST" ]; then
  candidates="$(cat "$MANIFEST")"
elif git -C "$SCRIPT_DIR" rev-parse --git-dir >/dev/null 2>&1; then
  candidates="$(git -C "$SCRIPT_DIR" log --all --format= --name-only -- '*/SKILL.md' \
               | awk -F/ 'NF==2 && $2=="SKILL.md" {print $1}' | sort -u)"
else
  candidates=""
fi
for old in $candidates; do
  case "$current_skills" in *" $old "*) continue ;; esac
  case "$old" in docs|""|.*) continue ;; esac
  if [ -e "$SKILLS_DEST/$old" ] || [ -L "$SKILLS_DEST/$old" ] || [ -d "$CANON_DEST/$old" ]; then
    rm -rf "${SKILLS_DEST:?}/$old" "${CANON_DEST:?}/$old"
    pruned=$((pruned + 1))
  fi
done
printf '%s\n' $current_skills > "$MANIFEST"
ok "$pruned old skills pruned"

# Repo checks run before every commit (scripts/check.py)
if git -C "$SCRIPT_DIR" rev-parse --git-dir >/dev/null 2>&1; then
  git -C "$SCRIPT_DIR" config core.hooksPath .githooks
fi

# --- 2. Restore Claude persona agent configs (repo backup -> live ~/.claude/agents/) ---
step "Claude personas"
agent_count=0
if [ -d "$AGENTS_SRC" ]; then
  for agent_md in "$AGENTS_SRC"/*.md; do
    [ -e "$agent_md" ] || continue
    # Respect personas the user parked in ~/.claude/agents-disabled/
    [ -e "$HOME/.claude/agents-disabled/$(basename "$agent_md")" ] && continue
    cp "$agent_md" "$AGENTS_DEST/"
    agent_count=$((agent_count + 1))
  done
fi

ok "$agent_count agent files copied to $AGENTS_DEST"

# --- 3. Parked personas (repo my-agent/agents-disabled -> ~/.claude/agents-disabled/) ---
# Kept installable but inactive; activate with: mv ~/.claude/agents-disabled/<name>.md ~/.claude/agents/
step "Parked personas"
parked_count=0
if [ -d "$SCRIPT_DIR/my-agent/agents-disabled" ]; then
  mkdir -p "$HOME/.claude/agents-disabled"
  for agent_md in "$SCRIPT_DIR"/my-agent/agents-disabled/*.md; do
    [ -e "$agent_md" ] || continue
    name="$(basename "$agent_md")"
    # Skip if the user already activated it; never activate it ourselves
    [ -e "$AGENTS_DEST/$name" ] && continue
    cp "$agent_md" "$HOME/.claude/agents-disabled/"
    parked_count=$((parked_count + 1))
  done
fi

ok "$parked_count parked personas copied to ~/.claude/agents-disabled"

# --- 4. Slash commands (repo my-agent/commands -> ~/.claude/commands/) ---
# Create if missing; leave identical files; overwrite a differing live file, keeping <file>.bak.
step "Slash commands"
command_count=0
if [ -d "$SCRIPT_DIR/my-agent/commands" ]; then
  mkdir -p "$HOME/.claude/commands"
  for cmd_md in "$SCRIPT_DIR"/my-agent/commands/*.md; do
    [ -e "$cmd_md" ] || continue
    name="$(basename "$cmd_md")"
    live="$HOME/.claude/commands/$name"
    if [ ! -e "$live" ]; then
      cp "$cmd_md" "$live"
      command_count=$((command_count + 1))
    elif ! cmp -s "$cmd_md" "$live"; then
      cp "$live" "$live.bak"
      cp "$cmd_md" "$live"
      echo "  backed up $live -> $live.bak"
      command_count=$((command_count + 1))
    fi
  done
fi

ok "$command_count commands copied to ~/.claude/commands"

# --- 4b. Persona hooks (repo my-agent/hooks/*.py, minus tests -> ~/.claude/hooks/) ---
step "Persona hooks"
hook_count=0
mkdir -p "$HOME/.claude/hooks"
for hook_py in "$SCRIPT_DIR"/my-agent/hooks/*.py; do
  [ -e "$hook_py" ] || continue
  name="$(basename "$hook_py")"
  case "$name" in test_*) continue ;; esac
  live="$HOME/.claude/hooks/$name"
  if [ ! -e "$live" ]; then
    cp "$hook_py" "$live"
    hook_count=$((hook_count + 1))
  elif ! cmp -s "$hook_py" "$live"; then
    cp "$live" "$live.bak"
    cp "$hook_py" "$live"
    echo "  backed up $live -> $live.bak"
    hook_count=$((hook_count + 1))
  fi
  chmod +x "$live"
done
ok "$hook_count hooks copied to ~/.claude/hooks"

# Register the SessionStart memory hook in ~/.claude/settings.json (idempotent; backup first; skip if missing/invalid)
SETTINGS="$HOME/.claude/settings.json"
session_hook="registered"
if ! command -v python3 >/dev/null 2>&1; then
  warn "python3 not found, SessionStart hook not registered"; session_hook="skipped"
elif [ ! -f "$SETTINGS" ]; then
  warn "$SETTINGS missing, SessionStart hook not registered"; session_hook="skipped"
else
  reg="$(python3 "$SCRIPT_DIR/my-agent/scripts/register_session_hook.py" "$SETTINGS" 2>/dev/null)" || reg="invalid"
  case "$reg" in
    added)   ok "SessionStart hook registered in $SETTINGS (backup: settings.json.bak)" ;;
    present) ok "SessionStart hook already registered"; session_hook="present" ;;
    *)       warn "$SETTINGS is not valid settings JSON, SessionStart hook not registered"; session_hook="skipped" ;;
  esac
fi

step "Codex / opencode personas"
bash "$SCRIPT_DIR/my-agent/scripts/restore_personas.sh" --force

# --- External skills (installed from their upstream GitHub source via `npx skills`) ---
# "owner/repo skill [skill...]" lines, one npx call per repo. Not in this repo's manifest, so step 1b never prunes them.
EXTERNAL_SKILLS=(
  "anthropics/skills frontend-design"
  "sickn33/agentic-awesome-skills api-documentation"
  "flutter/agent-plugins flutter-apply-architecture-best-practices flutter-build-responsive-layout flutter-fix-layout-issues flutter-setup-declarative-routing flutter-add-widget-test"
  "pbakaus/impeccable impeccable"
  "vercel-labs/agent-skills web-design-guidelines"
  "shadcn-ui/ui shadcn"
  "docker/skills docker-build-strategies docker-compose-patterns docker-destructive-guardrails"
  "getsentry/skills django-access-review django-perf-review"
)
step "External skills"
ext_ok=0 ext_fail=0
LOCK="$HOME/.agents/.skill-lock.json"
if ! command -v npx >/dev/null 2>&1; then
  warn "npx not found, skipping external skills"
  external="skipped"
else
  for line in "${EXTERNAL_SKILLS[@]}"; do
    read -r -a words <<< "$line"
    repo="${words[0]}"
    todo=() force=()
    for skill in "${words[@]:1}"; do
      if [ -f "$CANON_DEST/$skill/SKILL.md" ]; then
        locked=""
        if command -v python3 >/dev/null 2>&1 && [ -f "$LOCK" ]; then
          locked="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("skills",{}).get(sys.argv[2],{}).get("source",""))' "$LOCK" "$skill" 2>/dev/null || true)"
        fi
        if [ "$locked" = "$repo" ]; then
          ok "$skill already installed ($repo)"; ext_ok=$((ext_ok + 1)); continue
        fi
        force=(--force)  # installed from a different source (e.g. a fork): replace it
      fi
      todo+=("$skill")
    done
    [ "${#todo[@]}" -gt 0 ] || continue
    (cd "$(mktemp -d)" && npx -y skills add "$repo" -g -s "${todo[@]}" -a codex claude-code -y ${force[@]+"${force[@]}"} >/dev/null 2>&1) || true
    for skill in "${todo[@]}"; do
      if [ -f "$CANON_DEST/$skill/SKILL.md" ]; then
        ok "$skill installed from $repo"; ext_ok=$((ext_ok + 1))
      else
        warn "failed to install $skill from $repo"; ext_fail=$((ext_fail + 1))
      fi
    done
  done
  external="$ext_ok ok"
  [ "$ext_fail" -eq 0 ] || external="$external, $ext_fail fail"
fi

# --- Plugins from upstream GitHub: caveman (terse replies, main session + subagents), token-optimizer, ponytail ---
step "Plugins (caveman, token-optimizer, ponytail)"
saver_ok=0 saver_warn=0
if command -v npx >/dev/null 2>&1; then
  allow_git=()
  npm_major="$(npm -v 2>/dev/null | cut -d. -f1)"
  [ "${npm_major:-0}" -ge 12 ] 2>/dev/null && allow_git=(--allow-git=root)  # npm 12+ blocks git packages by default
  # caveman's own installer: Claude plugin, Codex skills + SessionStart hook, opencode plugin; skips absent tools, safe to re-run
  if (cd "$(mktemp -d)" && npx ${allow_git[@]+"${allow_git[@]}"} -y github:JuliusBrussee/caveman -- \
        --only claude --only codex --only opencode --non-interactive --no-color >/dev/null 2>&1); then
    ok "caveman (Claude Code, Codex, opencode where installed)"; saver_ok=$((saver_ok + 1))
  else
    warn "caveman install failed; run: npx -y github:JuliusBrussee/caveman"; saver_warn=$((saver_warn + 1))
  fi
else
  warn "npx not found, skipping caveman"; saver_warn=$((saver_warn + 1))
fi
# Claude Code plugins: "<marketplace GitHub repo> <plugin@marketplace>"
CLAUDE_PLUGINS=(
  "alexgreensh/token-optimizer token-optimizer@alexgreensh-token-optimizer"
  "DietrichGebert/ponytail ponytail@ponytail"
)
if command -v claude >/dev/null 2>&1; then
  installed="$(claude plugin list 2>/dev/null || true)"
  for line in "${CLAUDE_PLUGINS[@]}"; do
    read -r repo id <<< "$line"
    if grep -q "$id" <<< "$installed"; then
      ok "${id%%@*} already installed (Claude Code)"; saver_ok=$((saver_ok + 1))
    elif claude plugin marketplace add "$repo" >/dev/null 2>&1 && claude plugin install "$id" -s user >/dev/null 2>&1; then
      ok "${id%%@*} installed (Claude Code)"; saver_ok=$((saver_ok + 1))
      [ "${id%%@*}" = "token-optimizer" ] && ok "run /token-optimizer once to set up its hooks"
    else
      warn "${id%%@*} install failed (Claude Code)"; saver_warn=$((saver_warn + 1))
    fi
  done
else
  warn "claude not found, skipping Claude Code plugins"
fi
if command -v codex >/dev/null 2>&1; then
  if codex plugin marketplace list 2>/dev/null | grep -q "token-optimizer"; then
    ok "token-optimizer marketplace present (Codex)"
  elif codex plugin marketplace add alexgreensh/token-optimizer >/dev/null 2>&1; then
    ok "token-optimizer marketplace added (Codex); install it in the Codex TUI via /plugins"
  else
    warn "token-optimizer marketplace add failed (Codex)"; saver_warn=$((saver_warn + 1))
  fi
fi
# opencode: add the npm plugin entry via script (idempotent; .bak before change; JSON with comments is left for manual edit)
if [ -d "$HOME/.config/opencode" ] && command -v python3 >/dev/null 2>&1; then
  oc="$(python3 "$SCRIPT_DIR/my-agent/scripts/register_opencode_plugin.py" "$HOME/.config/opencode" 2>/dev/null)" || oc="invalid"
  case "$oc" in
    added)   ok "token-optimizer-opencode added to opencode config (backup .bak)"; saver_ok=$((saver_ok + 1)) ;;
    present) ok "token-optimizer-opencode already in opencode config"; saver_ok=$((saver_ok + 1)) ;;
    bundle)  ok "opencode offline bundle present, npm entry not added"; saver_ok=$((saver_ok + 1)) ;;
    *)       warn "opencode: add \"token-optimizer-opencode\" to the \"plugin\" array in ~/.config/opencode/opencode.jsonc"; saver_warn=$((saver_warn + 1)) ;;
  esac
fi
savers="$saver_ok ok"
[ "$saver_warn" -eq 0 ] || savers="$savers, $saver_warn warn"

# Warn-only: report persona skill refs that are not installed (never fails the install)
step "Persona skill check"
check="ok"
if command -v python3 >/dev/null 2>&1; then
  if python3 "$SCRIPT_DIR/my-agent/scripts/check_installed.py"; then
    ok "all persona skills installed"
  else
    warn "warning: some persona skills are not installed (see above)"
    check="warn"
  fi
else
  warn "note: python3 not found, skipping persona skill check"
  check="skipped"
fi

summary_box \
  "Skills|$skill_count" \
  "Pruned|$pruned" \
  "Agents|$agent_count" \
  "Parked|$parked_count" \
  "Commands|$command_count" \
  "Hooks|$hook_count" \
  "SessionStart hook|$session_hook" \
  "External|$external" \
  "Plugins|$savers" \
  "Persona skill check|$check" \
  "Elapsed|${SECONDS}s"
printf '%s|%s เรียบร้อยแล้วครับ ขอให้สนุกกับการโค้ดนะครับ\n\n' "$C_CY" "$C_R"

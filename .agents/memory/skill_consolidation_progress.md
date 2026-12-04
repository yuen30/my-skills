# Skill consolidation for token economy
Status: done — updated 2026-12-04

## Goal
Fewer, non-overlapping skills with references/; personas reference only existing skills.

## Done
- 37 → 15 skills: abe-framework, abe-ui, abe-data, ci-cd, project-structure, find-skills, web-research (+ docker, redis, rabbitmq, http-status-codes, monorepo-scaffold-nextjs-go, project-memory, context7-auto-research, ship, my-agent).
- scripts/check.py + .githooks/pre-commit guard frontmatter, links, index.json, persona refs, untracked skill files.
- install.sh replaces + prunes skills (manifest), installs parked personas to ~/.claude/agents-disabled only.
- Disabled plugins: unity, figma, zoom-plugin, qt-development-skills, fastly-agent-toolkit, activecampaign.

## Finding (2026-12-04)
- `enabledPlugins` `<name>@synced: false` in ~/.claude/settings.json does NOT stop Desktop-app synced plugins.
- Desktop app loads them from ~/Library/Application Support/Claude/plugin-list/<org>/<account>/plugins.json as `<name>@knowledge-work-plugins`, `enabled: true`.
- activecampaign, design, figma, qt-development-skills still loaded in Code-tab sessions.
- Fix: turn them off in the Desktop app plugin UI. Do not edit plugins.json (app-managed, sync overwrites).
- Done 2026-12-04: user turned off activecampaign, design, figma, qt-development-skills, unity, fastly-agent-toolkit in the UI; all removed from plugins.json (7 synced plugins still enabled).

## Next
- Confirm a new session no longer loads the 6 plugins above (no mcp__plugin_activecampaign_*, qt-docs, figma tools).
- Verify skill selection in a real session (headless `claude -p` test was inconclusive).
- Decide on vercel (37 skills, overlaps abe-framework) and postman (12 skills, API hook) plugins.

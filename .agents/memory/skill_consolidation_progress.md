# Skill consolidation for token economy
Status: done — updated 2026-12-04

## Goal
Fewer, non-overlapping skills with references/; personas reference only existing skills.

## Done
- 37 → 16 skills (2026-10-31), then dev-loop added (2026-11-01).
- 2026-12-04: dropped find-skills, http-status-codes, context7-auto-research (0fa7e4b), docker, redis, rabbitmq, monorepo-scaffold-nextjs-go (2297e10), ship (68111be).
- Now 9 skills: abe-data, abe-framework, abe-ui, ci-cd, dev-loop, my-agent, project-memory, project-structure, web-research.
- check.py now flags every backticked name on persona skill lines that is not a skill or in external-skills.txt (it missed one-word removed skills before).
- scripts/check.py + .githooks/pre-commit guard frontmatter, links, index.json, persona refs, untracked skill files.
- install.sh replaces + prunes skills (manifest), installs parked personas to ~/.claude/agents-disabled only.
- Disabled plugins: unity, figma, zoom-plugin, qt-development-skills, fastly-agent-toolkit, activecampaign.

## Finding (2026-12-04)
- `enabledPlugins` `<name>@synced: false` in ~/.claude/settings.json does NOT stop Desktop-app synced plugins.
- Desktop app loads them from ~/Library/Application Support/Claude/plugin-list/<org>/<account>/plugins.json as `<name>@knowledge-work-plugins`, `enabled: true`.
- activecampaign, design, figma, qt-development-skills still loaded in Code-tab sessions.
- Fix: turn them off in the Desktop app plugin UI. Do not edit plugins.json (app-managed, sync overwrites).
- Done 2026-12-04: user turned off activecampaign, design, figma, qt-development-skills, unity, fastly-agent-toolkit in the UI; all removed from plugins.json (7 synced plugins still enabled).

## Decided (2026-12-04)
- vercel and postman plugins: not used; uninstalled (claude plugin uninstall, scope user).

## Next
- Confirm a new session no longer loads the 6 plugins above (no mcp__plugin_activecampaign_*, qt-docs, figma tools).
- Skill selection now measured by the routing eval skills mode (see routing_eval_progress.md); a real-session check is still open.

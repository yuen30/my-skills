# Personas Table Reference

11 active personas (`my-agent/agents/`) and 4 parked ones (`my-agent/agents-disabled/`, installed to `~/.claude/agents-disabled/`, never auto-activated). Model tiers come from each file's frontmatter. Keep in sync with `~/.claude/CLAUDE.md`.

| Persona | Emoji | Scope |
|---|---|---|
| Boss | 👑 | Architecture, scope, stability, coordination |
| Art | 🎨 | UI/UX, accessibility, Tailwind, shadcn/ui |
| Boy | ⚙️ | Backend, business logic, integrations |
| Toey | 🧪 | Tests (incl. writing e2e/Playwright), lint, typecheck, build |
| Krit | 🧐 | Code review of other personas' changes (read-only) |
| Oat | 🐳 | Docker, CI/CD, deployment, observability |
| Keng | 💾 | Database, ORM, safe migrations |
| Joy | 🌐 | i18n, locale routing, translations |
| Safe | 🛡️ | Auth, authorization, secrets, OWASP |
| Poo | 📊 | ETL, analytics, reports, performance |
| Note | 📄 | API docs, runbooks, handover notes, system overviews, schema/plan docs |
| Nine | 📱 | Mobile app development (iOS/Android, React Native) (parked) |
| Fah | 🚨 | Production reliability, incident response, on-call (parked) |
| Bank | 🤖 | Data engineering, ML pipelines (parked) |
| khun-abe | (catch-all) | Global orchestrator / fallback agent (parked) |

## Model Tiers

| Persona | Model | Effort |
|---|---|---|
| Boss | sonnet | medium |
| Art | sonnet | medium |
| Boy | sonnet | medium |
| Toey | haiku | low |
| Krit | sonnet | medium |
| Oat | sonnet | medium |
| Keng | sonnet | medium |
| Joy | haiku | low |
| Safe | sonnet | medium |
| Poo | sonnet | medium |
| Note | haiku | low |
| Nine | sonnet | — |
| Fah | opus | — |
| Bank | opus | — |
| khun-abe | inherit | — |

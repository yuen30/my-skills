# Skills Collection

คอลเลกชัน skills ส่วนตัวของ Taweechai Yuenyang

## Installation

```bash
npx skills add yuen30/my-skills
```

## Fresh Machine Setup

หลังลง macOS/OS ใหม่ หรือย้ายเครื่อง ให้ restore Claude Code setup ทั้งหมดด้วยคำสั่งเดียว:

```bash
git clone https://github.com/yuen30/my-skills.git
cd my-skills
./install.sh
```

`install.sh` จะ:

- Copy skill folder ทุกตัวที่มี `SKILL.md` (ค้นหาแบบ dynamic ไม่ hardcode รายชื่อ) ไปที่ `~/.agents/skills/<name>/` แล้วสร้าง symlink `~/.claude/skills/<name>` ชี้ไปที่นั่น
- Copy persona agent config (`my-agent/agents/*.md`) ไปที่ `~/.claude/agents/`
- แทนที่ skill folder ทั้งโฟลเดอร์ (ไฟล์ที่ลบใน repo จะหายจากเครื่องด้วย) และลบ skill ที่ repo เคยติดตั้งแต่เลิกใช้แล้วทั้งสองที่ (จดรายชื่อไว้ที่ `~/.claude/skills/.my-skills-installed`; ไม่แตะ plugin, `synced/` หรือ skill ที่ติดตั้งเองผ่าน `npx skills`)
- Persona ที่พักไว้ (`my-agent/agents-disabled/`: nine, fah, bank, khun-abe) ถูกคัดลอกไป `~/.claude/agents-disabled/` เท่านั้น ไม่เปิดใช้ — เปิดด้วย `mv ~/.claude/agents-disabled/<name>.md ~/.claude/agents/`
- ตั้ง `core.hooksPath=.githooks` ให้ repo นี้ — ก่อน commit จะรัน `scripts/check.py` (name/description, ลิงก์ references, `index.json`, persona อ้าง skill ที่มีจริง, ไฟล์ใน skill folder ที่ยังไม่ได้ `git add`)
- ติดตั้ง plugin จาก GitHub ต้นทาง: **ponytail** (Claude Code plugin; โหมด smallest complete change + `ponytail:ponytail-review`/`ponytail:ponytail-audit` ที่ persona เรียก), **caveman** (`npx -y github:JuliusBrussee/caveman -- --only claude --only codex --only opencode`; ตอบสั้นทั้ง session หลักและ subagent) และ **token-optimizer** (Claude Code plugin; Codex เพิ่ม marketplace แล้วติดตั้งใน TUI ด้วย `/plugins`; opencode เตือนให้เพิ่ม `token-optimizer-opencode` ใน `opencode.jsonc` เอง) หลังติดตั้ง token-optimizer ครั้งแรกให้รัน `/token-optimizer` หนึ่งครั้ง
- ลงทะเบียน SessionStart hook (`my-agent/hooks/session_memory.py`) ใน `~/.claude/settings.json` (สำรองเป็น `settings.json.bak`; ข้ามถ้าไม่มีไฟล์หรือ JSON เสีย) เพื่อ inject `.agents/memory/MEMORY.md` ของโปรเจกต์ตอนเริ่ม session
- Idempotent — รันซ้ำได้ปลอดภัย ไม่มี prompt

แก้ `index.json` อัตโนมัติ: `python3 scripts/check.py --write-index` · skill จาก plugin ที่ persona อ้างได้: `scripts/external-skills.txt`

Persona ของ Codex/opencode ใน `my-agent/codex/` และ `my-agent/opencode/` ถูก restore ด้วย `install.sh` เช่นกัน (เฉพาะเครื่องที่มี tool นั้น) ไฟล์ที่ต่างจาก repo จะถูกเขียนทับ และเก็บของเดิมไว้เป็น `<file>.bak`

## รายการ Skills

### General

| Skill | Description |
|-------|-------------|
| [abe-ui](./abe-ui/) | UI kit skill on Tailwind CSS v4 — kit detection (shadcn/ui → official `shadcn` skill, or daisyUI), v3→v4 pitfalls, visual design/aesthetics |
| [ci-cd](./ci-cd/) | CI/CD to AWS ECR/EC2/ECS — GitHub Actions and Bitbucket Pipelines, smoke test, rollback |
| [abe-data](./abe-data/) | ORM skill — Prisma, Drizzle, Eloquent, SQLAlchemy/Alembic: detect ORM, schema, migrations, queries, transactions, repository layer |
| [project-structure](./project-structure/) | Where code and folders go across stacks — Next.js/React layers, Go Fiber, monorepo |

`frontend-design`, `api-documentation`, `impeccable`, `web-design-guidelines` and `shadcn` are not vendored here; `install.sh` installs them from [anthropics/skills](https://github.com/anthropics/skills) and [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills), plus [pbakaus/impeccable](https://github.com/pbakaus/impeccable), [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills), [shadcn-ui/ui](https://github.com/shadcn-ui/ui), and Flutter, Docker and Django skills from [flutter/agent-plugins](https://github.com/flutter/agent-plugins), [docker/skills](https://github.com/docker/skills), [getsentry/skills](https://github.com/getsentry/skills).

### Frameworks

`abe-framework` รวม framework ทุกตัวไว้ใน skill เดียว: ตรวจ stack ของโปรเจคก่อน แล้วอ่านเฉพาะ reference ที่ตรง (Next.js อ่าน docs ที่ bundle มากับแพ็กเกจเป็นหลัก)

| Skill | Description |
|-------|-------------|
| [abe-framework](./abe-framework/) | Stack detection + shared rules; references for Next.js, Astro, Go Fiber v3, Laravel, Filament |

### Meta / Internal Tooling

Tools and systems for managing this user's own Claude Code setup, agent configuration, and development workflow — not application frameworks or libraries.

| Skill | Description |
|-------|-------------|
| [my-agent](./my-agent/) | Backup and restore persona systems — Claude Code subagents, Codex CLI config, and opencode editor personas |
| [project-memory](./project-memory/) | Per-project work progress, DECISIONS answers, and reusable project skills (`<project>/.agents/skills/`) — what is in flight, what was decided, and lessons not to repeat |
| [web-research](./web-research/) | Web research — pick bundled docs/Context7/WebSearch/browser/Exa, source priority, fetch budget, prompt-injection safety, sourced report |

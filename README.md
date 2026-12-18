# Skills Collection

คอลเลกชัน skills ส่วนตัวของ Taweechai Yuenyang

## การติดตั้ง

```bash
npx skills add yuen30/my-skills
```

## การตั้งค่าเครื่องใหม่

หลังลง macOS/OS ใหม่ หรือย้ายเครื่อง ให้ restore การตั้งค่า Claude Code ทั้งหมดด้วยคำสั่งเดียว:

```bash
git clone https://github.com/yuen30/my-skills.git
cd my-skills
./install.sh
```

![ผลลัพธ์ของ ./install.sh: หัวข้อของแต่ละขั้นตอนและตารางสรุปท้ายสคริปต์](docs/images/install.svg)

`install.sh` จะ:

- Copy โฟลเดอร์ skill ทุกตัวที่มี `SKILL.md` (ค้นหาอัตโนมัติ ไม่ fix รายชื่อไว้ในสคริปต์) ไปที่ `~/.agents/skills/<name>/` แล้วสร้าง symlink `~/.claude/skills/<name>` ชี้ไปที่นั่น
- Copy config ของ persona agent (`my-agent/agents/*.md`) ไปที่ `~/.claude/agents/`
- แทนที่โฟลเดอร์ skill ทั้งโฟลเดอร์ (ไฟล์ที่ลบใน repo จะหายจากเครื่องด้วย) และลบ skill ที่ repo เคยติดตั้งแต่เลิกใช้แล้วออกจากทั้งสองที่ (จดรายชื่อไว้ที่ `~/.claude/skills/.my-skills-installed`; ไม่แตะ plugin, `synced/` หรือ skill ที่ติดตั้งเองผ่าน `npx skills`)
- Persona ที่พักไว้ (`my-agent/agents-disabled/`: nine, fah, bank, khun-abe) ถูกคัดลอกไปที่ `~/.claude/agents-disabled/` เท่านั้น ไม่เปิดใช้งาน — เปิดได้ด้วย `mv ~/.claude/agents-disabled/<name>.md ~/.claude/agents/`
- ตั้ง `core.hooksPath=.githooks` ให้ repo นี้ — ก่อน commit จะรัน `scripts/check.py` (name/description, ลิงก์ references, `index.json`, persona อ้าง skill ที่มีจริง, ไฟล์ใน skill folder ที่ยังไม่ได้ `git add`)
- ติดตั้ง plugin จาก GitHub ต้นทาง: **ponytail** (Claude Code plugin; โหมด smallest complete change + `ponytail:ponytail-review`/`ponytail:ponytail-audit` ที่ persona เรียกใช้), **caveman** (`npx -y github:JuliusBrussee/caveman -- --only claude --only codex --only opencode`; ตอบสั้นทั้ง session หลักและ subagent) และ **token-optimizer** (Claude Code plugin; Codex เพิ่ม marketplace แล้วติดตั้งใน TUI ด้วย `/plugins`; opencode เพิ่ม `token-optimizer-opencode` ใน `~/.config/opencode/opencode.jsonc` (หรือ `opencode.json`) ให้อัตโนมัติผ่าน `my-agent/scripts/register_opencode_plugin.py`; สำรองเป็น `.bak`, ข้ามถ้ามี offline bundle แล้ว, ถ้าไฟล์เป็น JSONC ที่มี comment จะไม่แก้ไขและเตือนให้เพิ่มเอง) หลังติดตั้ง token-optimizer ครั้งแรก ให้รัน `/token-optimizer` หนึ่งครั้ง
- ลงทะเบียน SessionStart hook (`my-agent/hooks/session_memory.py`) ใน `~/.claude/settings.json` (สำรองเป็น `settings.json.bak`; ข้ามถ้าไม่มีไฟล์หรือ JSON เสีย) เพื่อ inject `.agents/memory/MEMORY.md` ของโปรเจกต์ และรายการ project skills (`.agents/skills/<topic>/SKILL.md`: name, description, path) ตอนเริ่ม session
- คัดลอก persona hooks (`my-agent/hooks/*.py` ยกเว้น `test_*`) ไปที่ `~/.claude/hooks/` รวมถึง `krit_bash_guard.py` ที่ Krit ใช้บล็อก Bash ที่ไม่ใช่คำสั่งอ่านอย่างเดียว
- คัดลอก slash command (`my-agent/commands/*.md`, เช่น `/ship`) ไปที่ `~/.claude/commands/`; ไฟล์ที่ต่างจาก repo จะเก็บของเดิมไว้เป็น `.bak`
- Idempotent — รันซ้ำได้อย่างปลอดภัย ไม่มี prompt

![context ที่ SessionStart hook inject ให้ Claude ตอนเริ่ม session: index ของ project memory](docs/images/session-start.svg)

แก้ `index.json` อัตโนมัติ: `python3 scripts/check.py --write-index` · skill จาก plugin ที่ persona อ้างอิงได้: `scripts/external-skills.txt`

Persona ของ Codex/opencode ใน `my-agent/codex/` และ `my-agent/opencode/` ถูก restore ด้วย `install.sh` เช่นกัน (เฉพาะเครื่องที่มี tool นั้น) ไฟล์ที่ต่างจาก repo จะถูกเขียนทับ และเก็บของเดิมไว้เป็น `<file>.bak`

## Personas

Persona อยู่ที่ `my-agent/agents/` (active 11 ตัว) และ `my-agent/agents-disabled/` (parked 4 ตัว ไม่เปิดใช้งาน) รายละเอียด scope และ model ดูได้ที่ [`my-agent/PERSONAS_TABLE.md`](./my-agent/PERSONAS_TABLE.md)

| Persona | Scope |
|---------|-------|
| Boss | Orchestrator: กำหนด scope, มอบหมายงาน, รายงานสรุปขั้นสุดท้าย (รับงาน non-trivial เป็นค่าเริ่มต้น) |
| Art | UI/UX, accessibility, Tailwind, shadcn/ui |
| Boy | Backend, business logic, integrations |
| Toey | Tests, lint, typecheck, build |
| Krit | Code review แบบ read-only (ไม่แก้โค้ด) |
| Oat | Docker, CI/CD, deployment, observability |
| Keng | Database, ORM, safe migrations |
| Joy | i18n, locale routing, translations |
| Safe | Auth, authorization, secrets, OWASP |
| Poo | ETL, analytics, reports, performance |
| Note | API docs, runbooks, handover, system overview, ERD/design docs, GitHub issue ภาษาไทย |

Parked: Nine (mobile), Fah (SRE), Bank (ML), khun-abe (catch-all)

### Dev Loop Flow

งาน feature, bugfix หรือ refactor จะวิ่งผ่าน dev-loop: Boss วางแผนและมอบหมายให้ persona, Krit review (REQUEST CHANGES จะวนกลับไปที่ persona เดิม), Toey verify ถ้า fail จะ retry หรือ escalate model ขึ้น 1 ระดับ (เกิน 3 round หรือ opus ยัง fail จะหยุดและรายงาน) และจะไม่ commit/push ถ้าไม่ได้รับการอนุมัติ งานที่แก้ไฟล์ใน repo ที่มี GitHub remote จะมี issue ติดตาม: Note เปิด issue (มี label) หลังอนุมัติแผน และ comment ผลแล้วปิดเมื่องานเสร็จ ถ้างานค้างหรือหยุดกลางทาง issue จะเปิดค้างไว้

```mermaid
flowchart TD
    A["คำขอจากผู้ใช้"] --> B["Boss วางแผน<br/>load skills + อ่าน memory"]
    B --> P{"ผู้ใช้อนุมัติแผน?"}
    P -- "อนุมัติ หรือไม่ต้องขอ" --> N1["Note เปิด issue<br/>พร้อม label"]
    P -- "ไม่อนุมัติ: ปรับแผน, ไม่เปิด issue" --> B
    N1 --> C["Persona เขียนโค้ด<br/>haiku, sonnet, opus"]
    C --> D{"Krit review"}
    D -- "REQUEST CHANGES" --> C
    D -- "approve" --> E{"Toey verify"}
    E -- "fail" --> F{"รอบที่ 3 หรือ opus fail แล้ว?"}
    F -- "ไม่: retry, escalate หลัง fail 2 ครั้ง" --> C
    F -- "ใช่" --> X["หยุดและรายงานผู้ใช้<br/>Note comment, issue เปิดค้างไว้"]
    E -- "pass" --> G["Boss รายงาน<br/>อัปเดต memory + project skills"]
    G --> H{"ผู้ใช้อนุมัติ"}
    H -- "อนุมัติ" --> I["Commit (Refs #35;N) / push"]
    I --> N2["Note comment ผลลัพธ์<br/>แล้วปิด issue"]
    H -- "ไม่อนุมัติ" --> N2
```

## รายการ Skills

### General

| Skill | Description |
|-------|-------------|
| [abe-ui](./abe-ui/) | UI kit skill บน Tailwind CSS v4 — ตรวจจับ kit (shadcn/ui → skill `shadcn` ทางการ, หรือ daisyUI), pitfalls จาก v3 → v4, การออกแบบ visual/aesthetics |
| [ci-cd](./ci-cd/) | CI/CD ไป AWS ECR/EC2/ECS — GitHub Actions และ Bitbucket Pipelines, smoke test, rollback |
| [abe-data](./abe-data/) | ORM skill — Prisma, Drizzle, Eloquent, SQLAlchemy/Alembic: ตรวจจับ ORM, schema, migrations, queries, transactions, repository layer |
| [project-structure](./project-structure/) | โค้ดและโฟลเดอร์ควรอยู่ตรงไหนในแต่ละ stack — Next.js/React layers, Go Fiber, monorepo |

`frontend-design`, `api-documentation`, `impeccable`, `web-design-guidelines` และ `shadcn` ไม่ได้ vendor ไว้ในนี้ `install.sh` จะติดตั้งให้จาก [anthropics/skills](https://github.com/anthropics/skills) และ [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills), พร้อมด้วย [pbakaus/impeccable](https://github.com/pbakaus/impeccable), [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills), [shadcn-ui/ui](https://github.com/shadcn-ui/ui) และ skill ของ Flutter, Docker และ Django จาก [flutter/agent-plugins](https://github.com/flutter/agent-plugins), [docker/skills](https://github.com/docker/skills), [getsentry/skills](https://github.com/getsentry/skills)

### Frameworks

`abe-framework` รวม framework ทุกตัวไว้ใน skill เดียว: ตรวจ stack ของโปรเจกต์ก่อน แล้วอ่านเฉพาะ reference ที่ตรงกัน (Next.js อ่าน docs ที่ bundle มากับแพ็กเกจเป็นหลัก)

| Skill | Description |
|-------|-------------|
| [abe-framework](./abe-framework/) | ตรวจจับ stack + กฎที่ใช้ร่วมกัน; มี references สำหรับ Next.js, Astro, Go Fiber v3, Laravel, Filament. SKILL.md ครอบคลุม Angular, React (Vite), Hono, Django/DRF, Odoo, Frappe/ERPNext ด้วย (ยังไม่มี references) |

### Meta / Internal Tooling

เครื่องมือและระบบสำหรับจัดการการตั้งค่า Claude Code, config ของ agent และ workflow การพัฒนาของผู้ใช้คนนี้ — ไม่ใช่ application framework หรือ library

| Skill | Description |
|-------|-------------|
| [my-agent](./my-agent/) | Backup และ restore ระบบ persona — Claude Code subagents, config ของ Codex CLI และ persona ของ opencode editor |
| [dev-loop](./dev-loop/) | วงจร Plan → code → review → test → report สำหรับงาน feature, bugfix และ refactor โดย Boss มอบหมายงานให้ persona |
| [project-memory](./project-memory/) | ความคืบหน้างานรายโปรเจกต์, คำตอบจาก DECISIONS, และ project skills ที่นำกลับมาใช้ซ้ำได้ (`<project>/.agents/skills/`) — งานที่กำลังทำ, สิ่งที่ตัดสินใจไปแล้ว, และบทเรียนที่ไม่ควรทำซ้ำ; memory ถูก inject ตอนเริ่ม session ด้วย SessionStart hook |
| [web-research](./web-research/) | การค้นคว้าจากเว็บ — เลือก bundled docs/Context7/WebSearch/browser/Exa, ลำดับความสำคัญของแหล่งข้อมูล, งบ fetch, ความปลอดภัยจาก prompt injection, รายงานพร้อมแหล่งอ้างอิง |

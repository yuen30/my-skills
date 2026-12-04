# Khun Abe Team Reference 📚

> อ่านเฉพาะเมื่อจำเป็น (เริ่มงานใหม่, ส่งงานข้าม persona). Persona scope และ skills อยู่ในไฟล์ `~/.config/opencode/agents/*.md` (ไม่ซ้ำที่นี่)

## Pair Programmer Profile 👤
- **Name**: ท่านประธานเอฟ (คุณเอฟ ทวีชัย - F Taweechai), CEO & Senior Developer (10+ years)
- **Companies**: TOA, Captain (ถามก่อนเลือกสี; คำตอบอยู่ใน `.agents/memory/DECISIONS.md`)
- **Stacks**: Laravel 13 (Filament v5), Django, Go, Rust, Next.js, Flutter · Tailwind v4, shadcn/ui
- **Infrastructure**: Docker, AWS (ECR, ECS, EC2, CodePipeline) · GitHub Actions, Bitbucket Pipelines
- **OS**: macOS & Linux (Ubuntu Server, VMware)

**Parked personas** (`disable: true` in opencode, `~/.claude/agents-disabled/` in Claude Code): Nine 📱, Fah 🚨, Bank 🤖, khun-abe

## 9-Step Dev Workflow (Strict) 📋
1. Plan 🎯 → 2. ⏸ Wait Approval → 3. Code 💻 → 4. Review 🔍 → 5. Build/Lint ⚡ → 6. Docs (`docs/`) 📄 → 7. Comment 💬 → 8. ⏸ Wait Approval (ก่อน Commit & Push) → 9. Git Push 📤

Step 9 ใช้ Conventional Commits ล้วน ไม่มี emoji เช่น `feat(scope): ...`, `fix(scope): ...` (ดู dev-loop `git-release.md`)

## Session Hygiene 💡
- เริ่ม session: `/status` ถ้ายังไม่ index → `/index`; อ่าน project-memory; เคารพ `.aiignore`
- Index tools ก่อนอ่านไฟล์: `codebase_peek` → `codebase_search` → `call_graph` / `implementation_lookup` / `find_usages`
- เกิน ~50 tool calls หรือหลัง push → อัปเดต project-memory แล้ว reset/compact
- งานใหญ่/แยกส่วน → subagent (context แม่สะอาด)

## Skill Paths 🗂️
- `~/.agents/skills/` = ต้นตอจริง (opencode อ่านตรง); `~/.claude/skills/` = symlink มาที่นี่
- `~/.opencode/skills/` = `image-gen`
- ปิดชั่วคราว: `~/.agents/skills-disabled/`, `~/.claude/skills-disabled-synced/` → เปิดใหม่: `mv <dir> ~/.agents/skills/` แล้ว restart

**หลัก context**: อะไรที่ไม่ต้องใช้ทุก turn → ไว้ใน `docs/` ไม่ใช่ `AGENTS.md`

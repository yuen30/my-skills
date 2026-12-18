# Changelog

รายการการเปลี่ยนแปลงทั้งหมดของโปรเจกต์นี้ เขียนตาม [Keep a Changelog](https://keepachangelog.com/th/1.1.0/) และใช้ [Semantic Versioning](https://semver.org/lang/th/)

## [1.0.0] - 2026-12-18

รุ่นแรกของ my-skills รวบรวมจาก 148 commits (2026-05-12 ถึง 2026-12-18)

### Added

- **Skills:** คอลเลกชัน skill ที่ติดตั้งได้ผ่าน `npx skills add yuen30/my-skills` ประกอบด้วย `abe-framework`, `abe-data`, `abe-ui`, `ci-cd`, `dev-loop`, `project-memory`, `project-structure`, `web-research` และ `my-agent`
- **Personas และ dev-loop:** persona 11 ตัว (`art`, `boss`, `boy`, `joy`, `keng`, `krit`, `note`, `oat`, `poo`, `safe`, `toey`) พร้อม `dev-loop` ซึ่งเป็นลูปวางแผน → เขียนโค้ด → review → ทดสอบ → รายงาน และ `krit` ที่เป็น reviewer แบบอ่านอย่างเดียว
- **Project memory และ project skills:** เขียน memory ของโปรเจกต์เมื่อจบงาน, inject ตอนเริ่ม session และเก็บความรู้ที่ใช้ซ้ำในรูปของ project skills
- **Installer:** `install.sh` สำหรับตั้งค่า Claude Code บนเครื่องใหม่ (คัดลอก skill และ persona, ติดตั้ง plugin และ restore ของ Codex/opencode)
- **Hooks:** SessionStart hook สำหรับ project memory และ PreToolUse hook ที่บังคับให้ `krit` ใช้ Bash แบบอ่านอย่างเดียว
- **Plugins:** ติดตั้ง ponytail, caveman และ token-optimizer ผ่าน installer, รวมถึง `token-optimizer-opencode` ใน config ของ opencode
- **Repo checks:** `scripts/check.py` ตรวจ name/description ของ skill, ลิงก์ references, `index.json`, และชื่อ skill ใน persona, พร้อม pre-commit hook ผ่าน `.githooks`
- **Routing eval:** สคริปต์ประเมินการเลือก persona และ skill จาก transcript ของ Claude (`scripts/run_routing_eval.py`)
- **Docs:** README ภาษาไทยพร้อม screenshot ของ terminal และ flow ของ dev-loop, และเอกสาร `docs/SYSTEM_OVERVIEW.md`

### Changed

- ปรับ skill ให้กระชับขึ้น โดยเหลือเฉพาะสิ่งที่โมเดลยังไม่รู้ และรวม skill ที่ซ้ำซ้อนเข้าด้วยกัน (เช่น framework skills รวมเป็น `abe-framework`)
- เพิ่ม YAML frontmatter ให้ `SKILL.md` ทุกตัว
- Persona ใช้ effort ตามระดับของงาน และ escalate เมื่อทำงานไม่สำเร็จ
- Git commit ใช้ Conventional Commits แบบธรรมดา ไม่ใช้ Gitmoji
- Installer เขียนทับไฟล์ที่ต่างจาก repo และเก็บของเดิมไว้เป็น `.bak`
- Project memory เขียนเป็นภาษาอังกฤษ และเน้นเก็บ progress ของงานต่อโปรเจกต์

### Fixed

- แก้ path ที่ hardcode ใน persona และ installer
- แก้ CI/CD ให้ใช้ `/health` และ `/ready` แทน `/healthz`
- Installer แสดงสถานะ present เมื่อ SessionStart hook ถูกลงทะเบียนไว้แล้ว

### Removed

- ลบ skill พื้นฐานที่ไม่จำเป็น, skill ที่ซ้ำกัน และ skill `ship`
- ยกเลิกการติดตั้ง plugin ที่ไม่ได้ใช้ (vercel, postman)

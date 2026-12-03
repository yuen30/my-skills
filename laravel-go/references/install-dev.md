# Install and dev

Laravel for Go (beta): install, database, dev loop and verify details.

## Install

- Requires Go 1.27+, Node.js LTS, Git.
- CLI: `curl -fsSL https://laravel.com/install.sh | sh`. Windows: `powershell -ExecutionPolicy Bypass -c "irm https://laravel.com/install.ps1 | iex"`. Installs to `~/.laravel/bin`.
- `laravel --version` must start with `Laravel CLI`. Herd or the old Composer `laravel/installer` may shadow it. Run `which -a laravel`, then put `~/.laravel/bin` first on PATH.
- Create: `laravel new example-app --go`. You get `.env` with `APP_KEY` generated, Inertia, React, TypeScript, Tailwind, Vite Plus.
- The Go module is always named `app`. Imports look like `app/models`.

## Database

- Default is PostgreSQL: `DATABASE_URL=postgres://postgres@127.0.0.1/laravel`.
- `laravel migrate` offers to create a missing database.
- Switch to SQLite or MySQL/MariaDB:
  1. In `bootstrap/app.go`, replace `postgres.Driver` in `Drivers` with `sqlite.Driver` or `mysql.Driver`.
  2. Import `go.laravel.com/db/sqlite` or `go.laravel.com/db/mysql`.
  3. Run `go mod tidy`.
  4. Set the URL, e.g. `DATABASE_URL=sqlite:storage/database.sqlite`.
- Tests need PostgreSQL.
- Migrations are forward-only. Factories: `database/factories/`. Seeders: `database/seeders/`.

## Dev

- `laravel dev` runs server, queue worker and Vite at `http://127.0.0.1:8000`. It rebuilds on changes to `.go`, `go.mod`, `go.sum`, `.env`.
- One process alone: `npm run dev:server`, `npm run dev:queue`, `npm run dev:vite`.
- App commands: `laravel <cmd>`, e.g. `laravel route:list`, `laravel list`. Without the CLI: `go run . route:list`.
- WebSockets: also run `laravel reverb:start`.

## Verify details

- One test: `go test ./tests/feature -run TestPosts`.
- Add `-count=1` after you change `.env` or external state. Go caches test results.

# Deployment

## Build


```bash
npm run build                  # or: npm run build:ssr, with INERTIA_SSR=true
GOOS=linux GOARCH=amd64 go build -o app .
```

The binary embeds migrations, seeders and views.

## Server files

Ship next to the binary:

- `public/`
- `storage/`
- `bootstrap/ssr/` if you use SSR. Run `node bootstrap/ssr/app.js` alongside the binary.

Keep uploads in S3-compatible storage or Cloud Object Storage. Local `storage/` may be wiped on deploy.

## Env

Minimum env:

- `APP_ENV=production`
- `APP_DEBUG=false`. Security issue otherwise: debug pages leak errors and stacks.
- `APP_KEY`, different from dev. Generate with `./app key:generate --show`.
- `APP_URL`
- `DATABASE_URL`

## Run

Runtime:

- Containers need `SERVER_HOST=0.0.0.0`. Default port is 8000.
- Run under a process manager.
- `SERVER_SHUTDOWN_TIMEOUT` defaults to 20s. Set it below the process manager's kill timeout. On expiry Laravel cancels the context and returns 503.
- Behind a load balancer: `Middleware: func(m *laravel.Middleware, cfg *config.Config) { m.Proxies = []string{"10.0.0.0/8"} }`.
- Health check: `/up`, set by `laravel.Routes{Health: "/up"}`.
- `SERVER_MAX_CONNECTIONS` defaults to 8192. `0` removes the limit.
- Workers: `./app queue:work`.
- Cron: `* * * * * cd /path/to/app && ./app schedule:run >> /dev/null 2>&1`

## Deploy order


1. `./app migrate --force` before new code serves traffic. It holds a DB lock, so several servers are safe.
2. Swap the binary and restart.
3. `./app queue:restart`
4. `./app schedule:interrupt`, if you have sub-minute tasks.

## Laravel Cloud

- Do not set `SERVER_HOST` or `SERVER_PORT`. Proxies are trusted automatically.
- Build commands: `npm ci && npm run build` and `go build -o app .`
- Deploy command: `./app migrate --force`
- Use `QUEUE_CONNECTION=cloud` and the managed Reverb.
- Turn on the Scheduler toggle.
- With several instances, use `OnOneRunner` and a shared `CACHE_STORE`, e.g. `database`.

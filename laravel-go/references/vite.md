# Asset bundling (Vite)

Vite turns TypeScript, JSX and Tailwind into plain JS and CSS. In dev it rebuilds on save. For production it writes files with versioned names, so browsers never keep a stale copy. New apps ship Vite set up for React, TypeScript, Tailwind and Inertia. Scripts live in `resources/js`, styles in `resources/css`, and `vite.config.ts` configures Laravel's Vite plugin.

## Running

- `laravel dev` starts the Vite dev server with the app. Vite watches `resources/`. Laravel also reloads the page when a view is saved or the app restarts.
- Run Vite alone: `npm run dev:vite`.
- Build before deploy: `npm run build`. Output goes to `public/build`, with a manifest that maps each source file (e.g. `resources/js/app.tsx`) to its versioned copy.
- Outside debug mode Laravel reads the manifest once, so restart the app after a rebuild. See [deployment.md](deployment.md).

## Entry points

List entry points in the plugin's `input` option:

```ts
laravel({
    input: ['resources/css/app.css', 'resources/js/app.tsx'],
}),
```

Load them in the layout's `<head>`:

```html
{{head}}
{{viteReactRefresh}}
{{vite "resources/css/app.css" "resources/js/app.tsx"}}
```

- With the dev server running, `vite` writes tags that point at the server. Otherwise the tags point at the build and include the CSS each script imports.
- `viteReactRefresh` turns on React Fast Refresh. It writes a script only in dev, and it must come before `vite`. Leave it out without React.
- The Inertia root view uses the same two helpers. See [inertia.md](inertia.md).
- With no build and no dev server, `vite` writes an HTML comment instead of tags and logs a warning. A page with no styles usually means you have not built yet.

## Static assets

- A file in `public/` linked by absolute path (e.g. `/favicon.ico`) skips Vite and is served as it is.
- An image imported in a script, or referenced by a relative path in CSS, gets a versioned copy in the build. Relative paths start from the file that contains them.
- Views cannot import files. List the files views use in the plugin's `assets` option, then use `viteAsset`:

```ts
assets: ['resources/images/**', 'resources/fonts/**'],
```

```html
<img src="{{viteAsset "resources/images/logo.png"}}" alt="Acme">
```

- In dev, `viteAsset` returns the dev server URL.
- If the build lacks the file (it is outside `assets`, or was added after the last build), the render fails with an error naming the file.
- `viteAsset` needs no request, so it works in mail views and views that jobs render. See [views.md](views.md).

## Environment variables

Vite reads `.env` and passes only `VITE_`-prefixed variables to scripts, which read them via `import.meta.env.VITE_SENTRY_DSN`.

**Security:** every `VITE_` variable ships in the JavaScript that browsers download. Never put a secret in one.

## Content Security Policy

Use a per-request nonce so the browser runs only tags that carry it:

1. Write a middleware that makes a nonce with `rand.Text()` from `crypto/rand`.
2. Pass the request on with `r.WithContext(vite.WithCSPNonce(r.Context(), nonce))`.
3. Set the header on the response: `script-src 'nonce-<nonce>' 'strict-dynamic'; object-src 'none'; base-uri 'none'`.
4. Add it as global middleware with `m.Global.Append(security.ContentSecurityPolicy{})`. See [middleware.md](middleware.md).

- The `vite` and `viteReactRefresh` tags then carry the nonce. `'strict-dynamic'` lets the scripts your entry points import run too.
- Inline scripts you write need the nonce: `<script nonce="{{cspNonce}}">`. In a handler or middleware use `vite.CSPNonce(r)`.

## Subresource integrity

Vite's manifest has no SRI hashes. Add them with the plugin:

```shell
npm install --save-dev vite-plugin-manifest-sri
```

Then add `manifestSRI()` (from `import manifestSRI from 'vite-plugin-manifest-sri'`) to `plugins` in `vite.config.ts`, after `laravel(...)`. After the next `npm run build`, each `vite` tag carries an `integrity` attribute. Dev server tags have none.

## Tests

- Tests need no build. With no build, `vite` writes its comment, `viteAsset` returns an empty URL, and both log a warning. Pages still render.
- With a build, the helpers behave as in production. A `viteAsset` path missing from the build fails the render in the test, which catches typos.

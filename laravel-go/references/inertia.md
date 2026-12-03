# Inertia

Handlers render React, Vue or Svelte page components with props. There is no separate JSON API. Support is built in (`go.laravel.com/inertia`). New apps ship React, TypeScript, Tailwind and Vite, with the middleware already added. Client-side details (layouts, manual visits, Vue/Svelte adapters) live in the Inertia v3 docs at inertiajs.com.

## The middleware

New apps append `inertia.Middleware` to the `web` group in `bootstrap/app.go`, after `auth.Session[models.User]{}`. Every field is optional.

| Field | Sets |
|---|---|
| `Share` | `func(r *web.Request) (inertia.Props, error)`: props for every page. New apps share `name` and the session's `status`. |
| `ErrorPage` | Component that renders errors (new apps: `"Error"`). |
| `RootView` | Another root view name, e.g. `"layouts.inertia"`. |
| `Version` | `func(r *web.Request) string`: your own asset version. |
| `EncryptHistory` | Encrypt history state on every page. |
| `AllErrors` | Send every validation message per field, not only the first. |
| `RootID` | Mount element id when `createInertiaApp` does not use `app`. |
| `PreserveBigIntegers` | Send integers above `9007199254740991` as `BigInt`. |

`inertia.Render` works only on routes that run `inertia.Middleware`. Called on a route outside the `web` group (e.g. `routes/api.go`), it returns a server error.

## The root view

The first visit gets a full HTML document, `resources/views/app.html` by default. Later visits fetch only page JSON. The root view gets an `inertia.Root`:

| Field | Renders |
|---|---|
| `{{.Body}}` | Root element where Inertia mounts the page |
| `{{.Head}}` | Head metadata, then any head tags from SSR |
| `{{.Component}}` | Component name, e.g. `Users/Show` |
| `{{.Props}}`, `{{.URL}}`, `{{.Version}}` | Props, URL, asset version |
| `{{.Data}}` | Values set with `inertia.ViewData` |

- It is a normal view, so it may use helpers (`vite`, `viteReactRefresh`) and layouts.
- `inertia.ViewData(r, "theme", "dark")` before `Render` passes a value to the root view only, not as a prop. Read it as `{{.Data.theme}}`. Only full page loads use `.Data`.
- Outside debug mode, Laravel reads the Vite build once at startup. Restart the app after you rebuild assets.

## Rendering pages

- `inertia.Render("Users/Show", inertia.Props{"user": user})` renders `resources/js/pages/Users/Show.tsx`.
- With no props beyond shared data: `inertia.Render("Dashboard")`.
- Typed props: a struct with `json` tags and `Component() string` satisfies `inertia.Page`. Return `inertia.RenderPage(ShowUserPage{...})`. Fields may hold plain values or `*inertia.Prop` (`inertia.Defer`, `inertia.Lazy`, `inertia.Optional`).
- A page with no handler logic: `route.Inertia("/about", "About")`. See [routing.md](routing.md).

## Props

- `inertia.Props` maps names to JSON-encodable values, models included.
- Dot keys nest: `"auth.permissions"` becomes `permissions` inside `auth`.
- Keys keep the exact casing you write. Use the names the frontend reads, usually camelCase.
- To send a prop only sometimes, add it to the map in an `if`. A prop you never add is omitted. A nil pointer arrives as `null`.
- **Security:** every prop reaches the browser and anyone can inspect it. Send only what the page needs. Hide private struct fields with `json:"-"`, as the `User` model does for its password and remember token.
- Big integers: JavaScript is exact only up to `9007199254740991`. Set `PreserveBigIntegers: true` on the middleware, or call `inertia.PreserveBigIntegers(r)` for one page. Turn it off for one page with `inertia.PreserveBigIntegers(r, false)`. Type such props as `bigint`.

## Deferred and other props

`inertia.Defer(fn)` leaves the prop out of the first response. The client fetches it in a background request after mount.

- A prop function takes a `context.Context` and returns a value and an error. Pass a query's `Get` as is: `inertia.Defer(posts.Get)`. Laravel runs prop functions after the handler returns, with the request context.
- Frontend: wrap the content in `<Deferred data="posts" fallback={...}>`.
- All deferred props load in one follow-up request. A second argument names a group that loads in its own parallel request: `inertia.Defer(posts.Get, "posts")`.
- A prop function error fails the page like `web.Fail`. Chain `.Rescue()` to report it, leave the prop out, and still load the others.
- `inertia.Optional(comments.Get)` with `<WhenVisible data="comments" fallback={...}>` loads the prop in a partial reload when the element scrolls into view. `buffer={500}` starts loading earlier.

| Prop | Behavior |
|---|---|
| `inertia.Lazy(fn)` | Evaluated only when the response includes it. A plain function in `inertia.Props` is lazy too. |
| `inertia.Optional(fn)` | Sent only when a partial reload asks for it. |
| `inertia.Always(value)` | In every response, even partial reloads that did not ask. |
| `inertia.Merge(value)` | Appended to the client's value ("load more"). `.Prepend()` puts new items first. `.MatchOn("id")` replaces matching items. `.AppendAt("data")` merges only the list inside a paginator. |
| `inertia.DeepMerge(value)` | Merges at every depth. |
| `inertia.Once(value)` | Resolved once and cached on the client. `.For(24 * time.Hour)`, `.Until(t)`, `.Fresh(condition)`. |
| `inertia.Scroll(fn)` | Wraps a paginator for `<InfiniteScroll>`. |

Chain them: `inertia.Defer(fn).Merge()` is a deferred prop that merges. Partial reloads look like `router.reload({ only: ['posts'] })`.

## Shared data

- `Share` returns props and an error. It may query the DB, and its error fails the request like a handler error.
- A page's own prop replaces a shared prop of the same name. Every response carries shared data, so keep it lean.
- Share the user: `"auth.user": models.CurrentUser(r)`. Guests get `null`.
- `Share` runs before the handler. Wrap expensive values, or values the handler changes (e.g. a session cart count), in `inertia.Lazy` so they are evaluated at render.
- `Share` reads the user before the handler runs. Always redirect after login or logout.
- Props for one route group only: call `inertia.Share(r, "team", team)` from the group's middleware or a handler. The same override and dot-merge rules apply.

## Links and prefetching

- Use `<Link href="/posts">` instead of `<a>`. For a non-`GET` link, add `method="post" as="button"`.
- `prefetch` fetches on hover after 75 ms and caches briefly. `prefetch="mount"` fetches on mount. `cacheFor="1m"` sets the cache time.
- A prefetched page may never be seen. Skip side effects such as view counts with `if !r.IsPrefetch()`.

## Forms

- `<Form action="/posts" method="post">` exposes `errors` and `processing` through a render prop. `useForm` gives programmatic control (`data`, `setData`, `post`, `processing`, `errors`).
- Server flow: `r.Validate[StorePost]()`, then `web.Fail(err)` on error. Save, then redirect. See [validation.md](validation.md).
- On failure, Laravel redirects back and fills the `errors` prop with each field's first message, keeping input. With `AllErrors: true`, each field holds a list. Type `errors` as string lists then.
- For a check rules cannot express: `return web.Invalid("name", "This name is already in use.")`.

## Flash data

- `inertia.Flash(r, "toast", "User created!")` then a redirect. The value lands in the page's `flash` field, not its props, so it does not reappear on back navigation. Any JSON value works.
- To flash onto a page rendered directly, call `inertia.Flash` before `inertia.Render`.
- Read it with `usePage().flash`. Values are typed `unknown`, so check the type before you render.

## Redirects

- Use `web.Redirect` as usual. After `PUT`, `PATCH` or `DELETE`, the middleware turns `302` into `303` so the browser follows with `GET`.
- External URLs (e.g. Stripe checkout) or a forced full reload: `inertia.Location(url)`.

## Polling

`usePoll(5000)` reloads the page on an interval and stops on unmount. `usePoll(5000, { only: ["notifications"] }, { autoStart: false })` refreshes only those props, with manual `start`/`stop`.

## Live props

A live prop refreshes when the page receives a matching broadcast event. By default the client does a partial reload for that prop.

- `inertia.Lazy(fn).Live(events.OrderUpdated{OrderID: id})` listens on every channel the event's `BroadcastOn` returns.
- `Live` reads only the event's channels and name. It does not broadcast the event.
- Pass several events to `Live` to refresh on any of them. `inertia.Live(value, event)` makes a plain value live.
- Live props may also be `Defer`, `Optional`, `Once` or `Always`. Merging props cannot be live.
- Client: Inertia `3.11`+ (`npm install @inertiajs/react@^3.11.0 @inertiajs/vite@^3.11.0`). Pass a transport to the `live` option of `createInertiaApp`. With Reverb and React, configure Echo (`configureEcho`) and pass `echo()` from `@inertiajs/react/echo`.
- Private and presence channels need channel authorization. Locally, run `laravel reverb:start` with the app and queue worker.
- One channel only: `.LiveOn(broadcast.Private("orders"), events.OrderUpdated{})`. The zero value is enough, because `LiveOn` reads only the event name.
- The client refreshes at most once per second by default. Change it with `.Throttle(5 * time.Second)`. Events in the interval coalesce.
- Push values instead of reloading: give the event `BroadcastProps() any`, returning new values keyed by prop name. The client updates them without a request. Props the payload omits still reload.
- Broadcast with a context from `broadcast.ToOthers` to skip refreshing the tab that made the change.

> **Warning:** every subscriber on a channel gets the same payload. Broadcast only values every subscriber may see. Let per-user data refresh with a normal partial reload.

## Error pages

- With `ErrorPage: "Error"`, `resources/js/pages/Error.tsx` gets shared props plus an `error` prop: `{"status": 404, "message": "Not Found"}`. The message is the reason phrase, except on `403`, where it is the error's message (e.g. a policy denial).
- Requests that expect JSON still get JSON. Server errors in debug mode still show the debug page.
- On routes running `inertia.Middleware`, this replaces HTML error views. Unmatched URLs run no route middleware, so new apps end `routes/web.go` with a fallback returning `web.Abort(http.StatusNotFound)`.
- A dedicated page for one error type: give the error a `Respond(r *web.Request) *web.Response` that returns `inertia.Render("Billing/CardDeclined", ...).WithStatus(http.StatusPaymentRequired)`. See [errors.md](errors.md).

### Expired pages (419)

CSRF failures return `419 Page Expired`, rendered before `inertia.Middleware` runs, so the client shows it in a modal. To send the user back with a notice instead, set `Errors: web.Errors{Respond: finishError}`:

```go
func finishError(r *web.Request, res *web.Response, err error) *web.Response {
	if res.Status == 419 && r.Header.Get("X-Inertia") != "" {
		return web.Back().WithStatus(http.StatusSeeOther).With("status", "The page expired. Please try again.")
	}
	return res
}
```

- Keep the `X-Inertia` check. JSON clients still get a `419` JSON response, and cross-site form posts still get an error page.
- Keep `303`. The middleware has not run, so `302` would not become `303`, and the browser would repeat `PUT`, `PATCH` or `DELETE`.
- The notice is session flash data. Read `status` in `share` with `r.Session().Get("status")`. It arrives as `props.status`, not in `flash`. See [state.md](state.md).

## History encryption

- `EncryptHistory: true` on the middleware stops the back button from showing private pages after logout. Call `inertia.ClearHistory(r)` in the logout handler.
- Per page instead: `inertia.EncryptHistory(r)` in that handler. Opt one page out of global encryption with `inertia.EncryptHistory(r, false)`.
- It needs the Web Crypto API, so it works only over HTTPS and on `localhost`.

## Asset versioning

On a version mismatch, Inertia does a full reload so open tabs get new assets. The default version is a hash of the Vite manifest. To use your own (e.g. the release commit), set `Version: func(r *web.Request) string { return os.Getenv("RELEASE") }`.

## Server-side rendering

- Off by default. Enable it with `INERTIA_SSR=true`.
- Locally, Vite renders pages on demand while `npm run dev` runs.
- Production: build with `npm run build:ssr` and run `node bootstrap/ssr/app.js` next to the app. Laravel calls `http://127.0.0.1:13714`. Set `INERTIA_SSR_URL` for another address. See [deployment.md](deployment.md).
- If the SSR server is down or a page fails, Laravel logs it and falls back to client rendering.
- Laravel Cloud can build and run the SSR server for you.

## Testing

| Assertion | Checks |
|---|---|
| `AssertInertia(component)` | The page's component, and that the file exists in `resources/js/pages` |
| `AssertProp(path, want)`, `AssertPropMissing(path)` | A prop's value (compared as JSON), or its absence |
| `AssertDeferred(props...)` | The page loads each prop after it renders |
| `AssertFlash(path, want)` | Flash data |
| `AssertInertiaMatches(check)` | Props with fluent JSON assertions |
| `AssertTitle(text)`, `AssertMeta(name, content)` | Head metadata |

- Paths use dots: `user.name`, `users.0.name`.
- Decode values for a later step with `Prop[T]("inviteLink")` or `Flash[T](...)`.
- `AssertInertiaMatches(func(props *webtest.JSON) {...})`: `Scope` into objects, `First` for the first list item, `Each` for every item. A scope fails if any prop in it goes unasserted. End with `Etc()` to allow the rest. The top level may leave props unchecked.
- Partial reloads: `page.ReloadOnly("reviews")`, `page.ReloadExcept("reviews")`, `page.Reload()`. Each sends the client's cookies and user.
- Deferred props: `page.LoadDeferredProps()`, or `page.LoadDeferredGroups("sidebar")`.

# Views and templates

Server-rendered HTML with Go's `html/template`. New apps build most UI with Inertia ([inertia.md](inertia.md)). Views still serve htmx pages, Inertia's root view and HTML emails.

## Rendering views

- File: `resources/views/<name>.html`. Return `web.View("greeting", "James")`; the view reads data as `.`. No data: `web.View("about", nil)`.
- Nested: `resources/views/admin/profile.html` is `admin.profile`. Dots mean directories, so keep dots out of file names.
- A missing view, or a field the data lacks, gives a `500`. Debug mode names the view and line.
- Static page with no logic: `route.View("/about", "about", nil)` ([routing.md](routing.md)).
- `view.Exists(r, name)` checks app and package views, e.g. fall back from `plans.<slug>` to `plans.default`.
- `view.Render(r, name, data)` returns HTML bytes (e.g. to store a report). In a job or command pass `ctx`.
- Without a request these helpers fail the render: `csrfField`, `csrfToken`, `old`, `selected`, `checked`, `error`, `errors`, `session`, `auth`, `guest`, `can`, `cannot`, `head`. Still work: `user` (nothing), `feature` (app-wide or with a scope), `route`/`url` (from `APP_URL`), `vite`, `viteAsset`, `vendorAsset`.
- WARNING: a layout that calls `head` cannot render from a job or command. Give such views a small layout with no request helpers.

## Passing data

- A view gets one value. Pass a struct; the compiler checks every handler supplies the fields. Only exported fields and methods are visible.
- A `map[string]any` works, but a misspelled key renders nothing instead of failing.
- App-wide values: `{{config.Mail.FromAddress}}`. Other values: add a func to `ViewFuncs` in `bootstrap/app.go`.
- Per-request values: `view.Share(r, "team", team)` in middleware returns a request copy; pass it to `next`. Views read `{{with shared "team"}}`. The middleware closer to the handler wins on a name clash.
- Logged-in user: `{{user}}`, no sharing needed.
- Trusted markup: pass `template.HTML` (e.g. rendered Markdown).
- SECURITY: never convert untrusted user input to `template.HTML` without sanitizing. It renders as written and allows XSS.

## Fragments (htmx)

- `web.View("posts.create", "").Fragment("form")` renders one `define` block, without the layout.
- Serve both: call `Fragment` only when `r.Header.Get("HX-Request") != ""`.
- Failed validation without a redirect: catch `errors.AsType[*web.InputError](err)`, then `.Fragment("form").WithErrors(invalid).WithStatus(http.StatusUnprocessableEntity)`.
- No redirect means no flashed old input. Pass the typed value yourself and use it as `old`'s default. htmx does not swap a `422` by default; configure it.

## Reloading and deploying

- Debug mode reads `resources/views` from disk and reloads on change. `npm run dev` also reloads the browser.
- Otherwise views come from the binary: `resources/resources.go` embeds them, passed as the `Views` option.
- Every view parses at startup. A syntax error stops the app and names the file.

## Package views

- A package registers with `app.Views("inspire", files)` in `Register`. Reference as `inspire::quote`. Mail components use the `mail` namespace.
- Override at `resources/views/vendor/inspire/quote.html`. Copy the original with `laravel vendor:publish inspire quote`.

## Testing views

| Assertion | Checks |
|---|---|
| `AssertViewIs(name)` | Rendered view |
| `AssertViewHas(path, want)`, `AssertViewMissing`, `AssertViewPresent`, `AssertViewWhere(path, fn)` | Data passed to `web.View` (dot path of fields, keys, indexes). Not middleware-shared data |
| `AssertSee(text)` | Output text, escaped or not (`Tom & Jerry` matches `Tom &amp; Jerry`) |
| `AssertRenders(name, data)` | Whole page equals that view rendered with the request and session |

## Template basics

- `{{.Title}}`; any expression inside braces; quote attribute values.
- Every value is escaped for its place. A typed `javascript:` link renders `#ZgotmplZ`. Booleans print `true`/`false`.
- A slice prints Go format (`[go web]`); use `{{.Tags | join ", "}}`.
- Missing data: a missing field or a field through a nil pointer fails the render. Use `{{with .User}}...{{else}}...{{end}}`. A missing map key renders nothing. A nil pointer alone renders `<nil>`, so use `{{.Bio | default "No bio yet."}}`.
- Inside `<script>`, values are written as JavaScript (`const points = {{.Points}};`). In JS attributes use `{{json .Chart}}`, quoted.
- WARNING: never use `json` inside `<script>`; the output arrives as a quoted string.
- Literal braces (Vue): ``{{`{{ message }}`}}``.
- HTML comments are stripped. Use `{{/* note */}}`. Outlook conditionals: `mso`.

## Expressions

- Literals: `"str"`, `` `raw` ``, numbers, `true`/`false`. Lists and maps: `list`, `dict`.
- Fields and map keys with dots. `index` for odd keys or positions (from 0), `last`, `slice .Items 1 3`, `len`.
- Methods read like fields; args follow by space: `{{.CreatedAt.Format "January 2, 2006"}}`. A method returning a non-nil error fails the render.

| Functions | Meaning |
|---|---|
| `eq ne lt le gt ge` | Compare. `eq .Status "paid" "refunded"` matches any |
| `and or not` | Logic. `and` stops at first empty: `and .User .User.Verified` is guest-safe |
| `print`, `printf` | Join, or `fmt.Sprintf` style |
| `x \| fn` | Pipeline, passes `x` as last arg |
| `(...)` | Group a nested call |

- Different types (`1` vs `"1"`) fail with "incompatible types for comparison".
- No arithmetic: use `sum`, or compute in the handler.

## Control structures

- `{{if}} {{else if}} {{else}} {{end}}`; `{{if not .User.Verified}}`; env check `{{if eq config.App.Env "production"}}`.

| Value | Empty when |
|---|---|
| bool | `false` |
| number | `0` |
| string | `""` |
| slice, map | no items or nil |
| pointer, interface | nil |

- A struct is never empty, even a zero `time.Time`. Use `{{if not .ShippedAt.IsZero}}` or a `*time.Time`.
- `{{range $user := .Users}}...{{else}}none{{end}}`. Inside, `.` is the item and `$` is the view data.
- Maps loop in key order. `{{range $name, $score := .Scores}}`. Skip with `{{continue}}`, stop with `{{break}}`.
- Index: `{{range $i, $tag := .Tags}}{{if $i}}, {{end}}{{$tag}}{{end}}` (index empty only for the first). First item: `eq $i 0`.
- Variables: `{{$total := sum "Total" .Orders}}`; reassign with `=`. Changes persist across items and after the loop.

## Layouts, includes, components

- Layout marks slots with `{{block "content" .}}default{{end}}`. A page does `{{template "layout" .}}` and `{{define "content"}}...{{end}}`.
- A page's block replaces the default entirely. To extend, move shared markup to its own view and include it from both.
- Each view parses with its includes, so one page's `define` never leaks into another.
- Let pages set titles: wrap `{{block "head" .}}{{head}}{{end}}`, then `{{define "head"}}{{head (print "Orders for " .Customer.Name)}}{{end}}`. A `head` call inside `content` would land in `<body>`.
- Layouts may extend layouts (e.g. `admin.layout` renders `layout`). Any block can be a fragment.
- Include: `{{template "posts.card" .}}`; several values via `(dict "Post" . "Compact" true)`. `template` takes a literal name; pick dynamic names in the handler with `view.Exists`.
- Components live in `resources/views/components`. Pass wrapped content as a block: `(dict "Title" "Orders" "Content" (render "orders" .))`. `render` escapes once.
- Attributes: `{{merge .Attrs (dict "type" "button" "class" "btn")}}`. Page `class`/`style` add to defaults; other attributes replace. `true` writes a bare name; `false` omits it.

## Laravel's helpers

| Helper | Use |
|---|---|
| `viteReactRefresh`, `vite`, `viteAsset` | Asset tags (React refresh first), versioned image/font URL |
| `route "name" "param" v` | Named-route URL; extra params go to the query. A missing route or param fails the render |
| `url "/about"`, `vendorAsset "ns" "file"` | Path URL, package asset |
| `{{template "pagination::links" .Posts}}` | Paginator links |
| `head` | Title, description, social tags ([head.md](head.md)) |
| `csrfField`, `methodField "PUT"`, `csrfToken` | CSRF field, method spoofing, raw token ([state.md](state.md)) |
| `error "f"`, `errors`, `old "f" default` | First error, all errors in struct order, typed input. Bags: `{{error "email" "login"}}` ([validation.md](validation.md)) |
| `selected "f" v current`, `checked "f" v current` | Option/box state from submission or current value; text match, lists match any item |
| `auth`, `guest`, `user` | Login state, user or nothing |
| `can`, `cannot` | Ability check; add policies to `ViewFuncs` |
| `feature "flag" [scope]` | Flag value or zero value |
| `session "k"`, `shared "k"` | Session value, middleware-shared value |

- `old` never returns password fields. A nil pointer default shows nothing.
- Single checkbox: put `<input type="hidden" name="published" value="0">` before the box, so an unchecked box stays unchecked.
- `can` example: `"updatePost": func(post models.Post) auth.Ability[models.User] { return policies.UpdatePost(&post) }`, then `{{if can (updatePost .)}}`.
- WARNING: hiding a link does not protect the action. The handler must still call `auth.Authorize`.
- Session helpers (`csrfField`, `csrfToken`, `old`, `selected`, `checked`, `error`, `session`) render nothing outside the `web` group.

## Formatting and lists

| Function | Result |
|---|---|
| `upper`, `lower`, `title` | Case |
| `date "Jan 2, 15:04" ["America/Chicago"] .T` | Time in layout (default `January 2, 2006`); skip location for `date` columns |
| `forHumans`, `compactForHumans` | `3 minutes ago` / `3m ago`; `today` for today's `date.Date` |
| `now` | App clock (moves with test time travel) |
| `default` | Fallback for `""`, `0`, nil, zero time |
| `round [n]` | Rounds; `numeric.Decimal` keeps decimals exactly |

- `date`, `forHumans`, `compactForHumans` render nothing for nil or zero values.

| Function | Result |
|---|---|
| `list`, `join` | Build list, join to text |
| `first`, `last`, `reverse`, `unique` | Items |
| `sort ["Field"]`, `pluck "Field"` | Order, field of each |
| `groupBy "Field"` | Groups with `Key`, `Items` |
| `batch 3` | Rows for a grid |
| `sum`, `min`, `max ["Field"]` | Totals (exact for `numeric.Decimal`); `min`/`max` of empty return nothing |
| `seq [first] last` | 1..last or first..last |

- Fields may be nested (`Author.Name`) or map keys.

## Functions of your own

- `ViewFuncs: func(ctx context.Context) template.FuncMap {...}` in `bootstrap/app.go`. Read the request or app from `ctx`; use `date.Now(ctx)` for time.
- Add package funcs: `str.Limit`, `str.Plural`, `number.Cents[int64]` (generics need `[T]`). More: `str.Excerpt`, `number.FileSize`, `date.ForHumans`.
- Values pass as-is. A func taking `string` fails on `type Status string` with "wrong type for value; expected string". Take `any` and use `fmt.Sprint`, or take your type.
- Your func overrides a helper with the same name. Packages add funcs via `app.ViewFuncs`.

## Whitespace and debugging

- `{{- range .Items}}` trims whitespace on that side. Put a space after `-`; `{{-3}}` is the number -3.
- Parse errors and undefined funcs stop startup, naming the file.
- A misspelled field or view name fails only when that line renders (`500`). Test every branch of each view.
- `{{dump .Invoice.LineItems}}` prints Go syntax in `<pre>`. It renders only in debug mode.

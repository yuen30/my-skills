# Head metadata

Crawlers and link previews read the first HTML response before JavaScript runs, so titles, descriptions and social tags render on the server. Describe them with a `head.Head`; it works for views and Inertia pages.

## Rendering

- Views: call `{{head}}` in the layout's `<head>`, after `charset` and `viewport`, before `vite`.
- Call `head.Merge(r, head.Head{...})` before the handler returns; the head renders with the view.
- A view may pass its own title: `{{head "Users"}}`. It goes through the title template and beats handler titles. Layout pattern: [views.md](views.md).
- Inertia: the root view renders `{{.Head}}`. Laravel also sends a `head` prop; enable `serverHead: true` in `createInertiaApp` (new apps do).
- Leave out Inertia's client `title` callback; the server applies the title template. Use `<Head>` only for tags the server does not render. If both set `<title>`, the client wins after hydration; crawlers still see the server title.
- A partial reload (`router.reload({ only: [...] })`) omits the `head` prop and keeps existing tags. See [inertia.md](inertia.md).

## Defaults

Set the `Head` option in `bootstrap/app.go`:

```go
Head: head.Config{
	Defaults: head.Head{
		Description: "Build something great.",
		Canonical:   head.CurrentURL(),
		Type:        "website",
		SiteName:    "Laravel",
		TwitterCard: "summary_large_image",
	},
},
```

- `head.CurrentURL()` is the current URL without query string. Keep params: `head.CurrentURL("page")`. Fixed URL: `head.CanonicalURL("/posts/1")`.

## Titles

- Template defaults to `%s · <app name>` (`About · Laravel`). No title renders the app name alone.
- A `Title` in `Defaults` renders as written, without the template.
- Change per app or route group with `TitleTemplate: "%s | Laravel News"`.
- Raw title for one page: `head.Merge(r, head.Head{Title: "...", TitleTemplate: "%s"})`.

## Error pages

- Default title is the status reason phrase (`Not Found · Laravel`).
- `head.Config{Errors: func(status int) head.Head {...}}`, e.g. `Robots: "noindex, follow"` and a 404 description.
- Error metadata overrides route and handler metadata, for error views and the Inertia error page.
- A custom `Render` that builds its own page must call `head.ErrorPage(r, status)` first ([errors.md](errors.md)).
- Error pages omit the canonical link unless error metadata sets one.

## Route and page metadata

- Fixed metadata: `route.View(...).WithHead(head.Head{Title: "Contact Us"})`, or on a group: `route.Prefix("/admin").WithHead(head.Head{Robots: "noindex, nofollow"})` ([routing.md](routing.md)). Most specific wins: route over group, inner group over outer.
- Request metadata: `head.Merge(r, ...)` in a handler or middleware, or with the `ctx` a handler passes down. Call it many times; later calls win.
- Shared per model: give the model `func (p Post) Head() head.Head`, then `head.Merge(r, post.Head())`.

## How layers combine

Lowest to highest priority:

1. App name (fallback title).
2. `head.Config` defaults.
3. Route group metadata, then route metadata.
4. Each `head.Merge`, in call order.
5. Title passed to `{{head "..."}}`.
6. On error pages: reason phrase title, then `Errors` metadata.

- Per field, the highest layer that sets it wins; lower layers keep other fields.
- `Meta`, `Links`, `ThemeColors`, `Icons`, `Preconnect`, `Preloads`, `Feeds` combine across layers. A higher layer replaces matching entries (same `Meta` name, same `ThemeColor` media, same link `Rel` + `Hreflang`).
- `Images` replace lower layers' images.
- `Schemas` add to lower layers' schemas.

## Open Graph and Twitter

- Any Open Graph field (like `Type`) makes `og:title` and `og:description` fall back to title and description.
- A `TwitterCard` makes Twitter tags fall back to Open Graph values.
- Override with `Meta: map[string]string{"og:title": "Read this first"}`. `Meta` beats fallbacks; Twitter follows a set `og:title`/`og:description`.
- `Images: []head.Image{{URL, Alt, Width, Height}}`. Relative URLs become absolute.

## Icons, hints, other tags

| Field | Example |
|---|---|
| `ThemeColors` | `{Color: "#111827", Media: head.Dark}` |
| `Icons` | `{Href: "/favicon.svg", Type: "image/svg+xml"}`, `head.AppleTouchIcon("/apple-touch-icon.png", "180x180")` |
| `Manifest` | `"/site.webmanifest"` |
| `Preconnect` | `[]string{"https://fonts.bunny.net"}` |
| `Preloads` | `{Href, As: "font", Type}`; fonts get `crossorigin` unless `CrossOrigin` is set |
| `Feeds` | `head.Atom(href, title)`, `head.RSS(...)` |
| `Meta` | Open Graph names (`og:locale`, `article:author`) render `property`; others render `name` |
| `Links` | `{Rel: "alternate", Href: "/fr/posts", Hreflang: "fr"}` |

- Paginated lists: `head.Merge(r, head.Paginated(posts))` keeps `page`/`cursor` in the canonical and adds `prev`/`next` links.

## Structured data

- `Schemas: []head.Schema{...}` renders `<script type="application/ld+json">` tags.
- `head/jsonld` types: `Article`, `BlogPosting`, `Product`, `Offer`, `Brand`, `Breadcrumbs`, `FAQ`, `Organization`, `Person`, `WebPage`, `WebSite`. Example: `jsonld.Product{Name, Offers: &jsonld.Offer{Price, Currency, Availability: jsonld.InStock}}`.
- Describe the site once with `jsonld.WebSite` in defaults; pages add theirs.
- Other types: `jsonld.Thing{"@type": "Recipe", "name": "Pancakes"}`, or a struct with `SchemaType() string`.
- Mark empty fields `omitzero`. A schema with an empty value fails the page with a `500`; debug mode names the path.

## Testing

| Assertion | Checks |
|---|---|
| `AssertTitle(text)` | Single `<title>` with text |
| `AssertMeta(name, content)` | `<meta>` by `name` or `property` |
| `AssertMetaMissing(name)` | No such `<meta>` (e.g. `robots`) |
| `AssertLink(rel, href)` | `<link>` with rel and URL |
| `AssertLinkMissing(rel)` | No such `<link>` (e.g. `canonical` on an error page) |
| `AssertSchema(type)` | JSON-LD with that `@type` |

- Works on HTML `<head>` and the Inertia `head` prop alike.
- Partial reload check: `client.Get("/products/1").ReloadOnly("reviews").AssertPropMissing("head")`.

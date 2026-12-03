# Pagination

Paginators work with the [query builder](queries.md) and models. `r.Page(15)` reads the `page` query param and sets 15 rows per page. `Paginate` fetches that page and builds the surrounding links. Return the paginator as JSON, pass it to [Inertia](inertia.md), or render it in a [view](views.md).

```go
subs, err := db.Table("subscribers").OrderBy("email").Paginate[Subscriber](r, r.Page(15))
if err != nil {
	return web.Fail(err)
}
return web.JSON(subs)
```

- Always order the query, so rows stay on the same page between requests.
- `Paginate` returns `*pagination.Paginator[T]` and runs a second COUNT query.
- `SimplePaginate` skips the count, returns a `SimplePaginator`, and offers only Previous/Next.

## Models

```go
posts, err := model.Query[models.Post]().WhereNotNull("published_at").
	Latest("published_at").Paginate(r, r.Page(15))
```

- Model `Paginate` takes no type argument.
- It eager-loads `With` relations, like `Get`.
- `posts.Map(func(p models.Post) PostSummary {...})` returns a new paginator with each item transformed; pages and links stay the same.

## Cursor pagination

`Paginate`/`SimplePaginate` use `offset`. Deep pages read and discard every skipped row (page 500 → `offset 7485`), and inserts during paging shift rows, so duplicates can appear. `CursorPaginate` stores the last row's ordered values in an opaque `cursor` param. The next query uses `where (created_at < ? or (created_at = ? and id < ?)) ... limit 16`, which an index can serve; the extra row detects whether there is a next page.

```go
posts, err := model.Query[models.Post]().Latest("created_at").Latest("id").CursorPaginate(r, r.Page(15))
```

- Best for feeds, infinite scroll and large tables. There are no numbered links, so use `Paginate` when you need them.
- Order by columns that together identify each row uniquely, e.g. a timestamp then `id`. An unordered query pages by `id`. Ordered columns can't be NULL.

## Methods

| Method | On |
|---|---|
| `Items()`, `PerPage()`, `HasMorePages()`, `PreviousPageURL()`/`NextPageURL()` (`""` at the ends), `Map(fn)`, `WithQueryString()`, `Appends(values)`, `WithPath(path)` | all |
| `CurrentPage()` (1-based), `URL(page)` | `Paginator`, `SimplePaginator` |
| `Total()`, `LastPage()`, `Links()`, `OnEachSide(n)` | `Paginator` |
| `PreviousCursor()`/`NextCursor()` (zero cursor at the ends), `OnFirstPage()` | `CursorPaginator` |

## URLs

- By default, links keep the current URL and add only `page`, so other query params (search, sort) are dropped.
- `WithQueryString()` keeps every param, including ones the handler never reads.
- `Appends(url.Values{"search": {s}})` keeps only the params you list and drops empty values.
- `WithPath("/admin/users")` builds links on another path.
- These three return a new paginator and leave the original unchanged. Return or pass on the result.

## Several paginators on one page

Use `r.PageNamed("users", 15)` and `r.PageNamed("posts", 15)`. Each reads and writes its own param (the cursor too). Call `WithQueryString()` on both, so paging one list keeps the other list's position.

## Specific page

- The page comes from elsewhere (e.g. a JSON body): `page := r.Page(15); page.Number = body.Page`. For cursors, set `page.Cursor` from `pagination.ParseCursor(text)`.
- In commands and tests there is no request: `Paginate(ctx, pagination.Page{Number: 2, Size: 15})`. Without a `URL`, links start from `/`.

## Manual paginator

For raw SQL or API data: fetch one page with `limit page.Size offset page.Offset()`, count the total, then `pagination.New(items, total, page)`.

## JSON

Paginators implement `json.Marshaler`. `Paginator` emits:
- `current_page`, `data`
- `first_page_url`, `last_page_url`, `prev_page_url`, `next_page_url`
- `from`, `to`, `last_page`, `per_page`, `total`
- `path`, `links`

- Each `links` entry is `{url, label, page, active}`. The list shows the first 2 pages, 3 pages on each side of the current page, and the last 2. Gaps appear as `{url: null, label: "..."}`. `OnEachSide(1)` narrows the window.
- `SimplePaginator` drops `last_page`, `last_page_url`, `links` and `total`, and adds `current_page_url`.
- `CursorPaginator` emits `data`, `path`, `per_page`, `next_cursor`, `next_page_url`, `prev_cursor` and `prev_page_url`.

## Views

```go
return web.View("posts.index", posts)
```
```html
{{range .Items}}<article>{{.Title}}</article>{{end}}
{{template "pagination::links" .}}
```

- `pagination::links` renders numbered Tailwind links and nothing when all items fit on one page. Simple and cursor paginators can't number pages, so use `pagination::simple` (Prev/Next, works with every paginator).
- Tailwind only generates classes it finds. New apps list the pagination classes in `resources/css/app.css` with `@source inline("flex items-center justify-between gap-1 rounded-md border ...")`. If that line is missing, the links render unstyled. See [vite.md](vite.md).
- For custom markup, range `.Links`. Each has `URL`, `Label` (plain text: `« Previous`, `2`, `...`), `Page` and `Active` (use it for `aria-current="page"`).
- To restyle the links, run `laravel vendor:publish pagination` and edit `resources/views/vendor/pagination/link.html`.

## Inertia

Pass `inertia.Props{"users": users}` and map `users.links` to `<Link href={link.url}>`. The JSON labels contain HTML entities (`&laquo; Previous`), so the docs render them with `dangerouslySetInnerHTML`. This is safe only because Laravel generates the labels. Never feed user-controlled text through it unsanitized. Extract a `<Pagination links={...} />` component.

## Infinite scroll

```go
"posts": inertia.Scroll(func(ctx context.Context) (any, error) {
	return model.Query[models.Post]().Latest("id").CursorPaginate(ctx, r.Page(15))
}),
```

- Scroll requests ask for only `posts`, so other props (e.g. `inertia.Lazy` ones) don't run. `inertia.Scroll` also accepts a paginator you already fetched, but then every query runs on every request. Prefer passing a func.
- In React, use `<InfiniteScroll data="posts" loading={...}>`. Add `manual` plus a `next={({loading, fetch, hasMore}) => ...}` render prop for a "Load more" button.

# Search

The `search` package adds full-text and semantic search to models. Tag the fields on the model. `search.Query` returns models that you can filter, order and paginate.

```go
type Post struct {
	ID        int64     `json:"id"`
	UserID    int64     `json:"user_id" search:"filterable"`
	Title     string    `json:"title" search:"text,weight=3"`
	Body      string    `json:"body" search:"fulltext"`
	Published bool      `json:"published" search:"filterable"`
	CreatedAt time.Time `json:"created_at" search:"filterable,sortable"`
}

posts, err := search.Query[models.Post](terms).WhereEq("published", true).Limit(15).Get(r)
```

## Setup

- List a zero value of each searchable model in `Searchable: []any{models.Post{}}` (`bootstrap/app.go`). Boot fails if a listed model has no search tags or has an unknown tag.
- Model definitions and queries stay the same across engines. To switch engines, change the env vars.

| Env | Default | Does |
|---|---|---|
| `SEARCH_ENGINE` | `database` | `database`, `meilisearch`, `typesense`, `turbopuffer`, `discard` |
| `SEARCH_QUEUE` | `false` | Runs index syncs as queued jobs |
| `SEARCH_PREFIX` | none | Prefixes every index name and sync lock key (for example `staging_`) |

## Engines

| Engine | Env | Notes |
|---|---|---|
| `database` | none | Uses `like` plus native full-text indexes on PG/MySQL/MariaDB. Also supports SQLite. No separate copy of the data |
| `discard` | none | Stores, finds and embeds nothing. Use it on staging that shares the prod DB |
| Meilisearch | `MEILISEARCH_HOST` (default `http://localhost:7700`), `MEILISEARCH_KEY` | The key is optional on a local server without a master key |
| Typesense | `TYPESENSE_HOST` (`localhost`), `TYPESENSE_PORT` (`8108`), `TYPESENSE_PROTOCOL` (`http`), `TYPESENSE_API_KEY` | |
| Turbopuffer | `TURBOPUFFER_API_KEY`, `TURBOPUFFER_REGION` (default `gcp-us-central1`) | Hosted, built on object storage |

### Indexes

`laravel search:index [Post]` creates missing indexes and pushes settings derived from the tags.

- **Meilisearch**: required before filters, sorts or embedders. Meili rejects them until the settings are pushed. The command waits for the settings update to finish.
- **Typesense**: creates a missing collection on the first write. Run the command after adding tagged fields.
- **Turbopuffer**: creates the namespace and schema on every write. Running the command pushes schema changes early.
- **`database` / `discard`**: nothing to do.
- Typesense and Turbopuffer cannot change an existing field's type. After changing a tagged field's Go type, run `search:delete-index`, then `search:index`, then `search:import`.
- `search:index` is safe to rerun, so you can put it in the deploy script before `search:import`.
- Searching a missing index returns empty results, not an error. If a new server finds nothing, check that `SEARCH_PREFIX` matches the prefix used when the indexes were created.
- `search:delete-index Post` or `search:delete-index old_posts` drops the documents and settings. The prefix is added unless the name already has it. A missing index still succeeds, so the command is safe in scripts.

## Tags

| Tag | Purpose |
|---|---|
| `text` | Searchable text. Every searchable model needs at least one text field. Strings only |
| `weight=N` | Ranks the field higher on engines that support weights. Ignored by `database` |
| `filterable` | Usable in `Where*` |
| `sortable` | Usable in `OrderBy`/`Latest`/`Oldest` |
| `prefix` | `database` only: `terms%` match, can use a normal index (emails, slugs) |
| `fulltext` | `database` only: word-based search ranked by relevance. Needs `table.FullText("body")` on PG/MySQL/MariaDB ([schema.md](schema.md)) |

- Combine tags with commas: `search:"text,filterable"`.
- `filterable`/`sortable` work on strings, numbers, bools, `time.Time`, and types that marshal to text (for example `uuid.UUID`).
- Untagged columns (for example `stripe_customer_id`) never reach the index.
- The primary key is always indexed and can be filtered and sorted without a tag. It cannot be tagged as text. If the terms might be an ID, look the row up by key in the handler.

### Engine differences

- `database`: `text` is a case-insensitive `%terms%` match. Dedicated engines treat `prefix`/`fulltext` the same as `text`.
- Meilisearch and Typesense match whole words and word prefixes, with typo tolerance, not arbitrary substrings. `onara` does not match "Carbonara", but `otw` matches "Otwell".
- Typesense stores the primary key as text. You cannot sort by it or use `WhereLt/Le/Gt/Ge` on it. Only `WhereEq/Ne/In/NotIn` work.
- Turbopuffer treats the last word as a prefix. It cannot sort when terms are given, so `OrderBy`/`Latest`/`Oldest` return an error unless the terms are blank.

## Which index, which rows

- The index name defaults to the table name plus `SEARCH_PREFIX`. On `database`, the index is the table itself. To override it, define `func (Post) SearchIndex() string { return "articles" }` (for example, when two models share one table).
- `func (Post) SearchIndexed(q *model.Builder[Post]) *model.Builder[Post]` narrows which rows are searchable, for example `q.WhereEq("published", true)`. Every search, sync and import starts from it. It accepts any condition and `With`.

## Querying

- Terminal methods: `Get`, `First` (a `*db.NotFoundError` when nothing matches, which gives a 404), `Keys` (primary keys only), `Paginate`, `SimplePaginate`. Use `Limit(n)` to cap results.
- Results are ranked by relevance by default. `OrderBy`, `OrderByDesc`, `Latest` and `Oldest` override the ranking.
- Filters: `WhereEq`, `WhereNe`, `WhereLt`, `WhereLe`, `WhereGt`, `WhereGe`, `WhereIn`, `WhereNotIn`. Every `Where` must pass (AND). For OR on one field, use `WhereIn`.
- `When(cond, func(q *search.Builder[T]) *search.Builder[T])` adds a filter only when `cond` is true.
- `With("user")` eager-loads relationships ([relationships.md](relationships.md)).
- `Paginate(r, r.Page(15))` and `SimplePaginate` return the usual paginators ([pagination.md](pagination.md)). Page links keep the whole query string. `SimplePaginate` skips the count.
- Pass filter values in the field's Go type (an int for `team_id`, a `time.Time` for `created_at`). Values go to the engine as given, and a `time.Time` is converted to Unix seconds. Parse query-string values before you filter.
- You can filter only on the primary key or `filterable` fields, and sort only on the primary key or `sortable` fields.

> SECURITY: In multi-tenant apps, tag the foreign key `filterable` and add `WhereEq("team_id", team.ID)` to **every** search.

### Engine options

- `Options(map[string]any{...})` merges native parameters into the request, such as Meili `facets`. `Raw(r)` returns the full response as `map[string]any`. Both return an error on `database`.
- An option with the same name as a Laravel parameter replaces Laravel's value. For example, `per_page` overrides `Limit`/`Paginate`.
- A native filter option (Meili `filter`, Typesense `filter_by`) replaces **all** filters Laravel builds, including tenant filters. Use it to express OR across fields.

> SECURITY: A native filter drops your `WhereEq("team_id", …)`, so re-include every tenant condition in the expression. Build it only from typed values such as IDs (`%d`). Never put raw user strings into the filter with `Sprintf`.

## Semantic search

- Define `func (Post) SearchEmbeddingDimensions() int { return 1536 }` (the dimension count of the embedding model).
- Where vectors are stored:
  - Meili, Typesense and Turbopuffer store them in the index. Run `search:index` (Meili/Typesense), then `search:import`.
  - `database` uses a nullable `embedding` vector column on the table. Supported on PG with pgvector and MariaDB 11.7+. The model needs no field for it. Add it in a migration with `schema.EnsureVectorExtension(ctx)` and `table.Vector("embedding", 1536).Nullable()`. On PG, add `.Index()` or `table.VectorIndex("embedding")` for HNSW ([schema.md](schema.md)).
- Laravel calls no provider itself. Implement `search.Embedder` (`Embed(ctx, texts []string) ([]db.Vector, error)`, one vector per text, same order) and register it as `SearchEmbedder` in `laravel.Options`.
- Models are embedded on sync, up to 100 rows per call. On `database`, models are embedded after `model.Create` and after updates to tagged fields, without triggering another sync. Run `search:import` to embed existing rows.
- Embedded text defaults to the non-empty `text`/`prefix`/`fulltext` fields, joined with blank lines. `SearchEmbeddingInput() string` overrides it. Defining it syncs on every update unless you also define `SearchNeedsReindex`. Blank input skips the embedder and clears the stored embedding.
- `Semantic()` ranks by cosine similarity to the embedded terms.
  - `database` keeps only results with similarity ≥ `0.4` by default. Meili, Typesense and Turbopuffer have no cutoff.
  - `MinSimilarity(0.5)` sets the cutoff. It returns an error on Turbopuffer. On Meilisearch it is a ranking-score threshold (unrelated text scores about 0.5).
  - Tune the cutoff on your own data.
- Filters, `With`, `Limit` and terminal methods work as usual. `OrderBy`/`OrderByDesc`/`Latest`/`Oldest` on a semantic search return an error. Empty terms also return an error, so fall back to text search when the box is empty.
- `Hybrid()` merges the text and semantic rankings. Use `Weights(text, semantic)` (default `1, 1`). `MinSimilarity` applies to the semantic half. Each engine merges differently, so the order differs between engines.

### Engine-side embedding

No `SearchEmbeddingDimensions`, no `SearchEmbedder`: set an env var, then `Semantic()`/`Hybrid()` work.

| Engine | Env | Notes |
|---|---|---|
| Typesense | `TYPESENSE_EMBEDDING_MODEL` (for example `ts/all-MiniLM-L12-v2`) | `search:index` adds a computed `embedding` field |
| Turbopuffer | `TURBOPUFFER_EMBEDDING_MODEL` | Writes an `embedding_input` attribute. Billed per token, so import once, not on every deploy. Existing docs need delete-index + index + import |
| Meilisearch | `MEILISEARCH_EMBEDDING_SOURCE` (`huggingFace`/`openAi`), `MEILISEARCH_EMBEDDING_MODEL`, `MEILISEARCH_EMBEDDING_API_KEY` (OpenAI) | Must run `search:index`, even with no data. Embeds the first 400 bytes. Rerun after changes. `MEILISEARCH_EMBEDDER=<name>` uses your own embedder and leaves its settings untouched |

## Keeping the index in sync

- `model.Create`/`Update`/`Save`/`Delete` on a searchable model sync **after the tx commits**. Nothing syncs on rollback.
- Typesense and Turbopuffer show the write right away. Meilisearch applies it asynchronously, so expect a short lag.
- Each sync re-reads the row through `SearchIndexed`. If the row still matches, it is upserted. Otherwise (unpublished or deleted), it is removed from the index.
- With only tags, an update syncs only when a tagged field changed, so `model.Increment(r, &post, "views", 1)` skips the sync. With `SearchIndexed` or `SearchEmbeddingInput` defined, every update syncs. To limit this, define `SearchNeedsReindex(e model.Updated[Post]) bool` (check `e.Changed(col)`).
- If the engine fails, the DB write still succeeds, and the model write returns `nil` (inside or outside `db.Transaction`). The error goes to the error reporter. Recover with queued syncs, `search.Sync`, or `search:import`. `search.Sync` returns its errors to the caller.
- `database` has no index to sync, except embeddings.

### Queued syncs

- `SEARCH_QUEUE=true` is recommended in prod, so a slow engine never delays requests ([queues.md](queues.md)).
- A queued sync carries the key and re-reads the latest row.
- Single-row syncs are debounced for 5s (max wait 1 min).
- It retries up to 10 times (backoff 1, 5, 30s), then goes to failed jobs as `search: syncing models.Post 42: ...`.
- Each single-row sync takes a row lock in the default cache, so an older sync cannot overwrite a newer one. A locked row is released back to the queue after 1s, which counts as a try. Debounces and locks live in the cache, so use a shared store (`database`/`redis`) in prod ([cache.md](cache.md)).
- To tune the debounce, set `cfg.Search.DebounceFor` and `cfg.Search.MaxWait` in the `Configure` callback ([configuration.md](configuration.md)).

### Bulk writes

- `db.Table(...).Update`/`Insert` dispatch no model events, so nothing syncs. Call `search.Sync(r, x)` with a model, a slice or a model query.
- `search.Sync` re-reads through `SearchIndexed` in 500-row chunks. It upserts matches and removes missing or non-matching keys. With `SEARCH_QUEUE=true`, it queues one job per 500 rows, without debounce.
- Bulk delete: a query cannot find deleted rows. `Pluck` the keys **before** the delete, then sync `[]models.Post{{ID: id}, ...}`.

### Muting

- `search.Muted(ctx)` returns a derived ctx with syncing off. Other listeners still run. An explicit `search.Sync` still syncs. Use it for big imports followed by `search:import`.
- `event.Muted` skips every listener, including the sync ([events.md](events.md)).

### Import / flush

- `laravel search:import Post` (or `models.Post`) upserts every `SearchIndexed` row in chunks of 500, or queues one job per 500 when queued. `--fresh` clears the index first.
- For models with `SearchEmbeddingDimensions`, import also regenerates embeddings, on `database` too. Embeddings go in batches of 100, so import is slow on big tables. Rerun after changing the embedding model or the embedded text.
- `laravel search:flush Post` removes all documents and does not re-import.

## Custom engines

Implement `search.Engine`:

```go
type Engine interface {
	Upsert(ctx context.Context, index *search.Index, documents []search.Document) error
	Delete(ctx context.Context, index *search.Index, keys []any) error
	Search(ctx context.Context, index *search.Index, request search.Request) (search.Hits, error)
	Flush(ctx context.Context, index *search.Index) error
	SyncIndex(ctx context.Context, index *search.Index) error
	DeleteIndex(ctx context.Context, name string) (bool, error)
}
```

- Laravel validates filters and sorts and loads the models. The engine sees only `search.Request` and returns keys.
- `SyncIndex` creates the index and pushes settings. `search:index` calls it.
- Register the engine with `app.SearchEngine("algolia", algolia.New())` in `Register`, then set `SEARCH_ENGINE=algolia`. Packages register engines the same way ([packages.md](packages.md)). An app engine overrides a package engine with the same name.

## Testing

- Run tests on `database`. New apps set `"SEARCH_ENGINE": "database"` in `tests/tests.go` (`laraveltest.Env`). Search with `client.Context()`.
- Use `discard` if most tests do not search. A searching test then sets `database` again with `laraveltest.Env`. `discard` never calls the embedder.
- Put dedicated-engine and semantic tests in a `//go:build integration` file. Set `SEARCH_ENGINE` and a dedicated `SEARCH_PREFIX` (`test_blog_`), and run with `go test -tags integration ./...`.

> NOTE: On MySQL/MariaDB, full-text search cannot see uncommitted rows, and refreshed tests never commit. Insert those rows with `laraveltest.SeedOnce`. See [testing.md](testing.md).

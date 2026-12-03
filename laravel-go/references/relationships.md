# Model Relationships

A relationship is a model field with a `model:"<kind>"` tag. Reading the field **never runs a query**: load with `With`/`model.Load`, or query with `model.Related`. Every query takes a ctx (`r`). So N+1 can't happen silently. Models basics: [models.md](models.md).

```go
type Post struct {
	ID     int64 `json:"id"`
	UserID int64 `json:"user_id"`

	User     *User     `json:"user,omitzero" model:"belongs_to"`
	Comments []Comment `json:"comments,omitzero" model:"has_many"`
}

post, err := model.Query[models.Post]().With("user", "comments").FromRoute(r, "post")
```

Relationship name = field name in snake_case (`BlogPosts` → `blog_posts`). Pass it to `With`, `Has`, etc. A misspelled name panics and lists the valid ones:
`model: Post has no relationship "coments": its relationships are user, comments`

## Kinds

| Tag | Field type | Holds |
|---|---|---|
| `has_one` | `*Profile` | Model whose FK points here |
| `has_many` | `[]Comment` | Models whose FK points here |
| `belongs_to` | `*User` | Model this FK points to |
| `belongs_to_many` | `[]Tag` | Models linked by a join table |
| `has_one_through,through=car.owner` | `*Owner` | One model two hops away |
| `has_many_through,through=environments.deployments` | `[]Deployment` | Many models two hops away |
| `morph_to` | interface (`Commentable`) | Parent of one of several types |
| `morph_one,name=imageable` | `*Image` | Model whose type+key columns point here |
| `morph_many,name=commentable` | `[]Comment` | Models whose type+key columns point here |
| `morph_to_many,name=taggable` | `[]Tag` | Models linked by a polymorphic join table |
| `morphed_by_many,name=taggable` | `[]Post` | One type linked by a polymorphic join table |

## Tag options

Add after the kind: `model:"belongs_to,foreign_key=author_id"`.

| Option | Used by | Meaning / default |
|---|---|---|
| `foreign_key` | has_one/many, belongs_to | has_one/many: related column (this type snake + `_id`). belongs_to: this model's column (relationship name + `_id`) |
| `local_key` | has_one/many | This model's column the FK matches (default ID) |
| `owner_key` | belongs_to | Related model's column the FK matches (default ID) |
| `table` | belongs_to_many, morph_to_many/morphed_by_many | Join table |
| `parent_column` | belongs_to_many, morphed_by_many | This model's column in the join table |
| `related_column` | belongs_to_many, morph_to_many | Related model's column in the join table |
| `name` | morph kinds | `morph_to` field name / prefix of type+key columns |
| `through` | *_through | `first.second` relationship names |
| `of_many` | has_one, morph_one, has_one_through | Pick one of many |
| `scope` | all except `morph_to` | Filter method on related model |

Nullable belongs_to FK: make the key field a pointer (`EditorID *int64`). No row → nil `Editor`.

## Belongs to many

| Option | Default | `Post`+`Tag` |
|---|---|---|
| `table` | Both type names snake, alphabetical, joined `_` | `post_tag` |
| `parent_column` | This type snake + `_id` | `post_id` |
| `related_column` | Related type snake + `_id` | `tag_id` |

Declare on both models. Create the join table in a migration ([migrations.md](migrations.md), [schema.md](schema.md)) with `ForeignID(...).Constrained().CascadeOnDelete()` on both keys and `table.Unique("post_id", "tag_id")`, so a link can't repeat.

## Has one of many

`` LatestOrder *Order `model:"has_one,of_many=latest"` ``

| `of_many` | Picks |
|---|---|
| `latest` / `oldest` | Largest / smallest ID |
| `max:placed_at` / `min:price` | Largest / smallest column value |

- Tie: `max:` picks larger ID, `min:` smaller ID. NULL column value is never picked.
- Nil when no rows.
- `WhereHas`/`WithQuery` conditions apply **after** the pick: "users whose latest order is pending", not "users with any pending order".
- For "latest among paid orders", use `scope` instead: scope applies **before** the pick.

## Through relationships

- `through=environments.deployments`: first hop on this model, second on the intermediate model.
- Each hop must be `has_one`, `has_many`, `morph_one` or `morph_many`, without `of_many`. Keys come from the hops, so no key options.
- Put `of_many` on the through relationship itself.
- Works with `With`, `WithCount`, `Has`, `WhereHas`, `model.Related`. The query joins the intermediate table, so filter on it: `WhereEq("environments.name", "production")`.
- **Read-only.** `model.CreateRelated` through it panics. Create via the intermediate model: `model.CreateRelated(r, &environment, "deployments", &d)`.

## Filtered relationships (`scope`)

```go
func (Post) Published(q *model.Builder[Post]) *model.Builder[Post] { return q.WhereNotNull("published_at") }

PublishedPosts []Post `json:"published_posts,omitzero" model:"has_many,scope=Published"`
```

- Applies everywhere: `model.Related`, `With`, `WithCount`, `Has`, `WhereHas`, `DoesntHave`, aggregates, nested `FromRoute`.
- Missing method or wrong signature: panics on first use, names the expected method.
- `belongs_to_many` scope may filter join columns: `q.WhereEq("role_user.level", "admin")`.
- **Writes don't set scope columns.** `CreateRelated` via `published_posts` makes a draft unless you set `PublishedAt`. `Attach` via `admin_roles` uses the column default, so pass `level` with `AttachWith`.
- `Detach`, `Sync`, `Toggle`, `UpdateJoinRow` via a filtered relationship touch only scoped join rows.
- One join row per role: attaching a role already held at another level fails on the unique index. Promote with `model.UpdateJoinRow(r, &user, "roles", role.ID, db.Values{"level": "admin"})` via the unfiltered relationship.
- Combine with `of_many` and `through` (`through=published_posts.comments`).

## Querying related models

`model.Related[models.Post](user, "posts")` returns a model query already limited to that parent's rows. All clauses and read methods work (`Get`, `Count`, `Delete`, `Exists`, paginators).

- Your conditions join the parent condition with `and`. **`OrWhere` joins with `or` and matches other parents' rows.** Wrap or-conditions in `WhereGroup`.
- `belongs_to_many`: reads through the join table.
- Not available for `morph_to`.

## Filtering by related models

| Method | Keeps parents with |
|---|---|
| `Has("posts")` | At least one |
| `WhereRelation("posts", "votes", ">", 10)` / `WhereRelationEq` | At least one matching |
| `WhereHas("posts", fn)` | At least one `fn` matches (needed for several conditions, scopes, `morph_to`) |
| `DoesntHave("posts")` | None |
| `WhereDoesntHaveRelation(...)` / `WhereDoesntHaveRelationEq` | None matching (includes no rows) |
| `WhereDoesntHave("posts", fn)` | None `fn` matches (includes no rows) |

- `Or` versions: `OrHas`, `OrDoesntHave`, `OrWhereRelation`, `OrWhereRelationEq`, `OrWhereDoesntHaveRelation`, `OrWhereDoesntHaveRelationEq`, `OrWhereHas`, `OrWhereDoesntHave`.
- Dotted names go through each hop: `Has("posts.comments")`, `WhereRelationEq("posts.tags", "name", "go")`.
- `HasCount("posts", ">=", 3)`, `WhereHasCount("posts", ">=", 3, fn)`. `HasCount` also works inside `WhereHas`. Operators `=`, `<>`, `<`, `<=`, `>`, `>=`. **If zero satisfies the comparison (`"<", 3`), parents with no rows are kept too.**
- `OrderByCountDesc("posts")` / `OrderByCount`. No rows counts as zero.

## Eager loading

- `With("user", "comments")`: one query per relationship, however many parents. Works with `Get`, `First`, `Find`, `Sole`, `ChunkByID`, `LazyByID`, paginators ([pagination.md](pagination.md)).
- Nested: `With("user", "comments.user")`. One query per level.
- `WithQuery("posts", fn)`: filter/sort/limit the loaded rows. `fn` may call `With`/`WithQuery` too.
  - `Limit`/`Offset` apply **per parent**. Always add an order with a limit.
  - Dotted name: clauses apply to the last hop only. Earlier hops load in full.

### Counts and aggregates

Each needs a model field, or it panics and names the tag to add.

```go
CommentsCount *int       `json:"comments_count,omitzero" model:"count"` // WithCount("comments")
PostsVotes    *int64     `json:"posts_votes,omitzero" model:"sum=posts.votes"`
LastPublished *time.Time `json:"last_published,omitzero" model:"max=posts.published_at"`
HasPosts      *bool      `json:"has_posts,omitzero" model:"exists=posts"`
```

Count field name = relationship + `Count`. Query: `WithCount`, `WithCountQuery(name, fn)`, `WithSum/WithAvg/WithMin/WithMax(rel, col)`, `WithExists(rel)`. One query each.

| Tag | Field | No related rows |
|---|---|---|
| `sum=` | ptr to int/float (or value) | `nil`, or `0` |
| `avg=` | float, usually `*float64` | `nil` |
| `min=` / `max=` | column type, usually ptr | `nil`, or zero value |
| `exists=` | `*bool` (or `bool`) | `false` (non-nil) |

Aggregate a subset via a filtered relationship: `sum=published_posts.votes`.

## Loading into models you have

| Function | Does |
|---|---|
| `model.Load(r, &user, "posts.comments", "profile")` | Load into one model |
| `model.LoadMany(r, users, ...)` | Into a slice, one query per relationship |
| `model.LoadQuery` / `model.LoadManyQuery` | Constrained, like `WithQuery` (limit per model) |
| `model.LoadMissing` / `model.LoadManyMissing` | Only where field is nil; no query if all loaded |
| `model.LoadCount`, `LoadSum`, `LoadAvg`, `LoadMin`, `LoadMax`, `LoadExists` | Count/aggregate for one model |

`Load`/`LoadMany` always query and replace the field. For many models, use `WithCount` etc. in the query instead of per-model `LoadCount`.

## Reading loaded relationships

- Nil pointer or nil slice = not loaded.
- Loaded `has_many`/`belongs_to_many` = non-nil slice, even when empty.
- Loaded `belongs_to`/`has_one` with no row = still nil. So `LoadMissing` queries it again. Check `if post.Editor != nil` before reading.
- A count/aggregate fills only its own field. `WithCount("comments")` leaves `Comments` nil.

> **WARNING:** `post.User.Name` without `With("user")` panics (nil pointer). Ranging an unloaded `has_many` does **not** panic. It finds nothing, so a page silently shows no comments.

## Creating related models

- `model.CreateRelated(r, &post, "comments", &comment)`: sets `post_id` (or the custom keys), then creates. Works on `has_one`, `has_many`, `morph_one`, `morph_many` and join-table relationships.
- Via `belongs_to_many`: inserts model + join row in one tx. Failed join row removes the new model.
- `model.CreateManyRelated(r, &post, "tags", tags)`: one tx, all or none.
- Each runs `Creating` hooks and dispatches `model.Created` ([models.md](models.md)).
- `belongs_to`: `model.Associate(&post, "user", user)` sets `user_id` and fills `post.User` (no extra query). Then `model.Create`, or `model.Save` to move an existing row.
- Validate input into a form struct, never into the model ([validation.md](validation.md)).

## Join rows (attach/sync)

Each takes ctx, model pointer, relationship name, then models or IDs.

| Function | Does |
|---|---|
| `model.Attach(r, &post, "tags", tag1, 2)` | Inserts join rows. **Already linked = fails on unique index.** Use `Sync` if unsure |
| `model.Detach(...)` | Removes links, returns count. Related rows stay |
| `model.Sync(r, &post, "tags", ids)` | Attach missing, detach the rest, in a tx. Empty list detaches all |
| `model.Toggle(...)` | Flip each link |
| `model.AttachWith(r, &u, "roles", map[int64]db.Values{id: {"level": "owner"}})` | Attach with join columns |
| `model.SyncWith(...)` | Sync and write columns on inserted and kept rows |
| `model.UpdateJoinRow(r, &u, "roles", role, db.Values{...})` | Update one join row. Not linked = no change |

`Sync`/`Toggle`/`SyncWith` return `model.Changes{Attached, Detached, Updated}` (IDs).

> **SECURITY:** validate submitted IDs before `Sync`/`Attach`: `rule.Field(&f.TagIDs, rule.Max(20), rule.Each(model.Exists[models.Tag]()))`.

Create + attach atomically: `db.Transaction(r, func(ctx context.Context) error {...})` and pass the callback `ctx` to every write, not `r` ([database.md](database.md)).

## Join-row models

```go
type Membership struct { // columns of role_user you need
	Level     string    `json:"level"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}
type UserRole struct {
	Role
	Join Membership `json:"join" model:"join"`
}

Roles []UserRole `json:"roles,omitzero" model:"belongs_to_many"`
```

- Fields map like model fields. Key columns optional.
- `CreatedAt`/`UpdatedAt` turn on join timestamps for writes. Plain `[]Role` writes leave them alone.
- Read `role.Name`, `role.Join.Level`. Pass `role.Role` to functions taking `models.Role`.
- `model.Related[models.UserRole](&user, "roles")` returns join rows without loading into the user, even if the field is `[]Role`. `Find(r, 2)` returns `*db.NotFoundError` if not linked.
- Prefix join columns with the table (`role_user.level`) in `model.Related`, `WithQuery`, `WithCountQuery`, `WhereHas`, `WhereDoesntHave`. Unprefixed = related model column, name-checked. **Join columns are not checked**: a typo fails in the DB. Ability check example: `...WhereEq("role_user.level", "owner").Exists(r)` (see [authorization.md](authorization.md)).

## Polymorphic

Migration: `table.Morphs("commentable")` adds `commentable_type` (string) + `commentable_id` (big int) + index. `UUIDMorphs`, `ULIDMorphs`, and `Nullable` forms exist.

```go
type Commentable interface{ commentable() } // unexported method: compiler rejects other types

Commentable Commentable `json:"commentable,omitzero" model:"morph_to"` // reads commentable_type/_id
func (*Post) commentable()  {}
func (*Video) commentable() {}
```

- Nullable columns: `*string`, `*int64`.
- Morph name = type name snake_case (`blog_post`). **Renaming a Go type changes it.** Keep old rows working: `func (Video) MorphName() string { return "clip" }`.
- List every possible parent in `bootstrap/app.go`: `Morphs: []any{models.Post{}, models.Video{}}`. Unknown name in a row = read error.
- Parent side: `morph_many,name=commentable` / `morph_one,name=imageable` (accepts `of_many`). Reads only rows with the parent's morph name. Same IDs across types never mix.
- Loading `With("commentable")`: one query per type. Deleted parent = nil. Use a type switch on the field.
- Per-type nested loads: call `WithQuery("commentable", fn)` once per parent type (`*model.Builder[models.Post]`, `...[models.Video]`).
- `With("commentable.user")` panics. Use `WithQuery`. `WithCount("commentable")` panics. Use `Has`.
- `Has`/`DoesntHave("commentable")` = parent exists or not. `WhereHas` with a `Builder[models.Post]` keeps only that type. Add types with `OrWhereHas`.
- `WhereBelongsTo("commentable", &post)` matches type and key.
- By type: `WhereEq("commentable_type", model.MorphName[models.Video]())`.
- Writes: `CreateRelated` sets type and key. `model.Associate(&comment, "commentable", &video)` then `Create`/`Save`.
- `model.FindMorph[models.Imageable](r, typ, id)` finds only `Morphs` models implementing the interface. Bad type or missing row returns `*db.NotFoundError` (404 via `web.Fail`). **Validate a user-sent type with `rule.In(...)`.**

### Many-to-many polymorphic

- Join table `taggables`: `ForeignID("tag_id")...`, `Morphs("taggable")`, `Unique("tag_id", "taggable_type", "taggable_id")`.
- `` Tags []Tag `model:"morph_to_many,name=taggable"` `` on each taggable. `` Posts []Post `model:"morphed_by_many,name=taggable"` `` per type on `Tag`.
- Default table = `name` plural (`taggables`). Tag column = `tag_id`. Override with `table`, `related_column` (morph_to_many), `parent_column` (morphed_by_many).
- No interface and no `Morphs` entry needed.
- Behaves like `belongs_to_many`, including join-row element types. `Attach`/`Detach`/`Sync`/`Toggle`/`UpdateJoinRow`/`CreateRelated` set `taggable_type`, so a post's sync never touches video tags.

## Serializing

- Loaded relationships encode under their `json` name (`web.JSON`, Inertia props: [inertia.md](inertia.md)).
- Use `omitzero`: unloaded (nil) relations are left out. Without it they encode as `null`. Loaded empty slice = `[]`. Loaded empty belongs_to/has_one = nil = omitted.
- Related models follow the same rules: `json:"-"` stays server-side.
- Pointer aggregates + `omitzero`: unloaded omitted, loaded `0`/`false` still sent. Plain `int`/`bool` always send `0`/`false`. `omitzero` on them also hides loaded zeros.
- Join rows nest under the join field's json name (`"join": {...}`).
- `morph_to` encodes only the parent model, with no type field. Read `commentable_type`.

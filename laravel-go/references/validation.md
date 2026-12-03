# Validation

Describe input as a struct with `json` tags, attach rules in `Rules()`, and call `r.Validate`. Rules live in `go.laravel.com/validation/rule`: settings rules are funcs (`rule.Max(100)`), others are values (`rule.Required`).

## Shape

```go
type StorePost struct {
	Title string `json:"title"`
	Body  string `json:"body"`
}

func (f *StorePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255), model.Unique[models.Post]()),
		rule.Field(&f.Body, rule.Required),
	)
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[StorePost]()
	if err != nil {
		return web.Fail(err)
	}
	post := models.Post{Title: form.Title, Body: form.Body}
	...
}
```

- Rules run in order. Field pointers map to `json` names, so typos fail to compile.
- The Go type is checked free: `int` rejects `age=abc` ("The age field must be an integer.") and skips the field's other rules.
- Copy allowed fields into the model yourself. Never validate into the model struct: the request could set every field (`is_admin=1`).

## Optional and partial fields

- Optional: omit `rule.Required`. Most rules skip missing, blank or `null` values. Empty text becomes `null` via default middleware.
- Use a pointer (`*string`) to tell "left empty" (`nil`) from an empty string.
- Partial updates (JSON `PATCH`, Inertia sending only changes): `validation.Sometimes[T]`. When absent, `Present` is false and every rule is skipped, `Required` included. When present, `Value` holds it.

| Request | `Name Sometimes[string]` + `Required` | `Bio Sometimes[*string]` |
|---|---|---|
| Omits both | Not present | Not present |
| `name: "Taylor"` | Present, `"Taylor"` | Not present |
| `bio: null` or blank | Not present | Present, `nil` |
| `name: null` or blank | Fails: required | Not present |

- `Required` on `Sometimes` means "not empty, if sent". A non-nullable `Sometimes[int]` sent as `null` fails as required. Use a pointer if `null` should clear.
- Pass `Sometimes` fields straight into `db.Values`: only sent fields are written. `Get` returns value and presence. A missing `Sometimes` struct skips its rules.

## Transform and Bail

- `transform:"lowercase"` / `"uppercase"` on string fields (also defined string types, pointers, `Sometimes`, slices, arrays, maps). Runs at bind time, before rules and the handler. Applies to `r.Validate`, `r.Bind`, `r.Query` and their `*Into` forms. Old input keeps the original. Global: `r.Transform` (see [requests.md](requests.md)).
- `rule.Bail` first stops that field at its first failure (skip a costly `Unique` query). Other fields still validate. Presence rules like `Required` stop the field without `Bail`.

## Responses

| Request | On failure |
|---|---|
| Browser form, `web` route | Redirect back; errors and input in session |
| Inertia form | Same redirect; page gets `errors` prop |
| Expects JSON, or `api` route | 422 JSON |
| Browser, route without session | 422 error page |

```json
{"message": "The title field is required. (and 1 more error)", "errors": {"title": ["..."], "author.name": ["..."]}}
```

Display:
- Inertia: `<Form>` render prop `errors`.
- Templates: `{{old "title"}}`, `{{old "title" .Post.Title}}` (default), `{{with error "title"}}`, `{{with errors}}` (declaration order).
- Handler: `r.Session().Errors("")`, `r.Session().OldInput("title")`.
- Old input never includes passwords or files. Exclude more with `DontFlash` (see [errors.md](errors.md)).

Several forms on a page:
- `r.ValidateIn[Login]("login")` puts errors in a named bag.
- Inertia: `<Form errorBag="login">`; errors under `errors.login.email`.
- Templates: `{{with error "email" "login"}}`, `{{with errors "login"}}`.
- Bags split messages, not old input: use distinct field names.
- Handler errors after `ValidateIn` (e.g. `auth.Attempt`, rate limit `On`) land in the same bag.
- Repeated per-item forms: hidden `_form` input (e.g. `comment-42`) becomes the bag automatically and is left out of old input. JSON responses don't name the bag.

## Authorize and request-aware rules

`Validate` calls `Authorize(r) error` first, before binding, then `Rules` after binding. Both optional. One `Rules` per form: `Rules()` or `Rules(r *web.Request) (validation.Rules, error)`.

| Return | Effect |
|---|---|
| `auth.Allow(cond)` | 403 "This action is unauthorized." when false |
| `auth.Deny("msg")` | 403 with your message |
| `auth.Authenticated(r)` | Guest: login redirect, or 401 for JSON |
| `auth.Authorize(r, policies.UpdatePost(&post))` | Policy decides; denial gets the policy's response |

- `Rules(r)` may call `model.FromRoute` (missing gives 404) or read `r.User`. Return the error if rules can't be built.
- `Rules` can read the form's own bound fields: `rule.When(f.Kind == "http", rule.URL)`.

## In the handler

- Custom failure handling: `if invalid, ok := errors.AsType[*web.InputError](err); ok { return web.Redirect("/cart").WithErrors(invalid).WithInput() }`. `InputError` has `Fields` and `Bag`. Any other error (e.g. DB outage in `Unique`) goes to `web.Fail`.
- Handler-only values: unexported field on the form, set it, then `r.ValidateInto(&form)`. Binding skips unexported fields. Still runs `Authorize`. `ValidateInInto` for named bags.
- Business checks after rules: `return web.Invalid("starts_on", "The room is already booked...")`. Nested: `items.0.quantity`.
- Collect: `var invalid validation.Errors; invalid.Add(path, msg)`, then `web.InvalidErrors(invalid)`. Bag: `&web.InputError{Bag: "booking", Fields: invalid}`.

## Rules

Lengths count characters; limits inclusive.

**Text and choices:** `Min(3)`, `Max(255)` (characters on `string`), `In(...)` (list passes if every item is in; enum constants as sent, e.g. `int` enum without `MarshalText` accepts `0`/`1`; spread slices `rule.In(kinds...)`), `NotIn`, `Confirmed` (`<name>_confirmation`), `Same(&f.X)`, `Different(&f.X)`, `Alpha`, `AlphaNum`, `AlphaDash` (any-language letters), `ASCII`, `Lowercase`, `Uppercase`, `StartsWith`, `EndsWith`, `DoesntStartWith`, `DoesntEndWith`, `Digits(4)`, `DigitsBetween`, `MinDigits`, `MaxDigits`, `String` (for `any` fields).

**Sizes and numbers:** `Min`, `Max`, `Between`, `Size` measure by Go type: characters, value, items, or kilobytes for uploads. They accept numbers sent as text. `GT`, `GTE`, `LT`, `LTE` always take a field pointer, never a literal; they fail when the other field is missing. `Decimal(2)` counts written places (`"12.50"` passes, `"12.5"` fails). `DecimalBetween`, `MultipleOf` (exact, `0.01` passes `"19.99"`). `Numeric`, `Integer`, `Boolean` for `any`/`string` fields. Use `numeric.Decimal` for money, not `float64`.

**Dates:** `Date`, `DateTime` (RFC 3339 with seconds and offset), `DateFormat("02/01/2006")` (exact `time.Parse` layout; use a `string` field and parse after), `Timezone` (IANA name), `After`, `AfterOrEqual`, `Before`, `BeforeOrEqual`, `DateEquals` (field pointer or fixed `date.Date`/`time.Time`), `AfterToday`, `TodayOrAfter`, `BeforeToday`, `TodayOrBefore`.
- `date.Date` fields check real calendar dates; `time.Time` fields check `DateTime` format. Comparisons use moments, not written clock times.
- "Today" is the UTC date from the app clock. Tests move it with `TravelTo`. `date.TodayIn(r, loc)` for a zone.
- `<input type="datetime-local">` has no offset: use a `string` with `DateFormat("2006-01-02T15:04")` and `time.ParseInLocation`.
- Comparison rules only understand standard formats; compare custom formats in the handler.

**Formats:** `Email`, `URL` (http/https), `URLSchemes(...)`, `UUID`, `UUIDVersion(7)`, `ULID`, `IP`, `IPv4`, `IPv6` (or a `netip.Addr` field), `MACAddress`, `HexColor`, `JSON`, `Base64` (padded), `Regex`, `NotRegex`. Go `regexp` syntax, no `/` delimiters, no look-around or backreferences. A pattern matches anywhere: anchor with `^…$`.

**Presence:** `Required` (`0` and `false` pass), `Filled`, `Present`, `Missing` (even `null` fails), `Prohibited`, `Accepted` (`yes`/`on`/`1`/`true`), `Declined`. These check missing or empty fields; on failure they skip the field's later rules, except `Prohibited`. An optional checkbox needs no rule.

## Database rules

```go
rule.Field(&f.Slug, rule.Required, model.Unique[models.Post]()),          // column from field name
rule.Field(&f.CategoryID, rule.Required, model.Exists[models.Category]()), // defaults to id
rule.Field(&f.NewEmail, model.Unique[models.User]("email")),                // explicit column
rule.Field(&f.Slug, rule.Unique("posts", "slug")),                          // table without a model
rule.Field(&f.TagIDs, rule.Max(20), rule.Each(model.Exists[models.Tag]())), // one query per item: cap with Max
```

- Misspelled columns panic at once. Queries run on the request's DB, inside its transaction.
- `Ignore(user)` (model or ID) skips a row; `rule.Unique`'s `Ignore` takes the ID.
- `Where("archived_at", nil)` filters rows; `WhereGroup(func(q *model.Builder[T]) *model.Builder[T])` for complex conditions (parenthesized), or `*db.Query` on `rule.*`.
- Collation decides case: MySQL case-insensitive, PostgreSQL and SQLite exact. Normalize with `transform:"lowercase"`, or keep casing and use `IgnoreCase()`.

## Passwords and files

- `rule.Password`: 8+ characters by default. App-wide: `Password: rule.Password.Min(8).Letters().MixedCase().Numbers()` in `laravel.Options`. Methods: `Min`, `Max`, `Letters`, `MixedCase`, `Numbers`, `Symbols`; per field `rule.Password.Min(12).Symbols()`. `Message` replaces all messages with one.
- `auth.CurrentPassword`: matches the logged-in user's password; fails for guests.
- Add `hash.Password` to every new password: keeps it within bcrypt's 72 bytes.
- Files: `File`, `Image` (JPEG, PNG, GIF, BMP, WebP; checks contents; SVG fails), `Mimes("pdf", "video/*")` (contents), `Extensions("csv")` (name only: pair with `Mimes`), `Min`/`Max` in KB. `[]*web.Upload`: rules outside `rule.Each` count files, inside check each file. Size limits: [requests.md](requests.md).

## Conditional, nested, lists

- `rule.When(cond, rules...)` with any Go expression, including `rule.Bail` or `rule.Each`. Guard nested pointers: `f.Billing != nil && ...`. Field sent at all: `Sometimes` and `.Present`.
- Nested struct with its own `Rules()` is validated in place; errors use dot paths (`shipping.city`). A pointer struct is optional but validated when sent.
- `[]OrderItem` with `Rules()` validates each item. Single values: `rule.Each(...)`. Rules outside `Each` apply to the list. Errors: `items.2.quantity`, `tags.3`.
- List rules: `Min(1)`, `Max(10)` (items), `Distinct` (inside `Each`), `Contains`, `DoesntContain`, `List`, `AllowedKeys`, `RequiredKeys`. Maps validate values with `Each`.
- `Contains`, `DoesntContain`, `Distinct` compare exactly: case-sensitive, `1` is not `"1"`. `Distinct` flags every repeat.

## Messages

- `rule.Field(...).Label("email address")`: label in messages, not in `errors` keys. Compared fields use their labels.
- `rule.Required.Message("Please enter your :attribute.")`. Lists: `rule.Each(...).Label("tag")`.
- Type-check message: `rule.Field(&f.Quantity).Invalid("Enter a whole number of tickets.")`.
- Placeholders: `:attribute`, `:Attribute`, `:ATTRIBUTE`, `:min`, `:max`, `:size`, `:value`, `:digits`, `:decimal`, `:other`, `:date`, `:values`, `:format`, `:unexpected`, `:index`, `:position`.

## Custom rules

```go
type Slug struct{}

func (Slug) Validate(ctx context.Context, field validation.Field) error {
	if field.String() == "" { // ...
		return field.Fail("The :attribute field must be a slug.")
	}
	return nil
}
```

- No registration. Inline: `rule.Func(func(ctx, field) error {...})`.
- `Field`: `Value` (Go value, `validation.File`, or `nil`), `String`, `Number`, `File`, `Path` (`items.7.slug`), `Other("country")` (same struct; dots for nested), `Input()` (whole request).
- Per-field message: `rule.Message(rules.Slug{}, "...")`. Own placeholders: return `&validation.Failure{Rule, Message, Replace}`.
- Skips missing/blank/`null` unless it has `Implicit() bool` returning true.
- The rule gets the request ctx: query with `db.Table(...).Exists(ctx)`. Put cheap rules and `Bail` first. Return non-`Fail` errors as-is; they stop validation and reach the error handler.

## Without a request

```go
failed, err := validation.Validate(ctx, &user)                  // runs Rules()
failed, err := validation.Validate(ctx, &user, rule.Field(...))  // one-off rules
```

- `err` means a rule couldn't finish; `failed` lists failures in declaration order. Zero values count as missing for `Required`.
- `failed.All()` iterates fields and messages; `failed.Messages("email")`.
- In a handler, pass `r` and return `web.InvalidErrors(failed)`.

## Testing

```go
client.PostJSON("/posts", map[string]any{"title": ""}).
	AssertStatus(422).AssertInvalid("title").AssertInvalidMessage("title", "is required").AssertValid("body")
client.From("/posts/create").Post("/posts", url.Values{"title": {""}}).
	AssertRedirectBackWithErrors("title").AssertSessionHasInput("body", "Hello, world.")
```

`AssertValid()` with no args means no errors. Bags: `AssertInvalidIn`, `AssertInvalidMessageIn`, `AssertValidIn`.

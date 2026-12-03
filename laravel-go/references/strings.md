# Strings and Numbers

`str` and `number` are plain functions. Call them anywhere: handlers, mail, commands. Lengths, positions and widths count Unicode characters, not bytes: `str.Take("这是一段中文", 2)` is `"这是"`.

Views already have `title` and `round`. For other functions, such as `str.Limit` or `number.Cents`, add your own view functions (see [views.md](views.md)).

## Case

| Call | Result |
|---|---|
| `str.Snake("BlogPost")` / `str.Snake("UserID")` | `blog_post` / `user_id` |
| `str.Kebab`, `str.Studly`, `str.Camel` | `blog-post`, `BlogPost`, `blogPost` |
| `str.Title`, `str.Headline("EmailNotificationSent")` | Title Case, `Email Notification Sent` |
| `str.UpperFirst`, `str.LowerFirst` | First character only |
| `str.SplitUpper("laravelFramework")` | `["laravel" "Framework"]` |
| `str.Slug("Hello World!")`, `str.SlugWith(s, "_")` | `hello-world`, `hello_world` |
| `str.ASCII("Ünïcödé")` | `Unicode` |

- Capitals in a row stay one word, so `UserID` becomes `user_id`.
- `Slug` keeps accents (`café`). To drop them, call `str.Slug(str.ASCII(s))`.
- For upper and lower case, use `strings.ToUpper` and `strings.ToLower`.

## Plurals

- `str.Plural` and `str.Singular` use English rules: `category`→`categories`, `child`→`children`, `people`→`person`.
- In a name such as `BlogPost`, only the last word changes, and it keeps its case.
- `str.Plural("comment", n)` returns the singular when n is 1, so you don't need an `if`.

## Substrings and replacing

| Call | Result |
|---|---|
| `str.After` / `AfterLast` / `Before` / `BeforeLast` (`"app/Http/Kernel", "/"`) | `Http/Kernel` / `Kernel` / `app` / `app/Http` |
| `str.Between("[a] and [b]", "[", "]")` / `BetweenFirst` | `a] and [b` / `a` |
| `str.Take(s, 5)` | The first 5 characters |
| `str.Start(s, "/")`, `str.Finish(s, "/")` | Exactly one prefix or suffix (`//x` becomes `/x`) |
| `str.ReplaceLast`, `str.ReplaceStart`, `str.ReplaceEnd` | `ReplaceStart`/`ReplaceEnd` change the text only when it starts or ends with the search |
| `str.Swap(s, map[string]string{...})` | Replaces every key in one pass, so a replacement is never replaced again |

- On a miss, the substring functions return the whole string. When you must know whether the search was found, use `strings.Cut`.
- Other standard library tools:
  - remove a prefix or suffix once: `strings.TrimPrefix`, `strings.TrimSuffix`
  - replace every match: `strings.ReplaceAll`
  - replace the first match: `strings.Replace(s, a, b, 1)`

## Shortening

| Call | Result |
|---|---|
| `str.Limit("The quick brown fox", 9)` / `LimitWith(s, 9, " →")` | `The quick...` / `The quick →` |
| `str.Words(s, 3)` / `WordsWith(s, 3, " >>>")` | Cut to 3 words |
| `str.Excerpt("This is my name", "my", 3)` | `"...is my na..."`, `true` |
| `str.WordWrap(s, 10)`, `str.WordCount(s)` | Wrap at 10 characters, count words |

- `Limit` and `Words` add the ending only when they cut the string. The ending doesn't count toward the limit.
- `Excerpt` ignores case and returns `false` when the phrase isn't found. Fall back to `str.Limit` in that case.

## Padding, masking, cleaning, matching

| Call | Result |
|---|---|
| `str.PadStart("42", 5, '0')`, `PadEnd`, `PadBoth` | `00042`. A string already at the width is returned as it is. |
| `str.Mask("taylor@example.com", '*', 3)` | `tay***************` |
| `str.Mask(card, '*', 0, -4)` | Masks everything except the last 4 characters. A negative length keeps characters at the end. A negative position counts from the end. |
| `str.Squish`, `str.Deduplicate(s, '/')`, `str.Digits("(555) 123-4567")` | Collapse whitespace, collapse repeats, keep digits only |
| `str.Resembles("posts/1/edit", "posts/*")` | `true`. `*` matches any characters. Case-sensitive. The pattern must match the whole string. |

For substring, prefix and suffix checks, use `strings.Contains`, `HasPrefix` and `HasSuffix`. For complex patterns, use `regexp`.

## Random values and IDs

All of these use `crypto/rand` and return a `string`:

```go
str.Random(40)   // letters and digits
str.Password(16) // letters, digits, symbols
str.UUID()       // v4
str.UUID7()      // v7, sorts by time
str.ULID()       // 26 characters, sorts by time
```

- For primary keys, prefer `UUID7` (for a `uuid` column) or `ULID`, because they append cleanly to indexes.
- A model with a string primary key doesn't generate its own ID. Set it before `model.Create`: `models.Post{ID: str.UUID7()}` (see [models.md](models.md)).

## Numbers

Each function takes any integer or float type.

| Call | Result |
|---|---|
| `number.Format(1234567)` / `Format(1234.567, 2)` | `1,234,567` / `1,234.57` |
| `number.Abbreviate(1_250_000)` | `1.3M` |
| `number.FileSize(1536)` | `1.5 KB` |
| `number.Percentage(87.25, 1)` | `87.3%` |
| `number.Ordinal(22)` | `22nd` |

- A half rounds away from zero: `Format(1234.5)` is `1,235`.
- Formats are English only: comma for thousands, period for decimals.

## Money

Store money as whole cents, or as `numeric.Decimal` in a `decimal` column (see [database.md](database.md)). Never use float math for totals.

```go
number.Cents(199950, "USD")    // $1,999.50
number.Currency(19.5, "EUR")   // €19.50
number.Currency(1999.5, "CHF") // 1,999.50 CHF
number.Cents(1999, "JPY")      // ¥1,999 (no minor unit, so no division)
number.Currency(invoice.Total.Round(2).Float64(), "USD")
```

- `USD`, `EUR`, `GBP`, `JPY`, `CAD` and `AUD` put the sign before the amount. Other currencies put the code after it.
- Currencies with no minor unit (yen, won) show no decimals.

WARNING: Round a `numeric.Decimal` to the currency's decimals before you call `Float64`. If you don't, `1.005` displays as `$1.00` instead of `$1.01`.

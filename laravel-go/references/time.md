# Dates and Time

Dates are standard library `time` values. The `date` package adds a clock that tests can move, calendar checks, month math that clamps, and relative times.

| Type | Use for |
|---|---|
| `time.Time` | A moment plus a location. Formatting, comparing, storing. `date.Now` returns one. |
| `time.Duration` | A length of time: cache lifetime, job delay. |
| `date.Date` | A calendar date with no time of day: due date, birthday. |

## Current time

- `date.Now(ctx)` reads the app clock: `r` in handlers, `ctx` in jobs and commands.
- Never call `time.Now()` in app code. Tests can't move it (see [testing.md](testing.md)).
- `date.Today(ctx)` is today's `date.Date` in the server location (usually UTC). `date.TodayIn(r, loc)` is today in a user's location.

### Timezones

- There is no app-wide timezone setting. `date.Now` returns server-location time, usually UTC.
- Calculate and store in UTC. Convert with `t.In(loc)` only to show a user local time.
- The IANA database is embedded in the binary, so `time.LoadLocation("America/Chicago")` works in bare containers.

## Formatting

`t.Format(layout)`. The layout is Jan 2, 2006 3:04:05 PM written the way you want it:

```go
now.Format("January 2, 2006") // October 5, 2026
now.Format("Monday, 3:04 PM") // Monday, 2:30 PM
now.Format(time.DateOnly)     // 2026-10-05
```

A time formats in its own location, so call `In` first.

Templates (see [views.md](views.md)):

```html
{{date .CreatedAt}}                                  {{/* October 5, 2026 */}}
{{date "Jan 2, 15:04" "America/Chicago" .CreatedAt}} {{/* layout, then location */}}
{{forHumans .CreatedAt}}                             {{/* 3 minutes ago */}}
```

## Arithmetic

All methods return a new value and leave the original as it was.

- `t.Add(d)` adds hours, minutes and seconds.
- `t.AddDate(y, m, d)` adds days. It keeps the time of day across a DST change.
- Months and years: `date.AddMonths(t, n)` and `date.AddYears(t, n)`. They clamp to the end of short months: Jan 31 + 1 month = Feb 28. `AddDate` overflows into March.
- Period bounds keep the location:
  - `date.StartOfDay`, `date.EndOfDay` (23:59:59.999999999)
  - `date.StartOfWeek` (Monday)
  - `date.FirstOfMonth`, `date.LastOfMonth`
  - `t.Truncate(time.Minute)` rounds down to a unit.

### Comparing

| Check | Note |
|---|---|
| `date.IsPast(ctx, t)`, `date.IsFuture(ctx, t)` | Compare with `date.Now`, so they take ctx. |
| `date.IsToday`, `IsTomorrow`, `IsYesterday`, `IsWeekend`, `IsWeekday` | Use the time's own location. Convert first: `date.IsToday(r, t.In(chicago))`. |
| `t.Before`, `t.After`, `t.Equal` | Use `Equal`, never `==`. `==` also compares locations. |
| `date.IsSameDay(a, b)`, `date.IsBetween(t, start, end)` | `IsBetween` includes both ends. |

### Time between

- `date.DiffInDays(a, b)` and `date.DiffInMonths(a, b)` count whole calendar units, not hours. A 23-hour DST day counts as 1. The result is negative when `b` is earlier.
- `b.Sub(a)` returns a `time.Duration`. Read it with `.Hours()` or `.Minutes()`.
- `date.ForHumans(ctx, t)` gives "3 minutes ago" or "in 4 weeks", in the largest whole unit.
- `date.CompactForHumans(ctx, t)` gives "3m ago".
- `date.DurationForHumans(d)` gives "4 minutes".

## Calendar dates

`date.Date` holds year, month and day only. Converting a `time.Time` to a user's location can move Nov 20 to Nov 19 evening. A `date.Date` never moves.

```go
type Invoice struct {
	DueOn  date.Date  `json:"due_on"`
	PaidOn *date.Date `json:"paid_on"`
}

today := date.TodayIn(r, chicago)
overdue := invoice.DueOn.Before(today)
dueToday := invoice.DueOn == today      // == is fine for date.Date
daysLeft := today.DaysUntil(invoice.DueOn) // negative when earlier
```

- Move a date: `AddDays`, `AddMonths` (clamps), `AddYears`.
- Show a date: `Format(layout)`, `String()` (`2026-11-20`), `ForHumans(ctx)` ("in 3 days").
- `date.Of(t.In(loc))` takes the date in the time's own location.
- `d.In(loc)` returns midnight at the start of the date in that location. Use it for "orders placed on this day" queries.

## Lengths of time

Every Laravel function that takes a length takes a `time.Duration`, for example `cache.Put(r, key, v, 10*time.Minute)`.

- Fixed target times use `Until` forms: `queue.DelayUntil`, `urls.TemporarySignedRouteUntil`.
- Config holds durations too. Set one in `Configure`, for example `cfg.Session.Lifetime = 2 * time.Hour` (see [configuration.md](configuration.md)). `SESSION_LIFETIME` is in minutes.

## Parsing

- `time.Parse(time.RFC3339, s)` parses text with a UTC offset.
- `time.ParseInLocation(layout, s, loc)` parses text without an offset.
- `date.Parse("2026-10-05")` parses a calendar date.
- `time.Date(2026, time.October, 5, 14, 30, 0, 0, chicago)` builds a time from parts.
- Request binding (see [requests.md](requests.md)):
  - A `time.Time` field reads RFC 3339 with an offset.
  - A `date.Date` field reads `2026-10-05`.
- Validation rules (see [validation.md](validation.md)): `Date` for a calendar date, `DateTime` for a timestamp, `DateFormat` for your own layout. Parse a `DateFormat` value with `ParseInLocation`.

## Storing

- `time.Time` maps to `Timestamps()` and `SoftDeletes()` columns, in UTC. `date.Date` maps to `date` columns (see [schema.md](schema.md)).
- A nullable column is a pointer: `*time.Time`, `*date.Date`. NULL reads as `nil`.
- Times have microsecond precision by default and are truncated before writing. Change it with `DB_TIME_PRECISION` (see [database.md](database.md)).
- A `time.Time` encodes to JSON as RFC 3339, so it round-trips through JSON and Inertia props.

## Testing

`client.Travel(31 * 24 * time.Hour)` moves the app clock. `TravelTo`, `Freeze` and the rest are in [testing.md](testing.md). This only works when code reads `date.Now(ctx)`.

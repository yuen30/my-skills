# Hashing

`hash` package: bcrypt for passwords. The work factor is tunable, so raise it as hardware gets faster. Slow hashing makes each guess on a stolen hash expensive.

Authentication checks hashes at login, upgrades them, and hashes new passwords on change (see [authentication.md](authentication.md)). Call `hash.Make` yourself when you create a user: sign-up handler, seeder.

## Configuration

- `BCRYPT_ROUNDS`, default `12`. Each extra round doubles hash time.
- Tests using `laraveltest.New` hash with 4 rounds automatically.

## Hashing a password

```go
hashed, err := hash.Make(r, form.Password)
if err != nil {
	return web.Fail(err)
}
user := models.User{Name: form.Name, Email: form.Email, Password: hashed}
```

- Handler passes `r`. Seeder, command, queued job pass their `ctx`: `hash.Make(ctx, "password")`.
- Uses the rounds `BCRYPT_ROUNDS` sets.

### Password length

- Bcrypt reads only the first 72 bytes. `Make` refuses a longer password with `hash.ErrTooLong`: a `422` error page, not a return to the form.
- Give password fields the `hash.Password` rule (see [validation.md](validation.md)). The user then sees "The password field must not be greater than 72 bytes." on the field.
- `rule.Max(72)` is **not** enough: it counts characters. 25 Japanese characters pass `rule.Max(72)` but take 75 bytes.

```go
rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed),
```

## Storing hashes

- `string` field on the user model, tagged `json:"-"`. New apps' `User.Password` already is.
- Without the tag, every Inertia page and JSON response holding the user sends the hash to the browser. Keep `json:"-"` on any field holding a hash.

## Checking a password

```go
if hash.Check(form.Password, user.Password) {
	// The passwords match...
}
```

- Returns `false` for a wrong password and for a hash it can't read.
- To log a user in, use `auth.Attempt` instead. It checks the password and takes as long to fail whether or not the account exists.

## Rehashing

Raising `BCRYPT_ROUNDS` leaves old hashes on old rounds. `hash.NeedsRehash(ctx, hash)` returns `true` for rounds other than the current setting. Rehash right after `Check` accepts, while you have the plain text:

```go
if hash.Check(form.Password, user.Password) {
	if hash.NeedsRehash(r, user.Password) {
		hashed, err := hash.Make(r, form.Password)
		if err != nil {
			return web.Fail(err)
		}
		if err := model.Update(r, &user, db.Values{"password": hashed}); err != nil {
			return web.Fail(err)
		}
	}
	// Log the user in...
}
```

- `auth.Attempt` does this for you: each hash upgrades at the user's next login.
- A new hash logs the user out of their other devices. Raising rounds logs each user out of other devices once.

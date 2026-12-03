# Authentication

Session-based login: password check, session + "remember me" cookie, password resets ([passwords.md](passwords.md)), email verification ([verification.md](verification.md)). The app owns pages and forms. Social login: [social-login.md](social-login.md). Who may do what: [authorization.md](authorization.md).

## User type

A model ([models.md](models.md)) with `ID`, `Password` (bcrypt hash, see [hashing.md](hashing.md)), `RememberToken`. Laravel reads these fields by name.

```go
type User struct {
	ID              int64      `json:"id"`
	Email           string     `json:"email"`
	EmailVerifiedAt *time.Time `json:"email_verified_at"`
	Password        string     `json:"-"`
	RememberToken   *string    `json:"-"`
	// Name, CreatedAt, UpdatedAt...
}
```

- SECURITY: keep `json:"-"` on `Password` and `RememberToken`, or every page/JSON with a user leaks them.
- Table needs `password` and nullable `remember_token`: migration uses `table.String("password")` + `table.RememberToken()`.

## Session middleware

```go
Middleware: func(m *laravel.Middleware, cfg *config.Config) {
	m.Web.Append(auth.Session[models.User]{})                       // after StartSession
	// m.Web.Append(auth.Session[models.User]{Username: "username"}) // log in by another column
},
```

- Keeps the user ID in the session ([state.md](state.md)) and loads the user each request.
- Default: users from the model's table, login by `email`.
- One `auth.Session` per app, one user type. Roles (admin): store on `User`, check in an ability.

## Finding users yourself

Embed `auth.ModelUsers` and replace methods. Example: hide suspended accounts.

```go
type Users struct{ auth.ModelUsers[User] }

func (Users) Find(ctx context.Context, id string) (*User, error) {
	user, err := model.Query[User]().WhereNull("suspended_at").Find(ctx, id)
	return auth.Found(&user, err)
}

func (Users) FindForLogin(ctx context.Context, email string) (*User, error) {
	user, err := model.Query[User]().WhereNull("suspended_at").Where("email", "=", email).First(ctx)
	return auth.Found(&user, err)
}
```

Register: `Users: []laravel.UserProvider{laravel.Users[models.User](models.Users{})}`.

- Used everywhere users are found: `auth.Session` logins, request guards, password resets, verification.
- A suspended user already logged in is logged out on their next request.

## Route names Laravel looks up

| Name | Page | Used by |
| --- | --- | --- |
| `login` | Login page | `Authenticate`, for guests |
| `dashboard`, else `home` | Logged-in home | `RedirectIfAuthenticated` |
| `password.reset` | New-password form; needs `{token}` | Reset emails |
| `verification.notice` | "Verify your email" page | `RequireVerifiedEmail` |
| `verification.verify` | Verify handler; needs `{id}` and `{hash}` | Verification emails |

Name only pages you have: `route.Get("/login", sessions.Create).Name("login")`. See [routing.md](routing.md).

## Logging in

```go
type Login struct {
	Email    string `json:"email" transform:"lowercase"`
	Password string `json:"password"`
	Remember bool   `json:"remember"`
}

func Store(r *web.Request) *web.Response {
	form, err := r.Validate[Login]()
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
		return web.Fail(err)
	}
	return auth.RedirectIntendedRoute("dashboard")
}
```

- Wrong credentials: validation error ([validation.md](validation.md)) "These credentials do not match our records." on `email` (or the `Username` field). Browser goes back; JSON gets `422`.
- Login + register on one page: `r.ValidateIn[Login]("login")` puts the error in the `login` bag (`{{error "email" "login"}}`).
- Success: new session ID, user stored.
- `auth.RedirectIntendedRoute(name)`: page the guest tried before `Authenticate` sent them away, else the named route. `auth.RedirectIntended(path)` falls back to a path.
- Raised `BCRYPT_ROUNDS`: `Attempt` rehashes the password on next login.

### Throttle logins

SECURITY: throttle the login handler. Count only failures, clear on success ([rate-limiting.md](rate-limiting.md)).

```go
limit := rate.PerMinute(5)
key := "login:" + strings.ToLower(form.Email) + "|" + r.IP()

if _, err := rate.Check(r, key, limit); err != nil {
	if tooMany, ok := errors.AsType[*rate.TooManyAttemptsError](err); ok {
		return web.Fail(tooMany.On("email", "Too many login attempts. Please try again later."))
	}
	return web.Fail(err)
}
if err := auth.Attempt(r, form.Email, form.Password, form.Remember); err != nil {
	_, _ = rate.Hit(r, key, limit)
	return web.Fail(err)
}
_ = rate.Clear(r, key)
```

### Remember me

Last arg of `Attempt`/`Login`. Remembered user gets encrypted cookie `remember_web`, 400 days. Logs them back in after the session expires.

### Log in a user you have (after sign-up)

```go
hashed, err := hash.Make(r, form.Password)       // never store plain text
user := models.User{Name: form.Name, Email: form.Email, Password: hashed}
if err := model.Create(r, &user); err != nil { return web.Fail(err) }
if err := auth.Login(r, &user, false); err != nil { return web.Fail(err) }
```

- Rules: `rule.Field(&f.Email, rule.Required, rule.Email, model.Unique[models.User]())`, `rule.Field(&f.Password, rule.Required, rule.Min(8), hash.Password, rule.Confirmed)`.
- `hash.Password` fails validation for a password too long to hash (field error, not error page).
- PostgreSQL/SQLite compare text case-sensitively. `transform:"lowercase"` on email runs before `model.Unique` and `auth.Attempt`.

### Custom failure handling

`Attempt` = `auth.Validate` + `auth.Login`. Call both yourself:

```go
user, err := auth.Validate[models.User](r, form.Email, form.Password) // nil = no match
if err != nil { return web.Fail(err) }
if user == nil {
	slog.InfoContext(r, "failed login", "email", form.Email)
	return web.Invalid("email", "These credentials do not match our records.")
}
if user.SuspendedAt != nil {
	return web.Invalid("email", "This account has been suspended.")
}
if err := auth.Login(r, user, form.Remember); err != nil { return web.Fail(err) }
```

## Reading the logged-in user

| Call | Returns |
| --- | --- |
| `r.User[models.User]()` | User, or `nil` for a guest. Never nil behind `Authenticate`. One lookup per request. |
| `auth.User[models.User](ctx)` | Same, from any ctx (code below the handler, listeners: user who dispatched) |
| `models.CurrentUser(ctx)` | New-app wrapper of `auth.User[User]` |
| `auth.Check(ctx)` | `bool` logged in |
| `auth.ID(ctx)` | ID as text, `""` for guest |

- Share with every Inertia page via `share` as `auth.user` ([inertia.md](inertia.md)). Views: `user` function ([views.md](views.md)).
- Jobs, commands, scheduled tasks have no user: `auth.User` panics there. Give the job the user as a model field ([queues.md](queues.md)), then `ctx = auth.WithUser(ctx, &j.Author)` so `auth.User`/`Check`/`Authorize` work.

## Protecting routes

```go
route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
	route.Get("/dashboard", dashboard.Show).Name("dashboard")
})
route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
	route.Get("/login", sessions.Create).Name("login")
	route.Post("/login", sessions.Store)
})
```

- `auth.Authenticate`: guest goes to `login`. On `GET`, stores the URL for `RedirectIntended`. JSON request or no `login` route: `401`. Handlers/forms can fail with `auth.ErrUnauthenticated` for the same effect. See [middleware.md](middleware.md).
- `auth.RedirectIfAuthenticated`: logged-in users go to `dashboard`, else `home`, else `/`.

## Logging out

```go
if err := auth.Logout(r); err != nil { return web.Fail(err) }
inertia.ClearHistory(r)
return web.Redirect("/")
```

- Clears session data, new session ID and CSRF token, logs out "remember me" cookies on every device.
- Back button can still show old pages. With Inertia: `inertia.Middleware{..., EncryptHistory: true}` + `inertia.ClearHistory` on logout.

## Changing a password / logging out other devices

`auth.UpdatePassword(r, password)` hashes, stores, keeps the current device logged in.

- Require the current password: `rule.Field(&f.CurrentPassword, rule.Required, auth.CurrentPassword)`. Stops takeover from an unlocked laptop.
- "Log out other devices": confirm with `auth.CurrentPassword`, then `auth.UpdatePassword(r, form.Password)` with the same password. Bcrypt's new salt makes a new hash.
- Mechanism: each session and remember cookie holds a signed fingerprint of the password hash. Current device gets the new one; others fail on next request.
- Any stored hash change logs out other devices, even from a command.
- Form `Authorize` returning `auth.Authenticated(r)` sends guests to login before validation.

## Stateless authentication (request guard)

For API clients with bearer tokens or API keys. A guard is `func(r *web.Request) (*models.User, error)`; nil user = not authenticated.

```go
func User(r *web.Request) (*models.User, error) {
	token := r.BearerToken()
	if token == "" {
		return nil, nil
	}
	sum := sha256.Sum256([]byte(token))
	user, err := model.Query[models.User]().Where("api_token", "=", hex.EncodeToString(sum[:])).First(r)
	return auth.Found(&user, err)
}

route.Middleware(auth.Via(apitokens.User)).Get("/me", users.Me)
```

- SECURITY: store a SHA-256 hash of each token, never the token. A leaked DB then leaks no working tokens. SHA-256 is enough for long random tokens, and is indexable (bcrypt is not).
- Nil from guard: same as `Authenticate` for guests (`401` on API). Else `r.User`, `auth.Can` see the guard's user.
- No session on `api` routes: `Attempt`, `Login`, `Logout`, `UpdatePassword` return an error there.

## Testing

- `client.ActingAs(&user).Get("/dashboard")`. Works on guard-protected routes without running the guard.
- Factory `User` has password `password` ([factories.md](factories.md)). Test login by posting credentials; client keeps cookies.
- `AssertAuthenticated`, `AssertAuthenticatedAs(&user)`, `AssertGuest`; remember: `AssertCookiePresent("remember_web")`.
- NOTE: these assertions read the session. `ActingAs` logs in without it, so the request counts as a guest unless the handler logs someone in.

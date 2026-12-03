# Resetting Passwords

Laravel creates and verifies reset tokens, emails reset links, and stores the new hashed password. Your app owns the routes and forms. Set up authentication first (see [authentication.md](authentication.md)).

## Preparing

- Emails go through the mailer, to the address your `User`'s `MailAddress` method returns:

```go
func (u User) MailAddress() mail.Address {
	return mail.Address{Name: u.Name, Email: u.Email}
}
```

- Reset emails are **queued**: a queue worker must run to deliver them (see [queues.md](queues.md)).
- Tokens live in the default cache store (see [cache.md](cache.md)). More than one server: use a shared store (`database`, `redis`), not `memory`.

> SECURITY: reset links start with the request's host. In production Laravel answers only `APP_URL`'s host and its subdomains, so a forged `Host` header can't point a link at another site. Serving other domains? Add them to trusted hosts (see [middleware.md](middleware.md)).

## Routing

Four routes in `routes/web.go`, behind `RedirectIfAuthenticated`:

```go
route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
	route.Get("/forgot-password", passwords.ShowForgotPassword)
	route.Post("/forgot-password", passwords.SendResetLink)
	route.Get("/reset-password/{token}", passwords.ShowResetPassword).Name("password.reset")
	route.Post("/reset-password", passwords.ResetPassword)
})
```

- Name the reset form's route `password.reset`: email links point to it.
- It needs a `{token}` parameter, or the app refuses to start.

## Sending reset links

Forgot-password form posts an `email` field. Validate it, then:

```go
if err := auth.SendResetLink[models.User](r, form.Email); err != nil {
	return web.Fail(err)
}
inertia.Flash(r, "status", "If that email has an account, we've sent it a reset link.")
return web.Back()
```

- No user matches: sends nothing and returns `nil`.
- SECURITY: keep the status message identical in both cases, so the response never reveals whether an account exists.
- Another request within 60 seconds: skipped. Otherwise the new link replaces the previous one.
- `inertia.Flash` puts the message in the page's `flash` field (see [inertia.md](inertia.md)).

## Resetting the password

The link opens `password.reset`: token in `{token}`, email in the query string (`/reset-password/4Fq…?email=taylor%40laravel.com`). The form holds email, new password + confirmation, and the token in a hidden field.

```go
type NewPassword struct {
	Token    string `json:"token"`
	Email    string `json:"email"`
	Password string `json:"password"`
}
// Rules: Token Required; Email Required, Email; Password Required, Min(8), hash.Password, Confirmed

if _, err := auth.ResetPassword[models.User](r, form.Email, form.Token, form.Password); err != nil {
	return web.Fail(err)
}
inertia.Flash(r, "status", "Your password has been reset.")
return web.RedirectRoute("login")
```

- Show page: pass `r.PathValue("token")` and `r.URL.Query().Get("email")` as props.
- Make the email field read-only with `autocomplete="username"`, so a password manager saves the new password for that account.
- `ResetPassword` verifies the token, stores the new password, returns the user.
- Tokens are single-use and valid 60 minutes.
- Invalid or expired token: validation error on `email`, "This password reset token is invalid." Display errors for that field.
- A reset logs the user out on every device.

### Logging in after a reset

`ResetPassword` does **not** log the user in. Pass the returned user to `auth.Login(r, user, false)`, then `web.RedirectRoute("dashboard")`.

### Checking a link before showing the form

`auth.ValidateResetToken[models.User](r, email, token)` returns the matching user or `nil`, **without** consuming the token. `nil`: render an expired-link page instead of the form.

## Customizing the reset email

Default: `auth.ResetPasswordEmail` mailable, subject "Reset your password", Laravel's [mail](mail.md) layout.

- Wording only: `laravel vendor:publish auth reset-password` copies the view to `resources/views/vendor/auth/reset-password.html`. View gets `.URL` and `.Minutes`.
- Own subject or mailable: `auth.SendResetLinkWith` in place of `SendResetLink`. Same rules: called only for an existing user without a link in the last minute.

```go
err := auth.SendResetLinkWith(r, form.Email,
	func(ctx context.Context, user *models.User, link string) error {
		return mail.To(user).Queue(ctx, mails.ResetPassword{Name: user.Name, Link: link})
	},
)
```

> SECURITY: a reset link can change the user's password. Keep it out of logs and unencrypted storage. Queue with `mail.To(..).Queue(..)`, which encrypts queued mail. Never put the link in a plain queued job.

## Testing

Mail fake (`mailtest.New(client)`), read the token from the queued email's link, post the reset form:

```go
emails := mailtest.New(client)
user := client.Create(factories.User)
client.Post("/forgot-password", url.Values{"email": {user.Email}}).AssertRedirect("/")

sent := emails.Queued[auth.ResetPasswordEmail]()
link, _ := url.Parse(sent[0].Mailable.URL)
token := strings.TrimPrefix(link.Path, "/reset-password/")

client.Post("/reset-password", url.Values{
	"token": {token}, "email": {user.Email},
	"password": {"new-password"}, "password_confirmation": {"new-password"},
}).AssertRedirect("/login")
```

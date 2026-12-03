# Email Verification

Email the user a signed link, check it when opened, keep unverified users out of chosen routes. App owns routes and pages. Needs authentication first ([authentication.md](authentication.md)).

## Setup

- `User` fields read by name: `Email` (address) and `EmailVerifiedAt *time.Time` (nullable `email_verified_at`, set on verify). New apps have both.
- Links go through [mail](mail.md) to `MailAddress()`:

```go
func (u User) MailAddress() mail.Address {
	return mail.Address{Name: u.Name, Email: u.Email}
}
```

### Routes

Three routes behind `Authenticate`. SECURITY: throttle resend and verify, each in its own bucket ([rate-limiting.md](rate-limiting.md)), so nobody floods an inbox or guesses links, and six resends still leave the latest link usable.

```go
route.Middleware(auth.Authenticate{}).Group(func(route *routing.Router) {
	route.Get("/email/verify", verification.Notice).Name("verification.notice")

	route.Post("/email/verification-notification", verification.Resend).
		Middleware(middleware.ThrottlePerMinute(6).WithBucket("verification-resend"))

	route.Get("/email/verify/{id}/{hash}", verification.Verify).Name("verification.verify").
		Middleware(middleware.ThrottlePerMinute(6).WithBucket("verification-verify"))
})
```

- Names `verification.notice` and `verification.verify` are required ([routing.md](routing.md)).
- `verification.verify` lacking `{id}` or `{hash}`: app refuses to start and names the missing parameter.

## Sending links

After sign-up (`model.Create` + `auth.Login`): `auth.SendVerificationLink(r, &user)`.

- Queues an `auth.VerificationEmail`; a queue worker sends it ([queues.md](queues.md)).
- Signed link valid 60 minutes ([urls.md](urls.md)).
- Does nothing if the email is already verified.

Notice page + resend form; both send already-verified users on:

```go
func Resend(r *web.Request) *web.Response {
	user := r.User[models.User]()
	if user.EmailVerifiedAt != nil {
		return auth.RedirectIntended("/dashboard")
	}
	if err := auth.SendVerificationLink(r, user); err != nil {
		return web.Fail(err)
	}
	inertia.Flash(r, "status", "We've sent you a new verification link.")
	return web.Back()
}
```

`inertia.Flash` lands in the page's `flash` field ([inertia.md](inertia.md)). `Notice` renders e.g. `inertia.Render("auth/VerifyEmail", inertia.Props{"email": user.Email})`.

## Verifying

```go
func Verify(r *web.Request) *web.Response {
	_, err := auth.VerifyEmail[models.User](r)
	switch {
	case errors.Is(err, urls.ErrExpired), errors.Is(err, urls.ErrInvalidSignature),
		errors.Is(err, auth.ErrInvalidVerificationLink):
		inertia.Flash(r, "status", "That verification link has expired or is invalid. Please request a new one.")
		return web.RedirectRoute("verification.notice")
	case err != nil:
		return web.Fail(err)
	}
	inertia.Flash(r, "status", "Your email is verified.")
	return auth.RedirectIntended("/dashboard")
}
```

- Checks: link unchanged and unexpired, sent to the logged-in user, at their current address. Then sets `email_verified_at` to now and returns the user.
- Opening the same link twice gives the same result.
- Failures:

| Case | Result |
| --- | --- |
| Guest | Login page first; `RedirectIntended` returns them to the link |
| Expired or changed link | `403` wrapping `urls.ErrExpired` / `urls.ErrInvalidSignature` |
| Link for another user or an old address | `auth.ErrInvalidVerificationLink`, `403` "This verification link is invalid." |

- Plain `web.Fail(err)` is fine too. App-wide handling: render errors yourself ([errors.md](errors.md)).

## Requiring a verified email

```go
route.Middleware(auth.Authenticate{}, auth.RequireVerifiedEmail{}).Group(func(route *routing.Router) {
	route.Get("/billing", billing.Show)
})
```

- Put it **after** `Authenticate` (needs a user).
- Unverified: redirect to `verification.notice`; `RedirectIntended` in `Verify` brings them back. JSON request: `403`.
- In code: `if user.EmailVerifiedAt == nil { ... }`.

## Changing the email

Clear `email_verified_at` in the **same** update, then resend:

```go
rule.Field(&f.Email, rule.Required, rule.Email, model.Unique[models.User]().Ignore(r.User[models.User]()))
// (Rules(r *web.Request) (validation.Rules, error) form to reach r)

if err := model.Update(r, user, db.Values{"email": form.Email, "email_verified_at": nil}); err != nil {
	return web.Fail(err)
}
if err := auth.SendVerificationLink(r, user); err != nil {
	return web.Fail(err)
}
```

- `model.Update` sets `Email` and `EmailVerifiedAt` on the struct, so the link goes to the new address.
- Links to the old address stop working at once: each link hashes the current email.

## Customizing the email

Default mailable `auth.VerificationEmail`, subject "Verify your email address", Laravel mail components.

- Change wording: `laravel vendor:publish auth verify-email` writes `resources/views/vendor/auth/verify-email.html`. View gets `.URL` (signed link) and `.Minutes`.
- Own mailable/subject: `auth.SendVerificationLinkWith(r, user, func(ctx context.Context, user *models.User, link string) error { return mail.To(user).Queue(ctx, VerifyYourEmail{Name: user.Name, URL: link}) })`. Calls the func only for unverified users.
- Link in another email regardless of status (welcome mail): `auth.VerificationLink(r, user)`.

## Testing

```go
client := tests.New(t)
emails := mailtest.New(client)
user := client.Create(factories.User.State(factories.Unverified))

client.ActingAs(&user).Post("/email/verification-notification", nil)
sent := emails.Queued[auth.VerificationEmail]()
link, _ := url.Parse(sent[0].Mailable.URL)
client.ActingAs(&user).Get(link.RequestURI()).AssertRedirect("/dashboard")
```

Factory `User` is verified by default; use `factories.Unverified` for unverified accounts ([factories.md](factories.md)).

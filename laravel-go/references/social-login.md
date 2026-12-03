# Social Login

`auth/social` package: log in with Google, GitHub, Microsoft, or any OAuth 2.0 provider you [add](#adding-providers). It redirects to the provider, checks the response, and returns the user's ID, name, and email. You decide what to store, then call `auth.Login` (see [authentication.md](authentication.md)).

Each login's state lives in the session (see [state.md](state.md)): put the routes in `routes/web.go` (`web` group).

## Configuration

Create an OAuth app in each provider's console. Add only providers you offer:

```ini
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
MICROSOFT_CLIENT_ID=
MICROSOFT_CLIENT_SECRET=
```

- Callback URL: `/auth/{provider}/callback` on your host (`https://example.com/auth/google/callback`). Local: also register `http://localhost:8000/auth/google/callback`.
- Other callback: set `GOOGLE_REDIRECT_URI` / `GITHUB_REDIRECT_URI` / `MICROSOFT_REDIRECT_URI` and give the callback route the same path. A bare path is relative to the request host.

| Provider | Setup |
| --- | --- |
| Google | Cloud console: **OAuth client ID**, type **Web application**, callback under **Authorized redirect URIs** |
| GitHub | **Developer settings** > **OAuth Apps**; **Authorization callback URL**. Enterprise Server: `GITHUB_URL=https://github.example.com` (profiles from `/api/v3`) |
| Microsoft | Entra **App registrations**; **Web** redirect URI; secret under **Certificates & secrets** |

Microsoft **Supported account types** must match `MICROSOFT_TENANT`:

| `MICROSOFT_TENANT` | Who can log in |
| --- | --- |
| `common` (default) | Work, school, or personal accounts |
| `organizations` | Work or school accounts |
| `consumers` | Personal accounts |
| A tenant ID | Only that organization |

Microsoft: under **Token configuration** add the `xms_edov` optional claim to the ID token. Without it, work/school emails count as **unverified** and accounts can't be linked. Personal accounts don't need it.

## Users table

Migration (see [migrations.md](migrations.md)), listed in `All` after the users table:

```go
return schema.Alter(ctx, "users", func(table *schema.Blueprint) {
	table.String("password").Nullable().Change()
	table.String("provider").Nullable()
	table.String("provider_id").Nullable()
	table.Unique("provider", "provider_id")
})
```

Model (see [models.md](models.md)): `Password *string` (`nil` = no password), `Provider *social.Provider` (`google`, `github`), `ProviderID *string` with `json:"-"`. Keep existing methods like `MailAddress`. A provider-only user logs in via the form only after setting a password with a reset (see [passwords.md](passwords.md)).

## Routes

```go
route.Middleware(auth.RedirectIfAuthenticated{}).Group(func(route *routing.Router) {
	route.Get("/auth/{provider}/redirect", sociallogin.Redirect)
	route.Get("/auth/{provider}/callback", sociallogin.Callback)
})

func Redirect(r *web.Request) *web.Response {
	return social.Redirect(r, social.Provider(r.PathValue("provider")))
}
```

- Accepts `google`, `github`, `microsoft`, and added providers. Any other name: `404`.
- Provider without client ID/secret: `404` plus a log warning naming the variables.
- Link with Inertia `<Link href="/auth/google/redirect">` or `<a>`. `social.Redirect` tells Inertia to do a full page load.

## Callback

`social.User(r, provider)` checks the callback belongs to a login this session started, then asks the provider who the user is. Flow of `findOrCreateUser`:

1. Find by `provider` = `profile.Provider` AND `provider_id` = `profile.ID`. Found: return it.
2. `email := profile.VerifiedEmail()`. Empty: return no user; the callback flashes "We couldn't confirm your email address." and redirects to `/login`.
3. No user with that email: create one with `EmailVerifiedAt` = `date.Now(ctx)`, `Provider`, `ProviderID`, `Name: cmp.Or(profile.Name, email)`. No verification email needed.
4. Existing user with unverified email: update `{"password": nil, "email_verified_at": date.Now(ctx)}`.
5. Existing user without `Provider`: set `provider`, `provider_id`.

Then `auth.Login(r, user, true)` and `auth.RedirectIntended("/dashboard")`.

> SECURITY: always look users up by `profile.Provider` + `profile.ID` first, never by email alone. The provider ID stays the same when the user changes email there.

### Linking existing accounts

> SECURITY: link only by an address `VerifiedEmail()` returns. An unverified address could be anyone's: any Microsoft org admin can give an account your user's email.
>
> SECURITY: before linking an account whose email your app never verified, remove its password and mark it verified. Otherwise an attacker signs up first with the victim's address and own password, and keeps that password after the owner links Google. Removing the password also logs out every session and remember cookie made with it.

- `profile.Email`: the address even when unverified (contact use). `profile.EmailVerified`: whether the provider verified it.

### Errors

| Error | Meaning | Via `web.Fail` |
| --- | --- | --- |
| `social.ErrDenied` | User declined consent | `403`. Usually check with `errors.Is` and redirect to `/login` |
| `social.ErrInvalidState` | Callback not from a login of this session (old URL reopened) | `403` |
| `*social.ProviderError` | Provider failed | `502`, reported to logs |

### Scopes and parameters

```go
social.RedirectWith(r, social.GitHub, social.Options{Scopes: []string{"repo"}})
social.RedirectWith(r, social.Google, social.Options{Params: url.Values{"prompt": {"select_account"}}})
```

- Scopes add to the defaults (profile + email).
- Never put `state`, `scope`, or `redirect_uri` in `Params`: Laravel sets them and `RedirectWith` panics.

## Profile

`social.User` returns `*social.Profile`. Missing fields are empty.

| Field | Type | Holds |
| --- | --- | --- |
| `Provider` | `social.Provider` | Provider used |
| `ID` | `string` | User's ID at the provider. Never changes |
| `Name` | `string` | Full name |
| `Nickname` | `string` | Username (GitHub). Not Google/Microsoft |
| `Email` | `string` | Address, verified or not |
| `EmailVerified` | `bool` | Provider verified ownership of `Email` |
| `Avatar` | `string` | Picture URL. Not Microsoft |
| `Token` | `social.Token` | Access token for the provider's API |
| `Raw` | `map[string]any` | Everything the provider sent |

- `social.Token`: `Access`, plus `Refresh`, `ExpiresAt` when sent, `Scopes` granted.
- Printing hides the access token; **JSON encoding does not**. Store it in an encrypted `text` column (see [encryption.md](encryption.md)):

```go
GitHubToken *crypt.Encrypted[social.Token] `json:"-" db:"github_token"`
// callback: model.Update(r, user, db.Values{"github_token": profile.Token})
// later: httpclient.Token(user.GitHubToken.Value.Access).Get(r, "https://api.github.com/user/repos")
```

- `Raw`: Google/Microsoft = ID token claims; GitHub = `/user` API response (`profile.Raw["company"]`). HTTP client: [http-client.md](http-client.md).

### Restricting to your organization

- Microsoft: set `MICROSOFT_TENANT` to your tenant ID. Microsoft refuses others.
- Google: check the `hd` claim in the callback right after `social.User`:

```go
if profile.Provider == social.Google && profile.Raw["hd"] != "example.com" {
	return web.Abort(http.StatusForbidden)
}
```

- `"hd": {"example.com"}` in `Params` limits Google's account chooser. Keep the check anyway: anyone can remove the parameter from the URL.

## Adding providers

Register `social.OAuth2` in `Register` in `bootstrap/app.go`. Read settings with `app.Env()` (respects `.env.testing` and `laraveltest.Env`):

```go
gitlab := app.Env().String("GITLAB_URL", "https://gitlab.com")
app.SocialProvider("gitlab", social.OAuth2{
	AuthorizeURL: gitlab + "/oauth/authorize",
	TokenURL:     gitlab + "/oauth/token",
	Scopes:       []string{"openid", "profile", "email"},
	ClientID:     app.Env().String("GITLAB_CLIENT_ID", ""),
	ClientSecret: app.Env().String("GITLAB_CLIENT_SECRET", ""),
	User:         social.UserInfo(gitlab + "/oauth/userinfo"),
})
```

- `social.Redirect`, `social.User`, `FakeSocial` accept the name, with the same state and PKCE checks. Callback: `/auth/gitlab/callback`.
- `social.UserInfo` reads OpenID Connect user info: `sub` > `ID`, `preferred_username` > `Nickname`, `picture` > `Avatar`; `name`, `email`, `email_verified` map to matching fields. All fields also in `Raw`. Include `"openid"` in `Scopes`.
- Empty `ClientID`: its routes return `404`.
- Packages: `app.SocialProvider` in the package's `Register` (see [packages.md](packages.md)). Precedence: app `Register` > package providers and built-in `google`/`github`/`microsoft`.

> WARNING: `VerifiedEmail` trusts the provider's `email_verified`. On a provider run by a third party (a customer's Okta), that admin decides what counts as verified. Link by email only through providers whose admins you trust.

### Non-OIDC providers

Set `User` to your own `func(ctx context.Context, token social.Token) (*social.Profile, error)` that calls the provider's API with `httpclient.Token(token.Access).EnsureSuccessful().Get(...)` and maps the response (Discord: `username`, `global_name`, `verified`).

- Laravel fills `Provider` and `Token` on the returned profile.
- Error or empty `ID`: login fails with `*social.ProviderError` (`502`).
- Set `EmailVerified` only when the provider explicitly confirms ownership. Linking relies on it.

## Testing

`client.FakeSocial(provider, &social.Profile{...})` returns a client whose logins skip the provider: `social.Redirect` goes to a fake URL; `social.User` returns your profile without checking the session.

```go
google := client.FakeSocial(social.Google, &social.Profile{
	ID: "google-123", Name: "Taylor Otwell", Email: "taylor@laravel.com", EmailVerified: true,
})
google.Get("/auth/google/redirect").AssertRedirect("https://social.fake/google/authorize")
google.Get("/auth/google/callback").AssertRedirect("/dashboard")
client.Get("/dashboard").AssertOK()
```

- The fake client shares cookies with `client`: the logged-in user stays logged in.
- Fake `Raw` is `nil`: code reading claims (the `hd` check) refuses the user. Supply `Raw: map[string]any{"hd": "example.com"}`.
- Unverified email: leave `EmailVerified` false.
- Cancel: `client.FakeSocialDenied(social.Microsoft).Get("/auth/microsoft/callback").AssertRedirect("/login")`.

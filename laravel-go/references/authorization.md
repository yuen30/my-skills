# Authorization

Authentication ([authentication.md](authentication.md)) says who the user is. Authorization says what they may do. Rules live in **policies**: plain functions, one per ability, each returning an `auth.Ability`. You call the policy function to check, so a misspelled name or wrong record type fails at compile time.

```go
if err := auth.Authorize(r, policies.UpdatePost(&post)); err != nil {
	return web.Fail(err)
}
```

## Writing policies

- Package `policies`, one file per model (`policies/post.go`). Model-less abilities in their own file (`policies/admin.go`).
- Each function takes the records the decision needs, returns `auth.Ability[models.User]`. The ability gets the logged-in user and returns `nil` (allow) or a denial.
- Nothing to register: import `policies` where you check.
- Names: `ViewAnyPost`, `ViewPost`, `CreatePost`, `UpdatePost`, `DeletePost`, `RestorePost`, `ForceDeletePost`, plus any custom ability.
- Abilities may share unexported helpers in the same file (`ownsPost(user, post)`).

```go
func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func CreatePost() auth.Ability[models.User] { // no record
	return func(user *models.User) error {
		return auth.Allow(user.EmailVerifiedAt != nil)
	}
}
```

## Responses

| Return | Response |
| --- | --- |
| `nil` | Allowed |
| `auth.Allow(false)` | `403` "This action is unauthorized." (`Allow(true)` = `nil`) |
| `auth.Deny("You do not own this post.")` | `403` with the message |
| `auth.DenyAsNotFound()` | `404`: hides that the record exists (another team's project) |
| `auth.DenyWithStatus(401)` | That status with its standard text |

## Guests

- Default: guests are denied an `auth.Ability` without running it, so it always gets a user.
- To decide for guests, return `auth.GuestAbility[models.User]`; it receives `nil` for a guest:

```go
func ViewPost(post *models.Post) auth.GuestAbility[models.User] {
	return func(user *models.User) error {
		return auth.Allow(post.Published || user != nil && user.ID == post.UserID)
	}
}
```

## Administrators: wrap abilities

```go
func orAdmin(ability auth.Ability[models.User]) auth.Ability[models.User] {
	return func(user *models.User) error {
		if user.IsAdmin {
			return nil
		}
		return ability(user)
	}
}

func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return orAdmin(func(user *models.User) error { return auth.Allow(user.ID == post.UserID) })
}
```

- Wrapper runs first. Return `nil`: grant now. Return a denial (`auth.Deny("Your account is suspended.")`): deny now. Call the wrapped ability: let it decide.
- `orAdmin` never sees `nil` (guests denied earlier). A `GuestAbility` wrapper must check `nil` first.
- Leave the wrapper off abilities admins must not have (`ForceDeletePost`).

## Abilities that query the database

Take `context.Context` as the first argument and query with it:

```go
func DeletePost(ctx context.Context, post *models.Post) auth.Ability[models.User] {
	return func(user *models.User) error {
		if user.ID != post.UserID {
			return auth.Deny("You do not own this post.")
		}
		commented, err := model.Query[models.Comment]().Where("post_id", "=", post.ID).Exists(ctx)
		if err != nil {
			return err
		}
		if commented {
			return auth.Deny("You can't delete a post with comments.")
		}
		return nil
	}
}
```

- Handler passes `r`: `policies.DeletePost(r, &post)`.
- A non-denial error (failed query) fails the request with `500`, not a denial.

## Checking abilities

| Call | Returns |
| --- | --- |
| `auth.Authorize(r, ability)` | `nil` or the denial; `web.Fail(err)` sends its status + message |
| `auth.Can(r, ability)` | `bool`; error only for unexpected failure, never for a denial |

- Both read the user from ctx (like `auth.User`), so they work on guest routes. Guest: `403` from `Authorize`, `false` from `Can`, unless it is a `GuestAbility`.
- Code below the handler: `auth.Authorize(ctx, policies.UpdatePost(&post))`.
- Several records: pass them in order, `policies.MovePost(&post, &category)`.
- Find the record first with `model.FromRoute` ([models.md](models.md)).

## Authorizing a form

Give the form type an `Authorize` method ([validation.md](validation.md)). `r.Validate` calls it **before** validating; a denied user gets the denial, not validation errors.

```go
func (UpdatePost) Authorize(r *web.Request) error {
	post, err := model.FromRoute[models.Post](r, "post")
	if err != nil {
		return err
	}
	return auth.Authorize(r, policies.UpdatePost(&post))
}
```

## Subjects other than the logged-in user

- Ability for another type: `func CreateProject() auth.Ability[models.Team]`.
- `Authorize`/`Can` check only the logged-in user. For others, call the ability: `policies.CreateProject()(&team)` (denial = `403` + message).
- `auth.AuthorizeFor(&team, ability)`: denial error; `nil` subject treated as guest. `auth.Allows(&team, ability)`: `bool`. Both work for any user, e.g. each team member.
- Outside handlers (jobs, commands), call the ability with the user you received: `policies.UpdatePost(post)(author)`.

## Sharing abilities with the frontend

- Views ([views.md](views.md)): add policy functions to `ViewFuncs` in `bootstrap/app.go`, then `{{if can (updatePost .Post)}}...{{end}}`; `cannot` is the opposite.
- Inertia ([inertia.md](inertia.md)): `auth.Can` in the handler, pass as props (`"can": map[string]bool{"update": canUpdate}`).
- Every page: return from `share`; dotted keys extend the shared `auth` prop: `"auth.permissions.post.create": canCreatePosts`.
- SECURITY: a hidden button does not protect an endpoint. The action's handler must still call `auth.Authorize`.

## Testing

- Feature test: `client.ActingAs(&other).PutJSON(path, body).AssertForbidden().AssertJSONPath("message", "You do not own this post.")`, then as the author.
- Unit test: call the ability directly, `policies.UpdatePost(&post)(&user)`. Wrappers like `orAdmin` run too.

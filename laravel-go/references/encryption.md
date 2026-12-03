# Encryption

`crypt` package: AES-256 encryption plus a MAC on each value, so a value someone changed fails to decrypt. Use it for secrets you read back (third-party API tokens). Passwords: hash instead, see [hashing.md](hashing.md).

The encrypter also protects your cookies, including the session cookie (see [state.md](state.md)). The app depends on it even if you never call `crypt`.

## Configuration

- Key: `APP_KEY` in `.env`. The Laravel CLI sets it when it creates the app.
- No `.env` (fresh clone): `laravel key:generate` creates `.env` from `.env.example` and writes a random key.
- Cipher: `APP_CIPHER`. Default `AES-256-CBC`. Also `AES-128-CBC`, `AES-128-GCM`, `AES-256-GCM`.
- Set the cipher **before** you generate `APP_KEY`: AES-128 ciphers take a shorter key.
- Changing the cipher later makes everything encrypted unreadable, even with the keys in `APP_PREVIOUS_KEYS`.

> SECURITY: keep `APP_KEY` secret. Anyone who has it can read your encrypted values, forge your cookies, and create signed URLs your app trusts (see [urls.md](urls.md)).

## Rotating the key

A new key alone makes every encrypted cookie unreadable: all users are logged out. Values encrypted with the old key no longer decrypt.

1. Copy the current `APP_KEY` into `APP_PREVIOUS_KEYS` (comma-separated, exactly as set in `APP_KEY`).
2. Run `laravel key:generate --force`. Without `--force` it refuses to replace a set key.

```ini
APP_KEY=base64:J63qRTDLub5NuZvP+kb8YIorGS6qFYHKVo6u7179stY=
APP_PREVIOUS_KEYS=base64:2nLsGFGzyoae2ax3EF2Lyq/hH6QghBGLIq5uL+Gp8/w=
```

- Encrypt: always the current key. Decrypt: current key first, then each previous key.
- Users stay logged in. Signed URLs and password reset links already sent keep working.
- Database values stay encrypted with the old key until something writes them again. Keep the old key until you [re-encrypt](#re-encrypting-columns) those rows.

## Using the encrypter

Each function finds the key in the context: a handler passes `r`, a job or command passes its `ctx`.

| Function | Use |
| --- | --- |
| `crypt.EncryptString(ctx, s)` | Encrypt a string |
| `crypt.DecryptString(ctx, s)` | Decrypt. Errors when the value was changed or the key is gone |
| `crypt.Encrypt(ctx, v)` | Encrypt any value that encodes to JSON (a struct) |
| `crypt.Decrypt[T](ctx, s)` | Decode back into `T` |

```go
githubToken, err := crypt.EncryptString(r, form.Token)
// ...
token, err := crypt.DecryptString(r, *user.GitHubToken)
if err != nil {
	return web.Redirect("/settings").With("status", "Please connect your GitHub account again.")
}
```

No need to handle a decrypt failure: pass the error to `web.Fail` (server error).

## Encrypting model columns

Declare the field as `crypt.Encrypted[T]` on a model (see [models.md](models.md)). Laravel encrypts on create/update and decrypts on load. Code sees plain values; the database holds only ciphertext.

```go
type User struct {
	ID          int64                    `json:"id"`
	GitHubToken *crypt.Encrypted[string] `json:"-" db:"github_token"`
}
```

- Column: `text` (ciphertext is longer and variable). Migration: `table.Text("github_token").Nullable()` (see [migrations.md](migrations.md)).
- Pointer = nullable column. A user without a token has a `nil` field.
- `db` tag here because snake case of `GitHubToken` is `git_hub_token`.
- Prints as `Encrypted([redacted])`. **Refuses to encode as JSON**: a page or JSON response holding the model fails until the field has `json:"-"`. Pass the plain value yourself when a response needs it.
- Create/update take the plain value: `db.Values{"github_token": form.Token}`.
- Set the field yourself (before `model.Create`): `user.GitHubToken = new(crypt.NewEncrypted(token))`.
- Read: `user.GitHubToken.Value`.
- Load decrypts with the current key, then each previous key. No key works: the query fails with an error naming the column.

### Lists and structs

- `crypt.Encrypted[[]string]`, `crypt.Encrypted[map[string]string]`: Laravel encrypts the JSON. Write the plain slice/map; read `.Value`.
- Own struct: give its fields `json` tags, as for a JSON column. `crypt.Encrypted[DeployHook]`; update with the plain struct.
- `crypt.Encrypted[social.Token]` stores OAuth tokens (see [social-login.md](social-login.md)).
- `Encrypted[string]` encrypts the raw string. Other types encode as JSON first.

### Querying encrypted columns

Same value encrypted twice gives two different ciphertexts. `Where("github_token", "=", token)` matches no row. `WhereNull` and `WhereNotNull` still work.

Need a lookup by secret (an API key a client sends)? Store a hash of it in a separate indexed column and query that (see [authentication.md](authentication.md)).

## Re-encrypting columns

After rotation, old rows stay on the old key until rewritten.

- `field.UsesPreviousKey()`: a previous key decrypted this value.
- An update skips unchanged columns, but **always** writes a field a previous key decrypted. Assigning the same value re-encrypts it with the current key.
- Re-encrypt before removing the old key from `APP_PREVIOUS_KEYS`.

Command (see [console.md](console.md)), added to `All` in `commands/commands.go`:

```go
func (*ReencryptTokens) Run(ctx context.Context, c *console.Console) error {
	users := model.Query[models.User]().WhereNotNull("github_token")

	for user, err := range users.LazyByID(ctx, 100) {
		if err != nil {
			return err
		}
		if !user.GitHubToken.UsesPreviousKey() {
			continue
		}
		if err := model.Update(ctx, &user, db.Values{"github_token": user.GitHubToken.Value}); err != nil {
			return err
		}
	}

	c.Success("Tokens re-encrypted.")
	return nil
}
```

Run `laravel users:reencrypt-tokens` after deploying the new key.

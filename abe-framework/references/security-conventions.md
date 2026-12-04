Read when handling secrets, auth tokens, sessions, file uploads, personal data or dependency updates in any stack.

# Security conventions (user rules)

1. **Secrets:** AWS Secrets Manager or SSM Parameter Store in deployed environments. `.env` is in `.gitignore`; commit only `.env.example` with empty values. A leaked secret is rotated, not just deleted from git.
2. **PII in logs:** mask tax ID, national ID, phone, email and bank account (e.g. `******7890`). Never log passwords, tokens, cookies or full request bodies.
3. **File uploads:** upload straight to a private S3 bucket through a presigned URL. Whitelist type by extension and magic bytes, enforce a size limit, store under a random key, and serve through short-lived presigned URLs.
4. **Tokens and sessions:** short-lived access tokens (about 15 minutes) with rotating refresh tokens; session cookies `HttpOnly`, `Secure`, `SameSite=Lax`. Passwords hashed by the framework's hasher (argon2id or bcrypt).
5. **Dependencies:** CI runs the stack's audit (`composer audit`, `npm audit`, `pip-audit`, `govulncheck`, `cargo audit`); high or critical findings block the merge or are reported to the user.

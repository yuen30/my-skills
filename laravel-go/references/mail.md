# Mail

Each kind of email is a mailable: a type whose `Build()` returns a `mail.Message`, usually with an email [view](views.md) as body. Deliver through Resend, Amazon SES, `log`, or your own transport. Pass `r` in handlers, the received `ctx` in jobs and commands.

## Configuration

| Variable | Sets | Default |
|---|---|---|
| `MAIL_MAILER` | Default mailer | `log` |
| `MAIL_FROM_ADDRESS`, `MAIL_FROM_NAME` | Sender when the message names none | `hello@example.com`, `APP_NAME` |
| `MAIL_QUEUE_CONNECTION`, `MAIL_QUEUE` | Where queued email goes | Queue default connection and its default queue |
| `MAIL_LOGO_URL` | Header image | None: header shows `APP_NAME` |

| Mailer | Does |
|---|---|
| `resend` | Resend API |
| `ses` | Amazon SES |
| `log` | Logs sender, recipients, subject, text body at `info`; HTML at `debug`. Sends nothing. Default |
| `failover` | Tries mailers in order until one works |

One email through another mailer: `mail.Use("ses").To(customer).Send(r, mails.OrderShipped{Order: order})`.

### Resend

`MAIL_MAILER=resend`, `RESEND_API_KEY=re_...`. Options from `go.laravel.com/mail/resend`, listed in `Message.Options`:

- `resend.Template{ID, Variables}`: hosted template supplies the body, so no `View`/`HTML`/`Text`. Other transports ignore it, so a template email fails on SES (no body).
- `resend.Topic{ID}`: unsubscribe by topic.

### Amazon SES

`MAIL_MAILER=ses`, `AWS_DEFAULT_REGION`, optional `SES_CONFIGURATION_SET`. Reads `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`; else the same chain as an S3 disk (`AWS_PROFILE`, EC2/ECS/EKS IAM role; see [storage.md](storage.md)). SES sends only from verified addresses and domains.

### Failover

`MAIL_MAILER=failover` tries `resend`, then `ses`, logging a warning on each failure. Change order in `configure` (see [configuration.md](configuration.md)):

```go
cfg.Mail.Failover = []string{"ses", "resend"}
```

### Your own mailers

Register in `Options.Register`; read secrets through `app.Env()` so `.env.testing` and `laraveltest.Env` apply:

```go
app.Mailer("marketing", &resend.Transport{Key: app.Env().String("RESEND_MARKETING_KEY", "")})
```

Then `mail.Use("marketing").To(user).Queue(r, mails.Changelog{})`.

## Mailables

```go
type OrderShipped struct{ Order models.Order }

func (m OrderShipped) Build() mail.Message {
	return mail.Message{
		Subject: fmt.Sprintf("Order #%d has shipped", m.Order.ID),
		View:    "mails.order-shipped", // resources/views/mails/order-shipped.html
		Data:    m,                     // view reads {{.Order.ID}}
	}
}
```

- Live in a `mails` package. Laravel calls `Build` on `Send`/`Queue`.
- `Build` takes no ctx. Build URLs in the view with `route`/`url`.
- HTML body comes from `View`; a plain text body is generated from it.

| `mail.Message` field | Sets |
|---|---|
| `From` | Sender, instead of `MAIL_FROM_*` |
| `ReplyTo` | Reply addresses |
| `To`, `CC`, `BCC` | Recipients, added to the sender code's |
| `Subject` | Subject |
| `View` | HTML view, plus generated text body |
| `Data` | What `View`/`TextView` display |
| `TextView` | `.txt` view for the text body |
| `HTML` | Prebuilt HTML body, no `View` |
| `Text` | Text body. With no `View`, the email is text only |
| `Attachments` | [Files](#attachments) |
| `Inline` | [Inline images](#inline-images) by content ID |
| `Headers` | Custom headers (`List-Unsubscribe`) |
| `Tags` | Provider-stored names/values for filtering and webhooks |
| `Options` | Provider options (`resend.Template`) |

`mail.Message` is a mailable too, for one-offs:

```go
mail.To(mail.Addr("ops@example.com")).Send(ctx, mail.Message{Subject: "Import finished", Text: "Done."})
```

## Views

`html/template` files in `resources/views`. Render `{{template "mail::layout" .}}` and put the body in `{{define "content"}}`.

- Rendered without a request, even from a handler. `route`, `url`, `config` work (URLs start with `APP_URL`). `old`, `csrfField`, `session` fail the render.
- Logo: `MAIL_LOGO_URL`, public PNG, 64px tall, max 400px wide. Gmail and Outlook show no SVG.

| Component | Shows |
|---|---|
| `{{template "mail::button" (dict "Label" "Pay" "URL" .URL)}}` | Button. `"Secondary" true`, `"Align" "center"/"right"` |
| `{{template "mail::panel" (render "eta" .)}}` | Set-apart box |
| `{{template "mail::table" (render "items" .)}}` | Wraps an HTML `<table>` |
| `{{template "mail::subcopy" (render "link" .)}}` | Fine print, in the `subcopy` block |
| `{{template "mail::header"}}` | Layout header row |
| `{{template "mail::footer" "Acme Inc."}}` | Layout footer |

Each component takes one value: settings via `dict`, content via `render "block" .` (runs one of the view's own `{{define}}` blocks, returns its HTML).

| Layout block | Holds | Default |
|---|---|---|
| `content` | Body | Empty |
| `subcopy` | Fine print | Empty |
| `header` | Header row | `{{template "mail::header"}}` |
| `footer` | Footer | `© {{config.App.Name}}. All rights reserved.` |
| `head` | Extra `<head>` tags | Empty |

### Plain text

- Generated for every email: view renders again with simplified component markup, then HTML becomes text.
- `isText` is true in that render: `{{if not isText}}<img ...>{{end}}`.
- Own text body: `.txt` view of the same name + `TextView: "mails.order-shipped"`. Rendered by `text/template`: escapes nothing.
- No view at all: set `Text`.

### Customizing

- Base view (`mails.base`) renders `mail::layout` and defines `footer`/`header`/`head`; emails render `{{template "mails.base" .}}`. Text body uses your blocks too.
- `head` CSS restyles headings, paragraphs, links, lists, tables. It cannot change component colors: those are inline.
- Copy components: `laravel vendor:publish mail button` (no name = all + layout) into `resources/views/vendor/mail/`. Applies everywhere, including Laravel's reset and verification emails. Keep each component's `{{if isText}}` branch.

> NOTE: `html/template` strips comments, so use `{{mso ...}}` for Outlook conditional comments. `mso` writes unescaped markup: pass only literal strings written in the view, never user data.

### Preview

`mail.Render(r, mailable)` returns the `*mail.Email` a transport would get. Return `web.HTML(email.HTML)` from a route registered only in the local environment.

## Sending

```go
if err := mail.To(customer).Queue(r, mails.OrderShipped{Order: order}); err != nil {
	return web.Fail(err)
}
```

Both methods render and validate first. A broken view, invalid address or missing recipient errors at the call site.

- `Queue`: pushes the rendered email to the queue, returns at once. Worker delivers with retries. Use in handlers.
- `Send`: delivers now, returns the provider's error. No retry. Use in commands or self-retrying jobs.
- Mailable names its own `To`: skip `mail.To`, call `mail.Queue(r, m)` / `mail.Send(ctx, m)`.

### Recipients

`To`, `CC`, `BCC` take any value with `MailAddress() mail.Address`. Add it to `User` (and `*models.User` works too):

```go
func (u User) MailAddress() mail.Address { return mail.Address{Name: u.Name, Email: u.Email} }
```

Literal: `mail.Addr(email, name...)`. Each call returns a new mailer, so chain and reuse: `mail.To(user).CC(mail.Addr("sales@example.com")).BCC(mail.Addr("audit@example.com"))`.

### Queueing

```go
mail.To(customer).Delay(10*time.Minute).OnConnection("redis").OnQueue("mail").Queue(r, m)
```

- Rendered at queue time and encrypted with the app key, so reset links are safe in the queue.
- 3 tries, 10s then 1m apart. Permanent rejection (address does not exist) fails without retry; see `laravel queue:failed`.
- Queued with a tx `ctx`: waits for commit; rollback discards. See [queues.md](queues.md).
- Content is frozen at queue time. Data must be current at send time? Dispatch your own job that loads the data and calls `Send`.

### Background

`r.Background(func(ctx) error { return mail.To(c).Send(ctx, m) })` needs no worker (see [context.md](context.md)). In a tx it starts after commit. Failures are reported, but not retried, and a crash loses the email. Use `Queue` for mail that must arrive.

> NOTE: `Queue` waits for an active tx to commit; `Send` does not. `Send` inside a tx: wrap in `db.AfterCommit` (see [database.md](database.md)).

## Attachments

| Function | Attaches |
|---|---|
| `AttachData(data, name)` | Bytes in memory |
| `AttachUpload(upload, name)` | File uploaded with this request ([requests.md](requests.md)) |
| `AttachFile(path)` | App file; relative to the base path |
| `AttachDisk(disk, name)` | File on a storage disk |
| `AttachFS(fsys, name)` | File in any `fs.FS` (embedded) |
| `AttachURL(url)` | HTTPS URL. Resend fetches it; others download |

- Total up to 25 MiB. Chain `.As("Name.pdf")` and `.WithMime("application/pdf")`. Default name: last path/URL part; type from extension.
- `AttachFile`/`AttachDisk`/`AttachFS`/`AttachURL` read at send time. A queued job stores only the location, so the file must still exist for the worker. `Queue` with `AttachFS` errors.
- `AttachData` and `AttachUpload` hold bytes in the job. `AttachUpload` reads at `Send`/`Queue` (uploads are deleted after the response) and detects the type from content, not the browser.
- SECURITY: the browser names an upload. Give the attachment your own name (`"Contract.pdf"`); pass the upload's `Name` only to keep the visitor's.
- Large upload: store it on a disk workers reach, attach with `AttachDisk`. Keep it until the send and retries finish; clean up with a lifecycle rule or a [scheduled task](scheduling.md).

### Inline images

```go
Inline: map[string]mail.Attachment{"logo": mail.AttachFile("resources/images/logo.png")},
```

View: `<img src="cid:logo" alt="Acme">`.

## Tracing and logging

With trace export on ([observability.md](observability.md)): spans `mail.render` and `mail.send`, with mailable type, mailer, transport, email ID and recipient count. Never addresses, subjects or bodies. Resend/SES use the [HTTP client](http-client.md), so a child span per provider request, and the HTTP client fake intercepts them. Each successful send logs `mail sent` at `debug`.

## Writing a transport

Any type with `Send(ctx context.Context, email *mail.Email) error`. Email arrives rendered and checked. Raw-MIME providers: `email.MIME(ctx)`.

- Return provider errors so callers see them and workers retry.
- 4xx from `EnsureSuccessful` (except 408, 409, 429) fails a queued email at once, no retry.
- Register: `app.Mailer("postmark", mails.Postmark{Token: app.Env().String("POSTMARK_TOKEN", "")})`, then `MAIL_MAILER=postmark`.
- Same name as a built-in (`ses`) replaces it. Packages call `app.Mailer` in their `Register` ([packages.md](packages.md)); the app's mailer of the same name wins.

Custom options: a type with `TransportOption() string` returning its name. Must encode to JSON (queued email holds options as JSON). Read in `Send`:

```go
stream, ok, err := email.Option[MessageStream]()
```

## Testing

`emails := mailtest.New(client)` records email. Renders each, so a broken view fails the test. `Send` counts as sent, `Queue` as queued; no worker needed. Type inferred from the match func's first argument.

| Method | Asserts or returns |
|---|---|
| `AssertSent[T](match...)`, `AssertQueued[T](match...)` | Type `T` sent/queued, matching if given |
| `AssertSentTimes[T](n)`, `AssertQueuedTimes[T](n)` | Exactly `n` |
| `AssertNotSent[T]()` | None sent or queued |
| `AssertNothingSent()` | No email at all |
| `Sent[T]()`, `Queued[T]()` | Each mailable with its email, in order |
| `Emails()`, `QueuedEmails()` | Every email, in order |

- Match func gets `*mail.Email` (`Subject`, `HTML`, `Text`, `Attachments`, `HasTo`, `HasCC`, `HasBCC`).
- For `AssertQueued` it gets `mail.QueuedEmail`, which adds `Connection`, `Queue`, `Delay`. Empty means default.
- Test a mailable alone: `mail.Render(client.Context(), m)` and inspect `email.Text`/`HTML`.

Notifications reuse mail; see [notifications.md](notifications.md).

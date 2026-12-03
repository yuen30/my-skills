# Notifications

One notification describes an event once and builds a message per channel: email, SMS, Slack, and package channels (Discord, etc.). Laravel delivers to every notifiable you pass. Mail uses [mail.md](mail.md); SMS uses [sms.md](sms.md). Configure those channels first. Keep notifications short. For one email with its own layout and attachments (a receipt), send a mailable directly.

## Writing a notification

Package `app/notifications`, one file each. The type holds the data. `Messages` builds the per-channel messages:

```go
type InvoicePaid struct{ Invoice models.Invoice }

func (n InvoicePaid) Messages(user *models.User) (notification.Messages, error) {
	return notification.Messages{
		Mail: mails.InvoicePaidEmail{Name: user.Name, InvoiceID: n.Invoice.ID},
		Channels: []any{
			sms.Text{Body: fmt.Sprintf("Invoice #%d is paid. Thanks!", n.Invoice.ID)},
		},
	}, nil
}
```

- `Mail` holds the email. `Channels` holds every other channel's message.
- The argument type (`*models.User`) decides who can receive it. For teams, write a second type whose `Messages` takes `*models.Team`.
- `Messages` runs once per notifiable, in the sending handler or job, before anything is sent.
- `Messages` gets **no ctx**: no DB queries, no route URLs. Load relations and build URLs (`urls.Route(r, ...)`) before sending, and pass them as fields.
- An error from `Messages` stops the send before any message goes out.

### Channels

| Channel | Message | Notes |
|---|---|---|
| Mail | A mailable or `mail.Message` in `Mail` | Auto-addressed to the notifiable's `MailAddress`; the mailable names no recipient |
| SMS | `sms.Text{Body, From}` in `Channels` | Sent from `SMS_FROM` unless `From` is set |
| Slack | `slack.Message` in `Channels` | Usually in a notification whose `Messages` takes a team. See [slack.md](slack.md) |
| Package | The package's message type in `Channels` | Laravel finds the channel by the message's type |

## Notifiables

A notifiable (`*models.User`, `*models.Team`) has one method per channel it supports:

| Method | Returns |
|---|---|
| `MailAddress() mail.Address` | Email address |
| `SMSNumber() string` | E.164 number |
| `SlackRoute() slack.Route` | Slack route |

- A zero value (empty phone) skips that channel for that notifiable, with no error.
- A missing method for a channel the notification builds **panics** and names the interface (e.g. `sms.Notifiable`).

## Sending

```go
err := notification.Queue(r, notifications.InvoicePaid{Invoice: invoice}, &customer)
err := notification.SendAll(ctx, notifications.WeeklySummary{Report: report}, teams)
```

- `Send` delivers now and waits for each provider. `Queue` uses workers. Prefer `Queue` in handlers.
- Both take any number of notifiables. `QueueAll`/`SendAll` take a slice (`[]models.Team`).
- Commands, jobs and listeners pass their `ctx` instead of `r`.

### Queueing

```go
err := notification.OnQueue("notifications").
	Delay(5*time.Minute).
	Queue(r, notifications.InvoicePaid{Invoice: invoice}, &customer)
```

- Start with `notification.Delay`, `OnQueue` or `OnConnection`, then chain the others before `Queue`. Run a worker (see [queues.md](queues.md)).
- `Queue` builds and renders every message up front. A template error queues nothing.
- One job per notifiable × channel. 3 users × 2 channels = 6 jobs. A failed SMS retries only that SMS, never the email.
- Default queues: mail uses `MAIL_QUEUE_CONNECTION`/`MAIL_QUEUE`; SMS uses `SMS_QUEUE_CONNECTION`/`SMS_QUEUE`; Slack and package channels use the default connection and queue.
- Queued with a transaction's ctx: dispatch waits for commit, and a rollback discards it (see [database.md](database.md)). `Send` does **not** wait, so queue whatever you send inside a transaction.

### On-demand notifications

To reach someone who is not a model (an ops mailbox), use `notification.Routes`, which maps channel name to address:

```go
ops := notification.Routes{
	"mail":  mail.Addr("ops@example.com", "Operations"),
	"slack": slack.Route{Channel: "C0123ABCDEF"},
}
err := notification.Send(ctx, notifications.ImportFinished{Rows: count}, ops)
```

- `"mail"` takes a `mail.Address`, `"sms"` a phone string, `"slack"` a `slack.Route`. Unnamed channels are skipped.
- The notification's `Messages` takes `notification.Routes` as its argument.

## Choosing channels per notifiable

By default, a notifiable gets every channel `Messages` fills. `Messages` receives the notifiable, so leave a channel out for that recipient (opt-in flag, amount threshold):

```go
if user.SMSAlerts && n.Invoice.Total >= 10_000 {
	messages.Channels = append(messages.Channels, sms.Text{Body: "..."})
}
```

## Package channels

Add the package's message to `Channels`. The notifiable implements the package's interface (e.g. `discord.Notifiable` with `DiscordWebhookURL() string`). An empty return skips the channel.

### Writing a channel

```go
var Channel = notification.NewChannel("discord", Notifiable.DiscordWebhookURL, send)

func send(ctx context.Context, webhookURL string, message Message) error {
	_, err := httpclient.JSON(message).EnsureSuccessful().Post(ctx, webhookURL)
	return err
}
```

- `NewChannel(name, routeMethod, send)`. The send function's argument types become the route and message types.
- Queued jobs store route and message as JSON, so both must encode and decode cleanly (strings, structs with `json` tags).
- `send` gets the worker's or sender's ctx, so it can read config and services (API tokens). See [http-client.md](http-client.md).
- A message with `Validate() error` is checked as the notification builds it. Provider limits then fail at the call site and in tests, not on the worker.
- A failed send retries, unless the error has `Permanent() bool` returning true. The error `EnsureSuccessful` returns for a `404` already has it.
- The channel name is recorded in queued jobs. **Never rename it** once in use, or queued jobs break.
- Register: in a package's `Register`, call `app.NotificationChannels(Channel)` (see [packages.md](packages.md)). In the app, use `NotificationChannels: []notification.Channel{discord.Channel}` in options. Boot fails when two channels share a name or a message type.

## Testing

```go
sent := notificationtest.New(client)
client.Post(fmt.Sprintf("/invoices/%d/pay", invoice.ID), nil).AssertRedirectBack()
sent.AssertSentTo(&customer, func(paid notificationtest.Sent[notifications.InvoicePaid]) bool {
	text, ok := paid.Message[sms.Text]()
	return paid.Queued && paid.Mail != nil && ok && strings.Contains(text.Body, "Thanks!")
})
```

- The fake still builds, renders and validates every message. Template errors and over-limit messages fail the test.
- `notificationtest.Sent[T]` (one per notifiable):
  - `Notification`: the original
  - `Queued`: queued rather than sent
  - `Mail`: the rendered email, `nil` if none
  - `Mailable[M]()`: the mailable that built it
  - `Message[M]()`: another channel's message, with `false` if skipped

| Method | Asserts or returns |
|---|---|
| `AssertSent[T](match...)` | Sent or queued at least once, and matches |
| `AssertSentTo[T](notifiable, match...)` | Sent or queued to this notifiable, and matches |
| `AssertNotSentTo[T](notifiable)` | Not sent to this notifiable |
| `AssertSentTimes[T](count)` | Reached exactly `count` notifiables |
| `AssertNotSent[T]()` | Never sent |
| `AssertNothingSent()` | No notifications |
| `Sent[T]()` | Every `Sent` of type `T`, in order |

- Without a match function, name the type: `sent.AssertSentTo[notifications.InvoicePaid](&customer)`.
- The fake matches notifiables by address and routes, so a test's own `customer` matches the user the handler loaded.
- No worker is needed. Notifications queued in a transaction are recorded at commit.
- While the fake is active, notifications skip the mail and SMS fakes. Without it, those fakes record notification messages too.

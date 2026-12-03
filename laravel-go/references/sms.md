# SMS

`sms` sends text messages through Telnyx in production and logs them in development. For one event on several channels (email + text), send a [notification](notifications.md) instead; it uses this config.

## Configuration

| Variable | Sets | Default |
|---|---|---|
| `SMS_SENDER` | Default sender | `log` |
| `SMS_FROM` | Number, short code, or sender ID | None |
| `SMS_QUEUE_CONNECTION`, `SMS_QUEUE` | Where queued messages go | Default queue connection and queue |

`log` sender logs recipients at `info`, text at `debug`. See text locally without global debug: `LOG_LEVEL=info,sms=debug`.

### Telnyx

```ini
SMS_SENDER=telnyx
SMS_FROM=+15555550100
TELNYX_KEY=KEY0123
```

- Set `SMS_FROM`, `TELNYX_MESSAGING_PROFILE_ID`, or both. Profile only: Telnyx picks from its number pool.
- `Send` returns once Telnyx accepts. Carrier refusals (US 10DLC unregistered numbers) show only in the Telnyx portal status, not as a `Send` error.

### More senders

In `configure` ([configuration.md](configuration.md)):

```go
cfg.SMS.Senders = map[string]config.Telnyx{
	"alerts": {Key: env.String("TELNYX_ALERTS_KEY", ""), MessagingProfileID: "...", From: "+15555550150"},
}
```

Use: `sms.Use("alerts").To("+15555550123").Send(ctx, "The deploy finished.")`. Works with `Queue` too.

From-number precedence: message `From` > sender's `From` > `SMS_FROM`.

## Sending

```go
if customer.Phone != "" {
	if err := sms.To(customer.Phone).Send(r, fmt.Sprintf("Order #%d has shipped.", order.ID)); err != nil {
		return web.Fail(err)
	}
}
```

- `Send` waits for the provider. Jobs, commands, listeners pass their `ctx`.
- Other number: `sms.To(n).From("+15555550199").Send(r, text)`.
- Recipient and text are validated before the call: invalid number or empty text errors at once.
- No truncation. Telnyx splits into segments and bills each: 160 chars GSM, 70 with emoji or non-GSM. Keep codes and alerts short.

### Phone numbers

- E.164 only: leading `+` and country code (`+15555550123`).
- `sms.To` strips spaces, dashes, dots, parentheses, so `+1 (555) 555-0123` is valid.
- National numbers (`555-0123`) fail: ambiguous across countries. Store E.164 when you collect numbers.

```go
phone, err := sms.Normalize(form.Phone)
if err != nil {
	return web.Invalid("phone", "Enter your phone number with its country code, such as +1 555 555 0123.")
}
```

### Queueing

```go
sms.To("+15555550123").Delay(5*time.Minute).OnQueue("sms").Queue(r, "Your order shipped.")
```

Also `OnConnection`. Needs a worker ([queues.md](queues.md)).

- Job holds the message encrypted with the app key, so sign-in codes are safe to queue.
- Waits for the current tx to commit; rollback discards.
- Retries send Telnyx the same idempotency key: no double text.

## Testing

`texts := smstest.New(client)` records messages and validates each like a real send, so an invalid number still fails. `Send` counts as sent, `Queue` as queued.

| Method | Asserts or returns |
|---|---|
| `AssertSent(match)`, `AssertQueued(match)` | A sent/queued message matches |
| `AssertSentTimes(n)`, `AssertQueuedTimes(n)` | Exactly `n` |
| `AssertNothingSent()` | None sent or queued |
| `Sent()`, `Queued()` | Each message, in order |

- `AssertSent` match gets `sms.Message` (`To`, `From`, `Text`).
- `AssertQueued` gets `sms.QueuedMessage`, adding `Sender`, `Connection`, `Queue`, `Delay`.

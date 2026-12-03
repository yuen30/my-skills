# Slack

Send [notifications](notifications.md) to Slack as Block Kit messages: sections, fields, images, and interactive buttons that run your code when clicked (e.g. refund from a payment alert). A notification adds a `slack.Message` to `Channels`, and the notifiable's `SlackRoute` says where it goes.

## Slack app setup

The Slack app is the bot that posts. To post to your own workspace:

1. In api.slack.com/apps, choose **Create New App**, then **From scratch**, and pick the workspace.
2. In **OAuth & Permissions**, under **Bot Token Scopes**, add `chat:write`.
3. **Install to Workspace**, then copy the **Bot User OAuth Token** (`xoxb-…`) into `SLACK_BOT_TOKEN`.
4. Invite the app to each channel: `/invite @YourApp`.

- `chat:write.public` posts to any public channel without an invite. Private channels always need the invite.
- Buttons or menus with actions also need `SLACK_SIGNING_SECRET` (see [Interactions](#interactions)).
- Apps that post only to customers' workspaces store a token per workspace and leave `SLACK_BOT_TOKEN` unset.

## Routing

```go
func (t Team) SlackRoute() slack.Route {
	return slack.Route{Channel: t.SlackChannelID}
}
```

| `slack.Route` field | Means |
|---|---|
| `Channel` | Channel ID (`C0123ABCDEF`) or name (`#ops`). Prefer IDs, which survive renames. A user ID (`U…`) DMs that user; this needs **Messages Tab** on under **App Home**. |
| `Webhook` | Incoming webhook URL. No bot token is needed, so customers can paste their own. The webhook is fixed to one channel and cannot change name or icon. |
| `Token` | Bot token for this route (a customer workspace), in place of `SLACK_BOT_TOKEN` |

A route with no channel and no webhook skips Slack for that notifiable.

## Posting to customers' workspaces (OAuth)

Each customer adds your app through Slack OAuth, which gives a bot token for their workspace.

- **Distribute:**
  - Add a redirect URL, which must be HTTPS (e.g. `https://example.com/slack/callback`).
  - Add scopes (`chat:write`, `incoming-webhook`). With `incoming-webhook`, the customer picks a channel on consent.
  - Activate public distribution in **Manage Distribution**.
  - Set `SLACK_CLIENT_ID` and `SLACK_CLIENT_SECRET`. Laravel reads them for you.
- **Model:** store `slack_channel_id` and a nullable `text` column `slack_bot_token` as `SlackBotToken *crypt.Encrypted[string]` with `json:"-"`. Anyone who holds the token can post as your app, so encrypt it (see [encryption.md](encryption.md)).

```go
func Connect(r *web.Request) *web.Response {
	state := rand.Text()
	r.Session().Put("slack.state", state)
	return web.Redirect(slack.AuthorizeURL(r, state, "chat:write", "incoming-webhook"))
}

func Callback(r *web.Request) *web.Response {
	var params struct {
		State string `json:"state"`
		Code  string `json:"code"`
	}
	if err := r.QueryInto(&params); err != nil {
		return web.Fail(err)
	}
	state, _ := r.Session().Pull[string]("slack.state")
	if state == "" || state != params.State {
		return web.Abort(http.StatusForbidden)
	}
	if params.Code == "" { // customer cancelled: Slack sent `error`
		return web.Abort(http.StatusBadRequest)
	}
	installation, err := slack.Install(r, params.Code)
	// ... model.Update(team, {"slack_channel_id": installation.Webhook.ChannelID, "slack_bot_token": installation.BotToken})
}
```

> **SECURITY:** keep the random `state` in the session (see [state.md](state.md)), and compare it on the callback with `Pull`. Without this check, another site can connect its own workspace to your customer's team.

- Put both routes in `routes/web.go` behind `auth.Authenticate{}` so the session runs (see [authentication.md](authentication.md), [routing.md](routing.md)). Link an **Add to Slack** button to `/slack/connect`.
- In the route, return `slack.Route{}` when there is no token or no channel. Otherwise return `slack.Route{Channel: t.SlackChannelID, Token: t.SlackBotToken.Value}`.
- To use a channel picked later, store its ID and have the team `/invite` the app (or grant `chat:write.public`).

## Writing messages

`slack.Message{Text: ...}` is the fallback text. Slack shows it in desktop and mobile notifications and gives it to screen readers in place of the blocks, so keep it in step with the blocks.

### Text and escaping

Slack reads `&`, `<` and `>` as markup: `<!channel>` pings a whole channel, and `<url|label>` is a link. Message text, section text and fields are `slack.Markdown`, which is **sent as-is** (`*bold*`, `_italic_`, `` `code` ``). Go won't put a plain `string` variable in a `slack.Markdown` field.

| Function | Returns |
|---|---|
| `slack.Markdownf("*%s* paid", name)` | Like `fmt.Sprintf`; escapes each arg unless it is already `slack.Markdown` |
| `slack.Escape(text)` | Text with `&`, `<`, `>` escaped |
| `slack.Mention(userID)` | `<@U…>` mention |
| `slack.Link(url, label)` | Link with an escaped label |
| `slack.Date(t)` | A time each reader sees in their own time zone |

> **SECURITY:** build markdown from user data (customer names) with `Markdownf` or `Escape`. Convert only constants: `slack.Markdown("<!here> The deploy failed.")`. Never convert user-written text to `slack.Markdown`, because a name like `<!channel>` would ping everyone.

### Blocks

List blocks in `Blocks`, top to bottom:

| Block | Adds |
|---|---|
| `slack.Header` | Large bold plain text |
| `slack.Section` | Markdown `Text`, up to 10 `Fields` (`{Label, Value}`), one `Accessory` (button, menu or image) |
| `slack.Divider` | A line |
| `slack.Image` | `{URL, AltText}` |
| `slack.Actions` | Buttons and menus side by side (`Elements`) |
| `slack.Context` | Small text and images (`[]slack.ContextElement`) |
| `slack.JSONBlock` | Raw Block Kit JSON for unsupported blocks (e.g. `rich_text`) |

- `slack.Button` with `URL` opens a link. With `Action`, it runs an [action](#actions).
- `Style: slack.Primary` is green and `slack.Danger` is red. `Confirm: &slack.Confirm{Text: "Refund $1,200?"}` asks before the action runs.
- `message.BuilderURL()` opens Block Kit Builder preloaded with your blocks.

### Message options

| Field | Effect |
|---|---|
| `Thread` | Reply inside that message's thread (timestamp) |
| `ReplyBroadcast` | Also show the thread reply in the channel |
| `HideLinkPreviews`, `HideMediaPreviews` | Turn off automatic previews |
| `Username`, `IconEmoji`, `IconURL` | Custom sender. Needs `chat:write.customize`; webhooks ignore these |

### Limits

Laravel checks Block Kit limits as the notification builds, before sending. Examples: 50 blocks per message, 3,000 characters of section text, 75 characters per button label. A message over a limit fails in tests too. Other refusals return Slack's error, such as `channel_not_found` or `not_in_channel`.

## Interactions

Interactions are needed only for buttons with `Action` and for menus. URL buttons and one-way messages need none of this.

1. In `routes/api.go`, which skips CSRF: `route.Handle("POST /slack/interactions", slack.Interactions{})`.
2. In the app's **Interactivity & Shortcuts**, turn on Interactivity and set the Request URL (e.g. `https://example.com/api/slack/interactions`). Turn **Socket Mode** off, because only HTTP is supported.
3. Copy the **Signing Secret** into `SLACK_SIGNING_SECRET`. Laravel verifies each request's signature.

Slack needs a reply within 3s, so `slack.Interactions` queues each action and responds at once. Run a worker (see [queues.md](queues.md)), or use `QUEUE_CONNECTION=sync` in dev.

### Actions

```go
type Refund struct {
	InvoiceID int64 `json:"invoice_id"`
}

func (a Refund) Handle(ctx context.Context, interaction *slack.Interaction) error {
	user, err := model.Query[models.User]().Where("slack_id", "=", interaction.UserID).First(ctx)
	// no linked user, or !user.IsAdmin: return interaction.Reply(ctx, slack.Message{Text: "Only admins can refund invoices."})
	// ... do the refund, then interaction.Update(ctx, slack.Message{Text: ...})
}
```

- Register in options: `SlackActions: []slack.Action{actions.Refund{}}`. A click on an unlisted action type does nothing.
- Use it in a button: `slack.Button{Label: "Refund", Action: actions.Refund{InvoiceID: 42}, Style: slack.Danger, Confirm: ...}`.
- The message stores the action's fields as JSON. Keep them to IDs and load the rest in `Handle`.
- > **SECURITY:** Slack signs the request, so nobody can tamper with the fields. But anyone who sees the message can click. Always authorize inside `Handle`: map `interaction.UserID` to your user and check their permission.
- `Handle`'s error fails the job like any job. A `JobOptions() queue.Options` method sets the queue and tries.
- The default action name is the package path plus the type (`app/actions.Refund`). Renaming or moving the type breaks already-sent buttons, so add `ActionName() string` that returns the old name.
- To fill `slack_id`, look it up with Slack's `users.lookupByEmail` (needs the `users:read.email` scope), or store it at OAuth connect.

### Menus

Put menus in an `Actions` block or a section's `Accessory`.

| Element | Notes |
|---|---|
| `slack.Select{Placeholder, Options}` | Dropdown of up to 100 `slack.Option{Label, Action}`, all with the same action type |
| `slack.Overflow{Options}` | Compact "⋯" menu with up to 5 options. Good as an accessory |
| `slack.UsersSelect{Placeholder, Action}` | Pick a workspace user. Read `interaction.SelectedUser` |
| `slack.ConversationsSelect{Placeholder, Action}` | Pick a channel. Read `interaction.SelectedConversation` |

### Replying

These go through Slack's response URL, so no bot token is needed:

- `interaction.Reply(ctx, msg)`: only the clicker sees it.
- `interaction.Update(ctx, msg)`: replaces the message that holds the button.
- `interaction.Delete(ctx)`: removes that message.

Slack allows up to 5 responses per click within 30 minutes. After that, send a notification.

## Testing

- Use the notification fake (see [notifications.md](notifications.md#testing)), then read `deployed.Message[slack.Message]()`. Over-limit messages fail the test.
- To check the exact JSON Slack receives, fake the HTTP client (see [http-client.md](http-client.md)) and read the request to `slack.com/api/chat.postMessage`.
- To test actions, call `Handle` with your own `&slack.Interaction{UserID, ChannelID}` and `client.Context()`. `slacktest.New(client)` records responses:

```go
posts := slacktest.New(client)
// ... actions.Refund{InvoiceID: 42}.Handle(client.Context(), interaction)
posts.AssertSent(func(post slack.Post) bool {
	return post.Response == slack.Replied && post.Message.Text == "Only admins can refund invoices."
})
```

`post.Response` is `slack.Replied`, `slack.Updated` or `slack.Deleted`.

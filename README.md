# Quota Desk

Read-only subscription quota for **Hermes Desktop** — a status-bar chip and a page
showing how much of each paid plan is left, when it resets, where the number came
from, and why a provider couldn't be read.

| Provider | Source | What you get |
|---|---|---|
| **Claude** | The active profile's Claude DirectSDK usage hook | Session, weekly, and model-scoped windows when reported by Claude Code |
| **Kimi** (coding plan) | Hermes secret scope (`kimi-coding`) | Weekly and 5-hour session windows |
| **MiniMax** (coding plan) | Hermes secret scope (`minimax` / `MINIMAX_API_KEY`) | Weekly and 5-hour session windows |
| **Nous Portal** | Nous account API | Plan, subscription credits, top-up, rollover, renewal |
| **OpenAI Codex** | Hermes credential pool | Weekly window and banked rate-limit resets |

The status-bar chip is state-aware: it turns yellow when any provider crosses
85% used, red at 100%, and surfaces banked Codex resets and an upcoming Nous
renewal right in the chip. Each window can also show a burn-rate projection
("at this pace, runs out in 3d") once the plugin has gathered a few hours of
its own history samples.

## Read-only by construction

- Claude uses the `claude-subscription-directsdk-experimental` provider's native
  usage check, without an inference turn. It honors the provider's Claude Code
  login selection, including an isolated config directory. Quota Desk never reads
  or copies Claude credentials; any normal renewal belongs to Claude Code.
- If that hook is unavailable, the card shows why and, if available, its last
  DirectSDK snapshot with its original timestamp. It never falls back to the
  legacy Claude login.
- Kimi resolves through Hermes's own Bitwarden-backed secret scope rather than a
  copy of the key.
- Every row carries its **credential source** and the **age of the snapshot**.
- A provider that fails returns a row with an explicit reason instead of
  disappearing.

## Install

**One installable folder — the agent half and the desktop half ship together.**

```text
quota-desk/
├── plugin.yaml            # agent half: metadata
├── __init__.py            # standard loader surface (registers no tools/hooks)
├── dashboard/
│   ├── manifest.json      # { "name": "quota-desk", "api": "plugin_api.py" }
│   └── plugin_api.py      # backend routes → /api/plugins/quota-desk/
└── desktop/
    └── plugin.js          # desktop half: chip, sidebar row, page
```

**On the machine running the gateway** (the agent half, which serves the data):

```bash
hermes plugins install dyreckt/quota-desk
hermes plugins enable quota-desk
```

**On the machine running the Desktop app** (the desktop half, which draws the UI):

- If the app and gateway are the same machine, the Electron shell copies
  `desktop/plugin.js` into `$HERMES_HOME/desktop-plugins/quota-desk/` on the next
  **Rescan**. Toggle it on in **Capabilities → Plugins**.
- If the app is a **remote client** of the gateway, the gateway's `plugins/`
  folder is not reachable as a filesystem. Install from the app side instead:
  **Capabilities → Plugins → Install from Git**, paste this repo, tick the
  **Desktop** target, then flip the toggle. Without this the Plugins page shows
  the desktop half as *unavailable (remote backend)*.

The gateway must be restarted after install so the backend route is mounted.

## Notes and limitations

- **Claude percentages are the account's, not a person's.** On a shared plan,
  the bar moves for every user of the selected login. The card does not fetch
  or display the account email.
- Nous Portal: the subscription gauge can read 100% while top-up and rollover
  credits remain usable — the dollar figures in the card are the honest signal.

## Requirements

Hermes with the native Desktop app and the web dashboard plugin routes
(`/api/plugins/<id>/`). The Claude card requires the DirectSDK provider and its
native usage hook. Verify the package with `hermes plugins validate`.

## License

MIT — see [LICENSE](LICENSE).

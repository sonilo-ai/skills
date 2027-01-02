---
name: account
description: Check the Sonilo account's available services, rate limits, and usage/billing history. Use before calling a paid Sonilo tool to confirm it's available, or when the user asks about their Sonilo usage, limits, or billing.
license: MIT
compatibility: "Requires Sonilo through either transport — the MCP server connected, or the `sonilo` CLI installed and signed in — plus credentials: a `sonilo login` sign-in, the hosted OAuth plugin, or SONILO_API_KEY. See the setup-api-key skill."
allowed-tools: Bash, Read, Write, mcp__sonilo__*
---

# Sonilo Account

Two free, read-only tools for checking what a Sonilo account can do and how much it's used. Neither makes a charge.

> **Setup:** See the [setup-api-key](../setup-api-key) skill.

## Transport: MCP or CLI

Pick one at the start of the session and stay on it. Do not mix the two inside
a single job, and do not announce the choice.

1. **Sonilo MCP tools visible in this session** (`get_account_services` and friends) — use them. This is the preferred path: it needs no shell, and it is the only one that survives a very long generation. If a call fails to authenticate — rather than failing on its inputs — this transport is not usable in this session: go to 2 instead of retrying it.
2. **No usable Sonilo MCP tools, but `sonilo account` exits 0** — use the CLI commands below. Same API, same account, same credential file. Probe with `sonilo account`, not `sonilo whoami`: whoami exits 0 even when signed out, so it cannot tell the two states apart.
3. **Neither** — stop and run the [setup-api-key](../setup-api-key) skill. Do not call `api.sonilo.com` with curl to work around it; both transports handle uploads, polling and retries that a bare request does not.

## Quick Start

### MCP tool call (recommended)

```
get_account_services()
```

```
get_usage(days=7)
```

### Python (`pip install sonilo`)

```python
from sonilo import Sonilo

client = Sonilo()  # reads SONILO_API_KEY

services = client.account.services()
usage = client.account.usage(days=7)
```

### JavaScript / TypeScript (`npm install sonilo`)

```ts
import { SoniloClient } from "sonilo";

const client = new SoniloClient(); // reads SONILO_API_KEY

const services = await client.account.services();
const usage = await client.account.usage({ days: 7 });
```

### CLI (`npm install -g sonilo-cli` or `pip install sonilo-cli`)

```bash
sonilo account
sonilo usage --days 7
```

`sonilo account` prints the account JSON to stdout, so `sonilo account | jq` works. Older CLI versions also print a `Free trial: text-to-music 0/0 left, ...` line to stderr; ignore it, calls are paid from the balance.

### cURL (raw REST API, no MCP host)

```bash
curl "https://api.sonilo.com/v1/account/services" -H "Authorization: Bearer $SONILO_API_KEY"
curl "https://api.sonilo.com/v1/account/usage?days=7" -H "Authorization: Bearer $SONILO_API_KEY"
```

## Tools

| Tool | Description |
|------|-------------|
| `get_account_services()` | Available services, rate/concurrency limits, discount factor, and max video upload size. Does not list the video, image and language models: for those, the hosted server has `list_models`. |
| `get_usage(days=30)` | Usage summary and per-day breakdown. `days` is 1–365. |

## `get_account_services` Response Shape

```json
{
  "available_services": [...],
  "rpm_limit": 60,
  "concurrency_limit": 4,
  "discount_factor": 1.0,
  "max_upload_size_mb": 300,
  "trial": {
    "text_to_music": {"granted": 0, "used": 0, "remaining": 0},
    "video_to_music": {"granted": 0, "used": 0, "remaining": 0}
  }
}
```

- `trial` counts free calls per service. They are not offered at the moment, so `remaining` is normally `0`. **That does not mean a call will fail** — it is paid from the account's balance.
- The `trial` key is **absent entirely** for some accounts — treat that as "bills normally," not as an error.
- New accounts get $1 in free credit for signing up, no card needed. Until money is added it covers music and sound effects, including audio ducking, and some image and language models, but not `generate_video`, `dubbing`, `proofread` or `analyze_video`. See [Balance and free credit](https://platform.sonilo.com/usage-and-entitlements).

## Workflow Tips

- **Check before you generate.** If you're unsure a paid tool is available on the account, call `get_account_services()` and look for it in `available_services`. Do not refuse a call because `trial[service].remaining` is `0`.
- **A `402` needs money, not a retry.** `insufficient_balance` means the balance is too low. `free_credit_model` means the account is still on its $1 free credit, which does not cover `generate_video`, `dubbing`, `proofread`, `analyze_video` or some image and language models; nothing was charged. Tell the user which one it is and that adding money at https://platform.sonilo.com/dashboard/billing fixes it.
- **`trial_exhausted`** (`402`) means free calls were on for that service and are used up. It is not returned while free calls are off.
- **Usage reconciliation:** if a generation timed out or failed, use `get_usage` to confirm whether the backend actually completed (and charged) it, rather than assuming nothing happened.
- Rate-limited (`429`)? `get_account_services()` reports `rpm_limit` and `concurrency_limit` so you can tell the user what ceiling they hit.

## Error Handling

Both tools are simple authenticated GETs — expect `401` for an invalid/rotated key. `get_usage` also validates `days` client-side (1–365) before making the request.

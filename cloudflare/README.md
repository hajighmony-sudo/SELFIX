# SELFIX Cloudflare control plane

This is an optional Cloudflare integration. The Telegram Telethon client remains a separate long-running Python process; Cloudflare Workers cannot host that persistent client.

## Resources

- Worker: `selfix-cloud-api`
- D1 database: `selfix-cloud-db` (EU jurisdiction)
- Worker binding: `DB`
- Public health endpoint: `/health`
- Authenticated endpoints: `POST /v1/heartbeat`, `GET /v1/status`

The Worker stores only the SELFIX version, process state and last heartbeat time. It does not receive Telegram session strings, API hashes, bot tokens, owner IDs, messages or profile data.

## Configure the Worker secret

In Cloudflare Dashboard, open **Workers & Pages → selfix-cloud-api → Settings → Variables and Secrets**. Add a secret named `SELFIX_API_TOKEN`.

Generate a strong value locally (do not commit it):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Use the same generated value as the Worker secret and as `CLOUDFLARE_API_TOKEN` in your local SELFIX `.env` file. Never publish it or commit it to Git.

## Configure SELFIX

Add these entries to the local `.env` file:

```dotenv
CLOUDFLARE_API_URL=https://selfix-cloud-api.b8z9mxe0ui2s.workers.dev
CLOUDFLARE_API_TOKEN=your_generated_token
CLOUDFLARE_SYNC_INTERVAL_SECONDS=60
```

Restart SELFIX. When both URL and token are configured, it sends a small heartbeat every 60 seconds. If the Cloudflare service is unavailable, the local selfbot continues running.

## Verify

- Open `https://selfix-cloud-api.b8z9mxe0ui2s.workers.dev/health`; expect JSON with `status: ok`.
- After SELFIX is running with the token configured, `GET /v1/status` with the same Bearer token should report `connected: true`.

## Free-tier note

The deployment uses Workers and D1 only. Keep the Cloudflare account on the Free plan. Current published limits include 100,000 Worker requests/day and D1 daily row limits; when limits are reached, requests/queries may fail until reset. Do not enable paid features or upgrade for this integration.

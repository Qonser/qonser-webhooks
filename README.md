# Qonser Webhooks & REST API v1

Official documentation and zero-dependency starter examples for integrating [Qonser](https://www.qonser.com/) with external CRMs, spreadsheets, Make, n8n, Albato, ApiX-Drive, or custom backends.

Qonser provides two integration primitives on every plan (including the free trial):

1. **Webhooks**: Qonser sends ordered HTTPS `POST` JSON events to your endpoint whenever a deal card changes or an important conversation event occurs.
2. **REST API v1**: Your backend can list, search, create, and update deal cards in Qonser's built-in Deals mini-CRM.

> **Privacy note:** Webhooks never include raw client message text, AI drafts, or private dialog notes. Chats marked as personal or excluded from Qonser never emit conversation events. The REST API never sends messages to clients.

---

## Quick Setup in Qonser

Open your Qonser panel (`Settings -> Integrations -> API & Webhook`, or click `API и вебхук` on the Deals screen):

- **API Key**: Generate a `qk_...` bearer token (shown once). You can rotate or revoke it at any time.
- **Webhook**: Enter your public `https://` endpoint URL. Qonser sends a `ping` test event and activates delivery once your server responds with any `2xx` status code. Copy the signing secret (shown once) to verify incoming requests.

---

## Webhook Events

Qonser sends one `POST` request per event in order (`Content-Type: application/json`).

| Event `type` | Trigger |
|---|---|
| `card.created` | A deal card was created (by AI, owner, team member, import, or API) |
| `card.changed` | One or more card fields changed (includes a `changes` diff array) |
| `card.merged` | Two cards for the same client were merged |
| `client.new` | A new client started a private chat |
| `chat.needs_owner` | AI handed the chat to a human (`reason`: `handoff`, `missing_fact`, `bot_question`, `ai_invalid`) |
| `card.closing_hint` | AI detected a likely purchase or refusal (`hint`: `won` or `lost`) |
| `client.opt_out` | Client asked not to be contacted again |
| `ping` | Connectivity check sent when connecting a webhook URL |

### Request Headers

- `X-Console-Event`: Event type (e.g. `card.changed`)
- `X-Console-Delivery`: Unique event ID (use this for idempotency; retries keep the same ID)
- `X-Console-Timestamp`: Unix timestamp in seconds
- `X-Console-Signature`: `sha256=<hex>` HMAC-SHA256 signature
- `User-Agent`: `Console-Webhook/1`

### Example Payload (`card.changed`)

```json
{
  "id": "12:c4821",
  "type": "card.changed",
  "occurred_at": "2026-12-02T10:14:03.512Z",
  "card": {
    "id": 315,
    "name": "Anna",
    "phone": "+79161234567",
    "telegram": "@anna_k",
    "stage": { "key": "payment", "name": "Awaiting payment", "kind": "open" },
    "request": "Birthday cake",
    "order": "2 kg cherry cake",
    "amount": 3500,
    "currency": "RUB",
    "next_step": "Send payment details",
    "next_step_date": "2026-12-03",
    "manager": "Irina",
    "note": null,
    "source": "ai",
    "created_at": "2026-12-01T16:02:11Z",
    "updated_at": "2026-12-02T10:14:03Z",
    "chats": [
      { "id": 4410, "channel": "telegram", "url": "https://shop.qonser.com/ui/inbox?conversation=4410" }
    ]
  },
  "changes": [
    { "field": "stage", "old": "work", "new": "payment", "actor": "owner", "undo": false },
    { "field": "amount", "old": null, "new": 3500, "actor": "owner", "undo": false }
  ]
}
```

### Delivery & Retries

- Respond with any `2xx` HTTP status within 10 seconds (redirects are treated as failures).
- Failed deliveries retry with exponential backoff (1, 2, 4, ... up to 30 minutes) while preserving event order.
- Deduplicate using `X-Console-Delivery` (or payload `id`).
- To avoid echo loops when writing back via REST API, ignore changes where `actor === "api"`.

### Verifying `X-Console-Signature`

Compute HMAC-SHA256 over `<X-Console-Timestamp>.<raw_request_body>` using your webhook signing secret, hex-encode in lowercase, prefix with `sha256=`, and compare using a constant-time comparison function. Reject timestamps older than 5 minutes to prevent replay attacks.

Ready-to-run receivers using only standard libraries:
- Python 3: [`examples/python_webhook_receiver.py`](examples/python_webhook_receiver.py)
- Node.js 18+: [`examples/node_webhook_receiver.mjs`](examples/node_webhook_receiver.mjs)

---

## REST API v1

Base URL: `https://<your-workspace>.qonser.com/api/v1`  
Authentication: `Authorization: Bearer qk_...`  
Rate limit: 120 requests/minute (`429` with `Retry-After` when exceeded)

| Method & Path | Description |
|---|---|
| `GET /api/v1/stages` | List pipeline stages (`key`, `name`, `kind`, `order`) |
| `GET /api/v1/cards?updated_since=...&after_id=...&limit=50` | Incremental sync of updated cards, oldest first |
| `GET /api/v1/cards?phone=...` or `?telegram=...` | Look up a card by phone number or Telegram handle |
| `GET /api/v1/cards/{id}` | Fetch a single card by ID |
| `POST /api/v1/cards` | Create a card, or upsert by matching phone/Telegram (`201` or `200`) |
| `PATCH /api/v1/cards/{id}` | Update card fields (`null` clears optional fields) |

### Example Request (`curl`)

```bash
curl -s https://shop.qonser.com/api/v1/cards \
  -H "Authorization: Bearer $QONSER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Anna",
    "phone": "+7 916 123-45-67",
    "stage": "payment",
    "order": "2 kg cherry cake",
    "amount": 3500
  }'
```

Writable fields: `name` (max 120 chars), `phone`, `telegram`, `stage` (key or name), `request` (max 500), `order` (max 500), `amount` (integer in workspace currency; `0` clears), `next_step` (max 200), `next_step_date` (`YYYY-MM-DD`), `note` (max 2,000).

Error format: `{"error": "<code>", "message": "<text>"}` with HTTP status `400` (`invalid`), `401` (`unauthorized`), `404` (`not_found` or `merged`), `409` (`conflict`), `429` (`rate_limited`), or `503` (`unavailable`).

---

## Links

- Qonser website: [https://www.qonser.com/](https://www.qonser.com/)
- Support bot: [@qonserconsole_bot](https://t.me/qonserconsole_bot)
- License: [MIT](LICENSE)

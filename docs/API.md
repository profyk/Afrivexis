# API

Base address: `/api/v1`. The full list is in [reference/API_ENDPOINTS.md](reference/API_ENDPOINTS.md). In development, `/api/docs` shows every field. That page is off on live systems.

## Rules

| Topic | Rule |
|---|---|
| Sign-in | `Authorization: Bearer` with the Supabase access token |
| Lists | `page` and `size`. The answer has `items`, `total`, `page` and `size`. `more: true` means there are more than `total` |
| The news feed | `/feed` has no pages or total. Send `next` back as `cursor` for older posts. It keeps its place even when new posts arrive. `view=for_you` answers `order`: `personal`, or `newest` when the feed worker is off or the person switched personalising off |
| Times | ISO 8601 with a time zone |
| Money | Decimal text with a currency code. Plan prices are whole cents |
| Errors | `{"error": {"code", "message", "fields", "request_id"}}`. The message is written for people |
| Repeats | Send `Idempotency-Key` where the reference lists it, and a repeat gives the first answer |

Codes that a client should handle: `sign_in_required`, `finish_sign_up`, `email_not_confirmed`, `confirm_sign_in`, `two_step_required`, `plan_limit` (402), `too_many_requests` (429), `not_available` (the feature is off).

## Partner API

Base address: `/api/partner/v1`. Send the key as `X-Api-Key`. An organisation makes keys under **API and webhooks**. The key is shown once, and we store only its fingerprint. The limit is 120 requests a minute.

| Address | Permission |
|---|---|
| `GET /opportunities` | `opportunities:read`. Show the credit line that comes with the answer |
| `GET /companies` | `companies:read` |
| `POST /notices` | `notices:write`, confirmed official bodies only, free |
| `POST /notices/cancel` | `notices:write` |

## Webhooks

Events: `opportunity.published`, `opportunity.changed`, `rfq.invited`, `quotation.received`.

Each request carries `Afrivexis-Signature: t=<time>,v1=<signature>`. To check it:

1. Join the time, a full stop and the raw body.
2. Make an HMAC-SHA256 with your webhook secret.
3. Compare with `v1` in constant time, and refuse times older than five minutes.

Answer with a 2xx code within ten seconds. A failed delivery is tried again five more times, with longer waits. After 50 failures in a row, the webhook is turned off. Use the `id` to ignore repeats.

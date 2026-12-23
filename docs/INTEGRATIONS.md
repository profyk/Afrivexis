# Integrations

The admin panel shows under **System health** which services are connected. A missing one switches its feature off or leaves a clear message. It never pretends to work.

| Service | Used for | Without it | Settings |
|---|---|---|---|
| Supabase | Sign-in, database, files | Nothing works | `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `DATABASE_URL` |
| Resend | Email | Emails wait in the queue | `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`, `EMAIL_FROM` |
| WhatsApp (Meta Cloud API) | Alerts for people who ask | The switch can't go on | Six `WHATSAPP_` settings |
| Claude (Anthropic) | Written answers with sources | The assistant lists matching sources | `ANTHROPIC_API_KEY` |
| Mux (**not used, switched off**) | Videos that merchants upload | Merchants add YouTube and Vimeo links | `MUX_TOKEN_ID`, `MUX_TOKEN_SECRET`, `MUX_WEBHOOK_SECRET` |
| ClamAV | Virus scan | File upload stays off | `CLAMAV_HOST` |
| National Treasury eTenders | Tender import | Staff add notices by hand | Switched on under Sources |
| World Bank | Country figures | The page says there are no figures yet | None |
| Redis | Shared limits | One API copy only | `REDIS_URL` |
| Sentry | Error reports | Errors only in Railway's log | `SENTRY_DSN` |
| Expo | Building the app | No app builds | `EXPO_TOKEN` in GitHub |
| Payment provider | Paid plans | Nothing is on sale | Not chosen, not built |

## Notes

**Resend.** Confirm your domain first (SPF, DKIM and DMARC). Add the webhook `https://<api>/webhooks/resend`, so addresses that bounce or complain are not written to again. In Supabase, set Resend as the SMTP service for sign-in emails. All emails share one Afrivexis design. Staff change the wording, sender name and footer under **Email design** in the admin panel. The sign-in emails live in `supabase/templates`, see [Deployment](DEPLOYMENT.md).

**WhatsApp.** Point Meta at `https://<api>/webhooks/whatsapp`. A person links their number by sending a code, and can stop by replying STOP. Alerts use an approved template. Meta charges for utility messages sent outside the 24-hour window after a person writes ([pricing](https://developers.facebook.com/docs/whatsapp/pricing)), so the admin panel has a daily limit per person and a monthly total. Test the template with Meta's test number first: its exact format has not been tried against a real account.

**Mux.** Switched off by choice: merchants paste YouTube or Vimeo links. The code stays for later, and nothing in the portal or the plans mentions uploads until the three settings are filled in. Never tried with a real account yet, only with stand-ins. To switch it on:

1. Open a free account at mux.com. No bank card is needed. On 23 December 2026 the free plan stored 10 videos and played 100,000 minutes a month. After that: about $0.003 a month to store a minute and $0.001 to play one. Check the prices again first.
2. Under Settings, Access Tokens, make a token with "Mux Video" read and write. Its two parts are `MUX_TOKEN_ID` and `MUX_TOKEN_SECRET`.
3. Under Settings, Webhooks, add `https://<api>/webhooks/mux`. Its signing secret is `MUX_WEBHOOK_SECRET`.
4. Put the three on the API and the worker, then upload one short video.

The browser sends the file straight to Mux, in parts, so a weak connection repeats one part and not the whole file. Limits: `MUX_MAX_VIDEOS` for everybody together (10), `MUX_MAX_MINUTES` for one video (20). How many one merchant may upload follows from the plan, and staff change it under Plans and prices. Without a paid plan it is none. Mux writes captions by itself when it knows the language. It covers English and Portuguese but no African languages yet. When a video is deleted here, the worker deletes it at Mux too. Use a separate Mux environment for staging and for production.

**Claude.** The assistant uses `claude-opus-5-6`, which needs 30 days of data retention at Anthropic. Mention that in the privacy notice. If a request is declined for safety reasons, Anthropic's service can pass it to another Claude model. Each person has a daily limit from their plan.

**eTenders.** Run against the live service on 22 December 2026, into a test database: 2,022 notices saved and 52 of them held for a person because they are cancellations, bidder lists or award news. A second run over a week found all 381 unchanged.

What the real service does, and how the import copes:

- One notice it can't write makes its whole page fail with an empty 500. The import splits the page until only that notice is left out, and counts it as failed.
- Closing times carry a UTC mark but look like South African times, so they are read as such. Compare 50 with the originals before launch.
- Many buyers publish bidder lists, award news and validity extensions as new tenders. These wait in the review queue.
- Values, eligibility and how to apply are empty in the feed. They are in the documents.

**World Bank.** Run live on the same day: 760 figures for 6 countries. The first request for a figure can take over 30 seconds, so it waits 90 and tries again.

# Integrations

The admin panel shows under **System health** which services are connected. A missing one switches its feature off or leaves a clear message. It never pretends to work.

| Service | Used for | Without it | Settings |
|---|---|---|---|
| Supabase | Sign-in, database, files | Nothing works | `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `DATABASE_URL` |
| Resend | Email | Emails wait in the queue | `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`, `EMAIL_FROM` |
| Google and Apple sign-in | "Continue with Google" and "Continue with Apple" on the website, the portal and the app | The buttons stay hidden | Set in Supabase, no release needed |
| WhatsApp (Meta Cloud API) | Alerts for people who ask | The switch can't go on | Six `WHATSAPP_` settings |
| Claude (Anthropic) | Written answers with sources | The assistant lists matching sources | `ANTHROPIC_API_KEY` |
| Mux (**not used, switched off**) | Videos that merchants upload | Merchants add YouTube and Vimeo links | `MUX_TOKEN_ID`, `MUX_TOKEN_SECRET`, `MUX_WEBHOOK_SECRET` |
| ClamAV | Virus scan | File upload stays off | `CLAMAV_HOST` |
| National Treasury eTenders | Tender import | Staff add notices by hand | Switched on under Sources |
| World Bank | Country figures | The page says there are no figures yet | None |
| Redis | Shared limits | One API copy only | `REDIS_URL` |
| Sentry | Error reports | Errors only in Railway's log | `SENTRY_DSN` |
| Expo | Building the app | No app builds | `EXPO_TOKEN` in GitHub |
| Paystack | Paid plans and online payment of our invoices | Nothing is on sale, and invoices are paid by bank transfer | `PAYSTACK_SECRET_KEY`, `PAYSTACK_WEBHOOK_SECRET` |
| Expo push, Google and Apple | Notifications on phones | The switch can't go on | `EXPO_ACCESS_TOKEN` on the server, see below |

## Notes

**Paystack.** Tried only with our own stand-in (`services/api/scripts/stand_in_paystack.py`), never with a real account. The staff page **Payments** shows which of these steps are left:

1. Open an account at paystack.com. A registered company needs its registration certificate, enterprise number and a bank letter. Paystack also takes a sole proprietor with a personal bank account.
2. Copy the secret key to `PAYSTACK_SECRET_KEY`. A key that begins with `sk_test_` moves no money. The backend refuses a live key outside production, and a test key in production.
3. Add the address `https://<api>/webhooks/paystack` in Paystack, and copy its signing secret (`whsec_…`) to `PAYSTACK_WEBHOOK_SECRET`.
4. In a test system, buy a plan with a [test card](https://paystack.com/docs/payments/test-payments), stop it, and take the money back.
5. In the admin panel: take the mark "untested price" away from the plans you want to sell, then switch on **Billing**.

| On 24 December 2026, without VAT | Paystack | Payfast |
|---|---|---|
| South African card | 2.9% + R1 | 3.2% + R2 |
| Card from abroad | 3.1% + R1 | Not compared |
| From the bank | 2% | 2%, at least R2 |
| Payout to our bank | Free | R8.70 |

Sources: [Paystack](https://paystack.com/za/pricing), [Payfast](https://payfast.io/fees). Paystack in South Africa takes rand only, so a plan with a price in dollars can't be bought online. All of Paystack sits in `services/api/app/paystack.py`, so another provider can take its place.

**Resend.** Confirm your domain first (SPF, DKIM and DMARC). Add the webhook `https://<api>/webhooks/resend`, so addresses that bounce or complain are not written to again. In Supabase, set Resend as the SMTP service for sign-in emails. All emails share one Afrivexis design. Staff change the wording, sender name and footer under **Email design** in the admin panel. The sign-in emails live in `supabase/templates`, see [Deployment](DEPLOYMENT.md).

**Phone notifications.** Built and tested with a stand-in for Expo. Never sent to a real phone. The app gets an address from Expo, the server sends to Expo, and Expo hands over to Google (Android) and Apple (iPhone). Expo and Google charge nothing for this.

1. Make an account and a project at [expo.dev](https://expo.dev). Put the project's number in `EXPO_PUBLIC_EAS_PROJECT_ID`, in Expo's environment variables and as a variable in both GitHub environments.
2. *Android*, free: make a Firebase project, add an Android app named `com.afrivexis.app` and download `google-services.json`. In Expo, add it as a secret file variable called `GOOGLE_SERVICES_JSON`. In Firebase, make a service account key and upload it in Expo under Credentials, Android, FCM V1.
3. *iPhone*: needs the Apple membership. Run `eas credentials` once and let Expo make the push key.
4. In Expo, make an access token and switch on "Enhanced security for push notifications", so nobody else can send in our name. Put the token in `EXPO_ACCESS_TOKEN` on the API and the worker.
5. Make a `preview` build. In the admin panel, under Features, switch `push` on for staff first. On a real Android phone and a real iPhone press **Send me a test**, with the app open, in the background and closed. Then switch it on for everyone.

What people get: one short line, never the long text, because a locked screen shows it. Nothing at night unless they allow it, at most 20 a day on one phone (`push_rules` in `system_settings`), and nothing after signing out. Security notices have neither limit. When Google or Apple refuses our keys, the job `push` shows it under **System health**.

**Google and Apple sign-in.** Tried only with stand-ins, never with a real account. The apps ask Supabase which ones are on, so a button appears as soon as it is switched on there. Never used for the admin panel. An address that Google or Apple has confirmed needs no code. The return address for both is `https://<supabase project>.supabase.co/auth/v1/callback`.

*Google*, free:

1. Open the Google Auth Platform in Google Cloud and make a project. Fill in Branding (name, support email, links to the privacy notice and terms) and set the audience to External.
2. Under Data Access add `openid`. Email and profile are there already. Ask for nothing more.
3. Under Clients make a "Web application". Add the website and the portal as origins, and the return address above.
4. In Supabase, under Authentication, Providers, Google, paste the client ID and secret and switch it on. Then publish the app in Google.

*Apple*, US$99 a year on 23 December 2026 ([Apple](https://developer.apple.com/help/account/membership/program-enrollment/)). The same membership is needed for the App Store. A business account needs a registered company and a D-U-N-S number. A person can join in their own name, which is then the seller's name in the store.

1. Make an App ID with "Sign in with Apple" on, then a Services ID with the Supabase domain and the return address above.
2. Make a key, keep its `.p8` file safe, and turn it into a secret with the tool on [Supabase's page](https://supabase.com/docs/guides/auth/social-login/auth-apple).
3. In Supabase, under Authentication, Providers, Apple, paste the Services ID and the secret and switch it on.
4. **The secret stops working after six months.** Put a reminder in the calendar to make a new one.
5. Register the address our emails come from under "Sign in with Apple for Email Communication". Without it, people who hide their email address get nothing from us.

Apple asks apps that offer Google sign-in to offer an equal private choice too, so switch both on before the iPhone app goes to review.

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

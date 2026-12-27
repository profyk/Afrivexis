# Launch steps

The code is built. These steps need you, because they need a person's name, money, a signature or a judgement. Work from top to bottom.

## 1. Company and name

- [ ] Register the company with CIPC and open a business bank account
- [ ] Buy the domain names. `afrivexis.com` appeared free on 22 December 2026
- [ ] Add the domain, `app.`, `portal.` and `admin.` to Vercel and `api.` to Railway, see [Deployment](DEPLOYMENT.md#3-vercel)
- [ ] Check the trade mark
- [ ] Get a D-U-N-S number for the Apple account, which can take weeks

## 2. People

- [ ] Make yourself the owner with `scripts.owner set`, then keep your recovery codes on paper in a safe place
- [ ] Invite the CEO, then the other admins, each after signing a confidentiality agreement
- [ ] Choose one person who adds notices and another who checks them
- [ ] Decide who answers messages and urgent safety reports, also at weekends

## 3. Lawyer and accountant

- [ ] Terms, privacy notice, PAIA manual, cookies and disclaimer
- [ ] Information Officer registered, and data agreements signed with providers
- [ ] Staff contracts, confidentiality, and keeping staff records
- [ ] Privacy law of each country before an office opens there
- [ ] Whether investor introductions need a licence
- [ ] Rules for bank campaigns
- [ ] VAT: do prices include it?
- [ ] Invoices: the wording, whether to register for VAT, and how long to keep them
- [ ] Invoices from merchants to their clients: our role, the wording of the emails, and the terms for merchants
- [ ] Written answer from National Treasury on the tender data licence

## 4. Accounts

| Account | For | Note |
|---|---|---|
| Supabase | Database and sign-in | Paid plan for production |
| Railway | API, worker and feed worker | |
| Vercel | Website | Its free plan is for non-commercial use, so check the paid plan |
| Resend | Email | Confirm the domain |
| Anthropic | Written answers | Optional at first. Set a monthly limit |
| Meta business account | WhatsApp | Optional at first. Needs a phone number that isn't used in the WhatsApp app |
| Expo, Google Play, Apple | Phone app | The website can launch first. Apple costs US$99 a year |
| Google Cloud | "Continue with Google" | Free. Steps in [Integrations](INTEGRATIONS.md) |

Turn on two-step sign-in for each one, and give two people access.

## 5. Staging

- [ ] Follow [Deployment](DEPLOYMENT.md)
- [ ] Send yourself every kind of email, and look at it in Gmail, Outlook and on a phone
- [ ] Import tenders once and compare 50 with the originals
- [ ] Restore a backup
- [ ] Install the preview app on two real phones
- [ ] Ask five business owners and five young people to use it while you watch
- [ ] Independent security test

## 6. Content

- [ ] At least a few hundred checked open notices
- [ ] Company details, contact details and support hours in the admin panel
- [ ] Company and bank details for invoices, filled in by you under **Invoices**. Then send one to yourself and check it
- [ ] Two South African guides reviewed and published
- [ ] Languages checked by fluent speakers, or turned off

## 7. Which features are ready to open

Every feature is built. This table says what each needs to be useful to the public.

| Feature | Needs first |
|---|---|
| Search, saving, alerts, lessons, ten-step plan, readiness, scam warnings | A checked supply of notices |
| Company pages, quotations, bids | A first group of real companies |
| Verification | A trained reviewer |
| Messages, groups, mentors | A moderator, and mentors who agreed |
| Official publishers | A first public body that agreed |
| Programmes and events | A partner or your own first event |
| Investor pages | Funds that write their own page, and an analyst |
| Education campaigns | A sponsor and the lawyer's answer |
| Results | Nothing. It fills up as members report |
| Country figures | One run of the worker |
| Written AI answers | An Anthropic key and a line in the privacy notice |
| **Investor introductions (off)** | Lawyer |
| **WhatsApp (off)** | Meta account, approved template, test |
| **Phone notifications (off)** | Expo, Google and Apple accounts, then a test on two real phones, see [Integrations](INTEGRATIONS.md) |
| **Paid plans (off)** | Company and bank details, a decision about VAT, a [Paystack account](INTEGRATIONS.md), the terms checked by the lawyer, and prices you have decided on |
| **Sponsored placements (off)** | A written advertising policy |

If a feature has nobody to look after it yet, turn it off in the admin panel and open it later. An empty page hurts trust more than a missing one.

## 8. Open

- [ ] Two people run the [first admins script](ADMIN_PANEL_AND_MFA.md#the-first-two-super-admins)
- [ ] Invite 50 people first, then 500, then open to everyone
- [ ] Watch the [daily list](OPERATIONS_RUNBOOK.md#every-day) for two weeks before you advertise

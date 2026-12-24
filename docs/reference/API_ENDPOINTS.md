# API endpoints

Made by `scripts/reference.py`. 640 endpoints.

## Admin

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/admin/payments` | Listing |
| GET | `/api/v1/admin/payments/{pid}` | One |
| POST | `/api/v1/admin/payments/{pid}/refund` | Refund |
| POST | `/api/v1/admin/payments/{pid}/refunds/{rid}/again` | A refund that failed goes in the queue once more, with a new reference. Its credit note stays. |
| POST | `/api/v1/admin/payments/{pid}/solved` | Solved |
| POST | `/api/v1/admin/payments/{pid}/look` | Asks Paystack now, instead of waiting for the worker. |
| GET | `/api/v1/admin/dashboard` | Only the numbers and queues the person's own role opens, for their own countries. The rest is left out, not hidden on screen. |
| GET | `/api/v1/admin/users` | Users |
| GET | `/api/v1/admin/users/{uid}` | User |
| POST | `/api/v1/admin/users/{uid}/contact` | Reveal |
| POST | `/api/v1/admin/users/{uid}/suspend` | Suspend User |
| POST | `/api/v1/admin/organisations/{org}/suspend` | Suspend Org |
| GET | `/api/v1/admin/organisations` | Organisations |
| GET | `/api/v1/admin/organisations/{org}` | Organisation |
| POST | `/api/v1/admin/organisations/{org}/support-access` | Ask Access |
| GET | `/api/v1/admin/organisations/{org}/records` | Read-only, only while an Owner's approval is running, and logged each time. |
| GET | `/api/v1/admin/cases` | Cases |
| POST | `/api/v1/admin/cases/{cid}` | Decide |
| GET | `/api/v1/admin/reviews` | Reviews |
| POST | `/api/v1/admin/reviews/{what}/{rid}` | Review |
| PUT | `/api/v1/admin/countries/{code}` | Country |
| GET | `/api/v1/admin/seller-countries` | Seller Countries |
| PUT | `/api/v1/admin/seller-countries/{code}` | Closing a country hides the products of every seller there at once. |
| PUT | `/api/v1/admin/sectors/{sid}` | Sector |
| GET | `/api/v1/admin/sectors` | Sectors |
| POST | `/api/v1/admin/sectors` | Add Sector |
| GET | `/api/v1/admin/flags` | Flags |
| PUT | `/api/v1/admin/flags/{key}` | Flag |
| PUT | `/api/v1/admin/plans/{code}` | Plan |
| GET | `/api/v1/admin/pricing` | Pricing Rules |
| PUT | `/api/v1/admin/pricing` | Set Pricing Rules |
| PUT | `/api/v1/admin/services/{code}` | Service Fee |
| POST | `/api/v1/admin/subscriptions` | Gives a plan without payment, for pilots. No money moves through Afrivexis yet. |
| GET | `/api/v1/admin/sponsored` | Sponsored |
| POST | `/api/v1/admin/sponsored` | Add Sponsored |
| POST | `/api/v1/admin/sponsored/{sid}/{status}` | Sponsored Status |
| GET | `/api/v1/admin/finance` | What the plans are worth at list price. No payment runs through Afrivexis yet, so nothing here is income. |
| GET | `/api/v1/admin/finance/subscriptions` | Subscriptions |
| GET | `/api/v1/admin/audit` | Audit |
| GET | `/api/v1/admin/health` | Health |
| GET | `/api/v1/admin/invoices/company` | Company |
| PUT | `/api/v1/admin/invoices/company` | The bank account of every future invoice. Only the owner may change it, after confirming who they are, and hears about it by email. |
| GET | `/api/v1/admin/invoices` | Listing |
| POST | `/api/v1/admin/invoices` | Add |
| GET | `/api/v1/admin/invoices/{iid}` | Staff One |
| PUT | `/api/v1/admin/invoices/{iid}` | Change |
| DELETE | `/api/v1/admin/invoices/{iid}` | Drop |
| POST | `/api/v1/admin/invoices/from-plan/{sid}` | A draft for the plan someone has now, at its agreed price and for the current period. |
| POST | `/api/v1/admin/invoices/{iid}/send` | The first time it gives the invoice its number. After that it sends the same invoice again. |
| POST | `/api/v1/admin/invoices/{iid}/paid` | Paid |
| POST | `/api/v1/admin/invoices/{iid}/not-paid` | Takes back a payment that was recorded by mistake. |
| POST | `/api/v1/admin/invoices/{iid}/credit` | Credit |

## Assistant

| Method | Address | What it does |
|---|---|---|
| POST | `/api/v1/assistant/ask` | Ask |
| GET | `/api/v1/assistant/history` | History |
| POST | `/api/v1/assistant/{qid}/feedback` | Feedback |

## Bids

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/bids` | Bids |
| POST | `/api/v1/organisations/{org}/bids` | Start |
| GET | `/api/v1/bids/{bid}` | One |
| PATCH | `/api/v1/bids/{bid}` | Edit |
| POST | `/api/v1/bids/{bid}/tasks` | Add Task |
| PATCH | `/api/v1/bids/{bid}/tasks/{tid}` | Edit Task |
| DELETE | `/api/v1/bids/{bid}/tasks/{tid}` | Drop Task |
| GET | `/api/v1/organisations/{org}/compliance` | Papers |
| POST | `/api/v1/organisations/{org}/compliance` | Add Paper |
| PUT | `/api/v1/organisations/{org}/compliance/{cid}` | Edit Paper |
| DELETE | `/api/v1/organisations/{org}/compliance/{cid}` | Drop Paper |

## Campaigns

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/campaigns` | Campaigns |
| GET | `/api/v1/campaigns/{slug}` | Campaign |
| PUT | `/api/v1/campaigns/{slug}/me` | Take Part |
| DELETE | `/api/v1/campaigns/{slug}/me` | Leave |
| GET | `/api/v1/organisations/{org}/campaigns` | Mine |
| POST | `/api/v1/organisations/{org}/campaigns` | Create |
| GET | `/api/v1/my-campaigns/{cid}` | The full campaign with its figures. Groups under five are hidden, and names appear only for people who agreed. |
| PUT | `/api/v1/my-campaigns/{cid}` | Edit |
| POST | `/api/v1/my-campaigns/{cid}/status` | Move |
| GET | `/api/v1/desk/campaigns` | Queue |
| POST | `/api/v1/desk/campaigns/{cid}` | Review |

## Client invoices

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/sales/details` | Get Details |
| PUT | `/api/v1/organisations/{org}/sales/details` | These stand on every new invoice. A changed bank account is a common way to steal, so it needs a fresh sign-in and every Owner hears about it. |
| GET | `/api/v1/organisations/{org}/sales/clients` | Clients |
| POST | `/api/v1/organisations/{org}/sales/clients` | Add Client |
| PUT | `/api/v1/organisations/{org}/sales/clients/{cid}` | Set Client |
| DELETE | `/api/v1/organisations/{org}/sales/clients/{cid}` | Drop Client |
| GET | `/api/v1/organisations/{org}/sales/received` | Received |
| GET | `/api/v1/organisations/{org}/sales/jobs` | Agreed jobs this merchant works on, to start an invoice from. |
| GET | `/api/v1/organisations/{org}/sales/export` | All sent invoices and credit notes of one year, for the bookkeeper. |
| GET | `/api/v1/organisations/{org}/sales` | Listing |
| POST | `/api/v1/organisations/{org}/sales` | Create |
| GET | `/api/v1/client-invoices/{iid}` | One |
| PUT | `/api/v1/client-invoices/{iid}` | Change |
| DELETE | `/api/v1/client-invoices/{iid}` | Drop |
| GET | `/api/v1/client-invoices/{iid}/pdf` | One Pdf |
| POST | `/api/v1/client-invoices/{iid}/send` | Gives a draft its number and sends it. For one that was already sent, sends it again. |
| POST | `/api/v1/client-invoices/{iid}/remind` | A friendly reminder, at most once in three days, so nobody is flooded. |
| POST | `/api/v1/client-invoices/{iid}/payments` | Pay |
| DELETE | `/api/v1/client-invoices/{iid}/payments/{pid}` | For a payment that was recorded by mistake. |
| POST | `/api/v1/client-invoices/{iid}/credit` | Credit |

## Companies

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/companies` | Search |
| GET | `/api/v1/verification/levels` | Levels |
| GET | `/api/v1/companies/{slug}` | Company |
| PUT | `/api/v1/companies/{org}/follow` | Follow |
| DELETE | `/api/v1/companies/{org}/follow` | Unfollow |
| GET | `/api/v1/organisations/{org}/company` | Own |
| PATCH | `/api/v1/organisations/{org}/company` | Edit |
| POST | `/api/v1/organisations/{org}/company/publish` | Publish |
| POST | `/api/v1/organisations/{org}/offerings` | Add Offerings |
| PUT | `/api/v1/organisations/{org}/offerings/{iid}` | Change Offerings |
| DELETE | `/api/v1/organisations/{org}/offerings/{iid}` | Drop Offerings |
| POST | `/api/v1/organisations/{org}/certifications` | Add Certifications |
| PUT | `/api/v1/organisations/{org}/certifications/{iid}` | Change Certifications |
| DELETE | `/api/v1/organisations/{org}/certifications/{iid}` | Drop Certifications |
| POST | `/api/v1/organisations/{org}/references` | Add References |
| PUT | `/api/v1/organisations/{org}/references/{iid}` | Change References |
| DELETE | `/api/v1/organisations/{org}/references/{iid}` | Drop References |
| POST | `/api/v1/organisations/{org}/files` | Upload |
| GET | `/api/v1/organisations/{org}/files` | List Files |
| GET | `/api/v1/files/{fid}` | Row-level security decides who sees the row; the link lasts one minute. |
| DELETE | `/api/v1/organisations/{org}/files/{fid}` | Drop File |
| GET | `/api/v1/organisations/{org}/verification` | Cases |
| POST | `/api/v1/organisations/{org}/verification` | Request |
| POST | `/api/v1/organisations/{org}/verification/{cid}/respond` | Respond |

## Content

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/content` | Articles |
| GET | `/api/v1/content/{kind}/{slug}` | Article |
| PUT | `/api/v1/content/lessons/{aid}/done` | Finish |

## Content desk

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/content` | All Articles |
| POST | `/api/v1/desk/content` | Create |
| GET | `/api/v1/desk/content/{aid}` | Full |
| PUT | `/api/v1/desk/content/{aid}` | Edit |
| POST | `/api/v1/desk/content/{aid}/version` | Version |
| POST | `/api/v1/desk/content/{aid}/status` | Move |

## Credit

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/credit` | People who asked for public credit, after our team read it. |
| GET | `/api/v1/credit/check` | Anybody who holds both the reference and the fingerprint can ask if they match. The answer is a date, never the content. |
| GET | `/api/v1/credit/people/{slug}` | Honour |
| GET | `/api/v1/credit/mine` | Mine |
| POST | `/api/v1/credit/mine` | Start |
| GET | `/api/v1/credit/mine/{rid}` | One |
| PUT | `/api/v1/credit/mine/{rid}` | Edit |
| DELETE | `/api/v1/credit/mine/{rid}` | Everything goes, also the proof. The screen says so before the person decides. |
| POST | `/api/v1/credit/mine/{rid}/pictures` | Drawn again before it is kept, so the place where the photo was taken is not in it. Stored privately. |
| GET | `/api/v1/credit/mine/{rid}/pictures/{pid}` | Picture |
| DELETE | `/api/v1/credit/mine/{rid}/pictures/{pid}` | Drop Picture |
| POST | `/api/v1/credit/mine/{rid}/send` | Send |
| POST | `/api/v1/credit/mine/{rid}/steps` | Add |
| PUT | `/api/v1/credit/mine/{rid}/place` | Share Place |
| PUT | `/api/v1/credit/mine/{rid}/honour` | Ask Honour |
| DELETE | `/api/v1/credit/mine/{rid}/honour` | Withdraw |
| GET | `/api/v1/desk/credit` | A list without the content. Reading a report is a step of its own, and it is written down. |
| GET | `/api/v1/desk/credit/{rid}` | Open  |
| GET | `/api/v1/desk/credit/{rid}/pictures/{pid}` | Staff Picture |
| POST | `/api/v1/desk/credit/{rid}/answer` | Answer |
| POST | `/api/v1/desk/credit/{rid}/honour` | Decide |

## Due diligence

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/diligence` | Queue |
| GET | `/api/v1/desk/diligence/matches` | Pairs where both sides are checked and the stated criteria fit, so staff can bring them together. |
| POST | `/api/v1/desk/diligence/matches` | Suggest |
| PUT | `/api/v1/desk/diligence/rules` | Set Rules |
| POST | `/api/v1/desk/diligence/checklist` | Add Template |
| PUT | `/api/v1/desk/diligence/checklist/{tid}` | Edit Template |
| GET | `/api/v1/desk/diligence/{did}` | One |
| POST | `/api/v1/desk/diligence/{did}/take` | Take |
| PUT | `/api/v1/desk/diligence/{did}/items/{iid}` | Record |
| POST | `/api/v1/desk/diligence/{did}/ask` | Ask Owner |
| POST | `/api/v1/desk/diligence/{did}/finish` | Finish |
| POST | `/api/v1/desk/diligence/{did}/decide` | Second |

## Email design

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/email` | Email Overview |
| PUT | `/api/v1/desk/email/brand` | Set Brand |
| PUT | `/api/v1/desk/email/templates/{key}` | Set Template |
| POST | `/api/v1/desk/email/preview` | Shows the email with example words. With `send`, it also goes to the person's own inbox, and to nobody else. |
| GET | `/api/v1/desk/email/log` | Whether emails arrived. Addresses are shortened and the text is never shown, because it belongs to the member. |
| POST | `/api/v1/desk/email/log/{eid}/retry` | Retry |

## Farming

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/farming` | What is ready first comes first. A check of the company is shown, but does not push a small farmer down. |
| GET | `/api/v1/farming/rules` | The rules for selling farm products, the papers we confirm, and where a farmer finds help. A rule past its check date is left out until a person reads it again. |
| GET | `/api/v1/farming/{fid}` | One |
| GET | `/api/v1/organisations/{org}/farming` | Mine |
| PUT | `/api/v1/organisations/{org}/farming/papers/{code}` | Send Paper |
| POST | `/api/v1/organisations/{org}/farming/produce` | Add |
| PUT | `/api/v1/organisations/{org}/farming/produce/{fid}` | Change |
| PATCH | `/api/v1/organisations/{org}/farming/produce/{fid}` | Left |
| DELETE | `/api/v1/organisations/{org}/farming/produce/{fid}` | Drop |
| GET | `/api/v1/desk/farming` | Queue |
| POST | `/api/v1/desk/farming/{pid}` | Review |

## Feed

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/feed` | Everything is newest first and mixed. "For you" is in the order that fits the person, see feed_personal.py. `next` is the cursor of the following page. Someone signed in never sees what they hid. |
| PUT | `/api/v1/feed/marks` | Mark |
| DELETE | `/api/v1/feed/marks/{mark}/{kind}/{item}` | Unmark |
| DELETE | `/api/v1/feed/hidden` | Brings back single posts. Merchants stay hidden until the person chooses each one. |
| POST | `/api/v1/feed/signals` | Someone opened or shared a post from their feed. Saving, following and hiding are noticed by themselves. |
| GET | `/api/v1/feed/settings` | Everything the feed knows about a person, in words they can check. |
| PUT | `/api/v1/feed/settings` | Choose |
| DELETE | `/api/v1/feed/learned` | Forgets one thing, or everything. |
| GET | `/api/v1/feed/saved` | `gone` counts what was saved and is no longer public, such as a harvest that is sold. |
| GET | `/api/v1/feed/merchants` | Whom a person follows, whom they hid, and how many single posts they hid. |
| GET | `/api/v1/organisations/{org}/followers` | Only how many. A merchant never learns who follows it. |

## Feed desk

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/feed/headlines` | Headlines |
| POST | `/api/v1/desk/feed/headlines` | Add Headline |
| PUT | `/api/v1/desk/feed/headlines/{hid}` | A change makes it a draft again, and whoever changed it counts as its author. |
| POST | `/api/v1/desk/feed/headlines/{hid}/status` | Publish Headline |
| GET | `/api/v1/desk/feed/removed` | Removed |
| POST | `/api/v1/desk/feed/removed` | Takes one post out of everybody's feed. Its own page stays, so use the desk for that kind of post when the page itself is wrong. |
| DELETE | `/api/v1/desk/feed/removed/{kind}/{item}` | Put Back |
| GET | `/api/v1/desk/feed/rules` | Rules |
| PUT | `/api/v1/desk/feed/rules` | The rules for everyone need every number. A country or region only needs what is different there. |
| DELETE | `/api/v1/desk/feed/rules/{rid}` | Drop Rules |
| PUT | `/api/v1/desk/feed/topics/{code}` | Adds a topic or changes one. The worker then reads every post again. A topic is switched off, never deleted, so that nobody loses what they chose. |
| POST | `/api/v1/desk/feed/tries` | What a made-up person would see, with every point counted out. Never a real person's feed. |

## Gaps

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/gaps` | Gaps |
| GET | `/api/v1/gaps/{slug}` | One gap, and what Afrivexis already has for someone who wants to fill it. |
| POST | `/api/v1/gaps/{slug}/idea` | Puts the gap in the person's own list of ideas, where they work it out further. Asking twice gives back the same idea. |
| GET | `/api/v1/desk/gaps` | Everything |
| POST | `/api/v1/desk/gaps` | A new gap starts as a draft. |
| PUT | `/api/v1/desk/gaps/{gid}` | Change |
| PUT | `/api/v1/desk/gaps/{gid}/status` | Show |
| POST | `/api/v1/desk/gaps/{gid}/facts` | Add Fact |
| PUT | `/api/v1/desk/gaps/facts/{fid}` | Check Fact |
| DELETE | `/api/v1/desk/gaps/facts/{fid}` | Drop Fact |

## Growth

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/growth/countries/{code}` | Country |
| GET | `/api/v1/growth/compare` | The latest year available for each country. Years can differ, so each figure carries its own. |
| GET | `/api/v1/growth/sectors` | What Afrivexis itself holds per sector: open listings and published companies. |

## Help chat

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/support/info` | Info |
| POST | `/api/v1/support/tickets` | Ask |
| GET | `/api/v1/support/tickets` | Mine |
| GET | `/api/v1/support/tickets/{tid}` | Conversation |
| POST | `/api/v1/support/tickets/{tid}/messages` | Say |
| POST | `/api/v1/support/tickets/{tid}/rate` | Rate |
| POST | `/api/v1/support/tickets/{tid}/solved` | Solved By Member |

## Help desk

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/support` | Queue |
| GET | `/api/v1/desk/support/replies` | Replies |
| POST | `/api/v1/desk/support/replies` | Add Reply |
| PUT | `/api/v1/desk/support/replies/{rid}` | Edit Reply |
| DELETE | `/api/v1/desk/support/replies/{rid}` | Drop Reply |
| GET | `/api/v1/desk/support/settings` | Desk Settings |
| PUT | `/api/v1/desk/support/settings` | Set Desk |
| GET | `/api/v1/desk/support/results` | How the desk is doing. People are listed so work can be shared fairly, not to rank them in public. |
| GET | `/api/v1/desk/support/{tid}` | Ticket |
| POST | `/api/v1/desk/support/{tid}` | Change |
| POST | `/api/v1/desk/support/{tid}/messages` | Answer |

## Impact

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/impact/journey` | Journey |
| PUT | `/api/v1/impact/journey/{sid}` | Do Step |
| GET | `/api/v1/impact/ideas` | Ideas |
| POST | `/api/v1/impact/ideas` | Add Idea |
| PUT | `/api/v1/impact/ideas/{iid}` | Edit Idea |
| DELETE | `/api/v1/impact/ideas/{iid}` | Drop Idea |
| GET | `/api/v1/impact/skills` | Skills |
| PUT | `/api/v1/impact/skills` | Set Skills |
| POST | `/api/v1/impact/skills/entries` | Add Entry |
| DELETE | `/api/v1/impact/skills/entries/{eid}` | Drop Entry |
| GET | `/api/v1/impact/mentors` | Mentors |
| GET | `/api/v1/impact/mentors/me` | My Mentoring |
| PUT | `/api/v1/impact/mentors/me` | Be Mentor |
| POST | `/api/v1/impact/mentors/{mid}/requests` | Ask Mentor |
| POST | `/api/v1/impact/mentor-requests/{rid}` | Answer Mentor |
| GET | `/api/v1/impact/programmes` | Programmes |
| GET | `/api/v1/impact/organisations/{org}/programmes` | Org Programmes |
| POST | `/api/v1/impact/organisations/{org}/programmes` | Add Programme |
| PUT | `/api/v1/impact/programmes/{pid}` | Edit Programme |
| POST | `/api/v1/impact/programmes/{pid}/cohorts` | Add Cohort |
| GET | `/api/v1/impact/cohorts/{cid}` | Cohort |
| POST | `/api/v1/impact/cohorts/{cid}/members` | Invites people who already have accounts. The answer never says which addresses have one. |
| POST | `/api/v1/impact/cohort-members/{mid}/answer` | Join Cohort |
| POST | `/api/v1/impact/cohort-members/{mid}/leave` | Leave Cohort |
| PATCH | `/api/v1/impact/cohort-members/{mid}` | Progress |
| GET | `/api/v1/impact/metrics` | Metrics |
| GET | `/api/v1/impact/observations` | Observations |
| POST | `/api/v1/impact/observations` | Observe |
| POST | `/api/v1/impact/observations/{oid}/verify` | Verify |

## Integrations

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/integrations` | Integrations |
| POST | `/api/v1/organisations/{org}/api-keys` | Add Key |
| DELETE | `/api/v1/organisations/{org}/api-keys/{kid}` | Revoke Key |
| POST | `/api/v1/organisations/{org}/webhooks` | Add Hook |
| DELETE | `/api/v1/organisations/{org}/webhooks/{wid}` | Drop Hook |
| GET | `/api/v1/organisations/{org}/billing` | Billing |

## Investment

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/investment/directory` | Directory |
| GET | `/api/v1/investment/directory/{slug}` | Page View |
| GET | `/api/v1/investment/pages` | My Pages |
| PUT | `/api/v1/investment/pages` | Save Page |
| POST | `/api/v1/investment/pages/{pid}/check` | Ask Page Check |
| POST | `/api/v1/investment/pages/{pid}/publish` | Publish Page |
| GET | `/api/v1/investment/organisations/{org}/case` | Own Case |
| PUT | `/api/v1/investment/organisations/{org}/case` | Save Case |
| POST | `/api/v1/investment/organisations/{org}/case/check` | Ask Case Check |
| POST | `/api/v1/investment/organisations/{org}/case/publish` | Publish Case |
| GET | `/api/v1/investment/cases` | Cases |
| GET | `/api/v1/investment/pages/{pid}/contacts` | Contacts |
| POST | `/api/v1/investment/contacts` | Either side may write first. Both must have passed a check that is still in date. |
| POST | `/api/v1/investment/contacts/{iid}` | Answer |
| PUT | `/api/v1/investment/checks/{did}/items/{iid}` | The owner says where proof can be found. Staff still check it themselves. |

## Invoices

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/invoices` | Org Invoices |
| PUT | `/api/v1/organisations/{org}/invoice-details` | Org Details |
| GET | `/api/v1/me/invoices` | My Invoices |
| PUT | `/api/v1/me/invoice-details` | My Details |
| GET | `/api/v1/invoices/{iid}` | One |
| GET | `/api/v1/invoices/{iid}/pdf` | One Pdf |

## Joining the team

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/staff-invitations/{token}` | See Invitation |
| POST | `/api/v1/staff-invitations/{token}/accept` | Accept |
| POST | `/api/v1/staff-invitations/{token}/decline` | Decline |

## Languages

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/languages` | Languages |
| GET | `/api/v1/languages/{code}` | Strings |
| PUT | `/api/v1/desk/languages/{code}/strings` | Save |
| PUT | `/api/v1/desk/languages/{code}` | "Checked" records who confirmed that a fluent speaker read it. |

## Legal and compliance

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/compliance` | Overview |
| GET | `/api/v1/desk/compliance/documents/{slug}/acceptances` | Proof of who accepted which version, by account number rather than name. |
| PUT | `/api/v1/desk/compliance/register/{rid}` | Set Item |
| POST | `/api/v1/desk/compliance/incidents` | Add Incident |
| PUT | `/api/v1/desk/compliance/incidents/{iid}` | Edit Incident |

## Me

| Method | Address | What it does |
|---|---|---|
| POST | `/api/v1/me/complete` | Complete |
| GET | `/api/v1/me` | Me |
| PATCH | `/api/v1/me` | Edit |
| POST | `/api/v1/me/accept` | Records agreement to the version the person was shown, with the time. |
| GET | `/api/v1/me/notifications` | Notifications |
| POST | `/api/v1/me/notifications/read` | Mark Read |
| GET | `/api/v1/me/preferences` | Preferences |
| PUT | `/api/v1/me/preferences` | Set Preferences |
| POST | `/api/v1/me/calendar` | Makes a private address for a phone or desktop calendar. Making a new one stops the old one. |
| DELETE | `/api/v1/me/calendar` | Stop Calendar |
| GET | `/api/v1/me/sessions` | Sessions |
| DELETE | `/api/v1/me/sessions/{sid}` | End Session |
| GET | `/api/v1/me/recovery-codes` | Recovery Codes |
| POST | `/api/v1/me/recovery-codes` | Eight codes, shown once. Each works one time, when the phone with the authenticator is lost. New codes stop the old ones. |
| POST | `/api/v1/me/recover` | After the password, one recovery code removes the lost authenticator. The person then sets up a new one, so an admin still can't work without it. |
| POST | `/api/v1/me/appeal` | Appeal |
| POST | `/api/v1/me/export` | Export |
| POST | `/api/v1/me/delete` | Delete |
| POST | `/api/v1/me/delete/cancel` | Cancel Delete |

## Merchants

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/posts` | Posts |

## Meta

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/meta` | Meta |
| GET | `/api/v1/meta/plans` | Uploading videos is left out while no video service is connected, so nobody is promised it. |
| GET | `/api/v1/meta/sitemap` | How many files the sitemap needs for each kind of page. |
| GET | `/api/v1/meta/sitemap/{kind}` | Sitemap Part |
| GET | `/api/v1/meta/pricing` | The plans with the rules around them: free months on a yearly plan, the founding places left and one-off services. |
| GET | `/api/v1/meta/offices` | Offices |
| GET | `/api/v1/meta/partners` | Partners |
| GET | `/api/v1/meta/sponsored/{placement}` | Sponsored |

## Minerals

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/minerals` | The whole guide in one answer, in the same shape as supabase/content/minerals.json. It is small, and a phone can keep it. |
| GET | `/api/v1/desk/minerals` | Everything |
| PUT | `/api/v1/desk/minerals/{slug}` | Change |
| PUT | `/api/v1/desk/minerals/{slug}/places/{country}` | Put Place |
| DELETE | `/api/v1/desk/minerals/{slug}/places/{country}` | Drop Place |

## Mining, oil and gas

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/extractives` | Search |
| GET | `/api/v1/extractives/rules` | The papers for each kind of work with the rule behind them, how to become a supplier, and the common frauds. A text past its check date is left out until a person reads it again. |
| GET | `/api/v1/extractives/{aid}` | One |
| GET | `/api/v1/organisations/{org}/extractives` | Mine |
| PUT | `/api/v1/organisations/{org}/extractives/papers/{code}` | Send Paper |
| POST | `/api/v1/organisations/{org}/extractives/adverts` | Add |
| PUT | `/api/v1/organisations/{org}/extractives/adverts/{aid}` | Change |
| DELETE | `/api/v1/organisations/{org}/extractives/adverts/{aid}` | Drop |
| GET | `/api/v1/desk/extractives/adverts` | Adverts |
| POST | `/api/v1/desk/extractives/adverts/{aid}` | Decide |
| GET | `/api/v1/desk/extractives` | Queue |
| POST | `/api/v1/desk/extractives/{pid}` | Review |

## Network

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/connections` | Connections |
| POST | `/api/v1/connections` | Connect |
| POST | `/api/v1/connections/{cid}/answer` | Answer |
| POST | `/api/v1/connections/{cid}/outcome` | Outcome |
| GET | `/api/v1/people` | Only people who chose to be listed. |
| GET | `/api/v1/people/{pid}` | Person |
| GET | `/api/v1/people-connections` | Person Connections |
| POST | `/api/v1/people-connections` | Connect Person |
| POST | `/api/v1/people-connections/{cid}/answer` | Answer Person |
| PUT | `/api/v1/people/{pid}/block` | Block |
| DELETE | `/api/v1/people/{pid}/block` | Unblock |
| GET | `/api/v1/conversations` | Conversations |
| GET | `/api/v1/conversations/{cid}` | Conversation |
| POST | `/api/v1/conversations/{cid}/messages` | Send |
| GET | `/api/v1/groups` | Groups |
| PUT | `/api/v1/groups/{slug}/membership` | Join Group |
| DELETE | `/api/v1/groups/{slug}/membership` | Leave Group |
| GET | `/api/v1/groups/{slug}` | Group |
| POST | `/api/v1/groups/{slug}/posts` | Post |
| GET | `/api/v1/events` | Events |
| POST | `/api/v1/events` | Add Event |
| GET | `/api/v1/events/{eid}` | Event |
| POST | `/api/v1/events/{eid}/status` | Event Status |
| GET | `/api/v1/organisations/{org}/events` | Org Events |
| PUT | `/api/v1/events/{eid}/registration` | Register |
| DELETE | `/api/v1/events/{eid}/registration` | Unregister |
| GET | `/api/v1/events/{eid}/attendees` | Attendees |
| POST | `/api/v1/events/{eid}/attendance` | Attendance |

## Offices and workforce

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/admin/offices` | Offices |
| POST | `/api/v1/admin/offices` | Add Office |
| PUT | `/api/v1/admin/offices/{oid}` | Edit Office |
| GET | `/api/v1/admin/offices/{oid}` | The office's own dashboard. Every number is counted from records in the countries it covers. |
| GET | `/api/v1/admin/regions` | All 55 member states of the African Union, by region: what is open, who covers it and what happens there. Office staff see their own countries. |
| POST | `/api/v1/admin/regions` | Adds a region's countries as planned, and one planned regional office for them. Nothing opens to the public. |
| GET | `/api/v1/admin/staff` | Colleagues. Office staff see their own office and the offices below it. Email addresses and roles are for the people who manage the team. |
| PUT | `/api/v1/admin/staff/{uid}` | Edit Staff |
| GET | `/api/v1/admin/tasks` | Tasks |
| POST | `/api/v1/admin/tasks` | Add Task |
| POST | `/api/v1/admin/tasks/{tid}/status` | Task Status |
| GET | `/api/v1/admin/announcements` | Announcements |
| POST | `/api/v1/admin/announcements` | Announce |
| GET | `/api/v1/admin/partners` | Partners |
| POST | `/api/v1/admin/partners` | Add Partner |
| PUT | `/api/v1/admin/partners/{pid}` | Edit Partner |

## Official publishers

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/official` | Mine |
| POST | `/api/v1/organisations/{org}/official` | Post |
| PUT | `/api/v1/organisations/{org}/official/{oid}` | Change |
| POST | `/api/v1/organisations/{org}/official/import` | Rows from a spreadsheet. All must be right before any is published. |
| POST | `/api/v1/organisations/{org}/official/{oid}/cancel` | Cancel |
| POST | `/api/v1/organisations/{org}/official/{oid}/awards` | Publishing who won builds trust, and helps people see false award letters. |
| PUT | `/api/v1/admin/organisations/{org}/official-publisher` | Grant |

## Opportunities

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/opportunities` | Search |
| GET | `/api/v1/opportunities/stats` | Counts of what is really in the database, for the home page and market pulse. |
| GET | `/api/v1/opportunities/matches` | My Matches |
| GET | `/api/v1/opportunities/saved` | Saved |
| GET | `/api/v1/opportunities/recommended` | For a person without an organisation: their sectors, country and labels. |
| GET | `/api/v1/opportunities/searches` | Searches |
| POST | `/api/v1/opportunities/searches` | Add Search |
| PATCH | `/api/v1/opportunities/searches/{sid}` | Edit Search |
| DELETE | `/api/v1/opportunities/searches/{sid}` | Drop Search |
| POST | `/api/v1/opportunities/submit` | Submit |
| GET | `/api/v1/opportunities/submitted` | Submitted |
| PUT | `/api/v1/opportunities/submitted/{oid}` | The merchant corrects its post. It leaves the public list until a person has looked again. |
| POST | `/api/v1/opportunities/submitted/{oid}/close` | Close Submitted |
| GET | `/api/v1/opportunities/{oid}` | Get |
| GET | `/api/v1/opportunities/{oid}/match` | One Match |
| PUT | `/api/v1/opportunities/{oid}/save` | Save |
| DELETE | `/api/v1/opportunities/{oid}/save` | Unsave |
| POST | `/api/v1/opportunities/{oid}/apply` | Apply |
| DELETE | `/api/v1/opportunities/{oid}/apply` | Withdraw |
| GET | `/api/v1/opportunities/{oid}/applications` | Applications |
| PATCH | `/api/v1/opportunities/{oid}/applications/{aid}` | Decide Application |

## Organisations

| Method | Address | What it does |
|---|---|---|
| POST | `/api/v1/organisations` | Create |
| GET | `/api/v1/organisations/similar` | Shown while creating an organisation, so people join an existing one instead of repeating it. The account of one person is never suggested to others. |
| GET | `/api/v1/organisations/{org}` | Get |
| PATCH | `/api/v1/organisations/{org}` | Edit |
| GET | `/api/v1/organisations/{org}/activity` | Activity |
| POST | `/api/v1/organisations/{org}/close` | Close |
| POST | `/api/v1/organisations/{org}/reopen` | Reopen |
| GET | `/api/v1/organisations/{org}/members` | Members |
| POST | `/api/v1/organisations/{org}/invitations` | Invite |
| DELETE | `/api/v1/organisations/{org}/invitations/{iid}` | Cancel Invite |
| POST | `/api/v1/invitations/answer` | Answer Invite |
| PUT | `/api/v1/organisations/{org}/members/{mid}/roles` | Set Roles |
| DELETE | `/api/v1/organisations/{org}/members/{mid}` | Remove Member |
| POST | `/api/v1/organisations/{org}/join-requests` | Ask To Join |
| POST | `/api/v1/organisations/{org}/join-requests/{rid}` | Decide Join |
| GET | `/api/v1/organisations/{org}/support-access` | Support List |
| POST | `/api/v1/organisations/{org}/support-access/{sid}` | Support Decide |
| POST | `/api/v1/organisations/{org}/recovery` | A member asks for ownership because every Owner is unreachable. Owners are told and have 14 days to object. |

## Partner api

| Method | Address | What it does |
|---|---|---|
| GET | `/api/partner/v1/opportunities` | Public finds only, always with the source and its credit line. |
| GET | `/api/partner/v1/companies` | Partner Companies |
| POST | `/api/partner/v1/notices` | Send the same `external_id` again to change a notice. |
| POST | `/api/partner/v1/notices/cancel` | System Cancel |

## Payments

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/me/plan` | My Plan |
| POST | `/api/v1/me/plan/checkout` | My Checkout |
| POST | `/api/v1/me/plan/cancel` | My Cancel |
| POST | `/api/v1/me/plan/continue` | My Continue |
| DELETE | `/api/v1/me/plan/card` | My Card |
| POST | `/api/v1/organisations/{org}/plan/checkout` | Org Checkout |
| POST | `/api/v1/organisations/{org}/plan/cancel` | Org Cancel |
| POST | `/api/v1/organisations/{org}/plan/continue` | Org Continue |
| DELETE | `/api/v1/organisations/{org}/plan/card` | Org Card |
| POST | `/api/v1/invoices/{iid}/pay` | Pay |
| GET | `/api/v1/payments/{reference}` | The page people return to after paying. It asks Paystack itself, so it is right even before Paystack's message arrives. |

## Products

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/products` | Search |
| GET | `/api/v1/products/{pid}` | Product |
| GET | `/api/v1/organisations/{org}/selling` | The steps a seller from abroad takes before African buyers see anything. |
| GET | `/api/v1/desk/products` | Queue |
| POST | `/api/v1/desk/products/{pid}` | Review |

## Projects

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/projects` | Mine |
| POST | `/api/v1/organisations/{org}/projects` | For work that Afrivexis could not see being won, such as a government tender. A request for prices and a won bid make their own record. |
| GET | `/api/v1/projects/{pid}` | `org` picks the side for someone who works for both. |
| POST | `/api/v1/projects/{pid}/ask` | Proposes dates, or new ones. Asking again before the other side answers replaces the first question. |
| POST | `/api/v1/projects/{pid}/answer` | Answer |
| POST | `/api/v1/projects/{pid}/end` | Before the dates are agreed, either side can step back. After that both must agree, or our team decides. |
| POST | `/api/v1/projects/{pid}/start` | Start |
| POST | `/api/v1/projects/{pid}/updates` | News |
| POST | `/api/v1/projects/{pid}/finish` | The finished work with its proof. It only counts once the client, or our team, confirms it. |
| POST | `/api/v1/projects/{pid}/confirm` | Confirm |
| POST | `/api/v1/projects/{pid}/problem` | Either side can ask our team to look. While we do, the clock stops. |
| POST | `/api/v1/projects/{pid}/paid` | Paid |
| POST | `/api/v1/project-cases/{cid}/reply` | Reply |
| POST | `/api/v1/project-cases/{cid}/appeal` | An Owner can appeal once. This also works while the business is banned. |
| GET | `/api/v1/desk/projects` | Desk |
| GET | `/api/v1/desk/projects/{cid}` | A closed case shows its decision. The job itself can only be read while the case waits for us, and never its price. |
| PUT | `/api/v1/desk/projects/rules` | Set Rules |
| POST | `/api/v1/desk/projects/cases` | For a report about a business that has no job record here, such as a tender that was abandoned. |
| POST | `/api/v1/desk/projects/cases/{cid}/hear` | Asks one side to answer something specific. A hold or a ban is only possible after this. |
| POST | `/api/v1/desk/projects/cases/{cid}/hold` | Only for fraud: no new work while we look. Everything else waits until the business is heard. |
| POST | `/api/v1/desk/projects/cases/{cid}/lift` | Ends a hold once the business has put things right. A ban ends through an appeal or the suspension desk. |
| POST | `/api/v1/desk/projects/cases/{cid}` | Decide |
| POST | `/api/v1/desk/projects/cases/{cid}/second` | A ban needs two people. The second reads the case again and can say no. |
| POST | `/api/v1/desk/projects/cases/{cid}/appeal` | Decide Appeal |

## Push

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/me/push` | Phones |
| PUT | `/api/v1/me/push` | The app calls this when somebody switches notifications on, and each time it opens after that. |
| PATCH | `/api/v1/me/push/{pid}` | Change |
| DELETE | `/api/v1/me/push/{pid}` | Remove |
| POST | `/api/v1/me/push/test` | Sends one notification to every phone of this person, also at night. |

## Readiness

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/readiness` | Usual |
| GET | `/api/v1/organisations/{org}/readiness` | Check |
| GET | `/api/v1/desk/readiness` | All Items |
| POST | `/api/v1/desk/readiness` | Add Item |
| PUT | `/api/v1/desk/readiness/{iid}` | Edit Item |

## Reports

| Method | Address | What it does |
|---|---|---|
| POST | `/api/v1/reports` | Report |
| GET | `/api/v1/reports/mine` | My Reports |

## Requests for quotation

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/rfqs` | Mine |
| POST | `/api/v1/organisations/{org}/rfqs` | Create |
| POST | `/api/v1/rfqs/{rid}/transport` | Starts a second request to transport companies for the same goods. The buyer checks it before sending. |
| PUT | `/api/v1/rfqs/{rid}` | Edit |
| GET | `/api/v1/rfqs/{rid}` | Get |
| POST | `/api/v1/rfqs/{rid}/invitations` | Invite |
| POST | `/api/v1/rfqs/{rid}/publish` | Publish |
| POST | `/api/v1/rfqs/{rid}/cancel` | Cancel |
| GET | `/api/v1/rfqs/{rid}/quotations` | Side-by-side comparison for the buyer. Warns when someone belongs to both sides. |
| POST | `/api/v1/quotations/{qid}/shortlist` | Shortlist |
| POST | `/api/v1/rfqs/{rid}/outcome` | Outcome |
| GET | `/api/v1/rfqs` | Public List |
| GET | `/api/v1/organisations/{org}/quotations` | Supplier View |
| POST | `/api/v1/rfqs/{rid}/questions` | Ask |
| POST | `/api/v1/rfqs/{rid}/questions/{cid}/answer` | Answer |
| POST | `/api/v1/rfqs/{rid}/reply` | Reply |
| PUT | `/api/v1/rfqs/{rid}/quotation` | Quote |
| POST | `/api/v1/quotations/{qid}/withdraw` | Withdraw |

## Research desk

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/research/verification` | Queue |
| POST | `/api/v1/research/verification/{cid}/take` | Take |
| GET | `/api/v1/research/verification/{cid}` | One |
| POST | `/api/v1/research/verification/{cid}/checks` | Add Check |
| POST | `/api/v1/research/verification/{cid}/decide` | Decide |
| GET | `/api/v1/research/opportunities` | Queue |
| POST | `/api/v1/research/opportunities` | Create |
| GET | `/api/v1/research/opportunities/{oid}` | Full |
| PUT | `/api/v1/research/opportunities/{oid}` | Edit |
| POST | `/api/v1/research/opportunities/{oid}/status` | Set Status |
| POST | `/api/v1/research/opportunities/{oid}/checked` | Records that someone opened the source again and nothing changed. |
| GET | `/api/v1/research/sources` | Sources |
| POST | `/api/v1/research/sources` | Add Source |
| PUT | `/api/v1/research/sources/{sid}` | Edit Source |
| GET | `/api/v1/research/sources/{sid}/runs` | Runs |
| POST | `/api/v1/research/sources/{sid}/run` | Run Now |
| GET | `/api/v1/research/reports` | Reports |
| POST | `/api/v1/research/reports/{rid}` | Resolve |

## Results

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/organisations/{org}/results` | Org Results |
| POST | `/api/v1/organisations/{org}/results` | Add Org Result |
| GET | `/api/v1/me/results` | My Results |
| POST | `/api/v1/me/results` | Add My Result |
| DELETE | `/api/v1/results/{rid}` | Drop |
| POST | `/api/v1/results/{rid}/check` | Sharing for a check is a choice. Until then staff cannot see the result. |
| GET | `/api/v1/desk/results` | To Check |
| POST | `/api/v1/desk/results/{rid}` | Decide |
| GET | `/api/v1/results/summary` | Only results whose owner agreed to be counted. Groups smaller than five are hidden. |

## Safety

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/safety/advice` | Advice |
| GET | `/api/v1/desk/safety` | Queue |
| PUT | `/api/v1/desk/safety/organisations/{org}/caution` | A visible caution while staff look into it. Suspension stays a separate, stronger step. |

## Sectors

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/sectors/{code}` | Everything Afrivexis holds about one industry. A part of an industry also shows what its parent says. |
| PUT | `/api/v1/admin/sectors/{sid}/page` | Edit Page |
| GET | `/api/v1/admin/industries` | Everything staff can change about an industry, also what is hidden or late. |
| POST | `/api/v1/admin/industry-facts` | Add Fact |
| PUT | `/api/v1/admin/industry-facts/{fid}` | Change Fact |
| PUT | `/api/v1/admin/sectors/{sid}/needs/{other}` | Link |
| DELETE | `/api/v1/admin/sectors/{sid}/needs/{other}` | Unlink |
| POST | `/api/v1/admin/sectors/{sid}/doors` | Add Tool |
| PUT | `/api/v1/admin/sectors/{sid}/doors/{tid}` | Change Tool |
| DELETE | `/api/v1/admin/sectors/{sid}/doors/{tid}` | Drop Tool |
| GET | `/api/v1/admin/sector-fields` | Fields |
| POST | `/api/v1/admin/sector-fields` | Add Field |
| PUT | `/api/v1/admin/sector-fields/{fid}` | The key and type never change, so answers already given keep their meaning. |

## Showcases

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/showcases` | Showcases |
| GET | `/api/v1/showcases/{slug}` | Showcase |
| GET | `/api/v1/organisations/{org}/showcases` | Mine |
| POST | `/api/v1/organisations/{org}/showcases` | Create |
| GET | `/api/v1/my-showcases/{sid}` | One |
| PUT | `/api/v1/my-showcases/{sid}` | A change to something the public can read, or that a person is checking, makes it a draft again. |
| DELETE | `/api/v1/my-showcases/{sid}` | Pictures that are proof on a job stay on the job. |
| PUT | `/api/v1/my-showcases/{sid}/pictures` | Chooses which pictures from the job may also be public. The others stay private. |
| POST | `/api/v1/my-showcases/{sid}/status` | Move |
| GET | `/api/v1/desk/showcases` | Queue |
| POST | `/api/v1/desk/showcases/{sid}` | Review |

## Staff access

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/admin/staff-invitations` | Invitations |
| POST | `/api/v1/admin/staff-invitations` | Invite |
| POST | `/api/v1/admin/staff-invitations/{iid}/send` | A new link, with seven new days. The old link stops working. |
| POST | `/api/v1/admin/staff-invitations/{iid}/cancel` | Cancel |
| POST | `/api/v1/admin/staff-roles` | Only for people who are on the team already. New people are invited. |
| POST | `/api/v1/admin/staff-roles/{rid}/end` | End Role |
| GET | `/api/v1/admin/access-review` | Every role that has to be looked at again. Access nobody checks is access nobody notices. |
| POST | `/api/v1/admin/staff-roles/{rid}/keep` | Keep Role |
| GET | `/api/v1/admin/roles` | Roles |
| POST | `/api/v1/admin/roles` | Add Role |
| PUT | `/api/v1/admin/roles/{code}` | Edit Role |
| POST | `/api/v1/admin/roles/{code}/retire` | Retire Role |
| GET | `/api/v1/admin/security` | Security |
| PUT | `/api/v1/admin/security` | Set Rules |
| POST | `/api/v1/admin/staff/{uid}/lock` | Closes every staff tool for this person at once and signs them out everywhere. Their roles stay, so unlocking is quick. |
| POST | `/api/v1/admin/staff/{uid}/unlock` | Unlock |
| POST | `/api/v1/admin/staff/{uid}/reset-two-step` | For a colleague who lost their phone. Speak to them first. They set up a new authenticator at the next sign-in. |
| GET | `/api/v1/admin/staff/{uid}/activity` | Activity |

## Stories

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/stories` | Stories |
| GET | `/api/v1/stories/{slug}` | Story |
| GET | `/api/v1/organisations/{org}/stories` | Mine |
| POST | `/api/v1/organisations/{org}/stories` | Create |
| GET | `/api/v1/my-stories/{sid}` | One |
| PUT | `/api/v1/my-stories/{sid}` | A change to something the public can read, or that a person is checking, makes it a draft again. |
| DELETE | `/api/v1/my-stories/{sid}` | Drop |
| POST | `/api/v1/my-stories/{sid}/status` | Move |
| GET | `/api/v1/organisations/{org}/media` | Own Media |
| POST | `/api/v1/organisations/{org}/media/picture` | Add Picture |
| POST | `/api/v1/organisations/{org}/media/video` | Add Video |
| POST | `/api/v1/organisations/{org}/media/upload` | Makes room for one video and answers with the address where the browser sends the file. |
| DELETE | `/api/v1/organisations/{org}/media/{mid}` | Drop Media |
| POST | `/api/v1/organisations/{org}/media/{mid}/again` | For a broken video link that the merchant repaired. It then waits for our team once more. |
| POST | `/api/v1/media/{mid}/played` | Adds one to the merchant's total. We do not keep who watched, and one visitor counts once an hour for each video. |
| GET | `/api/v1/desk/stories` | Queue |
| POST | `/api/v1/desk/stories/{sid}` | Review |
| POST | `/api/v1/desk/media/{mid}` | Shows one picture or video, or deletes it with its files. Staff can also delete one that is already shown. |

## Trade

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/trade` | Overview |
| GET | `/api/v1/trade/rules` | The current rules on one topic. A country also gets the rules that hold everywhere. |
| GET | `/api/v1/trade/route` | Between |
| GET | `/api/v1/desk/trade` | Everything |
| PUT | `/api/v1/desk/trade/areas/{code}` | Change Area |
| PUT | `/api/v1/desk/trade/areas/{code}/countries/{country}` | Change Member |
| DELETE | `/api/v1/desk/trade/areas/{code}/countries/{country}` | Drop Member |
| POST | `/api/v1/desk/trade/rules` | Add Rule |
| PUT | `/api/v1/desk/trade/rules/{rid}` | Change Rule |

## Transport

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/transport` | `from` and `to` are names of places. A carrier that also takes loads back is found in both directions. |
| GET | `/api/v1/transport/rules` | The papers a carrier needs, each with the rule behind it, and the other rules worth knowing. A rule past its check date is left out until a person reads it again. |
| GET | `/api/v1/transport/{tid}` | One |
| GET | `/api/v1/organisations/{org}/transport` | Mine |
| PUT | `/api/v1/organisations/{org}/transport/papers/{code}` | Send Paper |
| POST | `/api/v1/organisations/{org}/transport/services` | Add |
| PUT | `/api/v1/organisations/{org}/transport/services/{tid}` | Change |
| DELETE | `/api/v1/organisations/{org}/transport/services/{tid}` | Drop |
| GET | `/api/v1/desk/transport` | Queue |
| POST | `/api/v1/desk/transport/{pid}` | Review |

## Website

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/site` | One call gives the website and the app all their wording, notices and links. |
| GET | `/api/v1/site/notices` | Notices |
| POST | `/api/v1/site/contact` | Contact |

## Website desk

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/desk/site/fields` | Fields |
| GET | `/api/v1/desk/site/fields/{key}/history` | History |
| POST | `/api/v1/desk/site/fields/{key}` | Propose |
| POST | `/api/v1/desk/site/changes/{cid}/publish` | Publish |
| POST | `/api/v1/desk/site/changes/{cid}/discard` | Discard |
| POST | `/api/v1/desk/site/changes/{cid}/restore` | Puts an earlier value forward again. It follows the same publishing rule as any change. |
| GET | `/api/v1/desk/site/notices` | All Notices |
| POST | `/api/v1/desk/site/notices` | Add Notice |
| POST | `/api/v1/desk/site/notices/{nid}/status` | Notice Status |
| GET | `/api/v1/desk/site/redirects` | Redirects |
| PUT | `/api/v1/desk/site/redirects` | Set Redirect |
| POST | `/api/v1/desk/site/redirects/remove` | Drop Redirect |
| GET | `/api/v1/desk/site/inbox` | Inbox |
| POST | `/api/v1/desk/site/inbox/{mid}` | Handle |

## Whatsapp

| Method | Address | What it does |
|---|---|---|
| GET | `/api/v1/me/whatsapp` | Status |
| DELETE | `/api/v1/me/whatsapp` | Unlink |
| POST | `/api/v1/me/whatsapp/link` | Link |

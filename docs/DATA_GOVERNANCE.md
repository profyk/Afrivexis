# Data governance

## Where notices come from

| Source | Licence | State |
|---|---|---|
| National Treasury eTenders, South Africa | CC BY 4.0 stated, but worded differently in places | Import built and tried, switched off. Get written confirmation before selling plans |
| World Bank procurement notices | CC BY 4.0 | Recorded, import not built |
| Kenya and Ghana portals | Not reviewed | Recorded only. Do not import |
| Researchers | Each entry links to the original page | Working |
| Official bodies | They post their own | Working |
| Members | Reviewed before they appear | Working |

Country growth and investment figures come from the World Bank, each with its year and source.

## Rules

- **Keep the original.** Every import stores the raw record, the time and a fingerprint, apart from the edited version.
- **Show the source.** Each notice has the source, the licence credit and the date of the last check.
- **Say what is missing.** Each source has a public list of known gaps. South African municipalities, for example, don't have to publish on eTenders.
- **Never guess.** An unknown value stays empty. AI is never used to fill a gap.
- **Fresh or labelled.** Closed notices close by themselves. Notices without a check for 14 days go back to the queue.
- **No duplicates.** The importer compares reference numbers and titles, and a person decides unclear cases.
- **Corrections are public.** A notice shows what changed and when.
- **Link to documents.** Tender files stay on the official website.

## A new source

1. Read the terms and save the licence link.
2. Record what the source leaves out.
3. Import into review, not straight to the public.
4. Compare 50 records with the original pages.
5. Another person confirms the source under **Sources** in the admin panel. They open the website, keep the page that shows who runs it, and compare something we show with the original. While only one person can confirm sources, that person may also confirm what they added, and the history says so. A confirmation ends after 3, 6 or 12 months, or when the source changes.
6. Turn on automatic import, and watch failures under Sources.

**The register.** Every website we cite belongs to a source, or stands under "Websites nobody added". A refused source is closed for new notices, news and imports. With the rule "Only publish from confirmed sources" on, a source nobody confirmed is closed too. The rule is off until Profy switches it on. What a member writes about their own offer needs no source, but never comes from a refused one. The public sees the confirmed sources at `/sources`.

## How long personal data is kept

| Data | Time |
|---|---|
| Sent emails | 90 days |
| What someone saved, hid or follows | Until they remove it or delete the account |
| Topics someone chose | Until they change them or delete the account |
| What the feed learned | Fades by half every 30 days. Erased at once on request, when personalising is switched off, and with the account |
| Notifications and assistant questions | 12 months |
| Closed invitations | 90 days |
| Sign-ups that never confirmed an email | 30 days |
| Audit record | 5 years |
| Account | Until deleted by the person |

The worker applies these every hour. Changing them needs a code change and an updated privacy notice.

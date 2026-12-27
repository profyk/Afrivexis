# Architecture

```mermaid
flowchart TB
  subgraph People
    B[Browser] --- P[Phone app]
  end
  B --> V[Website server, Next.js on Vercel]
  B --> A
  P --> A[API, FastAPI on Railway]
  V --> A
  B & P -->|sign in| S[Supabase sign-in]
  A --> D[(Supabase Postgres)]
  W[Worker, same code on Railway] --> D
  N[Feed worker, its own folder on Railway] <--> D
  Q[Match worker, its own folder on Railway] <--> D
  A --> F[Private files]
  W --> R[Resend email] & M[WhatsApp] & X[Expo push] & H[Customers' webhooks]
  W --> T[eTenders and World Bank]
  A --> C[Claude, research assistant]
```

## The main ideas

- **One backend decides.** The website, app and partner API use the same rules. The browser never talks to the database.
- **The database checks again.** Each request runs as a limited database role with the person's identity, and row-level security filters every table. A mistake in one endpoint doesn't open another company's data.
- **Public reads that skip row-level security name their own condition.** Search, public counts and sitemaps run as the system role because it lets the indexes work. Each query asks for public records only, and tests cover it.
- **Slow work waits in the database.** Emails, alerts, webhooks and imports are rows that the worker picks up. A crash loses nothing, and two workers can't do the same job twice. Each record is its own piece of work (`app/batch.py`), so one that fails never stops the others. The job then shows as failed on the System health page, with the reason.
- **Nobody waits for somebody else's slow answer.** While a request waits for Paystack, Anthropic, storage or a video service, it gives its database connection back (`db.away()`). One question to the database may take 20 seconds (`STATEMENT_SECONDS`). When all connections are busy for ten seconds, people get "busy, try again" instead of a page that hangs.
- **The feed worker is a program of its own.** It has its own folder, libraries and release (`services/feed`), and only the database connects it with the rest. It works as the database role `feed_worker`, which can't read names, emails, phone numbers or messages. When it stops, the feed shows the newest posts first.
- **Settings live in the database.** Features, prices, limits, countries, wording and legal documents change without a release.

## Folders

| Folder | What is there |
|---|---|
| `apps/company` | Company website: who Afrivexis is, products, investors, partners and offices. No sign-in |
| `apps/web` | Customer platform: public search, learning and the member area |
| `apps/admin` | Admin panel, for staff only |
| `apps/portal` | Merchant portal: everything for people who post |
| `packages/ui` | What two or more of these four share: colours, forms, sign-in, header, and pages that both the website and the portal show |
| `e2e` | Browser tests that use all three together |
| `apps/mobile` | Phone app |
| `packages/shared` | API client, forms, labels, languages, text reader |
| `services/api` | API, worker, importers, scripts, tests |
| `services/feed` | The feed worker: puts the news feed in order for each person |
| `services/match` | The match worker: finds businesses that fit each other, see [Opportunity intelligence](OPPORTUNITY_INTELLIGENCE.md) |
| `supabase` | Migrations, email templates, first version of each text |

## How far it goes

The design is meant to grow in steps, and nobody should pay for a step before it is needed. **It is not ready for a billion people today.** No system is before it has met real traffic.

### Measured

On 22 December 2026, one API process shared a 4-core test computer with its database and the program that made the requests. The records were made up.

| Page | 500,000 notices | Before the fixes that day |
|---|---|---|
| List, soonest to close | 0.03 s | 2.8 s |
| Search for one word | 0.10 s | 2.0 s |
| Search, best match first | 0.35 s | Not measured |
| Filter by sector | 0.17 s | Not measured |
| Country page | 0.18 s | 2.1 s |
| 16 visitors loading lists without a pause | About 120 answers a second | 3 a second |
| 16 visitors opening one notice without a pause | About 260 to 370 a second | About the same |

With 100,000 companies, the directory took 0.06 seconds and a word search about 0.2 seconds. With 100,000 offers, the match worker compared a new need in 0.02 seconds and a new offer in 0.01 seconds, measured on GitHub on 27 December 2026.

The news feed took about 0.03 seconds with 300,000 open notices, on the first page and on later pages. The slowest case, a country with no notices at all, took 0.26 seconds (24 December 2026).

With 300,000 posts and 20,000 people, the feed worker makes one personal feed in about 0.02 seconds, so one copy that makes three at once should keep up with about 100 people a second. A thousand new posts are read in 1.7 seconds. A person who comes back finds their feed ready, and waits 1.2 seconds at most for a first one.

The staff list of all 500,000 notices takes about one second. These numbers come from a test computer. Repeat them on the real hosting before a big launch.

### Steps

The table assumes 5% of members visit on a day, each opens ten pages, and one tenth of the day's visits fall in the busiest hour. Real figures will differ.

| Members | Pages a second at the busiest hour | What to run | Signal to move on |
|---|---|---|---|
| Up to 100,000 | About 1 to 2 | One API copy, one worker, a small database | Database processor above 60% for an hour |
| 1 million | About 14 | Two or three API copies with `REDIS_URL`, a medium or large database | Connections above 70% of the limit |
| 10 million | About 140 | Five to ten API copies, a large database with a read replica, public pages kept at the edge | Search above half a second |
| 100 million | About 1,400 | Separate search service, public data served mostly from the edge, messages and audit records split by month, a team on call | One region can't hold the load or the law asks for local storage |
| 1 billion | About 14,000 | A separate system per region with shared sign-in and catalogue. This is a new design, not a bigger server | |

Set `DB_POOL_MAX` so that API copies × pool size stays below 70% of the database's connections. Supabase lists 60 direct connections for its smallest paid size and 160 for Large ([compute sizes](https://supabase.com/docs/guides/platform/compute-and-disk)).

### Known limits of today's design

- Request limits are counted in memory until `REDIS_URL` is set. Set it before the second API copy. If Redis stops, each copy counts for itself.
- Public counts are kept for five minutes in each API copy.
- Lists stop at 10,000 results and say "More than 10,000".
- Messages refresh every 20 seconds, not instantly.
- Emails leave at about seven a second, below the limit of [Resend](https://resend.com/docs/api-reference/rate-limit) for one account. Ask them for more before sending to 100,000 members in a day.
- The worker runs each job in one place at a time. Alerts for millions of saved searches will need batches across several workers.
- The database is in one region.

## Where it runs

Recommended: database in Frankfurt and API in Amsterdam, because neither service offers an African region. Check again before creating the projects. Keep both close together, because each page asks the database several questions.

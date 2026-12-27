# Afrivexis

**Connecting Africa to Opportunity.**

Afrivexis brings tenders, funding, jobs, learning, companies and investors together in one place, so businesses, young people and entrepreneurs can find a real chance and act on it. It starts in South Africa and is built to open country by country.

It does not replace official channels. Every official notice links to the original, and people apply through the official process.

| Part | Built with | Runs on |
|---|---|---|
| Company website (`apps/company`), about Afrivexis itself | Next.js | Vercel |
| Customer platform (`apps/web`): search, learning and accounts | Next.js | Vercel |
| Admin panel for staff (`apps/admin`) | Next.js | Vercel |
| Merchant portal (`apps/portal`) | Next.js | Vercel |
| Phone app for Android and iPhone | Expo and React Native | Google Play and App Store |
| Backend and background worker | Python and FastAPI | Railway |
| Feed worker (`services/feed`), which puts the news feed in order for each person | Python | Railway |
| Match worker (`services/match`), which finds businesses that fit each other | Python | Railway |
| Sign-in, database and private files | Supabase | Supabase |
| Email | Resend | Resend |

## Run it on your computer

You need Node 22, pnpm 10, Python 3.13 with [uv](https://docs.astral.sh/uv/), and Docker.

```bash
pnpm install
pnpm db:start                                   # local Supabase. It prints the keys you need next
cp apps/web/.env.example apps/web/.env.local    # fill in the publishable key, then copy the file to apps/admin and apps/portal
cp services/api/.env.example services/api/.env  # fill in the secret key and the JWT secret

cd services/api && uv sync
uv run python -m scripts.demo                   # made-up records, each one named "Demo"
uv run uvicorn app.main:app --reload            # http://localhost:8000/api/docs
uv run python -m app.worker                     # in a second window: email, alerts and closing dates
cd ../feed && uv run python -m feed_worker.worker   # in a third window: the personal news feed. The rest works without it

pnpm web                                        # http://localhost:3000
pnpm company                                    # http://company.localhost:3003
pnpm admin                                      # http://admin.localhost:3001
pnpm portal                                     # http://portal.localhost:3002
pnpm mobile                                     # the app, after copying apps/mobile/.env.example to .env
```

Emails from the local system arrive at http://127.0.0.1:54324. Demo accounts and their password are at the top of `services/api/scripts/demo.py`. The demo script refuses to run against a live system.

## Documents

**Start here:** [Launch steps](docs/LAUNCH.md) · [Known issues](docs/KNOWN_ISSUES.md) · [Roadmap](docs/ROADMAP.md)

| Business | Product | Running it | Technical |
|---|---|---|---|
| [Business model](docs/BUSINESS_MODEL.md) | [Product](docs/PRODUCT_SPEC.md) | [Admin panel and MFA](docs/ADMIN_PANEL_AND_MFA.md) | [Architecture and scale](docs/ARCHITECTURE.md) |
| [Growth](docs/GROWTH.md) | [Workflows](docs/WORKFLOWS.md) | [Regional offices and workforce](docs/REGIONAL_OFFICES_AND_WORKFORCE.md) | [Database](docs/DATABASE.md) |
| [Partnerships](docs/PARTNERSHIPS.md) | [Design system](docs/DESIGN_SYSTEM.md) | [Publishing without code](docs/PUBLISHING.md) | [API](docs/API.md) |
| [Governments and campaigns](docs/GOVERNMENTS_AND_CAMPAIGNS.md) | [Impact measurement](docs/IMPACT_MEASUREMENT.md) | [Operations runbook](docs/OPERATIONS_RUNBOOK.md) | [Integrations](docs/INTEGRATIONS.md) |
| [Investment and due diligence](docs/INVESTMENT_AND_DUE_DILIGENCE.md) | [Verification policy](docs/VERIFICATION_POLICY.md) | [Legal and compliance](docs/LEGAL_AND_COMPLIANCE.md) | [Security](docs/SECURITY.md) |
| | [Data governance](docs/DATA_GOVERNANCE.md) | [Deployment](docs/DEPLOYMENT.md) | [Testing](docs/TESTING.md) · [CI/CD](docs/CI_CD.md) · [Decisions](docs/DECISIONS.md) |

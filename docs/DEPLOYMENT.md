# Deployment

Set up **staging** first, then **production**, each with its own Supabase project, Railway environment and Vercel settings. Never copy real people's data to staging.

## 1. Supabase

1. Create the project. Use a paid plan for production, because it has daily backups. Add point-in-time recovery when losing a day would hurt.
2. Copy the settings of `supabase/config.jsonc`: 12-character passwords, email confirmation, authenticator apps on, the email texts in `supabase/templates`, the website, the admin address, the merchant portal address and `afrivexis://**` as allowed return addresses. The email texts are made from one design: change it in `services/api/scripts/emails.py`, run `uv run python -m scripts.emails`, then copy the files to Supabase again. The email texts use the address a person came from, so a missing return address sends them to the website instead. The website and the portal need `<address>/**`, because Google and Apple return to `/auth/callback`. The sign-up email holds a six-digit code and no link: keep `{{ .Token }}` in it, six digits long, valid for one hour.
3. Set Resend as the SMTP service.
4. Turn off the Data API, or leave only the empty `public` schema.
5. Create two storage buckets: `private`, not public, which takes PDF, PNG, JPEG, WebP, Word and Excel files, and `media`, public, for WebP pictures up to 10 MB only. Add no storage policies. The API is the only one that writes.

## 2. Railway

Create four services from this repository:

| Service | Root folder | Config file |
|---|---|---|
| `api` | `services/api` | `/services/api/railway.json` |
| `worker` | `services/api` | `/services/api/railway.worker.json` |
| `feed` | `services/feed` | `/services/feed/railway.json` |
| `match` | `services/match` | `/services/match/railway.json` |

`match` finds businesses that fit each other. It needs the same settings as `feed`, and only while the switch `business_matching` is on. Under more load, add copies.

`feed` puts the news feed in order for each person. It needs only `DATABASE_URL` (the same value as the others), `ENVIRONMENT`, and `SENTRY_DSN` if you use Sentry. It has no address and no health page: System health in the admin panel shows whether it runs. It can wait. Until it runs, everybody sees the newest posts first.

Give `api` and `worker` the settings listed in `services/api/.env.example`. For live systems, set `ENVIRONMENT`, `TRUST_PROXY=true`, `CORS_ORIGINS` (the platform, the company website, the admin address and the portal address), `ADMIN_URL` (the admin address) and the pooler address as `DATABASE_URL`: the transaction pooler (port 6543) for `api`, `feed` and `match`, and the session pooler (port 5432) for `worker`, which holds locks. The session pooler has few connections, so using it for all four stops new copies from starting. Leave `SUPABASE_JWT_SECRET` empty.

## 3. Vercel

Four apps, four projects. Each has its own code, its own releases and its own settings, so a change to one leaves the others alone. The admin panel is not part of the public website.

| Project | Root folder | For | Address | On Vercel for now |
|---|---|---|---|---|
| `afrivexis-company` | `apps/company` | Everyone who wants to know the company | `afrivexis.com` | `afrivexis-company.vercel.app` |
| `afrivexis` | `apps/web` | Customers: search, learning, accounts | `app.afrivexis.com` | `afrivexis.vercel.app` |
| `afrivexis-portal` | `apps/portal` | Merchants: everyone who posts | `portal.afrivexis.com` | `afrivexis-portal.vercel.app` |
| `afrivexis-admin` | `apps/admin` | Staff | `admin.afrivexis.com` | `afrivexis-admin.vercel.app` |

On `vercel.app` each app works out the other addresses from its own. With your own domain, set `NEXT_PUBLIC_SITE_URL=https://app.afrivexis.com` in all four, and on Railway set `WEB_URL` to the same address, because emails and payments lead to the platform. The other addresses follow from it: `afrivexis.com`, `portal.` and `admin.`. Set `NEXT_PUBLIC_ADMIN_URL`, `NEXT_PUBLIC_PORTAL_URL` and `NEXT_PUBLIC_COMPANY_URL` only to use different names. The backend is `api.afrivexis.com`: add that name to the `api` service on Railway and use it as `NEXT_PUBLIC_API_URL`.

Which address has which page is decided in one place, `packages/ui/src/lib/places.ts`. An old link to a page that moved forwards by itself. **Create the `afrivexis-company` project before the first release with it**, or links to the company pages lead nowhere. A preview release does not know the other two, so its links to them stay inside the preview and lead nowhere. On your own computer they are `admin.localhost:3001` and `portal.localhost:3002`. Each address keeps its own sign-in.

Settings are in the `.env.example` of each app, and are the same for all four. `WEB_SERVER_KEY` must be the same long random text as on Railway. On staging set `NEXT_PUBLIC_INDEX=off`, so search engines stay away. Turn off automatic releases in Vercel and Railway, because GitHub does them in the right order.

The live system is the exception for now. There, Railway and Vercel follow `main` themselves, with Railway's "Wait for CI" on. The last job in `checks.yml` updates the live database once every check has passed, and Railway waits for it. That job needs one secret, `DATABASE_URL`, in the GitHub environment `production`, which only `main` may use, and does nothing without it. Don't also run the Release workflow for production, or the same change goes out twice.

Vercel's free plan allows 100 deployments a day across the whole account, and every push makes four. So `vercel.json` in each app turns off previews for `claude/` branches, and only `main` is deployed. To see one of those branches online, remove that rule on the branch.

The website follows `main` by itself and is private for now: under Settings, Deployment Protection, Vercel Authentication covers all deployments, so only people signed in to the Vercel account can open it. Keep that on until the launch, and turn it off to open the website.

Without the settings the website still opens every public page: lessons, legal texts, help, rules, country figures and open tenders come from `packages/ui/src/saved`, which the [Saved pages](../.github/workflows/saved-pages.yml) workflow refreshes after each change on `main` and every morning. Only what needs an account says "opening soon", messages cannot be sent, and search engines are kept away. Add the four `NEXT_PUBLIC_` addresses and keys and release again to switch the rest on.

## 4. GitHub

Create the environments `staging` and `production`. Add a required reviewer to production. In each one:

- **Secrets:** `DATABASE_URL`, `RAILWAY_TOKEN`, `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID_WEB`, `VERCEL_PROJECT_ID_ADMIN`, `VERCEL_PROJECT_ID_PORTAL`, `VERCEL_PROJECT_ID_COMPANY`, and `EXPO_TOKEN` for the app
- **Variables:** `API_URL`, `SITE_URL`

Then run **Release** under Actions. See [CI/CD](CI_CD.md).

## 5. First start

1. Open `/readyz` on the API. It answers `{"ok": true}`.
2. Two people sign up and turn on two-step sign-in. Run the [first admins script](ADMIN_PANEL_AND_MFA.md#the-first-two-super-admins).
3. Fill in the company details, contact details and legal documents in the admin panel.
4. Follow [Launch steps](LAUNCH.md).

`scripts.demo` fills staging with made-up records when `DEMO_PASSWORD` holds a new secret of at least 16 characters. Turn off sign-up in Supabase while staging is private. In production the script refuses, and that is on purpose.

## 6. The phone app

1. Create accounts with Expo, Google Play and Apple. Apple lists the app under a business name only for a registered organisation with a D-U-N-S number.
2. In `apps/mobile`, run `npx eas-cli init` and commit the project id.
3. Add the four `EXPO_PUBLIC_` settings for each environment in Expo.
4. Run **App release** with `preview`, install it on a cheap Android phone and an iPhone, and walk through it.
5. Fill in the stores' privacy forms from the privacy notice. Both stores ask how to delete an account: in the app, or at `/delete-account` on the website.

## Going back

| Part | How |
|---|---|
| Website | Vercel, choose the previous deployment, Promote |
| API, worker, feed worker and match worker | Railway, choose the previous deployment, Redeploy |
| A feature | Turn it off in the admin panel. This is the fastest way |
| Database | Migrations only add, so the older code keeps working. Restore a backup only for lost data |
| App | Stores can't take back an installed version. Turn the feature off, then send a new version |

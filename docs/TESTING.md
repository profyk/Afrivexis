# Testing

| Command | Where | What it covers |
|---|---|---|
| `uv run pytest` | `services/api` | API, permissions, row-level security, closing dates, matching, webhooks, limits, workers. 1,190 tests, about two minutes. Run them in a terminal without the settings of a running system |
| `uv run pytest` | `services/feed` | The feed worker: reading posts, points, learning, forgetting, groups, what its database role may see. 63 tests, about ten seconds |
| `pnpm --filter @afrivexis/shared test` | anywhere | Forms, languages, CSV, text reader, next steps, sums, countries, the news feed. 49 tests |
| `pnpm e2e` | anywhere, with the local system running | The main journeys and every main page, in all four web apps. 93 tests, about 8 minutes |
| `E2E_OFFLINE_URL=… E2E_OFFLINE_COMPANY_URL=… playwright test offline.spec.ts --no-deps` | `e2e`, with a website built without the `NEXT_PUBLIC_` settings | Every link opens a real page without the backend |
| `pnpm --filter @afrivexis/web lint` and `types` | anywhere | Also for `@afrivexis/admin`, `@afrivexis/portal` and `@afrivexis/mobile` |

Backend tests need the local Supabase. Stop the feed worker first, because two tests check what happens without it. They erase what they find, so they only run against a database on your own computer. Set `TEST_DATABASE_URL` to a second local database to keep your demo records.

Start the feed worker for the browser tests (`uv run python -m feed_worker.worker` in `services/feed`), and the backend with `REQUESTS_PER_SESSION=1200`, and with the stand-in for Paystack: `uv run uvicorn scripts.stand_in_paystack:app --port 8020`, and the three `PAYSTACK_` settings from the top of that file. One signed-in tester opens every admin page faster than the normal limit allows.

## The test version of the app

`EXPO_PUBLIC_DEMO=1` builds the phone app with made-up records inside it. It needs no account, server or connection, keeps changes in memory only, and says on every screen that nothing is real. Normal builds leave this code and its records out.

- **Android file:** the [App test version](../.github/workflows/app-test-version.yml) workflow makes `Afrivexis-Test.apk`. It installs beside the real app under its own name.
- **One web page:** see the first lines of `apps/mobile/demo/one-page.mjs`.
- **Its own test:** `APP_FILE=/tmp/afrivexis-test.html pnpm --filter @afrivexis/e2e phone` walks through the three accounts in light and dark, on a small phone, and checks that words are easy to read and nothing stands past the edge. GitHub runs it on every change.
- **Records:** `apps/mobile/demo/data.json` holds answers of the real backend after `scripts.demo`. When the API changes, read them again.

It shows whether the screens are clear and work on a phone or tablet, in light and dark mode. On an Android phone, **Send me a test** shows a real notification that the phone makes itself. It does **not** test sending from our server, real sign-in, email, search, permissions or speed.

## The tests that matter most

- `test_staff_matrix.py` tries every staff role on every desk, and `e2e/admin.spec.ts` tries it in a browser, with joining by invitation, recovery codes and the help chat.
- `test_invoices.py` checks VAT sums, numbers without gaps, that a sent invoice can't change, and who may open one. `e2e/invoices.spec.ts` sends, pays and downloads one in a browser.
- `test_feed.py` checks the mix of the news feed, that no post comes twice, that hidden or suspended things leave it, and who may publish a headline. `e2e/feed.spec.ts` reads, saves, hides and follows in a browser, also without scripts.
- `test_feed_personal.py` checks that For you works with and without the worker, that people see, erase and switch off what was learned, and that no rule beats their own topics. `services/feed/tests` checks the points themselves, that five people are needed before a group counts, and that the worker can't read names or messages.
- `test_payments.py` checks paying, renewals, refused cards, refunds, disputes, false messages and double payments. `e2e/payments.spec.ts` buys, stops and refunds a plan and pays an invoice in a browser, against the stand-in.
- `test_sales.py` does the same for invoices from merchants to clients: own numbers, own bank details, limits on emails, and no access for our staff.
- `test_push.py` checks that a phone gets nothing after signing out, nothing of the person who used it before, and nothing at night.
- `test_countries.py` opens a merchant account in every African country and checks what a closed one refuses. A journey in `e2e/journeys.spec.ts` does it from Rwanda in a browser.
- `test_sessions.py` tries a stolen password, a device that was signed out and a sign-in service that is down. `e2e/safety.spec.ts` does it in a browser, and also closes an account and sends a stranger to a business's private pages.
- `test_resilience.py` checks that a slow service, a flood, or one bad record never stops the others, and that a new table is not forgotten when someone leaves.
- `test_hardening.py` reads the database's own catalogue, so a new table can't forget the rules.
- `e2e/pages.spec.ts` opens public, member, merchant, organisation and staff pages at 360 (phone), 768 (tablet, in dark mode), 1024 (small laptop) and 1280 pixels (computer), and fails on a sideways scroll, a console error or an accessibility fault that axe can find (WCAG 2.2 AA). It also checks that a choice of light or dark stays.

## Not covered

- The phone app has type checks, lint, builds and a walk through its screens in a browser. It has **not** run on a real phone.
- Nothing has called the real Paystack, Resend, Meta, Expo or Anthropic services. eTenders and the World Bank were imported once from the real services on 22 December 2026.
- Automatic accessibility checks find only part of the problems. Test with a screen reader and with people.
- No outside security test yet.
- Speed was measured on a test computer, see [Architecture](ARCHITECTURE.md#measured).

# Testing

| Command | Where | What it covers |
|---|---|---|
| `uv run pytest` | `services/api` | API, permissions, row-level security, closing dates, matching, webhooks, limits, workers. 334 tests, about 30 seconds |
| `pnpm --filter @afrivexis/shared test` | anywhere | Forms, languages, CSV, text reader. 15 tests |
| `pnpm --filter @afrivexis/web e2e` | anywhere, with the local system running | The twelve journeys and every main page. 20 tests, about 2 minutes |
| `pnpm --filter @afrivexis/web lint` and `types` | anywhere | Also for `@afrivexis/mobile` |

Backend tests need the local Supabase. They erase what they find, so they only run against a database on your own computer. Set `TEST_DATABASE_URL` to a second local database to keep your demo records.

## The tests that matter most

- `test_staff_matrix.py` tries every staff role on every desk.
- `test_hardening.py` reads the database's own catalogue, so a new table can't forget the rules.
- `e2e/pages.spec.ts` opens public, member, organisation and staff pages at 360 and 1280 pixels, and fails on a sideways scroll, a console error or an accessibility fault that axe can find (WCAG 2.2 AA).

## Not covered

- The phone app has type checks, lint, builds and a walk through its screens in a browser. It has **not** run on a real phone.
- Nothing has called the real Resend, Meta or Anthropic services. eTenders and the World Bank were imported once from the real services on 22 December 2026.
- Automatic accessibility checks find only part of the problems. Test with a screen reader and with people.
- No outside security test yet.
- Speed was measured on a test computer, see [Architecture](ARCHITECTURE.md#measured).

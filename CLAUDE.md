# Rules for Claude Code

Afrivexis is written. The work now is to audit, strengthen and complete it, in small steps. Read `README.md`, then the document in `docs/` for the part you change. `docs/DECISIONS.md` says what was decided and by whom.

## Ask Profy first

- A large change to the architecture, a new service or a new dependency with a cost
- Anything that spends money, deploys, changes a live service, opens something to the public or switches a feature on
- A visible redesign, or removing a feature
- Merging a pull request

Never touch Profy's other projects on GitHub, Vercel, Railway or Supabase.

## Keep

- **The stack:** Next.js, Expo, FastAPI, Supabase. No rewrite. Look for what exists before you build: most features are already here.
- **The design** in `docs/DESIGN_SYSTEM.md`: navy and gold, the woven band, light and dark, the same layouts and words. Website colours are in `packages/ui/src/globals.css`, app colours in `apps/mobile/lib/theme.tsx`. Change both together.
- **One backend decides, and the database checks again.** Apps never read the database directly. New tables need row-level security.
- **Honest content:** a source and a date for every fact, no invented people or numbers, and a clear label on whatever nobody has checked.
- **Every country is different.** Do not use a South African rule, currency, tax or register as the default for another country. Put what differs in data.

## Change

- One small change for each branch and pull request, always against `main`. Name branches `claude/...`, so Vercel makes no preview.
- Database changes only add. A new migration needs a higher number than the newest file in `supabase/migrations`. Never edit one that is merged.
- Existing addresses, API answers and installed app versions keep working.
- Each significant change has a test. A change to a screen has pictures from before and after, in light and dark.
- Write a decision about the architecture in `docs/DECISIONS.md`, and correct the documents your change makes wrong.
- Write new code in short, readable lines. Split long lines in a pull request of their own, never mixed with a change in behaviour.
- Texts for people are plain, short sentences.

## Secrets

This repository is public. Never commit a password, key or private address, and never describe an open weakness in a commit, pull request or document. Tell Profy directly.

## Test

`docs/TESTING.md` has every command. GitHub runs all of them on each pull request.

- `pnpm --filter @afrivexis/shared test`
- `pnpm --filter @afrivexis/<web|admin|portal|mobile> types`, and the same with `lint`
- `uv run pytest` in `services/api`, `services/feed` and `services/match`. These **erase the database they use**: only ever a local one.
- `pnpm e2e` with the local system running

Say which tests ran, where, and what failed. Never call something tested on a real phone or a real service when it was not.

# CI/CD

CI checks every change. CD releases it. Both run on GitHub Actions.

## Checks (`checks.yml`), on every push and each Monday

| Group | What it does |
|---|---|
| Website and app | Known weaknesses in libraries, shared code tests, types, lint, Android and iPhone bundles |
| Backend and database | Builds the database from nothing, lint, weaknesses, all backend tests, builds and starts the production image |
| Journeys in a real browser | Starts the whole system with demo records and uses it like a person, at phone and computer width, with accessibility checks |
| No passwords or keys | Scans the full history |

These need no secrets and touch no live system.

## Release (`release.yml`), started by hand

```mermaid
flowchart LR
  A[Choose staging or production] --> B[All checks again] --> C{Second person approves}
  C --> D[Database] --> E[API, worker, feed worker] --> F[Website, admin panel, portal] --> G[Live pages answer]
```

Each step waits for the one before. Production accepts only the `main` branch. If a setting is missing, the release stops first and names it. **This workflow has not run yet**, because the hosting accounts don't exist.

## App release (`app-release.yml`), started by hand

`preview` makes a test file for your own phones. `production` makes store versions. Sending to the stores is a separate tick box.

## Safety

- Actions are pinned to an exact version, and jobs can only read the repository.
- Dependabot proposes updates once they are seven days old. Checks run on each one.
- Protect `main` in GitHub: require a pull request, one approval and the four checks. This is a setting you turn on.

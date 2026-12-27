# The match worker

Finds businesses that fit each other: what one needs and another offers. It is a program of its own, with its own folder and libraries. It uses no outside AI service, so every match can be explained.

It opens no port and no other program calls it. The database is the only contact:

| The backend writes | The worker writes |
|---|---|
| needs and goals (`business_needs`, `business_goals`) | what is ready to compare (`match_needs`, `match_offers`) |
| what changed (`match_queue`, by itself) | who fits and why (`business_matches`) |

When this worker is off, changes wait in the queue. Nobody sees an error.

| File | What it does |
|---|---|
| `words.py` | Turns a title into the thing itself, also from other languages |
| `rules.py` | Counts the points and gives the reasons. No database, so it is easy to test |
| `compare.py` | Takes a change from the queue, finds who may fit, and saves the result |
| `worker.py` | Runs all of it, and reports to System health |

```bash
cd services/match
uv sync
uv run python -m match_worker.worker          # keeps running
uv run python -m match_worker.worker --once   # does everything once and stops
uv run pytest                                 # needs the local database
```

The rules in words, and what people see: [docs/OPPORTUNITY_INTELLIGENCE.md](../../docs/OPPORTUNITY_INTELLIGENCE.md).

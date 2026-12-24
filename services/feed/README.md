# The feed worker

Chooses what each person sees first in the news feed. It is a program of its own, with its own folder and libraries, so that it can run as a separate worker on Railway and be changed without touching the backend. It uses no outside AI service: everything it knows comes from our own records and the rules in this folder.

It opens no port and no other program calls it. The database is the only contact:

| The backend writes | The worker writes |
|---|---|
| what someone did with a post (`feed_signals`) | what each post is about (`feed_index`) |
| whose feed must be made again (`feed_queue`) | what someone likes (`feed_tastes`) |
| what someone was shown (`feed_shown`) | what groups of at least five people like (`feed_crowds`) |
| what our team wants to try out (`feed_tries`) | the finished feeds (`feed_ready`) and strong matches (`feed_notices`) |

When this worker is off, the backend shows the newest posts first. Nobody sees an error.

## The files

| File | What it does |
|---|---|
| `reader.py` | Reads a post by its words and details, and gives it topics, industries and places |
| `posts.py` | Finds new, changed and closed posts |
| `rank.py` | Counts the points of each post for one person. No database, so it is easy to test |
| `lists.py` | Collects what we know about one person and stores the finished feed |
| `learn.py` | Turns opens, saves, shares, follows and hides into likes that fade with time, counts what groups of similar people save, and forgets old records |
| `daily.py` | Finds the few strong matches worth a notice, once a day |
| `worker.py` | Runs all of it, and reports each run to System health |

## Run it

```bash
cd services/feed
uv sync
uv run python -m feed_worker.worker          # keeps running
uv run python -m feed_worker.worker --once   # does everything once and stops
uv run pytest                                # needs the local database
```

How to put it on Railway: [docs/DEPLOYMENT.md](../../docs/DEPLOYMENT.md). How it chooses: [docs/WORKFLOWS.md](../../docs/WORKFLOWS.md).

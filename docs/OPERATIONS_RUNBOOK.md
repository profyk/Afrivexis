# Operations runbook

## Every day

| Look at | Where | Act when |
|---|---|---|
| Notices waiting for a check | Opportunities | Older than one working day |
| Safety reports | Safety | Any marked urgent: within the hour |
| Failed imports, emails and jobs | System health | Any failure |
| Payments that need a person, and disputes | Payments | The same day. A dispute has a last day to answer |
| Messages to us | Inbox | Past the due date |

Each week: stale notices, expiring verifications, the audit record and the budget of WhatsApp and AI. Each month: restore a backup into a test project and time it. Each quarter: review staff roles, and call every support number in the lesson "When life is heavy" and in Website wording, Shape your future. A wrong number there can cost a life.

## Watch from outside

Use an uptime service on `/readyz` for the API and on the home page. Alert two people.

## When something breaks

1. **Say it.** Publish a notice on the site: what is affected and when you will write again.
2. **Stop the harm.** Turn the feature off in the admin panel.
3. **Go back** to the previous release if the trouble began with one, see [Deployment](DEPLOYMENT.md#going-back).
4. **Find the cause.** Each error has a request number that people can read to you. Search Railway's log for it.
5. **Write it down** within three days: what happened, why, and what changes.

| Sign | Likely cause | First step |
|---|---|---|
| `/readyz` fails | Database down or too many connections | Supabase status page, then lower `DB_POOL_MAX` or the number of copies |
| Many people get "busy, try again" | All database connections are in use, or one question is slow | Database processor and slow queries in Supabase, then the API log for the request number |
| Everyone is asked to sign in again and again | The API can't read `auth.sessions`, or uses another Supabase project than the website | Compare `SUPABASE_URL` in Railway and Vercel |
| Everyone gets "too many requests" | `WEB_SERVER_KEY` differs between Vercel and Railway | Make them the same |
| No emails | Worker stopped, or Resend refused | System health, worker log, Resend dashboard |
| Members paid, but their plan did not start | Worker stopped, or the Paystack key or message secret is wrong | Payments, open one, "Ask Paystack again". The worker also asks by itself |
| The feed shows the newest posts first for everybody | Feed worker stopped, or `feed_personal` is off | News feed, How it chooses, then the log of the service `feed`. Nobody sees an error, so it can wait until morning |
| No alerts | Worker stopped | Restart the worker. It continues where it stopped |
| Closed notices still listed as open | Can't happen by design | Check the server clock and report it |
| Tender import fails | The source changed or is down | Turn off the import, add notices by hand, tell visitors on the source page |
| Staff can't sign in | Lost second factor | Recovery case, two staff members |

## A leak of personal data

1. Close the hole and keep the logs.
2. Record an incident under **Legal and compliance** at once.
3. Work out whose data, what kind and how many.
4. Tell the Information Regulator through its portal and the people affected, as soon as reasonably possible. Your lawyer checks the text.
5. Change any key that may have been seen.

## A fake tender

Suspend the notice, add a public caution, tell everyone who saved it, tell the real buyer through its official number, and keep the evidence for the police.

## A wrong notice

Correct it with a reason. The history shows the change and people who saved it get a message. If the closing time was wrong, tell them the same hour.

## Backups

Supabase makes daily backups on paid plans. Files in storage are not part of the database backup, so copy the `private` bucket to another place each week once uploads are on. The goal at launch is to lose at most one day and be back within four hours. Test it before promising it.

## Keys

Change each key once a year, and at once when someone with access leaves. Order: make the new key, set it in Railway and Vercel, release, then remove the old one.

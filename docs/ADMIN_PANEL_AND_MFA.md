# Admin panel and two-step sign-in

The admin panel has its own address: `admin.` before the website's name, for example `admin.afrivexis.com`, and `afrivexis-admin.vercel.app` until the domain is bought. The website never shows it: `/admin` there only leads to that address. Staff sign in at the admin address, apart from any sign-in on the website, and nobody can join there. With `ADMIN_URL` set, the backend also refuses staff requests that come from any other website. Anyone who is not staff sees "page not found". Staff see only the desks their role allows, and the backend checks the permission again on every request.

## Desks

| Group | What is there |
|---|---|
| Research | Opportunities, sources and imports, corrections |
| Checks | Jobs and cases, sites and finished work, company verification, due diligence, safety reports, reviews of mentors, events and campaigns |
| Website | Pages, lessons and legal documents, website wording and notices, languages, sectors |
| Members | People, organisations, official bodies, messages to us, partnerships |
| Our team | Regional offices, workforce and roles, tasks, announcements |
| Set-up | Features, plans and prices, sponsored placements, countries, readiness items |
| Control | Legal and compliance, audit record, system health, impact figures |

## Who can do what

| Role | In short |
|---|---|
| Super Admin | Settings, prices, features, staff, offices, legal publishing |
| Regional manager | Runs one office and its team, sees only the countries the office covers |
| Researcher | Adds notices, sources and research. Can't publish own work |
| Reviewer | Checks and publishes, decides verification |
| Content editor | Pages, lessons, wording and sectors. Sends for review |
| Legal and compliance | Legal documents, privacy requests, incidents |
| Due diligence analyst | Checks investors and businesses |
| Moderator | Handles reports and suspends |
| Support | Helps people, handles appeals, asks for access |
| Partnerships manager | Builds and tracks partnerships |
| Auditor | Reads the audit record |

A Super Admin has **no** research, moderation or due diligence casework by default, so running the platform and checking content stay with different people. The other Super Admin can give someone an extra role.

## Rules that can't be skipped

- At least two Super Admins. Removing the second-last one is refused.
- One Super Admin proposes a new Super Admin and another approves.
- Staff use a separate account that belongs to no customer organisation.
- Nobody changes their own roles.
- Serious actions ask for a reason, and some ask the person to confirm their sign-in from the last 15 minutes.
- Staff can't open an organisation's private records unless its Owner approves.
- The audit record can't be edited or deleted by any request.

## Two-step sign-in

Staff must use an authenticator app. Without a second step in the current session, staff tools refuse to answer. Members can turn it on under Security, on the website and in the app. Text message codes are not offered because a phone number can be taken over.

**Lost phone.** Support opens a recovery case, confirms identity in a separate way, and a second person approves. The factor is then removed and the person is told by email.

## The first two Super Admins

1. Both people sign up on the live website, confirm their email and turn on two-step sign-in.
2. Someone with access to Railway runs, once: `python -m scripts.first_admins first@example.com second@example.com`

The script refuses to run when a Super Admin already exists.

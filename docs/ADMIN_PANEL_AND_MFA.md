# Admin panel and two-step sign-in

The admin panel has its own address: `admin.` before the website's name, for example `admin.afrivexis.com`, and `afrivexis-admin.vercel.app` until the domain is bought. The website never shows it: `/admin` there only leads to that address. Staff sign in at the admin address, apart from any sign-in on the website, and nobody can join there. With `ADMIN_URL` set, the backend also refuses staff requests that come from any other website. Anyone who is not staff sees "page not found". Staff see only the desks their role allows, and the backend checks the permission again on every request.

## Desks

A person sees only the desks their role opens. A page or an address outside the role answers "page not found".

| Group | What is there |
|---|---|
| Help desk | Questions and chats, contact messages |
| Research | Opportunities, sources and imports, reported problems |
| Checks | Finds and inventions, transport papers, farm papers, mining, oil and gas papers and adverts, jobs and cases, sites and finished work, company verification, due diligence, safety reports, mentors, campaigns |
| Members | People, organisations, cases and appeals, official bodies, partnerships |
| Money | Money overview, plans and prices, sponsored places |
| Offices and team | Africa by region, offices, workforce, tasks, announcements |
| Admin access | Invitations and access, roles, sign-in security |
| Website and email | Pages, minerals guide, gaps to fill, wording, notices, languages, email design |
| Law and control | Trade rules, legal and compliance, audit record |
| Set-up | Features, sectors, countries, readiness items, system health |

## Who can do what

There is **one owner**, who is the only Super Admin. The database refuses a second one, and nobody can be invited to that role.

| Role | In short |
|---|---|
| Owner and Super Admin | Everything on this list, and the only one who changes roles and access |
| Chief Executive (CEO) | Results, money, offices, team and publishing. Not private contact details, security settings or roles |
| Operations manager | Daily work in every office |
| Regional manager, Country manager | One office and its team, in that office's countries only |
| People manager (HR) | Staff records and offices |
| Finance manager | Plans, prices, subscriptions, invoices and payment questions |
| Support manager, Support | The help desk. No money, no staff tools |
| Researcher | Adds notices, sources and research. Can't publish own work |
| Reviewer | Checks and publishes, decides verification |
| Trade rules officer | Country and trade rules, each with its official source |
| Moderator | Reports of abuse, suspensions |
| Due diligence analyst | Checks investors and businesses |
| Legal and compliance, Privacy officer | Legal documents, privacy requests, incidents |
| Government relations, Partnerships manager, Sponsorship and sales | Public bodies, partners, sponsored places |
| Content editor, Communications | Pages and lessons, wording, news and email design |
| Technical support | System health and sign-in security. No member records |
| Auditor | Reads the audit record |

Under **Roles** the owner can make a new role, change what a role opens, and read why an area is limited and which law it follows. Some permissions belong to the owner only and can't be put in a role.

## How a limit is kept

1. The menu shows only what the role opens.
2. The API checks the permission on every request, and the region where the permission is regional.
3. The database checks again with row-level security.

`test_staff_matrix.py` tries every role on every staff address, and `e2e/admin.spec.ts` does it in a browser.

## Joining

Nobody can sign up as staff.

1. The owner sends an invitation under **Invitations and access**: work email, role, office and an end date if the job is temporary. Invite the CEO first.
2. The person opens the link in the email, makes a password and turns on two-step sign-in.
3. They save ten recovery codes. The panel opens after that.

An invitation works once and expires. It can be sent again or withdrawn. Only the owner can invite at the start. To let the CEO invite others, the owner adds that permission to the CEO role. The CEO can then only give roles that open nothing the CEO can't open.

## Rules that can't be skipped

- An admin account is only for running Afrivexis. It can't join or open a business, apply, buy, invest, message members or pay for a plan. The API refuses it, and the database refuses it as a member of any business. Staff who also have a business use a second account with another email address.
- A role opens only its own tools, also for somebody who calls the API directly. The API checks the permission on every request, the database checks it again for money records, and a staff tool that forgets to ask gives nothing back.
- Nobody changes their own roles.
- The person who wrote a notice can't publish it, not even the owner. Publishing needs a second person.
- Serious actions ask for a reason, and some ask the person to confirm their sign-in from the last 15 minutes.
- Staff can't open an organisation's private records unless its Owner approves.
- The panel signs a person out after a time without use, and after a longest session. The owner sets both under **Sign-in security**.
- The audit record can't be edited or deleted by any request.

## Two-step sign-in

Staff must use an authenticator app. Without a second step in the current session, staff tools refuse to answer. Members can turn it on under Security, on the website and in the app. Text message codes are not offered because a phone number can be taken over.

**Lost phone.** Use a recovery code at `/recover`, or a second phone if one was added. Without either, the owner resets a staff member under **Sign-in security**. Members ask the help desk: identity is confirmed in a separate way and a second person approves. The person is always told by email.

## The owner

Someone with access to the server's database address runs these. Each one is written to the audit record.

| When | Command |
|---|---|
| Once, at the start | `python -m scripts.owner set you@example.com` |
| The owner lost the phone and all codes | `python -m scripts.owner recover you@example.com` |
| Ownership moves to someone else | `python -m scripts.owner transfer you@example.com new@example.com` |

Before `set`, sign up on the website, confirm the email address and turn on two-step sign-in. Afterwards make recovery codes and keep them on paper in a safe place. With one owner there is no second person who can open the panel, so these codes matter.

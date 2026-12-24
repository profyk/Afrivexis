# Security

## What we protect, and from whom

| Risk | Protection |
|---|---|
| One company reads another's data | Permission check in the API, then row-level security in the database. Tests try to cross every border |
| Stolen password | Two-step sign-in, a list of devices, sign-out everywhere, limits on attempts, fresh sign-in for serious actions |
| A staff member misuses access | Invitation only, one owner, small roles that open nothing else, office borders, sign-out after a time without use, a second person for serious decisions, Owner approval for private records, a record nobody can edit |
| Fake tenders and scams | Source link on every notice, human checks, automatic cautions, reports, public warnings |
| Harmful files | File type check, virus scan, private storage, links that expire. Uploads stay off without a scanner |
| Pictures and videos from members | Each picture is read and drawn again, so the original file, its hidden details and the place it was taken are never kept. A person looks before the public does. Videos stay with YouTube, Vimeo or Mux and load only after a press |
| Script in a page | Strict content security policy with a one-time code, simple formatting only |
| Someone pretends to have paid | Paystack's messages need a signature, and we ask Paystack itself about every payment before a plan starts. Amount and currency must match. Card numbers never reach us, and the token of a saved card is out of reach for every member and every page |
| Webhooks aimed at our own systems | Only public https addresses, checked again at the moment of sending |
| False events from providers | Signature and time are checked, repeats are ignored |
| Flooding | Limits per session, per address and per action, and a limit on body size |
| Tricking the assistant | It reads only public pages and what the person may see, can't take actions and shows its sources |
| A weak library | Checks on every change and each week, updates wait seven days |
| Leaked keys | Secret scan of the whole history on every change, keys only in the hosting services |

## Sign-in

Supabase holds passwords. The API checks the token's signature, issuer, audience and expiry. The website keeps the session in cookies, and the phone app keeps it in the phone's keychain.

The website, the merchant portal and the admin panel have separate addresses, so each has its own cookies. A fault on the public website can't use the session of a staff member, and with `ADMIN_URL` set the API refuses staff requests that a browser sends from any other address. Search engines are kept away from the portal and the admin panel.

Recovery codes are stored only as hashes, work once and are limited in tries. A person who chats without an account gets a private key for that chat, kept in their own browser. Answers about private chats and invitations are never kept by a shared cache.

## One owner

One owner means no second person can misuse full control, and also that nobody else can step in. Lower that risk: recovery codes on paper in a safe place, a second phone, and a sealed note for the person who should take over, with who holds access to the server. `scripts.owner` is the last way back in, so protect the server account as well as the owner's account.

## Review on 22 December 2026

Checked by the build itself, not by an outside company.

| Finding | Result |
|---|---|
| Refused answers could be kept by a shared cache for 30 seconds | Fixed. Only good public answers may be kept |
| A sender could leave out the body length and pass the size check | Fixed. What arrives is counted |
| The list of API addresses was public on live systems | Fixed. Off on live systems |
| Two weak build libraries in the phone app's tools | Replaced |
| Reviewers could not see waiting company checks | Fixed, with a test |
| Phone networks share an address and could hit one limit | Fixed. Separate limits per session |
| Tables without row-level security, open storage, functions with an unsafe path | None found |
| Keys in the code | None found |

**Before launch, have an independent tester try to break in,** above all across organisations, files and staff tools. Repeat it every year and after large changes.

## The database address is powerful

`DATABASE_URL` can read everything, because the API needs it to switch roles. Keep it only in Railway and in the protected GitHub environment. Change it at once if anyone sees it.

## Reporting a weakness

Set up an address such as security@ on your domain before launch, and publish it on the contact page. Thank people, answer within two working days and never threaten someone who reports in good faith.

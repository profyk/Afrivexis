# Opportunity intelligence

A plan, written on 27 December 2026 after reading the code, and approved by Profy the same day. It answers phase 0 and phase 1 of the master prompt.

**State:** steps 1 to 4 are built for the merchant portal and the phone app, and the staff page of step 8, behind the switch `business_matching`, which is off.

**The idea:** a business says what it has, what it needs and what it wants to achieve. Afrivexis finds the businesses that fit, tells both sides why, and lets them decide to talk. A farmer in Nigeria who needs fertiliser hears about a fertiliser company in South Africa that delivers there, and the company hears about the farmer.

## What exists and what is missing

| Part of the prompt | Today | Missing |
|---|---|---|
| 3 Profiles | What a business does, its industries, countries, languages, size, papers. Products and services in words. One person can have an account too | **Needs and goals.** Amounts, minimum order and delivery time as separate fields. Who sees each part |
| 4 Engine | Matching of a company with tenders, with reasons. A separate worker orders the news feed | Matching of one business with another. One place that runs all of it |
| 5 Products, buyers, transport | Product search, requests for prices with amounts, farm produce, transport services, African trade rules | A request in one sentence. Automatic suggestions in both directions |
| 6 Sources | A list of sources with permission, licence and time of reading. South African tenders come in by themselves | Labels for how sure a fact is, on every match |
| 7 Reasons | "Fits", "does not fit" and "unknown" for tenders and investors | The same for businesses. Dismiss, save and "this was wrong" |
| 8 Investors | Pages, checks on both sides, matching, introductions, pitch decks | Nothing large. It is **off** until a lawyer confirms the rules |
| 9 Trust | Five levels, each check with source, date and end. Appeals, scam warnings, reports | Clearer names for "partly checked" and "waiting". Automatic company registers cost money |
| 10 Connections | Ask, accept, decline, then messages. A limit on requests | The steps after that: in discussion, negotiating, won, lost. Blocking a whole business, not only a person |
| 11 Plans | Plans, limits and prices that staff change, Paystack payments, invoices, refunds. **Off** | Limits counted per month, a page that shows what is used. Prices need a decision |
| 12, 13 Dashboards | Home screens for merchants and investors, a full admin panel, system health | Matches on the home screens. Match quality and cost for staff |
| 14 to 17 Technique, safety, tests | One backend decides, the database checks again, queues, audit, browser tests | Tests for each new journey |

**So we add to what is there.** Sign-in, roles, messages, payments and checks are not built again.

Three facts limit the result, whatever we build:

1. **Matches need members.** The service can only introduce businesses that joined. It starts to be useful with a few hundred that filled in their needs.
2. **Farm produce and transport can be advertised only by South African businesses today**, because each country needs its own legal rules read first. A farmer in Nigeria can still join, say what the farm needs, and be matched as a buyer.
3. **File upload is off** until a virus scanner runs, so catalogues come later.

## How a match is made

1. A business adds needs and goals. Each need has a kind, words, an industry and, if known, amount, unit, country of delivery, budget and date.
2. The worker compares each new or changed need with what others offer, and each new offer with open needs. Nothing is compared twice without a change.
3. Fixed rules decide, so every match can be explained:

| Compared | Points |
|---|---|
| The product or service itself | 40 |
| Can it reach the country | 20 |
| Industry, also through the links between industries that we already keep | 15 |
| Amount, minimum order and budget, when both are known | 15 |
| Date and delivery time | 5 |
| Goals that fit, such as "sell in West Africa" | 5 |

4. Unknown is not a no. The match says what to ask. A clear conflict, such as "does not deliver there", stops the match.
5. **Close match** and **worth a look** are kept apart.
6. Payment, sponsoring and the level of checks never add points. The level stands beside the match.

Each fact carries one label: **Checked by us**, **Said by the business**, **From an official source**, **Our estimate** or **Unknown**. We never say that somebody wants to buy unless they wrote it or an official notice does.

## What people see and control

- Each need and goal is **public**, **only for matches** or **private**. "Only for matches" is the start. Private ones are never compared.
- Before both agree, the other side sees the business name, country, level of checks and the facts that fit. Never a phone number, email address or budget.
- One message a day at most, with the five best new matches. No message without a match. People can choose weekly or off.
- A dismissed match never comes back, unless the need itself changes.
- Nobody outside Afrivexis gets a message from us in a member's name.

## Data

Only additions. Existing records stay as they are.

| Table | Holds |
|---|---|
| `business_needs` | One need, who sees it, its state and its end date. Needs older than 90 days ask "still true?" |
| `business_goals` | Goals from a list, with country and own words |
| `match_settings` | How often a business wants to hear about matches |
| `business_matches`, `match_feedback` | The need, the business and offer, points, reasons with labels, version of the rules, what each side did and said |
| `connections`, new column | The match it came from |
| `deal_stages` | The step from contacted to won or lost. Each side keeps its own, and the other never sees it |
| `organisation_blocks` | A business that another business does not want to hear from |
| `match_words` | Words that mean the same, also in French, Portuguese and Swahili |
| `match_queue`, `match_offers`, `match_needs` | The worker's own: what changed, and what is ready to compare |

Products already had a minimum order, days to deliver and countries served. The form did not ask African sellers for the days, or services for their countries, and now it does. Counting use a month comes with step 7.

New addresses: `/organisations/{id}/needs`, `/goals`, `/matches`, `/deals` and `/blocks`. The staff page uses `/admin/matching`. A new switch, `business_matching`, starts **off**.

**One program does the matching.** `services/match` has its own folder, libraries and release, like the feed worker. Profy asked for this on 27 December 2026, so that it can grow and fail alone. It works as the database role `match_worker`, which can't read people, email addresses, phone numbers, messages, files or payments.

**How it grows:**

- A change puts one line in a queue. Only that change is compared, through an index on words, never everything with everything.
- Several copies take lines from the same queue. When one stops, another takes over its line after two minutes.
- One change compares 2,000 records at most, and one need keeps about 100 matches, so a popular word can't slow down everybody else.
- A record that fails waits longer each time and holds up nobody. System health shows it.
- Everything is read again once a day, because papers and dates end without a change. What people see is checked again each time they look.

## Steps

Each is one or more small pull requests with tests, and leaves Afrivexis working.

| Step | Result | Waits for |
|---|---|---|
| 1 | Needs, goals and amounts, in the portal, the app and on the public page | |
| 2 | Matching between businesses, reasons, the daily message, dismiss and feedback | |
| 3 | Ask to connect from a match, steps up to won or lost, block a business | |
| 4 | Buyers from official notices, also in other languages, transport for a load, suppliers for a request | |
| 5 | Write a request in one sentence, and check the form it fills in | A yes to paid AI |
| 6 | Investors in the same list | The lawyer |
| 7 | Monthly limits and a page with what is used | Prices |
| 8 | Staff page: quality of matches, complaints, cost | |
| 9 | Full test with the journeys of the prompt, speed and safety | |

| 10 | Local first, then Africa, then abroad: how far to look for each need, and the results in that order | Built |
| 10b | Plan a project: one sentence becomes a list, a guide and introductions | Built |
| 11 | Machines: facts such as make, model, year, hours and new or used, and an estimate of the full cost to the door | Step 10 |
| 12 | Bring in the first sellers from abroad, led by what members ask for and nobody offers | The price for sellers abroad, and a person to call them |
| 13 | Medicine between licensed companies only | A lawyer, and Profy's yes to change today's rule |
| Later | Property. Left out for now by Profy on 27 December 2026 | |

To undo a step, switch `business_matching` off. The tables can stay.

## More than an answer

People ask a search engine or an AI assistant and get words. Here they get an answer, a guide, and the real companies, goods and people that get the job done. Every new part of matching has to pass that test. (Profy, 27 December 2026)

**Plan a project.** Somebody won a job, here or anywhere else, or wants to start something. They write one sentence. We show the list of what such a project usually needs, they untick, add, choose to buy or hire, and fill in amounts. Each line becomes a need, so the same rules apply: Africa first, reasons, no private details. They tick the companies they want, at most ten at once, and each is asked by itself. Messages open when a company accepts.

- The lists are ours, in `services/api/app/supply_lists.json`. No AI writes them, and we never suggest an amount: that is for the plans and the engineer.
- A company in the same town comes first, when both sides wrote the town. We don't know distances and don't claim them.
- The name of a project stays with the business. Companies see what is asked from them, and not who else was asked.
- `/project` and a page for each kind of project are open to everyone, and so is the advice for a first big job. The companies are for members.

**Found through search engines and AI assistants.** Public pages are open to all of them, and `/llms.txt` tells an assistant which page answers which question. Pages of members stay closed. An assistant that learned from a page may repeat it without a link, and we accept that so that people find us. All of this starts when the website opens to the public.

## Buying from abroad

A business says what it needs. We look in its own country, then in the rest of Africa, then in the 50 or so countries outside Africa where checked sellers may already join, such as Germany, China, the United States and Singapore.

**What is there already.** Sellers abroad can join, pass a company check and show products. A person looks at each product. African suppliers come first in the product search, and buyers write first. Matching puts African suppliers first.

**How far to look** is a choice on each need: *my country*, *Africa*, or *Africa first, then abroad*, which is the start. This is built. Sellers abroad appear when nobody in Africa fits well, under their own heading that says so. A buyer can open them at any time, because some machines are not made in Africa. A local dealer of a foreign make counts as local: it has parts and mechanics nearby.

**Machines first.** Make, model, year, hours worked, new, rebuilt or used, warranty, where parts and service are. For a used machine: serial number, pictures and an inspection report by an independent company. The buyer sees an estimate of price, freight, duty and VAT, with what is not known, and the papers for the country.

| Country | Before the machine is shipped |
|---|---|
| South Africa | Register as an importer with SARS. Used and rebuilt goods generally need an ITAC permit first |
| Kenya | A certificate of conformity from an inspector appointed by KEBS |
| Others | Added one by one, each with its official source |

**Medicine stays refused** until a lawyer agrees to a closed area. There, only a company with a confirmed licence could see or offer it, never the public. In South Africa an importer or wholesaler needs a licence under section 22C(1)(b) of the Medicines Act. Hospital beds, scanners and laboratory machines can come before that, after a person has looked at each.

**The first sellers.** Without sellers this is an empty shop. Our team already sees the needs that nobody fits. Those decide who to call: local dealers of known makes first, then makers abroad, with chambers of commerce as the door. A seller abroad may see how many businesses look for something and in which country, never who.

**Money.** The seller abroad pays for a plan. Payment never changes the order. Afrivexis does not hold the purchase money. It explains safe ways to pay, such as a letter of credit, and never paying everything before an inspection.

**Go on with step 11 only if** 20 members have asked for machines and 10 sellers with real stock have joined.

## Property and vehicles (later)

Someone says "a house near the beach in Kenya or Cape Town, up to one million dollars". Afrivexis shows homes that fit, with pictures and the reasons, and connects the buyer to the agent.

**What is new.** A home is one of a kind, so it is matched by facts and not by words: country, town, near the sea, kind (home, land, shop, warehouse, office, farm), buy or rent, bedrooms, size, price and form of ownership. A budget in dollars is compared with a price in another currency at the official rate of a named day, marked as an estimate. A private person can also have such a need. Today only a business can.

**Who may advertise.** Only agents, developers and owners we have checked, one country at a time.

| Country | What we check | What the buyer is told |
|---|---|---|
| South Africa | A valid Fidelity Fund certificate | People from abroad can buy. They keep proof of the money they bring in, and usually borrow at most about half the price |
| Kenya | Registration and this year's practising certificate from the Estate Agents Registration Board | Someone who is not a citizen can only lease land, for at most 99 years. The rules for land near the beach still need a Kenyan lawyer |

A lawyer in each country confirms these before the first advert.

**Rules**
- Pictures come from the advertiser, who confirms the right to use them. We never copy them from other websites.
- An advert ends after 30 days unless the agent confirms that the home is still available.
- No deposits, rent or purchase money go through Afrivexis. The buyer is told never to pay before a visit and a lawyer's check of the owner.
- The budget stays private. The agent sees only that the home is within it, and no contact details before the buyer agrees.
- The same picture or address from two advertisers goes to our team first.

**Order.** Business property first (warehouses, farms, factories, shops), then homes in South Africa, then Kenya. Trucks, tractors and other vehicles for work belong to the machines above.

**Go on only if** ten checked agents in one city bring 200 real adverts. An empty property page would harm trust.

## Risks

| Risk | What we do |
|---|---|
| Few members, so few matches | Say so honestly, and show official notices beside them |
| Fraud across borders | Level of checks on every match, scam warnings, limits on requests, "never pay first" advice, report and block |
| Too many messages | One a day, five matches, easy to switch off |
| Goods that are not allowed | The same list of forbidden goods as for products and requests |
| Personal data across borders | Only business facts are compared. Privacy notice changes before the switch goes on, after a lawyer reads it |
| Cost of AI | Off at first. Later a monthly limit in rand, and matching works without it |

## Decisions for Profy

| Question | Suggestion | Needed before |
|---|---|---|
| Who can be matched? | Everyone with a confirmed email address or phone number. To write first to another country, the registration must be checked | Step 2 |
| Who hears about a match? | Both sides on the same day | Step 2 |
| How often? | Once a day at most, five matches | Step 2 |
| Paid AI? | Not for matching. Only to turn a sentence into a form, with a monthly limit | Step 5 |
| Prices? | The prompt says R299 and R799. The plans now say R99 and R399. Keep today's until ten business owners were asked | Step 7 |

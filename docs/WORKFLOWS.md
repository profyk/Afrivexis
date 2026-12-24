# Workflows

## A notice, from source to alert

```mermaid
flowchart LR
  A[Official source, member or researcher] --> B[Under review]
  B -->|a second person checks the original| C[Published with date of check]
  B -->|problem found| R[Returned with a reason]
  C --> D[Search, matches and alerts]
  C -->|closing time passes| E[Closed]
  C -->|report or change| B
```

Imported notices that nobody has checked appear as "Unverified lead". With `second_person_review` on, nobody publishes their own entry. A confirmed official body can post its own notices directly, and each must link to that body's own website.

## Joining

**People** join on the website or in the app: name, email, password, country, 18 or older and the terms. We send a six-digit code, and the account exists only after it is typed. Then come interests, which can be skipped, and the links to the app stores ("Coming soon" until staff fill in the links under Website text, Phone app).

**Merchants and investors** choose "Sell or invest" on the website and join in the portal, in five steps: about you, your email, your business, what you do, check and open. The answers about the business are kept on the device, so they can stop and go on later. Proof for the checks is asked for afterwards.

**Countries.** Everyone chooses their own country from a list with flags, or types a part of its name. Older and local names work too, such as Swaziland or Ivory Coast. A business says where it is: any African country, the province where we know the provinces, and the town. Under **Countries** in the admin panel each has a status:

| Status | Meaning |
|---|---|
| Open to join | People and businesses can join, post general offers and be found. This is the start for every country |
| Full service | We also know its rules and official sources. Today that is South Africa |
| Closed for now | No new merchant accounts. The accounts that exist stay |

Offers that need legal papers follow their own lists, see transport, farming and mining below. The portal tells a merchant what is open in their country while they join.

Someone who leaves before typing the code gets a new one when they sign in. With Google or Apple there is no code when they have confirmed the address, but everyone still gives their age and accepts the terms. Staff join by invitation only. An institution can start straight away, labelled "Institution not confirmed" until staff approve it.

## Posting as a merchant

Everyone who posts has a merchant account: one person, an informal or registered business, or an institution. In the data it is an organisation, and its categories are the company types.

1. Open the account in the merchant portal: name, who it is for, categories.
2. Choose Post something. What fits the categories comes first, and only what the person's role allows is shown.
3. For an opportunity, say if it is the merchant's own offer or a notice from somebody else. Somebody else's notice needs the link to the original. A government body always links to its official notice.
4. A person on our team looks at it. The merchant gets a message when it is live, or the reason why not.
5. The public page says who posted it, and if they are checked. People answer there, or the way the merchant wrote.
6. My posts shows every post, its status and the answers waiting. A change sends the post back to our team. Closing it takes it off the public list.

### Pictures, videos, tutorials and news

- **Pictures and videos** go on the merchant's page, a product, an opportunity or a story. A picture is a JPG, PNG or WebP. A video is a link to the merchant's own YouTube or Vimeo channel. Uploading is built but switched off, see [Integrations](INTEGRATIONS.md).
- **Results.** Merchants see how often each video was played and how many connection requests came from people who had just watched it. We never keep who watched. Anyone signed in can report a video.
- **Tutorials** teach and never sell. **News** links to where it comes from. A **business update** is about the merchant, and carries the label "Advertisement" when it promotes something.
- **The automatic check** runs before a person looks. It is free, sends no picture to anyone and never approves or refuses a picture. It puts a warning on: a copy of another merchant's picture or video, something our team refused before, scam words in the description or video title, a merchant with a caution or three refusals in 30 days, and a picture that is dark, blurred or one plain colour. Items with a warning come first in the list. It can't see what a picture shows, so nudity, violence, children and ID papers are for the person to find.
- **Video links** must play. One that is private, deleted or closed to other websites is refused when it is added. Public ones are asked again about once a week. One that stopped playing is taken down and the merchant is told. After repairing it, the merchant presses Check again and our team looks once more.
- A person with the right to publish looks at everything first, under Tutorials, news and pictures in the admin panel. Nobody can approve for their own organisation. A change to a story makes it a draft again.
- What we refuse is deleted with its files, and the merchant reads why.
- With low data on, pictures wait for a press and show their size. Uploaded videos then play in a small size.

Mentor pages, ideas and group messages belong to the person, so they need no merchant account.

## The news feed

- **It fills itself.** New tenders, funding, jobs, harvests, products, transport, finished work, merchant news, events and lessons are there as soon as they are public on their own page. Nothing is copied, so what is sold, closed, hidden or suspended leaves at once.
- **It stays mixed.** Newest first, but each post of one kind makes the next of that kind wait longer. A morning with 200 new tenders does not push out one harvest. A merchant has two posts on a page, and the rest is counted under the last one. Lessons do not age: each day starts with another one.
- **Nobody pays for a higher place.** Offers say "For sale", adverts say "Advertisement" or "Sponsored by". One sponsor can have a separate box on the first page, once Sponsored places is switched on.
- **Three views.** Everything, For you (chosen for this person, see below), and Following. Someone who is signed in starts with For you. A post says why it is there.
- **What people can do.** Save, share, follow a merchant, hide one post or a whole merchant. There are no public comments. Followers get one message a day at most, after 07:00 South African time.
- **Merchants** see how many people follow them, never who.
- **News from outside.** Staff add the headline, who published it, one or two sentences of their own, and the link. Never the article or its pictures. Someone else opens the link and publishes it (Features, `second_person_review`). It stays 21 days. A change makes it a draft again.
- **Taking a post out.** News feed in the admin panel, In the feed now, Take out, with a reason. The post's own page stays open. It can be put back.

### How For you chooses

No outside service is involved. The feed worker (`services/feed`) follows our own rules, and each rule can be read, tested and changed.

1. **It reads every post once.** Words and details give it topics, industries, a country and a province. "Solar pumps for a village school" is about clean energy, water, schools and rural business.
2. **People choose.** Topics are asked when someone joins, and can be changed under **My news feed** at any time. The country, province and industries come from the profile.
3. **It learns.** Opening a post counts a little, saving, sharing and following count more, hiding counts against. Everything fades by half in 30 days. Posts about health, belief or origin teach it nothing.
4. **It learns from similar people.** When at least five people with the same province, topic or industry save the same post, others like them see it sooner. Fewer than five never count, so nobody can guess who it was.
5. **It counts points** for each reason and puts the most points first. Posts of one kind or one merchant take turns. Every sixth place goes to something different, so people also see chances they did not ask for.
6. **It says why.** "Why am I seeing this?" under More lists the reasons.
7. **People stay in charge.** They see what the feed learned, erase one thing or everything, or switch it off. Off means newest first, and what was learned is erased.
8. **A strong match** can become one notice a day at most. People switch it off under Notifications.

**Our team** opens News feed, **How it chooses**: the points for each reason, for everyone or for one country or province, the topics and their words, and a try-out with a made-up person that counts out every point. Every change needs a reason and is kept. The topics someone chose must always count more than what the feed learned, and the panel refuses anything else. There is no number for payment. Nobody on our team can open a real person's feed.

When the worker is off, For you shows the newest posts of the person's country and industries. The switch `feed_personal` does the same for everybody at once.

## Selling to Africa from outside

1. The seller signs up in the merchant portal, chooses "outside Africa" and a country that is open for selling.
2. The portal page Sell to Africa shows what is left to do: company page, checks, plan, products.
3. A reviewer does the four checks in the [Verification policy](VERIFICATION_POLICY.md).
4. The seller adds products: price or "ask for a price", new or used, smallest order, delivery countries and time, warranty and spare parts.
5. A person reviews each product in the admin panel under Offers to check. Nobody can approve for their own organisation. A change to the words, price or delivery sends it back.
6. Products from African suppliers come first in the product search, then sellers from outside Africa with a label. A page from outside also shows African suppliers of something similar.
7. The buyer reads what to check before importing, then writes to the seller. The seller can't write first.
8. Buyer and seller agree the contract, payment and delivery directly. Afrivexis never holds the money.

A seller from outside Africa can't post tenders, jobs or news, ask for quotations, or answer a request unless the buyer allowed it.

The switch `international_sellers` stops all of this at once. African suppliers keep their products.

## Industries

An industry is a row in `sectors`. Every industry gets the same page: companies, open work, products, funding, investors, what Africa needs, the industries it depends on, the law and the frauds. Nothing on the page is written in code.

1. **Add one:** admin panel, **Industries**, Add an industry. Then write its page and choose its group. A part of an industry takes the group of its parent.
2. **Doors** lead to a page of Afrivexis made for that industry, such as Find transport. A door opens only while its feature is on, and never leads to another website.
3. **Industry facts** hold needs, trade, laws and frauds. Each has an official source and a day to read it again. After that day it is hidden by itself. The tab "To read again" lists what is due in two weeks.
4. **Registers:** a licence question can name its official register, and buyers see "Look it up" beside the number.

The switch `industry_guides` hides facts and links. `sector_pages` hides the pages.

### Offers that a person looks at first

Health and finance are marked "Our team looks at every offer". Their products and services wait under **Offers to check**, with what to look for, and wait again after each change. It counts for every offer of a company that chose such an industry, so picking another industry for one product does not skip it. Switching it on for an industry holds back every offer that nobody looked at yet.

Medicine is never sold. `app/medicine.py` refuses clear cases while the seller types, and the person refuses the rest. Words can't catch everything, so buyers can report an offer.

Changing a warning or this check needs the permission `rules.manage`. Changing the introduction needs `taxonomy.edit`.

## Transport companies

1. A transport company opens a merchant account and chooses Transport. Its portal page **Transport services** shows what is left to do.
2. It adds a service and says what kind it is: truck, train, aircraft, ship, freight forwarder, customs clearing agent, warehouse, port services, airport services or aircraft repair. The first four have a route. The others work at one place, and forwarders and clearing agents name the countries they serve. It agrees to the rules for transport companies: safe equipment, rest for workers, pay and conditions from the agreement that covers the workers, and freedom to join a union.
3. The page then asks only for the papers that this work needs. Each one shows the law or labour agreement behind it, with the official source. The company answers in words and a number, or says why a paper does not apply.
4. A reviewer confirms each paper with the office that gave it, under **Transport papers** in the admin panel, and writes down where and until when. Nobody can approve for their own organisation.
5. The service is public only while every needed paper is confirmed and the company page is published. When one paper ends, only the services that need it leave the search.
6. Thirty days before a paper ends, the company gets a reminder. A renewal waits beside the paper that is still valid.
7. Clients search under **Find transport** by kind of service, route, kind of load, weight or country, read which papers were confirmed, and write to the company. They agree the contract and pay directly.

**Borders.** Trucks and trains stay within Africa. Air and sea routes may start or end in any country on our list, as long as one end is in Africa. A flight inside the country and a flight across a border each need their own licence. A page about a route between two African countries links to what the African trade agreements say. Aircraft may carry people by charter only: single tickets are not sold here.

The public page **Rules for transport companies** lists the papers and the rules. The words live in the trade rules with the topic `transport`, so staff change them under Trade rules, and a rule past its check date is hidden until a person reads it again. We name unions and agreements only to say which rules hold, never as support for a company.

A country without a list of papers stays closed: add its rows to `transport_requirements` after a person has read its law. Today that is South Africa only: its companies can go anywhere, but a company from another country waits until its own rules are in. The switch `transport` turns all of this off at once.

## Farmers

Switch: `farming`. South Africa only, until a person has read the law of another country and added its rows to `farm_requirements`.

1. A farmer, or a group of farms that sells together, opens a merchant account and chooses Farmer. Registration is not needed to start.
2. Under **Harvests and animals** it says what it sells, how much, how often, from when until when, the nearest town and who moves it. It agrees to the rules for farmers. Two short answers make its page public.
3. Vegetables, fruit, grain, nuts, eggs, live birds, honey, plants, wool and feed show at once. Cattle, sheep, goats, pigs, meat, dairy and prepared food show only while every paper in `farm_requirements` is confirmed. The papers, the staff desk **Farm papers** and the reminders are the same code as for transport, in `app/papers.py`.
4. Words such as organic, free range or grass-fed need the name of the system behind them. We show it as the farmer's own words.
5. One tap says that something is sold out, how much is left, or that the animals are still healthy. An advert for cattle, sheep, goats or pigs leaves the search when the owner has not confirmed their health for 30 days. We remind on day 25. Everything leaves the search after its last day, with a reminder three days before.
6. Buyers search under **Buy from farmers**. What is ready first comes first, so a small farm is not pushed down. They write to the farm, agree the terms and pay it directly.
7. The farmer sees open requests from buyers of farm products, finds a truck, and sends an invoice from the same page.

We show the nearest town and never the place of the farm, because animals and equipment get stolen. The words of the law live in the trade rules with the topics `farming` and `farm_help`. The column `produce` says which kinds a rule is about, and an empty list means all. A rule past its check date is hidden until a person reads it again.

## Mining, oil and gas

Switch: `extractives`. South Africa only, until a person has read the law of another country and added its rows to `extractives_requirements`.

1. A company opens a merchant account and chooses Mining, or Oil and gas.
2. Under **Mining, oil and gas** it adds one advert for each kind of work. The first answer decides the other questions and the papers. It agrees to the rules for this work.
3. It sends each paper. The steps, the staff desk and the reminders are the same code as for transport and farming, in `app/papers.py`.
4. In the admin panel, under **Mining, oil and gas**, a reviewer confirms the papers, and then reads the advert. The approve button is there only when every paper is confirmed.
5. The advert is public while every paper is confirmed, the advert is approved and the company page is public. A change of words, goods or place takes it down until a reviewer has read it again.
6. Buyers search under **Mining, oil and gas** by industry, kind of work, mineral or fuel, and province. Each page shows which papers were confirmed and what to check before paying. Buyers write to the company, agree the terms and pay it directly.

The page **Rules for mining, oil and gas** holds the papers, the law, how to become a supplier to a mine, and the common frauds. The words live in the trade rules with the topics `extractives`, `extractives_help` and `extractives_fraud`. A rule past its check date is hidden until a person reads it again.

Goods that nobody may offer are in `app/forbidden.py`. To protect another form, call `refuse(field, *texts)` there. Transport adverts use `refuse_unless_carried`: a carrier may say that it moves gold or explosives with its permit, but may not sell them.

## African trade rules

1. A supplier says where a product is made, where it delivers, and which certificate of origin it can give.
2. The product page groups those countries by agreement: the customs union (SACU), then SADC, then the African Continental Free Trade Area (AfCFTA). When two countries share several, the first of these is shown. A country without one is named too.
3. Goods made outside Africa get no African agreement, even when an African company sells them. The page says so.
4. Anyone can check two countries on the page `/trade`.
5. Staff with `rules.manage` keep the rules under Trade rules in the admin panel. Every change needs the official page, a note and a day to look again, at most a year ahead.
6. Two weeks before that day they get a message. After that day the rule is no longer shown until somebody checks it.

The rules live in `trade_areas`, `trade_area_members` and `trade_rules`. The switch is `trade_rules`.

First sources, read on 23 December 2026: the [Department of Trade, Industry and Competition briefing of 17 November 2026](https://www.thedtic.gov.za/wp-content/uploads/PC-Trade-Status-Trade-Relations-Negotiations.-17-Nov-2026.pdf), [SARS on SACU](https://www.sars.gov.za/legal-counsel/international-treaties-agreements/trade-agreements/sacu/), the [AfCFTA rules of origin](https://au-afcfta.org/wp-content/uploads/2024/02/EN-UPDATED-ANNEX-2-JAN-2024.pdf), the [SADC guide](https://www.sadc.int/sites/default/files/2021-08/3._Rules_of_Origin__Exporters_Guide_Manual.pdf) and, for part of the AfCFTA country list, [tralac](https://www.tralac.org/resources/by-region/cfta.html).

## Gaps to fill, and money skills

Our lead quote is "If you consume it, produce it". It stands on the home page and on `/gaps`, and staff change it under Website wording (`home.quote` and `home.quote_text`).

1. A gap is something people buy from abroad, sell raw or still go without. Its page shows the figures, what somebody could make, the jobs it needs, how to start small, what can go wrong, the rules, and money to start with.
2. It links to suppliers, tenders, funding and rules that are already on Afrivexis, and to a small sum that works out how many sales a month a business needs. What people type there stays on their screen.
3. A signed-in member can keep a gap as a private idea and work it out in Ideas.
4. Staff with `gaps.edit` write gaps and facts under Gaps to fill in the admin panel. Only people who may publish pages put a gap on the website or change one that is already there.
5. Every fact needs an official page, a note on what was checked and a day to look again, at most a year ahead. Two weeks before that day staff get a message. After it the fact is hidden, and a gap without a current figure leaves the website.
6. An estimate is always called one. We never promise a profit and never say what somebody will earn.

The page `/money` groups the money lessons: manage, run a business, save and invest. The lessons teach how money works. They never name a product to buy, because that would be financial advice, which needs a licence.

The gaps live in `gaps` and `gap_facts`, and the switch is `gaps`. The first trade figures are from the United Nations trade database for 2025, read on 23 December 2026.

## Quotations

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Open: publish
  Open --> Closed: closing time
  Open --> Cancelled
  Closed --> Awarded: buyer records choice and reason
  Closed --> NoAward
```

Buyers can shortlist while a request is open, and can choose only after it closes, so each supplier gets the same time. Suppliers never see each other's quotations. Contracts and payment happen outside Afrivexis.

## Jobs, from won to finished

```mermaid
stateDiagram-v2
  [*] --> Won: quotation chosen, bid marked as won, or job recorded
  Won --> Agreed: both sides accept the dates and the rules
  Agreed --> InProgress: work starts
  InProgress --> Checking: finished, with proof
  Checking --> InProgress: sent back with a reason and a date
  Checking --> Confirmed: client or our team confirms
  InProgress --> Ended: both sides or our team end it
```

- Official tenders are awarded outside Afrivexis, so we know a winner only when the business or the client says so. A choice made on a request for quotations opens the job by itself.
- Proof is a description with pictures, or the number of a signed paper. Pictures alone never finish a job: the client confirms, or our team does when the client is not here or stays silent for 10 days.
- Late work: a reminder on the first day, a written warning after 7 days, a case after 14. No new quotations while a job is that late. The days are changed in the admin panel under Jobs and cases.
- A person decides each case after asking for the other side. The answers are nothing, a warning, a stop on new work, or a ban. A ban needs a second person. Fraud can stop new work at once. An appeal goes to somebody who took no part.
- A ban also stops the owners from opening another merchant account. Clients are held to the same rules.
- Staff open a job only while it has a case, and never see the price.
- A company page counts confirmed, on-time and unfinished jobs. Jobs between businesses that share people never count.

### Sites and finished work

Merchants show factories, roads under construction and completed work under Sites and finished work. "Finish confirmed" appears only when the page comes from a confirmed job. The client is named only with the client's agreement. Staff check each page and picture first.

## Company verification

The company asks for a level and lists evidence. A reviewer records each check, its source and an expiry date, then decides. The level drops by itself when the checks expire. A refusal can be appealed, and another person handles the appeal.

## Investor introduction

Both sides pass due diligence, the business asks, the investor accepts, then both see contact details. See [Investment and due diligence](INVESTMENT_AND_DUE_DILIGENCE.md).

## Website wording and legal documents

Edit, preview, send for review, approve, publish now or at a set time. Every version is kept and can be restored. See [Publishing without code](PUBLISHING.md).

## Report, correction and scam

Anyone can report a page or message. Staff see urgent reports first, act, record the reason and tell the reporter the outcome. Three separate reports mark a case as urgent. The sender of a flagged message is not accused: the reader gets a caution.

## Help desk and chat

People ask from the Help page or the chat button on the website and in the merchant portal, with or without an account. Each question gets a number, a team and a time by which we aim to answer. Payment questions go to finance, privacy questions to the privacy team, and each team sees only its own. An office sees only its countries. Staff can answer, leave a note only the team sees, pass a question on, or close it. The person gets an email with the answer and can rate the help. Someone without an account opens the chat again from the private link in that email.

The chat always says it is Afrivexis support, shows our hours, and never asks for a password or a payment.

## Inviting an admin

Invite, accept, password, two-step sign-in, recovery codes, in. See [Admin panel](ADMIN_PANEL_AND_MFA.md#joining).

## Access to private records by support

Support asks with a reason. The organisation's Owner allows it for 60 minutes or refuses. Every look is recorded, and the Owner can read that record.

## Invoices from Afrivexis

Afrivexis sends these to merchants and members for paid plans and paid services. For invoices from a merchant to its own client, see the next part.

1. **Before the first one:** the owner fills in the registered company name, registration number, address and bank account under **Invoices, Company and bank details**, and sets VAT with the prices. Until then a draft can be made and looked at, but not sent. Nothing is filled in for you.
2. **Draft:** a finance manager makes one by hand, or with "Make invoice" beside a plan holder. A draft can be changed or deleted.
3. **Sent:** it gets the next number (`AFX-2026-00001`, no gaps), goes out by email with the PDF, and appears in the merchant portal or the member's account. From then on nobody can change or delete it, and the database refuses it too.
4. **Paid:** the member pays online, and the invoice is marked by itself. Or by bank transfer with the invoice number as reference: then staff record the date and how it was paid. The member gets an email.
5. **Wrong or refunded:** a credit note with its own number (`AFX-CN-2026-00001`) corrects all or part of it. For an online payment, staff refund it under **Payments**, which makes the credit note too. Otherwise the refund is made at the bank.

The heading is "Tax invoice" with VAT shown only when Afrivexis is registered for VAT. Otherwise it is "Invoice", with a line that says no VAT is charged.

Only the owner, the CEO and the finance manager can open the invoice desk. Only the owner can change the bank details, after signing in again, and gets a security email about it. In an organisation, only people who may see its plan can open its invoices.

Once plans are on sale, a worker makes the renewal invoices each hour. Anything unclear stays a draft for a person to check.

## Paying online

Members and merchants pay Afrivexis for plans and invoices on the page of Paystack. We never see a card number. Money between merchants and their clients never passes through us.

1. **Choose:** on the page **Plan**, a member picks a plan, a month or a year, and whether the next payments come from the card. The full price with VAT and what happens after it stand above the button. In an organisation, only people who look after its payments can buy.
2. **Pay:** by card, or from the bank when the card isn't kept. The plan starts when Paystack confirms the payment to our backend, never because a browser says so.
3. **Renew:** the same amount as last time, never more. A year's plan gets an email 14 days before. If the card is refused, we tell the member and try again after 1, 2 and 3 days. People who pay by hand get an invoice and a reminder.
4. **Not paid:** seven days after the due date the plan ends, the invoice is cancelled with a credit note, and the member owes nothing.
5. **Stop:** any time, on the same page. The plan works until the paid time is over.
6. **Money back:** within seven days of buying, the member takes all of it back without asking us. Later refunds are decided by staff, up to one year after the payment.
7. **Something doesn't match**, for example a second payment for one invoice: the money is recorded and shown under **Payments, Need a person**. Staff refund it, or solve it with a reason.

A member who asks the bank for the money back opens a dispute. Staff see the last day to answer, and answer in Paystack. The phone app shows no prices or buy buttons, because of the rules of the app stores.

## Invoices from merchants to their clients

The merchant is the seller. The invoice carries its own name, VAT and bank details, and the client pays it directly. Afrivexis never holds the money.

1. **Once:** an Owner or someone with the Finance role fills in the details under **Invoices to clients, Your details**. A change of bank account needs a fresh sign-in, and every Owner hears about it.
2. **Make one:** choose a client, or start from an agreed job. Each line can be normal, zero-rated or exempt when the merchant is registered for VAT. The finished invoice shows before anything is sent.
3. **Send it:** by email with the PDF, or download the PDF and share it yourself. It then gets the merchant's next number and can't change.
4. **Paid:** record one or more payments. A reminder can go out at most once in three days.
5. **Wrong:** make a credit note for all or part of it.

**Against false invoices:** we email invoices only for a business that passed the company check (level 1 or higher), in its checked name, and at most 50 a day. The email says who sent it, that we don't hold the money, and how to tell us. The PDF download has no such limit.

**A client on Afrivexis** also sees the invoice under **From suppliers**, but only for a job whose dates both sides agreed. It can report the invoice from there.

**Privacy:** our staff can't open these invoices. Support sees a list of them only while an Owner allows it, for 60 minutes. When a merchant closes its organisation, we delete them, except the copy a client on Afrivexis received.

## Deleting an account

"Delete now" or "in 30 days". The worker removes personal data and keeps only what the law or safety needs, without the name. A sole Owner first appoints another Owner or closes the organisation.

## Minerals guide

Switch: `minerals`. The first version lives in `supabase/content/minerals.json`, and `scripts/content_to_sql.py` turns it into the first records. Without the backend, the guide opens from the saved pages like every other public page. After launch, staff change the words and places under **Minerals guide**. The law for finders, small miners and inventors is under Trade rules, with the topics `minerals_find`, `minerals_start` and `invention`. The three lessons are under Pages.

The photos are from the Smithsonian National Museum of Natural History, released for everybody to use (CC0). Each one links to its record in the museum. A new photo needs a licence that we can show.

## Credit for finds and inventions

Switch: `credit`. Permission for staff: `credit.handle`, limited to their countries.

1. A person writes what they found, invented or know, with photos. It is a draft that only they can see.
2. They send it. The words can't change after that. The API writes the first dated step and works out a SHA-256 fingerprint over the exact text and the photos. The database refuses any change to a step. The fingerprint also goes out by email.
3. Everything added later is a new step that holds the fingerprint of the step before.
4. Staff see a list without content. Opening a report is written in the audit record, and the person sees the day. The exact place stays hidden from staff unless the person allows it.
5. Staff answer with the office, museum or adviser that can help. They never promise money, a patent, a right to a mineral or that the person was the first. When a report shows danger or a crime, they ask the compliance officer first.
6. The person can ask for public credit with a separate text. For an invention without a patent application they first confirm that telling the world can end their chance of one. For old knowledge they confirm that the community agrees. Everybody who is named is 18 or older.
7. Staff approve it and write what they checked. The person can take it down at once, or remove the whole report with its proof.

Anybody who has the reference and the fingerprint can check them under **Check a proof**. The answer is a date, never the content.

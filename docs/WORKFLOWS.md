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

## Selling to Africa from outside

1. The seller signs up in the merchant portal, chooses "outside Africa" and a country that is open for selling.
2. The portal page Sell to Africa shows what is left to do: company page, checks, plan, products.
3. A reviewer does the four checks in the [Verification policy](VERIFICATION_POLICY.md).
4. The seller adds products: price or "ask for a price", new or used, smallest order, delivery countries and time, warranty and spare parts.
5. A person reviews each product in the admin panel under Products from abroad. Nobody can approve for their own organisation. A change to the words, price or delivery sends it back.
6. Products from African suppliers come first in the product search, then sellers from outside Africa with a label. A page from outside also shows African suppliers of something similar.
7. The buyer reads what to check before importing, then writes to the seller. The seller can't write first.
8. Buyer and seller agree the contract, payment and delivery directly. Afrivexis never holds the money.

A seller from outside Africa can't post tenders, jobs or news, ask for quotations, or answer a request unless the buyer allowed it.

The switch `international_sellers` stops all of this at once. African suppliers keep their products.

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

Afrivexis sends these to merchants and members for paid plans and paid services. Merchants can't make invoices for their own clients here yet.

1. **Before the first one:** the owner fills in the registered company name, registration number, address and bank account under **Invoices, Company and bank details**, and sets VAT with the prices. Until then a draft can be made and looked at, but not sent. Nothing is filled in for you.
2. **Draft:** a finance manager makes one by hand, or with "Make invoice" beside a plan holder. A draft can be changed or deleted.
3. **Sent:** it gets the next number (`AFX-2026-00001`, no gaps), goes out by email with the PDF, and appears in the merchant portal or the member's account. From then on nobody can change or delete it, and the database refuses it too.
4. **Paid:** the member pays by bank transfer with the invoice number as reference. Staff record the date and how it was paid, and the member gets an email.
5. **Wrong or refunded:** a credit note with its own number (`AFX-CN-2026-00001`) corrects all or part of it. The refund itself is made at the bank.

The heading is "Tax invoice" with VAT shown only when Afrivexis is registered for VAT. Otherwise it is "Invoice", with a line that says no VAT is charged.

Only the owner, the CEO and the finance manager can open the invoice desk. Only the owner can change the bank details, after signing in again, and gets a security email about it. In an organisation, only people who may see its plan can open its invoices.

Once plans are on sale and paid through a provider, a worker makes the renewal invoices each hour. Anything unclear stays a draft for a person to check.

## Deleting an account

"Delete now" or "in 30 days". The worker removes personal data and keeps only what the law or safety needs, without the name. A sole Owner first appoints another Owner or closes the organisation.

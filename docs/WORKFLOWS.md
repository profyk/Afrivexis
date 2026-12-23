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

Sign up with email, name, country, 18 or older and the terms. Confirm the email. Set interests. A merchant account can be opened at once. An institution can start straight away, labelled "Institution not confirmed" until staff approve it.

## Posting as a merchant

Everyone who posts has a merchant account: one person, an informal or registered business, or an institution. In the data it is an organisation, and its categories are the company types.

1. Open the account in the merchant portal: name, who it is for, categories.
2. Choose Post something. What fits the categories comes first, and only what the person's role allows is shown.
3. For an opportunity, say if it is the merchant's own offer or a notice from somebody else. Somebody else's notice needs the link to the original. A government body always links to its official notice.
4. A person on our team looks at it. The merchant gets a message when it is live, or the reason why not.
5. The public page says who posted it, and if they are checked. People answer there, or the way the merchant wrote.
6. My posts shows every post, its status and the answers waiting. A change sends the post back to our team. Closing it takes it off the public list.

### Pictures, videos, tutorials and news

- **Pictures and videos** go on the merchant's page, a product, an opportunity or a story. A picture is a JPG, PNG or WebP. A video is a YouTube or Vimeo link, or an upload when Mux is connected and the merchant has a paid plan. The upload waits when the connection drops and goes on from the same place.
- **Results.** Merchants see how often each video was played and how many connection requests came from people who had just watched it. We never keep who watched. Anyone signed in can report a video.
- **Tutorials** teach and never sell. **News** links to where it comes from. A **business update** is about the merchant, and carries the label "Advertisement" when it promotes something.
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

## Company verification

The company asks for a level and lists evidence. A reviewer records each check, its source and an expiry date, then decides. The level drops by itself when the checks expire. A refusal can be appealed, and another person handles the appeal.

## Investor introduction

Both sides pass due diligence, the business asks, the investor accepts, then both see contact details. See [Investment and due diligence](INVESTMENT_AND_DUE_DILIGENCE.md).

## Website wording and legal documents

Edit, preview, send for review, approve, publish now or at a set time. Every version is kept and can be restored. See [Publishing without code](PUBLISHING.md).

## Report, correction and scam

Anyone can report a page or message. Staff see urgent reports first, act, record the reason and tell the reporter the outcome. Three separate reports mark a case as urgent. The sender of a flagged message is not accused: the reader gets a caution.

## Access to private records by support

Support asks with a reason. The organisation's Owner allows it for 60 minutes or refuses. Every look is recorded, and the Owner can read that record.

## Deleting an account

"Delete now" or "in 30 days". The worker removes personal data and keeps only what the law or safety needs, without the name. A sole Owner first appoints another Owner or closes the organisation.

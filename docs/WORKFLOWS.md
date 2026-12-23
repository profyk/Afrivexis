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

Mentor pages, ideas and group messages belong to the person, so they need no merchant account.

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

# Governments, official notices and campaigns

## Official bodies

Afrivexis adds visibility. The government website, gazette or portal stays the official source, and applications go through the official process.

1. A representative creates the organisation and asks to be confirmed as an official body.
2. Staff confirm the person and the body's own web domains.
3. The body posts tenders, grants, scholarships, jobs and development projects by form, by CSV file or by API.
4. Each notice must link to a page on one of the confirmed domains. Other links are refused.
5. Notices carry the label "Official notice". A change or cancellation shows at once and alerts everyone who saved it.

This service is free for official bodies.

**API:** `POST /api/partner/v1/notices` and `POST /api/partner/v1/notices/cancel`, with an API key that has the `notices:write` permission. The body's own reference number prevents duplicates. See [API](API.md).

## Money and business campaigns

Banks, insurers and others can sponsor lessons on saving, credit, bookkeeping or starting a business.

- Staff review every campaign before it is public. A live campaign has to be taken down before it can change, and then it is reviewed again.
- The sponsor's name is on every page.
- Teaching comes first. A product offer sits in its own labelled box and never inside a lesson.
- No promise of approval, returns or "guaranteed" credit.
- The sponsor sees totals. It sees a person's details only if that person asks to be contacted.
- Small groups are hidden in reports, so nobody can be picked out.

**Before the first bank campaign,** ask a lawyer how South African financial advertising rules apply and which licence details must be shown. This is in the compliance register.

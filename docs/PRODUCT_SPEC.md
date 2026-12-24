# Product

**Purpose:** help businesses, young people and entrepreneurs, and support African growth and investment.

**Not part of it:** a shop or checkout, a logistics operator, a bank or lender, a holder of investment money, a procurement authority, a promise of a tender, job or funding, or legal, tax and financial advice.

## Who it serves

| Person | Main things they can do |
|---|---|
| Visitor | Search and read opportunities, companies, guides, lessons, sectors and countries |
| Young person or first-time founder | Follow ten steps from idea to business, take lessons, find learnerships, funding and mentors |
| Merchant: anyone who posts, a business or one person | Open an account with one or more categories, post from one place, follow answers in My posts |
| Business owner and team | Company page, matches, tender readiness, bids, quotations, team roles, results |
| Buyer | Find suppliers, ask for quotations, compare them side by side, record a decision |
| Seller from outside Africa | After stricter checks and with a plan, show machinery and products, and answer African buyers |
| Investor, incubator or accelerator | Edit and publish its own page, pass checks, receive introductions |
| Government or official body | Post notices that always link to its own official page |
| Bank or other sponsor | Run labelled education campaigns after staff review |
| Institution | Programmes and cohorts with consented progress |
| Afrivexis staff | Admin panel, by role and by regional office |

## What is in it

| Area | Switch | State at first release |
|---|---|---|
| Opportunities, saved searches, alerts, reports of errors | `opportunities` | On |
| Company pages, directory, verification | `companies` | On |
| Products from African suppliers, and from checked sellers outside Africa | `companies`, `international_sellers` | On. Staff look at each product from abroad first |
| Transport companies advertise by road, rail, air and sea, with forwarding, customs clearing, storage, port and airport services. Their legal papers are checked | `transport` | On. South African companies only, on routes to any country on our list. People travel by charter flight only |
| Farmers sell harvests and animals, with papers checked for livestock, meat, dairy and prepared food | `farming` | On. South African farms only |
| Mining, oil and gas companies advertise minerals, fuel, gas, equipment and services, after their licence is confirmed and staff read the advert | `extractives` | On. South African companies only. No gold, platinum, rough diamonds, explosives, mining rights or fuel allocations |
| A guide to Africa's minerals: how each looks, where it is found, what it is used for, and what to do when you find one | `minerals` | On. 36 minerals in 27 countries, each place with its source |
| People who find or invent something get a dated proof, an answer from staff and, if they want, public credit | `credit` | On. No promise of money, a patent or a right to a mineral |
| African trade rules on products, and a page to check two countries | `trade_rules` | On. Staff check each rule again before its date |
| Gaps entrepreneurs can fill, with figures, first steps and a sum to test an idea | `gaps` | On. Staff check each figure again before its date |
| Industry pages in six groups, each with its own questions for companies | `sector_pages` | On |
| Needs, laws, frauds and links between industries, each fact with a source and a date | `industry_guides` | On. Laws cover South Africa. Staff read each fact again before its date |
| Health and finance offers | `companies` | On. Staff look at each offer first, and medicine is refused |
| Quotations | `rfqs` | On |
| Bid workspace and document vault | `bids` | On. File upload waits for a virus scanner |
| Tender readiness | `readiness` | On |
| Messages, people, groups | `messaging`, `groups` | On |
| Lessons, ten-step plan, skills, mentors | `impact`, `youth` | On |
| Guides and reports | `research` | On. Two South African guides wait for a review |
| Country figures | `country_figures` | On. Figures appear after the first import |
| Programmes and events | `programmes`, `events` | On |
| Investor pages | `investor_directory` | On |
| Investor introductions | `investment` | **Off** until a lawyer confirms |
| Official publishers | `official_publishers` | On |
| Tutorials, news and updates from merchants | `stories` | On. Staff look first |
| Pictures and videos from merchants | `media` | On. Videos are YouTube or Vimeo links. Upload is built and switched off |
| Jobs from dates to proof, cases and bans | `projects` | On. Rules wait for a lawyer |
| Sites and finished work | `showcases` | On. Staff look first |
| Education campaigns | `campaigns` | On |
| Results tracking | `results` | On |
| Scam warnings | `scam_checks` | On |
| Languages | `languages` | On, with drafts labelled |
| Research assistant | `assistant` | On. It lists sources until an AI key is added |
| API and webhooks | `partner_api` | On |
| WhatsApp alerts | `whatsapp` | **Off** until a Meta account is connected |
| Notifications on the phone | `push` | **Off** until Expo, Google and Apple are connected |
| Paid plans | `billing` | Built, **off** until a company and a Paystack account exist |
| Sponsored placements | `sponsorship` | **Off** |

Staff turn a switch on for themselves first (preview), then for everyone.

## Rules everywhere

- Nothing is shown as verified without a recorded check and date.
- Closed notices never appear as open, whatever their stored status.
- Sponsored items carry a label.
- Demo records are named "Demo" and exist only in development.
- A page that has no data says so.

## Phone app

The app covers what people do away from a desk: find, save, share, learn offline, follow the plan, message, see matches and deadlines, and manage security. Heavy work such as writing a quotation opens the website. The admin panel is on the website only.

## The twelve journeys

They come from the brief, and each is tested in a real browser: join, finish a lesson, start a business and invite a colleague with limited access, find and save a notice, get an alert, complete a company page, ask for quotations, answer one, choose a supplier, verify a company, publish research, manage a cohort. The tests are in `apps/web/e2e/journeys.spec.ts`.

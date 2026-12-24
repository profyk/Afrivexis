# Known issues

| Issue | Effect | What to do |
|---|---|---|
| Email, WhatsApp and written AI answers have not been connected | They are tested only with stand-ins | Test each one in staging, see [Launch steps](LAUNCH.md) |
| Staff add news from outside by hand | The feed has no outside news until someone adds it. It works without | Read the terms of a news service first, then import drafts for a person to check |
| One owner | If the owner loses the phone and the codes, only the server script helps | Keep the codes on paper, add a second phone, see [Security](SECURITY.md#one-owner) |
| The design of emails was checked in a browser only | Outlook or Gmail may show small differences | Send each one to yourself when Resend is connected |
| The help chat asks for new messages every 5 seconds | Answers show a few seconds late | Accepted. Live updates are on the roadmap |
| The phone app has no help chat | People use the website or email | On the [roadmap](ROADMAP.md) |
| The official tender service can't return every notice | On 22 December 2026 it failed for 125 of about 2,150 notices from the past month | The import skips those, counts them as failed and asks again for a week. Tell National Treasury |
| Tender closing times are read as South African time | The service marks them as UTC, but they gather at the usual local closing hours. Not confirmed by the Treasury | Compare 50 with the originals before launch. If we are wrong, times show two hours early, never late |
| The first tender import is slow | More than 10 minutes for a month of notices, then about a minute | It runs beside the other jobs, so emails are not held up |
| Official tenders have no page of their own | "Official notice" opens the eTenders search page | Search there by the reference number, or open the documents listed on the notice |
| The app has not run on a real phone | Small faults may appear in keyboards, links and sign-in | Make a `preview` build and test on a cheap Android phone and an iPhone |
| Phone notifications were never sent to a real phone | Tested with a stand-in for Expo. They are off | Follow the steps in [Integrations](INTEGRATIONS.md) and test on two phones |
| A notification about a page that the app lacks opens the website | The person may have to sign in there | More pages in the app, see the [roadmap](ROADMAP.md) |
| Video upload has not been tried with a real Mux account | Tested with stand-ins only | Nothing for now, uploads are switched off by choice. Before switching them on, follow the Mux steps in [Integrations](INTEGRATIONS.md), then upload one short video |
| A picture that waits for a check is on a public address | Nobody can guess the address, and nothing links to it. The merchant could share it | Accepted. Refused pictures are deleted within a minute or two |
| The automatic check can't see what a picture shows | Nudity, violence, children and ID papers get no warning | Accepted by Profy on 23 December 2026 (free checks only). A person looks at everything first |
| Copies are found by how the whole picture looks | A cropped, turned or mirrored copy is missed, and two alike pictures can be mistaken for copies | Accepted. It is only a warning |
| The answers of YouTube and Vimeo were tried with stand-ins only | A real answer could differ, for example for a video for adults only | Add one good, one private and one embed-blocked link when the backend is online |
| Pillow, the picture library, has a known weakness without a fix (CVE-2026-137940) | A special picture can crash its ImageMath part. We never load that part and only open JPG, PNG and WebP | Accepted by Profy on 23 December 2026. When a fix is out, update Pillow and remove the exception in `checks.yml` |
| We can't see who won an official tender | A job from a tender starts only when the winner or the client records it | Matching official award notices is on the [roadmap](ROADMAP.md) |
| The phone app has no job pages | People follow jobs in the merchant portal, which works on a phone | On the roadmap |
| Signed papers are recorded by number | A certificate can't be attached while file upload is off | Connect a virus scanner |
| The job rules are a draft | Bans and public records of unfinished work carry legal risk | A lawyer checks them before launch |
| The phone app has no product search | It labels sellers from outside Africa and opens products on the website | On the [roadmap](ROADMAP.md) |
| Trade rules cover SACU, SADC and AfCFTA only | EAC, COMESA and ECOWAS are named as a hint. A buyer there may miss a lower duty | Add them before those countries open |
| The phone app opens gaps and money skills on the website | A person leaves the app to read them | On the [roadmap](ROADMAP.md) when people use them |
| Trade figures count what is declared at the border, in US dollars | They say how much is bought, not how much one business can sell | The pages say so. Staff add local figures when an official source has them |
| No duty rate is shown | A buyer looks it up in the official tariff book | Needs a reliable official data source for each country |
| Import advice is general, with details for South Africa only | A buyer elsewhere is told to ask their own customs office | A researcher adds each country before it opens |
| Provinces are known for South Africa only | Elsewhere the form asks for the town and leaves the province out | Add rows to `regions` for a country, and the question appears by itself |
| Privacy law and sanctions of the other 54 countries have not been read | People there can join before a lawyer has looked | Ask the lawyer before advertising in a country. Close one in the admin panel under Countries |
| The World Bank has no figures for the Sahrawi Republic | Its page says so | Accepted |
| Sanctions lists are checked by hand | A listed company could be missed between yearly checks | Agree with a lawyer which lists apply, then choose a checking service |
| File upload is off | Company papers can be listed with dates, not attached | Connect a virus scanner |
| No lawyer has read the transport rules, by road, rail, air or sea | A paper could be missing or described wrongly | The questions are in the admin panel under Legal and compliance |
| Transport papers are checked by phone or website, one by one | Slow when many carriers join. The offices offer no automatic check that we know of | Ask the road freight council, the railway regulator, the Civil Aviation Authority and SARS for a register we can read |
| A transport company can still list a plain "service" on its page without papers | Its page then says that no transport papers are confirmed | Accepted. Only Find transport promises confirmed papers |
| The phone app has no transport search | People use the website, which works on a phone | On the roadmap |
| No lawyer has read the farming rules | A paper could be missing or described wrongly | Both questions are in the admin panel under Legal and compliance |
| Foot and mouth disease areas change faster than our texts | A buyer could think that an animal may move when it may not | The page sends people to the state veterinarian, the rule is read again by 28 February 2027, and staff can hide all of it with one switch |
| Farm papers are checked by phone, one by one | Slow when many farmers join | Ask Milk SA and the Registrar of Animal Identification for a list we can read |
| A farmer can still list meat or milk as a plain product on its page without papers | Its page shows no confirmed farm papers | Accepted for now. Only Buy from farmers promises confirmed papers |
| Harvests are not in the phone app, and work only online | A farmer without a connection cannot change an advert | The website works on a phone. The app and WhatsApp updates are on the roadmap |
| No lawyer has read the mining, oil and gas rules | A paper could be missing or described wrongly | The questions are in the admin panel under Legal and compliance |
| New mining and petroleum laws are on their way | A text could become old before its check date | Staff read each rule again by its date. The Upstream Petroleum Resources Development Act was signed but had not started when we wrote this |
| Two texts of the law give different sizes for a mining permit | A small miner could read the wrong limit | We say 5 hectares, from the text of the Act, and ask people to confirm it with the regional office |
| The block on gold, diamonds, explosives and mining rights reads words | Somebody can write around it, or an honest product can be refused | Staff read every mining, oil and gas advert. The words are in `app/forbidden.py`, with tests |
| A company can still list coal or equipment as a plain product without papers | Its page then says that no licence is confirmed when it chose Mining or Oil and gas as its type | Fuel and cooking gas are refused as plain products. Only Mining, oil and gas promises confirmed papers |
| The phone app has no mining, oil and gas search | People use the website, which works on a phone | On the roadmap |
| No lawyer has read the minerals and credit pages | They could promise too much, or miss a duty to report a crime | Three questions are in the admin panel under Legal and compliance |
| The fingerprint is kept by us | Somebody could say that we made it up later | The person gets it by email at once, and each step holds the fingerprint of the step before. An outside time stamp is on the roadmap |
| The guide names the best-known places from yearbooks of 2017 to 2022 | A mine can have closed, and countries are missing | The page says so. Staff change places under Minerals guide, each with its source |
| Chrome ore has no photo | The page shows an icon | We found no photo with a free licence that we could confirm |
| Reports cannot be sent while the backend is offline | A finder has to wait | The page says what to do today |
| WhatsApp message format is unconfirmed | Alerts could be refused by Meta | Try with Meta's test number before turning it on |
| Four languages are drafts | Wording may be wrong | A fluent speaker checks each in the admin panel |
| All legal documents are drafts | They say so on the page | Lawyer |
| Two South African guides are hidden | They wait for a review | A researcher checks the sources and publishes |
| No country figures yet | The country page says so | Run the worker once with access to `api.worldbank.org` |
| Some industry facts rest on a news report or a public body quoting the office | The office may say it differently | The admin panel shows each source. Replace it with the law itself when a person reads it again |
| The list of industries was compared with revision 4 of the United Nations list | Revision 5 may split some | Compare again once its full text can be read |
| No analytics tool | You see members and queues, not visits | Choose one that respects privacy, then update the cookie notice |
| Paystack was tried only with our own stand-in | A detail of the real service can differ | Follow the steps in [Integrations](INTEGRATIONS.md) with a test key first |
| A member can't change from a month to a year, or to another plan, in the middle of a paid period | They stop the plan and choose again when it ends | Build it when members ask, with a sum for the days left |
| Plans priced in dollars can't be bought online | Sellers from abroad pay by bank transfer | Set a price in rand, or add a provider that takes dollars |
| The public page with prices is kept for some minutes | A change of price shows there a little later. The price above the button to pay is always the right one | Nothing to do |
| The published terms still say that no paid plans are on sale | They would be wrong once plans are sold | The lawyer checks new terms before Billing goes on |
| A merchant's invoice shows its name, not its logo | Looks plainer | Add the logo once file upload is on |
| No invoice email was sent to a real mailbox | The PDF could look different in some mail apps | Send one to yourself once the domain and Resend are connected |
| Invoices in another currency are refused when VAT is charged | The law asks for rand | Ask the accountant about sellers from outside Africa |
| The staff list of all notices takes about a second at 500,000 | Slower desk work | Filter by status or search |
| Messages refresh every 20 seconds | A short delay | Live updates are on the roadmap |
| The app icon holds the full name | Hard to read when small | Ask a designer for the symbol alone |
| No outside security test | Unknown faults may remain | Before launch |
| Google and Apple sign-in were tried only with stand-ins | Something may differ with real accounts, above all in the phone app | Follow [Integrations](INTEGRATIONS.md), then try both on the website, the portal and a phone |
| No health worker has read the lessons on body, mind and hard days | They follow the World Health Organization, but wording for people in crisis matters | Ask a registered counsellor to read them before launch |
| Support numbers in the lessons are for South Africa only | People elsewhere get a link to a directory | Add checked numbers for each country when it opens |

## While the backend is not online

- The website shows saved answers (`packages/ui/src/lib/saved.ts`). Text changed in the admin panel does not reach it, because there is no live admin panel yet.
- The news feed shows the saved tenders and lessons in a simpler mix. Saving, following and "For you" wait for accounts.
- Open tenders are as fresh as the last morning run. The tender service often fails for single notices or whole runs. The earlier list then stays, and tenders that have closed drop out by themselves.
- A new public page needs nothing extra when its API address answers without an account: `scripts/saved_pages.py` finds it after the merge. An address with a question the page always asks, such as `?kind=eggs`, is saved for each choice the API lists.
- If the repository becomes private, check that Vercel's free plan still builds the commits of the Saved pages workflow.

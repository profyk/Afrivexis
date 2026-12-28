# Decisions

| Decision | By | Why |
|---|---|---|
| Name Afrivexis, slogan "Connecting Africa to Opportunity" | Profy | Replaces the working name in the first brief |
| Expo, Next.js on Vercel, FastAPI on Railway, Supabase, Resend | Profy | Chosen stack |
| 18 and older, South Africa first, email required | Profy | |
| Every African country with its flag, for people who join and for where a business is | Profy, 23 December 2026 | Opens joining to all of Africa. Replaces "South Africa only at launch" for accounts |
| Adverts that need legal papers (transport, farming, mining, oil and gas) stay with the countries whose law we have read, today South Africa | Build, **not confirmed by Profy** | We can only check papers under rules we know |
| The list holds the 55 members of the African Union, so also the Sahrawi Republic | Build, **not confirmed by Profy** | One public standard. Morocco disputes it and the United Nations lists the area as Western Sahara. Staff can close it under Countries |
| Staff see private organisation records only with the Owner's approval | Profy | Trust |
| One owner, who is the only Super Admin. Everyone else joins by invitation, the CEO first | Profy, 23 December 2026 | Replaces the earlier rule of two Super Admins |
| Nobody reaches a page or address outside their role | Profy, 23 December 2026 | Trust, and privacy law |
| One Afrivexis design for every email | Profy, 23 December 2026 | |
| Institutions start at once, labelled "Institution not confirmed" | Profy | No waiting, still honest |
| Every feature in the first public release, each with a switch | Profy | Switches that are off wait for something outside the code |
| Official channels stay the source for government notices | Profy | Afrivexis adds visibility |
| Investors edit their own pages, Afrivexis checks both sides | Profy | |
| Starting prices in rand | Profy | Untested, changed in the admin panel |
| A six-digit code by email before an account opens | Profy | Proves the address belongs to the person |
| Google and Apple sign-in for users and merchants, not for staff | Profy | Quicker joining. Staff need an invitation and an authenticator app |
| Merchants and investors join in the portal, users on the website, which points to the app | Profy | |
| The admin panel has its own address | Profy | Kept apart from the public website |
| Everyone who posts, business or individual, is a merchant with categories, in one merchant portal | Profy | One place to post anything. Searching, saving and learning need no merchant account |
| The website, the admin panel and the merchant portal are three separate apps in one repository | Profy | No admin code reaches the public website, and each is released alone |
| Merchants keep videos on their own YouTube or Vimeo channel and paste the link. Uploads stay switched off | Profy, 23 December 2026 | Free, and a copyright strike stays with the merchant. Replaces the choice for Mux made earlier that day |
| Afrivexis runs its own YouTube channel for its best content | Profy | Never used to store every merchant's videos |
| If uploads are ever switched on, they are only for paid plans | Profy | Storing and playing videos costs money |
| One video link is free and paid plans have more, once plans are on sale | Build, **not confirmed by Profy** | Changed in the admin panel |
| A person looks at every tutorial, news item, picture and video before it is public | Build, **not confirmed by Profy** | Scams, copyright and pictures of children |
| Every job won here is followed from dates to proof, and winners who don't finish can be banned | Profy | Strict company policy, so people can trust a win |
| The client or our team confirms a finish. Pictures alone are not enough | Build, **not confirmed by Profy** | Pictures can be old or from another site |
| Warning after 7 days late, case after 14, two people for a ban, and an appeal | Build, **not confirmed by Profy** | A wrong ban harms a business and could be challenged. A lawyer must check |
| Clients follow the same rules | Build, **not confirmed by Profy** | Late access or a silent client is not the winner's fault |
| Companies outside Africa may show machinery and products to African businesses | Profy | African businesses can buy what they can't find on the continent |
| African suppliers come first, and every seller from outside Africa carries a label with its country | Build, **not confirmed by Profy** | The platform exists for African business first |
| A seller from outside Africa needs level 2 with four checks, repeated each year, and a paid plan before anything is public | Build, **not confirmed by Profy** | Distance makes fraud easier. The plan opens the listing and never changes a check |
| African trade rules are part of the products | Profy | Buyers and sellers see what an African agreement may change |
| A need is met in its own country first, then in Africa, then abroad | Profy, 27 December 2026 | Local business first, without leaving a buyer empty-handed |
| A person can plan a whole project, also one won elsewhere, and is introduced to the companies they choose | Profy, 27 December 2026 | People get more than an answer |
| Search engines and AI assistants may read every public page | Profy, 27 December 2026 | People who ask elsewhere find us |
| We never suggest amounts for a project, and at most ten companies are asked at once | Build, **not confirmed by Profy** | A wrong amount costs money. Many requests at once are spam |
| We name the agreement, the proof and the official page, and never a duty rate or a promise | Build | The customs office decides, and a wrong rate costs a buyer money |
| A trade rule that nobody checked again in time is hidden | Build | Old trade advice is worse than none |
| "If you consume it, produce it" is the lead quote | Profy, 23 December 2026 | "Connecting Africa to Opportunity" stays the slogan |
| Show the gaps that entrepreneurs can fill, and teach money skills | Profy, 23 December 2026 | People should be producers and not only consumers |
| Each gap has official figures with a year and a check date, and never a profit | Build | A wrong or old figure can cost somebody their savings |
| Money lessons teach and never recommend a product | Build | Financial advice needs a licence in South Africa |
| US$99 a month for that plan | Build, **a guide price Profy has not approved** | A starting point to test. Changed in the admin panel |
| African buyers write first, and requests for quotation stay with African suppliers unless the buyer says otherwise | Build, **not confirmed by Profy** | No mass selling to small businesses |
| Pictures and videos get free automatic checks only, and the team looks at every item | Profy, 23 December 2026 | No cost, and no pictures sent to an outside service. Claude and Google SafeSearch were offered |
| Governments and investors are merchants that keep their stricter checks | Build | Official notices still link to the official source, and investors are still checked |
| One private schema with row-level security behind one API | Build | Two layers that both have to fail before data leaks |
| Work queues in Postgres instead of a queue service | Build | One less service, and a crash loses nothing |
| Invoices for paid plans | Profy, 23 December 2026 | |
| Merchants can invoice their own clients | Profy, 23 December 2026 | |
| We email these only for a checked business, at most 50 a day | Build, **not confirmed by Profy** | False invoices are a common fraud |
| Invoices to clients are free for every merchant | Build, **not confirmed by Profy** | Can become part of a paid plan |
| Invoice numbers without gaps, and a credit note instead of a change | Build | What tax law and an accountant expect |
| Nothing can be sent until the company, bank account and VAT are filled in | Build | No made-up details on a legal paper |
| Seven days to pay | Build, **not confirmed by Profy** | Can be changed in the admin panel |
| Search in Postgres | Build | Quick at 500,000 notices. Move to a search service when it isn't |
| The owner can do every task, and still can't publish their own notice | Build | Full control for the owner, and two people for each notice |
| Only the owner invites at first. The CEO can be allowed later | Build, told to Profy | A small start |
| Our own help desk and chat instead of an outside service | Build | Our own look, no extra cost, and no member data with another company |
| The five African Union regions | Build | A public standard that covers every country |
| Buyers choose a supplier only after the closing time | Build | The same time for every supplier |
| Admin panel on the website only | Build | Staff work needs a large screen, and the store app stays simple |
| Transport companies are public only after a person confirmed their legal papers | Build, **not confirmed by Profy** | A false or missing paper can cost a client the load, or a life. The staff work is the price |
| South African transport companies may advertise routes to any country. Companies from other countries wait until their own law is read | Build, **not confirmed by Profy** | Air and sea cargo crosses borders by nature, but we can only check papers under rules we have read |
| Unions and labour agreements are named as rules, never as support | Build | Nobody may think that a union backs a company |
| Paystack for online payments | Build, **not confirmed by Profy** | Lower fees than Payfast for cards, no fee for payouts, and it can take renewals from a saved card |
| All of the money back within seven days, and an unpaid plan ends without a debt | Build, **not confirmed by Profy** | The law on buying online gives consumers seven days. Chasing R99 costs more than it brings |
| No sales inside the phone app | Build | Store rules on subscriptions |
| No codes by text message | Build | Phone numbers can be taken over |
| Match scores show reasons and never a chance of winning | Build | Nobody can know that chance |
| A second person checks each notice (`second_person_review`) | Build, **not confirmed by Profy** | Can be turned off in the admin panel |
| Database in Frankfurt, API in Amsterdam | Build, **not confirmed by Profy** | No African region is offered |
| A news feed of opportunities, not a social network. Outside news only as headline, source and link. No open comments for now | Profy, 24 December 2026 | One place for everything new, without the harm of an open wall |
| For you learns from people with our own rules, without an outside AI service. People choose topics themselves | Profy, 24 December 2026 | No cost per person, no data to another company, and every choice can be explained |
| One phone app for customers, merchants and investors, with a choice of account at the top | Profy, 27 December 2026 | One sign-in and one app to update, also for people who both buy and sell |
| The feed algorithm is its own folder and its own worker on Railway | Profy, 24 December 2026 | It can grow, fail and be released without touching the backend |
| Nobody can pay for a higher place. Chosen topics always count more than what was learned. Nothing is learned from health, belief or origin | Build | People can trust why something is there |
| Similar people count from five up, and each person can see, erase and switch off what was learned | Build | Nobody can be recognised in a group |
| The company website at `afrivexis.com` and the customer platform at `app.afrivexis.com` are separate apps | Profy, 27 December 2026 | The company is presented to partners, investors and the press, and the platform stays a tool |
| The old website became the platform as it was, and only the pages about the company moved | Build | Sign-in, emails, payments and the phone app keep their address and need no change |
| The wording of the company website lives with all other website wording | Build | One place to edit, with the same approval and history. No second content system |
| `main` accepts changes only through a pull request with four passing checks | Profy, 27 December 2026 | The repository is public, and a mistake would go online by itself |
| Businesses are matched by what they need and offer. Both sides hear about it the same day, once a day at most. To write first to another country, a company's registration must be checked. This also holds for the button on company pages, but every buyer may write to a seller outside Africa from the seller's own page | Profy, 27 December 2026; the exception for sellers outside Africa: Build, **not confirmed by Profy** | Introductions across Africa, without unwanted messages |
| Matching uses our own rules, without paid AI. A plan, sponsoring or the level of checks never changes a match | Profy, 27 December 2026 | No cost per match, and every reason can be shown |
| Matching is its own folder and its own worker (`services/match`) | Profy, 27 December 2026 | It can grow, fail and be released without touching the rest |
| The existing system is improved in parts and not written again from nothing | Build, told to Profy on 27 December 2026 | The tests, checks and payments that work today stay |
| A person confirms every source we publish from, for a limited time, and somebody else than the person who added it. A refused source is closed | Profy asked for the page on 27 December 2026 | People can see where a fact comes from, and that somebody checked it |

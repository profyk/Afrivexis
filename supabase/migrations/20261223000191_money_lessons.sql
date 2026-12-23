-- Made by scripts/content_to_sql.py from supabase/content. Edit the text there, not here.
set search_path = app, extensions;
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'from-buying-to-making', 'From buying to making', 'Look at what you buy each month, and find the one thing you could make.', 'If you consume it, produce it. Every shop slip is a list of things that somebody was paid to make.

## Read your own slips
Collect your slips for one month. Beside each item, write where it was made. Then mark the items that people near you buy again and again.

## Ask three questions about each one
1. Could I make it, grow it, repair it or package it here?
2. What would I need: a skill, a machine, a licence or a partner?
3. Why would a neighbour choose mine? It could be fresher, closer, repaired sooner, or made to fit.

## You do not have to make all of it
Bread needs flour, ovens, packets, delivery and a shop. Each step is a business. Start with the step you can afford and already understand.

## Some things should not be made at home
Medicine, electrical goods and food for babies can hurt people when they are made badly. They need training, tests and a licence first.

## Do this now
Choose one item from your slips. Open [Gaps to fill](/gaps) and see if it is there.', null, 'start', 'published', '1', false, null, 6, 8, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'set-a-price', 'Set a price that pays you', 'Count every cost, and your own time, before you say a number.', 'Many small businesses are busy and still poor, because the price leaves out half of the costs.

## Count the cost of one
- **Materials:** everything that goes into it, with the packet and the label.
- **Your time:** the hours, multiplied by what you would pay someone else to do it.
- **A share of the monthly costs:** rent, data, electricity, transport and tools.
- **Waste:** things that break, go off or come back.

**Example, with made-up numbers.** A school bag uses R70 of cloth and zips. It takes one hour, at R40. Monthly costs are R3 000 and you make 100 bags, so each carries R30. That is R140 before you have earned anything for the business. At R140 you only stand still.

## Then look outside
Find out what buyers pay now. If your cost is higher than their price, change the product, the material or the buyer. Selling more does not fix a price that is too low.

## Say it with confidence
Put the price, what it includes and how long it lasts in writing. If someone wants a discount, take something away, such as delivery.

## Do this now
Work out the full cost of one thing you sell. Then use the calculator on [Money skills](/money).', null, 'money', 'published', '1', false, null, 7, 20, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'know-when-the-money-comes', 'Know when the money comes in', 'A business can have orders and still run out of cash.', 'Profit is what is left when everything has been paid. Cash is what you can use today. You need both.

## Draw eight weeks
Make eight columns, one for each week. Write in:
1. The cash you have now.
2. The money you expect, in the week it will really arrive.
3. The money that must go out: stock, wages, rent, loans and tax.

If a week ends below zero, you have found the problem early enough to fix it.

## Ways to close the gap
- Ask for a deposit that covers the materials.
- Send the invoice on the day you deliver.
- Ask a supplier for more days to pay.
- Buy stock in smaller amounts.
- Move a cost that can wait.

## Tax is not your money
Put money for tax in a separate place as it comes in. In South Africa you must keep your records for five years from the day you send in the tax return.

## Do this now
Fill in the first four weeks today.', null, 'money', 'published', '1', false, null, 6, 21, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'SARS leaflet for small businesses, 2026', 'South African Revenue Service', 'https://www.sars.gov.za/wp-content/uploads/Docs/SmallBusiness/Small-business-leaflet-English-2026_updated-13-April-2026.pdf', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'know-when-the-money-comes';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'borrow-with-care', 'Borrow with care', 'When a loan helps, when it hurts, and what to ask first.', 'A loan is tomorrow''s money, and you pay to use it today.

## When a loan can help
It pays for something that brings in more than the loan costs, such as a machine for orders you already have.

## When it usually hurts
It pays for food, an old loan, or a hope that sales will come.

## Compare the whole cost
Ask each lender for the total you will pay back, in rand. A small monthly amount over a long time can cost far more than it looks.

**Example, with made-up numbers.** Loan A: R1 000 a month for 12 months is R12 000. Loan B: R650 a month for 24 months is R15 600. Loan B feels easier and costs R3 600 more.

## Your rights in South Africa
- You get a quotation and a statement of all the costs before you sign.
- If you are refused, you may ask for the reasons.
- You can get your credit record free once a year from a credit bureau, and challenge what is wrong.
- Borrow only from a registered credit provider, and never leave your bank card, PIN or identity document with one.

## Think twice before you sign for someone else
If they do not pay, you do.

## Do this now
Write the total cost of any loan you have now. If you are falling behind, speak to the lender or a debt counsellor this week.', 'ZA', 'money', 'published', '1', false, null, 7, 22, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Consumer rights under the National Credit Act', 'National Credit Regulator', 'https://www.ncr.org.za/documents/Consumer%20Rights%20as%20per%20the%20National%20Credit%20Act%20(NCA)%5B4%5D.pdf', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'borrow-with-care';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Borrow wisely', 'National Credit Regulator', 'https://www.ncr.org.za/documents/Borrow%20Wisely%202019.pdf', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'borrow-with-care';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'use-your-profit', 'What to do with your profit', 'Give every rand of profit a job before you spend it.', 'A good month feels like permission to spend. Decide while you are calm what profit is for.

## Four jobs for profit
1. **Tax:** set it aside first.
2. **Safety:** build up one month of business costs, then three.
3. **Growth:** put it into the thing that already sells.
4. **You:** take a fixed amount, not whatever is left in the till.

There is no correct split for everyone. Choose one, write it down, and keep it for three months.

## Grow by one step
Before you buy a machine, rent it for a week. Before you hire for a year, hire for a day. Spend more once the small test has paid for itself.

## Ask what limits you
If you turn customers away, you may need a machine or a person. If you wait for customers, a machine will not help. You need buyers first.

## Do this now
Write the four jobs, and a share for each one next month.', null, 'money', 'published', '1', false, null, 5, 23, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'how-investing-works', 'How investing works', 'What people mean by shares, bonds, funds and property, in plain words.', 'Saving keeps money for later. Investing uses money to try to earn more, and it can lose value. This lesson explains the words. It does not tell you what to buy.

## The main kinds
| Kind | What you own | How you may earn | What can go wrong |
|---|---|---|---|
| Savings account | Money at a bank | Interest | Prices can rise faster than the interest |
| Bond | A loan you give to a government or company | Interest, and your money back at the end | The borrower may not pay |
| Share | A small part of a company | A share of profit, or a higher price later | The price can fall, even to nothing |
| Fund | A small part of many shares or bonds | The same, spread out | It can fall too, and there are fees |
| Property | A building or land | Rent, or a higher price later | Empty months, repairs, rates, and slow to sell |
| Your own business | All or part of it | Profit | You can lose the money and the time |

## First things first
Many people first pay off expensive debt and build a safety cushion. Then a bad month does not force them to sell at a bad time.

## A rule about tax in South Africa
In a tax-free investment you pay no tax on what it earns. From 1 March 2026 a person may put in up to R46 000 in a tax year, and R500 000 in a lifetime. Anything above that is taxed at 40%.

## Who may give you advice
Only a licensed person may advise you on what to buy. In South Africa, call the FSCA on 0800 110 443 to check a name.

## Do this now
Write down what you want the money for, and in which year you need it. Those two answers matter more than the name of any product.', null, 'invest', 'published', '1', false, null, 8, 30, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Start your money journey: a financial literacy handbook', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Publications/Start%20your%20Money%20Journey%202022.pdf', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'how-investing-works';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Tax-free investments', 'South African Revenue Service', 'https://www.sars.gov.za/types-of-tax/personal-income-tax/tax-free-investments/', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'how-investing-works';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Your financial services provider may be fake', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Pages/your-financial-services-provider-may-be-fake.aspx', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'how-investing-works';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'risk-time-and-fees', 'Risk, time and fees', 'Four ideas that explain most of what happens to invested money.', '## 1. Prices rise
If prices go up by 5% every year, something that costs R100 today costs about R163 in ten years. Money that grows more slowly than prices buys less each year.

## 2. Time does a lot of the work
You earn on the money you put in, and then on what it has already earned.

**Example, with made-up numbers.** You put away R100 a month for ten years. That is R12 000. If it earned 6% a year, every year, you would have about R16 400. Real life is not so smooth, and some years can go down.

## 3. More reward means more risk
Nobody can offer a high return with no risk. If someone does, the risk is hidden from you.

## 4. Fees come out of your money
Ask for every fee, in rand, for one year: joining, advice, managing and leaving. A fee that looks small is taken every year.

## Do not put everything in one place
If one business, one coin or one building fails, it should not take all your savings with it. This holds for your own business too.

## Do this now
Take one savings or investment product you have. Find its fees and what it earned last year. If you cannot find them, ask in writing.', null, 'invest', 'published', '1', false, null, 7, 31, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Start your money journey: a financial literacy handbook', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Publications/Start%20your%20Money%20Journey%202022.pdf', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'risk-time-and-fees';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'keep-your-savings-safe', 'Keep your savings safe', 'Who protects your money if a bank fails, and how a stokvel stays strong.', '## Money in a bank
If a bank in South Africa fails, the Corporation for Deposit Insurance pays back qualifying deposits up to R100 000 for each person at each bank, with interest counted in.

It does not cover shares, unit trusts, exchange-traded funds or electronic money products. A stokvel''s account is covered up to R100 000 for the whole stokvel, not for each member.

## A stokvel that lasts
- Write the rules: how much, when, who gets paid, and what happens when someone misses a month.
- Keep the money in the stokvel''s own account, with at least two people needed to pay out.
- Show every member the bank statement each month.
- Agree what happens if a member dies or leaves.
- Never pay people for bringing in new members. That is how a pyramid scheme works.

## Cash at home
It earns nothing, and it can be stolen or burned. Keep only what you need for a few days.

## Do this now
Check that the name on your savings account is yours, or your stokvel''s. Then ask your bank if the account is covered.', 'ZA', 'invest', 'published', '1', false, null, 6, 32, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Deposit insurance: frequently asked questions', 'South African Reserve Bank', 'https://www.resbank.co.za/en/home/what-we-do/Deposit-insurance/CODI-Frequently-Asked-Questions', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'keep-your-savings-safe';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Start your money journey: a financial literacy handbook', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Publications/Start%20your%20Money%20Journey%202022.pdf', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'keep-your-savings-safe';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'spot-a-money-scam', 'Spot a money scam', 'The signs are nearly always the same. Learn them once.', 'Clever people lose money to scams. The people behind them are professionals, and they work on your feelings.

## Stop when you see one of these
- Your money will double, or the return is guaranteed.
- You must decide today.
- They found you on WhatsApp, Telegram or social media.
- You earn by bringing in other people.
- They use the name or logo of a company you know, with a different number or website.
- You pay a fee first to get a loan, a grant, a job or a prize.

## Check in ten minutes
1. Ask for the full name and the licence number.
2. Look them up yourself on the [FSCA register](https://www.fsca.co.za/Fais/Search_FSP.html), or call 0800 110 443.
3. Call the company on the number from the register, not the number they gave you.
4. Tell someone you trust, and wait one night.

## If you have already paid
Call your bank at once and ask them to stop the payment. Report it to the police and the FSCA. Do not pay anyone who promises to get your money back, because that is often the second scam.

## Afrivexis never asks you for money for a job, a tender or a grant
If someone uses our name to ask for it, [tell us](/safety).

## Do this now
Send the list above to one person in your family.', 'ZA', 'invest', 'published', '1', false, null, 5, 33, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Your financial services provider may be fake', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Pages/your-financial-services-provider-may-be-fake.aspx', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'spot-a-money-scam';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Start your money journey: a financial literacy handbook', 'Financial Sector Conduct Authority', 'https://www.fscamymoney.co.za/Publications/Start%20your%20Money%20Journey%202022.pdf', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'spot-a-money-scam';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'before-you-share-your-business', 'Before you share your business', 'What an investor gets, and what to agree on first.', 'When someone invests in your business, they usually buy a part of it. You do not pay it back each month, and you are no longer alone.

## What you give
- A share of the profit, for as long as they own their part.
- A say in some decisions.
- A look at your books, whenever you agreed.

**Example, with made-up numbers.** An investor pays R50 000 for a quarter of your business. If the business later makes R200 000 of profit in a year and pays it all out, R50 000 of it is theirs, every year like that.

## Agree on this in writing
1. How much money, and what exactly it will be used for.
2. How big their part is.
3. Who decides what.
4. How either of you can leave.
5. What happens if the business closes.

## Get ready first
Separate your own money from the business. Have a year of records, your registration papers, and one page that says what the money will change.

## Get help before you sign
Pay a lawyer or an accountant to read the agreement, or ask at a free advice office. A good investor will not mind waiting.

## Do this now
Write your one page. Then see how [investors work on Afrivexis](/investment).', null, 'invest', 'published', '1', false, null, 6, 34, now());

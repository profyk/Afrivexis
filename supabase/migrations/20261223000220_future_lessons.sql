-- Made by scripts/content_to_sql.py from supabase/content. Edit the text there, not here.
set search_path = app, extensions;
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'build-your-future', 'Your future is built, not found', 'What you control, what you don''t, and where to put your effort.', 'Some people start life with money, good schools and useful contacts. Others start with none of them. That is not fair, and it is not your fault. It is also not the end of the story.

Luck can open or close a door. It can''t practise for you, keep your promises or get up again after a bad week. Those parts are yours, and over the years they weigh more and more.

## Three things to hold on to
- **Vision.** A clear picture of the life you want, clear enough to guide today''s choices.
- **Determination.** Going on after the excitement has worn off.
- **Smart work.** Effort pointed at the right thing.

## Work hard and work smart
Hard work on the wrong task still goes nowhere. Before a big effort, ask:

1. Which one task would move me forward most this week?
2. Who has done this before, and what can I learn from them?
3. What am I doing only to feel busy?

## Write your picture down
Finish these three sentences in your own words:

> In three years, I want to be able to...
>
> The person who will benefit besides me is...
>
> The next small step I can take this week is...

You may change your answers as you learn. A plan you correct is better than a dream you never test.

## Where you begin is not who you are
Your background explains your starting point. It does not set your limit. Describe your situation honestly, and then ask what you can do from here.

## Do this now
Write the three sentences on paper and put them where you will see them tomorrow morning.', null, 'future', 'published', '1', false, null, 4, 100, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'one-brick-a-day', 'Lay one brick a day', 'Why small steps you repeat beat big steps you don''t.', 'One brick on the ground looks like a waste of time. Lay one every day, and in a year 365 of them stand where there was nothing.

Growth hides while it happens. Nobody can see a tree grow in an hour, or say how much it grew today. Come back after some years and you stand in its shade.

## What the research says
Researchers in London followed people who were building one new daily habit. On average it took 66 days before the action felt automatic. For the quickest it was about 18 days, and for the slowest an estimated 254.

They also found that missing a single day did little harm. Missing often did. So if you miss today, simply go back tomorrow.

## Choose a brick you can carry
A good brick is small enough for your worst day.

- Read two pages.
- Write to one possible customer.
- Practise your skill for ten minutes.
- Put away a few coins.
- Walk around the block.

## Tie it to something you already do
"After I make my tea, I read two pages." A fixed moment helps you more than motivation does, because motivation comes and goes.

## When it feels pointless
Look back, not only ahead. Compare yourself with who you were three months ago, not with somebody else''s castle.

## Do this now
Choose one brick, then lay the first one on [your wall](/future#wall).', null, 'future', 'published', '1', false, null, 3, 101, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'How long does it take to form a habit?', 'University College London', 'https://www.ucl.ac.uk/news/2009/aug/how-long-does-it-take-form-habit', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'one-brick-a-day';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'How to form a habit', 'British Psychological Society', 'https://bps.org.uk/research-digest/how-form-habit', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'one-brick-a-day';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'learn-from-mistakes', 'Learn from mistakes, yours and other people''s', 'Pay for a lesson once, or let someone else pay for it.', 'Everyone makes mistakes. The expensive ones are those we repeat, or hide.

## Learn from others first
Somebody near you has already lost money, trusted the wrong person or signed without reading. Ask with respect:

- What would you do differently if you started again?
- What did you believe at first that turned out to be wrong?
- What nearly made you stop?

Most people answer honestly, because it helps their own pain to be of use.

## When the mistake is yours
1. **Say what happened,** in one sentence, without excuses.
2. **Put right what you can,** and tell the people it touched before they hear it from someone else.
3. **Find the cause.** Were you rushed, too proud to ask, or missing a fact?
4. **Change one thing** in how you work, so it is hard to repeat.

## Failing is not being a failure
"My first shop closed" is an event. "I am useless" is a judgement, and it is not true. Keep the lesson and leave the insult behind.

## Do this now
Think of one mistake from this year. Write down its cause and the one thing you now do differently.', null, 'future', 'published', '1', false, null, 3, 102, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'believe-in-yourself', 'Build confidence and trust your own road', 'Confidence comes from kept promises, not from applause.', 'You don''t need to feel confident before you begin. Confidence usually comes afterwards, once you have seen yourself do a hard thing.

## Keep small promises to yourself
Each time you do what you said you would do, you give yourself proof. Start with promises so small that you can''t fail, then make them bigger.

## Stop living for approval
People can be kind and people can be cruel, and the same person can be both in one week. If your worth depends on their opinion, it will rise and fall with their mood.

Be yourself. You don''t need everyone to understand your road before you walk it.

## Know whose advice to take
Living without approval is not the same as refusing to listen. Weigh advice with three questions:

1. Does this person want good things for me?
2. Do they know this subject?
3. Do they tell me the truth, even when it is uncomfortable?

Three yes answers: listen carefully, most of all when it hurts. If not, thank them and move on.

## Watch what you feed your mind
Social media shows the best minute of someone''s day. Don''t compare it with the whole of yours. If an account leaves you feeling small every time, stop following it.

## Do this now
Write down three hard things you have already survived or finished. Read them the next time you doubt yourself.', null, 'future', 'published', '1', false, null, 3, 103, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'keep-going-or-change', 'Keep going, or change course?', 'How to stay determined without staying stuck.', 'To build something new, you must see a future that does not exist yet and work until other people can see it too. From outside that can look foolish. It asks for sacrifices nobody notices.

So expect hard days. A hard day is not a sign that you chose wrongly.

## Hold the goal tightly and the plan loosely
Never giving up on your **goal** is strength. Never giving up on a **plan that has failed ten times** is something else. Many people reach their goal by a road they did not expect.

## Keep going when
- People come back, pay again or ask for more.
- You are still learning something new each month.
- The problem is hard, but you can name the next step.

## Change something when
- Nobody wants it, even after honest tests and real changes.
- It only survives on new debt.
- It is costing you your health, your family or your honesty.

## Decide while you are calm
Set the line before you need it: "If I don''t have ten paying customers by the end of June, I will change the offer." Then a bad night can''t decide for you.

## Rest is part of the work
You may have to work late sometimes. Going without sleep for weeks is not a badge of honour, and it leads to poor choices. Rest, then go on.

## Do this now
Write your goal on one line. Under it, write one part of your plan that you are willing to change.', null, 'future', 'published', '1', false, null, 3, 104, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'choose-a-direction', 'Choose a direction for your work', 'You don''t need your whole life planned, only a good next step.', 'Few people know at 18 or 25 what they will do for life. Look for a direction, try it cheaply, and adjust.

## Look where three things meet
1. **What you do well,** or learn quickly.
2. **What people need** and are willing to pay for.
3. **What you can stand behind.** Work you are proud to describe to your family.

## Look wider than an office
Plumbers, electricians, welders, farmers, nurses, drivers, bakers, coders and technicians build good lives. A trade is not second best. Choose by the work and the demand, not by how the title sounds.

## Test before you commit
- Talk to two people who do the job. Ask what an ordinary Tuesday looks like.
- Ask to watch or help for a day.
- Try a free beginner lesson.

One day with someone who does the work teaches you more than a month of guessing.

## Before you pay for a course
- Is the school registered, and will employers accept the certificate?
- Where are last year''s students working now?
- What is the full cost, with transport, tools and books?

## Free advice in South Africa
The government''s Khetha career service answers questions about studies and work. Call 086 999 0123, Monday to Friday from 08:00 to 16:30, or send a "please call me" to 072 204 5056.

## Do this now
Write down two kinds of work you are curious about, and the name of one person to ask about each.', null, 'career', 'published', '1', false, null, 3, 105, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Contact Khetha', 'Department of Higher Education and Training', 'https://careerhelp.org.za/content/contact-us', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'choose-a-direction';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'find-your-first-work', 'Find your first work', 'Where to look, how to stand out, and how to avoid the scams.', 'If you are looking and not finding, you are not alone and you are not lazy. In South Africa, 47.3% of people aged 15 to 34 who wanted work had none in the third quarter of 2026. So search with a plan, and protect your spirit while you do.

## Get experience before the job
- A **learnership** mixes lessons with paid practice at a workplace.
- An **internship** or a few days of shadowing gives you someone who can speak for you.
- **Volunteering** at a clinic, school, church, mosque or club counts. So does running a stall or caring for a relative.
- **A small job done well** is experience. Ask for two sentences from every happy customer.

## Where to look
- [Work and learnerships on Afrivexis](/opportunities?category=work).
- In South Africa, [SA Youth](https://sayouth.mobi). It is free to join and uses no data.
- People. Tell twenty people exactly what work you want. "Anything" is hard to help with. "Kitchen work in Durban, any shift" is easy.

## Make it a routine
Choose a number you can keep, such as three good applications a week. Write down the date, the company and what happened. After ten without an answer, ask someone to read your CV with you.

## Never pay for a job
In South Africa nobody may charge you a fee for finding you work. Walk away if someone asks for money for a uniform, a medical check, training or a "refundable" deposit before you start. Never send your PIN or your banking password.

## Do this now
Write one sentence that says what work you want and where. Send it to five people today.', null, 'career', 'published', '1', false, null, 4, 106, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Unemployment in the third quarter of 2026', 'SAnews, South African Government News Agency', 'https://www.sanews.gov.za/node/85558', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'find-your-first-work';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Statement on payment for job opportunities', 'Department of Employment and Labour', 'https://www.gov.za/news/media-statements/employment-and-labour-payment-job-opportunities-05-feb-2024', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'find-your-first-work';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'SA Youth opens pathways to jobs and training', 'SAnews, South African Government News Agency', 'https://www.sanews.gov.za/south-africa/sa-youthmobi-opens-pathways-jobs-and-training-young-people', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'find-your-first-work';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'cv-and-interview', 'A CV and an interview that show the real you', 'One honest page, and three stories you can tell.', '## Your CV: one or two pages
1. Your name, phone number, email address and area. You don''t need to put your ID number on it.
2. Two lines on the work you want and what you bring.
3. What you have done, newest first. Include volunteering, church, sport and family business.
4. Education and short courses.
5. Two people who agreed to speak for you.

Write what you did, not only what you were. "Served about 60 customers a day and balanced the till" says more than "hard worker".

**Never invent a qualification.** It can cost you the job years later, and your name with it.

## Before the interview
- Read what the company does and prepare one question about it.
- Practise the route and the time it takes.
- Prepare three short stories: a problem you solved, a time you worked with others, and a mistake you learned from.

## Tell a story in four steps
What was the situation? What was your task? What did you do? How did it end?

## In the room
Greet everyone, at reception too. If you don''t know something, say: "I haven''t done that yet, and this is how I would learn it." If you are nervous, breathe out slowly before you answer.

## If the answer is no
Say thank you and ask what would have made you stronger. A no is about one job on one day.

## Do this now
Say your first story out loud, twice. Then ask someone to listen to it.', null, 'career', 'published', '1', false, null, 4, 107, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'first-ninety-days-at-work', 'Your first ninety days in a new job', 'Become the person people trust.', 'Skill gets you in. Trust opens the next door.

## Weeks 1 to 4: learn
- Arrive early and write things down, so nobody has to explain them twice.
- Ask your manager: "What would make you say this went well after three months?"
- Learn everyone''s name, from the cleaner to the owner.

## Weeks 5 to 8: be reliable
- Do what you promised, on the day you promised it.
- When something goes wrong, say so early and bring one idea to fix it.
- Keep out of gossip. People notice who carries stories.

## Weeks 9 to 12: add something
- Find one small thing that wastes time and offer to improve it.
- Ask for feedback: "What is one thing I should do better?"

## Know your rights
Ask for your contract and payslips, and keep copies. Work that is unsafe, or pay that never comes, is not something to put up with to prove yourself. The labour department can tell you what the law says.

## Keep growing
Put a little of your first pay aside, even a small amount. Keep one page of what you have learned and done. It becomes your next CV.

## Do this now
Write down the question for your manager and choose the day you will ask it.', null, 'career', 'published', '1', false, null, 3, 108, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'find-a-mentor', 'Find a mentor, then become one', 'Why a guide saves you years, and how to find the right one.', 'A mentor is someone who has walked part of your road and will tell you where the holes are. You don''t need someone famous. Someone three years ahead of you may help you more.

## It works
In a study with 372 young businesswomen in Nairobi, some were paired with a successful business owner from the same community, and others got classroom training. Those with a mentor reported about 20% more profit than those who had no help. The class made almost no difference to profit. The gain faded when the pairs stopped meeting, so keep meeting.

## Where to look
- [Mentors on Afrivexis](/impact/mentors). You need a free account.
- In South Africa, the National Youth Development Agency pairs citizens aged 18 to 35 who own or plan a business with a volunteer mentor. Apply at a branch, call 087 158 4742 or visit [nyda.gov.za](https://www.nyda.gov.za).
- Near you: a teacher, a former boss, a faith leader or a business owner whose honesty you respect.

## How to ask
Be brief, be specific and make it easy to say yes:

> Good morning, Mrs Dlamini. I run a small bakery and I have watched how you grew your shop. May I ask you three questions about suppliers? Twenty minutes, whenever suits you.

If it goes well, ask to come back in a month. If they say no, thank them and ask someone else.

## Choose character first
Choose someone whose life you respect, not only their car. A real mentor never asks for money, passwords, a share of your business or anything private in return. If you feel uncomfortable, stop and [report it](/safety).

## Pass it on
Someone is one step behind you right now. Teach them what you learned last year. You will understand it better yourself.

## Do this now
Write to one person today with one clear question. Then read [Get the most from a mentor](/learn/working-with-a-mentor).', null, 'career', 'published', '1', false, null, 4, 109, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Local mentorship and business training in Kenya', 'Abdul Latif Jameel Poverty Action Lab', 'https://www.povertyactionlab.org/evaluation/mentors-or-teachers-microenterprise-training-kenya', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'find-a-mentor';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'NYDA mentorship programme', 'National Youth Development Agency', 'https://www.nyda.gov.za/Portals/0/WebSitesCreative_MyContentManager/1092/NYDA_Mentorship.pdf', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'find-a-mentor';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'think-like-an-owner', 'Think like an owner before you have a business', 'Four habits you can practise today, with no money.', 'Most business courses begin with book-keeping. That matters, but how you act comes first.

In Togo, researchers worked with 1,500 owners of small businesses. One group learned accounting, marketing and other standard subjects. Another learned **personal initiative**: to start things without being told, look ahead and keep going when blocked. Profits in the second group rose by 30%. In the first group the researchers found no clear gain.

## Four habits to practise
1. **Start without being asked.** See a problem, and take the first step before someone tells you to.
2. **Be different on purpose.** If five stalls sell the same thing, ask what customers still can''t get.
3. **Look ahead.** Ask what could go wrong next month and prepare one answer now.
4. **Find another way.** When a door closes, write down three other doors before you go home.

## Notice complaints
Every complaint you hear is a possible business: the queue that is too long, the repair that takes weeks, the product that comes from far away and could be made here. Write down one a day.

## You are not too late
A study of new companies in the United States found that the founders of the fastest-growing ones were 45 years old on average when they started. Working in the same industry first helped a lot. So the job you have now can be your training.

## Do this now
Write down three complaints you heard this week. Take the best one to [Choose an idea worth testing](/learn/choose-an-idea).', null, 'start', 'published', '1', false, null, 3, -1, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Teaching personal initiative beats traditional training in boosting small business in West Africa', 'World Bank', 'https://openknowledge.worldbank.org/entities/publication/f57d60bc-1e92-528f-be1a-ff833e42548a', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'think-like-an-owner';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Age and high-growth entrepreneurship', 'National Bureau of Economic Research', 'https://www.nber.org/papers/w24489', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'think-like-an-owner';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'your-first-ninety-days', 'Your first ninety days in business', 'From idea to first paying customers, week by week.', 'You don''t need an office, a logo or a loan to begin. You need a real problem, one customer and the habit of coming back tomorrow.

## Weeks 1 and 2: find the problem
Write your idea in one sentence and speak to at least five people who have the problem. Use [Choose an idea](/learn/choose-an-idea) and [Talk to customers](/learn/talk-to-customers).

## Weeks 3 and 4: test it small
Sell a few by hand before you buy equipment. [Test demand](/learn/test-demand) shows you how to set a fair test. Do your sums with [four numbers](/learn/simple-business-model).

## Weeks 5 to 8: serve your first customers very well
- Deliver on the day you said.
- Ask each customer what almost stopped them from buying.
- Write down every rand in and out, and keep it apart from your own money.
- Ask happy customers to send you one more.

## Weeks 9 to 12: decide with facts
Look at your records. Who came back? What was left after costs? Then choose to grow it, change it or stop it. All three are good decisions when they rest on facts.

## What it really feels like
Some weeks nobody buys. Friends may not understand. You will doubt yourself. This happens to most founders, and it is easier with company, so find one other person who is also building and speak every week.

## Protect yourself
- Don''t resign or borrow before people have paid you.
- Don''t risk your family''s rent or food.
- Put agreements in writing, with friends most of all.

## Do this now
Mark today and the day ninety days from now in a calendar. Write week one''s task under today.', null, 'start', 'published', '1', false, null, 4, 3, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'integrity', 'Integrity: who you are when nobody is watching', 'Your name is your longest-lasting asset.', 'Money can be lost and earned again. A good name takes years to build and one afternoon to lose.

Integrity means that what you say, what you do and what you believe are the same thing, also when it costs you.

## What it looks like on a normal day
- You give back the extra change.
- You tell the client about the delay before they find out.
- You credit the person whose idea it was.
- You don''t promise what you can''t deliver.
- You pay people on the day you agreed.

## It is good business
People buy again from someone they trust, and they tell others. They also remember who cheated them.

## When you are tempted
Pressure is real when there is no food at home. Give yourself a pause before you decide, and ask:

1. Would I be at peace if my mother, or my child, watched me do this?
2. Who pays for it?
3. What will I have to hide afterwards?

## If you have already done wrong
Your worst act is not your whole name. Admit it, repay what you can, accept the consequence and begin again. That is integrity too.

## Do this now
Think of one promise you have not kept. Keep it today, or call and say honestly when you will.', null, 'character', 'published', '1', false, null, 3, 110, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'say-no-to-corruption', 'Say no to corruption', 'What to do when someone asks you for "something small".', 'A bribe looks like a short cut. It takes the clinic''s medicine, the school''s roof and the job that should have gone to the best person. Each time someone refuses, the next refusal gets easier.

## Know what it looks like
- An official asks for money to do what is already their job.
- A buyer wants a "commission" to choose your bid.
- Someone sells jobs, exam papers or a place in the queue.
- You are asked to sign for work that was not done.

## Words you can use
Stay calm and polite, and keep the door open for them to do the right thing:

- "I can''t do that. What is the official fee, please?"
- "Please give me a receipt with your name on it."
- "I need to ask my manager. Can you put the request in writing?"

If you feel in danger, get away safely first. You don''t owe anyone a brave speech.

## Keep a record
Write down the date, the place, the names and the exact words as soon as you can. Keep messages and papers. Don''t collect proof in a way that puts you at risk.

## Where to report in South Africa
- National Anti-Corruption Hotline, free: [0800 701 701](tel:0800701701).
- [Corruption Watch](https://www.corruptionwatch.org.za/), by its online form or on WhatsApp at 082 579 5220.
- On Afrivexis, use **Report** on any listing or company, or write to [our team](/support).

Reporting your employer can have consequences. Read about the law that protects you, and get advice, before you speak out.

## Start with yourself
Change starts with you. Don''t pay it, don''t take it, and don''t laugh along when others boast about it.

## Do this now
Choose the sentence that suits you best and say it out loud three times, so it is ready when you need it.', null, 'character', 'published', '1', false, null, 4, 111, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'National anti-corruption hotlines', 'South African Government', 'https://www.gov.za/sites/default/files/anti_corruption_hotlines.pdf', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'say-no-to-corruption';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Contact Corruption Watch', 'Corruption Watch', 'https://www.corruptionwatch.org.za/contact-2-2/', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'say-no-to-corruption';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Thinking of blowing the whistle? Read this first', 'Corruption Watch', 'https://www.corruptionwatch.org.za/thinking-of-blowing-the-whistle-read-this-first/', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'say-no-to-corruption';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'change-starts-with-you', 'Change starts with you', 'One good act a day, and what it sets in motion.', 'It is easy to wait for a better government, a better boss or better neighbours. Some of that waiting is fair. But there is a part of the world that you run already: how you treat the next person you meet.

**Ubuntu** says: I am because we are. My life goes better when yours does.

## One good thing a day
It costs little and it travels far.

- Greet the security guard by name.
- Help one learner with one page of homework.
- Buy from a neighbour''s business and tell others about it.
- Pick up what somebody else dropped.
- Share a job advert with the person it suits.
- Phone someone who has gone quiet.

You will rarely see where it ends. Do it anyway.

## Do right without applause
If you only do good when it is seen, you will stop when nobody looks. Do it because of the kind of person you want to be.

## Be kind, and keep your limits
Being good does not mean letting people use you. You may say no, protect your time and leave those who harm you. Caring for yourself and the ones you love is part of making the world better.

## Do this now
Choose one person. Do one good thing for them before the day ends, and tell nobody.', null, 'character', 'published', '1', false, null, 3, 112, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'look-after-your-body', 'Look after your body', 'Food, movement and sleep, on a small budget.', 'Your body carries every plan you have. You don''t need a gym or expensive food to look after it.

## Eat for strength
The World Health Organization advises:

- At least 400 grams of fruit and vegetables a day, which is about five handfuls.
- Less than 5 grams of salt a day, about one level teaspoon, counting what is already in food.
- Little sugar. Sweet drinks are the easiest place to start.
- Whole grains, beans and lentils as everyday food.

On a small budget, look for beans, lentils, eggs, cabbage, spinach, pumpkin, maize, sorghum, tinned fish and whatever fruit is in season. Drink clean water.

## Move
Aim for at least 150 minutes a week of movement that makes you breathe faster, such as walking quickly. That is a little over 20 minutes a day. Any amount is better than none. Dancing, football and carrying water all count. Movement also helps sleep and lifts low mood.

## Sleep
Most adults need 7 hours or more. Go to bed and get up at the same times, and put your phone away half an hour before.

## Go early
A clinic visit when something is small is better than one when it is serious. Know your blood pressure and your HIV status. If you drink or use something to cope, talk to a health worker. It is a health matter, not a shame.

This page gives general information. If you are ill, pregnant or living with a condition such as diabetes, ask a health worker what is right for you.

## Do this now
Choose one: a glass of water instead of a sweet drink, a 20-minute walk, or a fixed bedtime tonight.', null, 'wellbeing', 'published', '1', false, null, 4, 113, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Healthy diet', 'World Health Organization', 'https://www.who.int/news-room/fact-sheets/detail/healthy-diet', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'look-after-your-body';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Physical activity', 'World Health Organization', 'https://www.who.int/news-room/fact-sheets/detail/physical-activity', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'look-after-your-body';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'About sleep', 'US Centers for Disease Control and Prevention', 'https://www.cdc.gov/sleep/about/index.html', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'look-after-your-body';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'stay-teachable', 'Feed your mind and stay teachable', 'How knowledge grows into wisdom.', 'Learning gives you knowledge. Knowledge that you use and test, year after year, becomes wisdom. A person who keeps learning is hard to fool and hard to hold back.

## Stay teachable
The person who says "I know" stops learning. Try "tell me more" instead. You can learn from a professor, a child and someone you disagree with, all in one day.

## Learn a little every day
- Ten pages or ten minutes. A library costs nothing.
- Explain what you learned to someone else. If you can''t say it simply, read it again.
- Use it within a week, or it fades.

## Check before you believe
Ask who says it, how they know, and what they gain if you believe it. Look for a second source before you share. Be most careful with news that makes you angry or promises easy money.

## Change your mind when the facts change
It is not weakness. It is how a mind grows.

## Give your mind rest
A tired mind learns little. Take breaks, spend time with people who do you good, and have hours without a screen.

## Do this now
Pick one thing you want to understand by the end of this month. Spend ten minutes on it today.', null, 'wellbeing', 'published', '1', false, null, 3, 114, now());
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'care-for-your-soul', 'Care for your soul', 'Faith, meaning and quiet, in your own way.', 'You are more than what you earn and what you achieve. A full stomach and a sharp mind can still leave a person empty. Many of us call that deeper part the soul.

## Our founder''s own words
Profy D Keakile, who started Afrivexis, puts God first and says so openly:

> I did not found this company by my own doing. The help of God was present. His Spirit gave me strength when I was weak, depressed, overwhelmed and tired, and when I felt like giving up. The Spirit kept me going, whatever my situation and circumstances.

That is Profy''s own testimony. People come to Afrivexis with many faiths, and with none, and everyone is equally welcome here.

## Ways to care for your soul
- **Pray,** if you believe. Say thank you, and ask for guidance before big decisions.
- **Be still.** Ten quiet minutes without a phone.
- **Give thanks.** Name three good things from today, even small ones.
- **Belong.** Share a church, a mosque, a temple, a choir or a family table.
- **Forgive,** so that you can put the weight down. You can forgive someone and still keep a safe distance.
- **Serve.** Helping someone gives your own life meaning.

Large studies in the United States found less depression and a stronger sense of purpose among people who attend services every week. They can''t prove that attending was the cause, but belonging and purpose do matter.

## Faith and help belong together
Praying and seeing a doctor or counsellor don''t exclude each other. Be careful with anyone who tells you to stop your medicine, or who sells you a miracle.

## Do this now
Take ten quiet minutes today. Pray, or simply breathe, and ask yourself what matters most.', null, 'wellbeing', 'published', '1', false, null, 4, 115, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'How religious community is linked to human flourishing', 'Human Flourishing Program, Harvard University', 'https://hfh.fas.harvard.edu/post/how-religious-community-is-linked-to-human-flourishing', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'care-for-your-soul';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'when-life-is-heavy', 'When life is heavy', 'What to do when you feel like giving up, and who to call.', '**If you might hurt yourself, or you can''t stay safe, talk to someone now.**

- South Africa, free, day and night: Suicide Crisis Helpline [0800 567 567](tel:0800567567).
- LifeLine South Africa, day and night: [0861 322 322](tel:0861322322).
- In immediate danger in South Africa: call [112](tel:112) from a cellphone, or go to the nearest hospital.
- Another country: [findahelpline.com](https://findahelpline.com) lists free helplines, many of them in Africa.

You don''t need the right words. "I''m not okay" is enough.

## You are not weak
Strong people get overwhelmed. Our founder has spoken openly about feeling depressed, exhausted and close to giving up while building this company. Struggling does not mean you have failed, and it doesn''t mean it will always feel like this.

## Sad, or something more?
Everyone has bad days. If you feel low or empty, or have lost interest in what you used to enjoy, for most of the day, nearly every day, for two weeks or more, it may be depression. Changes in sleep, appetite, energy or concentration are signs too. Depression is an illness, and there are treatments that work.

## Where to get help that isn''t urgent
- A clinic, a doctor or a counsellor.
- In South Africa, the depression and anxiety helpline [0800 70 80 90](tel:0800708090), free from 08:00 to 20:00.
- WhatsApp a counsellor in the daytime: [076 882 2775](https://wa.me/27768822775).
- A faith leader or an elder you trust, alongside a health worker.

## What helps on a hard day
1. Tell one person the truth about how you are.
2. Make today smaller: eat something, wash, step outside.
3. Move a little, and keep your normal sleeping times.
4. Go easy on alcohol, and keep away from drugs. They make it worse.
5. Put off big decisions until you have slept and talked to someone.

## If you are worried about someone
Ask directly: "Are you thinking about ending your life?" Asking does not push them towards it, and it often brings relief. Listen without judging. If they are in danger now, don''t leave them alone, move away anything they could use to hurt themselves, and call a helpline together.

## Do this now
Save one of these numbers in your phone, for you or for a friend.', null, 'wellbeing', 'published', '1', false, null, 4, 116, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Depression', 'World Health Organization', 'https://www.who.int/news-room/fact-sheets/detail/depression', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'when-life-is-heavy';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Suicide: questions and answers', 'World Health Organization', 'https://www.who.int/news-room/questions-and-answers/item/suicide', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'when-life-is-heavy';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Helplines', 'South African Depression and Anxiety Group', 'https://www.sadag.org/index.php?option=com_content&view=article&id=1904&Itemid=151', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'when-life-is-heavy';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Helplines in South Africa', 'Find A Helpline', 'https://findahelpline.com/za', '2026-12-23', 3 from app.articles where kind = 'lesson' and slug = 'when-life-is-heavy';

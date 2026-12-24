-- Made by scripts/content_to_sql.py from supabase/content. Edit the text there, not here.
set search_path = app, extensions;
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'how-mining-works', 'How mining works, from the first stone to the repaired land', 'The ten steps, who does what, and how long each one takes.', 'Most stones that shine are not worth a mine. Of all the places that people explore, only a few ever become one. A good mine is not luck. It is years of careful, legal work.

## 1. Look
Geologists study maps, soil, rivers and the colour of the rocks. People who know the land well, such as herders and farmers, often see the first sign.

## 2. Get the right to look
In African countries the State, or the President for the people, usually holds the minerals. So you ask for a licence before you search with tools or machines. The owner and the people who live there must be asked too.

## 3. Sample and drill
The team takes small samples and sends them to a laboratory. If the results are good, a drill brings up long thin cores of rock from deep below. This shows how large the body of ore is.

## 4. Do the sums
How much metal is in a tonne of rock? What does it cost to dig, clean and move it? What will it cost to repair the land? Many good finds stop here, because the answer is that it would lose money.

## 5. Ask the people and protect the land
An environmental study says what happens to water, air, animals, graves and homes, and what the mine must do about it. Communities have the right to be heard.

## 6. Get the right to mine
This is a different licence from the one for looking. It names the place, the minerals and the date it ends.

## 7. Dig
- **Open pit:** a wide hole with steps. Used when the ore is near the surface, as with iron and bauxite.
- **Underground:** shafts and tunnels. Used for deep gold and platinum.
- **River and beach:** gravel or sand is washed, and the heavy minerals stay behind.
- **Brine and salt pans:** the sun dries the water, and the salt is left.

## 8. Clean it
Rock is crushed to powder. Then the valuable part is taken out with water, magnets, bubbles, heat or chemicals. What is left is called tailings. It must be stored safely for ever.

## 9. Add value
Raw ore earns the least. Metal, cables, tiles, batteries and jewellery earn far more and give more people work. This is where Africa can gain the most.

## 10. Close and repair
Holes are filled or made safe, clean soil goes back, and plants are grown again. In South Africa a mine must set money aside for this before it starts.

## Who works at a mine
Geologists, surveyors, drillers, machine operators, electricians, nurses, cooks, drivers, laboratory staff, safety officers, accountants and lawyers. You do not have to go underground to work in mining.', null, 'mining', 'published', '1', false, null, 6, 60, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Mineral and Petroleum Resources Development Act 28 of 2002', 'Republic of South Africa', 'https://lawlibrary.org.za/akn/za/act/2002/28/eng@2013-06-07/source', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'how-mining-works';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Apply for a prospecting right', 'South African Government', 'https://www.gov.za/services/mining-and-water/apply-prospecting-right', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'how-mining-works';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Mineral Commodity Summaries 2026', 'U.S. Geological Survey', 'https://pubs.usgs.gov/periodicals/mcs2026/mcs2026.pdf', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'how-mining-works';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'illegal-mining', 'Illegal mining: what it really costs', 'Why no gram of gold is worth a life, what the dangers are, and how to get out or get help.', 'Hunger and no work push people into old shafts. We understand that. But illegal mining takes far more than it gives, and the people underground pay the highest price.

## Who gets the money
The person who digs carries the danger and gets the smallest share. Those above, who buy the gold and sell the food at many times its price, carry none of it. In South Africa illegal mining cost the economy about R49 billion in 2019. That is money for clinics, schools and roads.

At Stilfontein, more than 1,800 people came up from old shafts during a police operation. In January 2025 a rescue team also brought up the bodies of 78 people.

## What can happen to you
- **The roof falls.** Nobody holds up the rock in a closed mine. Even at legal mines, with engineers and rules, 41 people died in 2025 in South Africa, 15 of them in falls of ground.
- **The air kills.** Carbon monoxide has no smell. Methane explodes. Old tunnels can have too little oxygen, and people simply fall asleep.
- **Water comes in.** Old mines are full of it. One broken wall is enough.
- **Dust stays in your lungs.** Fine rock dust causes silicosis. It has no cure, and it makes tuberculosis much more likely.
- **Mercury poisons the family.** People burn it to get the gold. The vapour harms the brain and the kidneys. It reaches children and unborn babies through the air, food and clothes.
- **Lead kills children.** In Zamfara, Nigeria, dust from gold ore that was crushed at home killed more than 400 children.
- **People hurt people.** Armed groups fight over shafts. Some workers are tricked into going down and are then not allowed to leave. That is a crime against them, called human trafficking.

## What it does to everyone else
Rivers turn brown and poisonous. Holes stay open where children play. Cables and pipes are stolen, houses crack, and honest companies leave. When they leave, the jobs go too.

## If you are in it now
You can stop. If somebody is keeping you there, took your papers or threatens you, you are a victim, and you may ask for help.

- **South Africa, police:** 10111, or 112 from a cell phone.
- **South Africa, human trafficking line:** 0800 222 777, free, day and night.
- **Tip-offs about illegal mining, without your name:** 0800 022 007.

After work in dust or with mercury, ask a clinic for a lung and a kidney check, and say honestly what you worked with.

## A better way to the same dream
The law has a door for small miners. It is slower, but what you build stays yours, a bank can lend to it, and your children can inherit it. Read [how to start a legal mining company](/learn/start-a-mining-company). Did you find something? [Read what to do first](/minerals/found). Does somebody offer you a cheap mine or gold? [Read about the frauds](/mining-oil-gas/rules).

You can also earn from mining without digging: transport, food, protective clothes, repairs, training. See [suppliers and work around the mines](/mining-oil-gas).', null, 'mining', 'published', '1', false, null, 7, 61, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Illegal mining bleeds billions from the economy', 'South African Government News Agency', 'https://www.sanews.gov.za/south-africa/illegal-mining-bleeds-billions-economy-says-mantashe', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Environmental and occupational health hazards of small-scale gold mining', 'World Health Organization', 'https://www.who.int/publications/i/item/9789241510271', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Stilfontein rescue ends with 78 dead', 'Daily Maverick', 'https://www.dailymaverick.co.za/article/2025-01-16-stilfontein-mine-rescue-ends-with-78-dead-246-rescued-and-ringleaders-in-custody.md', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Human trafficking, how to get help', 'Western Cape Government', 'https://d7.westerncape.gov.za/service/human-trafficking', '2026-12-23', 3 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Illegal mining, and the tip-off line', 'Minerals Council South Africa', 'https://www.mineralscouncil.org.za/work/illegal-mining', '2026-12-23', 4 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Mercury and health', 'World Health Organization', 'https://www.who.int/en/news-room/fact-sheets/detail/mercury-and-health', '2026-12-23', 5 from app.articles where kind = 'lesson' and slug = 'illegal-mining';
insert into app.articles (kind, slug, title, summary, body, country_code, topic, status, version, needs_legal_review, authority, minutes, sort, published_at) values ('lesson', 'start-a-mining-company', 'Start a legal mining company', 'From an idea to a licence, step by step, with South Africa as the example.', 'A licence is not paper for its own sake. It is what makes the mine yours, protects your workers, and lets a buyer pay you a fair price through a bank.

This lesson gives information from the official pages below. It is not legal advice. Fees and forms change, so ask the mining department before you pay.

## Before you spend money
1. **Do not dig first.** Digging without a licence is a crime, and it can count against you later.
2. **Find out who already has a right there.** Ask the regional office of the mining department. Two companies can''t hold the same mineral in the same place.
3. **Have the stone tested** by a laboratory that you chose yourself. Take only what the law allows.
4. **Do the sums** for digging, transport, wages, safety and repairing the land. If it loses money on paper, it will lose more in the ground.

## The steps in South Africa
1. **Register a company** with the Companies and Intellectual Property Commission. A community can also register a co-operative. Read [how to register a business](/start).
2. **Talk to the landowner and the community.** The law asks for this, and it saves years of trouble.
3. **Apply online** at the mining department. Choose a *prospecting right* if you still have to look, or a *mining permit* if you know what is there and the mine is small, at most 5 hectares.
4. **Get the environmental authorisation**, and set money aside to repair the land.
5. **Get permission to use water.**
6. **Prepare safety:** training, medical checks, protective clothes, a person in charge, and cover for injuries.
7. **Register for tax** and keep every weighbridge slip, invoice and laboratory result.
8. **Sell only to buyers who ask for your papers.** An honest buyer always does.

Gold, platinum and rough diamonds need one more licence, from the South African Diamond and Precious Metals Regulator.

## In other countries
The door has different names: an artisanal permit in Kenya, a small-scale licence in Ghana, a small-scale lease in Nigeria, a Primary Mining Licence in Tanzania. [See the rules for each country](/minerals/found#start), with a link to the official source.

## Stay clean
- Never pay anyone to "speed up" a licence. Ask for an official receipt for every fee.
- Never buy or rent somebody else''s permit.
- Never employ a child.
- Never mix in minerals from an illegal digger. You can lose the licence.
- Write down what you promise the community, and keep the promise.

## Find help
- [Advertise your mine or your service](/mining-oil-gas) when your papers are in order. We check them first.
- [Find transport for the ore](/transport).
- [Learn how to keep the books](/learn).', null, 'mining', 'published', '1', false, null, 7, 62, now());
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Apply for a mining permit', 'South African Government', 'https://www.gov.za/services/mining-and-water/apply-mining-permit', '2026-12-23', 0 from app.articles where kind = 'lesson' and slug = 'start-a-mining-company';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Apply for a prospecting right', 'South African Government', 'https://www.gov.za/services/mining-and-water/apply-prospecting-right', '2026-12-23', 1 from app.articles where kind = 'lesson' and slug = 'start-a-mining-company';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Mineral and Petroleum Resources Development Act 28 of 2002', 'Republic of South Africa', 'https://lawlibrary.org.za/akn/za/act/2002/28/eng@2013-06-07/source', '2026-12-23', 2 from app.articles where kind = 'lesson' and slug = 'start-a-mining-company';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Precious Metals Act 37 of 2005', 'Republic of South Africa', 'https://lawlibrary.org.za/akn/za/act/2005/37/eng@2006-04-21', '2026-12-23', 3 from app.articles where kind = 'lesson' and slug = 'start-a-mining-company';
insert into app.article_sources (article_id, title, publisher, url, accessed_on, sort) select id, 'Mine Health and Safety Act 29 of 1996', 'Republic of South Africa', 'https://www.gov.za/sites/default/files/gcis_document/201409/a29-96.pdf', '2026-12-23', 4 from app.articles where kind = 'lesson' and slug = 'start-a-mining-company';

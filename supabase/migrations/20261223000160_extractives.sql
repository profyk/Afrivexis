-- Mining, and oil and gas. A company says what it does, sends the papers the law asks for on that work, and a person confirms them.
-- A person also looks at each advert, because a licence for one mineral or fuel says nothing about another. Only then can buyers see it.
-- The words of the law live in trade_rules with their official source.

insert into app.feature_flags (key, enabled, description, area) values ('extractives', true, 'Mining, oil and gas companies can advertise. Their legal papers and every advert are checked first', 'Companies');
insert into app.sectors (code, name, isic, keywords, sort, featured, intro) values
  ('oil_gas', 'Oil and gas', 'B06,C19,D35.2,G46', array['petroleum','lpg','petrol ','paraffin','fuel depot','refinery','oil and gas','gas cylinder']::text[], 12, true, 'Find licensed fuel and gas suppliers, storage, and companies that work on depots, tanks and pipelines.');

-- The farmers' migration makes the same change. Either one may run first.
alter table app.trade_rules drop constraint if exists trade_rules_topic_check;
alter table app.trade_rules add constraint trade_rules_topic_check check (topic ~ '^[a-z_]{3,20}$');

-- ---------- What the law says ----------
insert into app.trade_rules (code, topic, country_code, audience, title, body, source_url, checked_on, check_again_on, sort) values
  ('ext_za_mining_right', 'extractives', 'ZA', 'both', 'Mining needs a right or a permit', 'Nobody may mine without a mining right or a mining permit. A permit covers at most 5 hectares for up to two years, and can be renewed three times for up to a year each. It may not be sold, let or passed on. Passing on a mining right needs the Minister''s written consent. Mineral and Petroleum Resources Development Act 28 of 2002, sections 5A, 11, 23 and 27.', 'https://lawlibrary.org.za/akn/za/act/2002/28/eng@2013-06-07/source', '2026-12-23', '2027-03-23', 410),
  ('ext_za_source', 'extractives', 'ZA', 'both', 'Know which mine the minerals come from', 'Only the holder of a right or permit may take minerals out and sell them. A prospecting right is not enough: its holder may remove only what is needed for tests, and needs the Minister''s written permission for bulk samples. So a trader must be able to name the mine and show its right. The same Act, sections 5A and 20.', 'https://lawlibrary.org.za/akn/za/act/2002/28/eng@2013-06-07/source', '2026-12-23', '2027-03-23', 420),
  ('ext_za_environment', 'extractives', 'ZA', 'both', 'Mining needs an environmental authorisation', 'A company applies for the environmental authorisation together with its mining right. It must also set money aside to repair the land. Older mines may still work under an approved environmental programme. National Environmental Management Act 107 of 1998, sections 24 and 24P.', 'https://www.gov.za/services/services-organisations/permits-licences-and-rights/mining-and-water/apply-mining-right', '2026-12-23', '2027-06-23', 430),
  ('ext_za_water', 'extractives', 'ZA', 'both', 'Water use needs permission', 'Taking water, pumping it out of a mine and getting rid of waste water all count as water use. They need a licence, unless the law or a general authorisation already allows them. National Water Act 36 of 1998, sections 21 and 22.', 'https://lawlibrary.org.za/akn/za/act/1998/36/eng@1998-08-26/source', '2026-12-23', '2027-06-23', 440),
  ('ext_za_workers', 'extractives', 'ZA', 'both', 'Training and health checks for people at a mine', 'People are trained before they first work at a mine, and again when the work or the machines change. Those exposed to health hazards have medical checks at the start and at set times after that. Mines ask contractors to prove both. Mine Health and Safety Act 29 of 1996, sections 10 and 13.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a29-96.pdf', '2026-12-23', '2027-03-23', 450),
  ('ext_za_articles', 'extractives', 'ZA', 'both', 'Equipment for a mine must be safe', 'Anyone who makes, repairs, imports or supplies equipment for a mine makes sure, as far as reasonably practicable, that it is safe when used properly. Suppliers of dangerous substances give clear information about risks, use and emergencies. Mine Health and Safety Act, section 21.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a29-96.pdf', '2026-12-23', '2027-03-23', 460),
  ('ext_za_injury', 'extractives', 'ZA', 'both', 'Cover for workers who get hurt', 'Employers must have cover for injuries at work, and pay into it. In mining this is usually with Rand Mutual Assurance, and elsewhere with the Compensation Fund. When a contractor has no cover, the business that hired it may have to pay. Ask for a letter of good standing. Compensation for Occupational Injuries and Diseases Act 130 of 1993, sections 30 and 89.', 'https://www.gov.za/sites/default/files/gcis_document/201409/act130of1993.pdf', '2026-12-23', '2027-06-23', 470),
  ('ext_za_blasting', 'extractives', 'ZA', 'both', 'Blasting is for certified people only', 'At a mine, only a person with a blasting certificate for that kind of mine may set off explosives. Outside mines, a blaster needs a registration and a permit from the Chief Inspector of Explosives, and the user needs a licence from the Department of Employment and Labour. Mine Health and Safety regulations, chapter 4, and Explosives Regulations of 2024, regulation 13.', 'https://www.gov.za/sites/default/files/gcis_document/202407/50960reg11719gon5048.pdf', '2026-12-23', '2027-06-23', 480),
  ('ext_za_precious', 'extractives', 'ZA', 'both', 'Gold, platinum and rough diamonds are controlled', 'Only licensed people may buy, hold or sell unrefined gold and platinum group metals, or rough diamonds. The South African Diamond and Precious Metals Regulator gives the licences for refining, jewellery making, cutting and dealing. Rough diamonds leave the country only with a Kimberley Process certificate. Precious Metals Act 37 of 2005, sections 4 to 9, and Diamonds Act 56 of 1986, sections 18 to 21.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a37-050.pdf', '2026-12-23', '2027-03-23', 490),
  ('ext_za_fuel_wholesale', 'extractives', 'ZA', 'both', 'Selling fuel in bulk needs a wholesale licence', 'Bulk means 1,500 litres or more in one transaction. A wholesaler buys from licensed companies, or imports. Apart from gas and paraffin, it sells in bulk only to licensed companies or to people who use the fuel themselves. The licence may not be passed on, and hangs where visitors can read it. Petroleum Products Act 120 of 1977, section 2A, and the wholesale licence regulations.', 'https://www.saflii.org/za/legis/consol_reg/rrppwl581/', '2026-12-23', '2027-06-23', 500),
  ('ext_za_fuel_retail', 'extractives', 'ZA', 'both', 'A filling station needs two licences', 'The site has a site licence and the business has a retail licence. A retailer may buy its fuel only from a licensed wholesaler or manufacturer. Petroleum Products Act, section 2A.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a58-03.pdf', '2026-12-23', '2027-06-23', 510),
  ('ext_za_gas', 'extractives', 'ZA', 'both', 'Gas is installed by an authorised person', 'Only an authorised gas practitioner may install or remove a gas system. The user gets a certificate of conformity after the work. Gas is stored and handled according to the safety standard. Pressure Equipment Regulations, regulation 17.', 'https://www.gov.za/sites/default/files/gcis_document/201711/41256gon1265.pdf', '2026-12-23', '2027-06-23', 520),
  ('ext_za_storage', 'extractives', 'ZA', 'both', 'Fuel storage and pipelines need a licence', 'Building or running a petroleum pipeline, storage facility or loading facility needs a licence from the National Energy Regulator. Storage for your own use, or at a filling station, does not count. Petroleum Pipelines Act 60 of 2003, sections 1 and 15.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a60-03.pdf', '2026-12-23', '2027-06-23', 530),
  -- How to become a supplier. Shown to companies that want to work for a mine, depot or refinery.
  ('supply_papers', 'extractives_help', 'ZA', 'seller', 'Put your papers in one folder first', 'Mines and fuel companies approve a supplier before anyone may order from it. They ask for your company registration, tax status, B-BBEE certificate or affidavit, letter of good standing, insurance, safety record, references and proof of your bank account.', 'https://www.sibanyestillwater.com/suppliers/south-africa/', '2026-12-23', '2027-06-23', 610),
  ('supply_names', 'extractives_help', 'ZA', 'seller', 'Write your name the same way everywhere', 'Use exactly the name on your company registration on every form, bank letter and invoice. A small difference can stop an application, often without anyone telling you.', 'https://projectsiq.co.za/insights/how-suppliers-get-into-mines/', '2026-12-23', '2027-06-23', 620),
  ('supply_early', 'extractives_help', 'ZA', 'seller', 'Register before you need the work', 'Approval takes weeks, and sometimes months. Register free of charge on the company''s own website. Keep the papers up to date, because an expired letter can block an order or a payment.', 'https://projectsiq.co.za/insights/how-suppliers-get-into-mines/', '2026-12-23', '2027-06-23', 630),
  ('supply_small', 'extractives_help', 'ZA', 'seller', 'Start small, or through a contractor', 'A first order is often a small test. Many new suppliers begin by working for a contractor that the mine already uses, or in the mine''s own programme for local suppliers.', 'https://projectsiq.co.za/insights/how-suppliers-get-into-mines/', '2026-12-23', '2027-06-23', 640),
  ('supply_safety', 'extractives_help', 'ZA', 'seller', 'Have your safety file ready', 'It holds your risk assessments, the training and medical certificates of your people, and the inspection records of your machines. Without it, your team will not pass the gate.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a29-96.pdf', '2026-12-23', '2027-06-23', 650),
  -- Frauds that cost people in these industries money.
  ('fraud_vouchers', 'extractives_fraud', 'ZA', 'both', 'Fake tenders from well-known companies', 'In 2026 somebody pretended to work for PetroSA and asked business owners for vouchers in return for tenders. PetroSA says it never asks for payment for a tender or a meeting. Call the company on the number on its own website.', 'https://www.mosselbayadvertiser.com/News/Article/Local-News/scam-using-petrosa-name-case-opened-202605051142', '2026-12-23', '2027-12-23', 710),
  ('fraud_gold', 'extractives_fraud', 'ZA', 'both', 'Gold bars that are not gold', 'In 2024 a buyer paid R700,000 for gold bars offered on social media. A test showed that they were false, and the police made arrests. Nobody may offer gold, platinum or rough diamonds on Afrivexis, so an offer like this is always a reason to report it.', 'https://iol.co.za/news/crime-and-courts/2024-11-01-company-director-and-relatives-nabbed-for-counterfeit-gold-bar-scam/', '2026-12-23', '2027-12-23', 720),
  ('fraud_diesel', 'extractives_fraud', 'ZA', 'both', 'Diesel mixed with paraffin', 'In 2025 SARS found diesel samples with up to 68% paraffin. It damages engines, and the tax was never paid. A price far below the rest of the market is a warning. Take a sample at delivery and have it tested.', 'https://www.theherald.co.za/news/2025-07-04-sars-warns-on-fuel-contamination-scams-that-cost-fiscus-r3-6bn-a-year/', '2026-12-23', '2027-12-23', 730),
  ('fraud_tanks', 'extractives_fraud', null, 'both', 'Fuel in tanks that do not exist', 'The seller sends papers for fuel in a tank farm, often in Rotterdam or Houston, and asks for a storage or inspection fee first. The tank, the papers and sometimes the whole website are false. Phone the storage company yourself, on a number you found yourself.', 'https://storagespoofing.nl/en/blacklist/', '2026-12-23', '2027-12-23', 740);

-- ---------- Which papers go with which work ----------
create table app.extractives_requirements (
  code text primary key check (code ~ '^[a-z][a-z0-9_]{2,40}$'), country_code char(2) not null references app.country_config, rule_code text not null references app.trade_rules (code) on update cascade,
  activities text[] not null check (activities <> '{}' and activities <@ '{own_minerals,traded_minerals,mining_services,blasting,mine_equipment,precious_work,fuel_bulk,fuel_station,lpg,gas_installing,fuel_storage,oil_gas_services}'::text[]),
  title text not null, ask text not null, how_to_check text not null,
  may_not_apply boolean not null default false, sort int not null default 100, active boolean not null default true
);
insert into app.extractives_requirements (code, country_code, rule_code, activities, title, ask, how_to_check, may_not_apply, sort) values
  ('ext_right', 'ZA', 'ext_za_mining_right', '{own_minerals}', 'Mining right or mining permit', 'The number of the right or permit, the name of the mine or farm, each mineral it covers and the date it ends. A prospecting right is not enough to sell minerals.', 'Confirm the number, holder, minerals and end date with the regional office of the Department of Mineral and Petroleum Resources, on 012 444 3000. The holder must be this company. Write the minerals in your note.', false, 10),
  ('ext_environment', 'ZA', 'ext_za_environment', '{own_minerals}', 'Environmental authorisation', 'The reference number and date. An older mine can give its approved environmental programme.', 'Ask the same regional office. It must be for the same place as the right or permit.', false, 20),
  ('ext_water', 'ZA', 'ext_za_water', '{own_minerals}', 'Water use licence', 'The licence number, or the general authorisation that covers you. Choose “does not apply” when you use no water and pump none, and say how you work without it.', 'Confirm with the Department of Water and Sanitation. Mining without any water is rare, so ask questions.', true, 30),
  ('ext_source', 'ZA', 'ext_za_source', '{traded_minerals}', 'Where the minerals come from', 'For each mineral: the name of the mine, the number and holder of its mining right or permit, and the reference of your supply agreement. Leave out the price.', 'Confirm each right with the Department of Mineral and Petroleum Resources, on 012 444 3000. Then phone the mine, on a number you found yourself, and ask whether it supplies this trader.', false, 40),
  ('ext_injury', 'ZA', 'ext_za_injury', '{own_minerals,traded_minerals,mining_services,blasting,mine_equipment,precious_work,fuel_bulk,fuel_station,lpg,gas_installing,fuel_storage,oil_gas_services}', 'Letter of good standing', 'Who gave the letter, its number and the date it ends. Choose “does not apply” when nobody works for you.', 'Check the letter with Rand Mutual Assurance, on 0860 222 132, or with the Compensation Fund. False letters are common, so do not rely on the paper alone.', true, 50),
  ('ext_workers', 'ZA', 'ext_za_workers', '{mining_services,blasting}', 'Training and medical checks', 'How your people are trained for work at a mine, who does the medical checks, and how you keep track. Leave out names, ID numbers and health details.', 'Read the answer, and phone one client or the clinic they name.', false, 60),
  ('ext_blasting', 'ZA', 'ext_za_blasting', '{blasting}', 'Blasting certificates and permits', 'What kind of blasting certificates your blasters hold, and the numbers of your explosives licence and permits.', 'Confirm with the Department of Mineral and Petroleum Resources for mines, or the Chief Inspector of Explosives at the police for other places. When in doubt, refuse.', false, 70),
  ('ext_articles', 'ZA', 'ext_za_articles', '{mine_equipment}', 'Safety of your equipment', 'Which standards or test certificates your equipment has, and how you give buyers the safety information. For used machines, who inspected them.', 'Look at one certificate, and check it with the laboratory or body that gave it.', false, 80),
  ('ext_precious', 'ZA', 'ext_za_precious', '{precious_work}', 'Licence from the diamond and precious metals regulator', 'The kind of licence or permit, its number and the date it ends. For example a refining licence, jeweller''s permit or diamond beneficiation licence.', 'Confirm the licence, its holder and what it allows with the regulator, on 011 223 7000. The advert may offer a service only, never metal or stones.', false, 90),
  ('ext_wholesale', 'ZA', 'ext_za_fuel_wholesale', '{fuel_bulk}', 'Fuel wholesale licence', 'The licence number, and the products you sell in bulk.', 'Confirm the number and the holder with the Controller of Petroleum Products at the Department of Mineral and Petroleum Resources, on 012 444 3000. Many false offers use a copy of somebody else''s licence.', false, 100),
  ('ext_wholesale_lpg', 'ZA', 'ext_za_fuel_wholesale', '{lpg}', 'Wholesale licence for gas', 'The licence number. Choose “does not apply” when you never sell 1,500 litres or more in one transaction, and say what your largest sale is.', 'Confirm with the Controller of Petroleum Products, on 012 444 3000. For a small dealer, phone the wholesaler that fills its cylinders.', true, 110),
  ('ext_retail', 'ZA', 'ext_za_fuel_retail', '{fuel_station}', 'Site licence and retail licence', 'Both numbers, and the address of the station.', 'Confirm both with the Controller of Petroleum Products, on 012 444 3000. The address must be the one in the advert.', false, 120),
  ('ext_fuel_source', 'ZA', 'ext_za_fuel_wholesale', '{fuel_bulk,fuel_station}', 'Your supplier, and how you test fuel', 'Which licensed company you buy from, and how you know that the fuel is clean. Name the laboratory if you use one.', 'Phone the supplier on a number you found yourself. Ask whether this company is a client.', false, 130),
  ('ext_gas_storage', 'ZA', 'ext_za_gas', '{lpg}', 'Safe storage of gas', 'Where you keep the cylinders or tanks, and who inspected the place. Add the fire department''s approval if you have it.', 'Ask the fire department of the municipality whether the place is approved.', false, 140),
  ('ext_gas_person', 'ZA', 'ext_za_gas', '{gas_installing}', 'Registered gas practitioners', 'How many registered gas practitioners you have, and the registration number of one of them.', 'Confirm the number and what the person may work on with SAQCC Gas.', false, 150),
  ('ext_storage', 'ZA', 'ext_za_storage', '{fuel_storage}', 'Licence for storage, loading or pipelines', 'The licence number from the National Energy Regulator, and the place it covers.', 'Look for the licence on the website of the National Energy Regulator, nersa.org.za, or phone it on 012 401 4600.', false, 160);

-- ---------- A company's papers ----------
create table app.extractives_papers (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, requirement_code text not null references app.extractives_requirements on update cascade,
  applies boolean not null default true, details text not null check (length(details) between 5 and 2000), number text, valid_until date, file_id uuid references app.files on delete set null,
  status text not null default 'waiting' check (status in ('waiting','confirmed','refused','replaced')),
  source text, note text, confirmed_until date, reviewed_by uuid references app.users, reviewed_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(),
  check (status in ('waiting','replaced') or (reviewed_by is not null and note is not null)), check (status <> 'confirmed' or (source is not null and confirmed_until is not null)),
  check (valid_until is null or confirmed_until is null or confirmed_until <= valid_until)
);
create unique index extractives_paper_waiting on app.extractives_papers (organisation_id, requirement_code) where status = 'waiting';
create unique index extractives_paper_confirmed on app.extractives_papers (organisation_id, requirement_code) where status = 'confirmed';
create index extractives_papers_queue on app.extractives_papers (created_at) where status = 'waiting';

-- ---------- What they advertise ----------
create table app.extractives_adverts (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  activity text not null check (activity in ('own_minerals','traded_minerals','mining_services','blasting','mine_equipment','precious_work','fuel_bulk','fuel_station','lpg','gas_installing','fuel_storage','oil_gas_services')),
  field text not null generated always as (case when activity in ('fuel_bulk','fuel_station','lpg','gas_installing','fuel_storage','oil_gas_services') then 'oil_gas' else 'mining' end) stored,
  title text not null, description text not null, offers text[] not null default '{}', -- minerals, fuels or kinds of work, from the list of that activity
  place text not null, region_id uuid references app.country_regions,
  grade text, tested_by text, monthly_volume numeric(16,2) check (monthly_volume > 0), volume_unit text check (volume_unit in ('tonnes','litres','cubic_metres','kilograms')), minimum_order text,
  delivery text check (delivery in ('collect','delivered','both')),
  price_from numeric(16,2) check (price_from > 0), currency char(3), price_unit text, is_public boolean not null default true,
  promised_at timestamptz, promised_by uuid references app.users,
  review_status text not null default 'waiting' check (review_status in ('waiting','approved','refused')), review_note text, reviewed_by uuid references app.users, reviewed_at timestamptz,
  created_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector generated always as (setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', description || ' ' || place || ' ' || coalesce(grade, '')), 'B')) stored,
  check (price_from is null or currency is not null), check (monthly_volume is null or volume_unit is not null), check (not is_public or promised_at is not null)
);
create index extractives_adverts_org on app.extractives_adverts (organisation_id);
create index extractives_adverts_search on app.extractives_adverts using gin (search);
create index extractives_adverts_queue on app.extractives_adverts (updated_at) where review_status = 'waiting' and is_public;

-- A member can never approve an advert. A new price or amount keeps the approval; new words, goods or places need another look. Runs as the caller, so staff work done by the system is left alone.
create function app.review_extractives() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin
  new.updated_at := now();
  if current_user = 'app_user' then
    if tg_op = 'INSERT' or (new.activity, new.title, new.description, new.offers, new.place, new.region_id, new.grade, new.tested_by, new.minimum_order, new.price_unit)
      is distinct from (old.activity, old.title, old.description, old.offers, old.place, old.region_id, old.grade, old.tested_by, old.minimum_order, old.price_unit) then
      new.review_status := 'waiting'; new.review_note := null; new.reviewed_by := null; new.reviewed_at := null;
    else
      new.review_status := old.review_status; new.review_note := old.review_note; new.reviewed_by := old.reviewed_by; new.reviewed_at := old.reviewed_at;
    end if;
  end if;
  return new;
end $$;
create trigger review before insert or update on app.extractives_adverts for each row execute function app.review_extractives();

-- Which papers a kind of work still needs. A country without a list has no way in, so nobody is public under rules we never read.
create function app.extractives_missing(org uuid, work text) returns setof text language sql stable security definer set search_path = app, pg_temp as $$
  select r.code from organisations o join extractives_requirements r on r.country_code = o.country_code and r.active and work = any(r.activities)
  where o.id = org and not exists (select 1 from extractives_papers p where p.organisation_id = org and p.requirement_code = r.code and p.status = 'confirmed' and p.confirmed_until >= current_date) $$;
create function app.may_extract(org uuid, work text) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisations o where o.id = org and o.status = 'active' and not o.international and exists (select 1 from extractives_requirements r where r.country_code = o.country_code and r.active and work = any(r.activities)))
    and exists (select 1 from feature_flags where key = 'extractives' and enabled) and not exists (select 1 from extractives_missing(org, work)) $$;
revoke execute on function app.extractives_missing(uuid, text), app.may_extract(uuid, text) from public;

create view app.public_extractives as
select a.id, a.organisation_id, a.activity, a.field, a.title, a.description, a.offers, a.place, a.region_id, a.grade, a.tested_by, a.monthly_volume, a.volume_unit, a.minimum_order, a.delivery,
  a.price_from, a.currency, a.price_unit, a.reviewed_at, a.created_at, a.updated_at, a.search, c.name as company, c.slug, c.country_code, c.city, c.verification_level, c.verified_on
from app.extractives_adverts a join app.public_companies c on c.id = a.organisation_id where a.is_public and a.review_status = 'approved' and app.may_extract(a.organisation_id, a.activity);
revoke all on app.public_extractives from app_user;

-- ---------- Who may read and write ----------
do $$ declare n text; begin foreach n in array array['extractives_requirements','extractives_papers','extractives_adverts'] loop
  execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;
create policy r on app.extractives_requirements for select using (true);
create policy r on app.extractives_papers for select using (app.can(organisation_id, 'docs.read') or app.staff_in('verify.decide', app.org_country(organisation_id)));
create policy r on app.extractives_adverts for select using (app.can(organisation_id, 'company.edit'));
grant insert, update, delete on app.extractives_adverts to app_user;
create policy w on app.extractives_adverts for all using (app.can(organisation_id, 'company.edit')) with check (app.can(organisation_id, 'company.edit'));
create policy files_extractives on app.files for select using (exists (select 1 from app.extractives_papers p where p.file_id = files.id and p.status = 'waiting' and app.staff_in('verify.decide', app.org_country(p.organisation_id))));

-- ---------- Questions for a lawyer ----------
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('extractives_papers', 'Mining, oil and gas', 'Confirm the papers asked from mining, oil and gas companies', 'A lawyer reads the list of papers and the rules, says what is missing, and which duties Afrivexis has when it shows these companies to buyers. Ask about the bill of August 2026 that would make it a crime to help illegal mining.', 'Department of Mineral and Petroleum Resources', 'https://www.dmpr.gov.za/', 'ZA', true, 52),
  ('extractives_new_laws', 'Mining, oil and gas', 'Follow the new mining and petroleum laws', 'The Upstream Petroleum Resources Development Act 23 of 2024 is signed but waits for a start date. Bills on illegal mining, mineral resources and mine safety are on their way. Read the rules again when one of them starts.', 'Department of Mineral and Petroleum Resources', 'https://www.dmpr.gov.za/', 'ZA', false, 53),
  ('extractives_reporting', 'Mining, oil and gas', 'Agree when we report an offer to the authorities', 'Decide with a lawyer what the team does when somebody offers gold, rough diamonds, explosives or minerals without a right: who reports it, to whom, and what we keep.', 'Financial Intelligence Centre', 'https://www.fic.gov.za/', 'ZA', true, 54);

-- Farmers advertise what they grow and raise. Crops are public at once. Animals, meat, dairy and prepared food are public only while a person has confirmed the papers the law asks for.
-- The words of the law live in trade_rules with their official source, the same as for transport.
insert into app.feature_flags (key, enabled, description, area) values ('farming', true, 'Farmers can advertise harvests and animals. Papers for animals, meat, dairy and prepared food are checked first', 'Companies');

alter table app.trade_rules drop constraint trade_rules_topic_check, add constraint trade_rules_topic_check check (topic ~ '^[a-z_]{3,20}$'),
  add column produce text[] not null default '{}';   -- the kinds of produce a farming rule is about. Empty means all of them

insert into app.trade_rules (code, topic, country_code, audience, title, body, source_url, checked_on, check_again_on, sort, produce) values
  ('farm_za_mark', 'farming', 'ZA', 'both', 'Cattle, sheep, goats and pigs carry a registered mark', 'The owner registers an identification mark first, and then marks the animals with it. The application goes to the Registrar of Animal Identification and takes about 30 working days. Animal Identification Act 6 of 2002.', 'https://www.gov.za/services/animal-improvement/register-animal-identification-mark', '2026-12-23', '2027-06-23', 310, '{livestock}'),
  ('farm_za_stock_papers', 'farming', 'ZA', 'both', 'Written proof goes with every animal that is sold or moved', 'The seller gives the buyer a document with a name and address that says the animals are theirs to sell. The buyer asks for it and keeps it. Anyone who moves animals, meat, wool or hides of somebody else on a public road carries a removal certificate from the owner. This includes poultry. Stock Theft Act 57 of 1959, sections 6 and 8.', 'https://www.gov.za/sites/default/files/gcis_document/201505/act-57-1959.pdf', '2026-12-23', '2027-06-23', 320, '{livestock,poultry,meat,fibre}'),
  ('farm_za_fmd_move', 'farming', 'ZA', 'both', 'A health declaration before cattle, sheep, goats or pigs move', 'The Department of Agriculture says these animals may move only with a health declaration from the owner, because of foot and mouth disease. Keep new animals apart from your own for at least 28 days. Call the state veterinarian at once when an animal limps, drools or has blisters, and move nothing.', 'https://www.nda.gov.za/images/Newsroom/Media%20Releases/2025/update-fmd-in_kzn_27feb2025.pdf', '2026-12-23', '2027-02-28', 330, '{livestock}'),
  ('farm_za_fmd_quarantine', 'farming', 'ZA', 'both', 'Nothing leaves a farm under quarantine without a permit', 'Where foot and mouth disease is suspected or found, animals may leave only with written permission from the state veterinarian and a veterinary permit. Farms next door may not move animals either until they have been checked. Areas change often, so ask the state veterinarian before you buy or sell. Government Gazette 54969, notice 7668 of 8 July 2026.', 'https://www.gov.za/sites/default/files/gcis_document/202607/54969gon7668.pdf', '2026-12-23', '2027-02-28', 340, '{livestock}'),
  ('farm_za_meat', 'farming', 'ZA', 'both', 'Meat for sale comes from an abattoir', 'Nobody may sell meat from an animal that was slaughtered somewhere else. Slaughter at home for your own use, culture or religion is allowed, and that meat may not be sold. Meat Safety Act 40 of 2000, section 7.', 'https://www.gov.za/documents/meat-safety-act', '2026-12-23', '2027-06-23', 350, '{meat}'),
  ('farm_za_premises', 'farming', 'ZA', 'both', 'A certificate for the place where food is prepared', 'The place where food is handled needs a certificate of acceptability. You apply to the municipality, and an inspector visits. Regulation R638 of 2018 under the Foodstuffs, Cosmetics and Disinfectants Act, regulation 3.', 'https://www.gov.za/sites/default/files/gcis_document/201806/41730gon638.pdf', '2026-12-23', '2027-06-23', 360, '{meat,dairy,processed}'),
  ('farm_za_crops', 'farming', 'ZA', 'both', 'Fresh crops need a clean store and a clean vehicle', 'Fresh crops that nobody has cut, cooked or prepared can usually be packed, stored and sold without a certificate of acceptability, under conditions. Ask the environmental health officer of your municipality. Never carry food with live animals, poison or waste. Regulation R638 of 2018, regulations 13 and 14.', 'https://www.gov.za/sites/default/files/gcis_document/201806/41730gon638.pdf', '2026-12-23', '2027-06-23', 370, '{vegetables,fruit,grain,nuts}'),
  ('farm_za_vegetables', 'farming', 'ZA', 'both', 'Vegetables have rules for class, packing and marking', 'Fresh vegetables are sold as Class 1, Class 2, Class 3, Lowest Class or unclassified. The regulations say what each class means and what the container must show. Regulation R364 of 24 May 2013.', 'https://www.gov.za/sites/default/files/gcis_document/201409/36480rg9961gon364.pdf', '2026-12-23', '2027-06-23', 380, '{vegetables}'),
  ('farm_za_grades', 'farming', 'ZA', 'both', 'Many farm products have a legal grade', 'For the products it lists, the law sets the grade, the quality, and how they are packed and labelled before they may be sold. Agricultural Product Standards Act 119 of 1990, section 3.', 'https://www.gov.za/sites/default/files/gcis_document/201503/act-119-1990.pdf', '2026-12-23', '2027-06-23', 390, '{fruit,grain,nuts,meat,dairy,honey,poultry,processed}'),
  ('farm_za_eggs', 'farming', 'ZA', 'both', 'Eggs are sorted, packed and marked', 'Eggs for people to eat are sold only when they are sorted by size and grade, and packed and marked as the regulations say. Small farms are not left out, and an exemption must be given in writing. Regulation R345 of 2020.', 'https://www.gov.za/sites/default/files/gcis_document/202003/43108rg11055gon345.pdf', '2026-12-23', '2027-06-23', 400, '{eggs}'),
  ('farm_za_eggs_register', 'farming', 'ZA', 'seller', 'Egg sellers register', 'Since 1 April 2026, businesses that sell table eggs register with the South African Poultry Association, which keeps the list for the Minister. The form is free. Government Gazette 54432, notice R7326.', 'https://www.gov.za/sites/default/files/gcis_document/202603/54432rg11969gon7326.pdf', '2026-12-23', '2027-06-23', 410, '{eggs}'),
  ('farm_za_milk', 'farming', 'ZA', 'both', 'Milk producers who sell to people or shops register', 'Producers who process their own milk, or sell raw milk to consumers or shops, register with Milk SA and send a return every month. A farm that sells only to a dairy may fall outside this. In force since 1 July 2026. Government Gazette 54900, notices R7619 and R7620.', 'https://www.gov.za/sites/default/files/gcis_document/202606/%C2%A054900rg12011gon7619.pdf', '2026-12-23', '2027-06-23', 420, '{dairy}'),
  ('farm_za_raw_milk', 'farming', 'ZA', 'both', 'Raw milk may be sold only in some places', 'Raw milk for drinking may be sold only in the areas the regulations list. It must pass tests, come in a closed container, and say “Unpasteurised” or “Raw milk” on the label. Ask your municipality first. Regulation R1555 of 1997.', 'https://faolex.fao.org/docs/pdf/saf90528.pdf', '2026-12-23', '2027-06-23', 430, '{dairy}'),
  ('farm_za_claims', 'farming', 'ZA', 'both', 'Words such as organic and free range need proof', 'New regulations started in September 2026. A claim about how food was grown or raised must belong to a system that is registered with the Department of Agriculture. In June 2026 the Department published the first list it plans to register, with organic, free range and grass-fed on it. Ask the seller which system stands behind the claim.', 'https://www.gov.za/sites/default/files/gcis_document/202606/54853gon7597.pdf', '2026-12-23', '2027-03-23', 440, '{}'),
  ('farm_za_residues', 'farming', 'ZA', 'both', 'Limits for pesticide left on food', 'The law sets how much pesticide may be left in each food. Write down what you sprayed and when, and wait the number of days on the label before you harvest. Buyers may ask to see this record. Regulations on maximum limits for pesticide residues.', 'https://www.gov.za/documents/foodstuffs-cosmetics-and-disinfectants-act-regulations-maximum-limits-pesticide-residues-0', '2026-12-23', '2027-06-23', 450, '{vegetables,fruit,grain,nuts,honey}'),
  ('farm_za_export', 'farming', 'ZA', 'seller', 'Plants and crops for another country need a plant health certificate', 'Many countries ask for a phytosanitary certificate. It says that the crop was inspected and found free of pests. You register and apply online with the Department of Agriculture. Ask the buyer which papers their country wants before you harvest.', 'https://www.gov.za/services/export-permits/what-ecertification-ecert', '2026-12-23', '2027-06-23', 460, '{vegetables,fruit,grain,nuts,plants,feed}'),
  ('farm_help_market', 'farm_help', 'ZA', 'seller', 'Sell through a fresh produce market', 'You choose a market agent, register once and get a producer code. At the Joburg Market the agent usually keeps 5% to 9% of the sale, and the market 5%. The produce stays yours until the agent sells it.', 'https://joburgmarket.co.za/wp-content/uploads/2026/05/JM-Producers-Guide-2025-Oct-F.pdf', '2026-12-23', '2027-06-23', 510, '{vegetables,fruit}'),
  ('farm_help_finance', 'farm_help', 'ZA', 'seller', 'Blended Finance Scheme of the Land Bank', 'A grant together with a loan, for black-owned farms that can run as a business. In October 2026 the Land Bank stopped taking new applications for a while, because more people asked than there was money for. The government says that the scheme has not ended. Ask the Land Bank whether it is open again.', 'https://www.sanews.gov.za/south-africa/engagements-underway-resolve-blended-finance-scheme-pause', '2026-12-23', '2027-02-28', 520, '{}'),
  ('farm_help_adviser', 'farm_help', 'ZA', 'seller', 'Free advice from your province', 'Provincial departments of agriculture have advisers who help farmers with crops, animals, skills and support programmes. This link is for the Western Cape. In another province, ask the department there for its extension officer.', 'https://westerncape.gov.za/agriculture/service/agricultural-producer-support-and-development', '2026-12-23', '2027-06-23', 530, '{}'),
  ('farm_help_money', 'farm_help', 'ZA', 'seller', 'Wait for the money before the load leaves', 'A picture or a message that says somebody paid is not proof. Look in your own bank account, and wait until the payment has cleared. Do not pay anything back before your bank has checked it. This is the advice of SABRIC, the crime office of the South African banks.', 'https://www.sabric.co.za/how-to-stay-safe/', '2026-12-23', '2027-06-23', 505, '{}');

create table app.farm_requirements (
  code text primary key check (code ~ '^[a-z][a-z0-9_]{2,40}$'), country_code char(2) not null references app.country_config, rule_code text not null references app.trade_rules (code) on update cascade,
  produce text[] not null check (produce <> '{}'), title text not null, ask text not null, how_to_check text not null,
  may_not_apply boolean not null default false, sort int not null default 100, active boolean not null default true
);
insert into app.farm_requirements (code, country_code, rule_code, produce, title, ask, how_to_check, may_not_apply, sort) values
  ('za_farm_mark', 'ZA', 'farm_za_mark', '{livestock}', 'Registered animal mark', 'Your registered identification mark, and the name it is registered in.', 'Confirm the mark and the owner with the Registrar of Animal Identification, on 012 319 7637. Compare the name with the farm.', false, 10),
  ('za_farm_abattoir', 'ZA', 'farm_za_meat', '{meat}', 'Registered abattoir', 'The name and registration number of the abattoir where your animals are slaughtered.', 'Confirm with the veterinary services of the province that the abattoir is registered. Ask the abattoir whether this farm is a client.', false, 20),
  ('za_farm_premises', 'ZA', 'farm_za_premises', '{meat,dairy,processed}', 'Certificate of acceptability', 'The number of the certificate for the place where the food is cut, bottled, milled or packed, and the municipality that gave it. It may be the place of a partner.', 'Confirm the number and the address with environmental health at that municipality.', false, 30),
  ('za_farm_milk', 'ZA', 'farm_za_milk', '{dairy}', 'Registration with Milk SA', 'Your registration with Milk SA. Choose “does not apply” when you sell only to a dairy, and name the dairy.', 'Confirm the registration with Milk SA. When it does not apply, ask the dairy they name. Raw milk for drinking is allowed only in listed areas, so ask where they sell.', true, 40);

create table app.farm_papers (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, requirement_code text not null references app.farm_requirements on update cascade,
  applies boolean not null default true, details text not null check (length(details) between 5 and 2000), number text, valid_until date, file_id uuid references app.files on delete set null,
  status text not null default 'waiting' check (status in ('waiting','confirmed','refused','replaced')),
  source text, note text, confirmed_until date, reviewed_by uuid references app.users, reviewed_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(),
  check (status in ('waiting','replaced') or (reviewed_by is not null and note is not null)), check (status <> 'confirmed' or (source is not null and confirmed_until is not null)),
  check (valid_until is null or confirmed_until is null or confirmed_until <= valid_until)
);
create unique index farm_paper_waiting on app.farm_papers (organisation_id, requirement_code) where status = 'waiting';
create unique index farm_paper_confirmed on app.farm_papers (organisation_id, requirement_code) where status = 'confirmed';
create index farm_papers_queue on app.farm_papers (created_at) where status = 'waiting';

-- One harvest, or one group of animals, for sale.
create table app.farm_produce (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  kind text not null check (kind in ('vegetables','fruit','grain','nuts','eggs','poultry','livestock','meat','dairy','honey','plants','fibre','feed','processed')),
  name text not null, description text, quality text check (quality in ('class_1','class_2','class_3','lowest','unclassified','mixed')),
  quantity numeric(14,2) not null check (quantity > 0), unit text not null check (unit in ('kg','tonne','bag','crate','box','bunch','tray','dozen','head','litre','bale','each')), pack text, how_often text not null check (how_often in ('once','weekly','monthly')),
  available_from date not null, available_until date not null,
  -- Only the town. A farm's exact place is shared by the farmer after contact, because animals and equipment get stolen.
  town text not null, region_id uuid references app.country_regions, country_code char(2) not null references app.country_config,
  handover text not null check (handover in ('collect','deliver','both')), cold_store boolean not null default false, several_farms boolean not null default false,
  exports_to text[] not null default '{}', claim_proof text,
  price_from numeric(16,2) check (price_from > 0), currency char(3), price_unit text,
  is_public boolean not null default true, sold_out boolean not null default false,
  promised_at timestamptz, promised_by uuid references app.users, healthy_at timestamptz,   -- when the owner last said that the animals are healthy and free to move
  created_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector generated always as (setweight(to_tsvector('english', name), 'A') || setweight(to_tsvector('english', kind || ' ' || town || ' ' || coalesce(description, '')), 'B')) stored,
  check (available_until >= available_from), check (price_from is null or currency is not null), check (not is_public or promised_at is not null), check (not is_public or kind <> 'livestock' or healthy_at is not null)
);
create index farm_produce_org on app.farm_produce (organisation_id);
create index farm_produce_search on app.farm_produce using gin (search);
create index farm_produce_open on app.farm_produce (available_until) where is_public and not sold_out;
create trigger touch before update on app.farm_produce for each row execute function app.touch();

-- Which papers a kind of produce still needs. A country without rules has no way in, the same as for transport.
create function app.farm_missing(org uuid, what text) returns setof text language sql stable security definer set search_path = app, pg_temp as $$
  select r.code from organisations o join farm_requirements r on r.country_code = o.country_code and r.active and what = any(r.produce)
  where o.id = org and not exists (select 1 from farm_papers p where p.organisation_id = org and p.requirement_code = r.code and p.status = 'confirmed' and p.confirmed_until >= current_date) $$;
create function app.may_farm(org uuid, what text) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisations o where o.id = org and o.status = 'active' and not o.international and exists (select 1 from farm_requirements r where r.country_code = o.country_code and r.active))
    and exists (select 1 from feature_flags where key = 'farming' and enabled) and not exists (select 1 from farm_missing(org, what)) $$;
revoke execute on function app.farm_missing(uuid, text), app.may_farm(uuid, text) from public;

-- Diseases spread fast, so an advert for animals leaves the search when its owner has not confirmed their health for 30 days.
create view app.public_produce as
select f.id, f.organisation_id, f.kind, f.name, f.description, f.quality, f.quantity, f.unit, f.pack, f.how_often, f.available_from, f.available_until, f.town, f.region_id, f.country_code, f.handover, f.cold_store, f.several_farms, f.exports_to, f.claim_proof,
  f.price_from, f.currency, f.price_unit, f.healthy_at, f.created_at, f.updated_at, f.search, c.name as company, c.slug, c.verification_level, c.verified_on
from app.farm_produce f join app.public_companies c on c.id = f.organisation_id
where f.is_public and not f.sold_out and f.available_until >= current_date and (f.kind <> 'livestock' or f.healthy_at > now() - interval '30 days') and app.may_farm(f.organisation_id, f.kind);
revoke all on app.public_produce from app_user;

-- ---------- Who may read and write ----------
do $$ declare n text; begin foreach n in array array['farm_requirements','farm_papers','farm_produce'] loop
  execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;
create policy r on app.farm_requirements for select using (true);
create policy r on app.farm_papers for select using (app.can(organisation_id, 'docs.read') or app.staff_in('verify.decide', app.org_country(organisation_id)));
create policy r on app.farm_produce for select using (app.can(organisation_id, 'company.edit'));
grant insert, update, delete on app.farm_produce to app_user;
create policy w on app.farm_produce for all using (app.can(organisation_id, 'company.edit')) with check (app.can(organisation_id, 'company.edit'));
create policy files_farming on app.files for select using (exists (select 1 from app.farm_papers p where p.file_id = files.id and p.status = 'waiting' and app.staff_in('verify.decide', app.org_country(p.organisation_id))));

-- ---------- Pictures of a harvest ----------
alter table app.media add column produce_id uuid references app.farm_produce on delete cascade, drop constraint media_one_place,
  add constraint media_one_place check (num_nonnulls(story_id, opportunity_id, offering_id, produce_id, coalesce(project_id, showcase_id)) <= 1);
create index media_produce on app.media (produce_id) where produce_id is not null;

-- ---------- Questions for a lawyer ----------
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('farm_papers', 'Farming', 'Confirm the papers asked from farmers', 'A lawyer reads the farming rules and the four papers, says whether something is missing for animals, meat, milk, eggs and prepared food, and which duties Afrivexis has when it shows them to buyers.', 'Department of Agriculture', 'https://www.nda.gov.za/', 'ZA', true, 52),
  ('farm_claims', 'Farming', 'Confirm how organic and free range claims are handled', 'We ask for the system behind a claim, and show it as the words of the farmer. A lawyer says whether that is enough under the regulations of September 2026.', 'Department of Agriculture', 'https://www.nda.gov.za/', 'ZA', true, 53);

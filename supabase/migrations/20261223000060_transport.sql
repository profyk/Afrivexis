-- Truck and train companies advertise what they carry and where. An advert is public only while a person has confirmed the papers the law asks for on that kind of work.
-- The words of the law live in trade_rules with their official source. Here is which paper goes with which work.

insert into app.feature_flags (key, enabled, description, area) values ('transport', true, 'Truck and train companies can advertise. Their legal papers are checked first', 'Companies');

-- ---------- What the law and the labour agreements say ----------
insert into app.trade_rules (code, topic, country_code, audience, title, body, source_url, checked_on, check_again_on, sort) values
  ('transport_za_operator', 'transport', 'ZA', 'both', 'Trucks need a registered operator', 'The owner of a goods vehicle above 3,500 kg registers as its operator, and the vehicle shows a valid operator card. The operator controls the drivers, keeps the vehicle fit for the road and follows the rules for loads. National Road Traffic Act 93 of 1996, sections 45 to 49.', 'https://d7.westerncape.gov.za/sites/www.westerncape.gov.za/files/documents/2010/7/national_road_traffic_act_93_of_1996.pdf', '2026-12-23', '2027-06-23', 210),
  ('transport_za_driver', 'transport', 'ZA', 'both', 'Drivers need a professional driving permit', 'Anyone who drives a goods vehicle above 3,500 kg for an income carries a professional driving permit next to the licence. The company may not let anybody drive without one.', 'https://www.gov.za/services/driving-licence/professional-driving-permit', '2026-12-23', '2027-06-23', 220),
  ('transport_za_council', 'transport', 'ZA', 'both', 'The road freight agreement between employers and unions', 'The main agreement of the National Bargaining Council for the Road Freight and Logistics Industry covers companies that move goods by road for payment. The Minister extended it to companies outside the council until 28 February 2027. The Road Freight Association, NEASA and CEOSA signed for employers. The unions SATAWU, MTWU and TASWU signed for workers. An owner-driver also registers with the council and keeps to the limits on hours. Government Gazette 54424, notice R7319.', 'https://www.gov.za/sites/default/files/gcis_document/202603/54424rg11966gon7319.pdf', '2026-12-23', '2027-02-28', 230),
  ('transport_za_unions', 'transport', 'ZA', 'both', 'Workers may join a union', 'Every worker has the right to join a trade union and take part in its work. Nobody may treat a worker badly for that, or make somebody join or leave a union. Labour Relations Act 66 of 1995, sections 4 and 5.', 'https://www.gov.za/sites/default/files/gcis_document/201409/act66-1995labourrelations.pdf', '2026-12-23', '2027-06-23', 240),
  ('transport_za_injury', 'transport', 'ZA', 'both', 'Cover for workers who get hurt', 'Employers register with the Compensation Fund and pay into it. When a contractor has not done so, the business that hired the contractor may have to pay instead. Ask for a letter of good standing. Compensation for Occupational Injuries and Diseases Act 130 of 1993, section 89.', 'https://www.gov.za/sites/default/files/gcis_document/201409/act130of1993.pdf', '2026-12-23', '2027-06-23', 250),
  ('transport_za_border', 'transport', 'ZA', 'both', 'Trucks that cross a border need a permit', 'A vehicle above 3,500 kg that carries goods into, out of or through South Africa needs a cross-border permit. A carrier from one country may usually not move goods between two places inside another country. Cross-Border Road Transport Act 4 of 1998, sections 25 and 31.', 'https://www.gov.za/sites/default/files/gcis_document/201409/a4-98.pdf', '2026-12-23', '2027-06-23', 260),
  ('transport_za_dangerous', 'transport', 'ZA', 'both', 'Dangerous goods by road', 'Fuel, gas, chemicals and other dangerous goods may travel only in the way the law sets out. The driver is 25 or older, has had approved training and holds a permit for dangerous goods. National Road Traffic Act, section 54.', 'https://www.gov.za/services/driving-licence/professional-driving-permit', '2026-12-23', '2027-06-23', 270),
  ('transport_za_rail_permit', 'transport', 'ZA', 'both', 'Trains need a safety permit', 'Nobody may run a railway or a train without a valid safety permit from the Railway Safety Regulator. Running without one is an offence. The permit names the kinds of work it covers. New permit regulations were published for comment in July 2026, so look at the regulator''s website for changes. Railway Safety Act 30 of 2024, section 30.', 'https://www.rsr.org.za/wp-content/uploads/2025/08/Railway-Safety-Act_-Updated-01.08.25.pdf', '2026-12-23', '2027-03-23', 280),
  ('transport_za_rail_access', 'transport', 'ZA', 'both', 'Trains need the right to use the track', 'Private train companies need room on the timetable and a contract with the owner of the track. On the national freight network that is the Transnet Rail Infrastructure Manager.', 'https://www.sanews.gov.za/south-africa/transnet-opens-rail-network-private-train-operators', '2026-12-23', '2027-03-23', 290),
  ('transport_za_sadc', 'transport', 'ZA', 'both', 'What SADC countries agreed on transport', 'The SADC protocol of 1996 asks its members to work towards the same rules on access to transport markets, vehicle loads, third-party insurance and railways. Each country still gives its own permits, so ask at every border on the way.', 'https://africanlii.org/akn/aa-sadc/act/protocol/1996/transport-communications-and-meteorology/eng@1996-08-24', '2026-12-23', '2027-12-23', 300);

create table app.transport_requirements (
  code text primary key check (code ~ '^[a-z][a-z0-9_]{2,40}$'), country_code char(2) not null references app.country_config, rule_code text not null references app.trade_rules (code) on update cascade,
  mode text not null check (mode in ('road','rail','both')), applies text not null check (applies in ('always','cross_border','dangerous_goods')),
  title text not null, ask text not null, how_to_check text not null,       -- what the company gives us, and what the reviewer does with it
  may_not_apply boolean not null default false,                              -- some companies are outside a rule, for example with light vehicles only
  sort int not null default 100, active boolean not null default true
);
insert into app.transport_requirements (code, country_code, rule_code, mode, applies, title, ask, how_to_check, may_not_apply, sort) values
  ('za_operator', 'ZA', 'transport_za_operator', 'road', 'always', 'Operator cards', 'The name of the registered operator and the number of vehicles with a valid operator card. Choose “does not apply” when every vehicle is 3,500 kg or lighter.', 'Compare the operator name with the company. Look at a card for at least one vehicle, or ask the registering authority.', true, 10),
  ('za_drivers', 'ZA', 'transport_za_driver', 'road', 'always', 'Professional driving permits', 'How many drivers you have, and how you make sure that each permit is valid. Leave out names and ID numbers.', 'Read the answer. Ask how often permits are checked, and who does it.', true, 20),
  ('za_council', 'ZA', 'transport_za_council', 'road', 'always', 'Registration with the road freight bargaining council', 'Your registration number with the council, or its letter. An owner-driver registers too.', 'Confirm the number with the council, on 0861 777 996 or through nbcrfli.org.za.', true, 30),
  ('za_injury', 'ZA', 'transport_za_injury', 'both', 'always', 'Letter of good standing', 'The number of your letter from the Compensation Fund, and the date it ends. Choose “does not apply” when nobody works for you.', 'Check the letter with the Compensation Fund. False letters are common, so do not rely on the paper alone.', true, 40),
  ('za_border', 'ZA', 'transport_za_border', 'road', 'cross_border', 'Cross-border permit', 'The permit number, the countries it covers and the date it ends. Choose “does not apply” when every vehicle is 3,500 kg or lighter.', 'Confirm the permit and its countries with the Cross-Border Road Transport Agency, on 012 471 2000.', true, 50),
  ('za_dangerous_road', 'ZA', 'transport_za_dangerous', 'road', 'dangerous_goods', 'Dangerous goods by road', 'Which classes you carry, how the vehicles are marked, and that your drivers hold the dangerous goods permit.', 'Look at a card or permit that names dangerous goods. When in doubt, refuse and ask a specialist.', false, 60),
  ('za_rail_permit', 'ZA', 'transport_za_rail_permit', 'rail', 'always', 'Railway safety permit', 'The number of the safety permit, the work it covers and the date it ends.', 'Confirm the permit with the Railway Safety Regulator, and that it covers running trains.', false, 70),
  ('za_rail_access', 'ZA', 'transport_za_rail_access', 'rail', 'always', 'Right to use the track', 'Who owns the track you use, and the reference of your access contract. Leave out the price.', 'Confirm with the owner of the track.', false, 80),
  ('za_rail_labour', 'ZA', 'transport_za_unions', 'rail', 'always', 'Labour agreement for rail workers', 'Which bargaining council or agreement with a union covers your workers. If there is none yet, say so and choose “does not apply”.', 'The road freight agreement does not cover trains. Look at the agreement they name.', true, 90),
  ('za_dangerous_rail', 'ZA', 'transport_za_rail_permit', 'rail', 'dangerous_goods', 'Dangerous goods by rail', 'The part of your safety permit that allows dangerous goods, and the classes you carry.', 'Confirm with the Railway Safety Regulator that the permit covers dangerous goods.', false, 100);

-- ---------- A company's papers ----------
create table app.transport_papers (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, requirement_code text not null references app.transport_requirements on update cascade,
  applies boolean not null default true, details text not null check (length(details) between 5 and 2000), number text, valid_until date, file_id uuid references app.files on delete set null,
  status text not null default 'waiting' check (status in ('waiting','confirmed','refused','replaced')),
  source text, note text, confirmed_until date, reviewed_by uuid references app.users, reviewed_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(),
  check (status in ('waiting','replaced') or (reviewed_by is not null and note is not null)), check (status <> 'confirmed' or (source is not null and confirmed_until is not null)),
  check (valid_until is null or confirmed_until is null or confirmed_until <= valid_until)
);
-- A renewal waits beside the paper that is still valid, so nobody disappears while we look.
create unique index transport_paper_waiting on app.transport_papers (organisation_id, requirement_code) where status = 'waiting';
create unique index transport_paper_confirmed on app.transport_papers (organisation_id, requirement_code) where status = 'confirmed';
create index transport_papers_queue on app.transport_papers (created_at) where status = 'waiting';

-- ---------- What they advertise ----------
create table app.transport_services (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  mode text not null check (mode in ('road','rail')), title text not null, description text not null,
  from_place text not null, from_country char(2) not null check (from_country ~ '^[A-Z]{2}$'), to_place text not null, to_country char(2) not null check (to_country ~ '^[A-Z]{2}$'), through text[] not null default '{}',
  cross_border boolean not null generated always as (from_country <> to_country or through <> '{}') stored,
  frequency text not null check (frequency in ('daily','weekly','monthly','on_request')), both_ways boolean not null default false,
  goods text[] not null check (goods <> '{}' and goods <@ '{general,refrigerated,bulk,containers,vehicles,livestock,oversize}'::text[]), dangerous_goods boolean not null default false,
  vehicles text, max_load_tonnes numeric(10,2) check (max_load_tonnes > 0), carried_by text not null check (carried_by in ('own','partners')), tracking boolean not null default false, insured boolean not null default false,
  price_from numeric(16,2) check (price_from > 0), currency char(3), price_unit text, is_public boolean not null default true,
  promised_at timestamptz, promised_by uuid references app.users,             -- who agreed to the rules for carriers, and when
  created_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector generated always as (setweight(to_tsvector('english', title || ' ' || from_place || ' ' || to_place), 'A') || setweight(to_tsvector('english', description || ' ' || coalesce(vehicles, '')), 'B')) stored,
  check (price_from is null or currency is not null), check (not is_public or promised_at is not null)
);
create index transport_services_org on app.transport_services (organisation_id);
create index transport_services_search on app.transport_services using gin (search);
create trigger touch before update on app.transport_services for each row execute function app.touch();

-- Which papers a kind of work still needs. A country without a list has no way in, so nobody is public under rules we never read.
create function app.transport_missing(org uuid, by_mode text, border boolean, dangerous boolean) returns setof text language sql stable security definer set search_path = app, pg_temp as $$
  select r.code from organisations o join transport_requirements r on r.country_code = o.country_code and r.active and r.mode in (by_mode, 'both') and (r.applies = 'always' or (r.applies = 'cross_border' and border) or (r.applies = 'dangerous_goods' and dangerous))
  where o.id = org and not exists (select 1 from transport_papers p where p.organisation_id = org and p.requirement_code = r.code and p.status = 'confirmed' and p.confirmed_until >= current_date) $$;
create function app.may_carry(org uuid, by_mode text, border boolean, dangerous boolean) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisations o where o.id = org and o.status = 'active' and not o.international and exists (select 1 from transport_requirements r where r.country_code = o.country_code and r.active and r.mode = by_mode and r.applies = 'always'))
    and exists (select 1 from feature_flags where key = 'transport' and enabled) and not exists (select 1 from transport_missing(org, by_mode, border, dangerous)) $$;
revoke execute on function app.transport_missing(uuid, text, boolean, boolean), app.may_carry(uuid, text, boolean, boolean) from public;

create view app.public_transport as
select t.id, t.organisation_id, t.mode, t.title, t.description, t.from_place, t.from_country, t.to_place, t.to_country, t.through, t.cross_border, t.frequency, t.both_ways, t.goods, t.dangerous_goods, t.vehicles, t.max_load_tonnes, t.carried_by, t.tracking, t.insured,
  t.price_from, t.currency, t.price_unit, t.created_at, t.updated_at, t.search, c.name as company, c.slug, c.country_code, c.city, c.verification_level, c.verified_on
from app.transport_services t join app.public_companies c on c.id = t.organisation_id where t.is_public and app.may_carry(t.organisation_id, t.mode, t.cross_border, t.dangerous_goods);
revoke all on app.public_transport from app_user;

-- ---------- Who may read and write ----------
do $$ declare n text; begin foreach n in array array['transport_requirements','transport_papers','transport_services'] loop
  execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;
create policy r on app.transport_requirements for select using (true);
create policy r on app.transport_papers for select using (app.can(organisation_id, 'docs.read') or app.staff_in('verify.decide', app.org_country(organisation_id)));
create policy r on app.transport_services for select using (app.can(organisation_id, 'company.edit'));
grant insert, update, delete on app.transport_services to app_user;
create policy w on app.transport_services for all using (app.can(organisation_id, 'company.edit')) with check (app.can(organisation_id, 'company.edit'));

-- A reviewer opens the file of a paper only while it waits for a decision, and only for companies in their own countries.
create policy files_transport on app.files for select using (exists (select 1 from app.transport_papers p where p.file_id = files.id and p.status = 'waiting' and app.staff_in('verify.decide', app.org_country(p.organisation_id))));

-- ---------- Questions for a lawyer ----------
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('transport_papers', 'Transport', 'Confirm the papers asked from truck and train companies', 'A lawyer reads the list of papers and the ten transport rules, says whether something is missing, and which duties Afrivexis has when it shows a carrier to buyers.', 'Department of Transport', 'https://www.transport.gov.za/', 'ZA', true, 50),
  ('transport_labour', 'Transport', 'Confirm how labour agreements are described', 'A labour lawyer reads what we say about the road freight agreement, trade unions and rail workers. The road agreement ends on 28 February 2027, so the text must be read again before that day.', 'Department of Employment and Labour', 'https://www.labour.gov.za/', 'ZA', true, 51);

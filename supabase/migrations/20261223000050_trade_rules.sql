-- African trade rules as a reference: which agreement may lower customs duty between two countries, and which proof buyers and sellers need. Information with its official source, never advice.
-- Every row says where it comes from and when a person must look again. A row past that day is no longer shown as current.
create table app.trade_areas (
  code text primary key check (code ~ '^[A-Za-z]{2,12}$'), name text not null, kind text not null check (kind in ('customs_union','free_trade_area')),
  lowers text not null, needs text not null, proof text,   -- what may be cheaper, what the goods and the seller need, and the name of the paper
  rank int not null,                                       -- when two countries share several agreements, the lowest number is shown
  source_url text not null check (source_url ~ '^https://'), checked_on date not null, check_again_on date not null, active boolean not null default true,
  updated_by uuid references app.users, updated_at timestamptz not null default now(), check (check_again_on > checked_on)
);
create table app.trade_area_members (
  area_code text not null references app.trade_areas on delete cascade, country_code char(2) not null check (country_code ~ '^[A-Z]{2}$'),
  status text not null check (status in ('trading','waiting')), note text,   -- waiting: named in the agreement, but the lower duty does not apply yet
  source_url text not null check (source_url ~ '^https://'), checked_on date not null, check_again_on date not null,
  primary key (area_code, country_code), check (check_again_on > checked_on)
);
create table app.trade_rules (
  id uuid primary key default gen_random_uuid(), code text not null unique check (code ~ '^[a-z][a-z0-9_]{2,60}$'), topic text not null default 'trade' check (topic in ('trade','transport')),
  area_code text references app.trade_areas on delete cascade, country_code char(2) check (country_code ~ '^[A-Z]{2}$'),   -- empty means everywhere
  audience text not null check (audience in ('both','buyer','seller')), title text not null, body text not null,
  source_url text not null check (source_url ~ '^https://'), checked_on date not null, check_again_on date not null, sort int not null default 100, active boolean not null default true,
  updated_by uuid references app.users, updated_at timestamptz not null default now(), check (check_again_on > checked_on)
);
do $$ declare n text; begin foreach n in array array['trade_areas','trade_area_members','trade_rules'] loop
  execute format('alter table app.%I enable row level security', n); execute format('create policy everyone_reads on app.%I for select to app_user using (true)', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;

-- The admin panel upgrade creates the same permission. Either one may run first.
insert into app.permissions (code, scope, description) values ('rules.manage', 'staff', 'Keep country and trade rules up to date with their official source') on conflict do nothing;
insert into app.role_permissions (role_code, permission_code) values ('super_admin', 'rules.manage'), ('compliance_officer', 'rules.manage') on conflict do nothing;
insert into app.feature_flags (key, enabled, description, area) values ('trade_rules', true, 'African trade agreements on products, and the page that checks two countries', 'Companies');

insert into app.trade_areas (code, name, kind, rank, proof, lowers, needs, source_url, checked_on, check_again_on) values
  ('SACU', 'Southern African Customs Union', 'customs_union', 1, null, 'Goods grown or made in one member country move to another without customs duty.', 'The goods must be grown or made in a member country, and declared at the border. VAT is still charged.',
   'https://www.sars.gov.za/legal-counsel/international-treaties-agreements/trade-agreements/sacu/', '2026-12-23', '2027-12-23'),
  ('SADC', 'SADC Free Trade Area', 'free_trade_area', 2, 'SADC certificate of origin', 'Most goods made in a member country can enter another without customs duty.', 'The goods must meet the SADC rules of origin, travel directly between member countries and have a SADC certificate of origin.',
   'https://www.mauritiustrade.mu/en/trade-agreements/sadc', '2026-12-23', '2027-03-23'),
  ('AfCFTA', 'African Continental Free Trade Area', 'free_trade_area', 3, 'AfCFTA certificate of origin', 'Customs duty on most goods is falling step by step. Some goods are left out or wait for a later round.', 'The goods must meet the AfCFTA rules of origin, travel directly between member countries and have proof of origin.',
   'https://www.thedtic.gov.za/wp-content/uploads/PC-Trade-Status-Trade-Relations-Negotiations.-17-Nov-2026.pdf', '2026-12-23', '2027-03-23');
insert into app.trade_area_members (area_code, country_code, status, note, source_url, checked_on, check_again_on)
select *, date '2026-12-23', date '2026-12-23' + case when a = 'SACU' then 365 else 90 end from (
  select 'SACU', c, 'trading', null, 'https://www.sars.gov.za/legal-counsel/international-treaties-agreements/trade-agreements/sacu/' from unnest('{BW,LS,NA,SZ,ZA}'::text[]) c
  union all
  select 'SADC', c, 'trading', null, 'https://www.mauritiustrade.mu/en/trade-agreements/sadc' from unnest('{BW,LS,MG,MU,MW,MZ,NA,SC,SZ,TZ,ZA,ZM,ZW}'::text[]) c
  union all
  select 'SADC', c, 'waiting', 'It has joined, and does not apply the lower duties yet.', 'https://www.thedtic.gov.za/wp-content/uploads/PC-Trade-Status-Trade-Relations-Negotiations.-17-Nov-2026.pdf' from unnest('{AO}'::text[]) c
  union all
  select 'SADC', c, 'waiting', 'A member of SADC that has not joined the free trade area yet.', 'https://www.mauritiustrade.mu/en/trade-agreements/sadc' from unnest('{CD,KM}'::text[]) c
  union all
  select 'AfCFTA', c, 'trading', null, 'https://www.thedtic.gov.za/wp-content/uploads/PC-Trade-Status-Trade-Relations-Negotiations.-17-Nov-2026.pdf' from unnest('{BI,CM,DZ,EG,ET,GH,GM,KE,MA,NG,RW,SL,TN,UG,ZA}'::text[]) c
  union all
  select 'AfCFTA', c, 'trading', null, 'https://www.tralac.org/resources/by-region/cfta.html' from unnest('{BW,LS,MU,MW,MZ,NA,SC,SZ,TZ,ZM}'::text[]) c
) x (a, c, s, n, u);
insert into app.trade_rules (code, area_code, country_code, audience, title, body, source_url, checked_on, check_again_on, sort) values
  ('origin_made_in', null, null, 'both', 'What counts is where the goods are made', 'An African agreement covers goods grown or made in its member countries. Goods from elsewhere do not count, even when an African company sells them. Goods made from imported parts count only when enough of the work or value is African.', 'https://au-afcfta.org/wp-content/uploads/2024/02/EN-UPDATED-ANNEX-2-JAN-2024.pdf', '2026-12-23', '2027-06-23', 10),
  ('afcfta_proof', 'AfCFTA', null, 'both', 'Proof of origin for AfCFTA', 'The authority in the country that exports issues the certificate. For a shipment worth up to US$5,000, any exporter may write an origin declaration on the invoice instead. Either one is valid for 12 months.', 'https://au-afcfta.org/wp-content/uploads/2024/02/EN-UPDATED-ANNEX-2-JAN-2024.pdf', '2026-12-23', '2027-06-23', 20),
  ('afcfta_records', 'AfCFTA', null, 'seller', 'Keep your papers for five years', 'An exporter keeps a copy of the application for a certificate, and the papers behind it, for at least five years.', 'https://au-afcfta.org/wp-content/uploads/2024/02/EN-UPDATED-ANNEX-2-JAN-2024.pdf', '2026-12-23', '2027-06-23', 30),
  ('afcfta_za_register', 'AfCFTA', 'ZA', 'seller', 'Register with SARS before your first AfCFTA shipment', 'A South African exporter or producer registers with SARS for AfCFTA first. Applications are made online.', 'https://www.sars.gov.za/latest-news/automation-of-customs-excise-african-continental-free-trade-area-afcfta-agreement/', '2026-12-23', '2027-06-23', 40),
  ('afcfta_tariff_book', 'AfCFTA', null, 'both', 'Look up the duty for your product', 'The AfCFTA e-Tariff Book shows each country''s offer by HS code. The customs office of the importing country has the final word.', 'https://etariff.au-afcfta.org/', '2026-12-23', '2027-06-23', 50),
  ('sadc_origin', 'SADC', null, 'both', 'How goods qualify under SADC', 'Goods are grown or made entirely in member countries, or worked on enough there. Each product has its own rule. The certificate goes with the import declaration.', 'https://www.sadc.int/sites/default/files/2021-08/3._Rules_of_Origin__Exporters_Guide_Manual.pdf', '2026-12-23', '2027-06-23', 60),
  ('sacu_za_vat', 'SACU', 'ZA', 'buyer', 'VAT on goods from the customs union', 'South Africa charges no customs duty on goods made in Botswana, Eswatini, Lesotho or Namibia. It still charges VAT when they come in.', 'https://www.sars.gov.za/wp-content/uploads/Ops/Guides/Legal-CE-G06-Value-added-tax-levied-on-the-importation-of-goods-into-South-Africa.pdf', '2026-12-23', '2027-06-23', 70);

-- What an African supplier says it can give. Buyers see it as the supplier's own words.
alter table app.company_offerings add column origin_proof text[] not null default '{}';
create or replace view app.public_products as
select f.id, f.organisation_id, f.name, f.category, f.description, f.sector_id, f.condition, f.made_in, f.price_from, f.currency, f.price_unit, f.minimum_order, f.lead_time_days, f.delivers_to, f.delivery_terms, f.hs_code,
  f.warranty, f.after_sales, f.updated_at, f.search, c.name as company, c.slug, c.country_code, c.city, c.verification_level, c.verified_on, c.international, c.operating_countries, c.export_markets, f.origin_proof
from app.company_offerings f join app.public_companies c on c.id = f.organisation_id
where f.kind = 'product' and f.is_public and f.review_status in ('not_needed','approved') and (not c.international or f.review_status = 'approved');

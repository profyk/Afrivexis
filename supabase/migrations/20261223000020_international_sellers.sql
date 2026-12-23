-- Companies outside Africa may show products to African buyers. They follow stricter rules than African members:
-- a full company check, a plan and a person who looks at every product come first, and African suppliers are always listed first.

-- ---------- Countries people may sell from ----------
-- The African rows keep their meaning (planned, preparing, active, paused). A row outside Africa never opens for members. It only says whether companies there may sell.
alter table app.country_config add column continent text not null default 'Africa' check (continent in ('Africa','Asia','Europe','North America','South America','Oceania')),
  add column may_sell boolean not null default false,
  add constraint sellers_are_abroad check (case when continent = 'Africa' then not may_sell else status = 'planned' end);
insert into app.country_config (code, name, currency, timezone, continent, may_sell)
select code, name, currency, timezone, continent, true from (values
  ('AE','United Arab Emirates','AED','Asia/Dubai','Asia'), ('BD','Bangladesh','BDT','Asia/Dhaka','Asia'), ('BH','Bahrain','BHD','Asia/Bahrain','Asia'), ('CN','China','CNY','Asia/Shanghai','Asia'),
  ('HK','Hong Kong','HKD','Asia/Hong_Kong','Asia'), ('ID','Indonesia','IDR','Asia/Jakarta','Asia'), ('IL','Israel','ILS','Asia/Jerusalem','Asia'), ('IN','India','INR','Asia/Kolkata','Asia'),
  ('JO','Jordan','JOD','Asia/Amman','Asia'), ('JP','Japan','JPY','Asia/Tokyo','Asia'), ('KR','South Korea','KRW','Asia/Seoul','Asia'), ('KW','Kuwait','KWD','Asia/Kuwait','Asia'),
  ('LK','Sri Lanka','LKR','Asia/Colombo','Asia'), ('MY','Malaysia','MYR','Asia/Kuala_Lumpur','Asia'), ('OM','Oman','OMR','Asia/Muscat','Asia'), ('PH','Philippines','PHP','Asia/Manila','Asia'),
  ('PK','Pakistan','PKR','Asia/Karachi','Asia'), ('QA','Qatar','QAR','Asia/Qatar','Asia'), ('SA','Saudi Arabia','SAR','Asia/Riyadh','Asia'), ('SG','Singapore','SGD','Asia/Singapore','Asia'),
  ('TH','Thailand','THB','Asia/Bangkok','Asia'), ('TR','Türkiye','TRY','Europe/Istanbul','Asia'), ('TW','Taiwan','TWD','Asia/Taipei','Asia'), ('VN','Vietnam','VND','Asia/Ho_Chi_Minh','Asia'),
  ('AT','Austria','EUR','Europe/Vienna','Europe'), ('BE','Belgium','EUR','Europe/Brussels','Europe'), ('BG','Bulgaria','EUR','Europe/Sofia','Europe'), ('CH','Switzerland','CHF','Europe/Zurich','Europe'),
  ('CY','Cyprus','EUR','Asia/Nicosia','Europe'), ('CZ','Czechia','CZK','Europe/Prague','Europe'), ('DE','Germany','EUR','Europe/Berlin','Europe'), ('DK','Denmark','DKK','Europe/Copenhagen','Europe'),
  ('EE','Estonia','EUR','Europe/Tallinn','Europe'), ('ES','Spain','EUR','Europe/Madrid','Europe'), ('FI','Finland','EUR','Europe/Helsinki','Europe'), ('FR','France','EUR','Europe/Paris','Europe'),
  ('GB','United Kingdom','GBP','Europe/London','Europe'), ('GR','Greece','EUR','Europe/Athens','Europe'), ('HR','Croatia','EUR','Europe/Zagreb','Europe'), ('HU','Hungary','HUF','Europe/Budapest','Europe'),
  ('IE','Ireland','EUR','Europe/Dublin','Europe'), ('IT','Italy','EUR','Europe/Rome','Europe'), ('LT','Lithuania','EUR','Europe/Vilnius','Europe'), ('LU','Luxembourg','EUR','Europe/Luxembourg','Europe'),
  ('LV','Latvia','EUR','Europe/Riga','Europe'), ('MT','Malta','EUR','Europe/Malta','Europe'), ('NL','Netherlands','EUR','Europe/Amsterdam','Europe'), ('NO','Norway','NOK','Europe/Oslo','Europe'),
  ('PL','Poland','PLN','Europe/Warsaw','Europe'), ('PT','Portugal','EUR','Europe/Lisbon','Europe'), ('RO','Romania','RON','Europe/Bucharest','Europe'), ('RS','Serbia','RSD','Europe/Belgrade','Europe'),
  ('SE','Sweden','SEK','Europe/Stockholm','Europe'), ('SI','Slovenia','EUR','Europe/Ljubljana','Europe'), ('SK','Slovakia','EUR','Europe/Bratislava','Europe'), ('UA','Ukraine','UAH','Europe/Kyiv','Europe'),
  ('CA','Canada','CAD','America/Toronto','North America'), ('MX','Mexico','MXN','America/Mexico_City','North America'), ('US','United States','USD','America/New_York','North America'),
  ('AR','Argentina','ARS','America/Argentina/Buenos_Aires','South America'), ('BR','Brazil','BRL','America/Sao_Paulo','South America'), ('CL','Chile','CLP','America/Santiago','South America'),
  ('CO','Colombia','COP','America/Bogota','South America'), ('PE','Peru','PEN','America/Lima','South America'),
  ('AU','Australia','AUD','Australia/Sydney','Oceania'), ('NZ','New Zealand','NZD','Pacific/Auckland','Oceania')) x(code, name, currency, timezone, continent);

-- ---------- The seller's account ----------
alter table app.organisations add column international boolean not null default false,
  add constraint international_seller check (not international or (kind = 'registered' and supplies and not buys and registration_number is not null and official_url is not null));
drop index app.company_order;
create index company_order on app.organisations (international, verification_level desc, name, id) where status = 'active';

-- What a seller from abroad may do: run the account, show products and answer buyers. A permission added later stays closed to them until someone opens it here.
alter table app.permissions add column international boolean not null default false;
update app.permissions set international = true where scope = 'organisation' and code in ('org.read','members.read','members.manage','members.invite','owners.manage','org.edit','activity.read','support.approve','org.close',
  'company.edit','docs.manage','docs.read','network.request','quote.manage','quote.read','billing.read','billing.manage','projects.read','projects.manage');
create or replace function app.can(org uuid, perm text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (
    select 1 from organisation_members m
    join organisations o on o.id = m.organisation_id
    join member_roles r on r.membership_id = m.id
    join role_permissions rp on rp.role_code = r.role_code and rp.permission_code = perm
    join permissions p on p.code = perm and p.scope = 'organisation'
    where m.organisation_id = org and m.user_id = uid() and m.status = 'active' and (p.international or not o.international)
      and (p.read_only and o.status in ('active','suspended','closing')
        or (o.status = 'active' and not (o.institution_status = 'pending' and exists (select 1 from feature_flags f where f.key = 'institutions_wait_for_approval' and f.enabled)))))
$$;

-- ---------- Checks and the plan ----------
alter table app.verification_checks drop constraint verification_checks_check_type_check,
  add constraint verification_checks_check_type_check check (check_type in ('email','phone','identity','company_register','tax','licence','certificate','reference','address','sanctions','other'));
alter table app.subscription_plans drop constraint subscription_plans_audience_check, add constraint subscription_plans_audience_check check (audience in ('person','organisation','international'));
-- The price is a proposal. The owner has not approved it, nothing is on sale, and it can be changed under Plans and prices.
insert into app.subscription_plans (code, name, description, audience, price_minor, currency, billing_interval, indicative, sort) values
  ('international', 'International seller', 'For a company outside Africa that sells to African businesses. The company check comes first, and paying never changes its result.', 'international', 9900, 'USD', 'month', true, 6);
insert into app.plan_entitlements (plan_code, key, value, label) values
  ('international', 'international_products', 50, 'Products shown to African buyers'), ('international', 'members', 5, 'Team members'), ('international', 'video_uploads', 5, 'Uploaded videos');

-- The one rule for being visible: the feature and the country are on, the registration check is still valid, and a plan is running. Paying alone is never enough.
create function app.may_sell_here(org uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisations o join country_config c on c.code = o.country_code and c.may_sell where o.id = org and o.international and o.status = 'active')
    and exists (select 1 from feature_flags where key = 'international_sellers' and enabled)
    and exists (select 1 from verification_cases v where v.organisation_id = org and v.level = 2 and v.status = 'approved' and v.expires_on >= current_date)
    and exists (select 1 from subscriptions s join plan_entitlements e on e.plan_code = s.plan_code and e.key = 'international_products' and e.value > 0
      where s.organisation_id = org and s.status = 'active' and (s.ends_at is null or s.ends_at > now())) $$;
revoke execute on function app.may_sell_here(uuid) from public;
grant execute on function app.may_sell_here(uuid) to app_user;

create or replace view app.public_companies as
select o.id, c.slug, o.name, o.kind, o.institution_type, o.institution_status, o.buys, o.supplies, o.country_code,
  o.verification_level, o.verified_on, o.verification_expires_on, o.created_at,
  c.tagline, c.description, c.company_types, c.city, c.region_id, c.languages, c.operating_countries, c.export_markets,
  c.capacity, c.minimum_order, c.export_experience, c.founded_year, c.logo_file_id, c.updated_at,
  case when (c.visibility->>'website')::boolean is not false then c.website end as website,
  case when (c.visibility->>'size_range')::boolean then c.size_range end as size_range,
  case when (c.visibility->>'registration_number')::boolean then o.registration_number end as registration_number,
  case when (c.visibility->>'public_email')::boolean then c.public_email end as public_email,
  case when (c.visibility->>'public_phone')::boolean then c.public_phone end as public_phone,
  case when (c.visibility->>'address')::boolean then c.address end as address,
  case when (c.visibility->>'ownership_labels')::boolean then c.ownership_labels else '{}'::text[] end as ownership_labels,
  c.sector_details, o.international
from app.organisations o join app.company_profiles c on c.organisation_id = o.id
where c.published and o.status = 'active' and (not o.international or app.may_sell_here(o.id));

-- ---------- Products ----------
alter table app.company_offerings
  add column sector_id uuid references app.sectors, add column condition text check (condition in ('new','refurbished','used')), add column made_in char(2) check (made_in ~ '^[A-Z]{2}$'),
  add column price_from numeric(16,2) check (price_from > 0), add column currency char(3), add column price_unit text, add column minimum_order text, add column lead_time_days int check (lead_time_days between 0 and 3650),
  add column delivers_to text[] not null default '{}', add column delivery_terms text check (delivery_terms in ('EXW','FCA','FAS','FOB','CFR','CIF','CPT','CIP','DAP','DPU','DDP')), add column hs_code text check (hs_code ~ '^[0-9]{6,10}$'),
  add column warranty text, add column after_sales text, add column lawful boolean not null default false,
  add column review_status text not null default 'not_needed' check (review_status in ('not_needed','waiting','approved','refused')), add column review_note text, add column reviewed_by uuid references app.users, add column reviewed_at timestamptz,
  add column updated_at timestamptz not null default now(),
  add column search tsvector generated always as (setweight(to_tsvector('english', name), 'A') || setweight(to_tsvector('english', coalesce(category, '') || ' ' || coalesce(description, '')), 'B')) stored,
  add constraint priced_in check (price_from is null or currency is not null);
create index offerings_search on app.company_offerings using gin (search);
create index offerings_sector on app.company_offerings (sector_id) where kind = 'product' and is_public;
create index offerings_waiting on app.company_offerings (updated_at) where review_status = 'waiting';

-- A member can never approve their own product: whatever a member writes on an international account waits for a person. Runs as the caller, so staff work done by the system is left alone.
create function app.review_products() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin
  new.updated_at := now();
  if current_user = 'app_user' then
    new.review_status := case when (select international from organisations where id = new.organisation_id) then 'waiting' else 'not_needed' end;
    new.review_note := null; new.reviewed_by := null; new.reviewed_at := null;
  end if;
  return new;
end $$;
create trigger review before insert or update on app.company_offerings for each row execute function app.review_products();

create view app.public_products as
select f.id, f.organisation_id, f.name, f.category, f.description, f.sector_id, f.condition, f.made_in, f.price_from, f.currency, f.price_unit, f.minimum_order, f.lead_time_days, f.delivers_to, f.delivery_terms, f.hs_code,
  f.warranty, f.after_sales, f.updated_at, f.search, c.name as company, c.slug, c.country_code, c.city, c.verification_level, c.verified_on, c.international, c.operating_countries, c.export_markets
from app.company_offerings f join app.public_companies c on c.id = f.organisation_id
where f.kind = 'product' and f.is_public and f.review_status in ('not_needed','approved') and (not c.international or f.review_status = 'approved');
revoke all on app.public_products from app_user;

-- ---------- Requests for quotation ----------
alter table app.rfqs add column international boolean not null default false;

-- ---------- Switch, wording and legal questions ----------
insert into app.feature_flags (key, enabled, description, area) values
  ('international_sellers', true, 'Checked companies outside Africa can show products to African buyers. African suppliers are listed first', 'Companies');
insert into app.site_fields (key, section, label, help, kind, max_length, required, second_person, value, sort) values
  ('products.intro', 'Products', 'Introduction', 'One or two short sentences under the heading.', 'longtext', 300, true, false, '"Goods and machinery for your business. African suppliers come first. Sellers from other continents follow, with a clear label."', 60),
  ('products.import_checks', 'Products', 'Before you buy from abroad', 'Shown beside every product from outside Africa. Check the official pages when a rule changes.', 'items', 4000, true, false, '[
    {"title":"Count the full cost","text":"The price leaves out shipping, insurance, customs duty and VAT unless the seller says otherwise in writing. For South Africa, SARS explains how VAT on imports is worked out.","url":"https://www.sars.gov.za/faq/faq-how-is-vat-calculated-on-imported-goods/"},
    {"title":"Register as an importer","text":"Anyone who brings goods into South Africa must register with SARS as an importer.","url":"https://www.sars.gov.za/customs-and-excise/registration-licensing-and-accreditation/importers/"},
    {"title":"Ask if you need a permit","text":"South Africa asks for an import permit for all used goods and for some new goods, such as tyres. Get the permit before the goods are shipped.","url":"https://itac.org.za/pages/services/import-control"},
    {"title":"Pay safely","text":"Afrivexis never holds your money. Agree on the terms in writing, check the bank details by phone, and ask your bank about a letter of credit for a large order."},
    {"title":"Other countries have their own rules","text":"Ask the customs office of your own country before you order."}]', 61);
insert into app.site_changes (key, value, note, status, published_at) select key, value, 'First version', 'published', now() from app.site_fields where key like 'products.%';
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('international_sellers','International sellers','Confirm the rules for sellers outside Africa','Ask a lawyer which terms, consumer rules and electronic trade rules apply when a company abroad advertises to African buyers, and what Afrivexis must tell both sides.','Department of Trade, Industry and Competition','https://www.thedtic.gov.za/','ZA',true,47),
  ('sanctions','International sellers','Agree how sanctions lists are checked','A reviewer looks up each seller from abroad, and the people behind it, before approval and once a year. Ask a lawyer whether this is enough and what to do when a name matches.','Financial Intelligence Centre','https://www.fic.gov.za/targeted-financial-sanctions/','ZA',true,48),
  ('sellers_tax','International sellers','Ask how VAT works on plans sold abroad','An adviser confirms how to charge and report VAT when a company outside South Africa pays for a plan.','South African Revenue Service','https://www.sars.gov.za/','ZA',false,49);

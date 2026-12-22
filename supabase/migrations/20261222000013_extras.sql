-- Readiness checks, WhatsApp alerts, languages, scam protection, results, sector profiles and staged switches.
set search_path = app, extensions;

-- ---------- Switches: off, staff preview, on ----------
alter table app.feature_flags add column area text not null default 'General', add column staff_preview boolean not null default false, add column before_on text;
comment on column app.feature_flags.before_on is 'What must be true before this is switched on for everyone';
insert into app.feature_flags (key, enabled, description, area, before_on) values
  ('readiness', true, 'Tender readiness check for a business and for one listing', 'Opportunities', null),
  ('whatsapp', false, 'Alerts on WhatsApp for people who ask for them', 'Alerts', 'A WhatsApp Business account, an approved alert template and the WhatsApp settings on the server. WhatsApp charges for some messages'),
  ('languages', true, 'Choice of language. Languages marked draft say so on screen', 'Access', 'A fluent speaker checks a language before it is marked as checked'),
  ('scam_checks', true, 'Automatic warnings about signs of a scam', 'Safety', null),
  ('results', true, 'Contracts won, money raised and jobs created', 'Results', null),
  ('sector_pages', true, 'A page for each sector, with its own company details and filters', 'Companies', null);
update app.feature_flags f set area = x.area from (values ('opportunities','Opportunities'),('bids','Opportunities'),('companies','Companies'),('rfqs','Companies'),('messaging','Companies'),('investment','Investment'),('investor_directory','Investment'),
  ('impact','People'),('youth','People'),('programmes','People'),('events','People'),('groups','People'),('research','Knowledge'),('assistant','Knowledge'),('country_figures','Knowledge'),('sponsorship','Money'),('billing','Money'),('partner_api','Money'),
  ('institutions_wait_for_approval','Rules'),('second_person_review','Rules')) x(key, area) where f.key = x.key;
update app.feature_flags set before_on = 'A lawyer confirms that introductions need no financial services licence' where key = 'investment';
update app.feature_flags set before_on = 'A payment provider, tax and refunds are set up and tested' where key = 'billing';

-- ---------- Sector pages and details ----------
alter table app.sectors add column intro text, add column featured boolean not null default false;
create table app.sector_fields (
  id uuid primary key default gen_random_uuid(), sector_id uuid not null references app.sectors, key text not null unique check (key ~ '^[a-z][a-z0-9_]{1,40}$'),
  label text not null, help text, kind text not null check (kind in ('number','text','choice','many','yes_no')), unit text,
  options text[] not null default '{}', filterable boolean not null default false, active boolean not null default true, sort int not null default 0,
  check (kind not in ('choice','many') or cardinality(options) > 0)
);
alter table app.company_profiles add column sector_details jsonb not null default '{}';
create index company_details on app.company_profiles using gin (sector_details jsonb_path_ops);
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
  c.sector_details
from app.organisations o join app.company_profiles c on c.organisation_id = o.id
where c.published and o.status = 'active';

update app.sectors set featured = code in ('manufacturing','logistics','agriculture','mining','ict','construction','energy');
update app.sectors s set intro = x.t from (values
  ('manufacturing','Find factories, workshops and processors by what they make, how much they can make and the standards they hold. Send one request and compare quotations.'),
  ('logistics','Find road, air, sea and rail carriers, warehouses and cold storage by route and vehicle. Ask for goods and delivery together.'),
  ('agriculture','Find growers, processors and buyers, and the tenders and funding open to them.'),
  ('mining','Find mining services, equipment suppliers and mineral producers, and open work from mining buyers.'),
  ('ict','Find software, network and equipment suppliers, and open technology tenders.'),
  ('construction','Find contractors and property services by grade and region, and open building work.'),
  ('energy','Find solar, electrical and water companies, and open energy tenders.')) x(c, t) where s.code = x.c;
insert into app.sector_fields (sector_id, key, label, help, kind, unit, options, filterable, sort)
select s.id, x.key, x.label, x.help, x.kind, x.unit, x.options::text[], x.f, x.sort from (values
  ('manufacturing','makes','What you make','For example school desks, steel gates or uniforms','text',null,'{}',false,0),
  ('manufacturing','monthly_units','Most units you can make in a month','Use your main product','number','units','{}',true,1),
  ('manufacturing','minimum_units','Smallest order you accept',null,'number','units','{}',true,2),
  ('manufacturing','lead_days','Usual days from order to dispatch',null,'number','days','{}',true,3),
  ('manufacturing','processes','How you make it',null,'many',null,'{Assembly,Casting,CNC machining,Chemical processing,Food processing,Metal fabrication,Moulding,Packaging,Printing,Sewing and textiles,Welding,Woodworking}',true,4),
  ('manufacturing','standards','Standards you follow','Tick only those you can prove. Add the certificate to your page','many',null,'{GMP,HACCP,ISO 9001,ISO 14001,ISO 22000,ISO 45001,SABS mark}',true,5),
  ('manufacturing','custom_work','Makes to a customer’s own design',null,'yes_no',null,'{}',true,6),
  ('manufacturing','private_label','Makes under a customer’s brand',null,'yes_no',null,'{}',true,7),
  ('logistics','transport_modes','How you move goods',null,'many',null,'{Road,Rail,Air,Sea,Motorbike or bicycle}',true,0),
  ('logistics','vehicle_types','Vehicles',null,'many',null,'{Bakkie,Box truck,Car carrier,Flatbed,Lowbed,Refrigerated truck,Side tipper,Tanker,Tautliner,Van}',true,1),
  ('logistics','fleet_size','Vehicles you run',null,'number','vehicles','{}',true,2),
  ('logistics','largest_load','Largest single load',null,'number','tonnes','{}',true,3),
  ('logistics','routes','Main routes','For example Johannesburg to Lusaka, weekly','text',null,'{}',false,4),
  ('logistics','cross_border','Works across borders',null,'yes_no',null,'{}',true,5),
  ('logistics','customs_clearing','Handles customs clearing',null,'yes_no',null,'{}',true,6),
  ('logistics','warehouse_space','Warehouse space',null,'number','m²','{}',true,7),
  ('logistics','cold_storage','Has cold storage',null,'yes_no',null,'{}',true,8),
  ('logistics','goods_in_transit','Has goods in transit insurance','Tick only if the policy is in force','yes_no',null,'{}',true,9),
  ('logistics','tracking','Customers can track a load',null,'yes_no',null,'{}',true,10),
  ('agriculture','produce','What you grow, raise or process',null,'text',null,'{}',false,0),
  ('agriculture','farm_size','Land in use',null,'number','hectares','{}',true,1),
  ('agriculture','farm_standards','Farm and food standards','Tick only those you can prove','many',null,'{GLOBALG.A.P.,HACCP,Halal,Kosher,Organic}',true,2),
  ('construction','cidb_grade','CIDB grade','South Africa only. Buyers can check it on the CIDB register','choice',null,'{1,2,3,4,5,6,7,8,9}',true,0),
  ('mining','mining_work','What you do',null,'many',null,'{Blasting,Drilling,Equipment hire,Equipment repair,Exploration,Processing,Rehabilitation,Safety services}',true,0)
) x(s, key, label, help, kind, unit, options, f, sort) join app.sectors s on s.code = x.s;

-- ---------- Goods and delivery in one request ----------
alter table app.rfqs add column delivery text not null default 'supplier_delivers' check (delivery in ('supplier_delivers','buyer_collects','separate_transport')),
  add column collect_from text, add column goods_rfq_id uuid references app.rfqs on delete set null;

-- ---------- Tender readiness ----------
create table app.readiness_items (
  id uuid primary key default gen_random_uuid(), country_code char(2) not null references app.country_config, kind text not null,
  title text not null, guidance text not null, official_url text, needed text not null check (needed in ('usually','sometimes')),
  sector_id uuid references app.sectors, per_bid boolean not null default false, active boolean not null default true, sort int not null default 0,
  checked_by uuid references app.users, checked_on date
);
insert into app.readiness_items (country_code, kind, title, guidance, official_url, needed, per_bid, sort) values
  ('ZA','company_registration','Company registration','Your CIPC registration, with annual returns up to date. Sole proprietors use their identity document instead.','https://www.cipc.co.za','usually',false,0),
  ('ZA','csd','Central Supplier Database registration','National Treasury’s supplier register for government buyers. Keep your bank, tax and ownership details current.','https://secure.csd.gov.za','usually',false,1),
  ('ZA','tax_status','Tax compliance status PIN','Request the PIN from SARS on eFiling. A buyer uses it to see your status on the day, so a late return can change the answer.','https://www.sars.gov.za','usually',false,2),
  ('ZA','bbbee','B-BBEE certificate or sworn affidavit','Used for preference points. Smaller businesses can often use a sworn affidavit. Read the notice for what the buyer accepts.','https://www.thedtic.gov.za','sometimes',false,3),
  ('ZA','coida','Letter of good standing (COIDA)','From the Compensation Fund, or a licensed insurer in some industries. Often asked for when people work on site.','https://www.labour.gov.za','sometimes',false,4),
  ('ZA','cidb','CIDB registration','For construction work. The notice states the grade and class needed.','https://www.cidb.org.za','sometimes',false,5),
  ('ZA','bank_letter','Bank confirmation letter','A recent letter that shows the account belongs to your business.',null,'sometimes',false,6),
  ('ZA','insurance','Insurance','Public liability or goods in transit cover, when the notice asks for it.',null,'sometimes',false,7),
  ('ZA','bid_forms','The buyer’s own bid forms, signed','Fill in and sign every form in the tender pack, such as the SBD or MBD forms. A missing signature can end a bid.','https://www.etenders.gov.za','usually',true,8);
update app.readiness_items set sector_id = (select id from app.sectors where code = 'construction') where kind = 'cidb';

-- ---------- WhatsApp ----------
create table app.whatsapp_links (
  user_id uuid primary key references app.users on delete cascade, code_hash text, code_expires_at timestamptz,
  phone text unique, linked_at timestamptz, paused_at timestamptz, created_at timestamptz not null default now()
);
alter table app.notification_preferences add column whatsapp boolean not null default false;
create table app.whatsapp_outbox (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users on delete cascade, category text not null, title text not null, path text not null,
  status text not null default 'queued' check (status in ('queued','sent','delivered','read','failed','limit_reached','stopped')), attempts int not null default 0,
  next_attempt_at timestamptz not null default now(), provider_id text unique, last_error text, created_at timestamptz not null default now(), sent_at timestamptz
);
create index whatsapp_due on app.whatsapp_outbox (next_attempt_at) where status = 'queued';
create index whatsapp_person on app.whatsapp_outbox (user_id, sent_at);
insert into app.system_settings (key, value) values ('whatsapp_rules', '{"daily_per_person": 3, "monthly_total": 2000}'), ('safety_rules', '{"urgent_reports": 3}');

-- ---------- Languages and low-data mode ----------
alter table app.user_profiles add column ui_language text not null default 'en', add column low_data boolean not null default false;
create table app.ui_languages (code text primary key, name text not null, english_name text not null, status text not null default 'draft' check (status in ('off','draft','checked')), checked_by uuid references app.users, checked_on date, check_note text, sort int not null default 0);
create table app.ui_strings (language text references app.ui_languages, key text, value text not null check (length(value) between 1 and 1000), updated_by uuid references app.users, updated_at timestamptz not null default now(), primary key (language, key));
insert into app.ui_languages (code, name, english_name, status, sort) values ('en','English','English','checked',0),('zu','isiZulu','Zulu','draft',1),('xh','isiXhosa','Xhosa','draft',2),('af','Afrikaans','Afrikaans','draft',3),('st','Sesotho','Southern Sotho','draft',4);

-- ---------- Scam protection ----------
alter table app.organisations add column caution_note text, add column caution_at timestamptz, add column caution_by uuid references app.users;
create table app.safety_signals (
  id bigint generated always as identity primary key, organisation_id uuid references app.organisations on delete cascade, user_id uuid references app.users on delete cascade,
  target_type text not null, target_id uuid not null, code text not null, created_at timestamptz not null default now(), unique (target_type, target_id, code)
);
comment on table app.safety_signals is 'That a warning sign was seen, never the words of a private message';
create index signals_org on app.safety_signals (organisation_id, created_at);
alter table app.user_reports add column organisation_id uuid references app.organisations on delete set null, add column priority text not null default 'normal' check (priority in ('normal','urgent'));
create index reports_org on app.user_reports (organisation_id, created_at);

-- ---------- Results ----------
create table app.results (
  id uuid primary key default gen_random_uuid(), organisation_id uuid references app.organisations on delete cascade, user_id uuid references app.users on delete cascade,
  kind text not null check (kind in ('contract_won','sale','export_deal','money_raised','jobs_created','job_found','business_registered')),
  happened_on date not null check (happened_on >= '2000-01-01'), amount numeric(16,2) check (amount > 0), currency char(3), people int check (people > 0), jobs_kind text check (jobs_kind in ('permanent','temporary')),
  title text not null, note text, helped text not null check (helped in ('yes','partly','no')),
  opportunity_id uuid references app.opportunities on delete set null, rfq_id uuid references app.rfqs on delete set null, interest_id uuid references app.investment_interests on delete set null,
  count_publicly boolean not null default false, check_status text not null default 'not_asked' check (check_status in ('not_asked','waiting','confirmed','not_confirmed')),
  evidence text, checked_by uuid references app.users, checked_at timestamptz, check_note text,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check ((organisation_id is null) <> (user_id is null)), check ((amount is null) = (currency is null)), check (kind <> 'jobs_created' or people is not null),
  check (check_status not in ('confirmed','not_confirmed') or checked_by is not null)
);
create index results_org on app.results (organisation_id); create index results_user on app.results (user_id);
create trigger touch before update on app.results for each row execute function app.touch();

-- ---------- Access ----------
do $$ declare n text; begin
  foreach n in array array['sector_fields','readiness_items','whatsapp_links','whatsapp_outbox','ui_languages','ui_strings','safety_signals','results'] loop execute format('alter table app.%I enable row level security', n); end loop;
end $$;
create policy r on app.sector_fields for select using (true);
create policy w on app.sector_fields for all using (app.staff_can('taxonomy.edit')) with check (app.staff_can('taxonomy.edit'));
create policy r on app.readiness_items for select using (true);
create policy w on app.readiness_items for all using (app.staff_can('content.edit')) with check (app.staff_can('content.edit'));
create policy r on app.ui_languages for select using (true);
create policy w on app.ui_languages for all using (app.staff_can('site.publish')) with check (app.staff_can('site.publish'));
create policy r on app.ui_strings for select using (true);
create policy w on app.ui_strings for all using (app.staff_can('site.edit')) with check (app.staff_can('site.edit'));
create policy r on app.whatsapp_links for select using (user_id = app.uid());
create policy r on app.whatsapp_outbox for select using (user_id = app.uid());
create policy r on app.safety_signals for select using (app.staff_can('reports.handle'));
revoke insert, update, delete on app.whatsapp_links, app.whatsapp_outbox, app.safety_signals from app_user;
revoke update on app.organisations from app_user;
grant update (name, buys, supplies, registration_number, official_url, updated_at) on app.organisations to app_user;
-- Staff see a result only after its owner asks for a check.
create policy r on app.results for select using (user_id = app.uid() or app.can(organisation_id, 'org.read') or (check_status <> 'not_asked' and app.staff_can('impact.record')));
create policy w on app.results for all using (user_id = app.uid() or app.can(organisation_id, 'opps.team')) with check (created_by = app.uid() and (user_id = app.uid() or app.can(organisation_id, 'opps.team')));
revoke insert, update on app.results from app_user;
grant insert (organisation_id, user_id, kind, happened_on, amount, currency, people, jobs_kind, title, note, helped, opportunity_id, rfq_id, interest_id, count_publicly, created_by) on app.results to app_user;
alter table app.user_consents drop constraint user_consents_document_check, add constraint user_consents_document_check check (document in ('adult','terms','privacy','marketing','whatsapp'));

-- ---------- Mission wording, editable in the admin panel ----------
update app.site_fields set value = to_jsonb('Afrivexis brings business and development together across Africa, creating opportunities and a platform for Africans to prosper.'::text) where key = 'about.mission';
update app.site_changes set value = to_jsonb('Afrivexis brings business and development together across Africa, creating opportunities and a platform for Africans to prosper.'::text) where key = 'about.mission' and status = 'published';

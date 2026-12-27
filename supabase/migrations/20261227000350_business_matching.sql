-- Businesses say what they need and what they want to achieve, and our own worker in services/match finds the businesses that fit. No outside service reads any of it.
-- The database is the only thing between the backend and that worker. A change puts one line in match_queue; the worker takes lines, compares and writes business_matches. Several copies can run side by side.
set search_path = app, extensions;

-- ---------- What a business needs and wants ----------
create table app.business_needs (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  kind text not null check (kind in ('product','service','transport')),
  title text not null check (length(title) between 3 and 200), details text not null default '' check (length(details) <= 3000),
  sector_id uuid references app.sectors,
  amount numeric(16,3) check (amount > 0), unit text check (unit in ('kg','tonne','litre','each','m','m2','m3','hour','day','month')), how_often text not null default 'once' check (how_often in ('once','weekly','monthly','seasonal','yearly')),
  country_code char(2) not null references app.country_config,                 -- where it is needed
  place text check (length(place) <= 200), from_country char(2) references app.country_config, -- transport: where the load starts
  budget numeric(16,2) check (budget > 0), currency char(3) check (currency ~ '^[A-Z]{3}$'), -- never shown to the other side
  needed_by date, visibility text not null default 'matches' check (visibility in ('public','matches','private')),
  state text not null default 'open' check (state in ('open','met','closed')), expires_on date not null default current_date + 90, reminded_at timestamptz,
  version int not null default 1,                                               -- goes up when the need itself changes, so a dismissed match may come back
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check ((amount is null) = (unit is null)), check (budget is null or currency is not null), check (kind <> 'transport' or from_country is not null)
);
create index business_needs_org on app.business_needs (organisation_id, created_at desc);
create index business_needs_ending on app.business_needs (expires_on) where state = 'open';
create trigger touch before update on app.business_needs for each row execute function app.touch();

create table app.business_goals (
  organisation_id uuid not null references app.organisations on delete cascade,
  goal text not null check (goal in ('find_buyers','find_suppliers','export','import','find_partners','find_transport','find_investors','grow_capacity')),
  countries text[] not null default '{}' check (cardinality(countries) <= 54), note text not null default '' check (length(note) <= 500),
  updated_at timestamptz not null default now(), primary key (organisation_id, goal)
);
create table app.match_settings (
  organisation_id uuid primary key references app.organisations on delete cascade,
  how_often text not null default 'daily' check (how_often in ('daily','weekly','off')), told_on date, updated_at timestamptz not null default now()
);
create table app.organisation_blocks (
  organisation_id uuid not null references app.organisations on delete cascade, blocked_org uuid not null references app.organisations on delete cascade,
  created_by uuid references app.users, created_at timestamptz not null default now(), primary key (organisation_id, blocked_org), check (organisation_id <> blocked_org)
);
create index organisation_blocks_back on app.organisation_blocks (blocked_org);

-- ---------- What the worker keeps ----------
-- Words that mean the same, also in other languages. Our team can add to it, and the next night everything is read again.
create table app.match_words (word text primary key check (word = lower(word) and length(word) between 2 and 60), means text not null check (means ~ '^[a-z_]{2,40}$'));
insert into app.match_words (means, word) select x.means, unnest(x.words) from (values
  ('fertiliser', array['fertilizer','fertilizers','fertilisers','engrais','adubo','fertilizante','mbolea','npk','urea','plant food']),
  ('seed', array['seeds','semence','semences','semente','sementes','mbegu','seedling','seedlings']),
  ('pesticide', array['pesticides','herbicide','herbicides','insecticide','insecticides','fungicide','weed killer','crop protection','pesticida','dawa ya wadudu']),
  ('animal_feed', array['animal feed','stock feed','stockfeed','cattle feed','poultry feed','chicken feed','livestock feed','aliment pour bétail','ração']),
  ('maize', array['mealies','maïs','milho','mahindi','white maize','yellow maize']),
  ('rice', array['riz','arroz','mchele','paddy']), ('wheat', array['blé','trigo','ngano']), ('cassava', array['manioc','mandioca','muhogo','tapioca']),
  ('cocoa', array['cacao','cocoa beans','cacau']), ('coffee', array['café','kahawa','coffee beans','green coffee']), ('tea', array['thé','chá','chai']),
  ('cashew', array['cashews','cashew nuts','cajou','caju','korosho']), ('groundnut', array['groundnuts','peanut','peanuts','arachide','arachides','amendoim','karanga']),
  ('sesame', array['sésame','gergelim','ufuta','simsim']), ('soya', array['soybean','soybeans','soya beans','soja']), ('shea', array['shea butter','karité','shea nuts']),
  ('avocado', array['avocados','avocat','abacate','parachichi']), ('tomato', array['tomatoes','tomate','tomates','nyanya']), ('onion', array['onions','oignon','oignons','cebola','vitunguu']),
  ('potato', array['potatoes','pomme de terre','batata','viazi']), ('cotton', array['coton','algodão','pamba']), ('beef', array['cattle meat','viande bovine','carne bovina']),
  ('cattle', array['cows','bovins','gado','ngombe','bulls','heifers']), ('chicken', array['chickens','broilers','broiler','poulet','frango','kuku','poultry']), ('fish', array['poisson','peixe','samaki','tilapia','hake']),
  ('tractor', array['tractors','tracteur','trator','trekta']), ('irrigation', array['irrigation system','drip irrigation','sprinklers','irrigação','umwagiliaji']),
  ('cement', array['ciment','cimento','saruji']), ('steel', array['acier','aço','chuma','rebar','reinforcing bar']), ('brick', array['bricks','briques','tijolos','matofali']),
  ('timber', array['lumber','sawn wood','bois','madeira','mbao']), ('packaging', array['packing material','packaging material','emballage','embalagem','vifungashio','cartons','carton boxes']),
  ('solar', array['solar panel','solar panels','photovoltaic','pv panels','solaire','sola']), ('generator', array['generators','genset','gensets','groupe électrogène','gerador','jenereta']),
  ('cold_storage', array['cold storage','cold room','cold rooms','refrigerated storage','chambre froide']), ('clothing', array['clothes','garments','garment','apparel','vêtements','roupas','nguo']),
  ('textile', array['textiles','fabric','fabrics','cloth','tissu','tecido','kitambaa']), ('leather', array['cuir','couro','ngozi','hides']), ('furniture', array['meubles','móveis','samani']),
  ('website', array['web site','web design','website design','web development','site web']), ('software', array['mobile app','app development','logiciel','programu']),
  ('accounting', array['bookkeeping','accountant','comptabilité','contabilidade','uhasibu']), ('customs_clearing', array['customs clearing','customs clearance','clearing agent','clearing and forwarding','dédouanement']),
  ('freight', array['haulage','trucking','logistics','transport','fret','frete','usafirishaji']), ('processing', array['processor','transformation','processamento']), ('machine', array['machines','machinery','equipment','equipement','équipement','máquina','mashine']),
  ('spare_part', array['spare part','spare parts','pièces détachées','peças','vipuri']), ('tyre', array['tyres','tire','tires','pneu','pneus','matairi']), ('soap', array['soaps','savon','sabão','sabuni','detergent']),
  ('oil_edible', array['cooking oil','vegetable oil','sunflower oil','palm oil','edible oil','huile végétale','óleo alimentar','mafuta ya kupikia']), ('flour', array['farine','farinha','unga','maize meal','mealie meal']), ('sugar', array['sucre','açúcar','sukari'])
) x(means, words) on conflict do nothing;

create table app.match_offers (  -- what is for sale, ready to compare
  id uuid primary key, kind text not null, organisation_id uuid not null references app.organisations on delete cascade, country_code char(2) not null,
  names text[] not null, terms text[] not null, head text, sectors text[] not null, reach text[] not null, anywhere boolean not null, facts jsonb not null, read_at timestamptz not null default now()
);
create index match_offers_terms on app.match_offers using gin (terms);
create index match_offers_route on app.match_offers ((facts->>'from_country'), (facts->>'to_country')) where kind = 'transport';
create index match_offers_org on app.match_offers (organisation_id);
create index match_offers_old on app.match_offers (read_at);
create table app.match_needs (   -- the open needs that may be compared
  id uuid primary key references app.business_needs on delete cascade, kind text not null, organisation_id uuid not null references app.organisations on delete cascade, country_code char(2) not null, from_country char(2),
  names text[] not null, terms text[] not null, head text, sectors text[] not null, facts jsonb not null, version int not null, read_at timestamptz not null default now()
);
create index match_needs_names on app.match_needs using gin (names);
create index match_needs_route on app.match_needs (from_country, country_code) where kind = 'transport';
create index match_needs_org on app.match_needs (organisation_id);
create index match_needs_old on app.match_needs (read_at);

create table app.match_queue (
  kind text not null check (kind in ('need','offer','organisation')), item_id uuid not null, version int not null default 1, tries int not null default 0,
  free_at timestamptz not null default now(), queued_at timestamptz not null default now(), primary key (kind, item_id)
);
create index match_queue_next on app.match_queue (free_at);

-- One line for a need and a selling business, with the offer that fits best.
create table app.business_matches (
  id uuid primary key default gen_random_uuid(), need_id uuid not null references app.business_needs on delete cascade,
  buyer_org uuid not null references app.organisations on delete cascade, seller_org uuid not null references app.organisations on delete cascade,
  offer_kind text not null check (offer_kind in ('product','service','transport','produce')), offer_id uuid not null,
  points int not null check (points between 0 and 100), closeness text not null check (closeness in ('close','look')), reasons jsonb not null, rules_version int not null, need_version int not null,
  state text not null default 'open' check (state in ('open','gone')),
  buyer_state text not null default 'new' check (buyer_state in ('new','seen','saved','dismissed')), seller_state text not null default 'new' check (seller_state in ('new','seen','saved','dismissed')),
  buyer_told_at timestamptz, seller_told_at timestamptz, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique (need_id, seller_org), check (buyer_org <> seller_org)
);
create index business_matches_buyer on app.business_matches (buyer_org, state, points desc, id);
create index business_matches_seller on app.business_matches (seller_org, state, points desc, id);
create index business_matches_new on app.business_matches (created_at);
create index business_matches_offer on app.business_matches (offer_id);
create index business_matches_tell_buyer on app.business_matches (buyer_org) where state = 'open' and buyer_told_at is null;
create index business_matches_tell_seller on app.business_matches (seller_org) where state = 'open' and seller_told_at is null;
create table app.match_feedback (
  match_id uuid not null references app.business_matches on delete cascade, organisation_id uuid not null references app.organisations on delete cascade, user_id uuid references app.users on delete set null,
  helpful boolean not null, reason text check (reason in ('wrong_product','wrong_country','wrong_amount','too_expensive','not_trusted','other')), note text check (length(note) <= 1000), points int not null, rules_version int not null,
  created_at timestamptz not null default now(), primary key (match_id, organisation_id)
);
create index match_feedback_org on app.match_feedback (organisation_id);
create index match_feedback_user on app.match_feedback (user_id);
create index match_feedback_new on app.match_feedback (created_at);

-- ---------- From a match to a deal ----------
alter table app.connections add column match_id uuid references app.business_matches on delete set null;
create index connections_match on app.connections (match_id) where match_id is not null;
-- Each side keeps its own steps. The other side never sees them.
create table app.deal_stages (
  connection_id uuid not null references app.connections on delete cascade, organisation_id uuid not null references app.organisations on delete cascade,
  stage text not null check (stage in ('contacted','in_discussion','negotiating','won','lost','paused','closed')), note text not null default '' check (length(note) <= 2000), next_step_on date,
  updated_by uuid references app.users, updated_at timestamptz not null default now(), primary key (connection_id, organisation_id)
);
create index deal_stages_org on app.deal_stages (organisation_id, updated_at desc);

-- ---------- What is for sale and may be seen today ----------
create view app.match_source as
  select f.id, 'product' as kind, f.organisation_id, f.country_code, f.international, f.name, concat_ws(' ', f.category, f.description) as body, f.sector_id, f.delivers_to::text[] as reach, f.operating_countries::text[] || f.export_markets::text[] as markets,
    null::text as from_country, null::text as to_country, false as both_ways, f.price_from, f.currency::text as currency, f.price_unit, f.minimum_order, f.lead_time_days, null::numeric as quantity, null::text as unit, f.company, f.slug, f.verification_level, f.verified_on
    from app.public_products f
  union all select f.id, 'service', f.organisation_id, c.country_code, c.international, f.name, concat_ws(' ', f.category, f.description), f.sector_id, f.delivers_to::text[], c.operating_countries::text[] || c.export_markets::text[],
    null, null, false, f.price_from, f.currency::text, f.price_unit, f.minimum_order, f.lead_time_days, null, null, c.name, c.slug, c.verification_level, c.verified_on
    from app.company_offerings f join app.public_companies c on c.id = f.organisation_id where f.kind in ('service','capability') and f.is_public and f.review_status in ('not_needed','approved') and not c.international
  union all select p.id, 'produce', p.organisation_id, p.country_code, false, p.name, p.description, (select id from app.sectors where code = 'farming'), p.exports_to::text[], '{}',
    null, null, false, p.price_from, p.currency::text, p.price_unit, null, null, p.quantity, p.unit, p.company, p.slug, p.verification_level, p.verified_on from app.public_produce p
  union all select t.id, 'transport', t.organisation_id, t.country_code, false, t.title, t.description, (select id from app.sectors where code = 'freight'), array[t.from_country, t.to_country]::text[], '{}',
    t.from_country::text, t.to_country::text, t.both_ways, t.price_from, t.currency::text, t.price_unit, null, null, t.max_load_tonnes, 'tonne', t.company, t.slug, t.verification_level, t.verified_on from app.public_transport t
  -- Minerals, fuels and work for mines. The licences behind an advert are for its own country, so it is matched there only.
  union all select e.id, case when e.activity in ('own_minerals','traded_minerals','mine_equipment','fuel_bulk','fuel_station','lpg') then 'product' else 'service' end, e.organisation_id, e.country_code, false, e.title,
    concat_ws(' ', e.description, replace(array_to_string(e.offers, ' '), '_', ' ')), (select id from app.sectors where code = case e.field when 'mining' then 'mining' else 'energy' end), array[e.country_code]::text[], '{}',
    null, null, false, e.price_from, e.currency::text, e.price_unit, e.minimum_order, null, e.monthly_volume, case e.volume_unit when 'cubic_metres' then 'm3' else e.volume_unit end, e.company, e.slug, e.verification_level, e.verified_on from app.public_extractives e;
revoke all on app.match_source from app_user;

-- ---------- A change puts a line in the queue ----------
create function app.match_later() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
declare x jsonb := to_jsonb(case when tg_op = 'DELETE' then old else new end); begin
  insert into match_queue (kind, item_id) values (tg_argv[0], (x->>tg_argv[1])::uuid) on conflict (kind, item_id) do update set version = match_queue.version + 1, tries = 0, free_at = now();
  return null; end $$;
revoke execute on function app.match_later() from public;
create trigger match_later after insert or update or delete on app.business_needs for each row execute function app.match_later('need', 'id');
create trigger match_later after insert or update or delete on app.company_offerings for each row execute function app.match_later('offer', 'id');
create trigger match_later after insert or update or delete on app.farm_produce for each row execute function app.match_later('offer', 'id');
create trigger match_later after insert or update or delete on app.extractives_adverts for each row execute function app.match_later('offer', 'id');
create trigger match_later after insert or update or delete on app.extractives_papers for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after insert or update or delete on app.transport_services for each row execute function app.match_later('offer', 'id');
create trigger match_later after update of published, operating_countries, export_markets on app.company_profiles for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after update of status, country_code on app.organisations for each row execute function app.match_later('organisation', 'id');
create trigger match_later after insert or delete on app.company_sectors for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after insert or update or delete on app.business_goals for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after insert or delete on app.organisation_blocks for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after insert or update or delete on app.transport_papers for each row execute function app.match_later('organisation', 'organisation_id');
create trigger match_later after insert or update or delete on app.farm_papers for each row execute function app.match_later('organisation', 'organisation_id');
insert into app.match_queue (kind, item_id) select distinct 'organisation', organisation_id from (select organisation_id from app.company_offerings union select organisation_id from app.farm_produce union select organisation_id from app.transport_services union select organisation_id from app.extractives_adverts) x;

-- ---------- Who may read and write ----------
do $$ declare n text; begin
  foreach n in array array['business_needs','business_goals','match_settings','organisation_blocks','match_words','match_offers','match_needs','match_queue','business_matches','match_feedback','deal_stages'] loop execute format('alter table app.%I enable row level security', n); end loop;
  foreach n in array array['match_offers','match_needs','match_queue'] loop execute format('revoke all on app.%I from app_user', n); end loop;
  foreach n in array array['match_words','business_matches','match_feedback'] loop execute format('revoke insert, update, delete on app.%I from app_user', n); end loop;
  foreach n in array array['business_goals','match_settings'] loop
    execute format('create policy r on app.%I for select using (app.can(organisation_id, ''org.read''))', n);
    execute format('create policy w on app.%I for all using (app.can(organisation_id, ''company.edit'')) with check (app.can(organisation_id, ''company.edit''))', n); end loop;
end $$;
create policy r on app.business_needs for select using (app.can(organisation_id, 'org.read'));
create policy w on app.business_needs for all using (app.can(organisation_id, 'company.edit') or app.can(organisation_id, 'rfq.manage')) with check (app.can(organisation_id, 'company.edit') or app.can(organisation_id, 'rfq.manage'));
create policy w on app.organisation_blocks for all using (app.can(organisation_id, 'network.request')) with check (app.can(organisation_id, 'network.request'));
create policy r on app.business_matches for select using (app.can(buyer_org, 'network.request') or app.can(seller_org, 'network.request'));
create policy r on app.match_words for select using (true); -- plain words, also used to find official notices
create policy r on app.match_feedback for select using (app.can(organisation_id, 'network.request'));
create policy w on app.deal_stages for all using (app.can(organisation_id, 'network.request'))
  with check (app.can(organisation_id, 'network.request') and exists (select 1 from app.connections c where c.id = connection_id and organisation_id in (c.from_org, c.to_org)));

-- ---------- The worker's own role ----------
-- It reads what a business offers and needs. It can't read people, email addresses, phone numbers, messages, files or payments.
do $$ begin if not exists (select 1 from pg_roles where rolname = 'match_worker') then create role match_worker nologin nobypassrls; end if; end $$;
grant match_worker to current_user;
grant usage on schema app to match_worker;
grant select on app.match_source, app.match_words, app.business_needs, app.business_goals, app.organisation_blocks, app.sectors, app.sector_links, app.company_sectors, app.feature_flags to match_worker;
grant select (id, status, country_code) on app.organisations to match_worker;
grant select, insert, update, delete on app.match_offers, app.match_needs, app.match_queue, app.business_matches to match_worker;
grant select, insert, update on app.job_runs to match_worker;
grant execute on function app.may_carry(uuid,text,boolean,boolean), app.may_farm(uuid,text), app.may_extract(uuid,text), app.may_sell_here(uuid), app.org_active(uuid) to match_worker; -- each answers yes or no, for the view above
do $$ declare n text; begin
  foreach n in array array['match_words','business_needs','business_goals','organisation_blocks','sectors','sector_links','company_sectors','feature_flags','organisations'] loop execute format('create policy match_worker_reads on app.%I for select to match_worker using (true)', n); end loop;
  foreach n in array array['match_offers','match_needs','match_queue','business_matches'] loop execute format('create policy match_worker_works on app.%I for all to match_worker using (true) with check (true)', n); end loop;
end $$;
create policy match_worker_reports on app.job_runs for all to match_worker using (name like 'match\_worker%') with check (name like 'match\_worker%');

insert into app.feature_flags (key, enabled, description, area, before_on) values
  ('business_matching', false, 'Matches between businesses: what one needs and another sells, across Africa, with the reasons', 'Companies', 'The match worker on Railway, the privacy notice read by a lawyer, and a test with real businesses');

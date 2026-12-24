-- A news feed that fits each person. Our own worker in services/feed does all the thinking: no outside service reads a post or hears about a person.
-- The database is the only thing between the backend and that worker. The backend writes down what people do and asks for a list; the worker reads the public posts and leaves a ready list for each person.
-- When there is no list, because the worker is down or a person is new, the backend shows the newest posts first.
set search_path = app, extensions;

-- What people can choose, besides industries. `kinds` brings whole groups of posts, `words` find the others by what they say.
create table app.feed_topics (
  code text primary key check (code ~ '^[a-z_]{3,30}$'), name text not null check (length(name) between 3 and 60), area text not null check (area in ('find','learn','care')), hint text not null default '',
  kinds text[] not null default '{}', words text[] not null default '{}', active boolean not null default true, sort int not null default 100, updated_by uuid references app.users, updated_at timestamptz not null default now()
);
insert into app.feed_topics (code, name, area, sort, kinds, hint, words) values
  ('tenders', 'Tenders', 'find', 10, '{tenders}', 'Government and company tenders', '{}'),
  ('funding', 'Grants and funding', 'find', 20, '{funding}', 'Money to start or grow', '{grant,seed funding,start-up capital,business loan,funding programme,competition prize,development fund}'),
  ('training', 'Training and bursaries', 'find', 30, '{support}', 'Bursaries, learnerships and courses', '{bursary,bursaries,scholarship,learnership,internship,apprenticeship,skills training,short course,accelerator,incubator}'),
  ('jobs', 'Jobs and paid work', 'find', 40, '{jobs}', 'Work you can apply for', '{vacancy,vacancies,job opening,job opportunity,now hiring,recruiting}'),
  ('buyers', 'Buyers looking for suppliers', 'find', 50, '{trade}', 'Companies that want to buy', '{looking for a supplier,suppliers wanted,buyer looking,supplier database,request for quotation}'),
  ('offers', 'Products and harvests to buy', 'find', 60, '{produce,products}', 'What merchants and farmers sell', '{}'),
  ('events', 'Events', 'find', 70, '{events}', 'Trade fairs, workshops and meetings', '{trade fair,expo,exhibition,webinar,conference}'),
  ('investors', 'Finding investors', 'find', 80, '{}', 'Investors and how they think', '{investor,investors,venture capital,equity,pitch,shareholder,investment fund}'),
  ('start', 'Starting a business', 'learn', 110, '{}', 'From an idea to a first client', '{start a business,starting a business,start your business,new business,business idea,first client,first customer,register a company,registering a company,business plan,entrepreneur,start-up}'),
  ('growth', 'Growing a business', 'learn', 120, '{}', 'More clients, staff and output', '{grow your business,growing a business,grow a business,more clients,marketing,hire staff,expand,scale up,second shop,company page,pricing,price what you make}'),
  ('money', 'Money skills', 'learn', 130, '{}', 'Save, invest, and stay out of debt', '{save money,saving,savings,budget,debt,interest rate,bank account,business account,invest your money,cash flow,bookkeeping,records of money}'),
  ('win_tenders', 'How to win tenders', 'learn', 140, '{}', 'Papers, prices and rules', '{win a tender,win tenders,tender document,bid document,tax clearance,csd,compliance,b-bbee,bbbee,pricing schedule,read a tender}'),
  ('export', 'Selling across borders', 'learn', 150, '{}', 'Export rules, ports and buyers abroad', '{export,exports,exporting,import duty,customs,afcfta,free trade,border,cross-border,harbour,port,proof of origin,sadc}'),
  ('career', 'Choosing a career', 'learn', 160, '{}', 'Skills, study and first jobs', '{career,choose a job,cv,job interview,trade school,artisan,qualification,matric}'),
  ('digital', 'Technology and online work', 'learn', 170, '{}', 'Websites, software and working online', '{online,website,software,app,digital,internet,e-commerce,artificial intelligence,cyber,data,coding,computer}'),
  ('news', 'Business news', 'learn', 180, '{headlines,stories}', 'New rules, roads, funds and prices', '{}'),
  ('youth', 'Chances for young people', 'care', 210, '{}', 'Made for people up to 35', '{youth,young people,young person,young entrepreneur,graduates,school leavers,under 35}'),
  ('women', 'Women in business', 'care', 220, '{}', 'Funds, buyers and programmes', '{women in business,women-owned,woman-owned,businesswomen,women entrepreneurs,female founders}'),
  ('green', 'Clean energy and nature', 'care', 230, '{}', 'Solar, water, waste and climate', '{solar,renewable,wind farm,battery,batteries,climate,carbon,recycling,conservation,clean energy,green hydrogen,biogas,energy saving}'),
  ('rural', 'Township and rural business', 'care', 240, '{}', 'Work and trade outside the big cities', '{township,rural,village,small-scale farmer,smallholder,cooperative,co-operative,spaza,informal trader,informal business}'),
  ('made_here', 'Made in Africa', 'care', 250, '{}', 'Local makers and factories', '{made in africa,locally made,local content,local production,local manufacturing,factory,factories,proudly,processing plant,value addition}');

create table app.user_topics (user_id uuid not null references app.users on delete cascade, code text not null references app.feed_topics on delete cascade, created_at timestamptz not null default now(), primary key (user_id, code));
create index user_topics_code on app.user_topics (code);
alter table app.user_profiles add column personalise boolean not null default true;
comment on column app.user_profiles.personalise is 'Off: the feed is newest first, and nothing is learned';

-- Every post that is public now, in one shape. The conditions are those of services/api/app/feed.py, and a test compares the two. The worker sees posts only through this view.
create view app.feed_posts as
  select case o.category when 'procurement' then 'tenders' when 'support_programme' then 'support' when 'work' then 'jobs' when 'community_project' then 'projects' else o.category end as grp, 'opportunity' as kind, o.id, o.submitted_by_org as organisation_id, o.country_code, o.region_id, '{}'::text[] as reaches,
    o.first_published_at as at, o.closes_at as until, o.updated_at as changed_at, o.title, o.description as body, concat_ws(' ', o.location, o.buyer_name) as place, array(select s.code from app.opportunity_sectors y join app.sectors s on s.id = y.sector_id where y.opportunity_id = o.id) as industries, null::text as lesson, o.for_groups as people
    from app.opportunities o where o.status in ('verified_active','unverified_lead','upcoming') and coalesce(o.closes_at, 'infinity'::timestamptz) > now() and o.first_published_at is not null
  union all select 'produce', 'produce', x.id, x.organisation_id, x.country_code, x.region_id, x.exports_to::text[], n.shown_at, x.available_until + interval '1 day', x.updated_at, x.name, x.description, x.town, array['farming'], null, '{}' from app.feed_offers n join app.public_produce x on x.id = n.item_id where n.kind = 'produce'
  union all select 'products', 'product', x.id, x.organisation_id, x.country_code, c.region_id, x.delivers_to::text[], n.shown_at, null, x.updated_at, x.name, concat_ws(' ', x.category, x.description), x.city, array(select s.code from app.sectors s where s.id = x.sector_id), null, '{}' from app.feed_offers n join app.public_products x on x.id = n.item_id join app.company_profiles c on c.organisation_id = x.organisation_id where n.kind = 'product'
  union all select 'transport', 'transport', x.id, x.organisation_id, x.country_code, null, array_remove(array[x.from_country, x.to_country], null)::text[], n.shown_at, null, x.updated_at, x.title, x.description, x.from_place, array['logistics'], null, '{}' from app.feed_offers n join app.public_transport x on x.id = n.item_id where n.kind = 'transport'
  union all select 'mining', 'extractive', x.id, x.organisation_id, x.country_code, x.region_id, '{}', n.shown_at, null, x.updated_at, x.title, x.description, x.place, array[x.field], null, '{}' from app.feed_offers n join app.public_extractives x on x.id = n.item_id where n.kind = 'extractive'
  union all select 'events', 'event', x.id, x.organisation_id, x.country_code, null, '{}', n.shown_at, x.starts_at, x.updated_at, x.title, x.description, x.location, '{}', null, '{}' from app.feed_offers n join app.events x on x.id = n.item_id where n.kind = 'event' and x.status = 'published' and x.starts_at > now() and app.org_active(x.organisation_id)
  union all select case x.kind when 'tutorial' then 'tutorials' else 'stories' end, 'story', x.id, x.organisation_id, o.country_code, null, '{}', x.published_at, null, x.updated_at, x.title, concat_ws(' ', x.summary, x.body), null, array(select s.code from app.company_sectors y join app.sectors s on s.id = y.sector_id where y.organisation_id = x.organisation_id), x.topic, '{}' from app.stories x join app.organisations o on o.id = x.organisation_id where x.status = 'live' and o.status = 'active'
  union all select 'work', 'showcase', x.id, x.organisation_id, x.country_code, null, '{}', x.published_at, null, x.updated_at, x.title, x.summary, x.place, array(select s.code from app.company_sectors y join app.sectors s on s.id = y.sector_id where y.organisation_id = x.organisation_id), null, '{}' from app.showcases x join app.organisations o on o.id = x.organisation_id where x.status = 'live' and o.status = 'active'
  union all select 'campaigns', 'campaign', x.id, x.organisation_id, x.country_code, null, '{}', x.reviewed_at, x.ends_on + interval '1 day', x.updated_at, x.title, x.summary, null, '{}', x.topic, '{}' from app.campaigns x join app.organisations o on o.id = x.organisation_id where x.status = 'live' and current_date between x.starts_on and x.ends_on and o.status = 'active'
  union all select 'headlines', 'headline', x.id, null, x.country_code, null, '{}', x.published_at, x.published_at + interval '21 days', x.updated_at, x.title, x.why, null, array(select s.code from app.sectors s where s.id = x.sector_id), null, '{}' from app.headlines x where x.status = 'live' and x.published_at > now() - interval '21 days'
  union all select 'lessons', 'lesson', x.id, null, x.country_code, null, '{}', coalesce(x.published_at, x.created_at), null, x.updated_at, x.title, x.summary, null, array(select s.code from app.sectors s where s.id = x.sector_id), x.topic, '{}' from app.articles x where x.kind = 'lesson' and x.status = 'published' and x.access = 'public';

-- ---------- What the worker understood about posts ----------
create table app.feed_index (
  kind text not null, item_id uuid not null, grp text not null, organisation_id uuid references app.organisations on delete cascade,
  country_code char(2), region_id uuid references app.country_regions, reaches text[] not null default '{}', at timestamptz not null, until timestamptz,
  tags text[] not null default '{}', sensitive boolean not null default false, changed_at timestamptz not null, read_at timestamptz not null default now(), primary key (kind, item_id)
);
comment on column app.feed_index.tags is 't: a topic, s: an industry, w: a telling word. See services/feed/feed_worker/reader.py';
comment on column app.feed_index.sensitive is 'About health, belief or origin. Nothing is ever learned from it, and it never goes to a phone';
create index feed_index_newest on app.feed_index (grp, at desc);
create index feed_index_near on app.feed_index (country_code, grp, at desc);
create index feed_index_closing on app.feed_index (country_code, until) where until is not null;
create index feed_index_region on app.feed_index (region_id, at desc) where region_id is not null;
create index feed_index_org on app.feed_index (organisation_id, at desc) where organisation_id is not null;
-- In how many posts a word appears. A word that is everywhere says little. The empty word counts the posts.
create table app.feed_words (word text primary key, posts int not null);

-- ---------- What people do, and what follows from it ----------
-- The backend adds a line, the worker learns from it and removes it within seconds.
create table app.feed_signals (
  id bigint generated always as identity primary key, user_id uuid not null references app.users on delete cascade, kind text not null, item_id uuid not null,
  what text not null check (what in ('opened','saved','unsaved','shared','followed','unfollowed','hidden','unhidden')), at timestamptz not null default now()
);
create index feed_signals_user on app.feed_signals (user_id);
-- A score for each topic, industry, word, kind of post and merchant. It fades by half every 30 days.
create table app.feed_tastes (user_id uuid not null references app.users on delete cascade, tag text not null, score real not null, at timestamptz not null default now(), primary key (user_id, tag));
-- What was in someone's feed in the last 30 days, so that old posts sink and one action never counts twice.
create table app.feed_shown (user_id uuid not null references app.users on delete cascade, kind text not null, item_id uuid not null, times smallint not null default 0, did text[] not null default '{}', last_at timestamptz not null default now(), primary key (user_id, kind, item_id));
create index feed_shown_last on app.feed_shown (last_at);
create index feed_shown_did on app.feed_shown (kind, item_id) where did <> '{}';
-- How many people of one place and one interest saved or shared a post. Only numbers, and only from five people on.
create table app.feed_crowds (kind text not null, item_id uuid not null, crowd text not null, people int not null check (people >= 5), primary key (kind, item_id, crowd));
create index feed_crowds_crowd on app.feed_crowds (crowd, people desc);

-- ---------- The lists ----------
create table app.feed_queue (user_id uuid primary key references app.users on delete cascade, asked_at timestamptz not null default now());
create index feed_queue_first on app.feed_queue (asked_at);
create table app.feed_ready (user_id uuid primary key references app.users on delete cascade, made_at timestamptz not null default now(), stale boolean not null default false, picks jsonb not null);
comment on table app.feed_ready is 'The posts for one person, best first: [group, id, [[reason, name], ...]]. The backend checks again that each one is public';
-- One proposal a day at most. The backend sends it, because only the backend knows addresses, phones and what people want to be told.
create table app.feed_notices (user_id uuid not null references app.users on delete cascade, day date not null, posts int not null, kind text not null, item_id uuid not null, told_at timestamptz, primary key (user_id, day));
create index feed_notices_waiting on app.feed_notices (day) where told_at is null;

-- ---------- Our team ----------
-- How much each reason counts. The row without a country is for everyone; a country or region can have its own.
create table app.feed_rules (id uuid primary key default gen_random_uuid(), country_code char(2) references app.country_config, region_id uuid references app.country_regions, weights jsonb not null, updated_by uuid references app.users, updated_at timestamptz not null default now(), check (region_id is null or country_code is not null));
create unique index feed_rules_place on app.feed_rules (country_code, region_id) nulls not distinct;
create index feed_rules_region on app.feed_rules (region_id) where region_id is not null;
insert into app.feed_rules (weights) values ('{"topic": 35, "follow": 30, "fresh": 30, "industry": 25, "learned": 25, "country": 20, "crowd": 15, "region": 12, "closing": 12, "variety": 12, "explore": 6}');
-- A made-up person, so that our team can see what a change does before anyone else does. Removed after a day.
create table app.feed_tries (id uuid primary key default gen_random_uuid(), person jsonb not null, weights jsonb, result jsonb, asked_by uuid not null references app.users on delete cascade, asked_at timestamptz not null default now());
create index feed_tries_waiting on app.feed_tries (asked_at) where result is null;
create index feed_tries_asked_by on app.feed_tries (asked_by);

do $$ declare n text; begin foreach n in array array['feed_topics','user_topics','feed_index','feed_words','feed_signals','feed_tastes','feed_shown','feed_crowds','feed_queue','feed_ready','feed_notices','feed_rules','feed_tries'] loop execute format('alter table app.%I enable row level security', n); end loop; end $$;
create policy read_all on app.feed_topics for select using (true);
create policy own on app.user_topics for all using (user_id = app.uid()) with check (user_id = app.uid());
revoke insert, update, delete on app.feed_topics from app_user;
revoke all on app.feed_posts, app.feed_index, app.feed_words, app.feed_signals, app.feed_tastes, app.feed_shown, app.feed_crowds, app.feed_queue, app.feed_ready, app.feed_notices, app.feed_rules, app.feed_tries from app_user;

-- ---------- What the worker may touch ----------
-- It steps into this role at once, so it can never read a name, an email address, a phone number or a message.
do $$ begin if not exists (select 1 from pg_roles where rolname = 'feed_worker') then create role feed_worker nologin nobypassrls; end if; end $$;
grant feed_worker to current_user;
grant usage on schema app to feed_worker;
grant select on app.feed_posts, app.feed_topics, app.sectors, app.country_regions, app.user_sectors, app.user_topics, app.follows, app.feed_marks, app.feed_removed, app.company_sectors, app.feed_rules, app.learning_progress, app.feature_flags to feed_worker;
grant select (id, status) on app.users to feed_worker;
grant select (user_id, country_code, region_id, labels, personalise) on app.user_profiles to feed_worker;
grant select (organisation_id, user_id, status) on app.organisation_members to feed_worker;
grant select, insert, update, delete on app.feed_index, app.feed_words, app.feed_tastes, app.feed_shown, app.feed_crowds, app.feed_ready, app.feed_notices to feed_worker;
grant select, delete, update on app.feed_signals, app.feed_queue to feed_worker; -- update only because the worker locks a line before it takes it
grant execute on function app.may_carry(uuid,text,boolean,boolean), app.may_extract(uuid,text), app.may_farm(uuid,text), app.may_sell_here(uuid), app.org_active(uuid) to feed_worker; -- each answers yes or no, for the view above
grant select, delete on app.feed_tries to feed_worker;
grant update (result) on app.feed_tries to feed_worker;
grant select, insert, update on app.job_runs to feed_worker;
do $$ declare n text; begin
  foreach n in array array['feed_topics','sectors','country_regions','user_sectors','user_topics','follows','feed_marks','feed_removed','company_sectors','feed_rules','learning_progress','feature_flags','users','user_profiles','organisation_members'] loop execute format('create policy feed_worker_reads on app.%I for select to feed_worker using (true)', n); end loop;
  foreach n in array array['feed_index','feed_words','feed_tastes','feed_shown','feed_crowds','feed_ready','feed_notices','feed_signals','feed_queue','feed_tries'] loop execute format('create policy feed_worker_works on app.%I for all to feed_worker using (true) with check (true)', n); end loop;
end $$;
create policy feed_worker_reports on app.job_runs for all to feed_worker using (name like 'feed\_worker%') with check (name like 'feed\_worker%');

insert into app.feature_flags (key, enabled, description, area, before_on) values ('feed_personal', true, 'News feed for each person: ranked by what they chose and what they use. Off: everybody sees the newest first, and nothing is learned', 'Knowledge', null);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('feed_profiling','Privacy','Confirm how the feed learns from people','The feed keeps a score for topics, industries, words, kinds of posts and merchants, made from what a person opens, saves, shares, follows and hides. It never learns from posts about health, belief or origin. People can see it, erase it and switch it off. Ask a lawyer whether it may be on from the start. The draft privacy notice describes it.','Information Regulator','https://inforegulator.org.za/','ZA',true,48);

-- The draft privacy notice says what the feed learns, before anyone's feed learns anything.
update app.articles set body = replace(replace(body,
    '| WhatsApp number, only if you link it |', E'| Topics you choose for your news feed, and which posts you open, save, share or hide | To put posts that fit you first. You can see it, erase it and switch it off under My news feed | Our legitimate interest |\n| WhatsApp number, only if you link it |'),
    'Match scores compare your profile with a listing and decide nothing about you.', 'Match scores compare your profile with a listing and decide nothing about you. Your news feed is put in order by our own rules, from your topics, country, industries and use. It learns nothing from posts about health, belief or origin, and your own list is seen by nobody else. Each post says why you see it.')
  where kind = 'legal' and slug = 'privacy' and version = 'draft-1';

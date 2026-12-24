-- The news feed: one place for everything new. It keeps no copies. Each card is read from its own record, so what is hidden, sold or suspended leaves the feed at once.
set search_path = app, extensions;

-- When the public could first see an offer or event. An advert that waited weeks for its papers is new on the day it appears, and editing it later never lifts it to the top again.
create table app.feed_offers (
  kind text not null check (kind in ('produce','product','transport','extractive','event')), item_id uuid not null,
  organisation_id uuid references app.organisations on delete cascade, shown_at timestamptz not null default now(), primary key (kind, item_id)
);
create index feed_offers_newest on app.feed_offers (kind, shown_at desc, item_id desc);
create index feed_offers_org on app.feed_offers (organisation_id, shown_at desc);
insert into app.feed_offers (kind, item_id, organisation_id, shown_at)
  select 'produce', id, organisation_id, created_at from app.public_produce union all select 'transport', id, organisation_id, created_at from app.public_transport
  union all select 'extractive', id, organisation_id, coalesce(reviewed_at, created_at) from app.public_extractives
  union all select 'product', p.id, p.organisation_id, coalesce(f.reviewed_at, f.created_at) from app.public_products p join app.company_offerings f on f.id = p.id
  union all select 'event', id, organisation_id, created_at from app.events where status = 'published' and starts_at > now();

-- News from outside. We never copy an article: only its headline, who published it, our own line on why it matters, and the link.
create table app.headlines (
  id uuid primary key default gen_random_uuid(), title text not null check (length(title) between 8 and 200), source_name text not null, url text not null check (url ~ '^https://'),
  why text not null check (length(why) between 10 and 300), country_code char(2) references app.country_config, sector_id uuid references app.sectors, happened_on date not null,
  status text not null default 'draft' check (status in ('draft','live','ended')), created_by uuid not null references app.users, published_by uuid references app.users, published_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), check (status <> 'live' or (published_by is not null and published_at is not null))
);
create unique index one_live_headline on app.headlines (url) where status <> 'ended';
create index headlines_live on app.headlines (published_at desc, id desc) where status = 'live';
create trigger touch before update on app.headlines for each row execute function app.touch();

-- What a person keeps, or does not want to see again. 'merchant' hides everything from one merchant. Saved opportunities stay in saved_opportunities, with their reminders.
create table app.feed_marks (
  user_id uuid not null references app.users on delete cascade, kind text not null check (kind in ('opportunity','story','showcase','produce','product','transport','extractive','event','campaign','lesson','headline','merchant')),
  item_id uuid not null, mark text not null check (mark in ('saved','hidden')), created_at timestamptz not null default now(), primary key (user_id, mark, kind, item_id), check (kind <> 'merchant' or mark = 'hidden')
);

-- What our team took out of the feed, with the reason. The record itself stays where it is.
create table app.feed_removed (kind text not null, item_id uuid not null, title text not null, reason text not null, removed_by uuid not null references app.users, removed_at timestamptz not null default now(), primary key (kind, item_id));

create index opp_newest_kind on app.opportunities (category, first_published_at desc, id desc) where status in ('verified_active','unverified_lead','upcoming') and first_published_at is not null;
create index opp_newest_org on app.opportunities (submitted_by_org, first_published_at desc) where submitted_by_org is not null;
create index campaigns_live on app.campaigns (reviewed_at desc) where status = 'live';

do $$ declare n text; begin foreach n in array array['feed_offers','headlines','feed_marks','feed_removed'] loop execute format('alter table app.%I enable row level security', n); end loop; end $$;
create policy r on app.headlines for select using (status = 'live' or app.staff_can('content.edit') or app.staff_can('content.publish'));
create policy own on app.feed_marks for all using (user_id = app.uid()) with check (user_id = app.uid());
revoke all on app.feed_offers, app.feed_removed from app_user;
revoke insert, update, delete on app.headlines from app_user;

alter table app.sponsored_placements drop constraint sponsored_placements_placement_check;
alter table app.sponsored_placements add constraint sponsored_placements_placement_check check (placement in ('home','opportunities','companies','impact','events','feed'));
alter table app.user_reports drop constraint user_reports_target_type_check;
alter table app.user_reports add constraint user_reports_target_type_check check (target_type in ('opportunity','company','article','rfq','message','user','event','group_post','assistant_answer','story','media','showcase','client_invoice','headline'));
insert into app.feature_flags (key, enabled, description, area, before_on) values ('feed', true, 'News feed: new tenders, money, jobs, offers, finished work, lessons and checked news in one place', 'Knowledge', null);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('news_headlines','Content','Confirm how we link to news from others','The feed shows a headline, the name of the publisher, our own sentence and a link. It never copies the article or its pictures. Ask a lawyer whether that is enough under copyright law, and how fast to correct a wrong headline.','CIPC','https://www.cipc.co.za/','ZA',true,47);

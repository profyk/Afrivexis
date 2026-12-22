-- Events, groups, sponsorship, plans.
create table app.events (
  id uuid primary key default gen_random_uuid(), organisation_id uuid references app.organisations on delete cascade,
  title text not null, kind text not null check (kind in ('webinar','workshop','roundtable','trade_event','trade_mission','matchmaking','meeting')),
  description text not null, starts_at timestamptz not null, ends_at timestamptz not null, timezone text not null default 'Africa/Johannesburg',
  country_code char(2) references app.country_config, location text, join_url text, capacity int check (capacity > 0),
  sponsor_name text, status text not null default 'draft' check (status in ('draft','in_review','published','cancelled')),
  created_by uuid not null references app.users, follow_up text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), check (ends_at > starts_at)
);
create table app.event_registrations (
  event_id uuid references app.events on delete cascade, user_id uuid references app.users on delete cascade,
  status text not null default 'registered' check (status in ('registered','waitlisted','cancelled','attended')),
  created_at timestamptz not null default now(), primary key (event_id, user_id)
);
create function app.event_host(eid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from events e where e.id = eid and ((e.organisation_id is not null and can(e.organisation_id, 'events.manage')) or staff_can('content.edit'))) $$;
create table app.groups (
  id uuid primary key default gen_random_uuid(), slug text not null unique, name text not null, description text not null,
  country_code char(2) references app.country_config, sector_id uuid references app.sectors,
  status text not null default 'active' check (status in ('active','archived')), created_at timestamptz not null default now()
);
create table app.group_members (
  group_id uuid references app.groups on delete cascade, user_id uuid references app.users on delete cascade,
  created_at timestamptz not null default now(), primary key (group_id, user_id)
);
create table app.group_posts (
  id uuid primary key default gen_random_uuid(), group_id uuid not null references app.groups on delete cascade,
  user_id uuid not null references app.users, parent_id uuid references app.group_posts on delete cascade,
  body text not null check (length(body) between 1 and 5000), removed_at timestamptz, created_at timestamptz not null default now()
);
create index posts_group on app.group_posts (group_id, created_at desc);
create function app.in_group(gid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from group_members where group_id = gid and user_id = uid()) $$;
create table app.sponsored_placements (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  placement text not null check (placement in ('home','opportunities','companies','impact','events')),
  title text not null, body text not null, url text not null check (url ~ '^https://'),
  starts_on date not null, ends_on date not null, status text not null default 'draft' check (status in ('draft','approved','ended')),
  approved_by uuid references app.users, created_at timestamptz not null default now(),
  check (status <> 'approved' or approved_by is not null)
);
create table app.subscription_plans (
  code text primary key, name text not null, description text not null, audience text not null check (audience in ('person','organisation')),
  price_minor int, currency char(3) not null default 'USD', billing_interval text not null default 'month' check (billing_interval in ('month','year','custom')),
  indicative boolean not null default true, on_sale boolean not null default false, sort int not null default 0,
  updated_at timestamptz not null default now()
);
create table app.plan_entitlements (
  plan_code text references app.subscription_plans on delete cascade, key text, value int not null, label text not null, primary key (plan_code, key)
);
create table app.subscriptions (
  id uuid primary key default gen_random_uuid(), user_id uuid references app.users on delete cascade,
  organisation_id uuid references app.organisations on delete cascade, plan_code text not null references app.subscription_plans,
  status text not null default 'active' check (status in ('active','ended')), origin text not null default 'staff_grant' check (origin in ('staff_grant','payment')),
  note text, starts_at timestamptz not null default now(), ends_at timestamptz, granted_by uuid references app.users,
  check ((user_id is null) <> (organisation_id is null))
);
create unique index one_sub_user on app.subscriptions (user_id) where status = 'active' and user_id is not null;
create unique index one_sub_org on app.subscriptions (organisation_id) where status = 'active' and organisation_id is not null;

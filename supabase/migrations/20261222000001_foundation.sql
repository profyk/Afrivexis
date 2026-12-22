-- Afrivexis foundation: identity, organisations, permissions, governance.
-- Everything lives in the private `app` schema, which Supabase's Data API does not expose.
-- The API connects as the owner, then switches to `app_user` for each request, so row-level
-- security applies to every query made for a person.
create schema if not exists app;
create extension if not exists pg_trgm with schema extensions;
create extension if not exists unaccent with schema extensions;

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'app_user') then
    create role app_user nologin nobypassrls;
  end if;
end $$;
grant app_user to current_user;
grant usage on schema app to app_user;
grant usage on schema extensions to app_user;
revoke all on schema app from public;
alter default privileges in schema app grant select, insert, update, delete on tables to app_user;
alter default privileges in schema app grant usage on sequences to app_user;

create function app.touch() returns trigger language plpgsql as $$
begin new.updated_at := now(); return new; end $$;

-- ---------- Reference data ----------
create table app.country_config (
  code char(2) primary key,
  name text not null,
  currency char(3) not null,
  timezone text not null,
  languages text[] not null default '{en}',
  authorities jsonb not null default '[]',
  privacy_notes text,
  opportunity_categories text[] not null default '{procurement,funding,support_programme,trade,work,community_project}',
  status text not null default 'planned' check (status in ('planned','preparing','active','paused')),
  coverage_note text,
  updated_at timestamptz not null default now()
);
create table app.country_regions (
  id uuid primary key default gen_random_uuid(),
  country_code char(2) not null references app.country_config,
  code text not null, name text not null,
  unique (country_code, code)
);
create table app.sectors (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  parent_id uuid references app.sectors,
  isic text,
  keywords text[] not null default '{}',
  status text not null default 'active' check (status in ('active','retired')),
  sort int not null default 0
);

-- ---------- People ----------
create table app.users (
  id uuid primary key,                       -- same value as auth.users.id
  email text,
  display_name text not null,
  account_kind text not null default 'customer' check (account_kind in ('customer','staff')),
  status text not null default 'active' check (status in ('active','suspended','deleting','deleted')),
  adult_confirmed_at timestamptz,
  onboarded_at timestamptz,
  last_seen_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index users_email_key on app.users (lower(email));
create table app.user_profiles (
  user_id uuid primary key references app.users on delete cascade,
  headline text, bio text,
  country_code char(2) references app.country_config,
  region_id uuid references app.country_regions,
  phone text,
  languages text[] not null default '{}',
  labels text[] not null default '{}',       -- how the person describes themselves; grants nothing
  interests text[] not null default '{}',
  is_public boolean not null default false,
  updated_at timestamptz not null default now()
);
create table app.user_sectors (
  user_id uuid references app.users on delete cascade,
  sector_id uuid references app.sectors, primary key (user_id, sector_id)
);
create table app.user_consents (
  id bigint generated always as identity primary key,
  user_id uuid not null references app.users,
  document text not null check (document in ('terms','privacy','marketing','adult')),
  version text not null, granted boolean not null,
  created_at timestamptz not null default now()
);

-- ---------- Roles ----------
create table app.permissions (
  code text primary key,
  scope text not null check (scope in ('organisation','staff')),
  description text not null,
  read_only boolean not null default false   -- still allowed while an organisation is suspended
);
create table app.roles (
  code text primary key, scope text not null check (scope in ('organisation','staff')),
  name text not null, description text not null, sort int not null default 0
);
create table app.role_permissions (
  role_code text references app.roles, permission_code text references app.permissions,
  primary key (role_code, permission_code)
);

-- ---------- Organisations ----------
create table app.organisations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 200),
  kind text not null check (kind in ('informal','registered','institution')),
  institution_type text check (institution_type in ('government','ngo','chamber','funder','university','support_organisation','corporate')),
  buys boolean not null default false,
  supplies boolean not null default false,
  country_code char(2) not null references app.country_config,
  registration_number text,
  official_url text,
  institution_status text not null default 'not_applicable' check (institution_status in ('not_applicable','pending','approved','refused')),
  status text not null default 'active' check (status in ('active','suspended','closing','closed')),
  verification_level int not null default 0 check (verification_level between 0 and 4),
  verified_on date, verification_expires_on date,
  close_after timestamptz,
  created_by uuid not null references app.users,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index organisations_name_trgm on app.organisations using gin (name extensions.gin_trgm_ops);
create table app.organisation_members (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  user_id uuid not null references app.users,
  status text not null default 'active' check (status in ('active','ended')),
  started_at timestamptz not null default now(), ended_at timestamptz
);
create unique index one_active_membership on app.organisation_members (organisation_id, user_id) where status = 'active';
create index members_by_user on app.organisation_members (user_id) where status = 'active';
create table app.member_roles (
  membership_id uuid references app.organisation_members on delete cascade,
  role_code text references app.roles,
  primary key (membership_id, role_code)
);
create table app.staff_roles (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users,
  role_code text not null references app.roles,
  granted_by uuid references app.users,
  created_at timestamptz not null default now(), ended_at timestamptz
);
create unique index one_active_staff_role on app.staff_roles (user_id, role_code) where ended_at is null;
create table app.staff_role_requests (       -- Super Admin needs a second Super Admin to agree
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users, role_code text not null references app.roles,
  requested_by uuid not null references app.users, approved_by uuid references app.users,
  status text not null default 'pending' check (status in ('pending','approved','refused')),
  created_at timestamptz not null default now(),
  check (approved_by is null or approved_by <> requested_by)
);
create table app.invitations (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  email text not null, role_codes text[] not null,
  token_hash text not null unique,
  status text not null default 'open' check (status in ('open','accepted','declined','cancelled','expired')),
  invited_by uuid not null references app.users,
  expires_at timestamptz not null default now() + interval '7 days',
  created_at timestamptz not null default now()
);
create unique index one_open_invitation on app.invitations (organisation_id, lower(email)) where status = 'open';
create table app.join_requests (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  user_id uuid not null references app.users,
  message text,
  status text not null default 'open' check (status in ('open','approved','declined','withdrawn')),
  decided_by uuid references app.users,
  created_at timestamptz not null default now(), decided_at timestamptz
);
create unique index one_open_join_request on app.join_requests (organisation_id, user_id) where status = 'open';
create table app.support_access (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  staff_id uuid not null references app.users,
  reason text not null,
  status text not null default 'requested' check (status in ('requested','approved','refused','ended')),
  approved_by uuid references app.users,
  starts_at timestamptz, ends_at timestamptz,
  created_at timestamptz not null default now()
);

-- ---------- Governance ----------
create table app.admin_cases (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('suspension','appeal','recovery','institution_approval','fraud_access')),
  user_id uuid references app.users, organisation_id uuid references app.organisations,
  parent_id uuid references app.admin_cases,
  reason_code text, details text,
  status text not null default 'open' check (status in ('open','upheld','overturned','approved','refused','closed')),
  opened_by uuid references app.users, decided_by uuid references app.users, second_approver uuid references app.users,
  decision_note text, evidence text,
  created_at timestamptz not null default now(), decided_at timestamptz
);
create table app.data_requests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users, organisation_id uuid references app.organisations,
  kind text not null check (kind in ('export','deletion')),
  status text not null default 'scheduled' check (status in ('scheduled','done','cancelled','failed')),
  due_at timestamptz not null default now(), completed_at timestamptz, note text,
  created_at timestamptz not null default now()
);
create table app.feature_flags (
  key text primary key, enabled boolean not null default false,
  description text not null, updated_by uuid references app.users,
  updated_at timestamptz not null default now()
);
create table app.system_settings (
  key text primary key, value jsonb not null, updated_by uuid references app.users,
  updated_at timestamptz not null default now()
);
create table app.audit_logs (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  actor_id uuid, actor_kind text not null check (actor_kind in ('customer','staff','system')),
  organisation_id uuid, action text not null,
  target_type text, target_id text,
  changes jsonb, reason text,
  result text not null default 'ok' check (result in ('ok','refused','failed')),
  request_id text
);
create index audit_org on app.audit_logs (organisation_id, id desc);
create index audit_target on app.audit_logs (target_type, target_id);
create index audit_actor on app.audit_logs (actor_id, id desc);
create function app.audit_is_append_only() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' and current_setting('app.retention_job', true) = 'on' then return old; end if;
  raise exception 'audit_logs is append-only';
end $$;
create trigger audit_append_only before update or delete on app.audit_logs for each row execute function app.audit_is_append_only();
create trigger audit_no_truncate before truncate on app.audit_logs for each statement execute function app.audit_is_append_only();

create table app.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users on delete cascade,
  category text not null, title text not null, body text, link text,
  dedupe_key text, read_at timestamptz,
  created_at timestamptz not null default now(),
  unique (user_id, dedupe_key)
);
create index notifications_user on app.notifications (user_id, created_at desc);
create table app.notification_preferences (
  user_id uuid references app.users on delete cascade, category text,
  in_app boolean not null default true, email boolean not null default true,
  primary key (user_id, category)
);
create table app.email_outbox (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references app.users on delete set null,
  to_email text not null, category text not null,
  subject text not null, body_text text not null, link text,
  status text not null default 'queued' check (status in ('queued','sent','failed','suppressed')),
  attempts int not null default 0, next_attempt_at timestamptz not null default now(),
  provider_id text, last_error text,
  created_at timestamptz not null default now(), sent_at timestamptz
);
create index outbox_due on app.email_outbox (next_attempt_at) where status = 'queued';
create table app.email_suppressions (email text primary key, reason text not null, created_at timestamptz not null default now());
create table app.webhook_events (
  provider text, event_id text, kind text, received_at timestamptz not null default now(),
  primary key (provider, event_id)
);
create table app.idempotency_keys (
  user_id uuid references app.users on delete cascade, key text, route text not null,
  body_hash text not null, response jsonb, created_at timestamptz not null default now(),
  primary key (user_id, key)
);
create table app.files (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid references app.organisations on delete cascade,
  user_id uuid references app.users on delete cascade,
  uploaded_by uuid not null references app.users,
  purpose text not null check (purpose in ('logo','company_document','verification','quotation','rfq','skills')),
  path text not null unique, filename text not null, mime text not null,
  size_bytes int not null, sha256 text not null,
  scanned_at timestamptz not null,           -- nothing is stored before it passes a virus scan
  is_public boolean not null default false,
  created_at timestamptz not null default now(),
  check ((organisation_id is null) <> (user_id is null))
);
create table app.user_reports (
  id uuid primary key default gen_random_uuid(),
  reporter_id uuid references app.users,
  target_type text not null check (target_type in ('opportunity','company','article','rfq','message','user','event','group_post','assistant_answer')),
  target_id uuid not null,
  reason text not null check (reason in ('outdated','inaccurate','scam','abuse','spam','copyright','privacy','other')),
  details text,
  status text not null default 'open' check (status in ('open','investigating','corrected','no_action','removed')),
  handled_by uuid references app.users, resolution text,
  created_at timestamptz not null default now(), resolved_at timestamptz
);
create index reports_open on app.user_reports (created_at) where status in ('open','investigating');

-- ---------- Access functions: the single source of truth for permissions ----------
create function app.uid() returns uuid language sql stable as
  $$ select nullif(current_setting('app.user_id', true), '')::uuid $$;

create function app.can(org uuid, perm text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (
    select 1 from organisation_members m
    join organisations o on o.id = m.organisation_id
    join member_roles r on r.membership_id = m.id
    join role_permissions rp on rp.role_code = r.role_code and rp.permission_code = perm
    join permissions p on p.code = perm and p.scope = 'organisation'
    where m.organisation_id = org and m.user_id = uid() and m.status = 'active'
      and (o.status = 'active' or (o.status in ('suspended','closing') and p.read_only)))
$$;
create function app.is_member(org uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisation_members m join organisations o on o.id = m.organisation_id
    where m.organisation_id = org and m.user_id = uid() and m.status = 'active' and o.status <> 'closed')
$$;
-- `app.staff` is set by the API only after the two-step sign-in check has passed.
create function app.staff_can(perm text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select current_setting('app.staff', true) = 'on' and exists (
    select 1 from staff_roles s join users u on u.id = s.user_id
    join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
    where s.user_id = uid() and s.ended_at is null and u.account_kind = 'staff' and u.status = 'active')
$$;
create function app.support_open(org uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select staff_can('support.request') and exists (select 1 from support_access s
    where s.organisation_id = org and s.staff_id = uid() and s.status = 'approved' and now() between s.starts_at and s.ends_at)
$$;
create function app.shares_org(other uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisation_members a join organisation_members b using (organisation_id)
    where a.user_id = uid() and b.user_id = other and a.status = 'active' and b.status = 'active')
$$;

-- Names only. Never add contact details here.
create view app.people as
  select u.id, u.display_name, p.headline, p.country_code, p.is_public
  from app.users u left join app.user_profiles p on p.user_id = u.id where u.status = 'active';

-- An organisation can never be left without an Owner.
create function app.keep_an_owner() returns trigger
language plpgsql security definer set search_path = app, pg_temp as $$
declare org uuid;
begin
  if tg_table_name = 'member_roles' then
    if old.role_code <> 'owner' then return null; end if;
    select organisation_id into org from organisation_members where id = old.membership_id;
  else org := old.organisation_id; end if;
  if org is not null and exists (select 1 from organisations where id = org and status in ('active','suspended'))
     and not exists (select 1 from organisation_members m join member_roles r on r.membership_id = m.id
                     where m.organisation_id = org and m.status = 'active' and r.role_code = 'owner') then
    raise exception 'last_owner' using errcode = 'P0001';
  end if;
  return null;
end $$;
create constraint trigger owner_kept_roles after delete or update on app.member_roles
  deferrable initially deferred for each row execute function app.keep_an_owner();
create constraint trigger owner_kept_members after update on app.organisation_members
  deferrable initially deferred for each row execute function app.keep_an_owner();

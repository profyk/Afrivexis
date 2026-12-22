-- Opportunities, their sources and evidence. Funding, support programmes, work and community
-- projects share this table: they need the same review, sourcing, expiry, saving and alerts.
create table app.data_sources (
  id uuid primary key default gen_random_uuid(),
  code text not null unique, name text not null,
  authority_type text not null check (authority_type in ('government','multilateral','development_bank','ngo','corporate','chamber','academic','media','member')),
  country_code char(2) references app.country_config,
  url text not null, data_categories text[] not null default '{}',
  access_method text not null check (access_method in ('api','bulk_file','feed','manual')),
  licence text, licence_url text, attribution text,
  permission_status text not null default 'to_review' check (permission_status in ('to_review','allowed','allowed_with_attribution','manual_only','not_allowed')),
  rate_limit_note text, reliability text check (reliability in ('high','medium','low','unknown')) default 'unknown',
  importer text,                             -- adapter name; null means researchers enter records by hand
  import_enabled boolean not null default false,
  import_as text not null default 'under_review' check (import_as in ('under_review','unverified_lead')),
  known_gaps text, notes text, data_owner text,
  last_success_at timestamptz, last_failure_at timestamptz, last_reviewed_on date,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (not import_enabled or permission_status in ('allowed','allowed_with_attribution'))
);
create table app.source_import_runs (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references app.data_sources,
  started_at timestamptz not null default now(), finished_at timestamptz,
  status text not null default 'running' check (status in ('running','succeeded','partial','failed')),
  fetched int not null default 0, created int not null default 0, updated int not null default 0,
  unchanged int not null default 0, duplicates int not null default 0, failed int not null default 0,
  error text
);

create sequence app.opportunity_ref;
create table app.opportunities (
  id uuid primary key default gen_random_uuid(),
  ref text not null unique default 'AFX-' || lpad(nextval('app.opportunity_ref')::text, 6, '0'),
  category text not null check (category in ('procurement','funding','support_programme','trade','work','community_project')),
  type text not null,
  title text not null check (length(title) between 5 and 500),
  description text not null default '',
  buyer_name text not null,
  country_code char(2) not null references app.country_config,
  region_id uuid references app.country_regions,
  location text,
  procurement_class text check (procurement_class in ('goods','works','services')),
  published_on date, closes_at timestamptz, timezone text not null default 'Africa/Johannesburg',
  status text not null default 'draft' check (status in ('draft','under_review','verified_active','upcoming','closed','cancelled','suspended','unverified_lead','archived')),
  value_min numeric(18,2), value_max numeric(18,2), currency char(3),
  eligibility text, submission_method text, submission_instructions text,
  contact_details text,                      -- only when lawfully published by the source
  details jsonb not null default '{}',       -- pay type for work, stage for community projects, and so on
  source_id uuid not null references app.data_sources,
  source_url text not null check (source_url ~ '^https?://'),
  source_reference text, source_published_at timestamptz,
  captured_at timestamptz not null default now(), last_checked_at timestamptz,
  verified_at timestamptz, verified_by uuid references app.users,
  confidence text not null default 'unknown' check (confidence in ('high','medium','low','unknown')),
  submitted_by_org uuid references app.organisations,
  accepts_applications boolean not null default false,
  first_published_at timestamptz,
  created_by uuid references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector generated always as (
    setweight(to_tsvector('english', title), 'A') ||
    setweight(to_tsvector('english', buyer_name), 'B') ||
    setweight(to_tsvector('english', left(description, 20000)), 'C')) stored,
  -- "Verified active" needs a named reviewer and a time, whatever code writes the row.
  check (status <> 'verified_active' or (verified_at is not null and verified_by is not null)),
  check (value_max is null or value_min is null or value_max >= value_min),
  check ((value_min is null and value_max is null) or currency is not null),
  check (category <> 'work' or details ? 'pay'),
  check (category <> 'community_project' or details ? 'stage')
);
create index opp_search on app.opportunities using gin (search);
create index opp_live on app.opportunities (country_code, category, closes_at) where status in ('verified_active','unverified_lead','upcoming');
create index opp_title_trgm on app.opportunities using gin (title extensions.gin_trgm_ops);
create index opp_first_published on app.opportunities (first_published_at);
create table app.opportunity_sectors (
  opportunity_id uuid references app.opportunities on delete cascade,
  sector_id uuid references app.sectors, primary key (opportunity_id, sector_id)
);
create index opp_by_sector on app.opportunity_sectors (sector_id);
create table app.opportunity_requirements (
  id uuid primary key default gen_random_uuid(),
  opportunity_id uuid not null references app.opportunities on delete cascade,
  kind text not null check (kind in ('registration','certification','experience','turnover','capacity','document','location','other')),
  description text not null, mandatory boolean not null default true, sort int not null default 0
);
create index opp_req on app.opportunity_requirements (opportunity_id);
create table app.opportunity_documents (
  id uuid primary key default gen_random_uuid(),
  opportunity_id uuid not null references app.opportunities on delete cascade,
  title text not null, url text not null check (url ~ '^https?://'), published_at timestamptz,
  unique (opportunity_id, url)
);
create table app.opportunity_history (
  id bigint generated always as identity primary key,
  opportunity_id uuid not null references app.opportunities on delete cascade,
  from_status text, to_status text not null, note text, changes jsonb,
  actor_id uuid references app.users, created_at timestamptz not null default now()
);
create index opp_history on app.opportunity_history (opportunity_id, id);
create table app.source_records (
  id uuid primary key default gen_random_uuid(),
  source_id uuid not null references app.data_sources,
  run_id uuid references app.source_import_runs,
  external_id text not null, url text, published_at timestamptz,
  retrieved_at timestamptz not null default now(),
  content_hash text not null, raw jsonb,
  opportunity_id uuid references app.opportunities on delete set null,
  duplicate_of uuid references app.opportunities on delete set null,
  status text not null check (status in ('imported','duplicate','failed')), error text,
  unique (source_id, external_id)
);
create table app.saved_opportunities (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users on delete cascade,
  organisation_id uuid references app.organisations on delete cascade,   -- set when saved for the team
  opportunity_id uuid not null references app.opportunities on delete cascade,
  stage text not null default 'saved' check (stage in ('saved','preparing','submitted','won','not_won','withdrawn','dismissed')),
  notes text, remind boolean not null default true,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create unique index saved_personal on app.saved_opportunities (user_id, opportunity_id) where organisation_id is null;
create unique index saved_team on app.saved_opportunities (organisation_id, opportunity_id) where organisation_id is not null;
create table app.saved_searches (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references app.users on delete cascade,
  organisation_id uuid references app.organisations on delete cascade,
  name text not null, filters jsonb not null default '{}',
  frequency text not null default 'daily' check (frequency in ('off','instant','daily','weekly')),
  last_run_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);
create table app.applications (
  id uuid primary key default gen_random_uuid(),
  opportunity_id uuid not null references app.opportunities on delete cascade,
  user_id uuid not null references app.users on delete cascade,
  message text not null, share_skills_profile boolean not null default false,
  status text not null default 'submitted' check (status in ('submitted','viewed','shortlisted','offered','not_selected','withdrawn')),
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique (opportunity_id, user_id)
);

create function app.effective_status(status text, closes_at timestamptz) returns text language sql stable as $$
  select case when status in ('verified_active','unverified_lead','upcoming') and closes_at < now() then 'closed' else status end $$;
create function app.opp_public(status text) returns boolean language sql immutable as $$
  select status in ('verified_active','upcoming','closed','cancelled','suspended','unverified_lead') $$;
create function app.opp_visible(oid uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from opportunities o where o.id = oid
    and (opp_public(o.status) or staff_can('opps.edit') or (o.submitted_by_org is not null and can(o.submitted_by_org, 'opps.submit'))))
$$;
create function app.log_opportunity_status() returns trigger
language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if tg_op = 'INSERT' or new.status is distinct from old.status then
    insert into opportunity_history (opportunity_id, from_status, to_status, note, actor_id)
    values (new.id, case when tg_op = 'UPDATE' then old.status end, new.status, nullif(current_setting('app.note', true), ''), uid());
  end if;
  if opp_public(new.status) and new.first_published_at is null then
    update opportunities set first_published_at = now() where id = new.id;
  end if;
  return null;
end $$;
create trigger opportunity_status after insert or update of status on app.opportunities for each row execute function app.log_opportunity_status();

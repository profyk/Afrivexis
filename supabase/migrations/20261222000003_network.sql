-- Company profiles, verification, connections and messaging.
create table app.company_profiles (
  organisation_id uuid primary key references app.organisations on delete cascade,
  slug text not null unique, published boolean not null default false,
  tagline text, description text,
  company_types text[] not null default '{}',
  website text, public_email text, public_phone text, address text,
  city text, region_id uuid references app.country_regions,
  size_range text check (size_range in ('1','2-9','10-49','50-249','250+')),
  founded_year int check (founded_year between 1800 and 2100),
  capacity text, minimum_order text, export_experience text,
  languages text[] not null default '{}',
  operating_countries text[] not null default '{}',
  export_markets text[] not null default '{}',
  ownership_labels text[] not null default '{}' check (ownership_labels <@ '{women_owned,youth_owned,township,rural,cooperative,disability_owned}'),
  visibility jsonb not null default '{}',    -- field name -> true to show it; contact and ownership are hidden by default
  logo_file_id uuid references app.files on delete set null,
  updated_at timestamptz not null default now()
);
create table app.company_sectors (
  organisation_id uuid references app.organisations on delete cascade,
  sector_id uuid references app.sectors, primary key (organisation_id, sector_id)
);
create index company_by_sector on app.company_sectors (sector_id);
create table app.company_offerings (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  kind text not null check (kind in ('product','service','capability')),
  name text not null, category text, description text, is_public boolean not null default true,
  created_at timestamptz not null default now()
);
create index offerings_org on app.company_offerings (organisation_id);
create table app.company_certifications (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  name text not null, issuer text, number text, valid_until date,
  is_public boolean not null default true, checked_on date,
  file_id uuid references app.files on delete set null,
  created_at timestamptz not null default now()
);
create table app.company_references (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  project text not null, client_name text, year int, description text,
  client_permission boolean not null default false, is_public boolean not null default false,
  created_at timestamptz not null default now(),
  check (not is_public or client_permission)
);

create table app.verification_cases (
  id uuid primary key default gen_random_uuid(),
  organisation_id uuid not null references app.organisations on delete cascade,
  level int not null check (level between 1 and 4),
  status text not null default 'submitted' check (status in ('submitted','in_review','info_requested','approved','rejected','withdrawn','expired')),
  statement text, response text,
  requested_by uuid references app.users, assigned_to uuid references app.users,
  reason_code text check (reason_code in ('evidence_sufficient','document_unclear','details_mismatch','not_found_in_register','expired_document','insufficient_evidence','suspected_fraud','other')),
  decision_note text, decided_by uuid references app.users, decided_at timestamptz, expires_on date,
  appeal_of uuid references app.verification_cases,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (status <> 'approved' or (decided_at is not null and expires_on is not null))
);
create unique index one_open_verification on app.verification_cases (organisation_id) where status in ('submitted','in_review','info_requested');
create table app.verification_checks (
  id uuid primary key default gen_random_uuid(),
  case_id uuid not null references app.verification_cases on delete cascade,
  check_type text not null check (check_type in ('email','phone','identity','company_register','tax','licence','certificate','reference','address','other')),
  what_was_checked text not null, method text not null,
  result text not null check (result in ('confirmed','not_confirmed')),
  evidence_note text,                        -- staff only
  checked_by uuid references app.users, checked_at timestamptz not null default now()
);
create table app.verification_files (
  case_id uuid references app.verification_cases on delete cascade,
  file_id uuid references app.files on delete cascade, primary key (case_id, file_id)
);

create table app.connections (
  id uuid primary key default gen_random_uuid(),
  from_org uuid not null references app.organisations on delete cascade,
  to_org uuid not null references app.organisations on delete cascade,
  kind text not null default 'connection' check (kind in ('connection','introduction')),
  purpose text not null, opportunity_id uuid references app.opportunities on delete set null,
  status text not null default 'pending' check (status in ('pending','accepted','declined','withdrawn')),
  outcome text check (outcome in ('no_result','in_discussion','agreement_reported','order_reported')), outcome_note text,
  requested_by uuid not null references app.users, decided_by uuid references app.users,
  created_at timestamptz not null default now(), decided_at timestamptz,
  check (from_org <> to_org)
);
create unique index one_live_connection on app.connections (least(from_org, to_org), greatest(from_org, to_org), kind) where status in ('pending','accepted') and kind = 'connection';
create table app.person_connections (
  id uuid primary key default gen_random_uuid(),
  from_user uuid not null references app.users on delete cascade,
  to_user uuid not null references app.users on delete cascade,
  message text, status text not null default 'pending' check (status in ('pending','accepted','declined','withdrawn')),
  created_at timestamptz not null default now(), decided_at timestamptz, check (from_user <> to_user)
);
create unique index one_live_person_connection on app.person_connections (least(from_user, to_user), greatest(from_user, to_user)) where status in ('pending','accepted');
create table app.follows (
  user_id uuid references app.users on delete cascade,
  organisation_id uuid references app.organisations on delete cascade,
  created_at timestamptz not null default now(), primary key (user_id, organisation_id)
);
create table app.blocks (
  user_id uuid references app.users on delete cascade, blocked_user uuid references app.users on delete cascade,
  created_at timestamptz not null default now(), primary key (user_id, blocked_user)
);
create table app.conversations (
  id uuid primary key default gen_random_uuid(), subject text,
  last_message_at timestamptz not null default now(), created_at timestamptz not null default now()
);
create table app.conversation_parties (      -- a party is one person or one organisation
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references app.conversations on delete cascade,
  user_id uuid references app.users on delete cascade,
  organisation_id uuid references app.organisations on delete cascade,
  check ((user_id is null) <> (organisation_id is null)),
  unique nulls not distinct (conversation_id, user_id, organisation_id)
);
create index parties_user on app.conversation_parties (user_id);
create index parties_org on app.conversation_parties (organisation_id);
create table app.messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references app.conversations on delete cascade,
  sender_id uuid not null references app.users, sender_org uuid references app.organisations,
  body text not null check (length(body) between 1 and 5000),
  removed_at timestamptz, created_at timestamptz not null default now()
);
create index messages_conv on app.messages (conversation_id, created_at);
create table app.conversation_reads (
  conversation_id uuid references app.conversations on delete cascade, user_id uuid references app.users on delete cascade,
  read_at timestamptz not null default now(), primary key (conversation_id, user_id)
);
create function app.in_conversation(cid uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from conversation_parties p where p.conversation_id = cid
    and (p.user_id = uid() or (p.organisation_id is not null and can(p.organisation_id, 'network.request'))))
$$;

-- The only way other organisations read a company: published pages, public fields.
create view app.public_companies as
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
  case when (c.visibility->>'ownership_labels')::boolean then c.ownership_labels else '{}'::text[] end as ownership_labels
from app.organisations o join app.company_profiles c on c.organisation_id = o.id
where c.published and o.status = 'active';

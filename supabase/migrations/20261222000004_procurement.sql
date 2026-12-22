-- Requests for quotation and quotations. Visibility rules live in functions so that the
-- policies on related tables cannot recurse or drift apart.
create sequence app.rfq_ref;
create table app.rfqs (
  id uuid primary key default gen_random_uuid(),
  ref text not null unique default 'RFQ-' || lpad(nextval('app.rfq_ref')::text, 5, '0'),
  organisation_id uuid not null references app.organisations on delete cascade,
  title text not null, description text not null,
  visibility text not null default 'invited' check (visibility in ('public','invited')),
  status text not null default 'draft' check (status in ('draft','open','closed','awarded','no_award','cancelled')),
  country_code char(2) not null references app.country_config,
  delivery_location text, delivery_terms text, quality_requirements text,
  currency char(3) not null, closes_at timestamptz,
  created_by uuid not null references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (status = 'draft' or closes_at is not null)
);
create index rfqs_org on app.rfqs (organisation_id);
create index rfqs_public on app.rfqs (closes_at) where visibility = 'public' and status = 'open';
create table app.rfq_sectors (rfq_id uuid references app.rfqs on delete cascade, sector_id uuid references app.sectors, primary key (rfq_id, sector_id));
create table app.rfq_items (
  id uuid primary key default gen_random_uuid(), rfq_id uuid not null references app.rfqs on delete cascade,
  description text not null, quantity numeric(14,3) not null check (quantity > 0), unit text not null default 'each', sort int not null default 0
);
create table app.rfq_invitations (
  id uuid primary key default gen_random_uuid(), rfq_id uuid not null references app.rfqs on delete cascade,
  organisation_id uuid not null references app.organisations on delete cascade,
  status text not null default 'invited' check (status in ('invited','declined','interested','quoted')),
  invited_by uuid references app.users, created_at timestamptz not null default now(),
  unique (rfq_id, organisation_id)
);
create table app.quotations (
  id uuid primary key default gen_random_uuid(), rfq_id uuid not null references app.rfqs on delete cascade,
  organisation_id uuid not null references app.organisations on delete cascade,
  status text not null default 'draft' check (status in ('draft','submitted','withdrawn','shortlisted','awarded','unsuccessful')),
  currency char(3) not null, total numeric(18,2) not null default 0,
  lead_time_days int check (lead_time_days >= 0), valid_until date, notes text,
  submitted_at timestamptz, submitted_by uuid references app.users, created_by uuid not null references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique (rfq_id, organisation_id)
);
create index quotations_org on app.quotations (organisation_id);
create table app.quotation_items (
  id uuid primary key default gen_random_uuid(), quotation_id uuid not null references app.quotations on delete cascade,
  rfq_item_id uuid not null references app.rfq_items on delete cascade,
  unit_price numeric(18,4) not null check (unit_price >= 0), note text, unique (quotation_id, rfq_item_id)
);
create table app.quotation_files (quotation_id uuid references app.quotations on delete cascade, file_id uuid references app.files on delete cascade, primary key (quotation_id, file_id));
create table app.clarifications (
  id uuid primary key default gen_random_uuid(), rfq_id uuid not null references app.rfqs on delete cascade,
  organisation_id uuid not null references app.organisations on delete cascade,
  question text not null, asked_by uuid not null references app.users,
  answer text, answered_by uuid references app.users, answered_at timestamptz,
  shared boolean not null default false,     -- shared answers go to every supplier, without naming who asked
  created_at timestamptz not null default now()
);
create table app.procurement_outcomes (
  rfq_id uuid primary key references app.rfqs on delete cascade,
  outcome text not null check (outcome in ('awarded','no_award')),
  quotation_id uuid references app.quotations, reason text not null,
  recorded_by uuid not null references app.users, created_at timestamptz not null default now(),
  check ((outcome = 'awarded') = (quotation_id is not null))
);

create function app.rfq_buyer(rid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from rfqs r where r.id = rid and can(r.organisation_id, 'rfq.manage')) $$;
create function app.rfq_visible(rid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from rfqs r where r.id = rid and (
    can(r.organisation_id, 'rfq.manage') or support_open(r.organisation_id)
    or (r.status <> 'draft' and r.visibility = 'public')
    or (r.status <> 'draft' and exists (select 1 from rfq_invitations i where i.rfq_id = r.id and can(i.organisation_id, 'quote.read'))))) $$;
create function app.quote_supplier(qid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from quotations q where q.id = qid and can(q.organisation_id, 'quote.manage')) $$;
create function app.quote_visible(qid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from quotations q join rfqs r on r.id = q.rfq_id where q.id = qid and (
    can(q.organisation_id, 'quote.read') or support_open(q.organisation_id)
    or (q.status not in ('draft','withdrawn') and can(r.organisation_id, 'rfq.manage')))) $$;

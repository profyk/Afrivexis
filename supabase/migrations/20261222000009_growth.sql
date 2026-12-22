-- Regional offices, partnerships, integrations, bid workspace, compliance vault, calendar feeds.
create table app.offices (
  id uuid primary key default gen_random_uuid(),
  name text not null, slug text not null unique, region text not null,       -- e.g. Southern Africa
  country_code char(2) not null references app.country_config, city text not null,
  address text, email text, phone text, hours text, timezone text not null default 'Africa/Johannesburg',
  covers text[] not null default '{}',                                        -- country codes this office serves
  lead_user uuid references app.users,
  status text not null default 'planned' check (status in ('planned','open','closed')),
  is_public boolean not null default false, opened_on date,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (not is_public or status <> 'planned')                                -- never advertise an office that does not exist yet
);
create table app.office_staff (
  office_id uuid references app.offices on delete cascade, user_id uuid references app.users,
  duty text, created_at timestamptz not null default now(), primary key (office_id, user_id)
);
create table app.partners (
  id uuid primary key default gen_random_uuid(), name text not null,
  kind text not null check (kind in ('data','government','chamber','funder','training','technology','corporate','community')),
  country_code char(2) references app.country_config, website text check (website is null or website ~ '^https?://'),
  summary text, contact_name text, contact_email text, office_id uuid references app.offices, owner_user uuid references app.users,
  stage text not null default 'prospect' check (stage in ('prospect','in_discussion','agreement_sent','signed','ended')),
  agreement_reference text, signed_on date, ends_on date, next_step text, next_step_on date, notes text,
  is_public boolean not null default false,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (stage <> 'signed' or (signed_on is not null and agreement_reference is not null)),
  check (not is_public or stage = 'signed')                                   -- a partnership is announced only once signed
);
create table app.api_keys (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  name text not null, prefix text not null, key_hash text not null unique, scopes text[] not null check (scopes <@ '{opportunities:read,companies:read}'),
  created_by uuid not null references app.users, last_used_at timestamptz, expires_at timestamptz not null, revoked_at timestamptz,
  created_at timestamptz not null default now()
);
create table app.webhook_endpoints (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  url text not null check (url ~ '^https://'), secret text not null, events text[] not null check (events <@ '{opportunity.published,opportunity.changed,rfq.invited,quotation.received}'),
  active boolean not null default true, failures int not null default 0, created_by uuid not null references app.users, created_at timestamptz not null default now()
);
create table app.webhook_deliveries (
  id uuid primary key default gen_random_uuid(), endpoint_id uuid not null references app.webhook_endpoints on delete cascade,
  event text not null, payload jsonb not null, status text not null default 'queued' check (status in ('queued','delivered','failed')),
  attempts int not null default 0, next_attempt_at timestamptz not null default now(), last_error text, response_code int, created_at timestamptz not null default now()
);
create index deliveries_due on app.webhook_deliveries (next_attempt_at) where status = 'queued';

create table app.compliance_items (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  kind text not null check (kind in ('company_registration','tax_status','csd','bbbee','cidb','coida','industry_licence','insurance','bank_letter','certificate','other')),
  name text not null, reference text, issued_on date, valid_until date, file_id uuid references app.files on delete set null,
  reminded_for date, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index compliance_org on app.compliance_items (organisation_id);
create table app.bids (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  opportunity_id uuid not null references app.opportunities, lead_user uuid references app.users,
  stage text not null default 'deciding' check (stage in ('deciding','preparing','ready','submitted','won','not_won','withdrawn')),
  decision text check (decision in ('go','no_go')), decision_answers jsonb not null default '{}', decision_note text,
  outcome_note text, submitted_at timestamptz, created_by uuid not null references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), unique (organisation_id, opportunity_id)
);
create table app.bid_tasks (
  id uuid primary key default gen_random_uuid(), bid_id uuid not null references app.bids on delete cascade,
  title text not null, assigned_to uuid references app.users, due_on date, done_at timestamptz, done_by uuid references app.users,
  compliance_item_id uuid references app.compliance_items on delete set null, mandatory boolean not null default false,
  sort int not null default 0, created_at timestamptz not null default now()
);
create table app.calendar_feeds (user_id uuid primary key references app.users on delete cascade, token_hash text not null unique, created_at timestamptz not null default now());

create function app.bid_team(bid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from bids b where b.id = bid and can(b.organisation_id, 'opps.team')) $$;
do $$ declare n text; begin
  foreach n in array array['offices','office_staff','partners','api_keys','webhook_endpoints','webhook_deliveries','compliance_items','bids','bid_tasks','calendar_feeds'] loop
    execute format('alter table app.%I enable row level security', n);
  end loop;
  foreach n in array array['offices','partners','compliance_items','bids'] loop
    execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n);
  end loop;
end $$;
insert into app.permissions (code, scope, description) values
  ('offices.manage','staff','Manage regional offices and who works there'), ('partners.manage','staff','Manage partnerships'),
  ('integrations.read','staff','See which outside services are connected'), ('api.manage','organisation','Create API keys and webhooks');
insert into app.role_permissions (role_code, permission_code) values
  ('super_admin','offices.manage'),('super_admin','partners.manage'),('super_admin','integrations.read'),('auditor','integrations.read'),('owner','api.manage'),('admin','api.manage');
insert into app.feature_flags (key, enabled, description) values
  ('bids', true, 'Bid workspace and compliance vault'), ('partner_api', true, 'API keys and webhooks for organisations on a plan that includes them');
insert into app.plan_entitlements (plan_code, key, value, label) values
  ('business_free','open_bids',3,'Bids in progress'),('business','open_bids',50,'Bids in progress'),('corporate','open_bids',500,'Bids in progress'),('institution','open_bids',500,'Bids in progress'),
  ('corporate','api_access',1,'API and webhooks'),('institution','api_access',1,'API and webhooks');
create policy office_public on app.offices for select using (is_public or app.staff_can('offices.manage'));
create policy office_edit on app.offices for all using (app.staff_can('offices.manage')) with check (app.staff_can('offices.manage'));
create policy office_staff_rw on app.office_staff for all using (app.staff_can('offices.manage')) with check (app.staff_can('offices.manage'));
-- Partner contacts and notes are private; the public list goes through a view.
create policy partner_rw on app.partners for all using (app.staff_can('partners.manage')) with check (app.staff_can('partners.manage'));
create view app.public_partners as select id, name, kind, country_code, website, summary, signed_on from app.partners
  where is_public and stage = 'signed' and (ends_on is null or ends_on >= current_date);
revoke insert, update, delete on app.public_partners from app_user;
create policy keys_read on app.api_keys for select using (app.can(organisation_id, 'api.manage'));
create policy hooks_read on app.webhook_endpoints for select using (app.can(organisation_id, 'api.manage'));
create policy deliveries_read on app.webhook_deliveries for select using (exists (select 1 from app.webhook_endpoints e where e.id = endpoint_id));
revoke insert, update, delete on app.api_keys, app.webhook_endpoints, app.webhook_deliveries, app.calendar_feeds from app_user;
create policy comp_read on app.compliance_items for select using (app.can(organisation_id, 'docs.read'));
create policy comp_edit on app.compliance_items for all using (app.can(organisation_id, 'docs.manage')) with check (app.can(organisation_id, 'docs.manage'));
create policy bids_rw on app.bids for all using (app.can(organisation_id, 'opps.team')) with check (app.can(organisation_id, 'opps.team'));
create policy bid_tasks_rw on app.bid_tasks for all using (app.bid_team(bid_id)) with check (app.bid_team(bid_id));
create policy cal_own on app.calendar_feeds for select using (user_id = app.uid());

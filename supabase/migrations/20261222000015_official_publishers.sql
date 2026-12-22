-- Government and other official bodies post their own notices, and publish what was awarded.
set search_path = app, extensions;
alter table app.organisations add column publisher_domains text[] not null default '{}', add column publisher_until date, add column publisher_set_by uuid references app.users, add column publisher_evidence text;
comment on column app.organisations.publisher_until is 'Until this date the body can publish without a review by Afrivexis. Staff confirm its identity first';
alter table app.opportunities add column official boolean not null default false, add column external_id text;
create unique index opp_official_id on app.opportunities (submitted_by_org, external_id) where external_id is not null;
create function app.official_publisher(org uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from organisations o where o.id = org and o.status = 'active' and o.kind = 'institution' and o.institution_status = 'approved' and o.publisher_until >= current_date) $$;
create table app.awards (
  id uuid primary key default gen_random_uuid(), opportunity_id uuid not null references app.opportunities on delete cascade,
  winner_name text not null, amount numeric(18,2) check (amount >= 0), currency char(3), awarded_on date not null, notice_url text check (notice_url ~ '^https://'),
  created_by uuid references app.users, created_at timestamptz not null default now(), check ((amount is null) = (currency is null))
);
create index awards_opp on app.awards (opportunity_id);
alter table app.awards enable row level security;
create policy r on app.awards for select using (app.opp_visible(opportunity_id));
revoke insert, update, delete on app.awards from app_user;
insert into app.data_sources (code, name, authority_type, url, data_categories, access_method, licence, attribution, permission_status, reliability, import_as, known_gaps) values
  ('official', 'Posted by the official body', 'government', 'https://afrivexis.com/governments', array['procurement','funding','support_programme','trade','work','community_project'], 'manual', 'Published by the official body named on the listing', 'Posted on Afrivexis by the official body named on the listing.', 'allowed', 'high', 'under_review', null);
insert into app.feature_flags (key, enabled, description, area, before_on) values ('official_publishers', true, 'Government and other confirmed official bodies post their own notices', 'Opportunities', null);
alter table app.api_keys drop constraint api_keys_scopes_check, add constraint api_keys_scopes_check check (scopes <@ '{opportunities:read,companies:read,notices:write}');

-- Money and business education run by banks and other sponsors. Always labelled, reviewed first, with offers kept apart from teaching.
set search_path = app, extensions;
alter table app.organisations drop constraint organisations_institution_type_check, add constraint organisations_institution_type_check
  check (institution_type in ('government','ngo','chamber','funder','university','support_organisation','corporate','bank','insurer','telecom'));
create table app.campaigns (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, slug text not null unique,
  title text not null, summary text not null, audience text, topic text not null check (topic in ('money','saving','debt','banking','insurance','business','digital','safety')),
  country_code char(2) not null references app.country_config, starts_on date not null, ends_on date not null check (ends_on >= starts_on),
  status text not null default 'draft' check (status in ('draft','in_review','live','refused','stopped')),
  offer_text text, offer_url text check (offer_url ~ '^https://'), licence_details text,
  review_note text, reviewed_by uuid references app.users, reviewed_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (offer_text is null or licence_details is not null), check (status <> 'live' or reviewed_by is not null)
);
create table app.campaign_parts (
  id uuid primary key default gen_random_uuid(), campaign_id uuid not null references app.campaigns on delete cascade,
  kind text not null check (kind in ('lesson','video','event')), title text not null, body text not null default '', url text check (url ~ '^https://'), starts_at timestamptz, minutes int, sort int not null default 0
);
create index parts_of on app.campaign_parts (campaign_id, sort);
create table app.campaign_people (
  campaign_id uuid references app.campaigns on delete cascade, user_id uuid references app.users on delete cascade, parts_done uuid[] not null default '{}',
  joined_at timestamptz not null default now(), completed_at timestamptz, shared_contact_at timestamptz, primary key (campaign_id, user_id)
);
create trigger touch before update on app.campaigns for each row execute function app.touch();
do $$ declare n text; begin foreach n in array array['campaigns','campaign_parts','campaign_people'] loop execute format('alter table app.%I enable row level security', n); end loop; end $$;
create policy r on app.campaigns for select using ((status = 'live' and current_date <= ends_on) or app.can(organisation_id, 'programme.manage') or app.staff_can('content.edit'));
create policy r on app.campaign_parts for select using (exists (select 1 from app.campaigns c where c.id = campaign_id));
create policy r on app.campaign_people for select using (user_id = app.uid());
revoke insert, update, delete on app.campaigns, app.campaign_parts, app.campaign_people from app_user;
insert into app.feature_flags (key, enabled, description, area, before_on) values ('campaigns', true, 'Money and business education run by banks and other sponsors', 'Knowledge', null);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('financial_promotion','Campaigns','Confirm the rules for bank and insurer campaigns','Ask a lawyer how financial advertising rules apply to a sponsored education campaign and to the separate offer box, and what licence details the sponsor must show.','Financial Sector Conduct Authority','https://www.fsca.co.za/','ZA',true,45);

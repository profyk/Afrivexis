-- Young people, investment introductions and country growth figures.
alter table app.opportunities add column for_groups text[] not null default '{}' check (for_groups <@ '{youth,women,first_business,township_rural,disabled_people}');
create index opp_groups on app.opportunities using gin (for_groups);

-- Investors, funds, incubators and accelerators run their own pages. Businesses run their own investment case.
-- Afrivexis checks both sides and introduces them. It holds no money, gives no advice and never rates an investment.
create table app.investor_profiles (
  id uuid primary key default gen_random_uuid(), user_id uuid unique references app.users on delete cascade, organisation_id uuid unique references app.organisations on delete cascade,
  slug text not null unique, name text not null, kind text not null check (kind in ('individual','angel_group','fund','corporate','development_finance','diaspora','incubator','accelerator')),
  -- Everyday details: the owner changes these and they show at once.
  about text not null, offers text, how_to_apply text, apply_url text check (apply_url is null or apply_url ~ '^https?://'), next_intake date,
  instruments text[] not null default '{}' check (instruments <@ '{equity,loan,grant,revenue_share,trade_finance,partnership,training,workspace,mentoring}'),
  stages text[] not null default '{}' check (stages <@ '{idea,started,trading,growing,established}'), country_codes text[] not null default '{}', sector_ids uuid[] not null default '{}',
  amount_min numeric(18,2), amount_max numeric(18,2), currency char(3) not null default 'ZAR', open_to_coinvest boolean not null default false,
  audience text not null default 'members' check (audience in ('public','members')), published boolean not null default false,
  -- Key facts: these change only after a check. `facts` is what was checked, `new_facts` is waiting.
  facts jsonb not null default '{}', new_facts jsonb, checked_on date, check_expires_on date, understood_risks_at timestamptz not null,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check ((user_id is null) <> (organisation_id is null)), check (amount_max is null or amount_min is null or amount_max >= amount_min)
);
create table app.investment_cases (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null unique references app.organisations on delete cascade,
  title text not null, summary text not null, use_of_funds text not null, progress text, team text, risks text not null,
  instruments text[] not null check (instruments <@ '{equity,loan,grant,revenue_share,trade_finance,partnership}' and cardinality(instruments) > 0),
  stage text not null check (stage in ('idea','started','trading','growing','established')), amount_min numeric(18,2) not null check (amount_min > 0), amount_max numeric(18,2), currency char(3) not null default 'ZAR',
  figures_private boolean not null default true,            -- the business decides who sees its figures
  published boolean not null default false, facts jsonb not null default '{}', new_facts jsonb, checked_on date, check_expires_on date,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(), check (amount_max is null or amount_max >= amount_min)
);
create table app.investment_interests (
  id uuid primary key default gen_random_uuid(), case_id uuid not null references app.investment_cases on delete cascade, investor_id uuid not null references app.investor_profiles on delete cascade,
  started_by text not null check (started_by in ('investor','business')), message text not null, status text not null default 'pending' check (status in ('pending','accepted','declined','withdrawn')),
  conversation_id uuid references app.conversations, outcome text check (outcome in ('no_result','in_discussion','agreement_reported')), created_by uuid not null references app.users,
  created_at timestamptz not null default now(), decided_at timestamptz, unique (case_id, investor_id)
);
-- Due diligence: a checklist staff can edit, a named reviewer, a second reviewer, and an expiry date.
create table app.diligence_templates (
  id uuid primary key default gen_random_uuid(), subject text not null check (subject in ('investor','business')), title text not null, guidance text not null,
  required boolean not null default true, active boolean not null default true, sort int not null default 0
);
create table app.diligence_cases (
  id uuid primary key default gen_random_uuid(), subject text not null check (subject in ('investor','business')),
  investor_id uuid references app.investor_profiles on delete cascade, case_id uuid references app.investment_cases on delete cascade,
  reason text not null check (reason in ('first_check','key_facts_changed','renewal')), status text not null default 'waiting' check (status in ('waiting','in_progress','needs_information','second_review','passed','not_passed')),
  facts jsonb not null, lead_user uuid references app.users, second_user uuid references app.users, message text, outcome_note text,
  created_at timestamptz not null default now(), decided_at timestamptz, expires_on date,
  check ((subject = 'investor') = (investor_id is not null)), check ((subject = 'business') = (case_id is not null)), check (second_user is null or second_user <> lead_user)
);
create unique index one_open_diligence on app.diligence_cases (coalesce(investor_id, case_id)) where status in ('waiting','in_progress','needs_information','second_review');
create table app.diligence_items (
  id uuid primary key default gen_random_uuid(), diligence_id uuid not null references app.diligence_cases on delete cascade, title text not null, guidance text not null, required boolean not null,
  owner_answer text, result text check (result in ('confirmed','not_confirmed','not_applicable')), source_checked text, note text, checked_by uuid references app.users, checked_at timestamptz, sort int not null default 0,
  check (result is null or result <> 'confirmed' or source_checked is not null)
);
insert into app.system_settings (key, value) values ('diligence_rules', '{"check_before_publishing": true, "recheck_key_facts": true, "second_reviewer": true, "valid_months": 12}');
insert into app.diligence_templates (subject, title, guidance, required, sort) values
  ('investor','Legal existence','Find the organisation in its official company register. For a person, confirm identity.',true,1),
  ('investor','Authority to act','Confirm that the person running the page may speak for the organisation.',true,2),
  ('investor','Owners and controllers','List who owns or controls the organisation, and how you confirmed it.',true,3),
  ('investor','Licence, where one is needed','Check the FSCA register, or the regulator in the home country. Choose “not applicable” only with a reason.',true,4),
  ('investor','Sanctions lists','Search the United Nations list and the Financial Intelligence Centre’s targeted financial sanctions list.',true,5),
  ('investor','Fund size or budget','See a document that supports the stated amount. Do not copy the document here.',true,6),
  ('investor','Past investments or programmes','Contact at least one business they say they supported.',false,7),
  ('business','Company registration','Match the name and number with CIPC, or the register in the home country.',true,1),
  ('business','Authority to act','Confirm that the person asking may raise money for the business.',true,2),
  ('business','Owners and controllers','List who owns or controls the business, and how you confirmed it.',true,3),
  ('business','Tax status','Check the tax compliance status PIN.',true,4),
  ('business','Sanctions lists','Search the United Nations list and the Financial Intelligence Centre’s targeted financial sanctions list.',true,5),
  ('business','Stated figures','See documents that support the turnover and other figures in the case.',true,6),
  ('business','Court and insolvency records','Search public notices for liquidation or business rescue.',true,7),
  ('business','Customer reference','Contact at least one customer.',false,8);
-- Official statistics about each country, always with the year and source.
create table app.country_indicators (
  country_code char(2) references app.country_config, code text, name text not null, unit text not null, year int not null, value numeric not null,
  source text not null, url text not null, retrieved_at timestamptz not null default now(), primary key (country_code, code, year)
);
insert into app.permissions (code, scope, description) values
  ('investment.manage','organisation','Run the investment case or investor page and answer messages'), ('diligence.do','staff','Carry out due diligence checks'), ('diligence.decide','staff','Give the second decision on due diligence and edit its checklist');
insert into app.roles (code, scope, name, description, sort) values ('diligence_analyst','staff','Due diligence analyst','Checks investors, incubators and businesses before introductions',17);
insert into app.role_permissions (role_code, permission_code) values ('owner','investment.manage'),('admin','investment.manage'),('super_admin','diligence.do'),('super_admin','diligence.decide'),('reviewer','diligence.do'),('reviewer','diligence.decide'),
  ('diligence_analyst','diligence.do'),('diligence_analyst','workforce.read'),('diligence_analyst','dashboard.read'),('diligence_analyst','orgs.find');
insert into app.feature_flags (key, enabled, description) values
  ('investment', false, 'Introductions between businesses and investors. Turn on only after a lawyer confirms it needs no financial services licence'),
  ('investor_directory', true, 'Pages run by funds, incubators and accelerators'),
  ('youth', true, 'Young people section'), ('country_figures', true, 'Official country growth and investment figures');
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('investment_licence','Investment','Confirm investor introductions need no financial licence','Ask a lawyer two things: whether introducing investors counts as a financial service under the FAIS Act, and whether showing investment cases to members counts as an offer to the public under the Companies Act. The feature stays switched off until this is answered.','Financial Sector Conduct Authority','https://www.fsca.co.za/','ZA',false,12);
do $$ declare n text; begin
  foreach n in array array['investor_profiles','investment_cases','investment_interests','diligence_templates','diligence_cases','diligence_items','country_indicators'] loop execute format('alter table app.%I enable row level security', n); end loop;
  foreach n in array array['investor_profiles','investment_cases'] loop execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n); end loop;
end $$;
create function app.runs_investor(pid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from investor_profiles i where i.id = pid and (i.user_id = uid() or (i.organisation_id is not null and can(i.organisation_id, 'investment.manage')))) $$;
create function app.checked_investor() returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from investor_profiles i where i.check_expires_on >= current_date and (i.user_id = uid() or (i.organisation_id is not null and can(i.organisation_id, 'investment.manage')))) $$;
create function app.runs_diligence(did uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from diligence_cases d left join investment_cases c on c.id = d.case_id where d.id = did and (runs_investor(d.investor_id) or can(c.organisation_id, 'investment.manage'))) $$;
create policy r on app.country_indicators for select using (true);
revoke insert, update, delete on app.country_indicators, app.investment_interests, app.investor_profiles, app.investment_cases, app.diligence_cases, app.diligence_items from app_user;
-- Only checked investors see investment cases. Pages show only while their check is in date.
create policy r on app.investor_profiles for select using (app.runs_investor(id) or (published and check_expires_on >= current_date and (audience = 'public' or app.uid() is not null)) or app.staff_can('diligence.do'));
create policy r on app.investment_cases for select using (app.can(organisation_id, 'investment.manage') or (published and check_expires_on >= current_date and app.checked_investor()) or app.staff_can('diligence.do'));
create policy r on app.investment_interests for select using (app.runs_investor(investor_id) or exists (select 1 from app.investment_cases c where c.id = case_id and app.can(c.organisation_id, 'investment.manage')));
create policy r on app.diligence_templates for select using (app.staff_can('diligence.do'));
create policy w on app.diligence_templates for all using (app.staff_can('diligence.decide')) with check (app.staff_can('diligence.decide'));
create policy r on app.diligence_cases for select using (app.staff_can('diligence.do') or app.runs_diligence(id));
create policy r on app.diligence_items for select using (app.staff_can('diligence.do') or app.runs_diligence(diligence_id));

-- When each background job last ran, for the health page.
create table app.job_runs (name text primary key, last_run_at timestamptz not null, last_ok boolean not null, last_error text, last_count int not null default 0);
alter table app.job_runs enable row level security;
revoke all on app.job_runs from app_user;
create function app.case_names(cid uuid) returns jsonb language sql stable security definer set search_path = app, pg_temp as $$
  select jsonb_build_object('person', u.display_name, 'organisation', o.name) from admin_cases c left join users u on u.id = c.user_id left join organisations o on o.id = c.organisation_id
  where c.id = cid and staff_can('cases.read') $$;


-- Afrivexis's own workforce: staff profiles, office-scoped roles, tasks and announcements.
-- A staff role is either global (office_id is null) or limited to the countries its office covers.
alter table app.staff_roles add column office_id uuid references app.offices;
alter table app.staff_role_requests add column office_id uuid references app.offices;
drop index app.one_active_staff_role;
create unique index one_active_staff_role on app.staff_roles (user_id, role_code, office_id) nulls not distinct where ended_at is null;
alter table app.staff_roles add check (role_code <> 'super_admin' or office_id is null);

create table app.staff_profiles (
  user_id uuid primary key references app.users, job_title text not null, office_id uuid references app.offices,
  manager_id uuid references app.users, employment text not null default 'employee' check (employment in ('employee','contractor','volunteer','intern')),
  status text not null default 'active' check (status in ('active','on_leave','left')), work_languages text[] not null default '{en}',
  started_on date, away_until date, updated_at timestamptz not null default now(), check (manager_id <> user_id)
);
create table app.staff_tasks (
  id uuid primary key default gen_random_uuid(), title text not null, details text, office_id uuid references app.offices,
  assigned_to uuid references app.users, created_by uuid not null references app.users,
  priority text not null default 'normal' check (priority in ('low','normal','high')), due_on date, link text,
  status text not null default 'open' check (status in ('open','in_progress','done','cancelled')), done_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index staff_tasks_open on app.staff_tasks (assigned_to, due_on) where status in ('open','in_progress');
create table app.staff_announcements (
  id uuid primary key default gen_random_uuid(), office_id uuid references app.offices, title text not null, body text not null,
  created_by uuid not null references app.users, expires_on date, created_at timestamptz not null default now()
);

insert into app.permissions (code, scope, description) values
  ('workforce.read','staff','See the staff directory, tasks and announcements'),
  ('workforce.manage','staff','Edit staff profiles, assign work and post announcements'),
  ('office.dashboard','staff','See numbers for an office and its countries');
insert into app.roles (code, scope, name, description, sort) values
  ('regional_manager','staff','Regional manager','Runs a regional office and its team',14),
  ('partnerships_manager','staff','Partnerships manager','Builds and tracks partnerships',15);
insert into app.role_permissions (role_code, permission_code)
  select code, 'workforce.read' from app.roles where scope = 'staff'
  union all select x.r, x.p from (values ('super_admin','workforce.manage'),('regional_manager','workforce.manage'),('super_admin','office.dashboard'),
    ('regional_manager','office.dashboard'),('regional_manager','dashboard.read'),('regional_manager','orgs.find'),('regional_manager','users.find'),
    ('regional_manager','cases.read'),('regional_manager','partners.manage'),('partnerships_manager','partners.manage'),('partnerships_manager','orgs.find'),('partnerships_manager','dashboard.read')) x(r, p);

-- True when the person holds the permission globally, or through an office that covers the country.
create function app.staff_in(perm text, country text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select current_setting('app.staff', true) = 'on' and exists (
    select 1 from staff_roles s join users u on u.id = s.user_id
    join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
    left join offices o on o.id = s.office_id
    where s.user_id = uid() and s.ended_at is null and u.account_kind = 'staff' and u.status = 'active'
      and (s.office_id is null or (o.status = 'open' and country = any(o.covers))))
$$;
create function app.staff_office(perm text, office uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select current_setting('app.staff', true) = 'on' and exists (
    select 1 from staff_roles s join users u on u.id = s.user_id
    join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
    where s.user_id = uid() and s.ended_at is null and u.account_kind = 'staff' and u.status = 'active'
      and (s.office_id is null or s.office_id = office))
$$;

-- Apply the regional limit to the work that belongs to a country.
drop policy opp_read on app.opportunities; drop policy opp_staff on app.opportunities;
create policy opp_read on app.opportunities for select using (app.opp_public(status) or app.staff_in('opps.edit', country_code) or (submitted_by_org is not null and app.can(submitted_by_org, 'opps.submit')));
create policy opp_staff on app.opportunities for all using (app.staff_in('opps.edit', country_code))
  with check (app.staff_in('opps.edit', country_code) and (status <> 'verified_active' or app.staff_in('opps.publish', country_code)));
create or replace function app.opp_visible(oid uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from opportunities o where o.id = oid
    and (opp_public(o.status) or staff_in('opps.edit', o.country_code) or (o.submitted_by_org is not null and can(o.submitted_by_org, 'opps.submit'))))
$$;
create function app.opp_staff(oid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from opportunities o where o.id = oid and staff_in('opps.edit', o.country_code)) $$;
do $$ declare t text; begin
  foreach t in array array['opportunity_sectors','opportunity_requirements','opportunity_documents'] loop
    execute format('drop policy opp_child_write on app.%I', t);
    execute format('create policy opp_child_write on app.%I for all using (app.opp_staff(opportunity_id)) with check (app.opp_staff(opportunity_id))', t);
  end loop;
end $$;
drop policy org_read on app.organisations;
create policy org_read on app.organisations for select using (app.is_member(id) or app.staff_in('orgs.find', country_code));
create function app.org_country(org uuid) returns text language sql stable security definer set search_path = app, pg_temp as $$ select country_code from organisations where id = org $$;
drop policy ver_read on app.verification_cases;
create policy ver_read on app.verification_cases for select using (app.can(organisation_id, 'docs.manage') or app.staff_in('verify.decide', app.org_country(organisation_id)));
drop policy members_read on app.organisation_members;
create policy members_read on app.organisation_members for select using (app.can(organisation_id, 'members.read') or user_id = app.uid() or app.staff_in('orgs.find', app.org_country(organisation_id)));
create function app.user_country(u uuid) returns text language sql stable security definer set search_path = app, pg_temp as $$ select country_code from user_profiles where user_id = u $$;
drop policy self on app.users;
create policy self on app.users for select using (id = app.uid() or app.shares_org(id) or app.staff_in('users.find', app.user_country(id)));
drop policy cases_staff on app.admin_cases;
create policy cases_staff on app.admin_cases for select using (app.staff_in('cases.read', coalesce(app.org_country(organisation_id), app.user_country(user_id))) or (user_id = app.uid() and kind in ('suspension','appeal')));
drop policy partner_rw on app.partners;
create policy partner_rw on app.partners for all using (app.staff_office('partners.manage', office_id)) with check (app.staff_office('partners.manage', office_id));
drop policy office_public on app.offices;
create policy office_public on app.offices for select using (is_public or app.staff_can('workforce.read'));
drop policy office_staff_rw on app.office_staff;
drop table app.office_staff;                 -- staff_profiles.office_id replaces it

do $$ declare n text; begin
  foreach n in array array['staff_profiles','staff_tasks','staff_announcements'] loop execute format('alter table app.%I enable row level security', n); end loop;
  foreach n in array array['staff_profiles','staff_tasks'] loop execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n); end loop;
end $$;
create policy sp_dir on app.staff_profiles for select using (app.staff_can('workforce.read'));
create policy sp_manage on app.staff_profiles for all using (app.staff_office('workforce.manage', office_id)) with check (app.staff_office('workforce.manage', office_id));
create policy st_read on app.staff_tasks for select using (app.staff_can('workforce.read') and (assigned_to = app.uid() or created_by = app.uid() or app.staff_office('workforce.read', office_id)));
create policy st_add on app.staff_tasks for insert with check (created_by = app.uid() and app.staff_office('workforce.manage', office_id));
create policy st_edit on app.staff_tasks for update using ((assigned_to = app.uid() and app.staff_can('workforce.read')) or app.staff_office('workforce.manage', office_id));
create policy sa_read on app.staff_announcements for select using (app.staff_can('workforce.read') and (office_id is null or app.staff_office('workforce.read', office_id)));
create policy sa_add on app.staff_announcements for insert with check (created_by = app.uid() and app.staff_office('workforce.manage', office_id));

-- Two rules the owner may still change, kept as switches rather than code.
insert into app.feature_flags (key, enabled, description) values
  ('institutions_wait_for_approval', false, 'When on, an institution can only read until Afrivexis approves it. When off, it works at once, labelled as not confirmed'),
  ('second_person_review', true, 'When on, nobody can publish an opportunity they created themselves');
create or replace function app.can(org uuid, perm text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select exists (
    select 1 from organisation_members m
    join organisations o on o.id = m.organisation_id
    join member_roles r on r.membership_id = m.id
    join role_permissions rp on rp.role_code = r.role_code and rp.permission_code = perm
    join permissions p on p.code = perm and p.scope = 'organisation'
    where m.organisation_id = org and m.user_id = uid() and m.status = 'active'
      and (p.read_only and o.status in ('active','suspended','closing')
        or (o.status = 'active' and not (o.institution_status = 'pending' and exists (select 1 from feature_flags f where f.key = 'institutions_wait_for_approval' and f.enabled)))))
$$;

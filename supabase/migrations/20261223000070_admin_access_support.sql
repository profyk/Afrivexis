-- The global admin panel: one owner, staff by invitation, roles the owner can shape, offices inside regions, a help desk and branded email.

-- ---------- What each permission is about, and why it is kept to a few people ----------
create table app.access_areas (
  code text primary key, name text not null, why text not null, law text, url text check (url is null or url ~ '^https://'), sort int not null default 0
);
insert into app.access_areas (code, name, why, law, url, sort) values
  ('people','Personal information','Names, contact details and account history belong to the member. Only people who need them for their work may see them.','POPIA section 19 asks for reasonable measures against unlawful access. Section 20 lets people who work for us handle personal information only with our knowledge or authority, and in confidence.','https://inforegulator.org.za/popia/',1),
  ('money','Money and plans','What a member pays, and what Afrivexis earns, is confidential business information.','POPIA covers information about companies as well as people. Section 19 applies to payment records too.','https://inforegulator.org.za/popia/',2),
  ('support','Help desk','A conversation can hold private details, so each team sees only the questions it answers.','POPIA sections 19 and 20.','https://inforegulator.org.za/popia/',3),
  ('safety','Safety and accounts','Suspending someone affects their income. One person decides, another hears the appeal, and both are recorded.','POPIA section 71 limits decisions made only by a computer when they have legal or serious effects on a person.','https://inforegulator.org.za/popia/',4),
  ('research','Opportunities and company checks','A wrong notice or badge can cost a business money. The person who adds a notice does not publish it.','Internal rule, so that two people look at a notice before the public relies on it.',null,5),
  ('investment','Investment checks','Both sides give confidential business facts so that we can check them.','The Financial Advisory and Intermediary Services Act limits who may give financial advice. Our staff check facts and never advise.','https://www.fsca.co.za/',6),
  ('website','Website and lessons','What we publish must be right, and one person writes while another publishes.','The Electronic Communications and Transactions Act, section 43, lists what a website that sells must show.','https://www.gov.za/documents/electronic-communications-and-transactions-act',7),
  ('team','Our team','Staff records are personal information too. A manager sees the people of their own office.','Section 31 of the Basic Conditions of Employment Act says which work records an employer keeps, for three years. POPIA covers how they are protected.','https://www.labour.gov.za/',8),
  ('law','Law and control','The people who check the work must be able to see it without being able to change it.','POPIA section 55 gives the Information Officer the duty to see that the law is followed. Section 22 covers telling the Information Regulator and the people affected after a security compromise.','https://inforegulator.org.za/popia/',9),
  ('system','System','One switch here changes the platform for everyone.','POPIA section 19 asks us to find the risks, put safeguards in place, and check and update them.','https://inforegulator.org.za/popia/',10);

alter table app.permissions add column area text references app.access_areas,
  add column regional boolean not null default false,        -- works for one office. Everything else needs a role for all of Africa
  add column owner_only boolean not null default false;      -- can never be given to another role
comment on column app.permissions.regional is 'Set this only when every query behind the permission is limited with app.staff_in, app.staff_office or app.staff_ticket.';
alter table app.roles add column built_in boolean not null default true, add column needs_office boolean not null default false, add column retired_at timestamptz;

insert into app.permissions (code, scope, description, regional, owner_only) values
  ('staff.invite','staff','Invite new staff, for roles that hold no more than their own', false, false),
  ('staff.lock','staff','Lock a staff account at once in an emergency', false, false),
  ('roles.manage','staff','Create roles and choose what each one opens', false, true),
  ('security.read','staff','See two-step sign-in, sign-ins and refused attempts of the team', false, false),
  ('security.manage','staff','Set the sign-in rules for staff', false, true),
  ('finance.read','staff','See who has which plan, and what the plans are worth', false, false),
  ('tickets.handle','staff','Answer questions at the help desk', true, false),
  ('tickets.billing','staff','Answer questions about payments and plans', true, false),
  ('tickets.manage','staff','Run the help desk: hours, saved replies, sharing out work and results', false, false),
  ('email.manage','staff','Design our emails and see whether they arrived', false, false),
  ('rules.manage','staff','Keep country and trade rules up to date with their official source', false, false)
on conflict (code) do nothing;
update app.permissions set owner_only = true where code = 'staff.manage';
update app.permissions set regional = true where code in ('opps.edit','opps.publish','verify.decide','orgs.find','users.find','contacts.reveal','suspend','suspend.lift','recovery','institutions.approve','support.request','cases.read','partners.manage','workforce.read','workforce.manage','office.dashboard','dashboard.read','projects.check');
update app.permissions set area = case
  when code in ('users.find','contacts.reveal','orgs.find','support.request') then 'people'
  when code in ('plans.manage','finance.read','tickets.billing') then 'money'
  when code in ('tickets.handle','tickets.manage','inbox.handle') then 'support'
  when code in ('suspend','suspend.lift','recovery','cases.read','reports.handle','institutions.approve','projects.check') then 'safety'
  when code in ('opps.edit','opps.publish','sources.edit','verify.decide','corrections.handle','impact.record') then 'research'
  when code like 'diligence.%' then 'investment'
  when code in ('content.edit','content.publish','site.edit','site.publish','taxonomy.edit','email.manage','sponsor.manage') then 'website'
  when code in ('workforce.read','workforce.manage','offices.manage','office.dashboard','partners.manage','staff.manage','staff.invite','staff.lock','roles.manage','dashboard.read') then 'team'
  when code in ('compliance.manage','legal.publish','audit.read','rules.manage','security.read') then 'law'
  else 'system' end where scope = 'staff';

-- ---------- One owner ----------
-- The owner holds every staff permission, also the ones added later. Two people are still needed to publish a notice, because the person who wrote it can't.
create function app.owner_gets_new_permissions() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if new.scope = 'staff' then insert into role_permissions (role_code, permission_code) values ('super_admin', new.code) on conflict do nothing; end if;
  return null;
end $$;
create trigger owner_gets_all after insert on app.permissions for each row execute function app.owner_gets_new_permissions();
insert into app.role_permissions (role_code, permission_code) select 'super_admin', code from app.permissions where scope = 'staff' on conflict do nothing;
create function app.guard_role_permission() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if tg_op = 'DELETE' then
    if old.role_code = 'super_admin' then raise exception 'The owner keeps every permission' using errcode = 'check_violation'; end if;
    return old;
  end if;
  if exists (select 1 from role_permissions where role_code = new.role_code and permission_code = new.permission_code) then return null; end if; -- given already
  if new.role_code <> 'super_admin' and exists (select 1 from permissions where code = new.permission_code and owner_only) then
    raise exception 'Only the owner can hold this permission' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger guard_role_permission before insert or delete on app.role_permissions for each row execute function app.guard_role_permission();
update app.roles set name = 'Owner and Super Admin', description = 'Full control. There is only one, and nobody can be invited to it', sort = 0 where code = 'super_admin';

-- Any extra Super Admin from before this rule ends here, and the audit record says so. The first one stays.
with extra as (update app.staff_roles s set ended_at = now() where role_code = 'super_admin' and ended_at is null
  and id <> (select id from app.staff_roles where role_code = 'super_admin' and ended_at is null order by created_at, id limit 1) returning user_id)
insert into app.audit_logs (actor_kind, action, target_type, target_id, reason) select 'system', 'staff.role_ended', 'user', user_id::text, 'Afrivexis now has one owner' from extra;
create unique index one_owner on app.staff_roles ((true)) where role_code = 'super_admin' and ended_at is null;
drop table app.staff_role_requests;           -- a second Super Admin no longer exists, so nothing waits for one

-- ---------- More roles ----------
insert into app.roles (code, scope, name, description, sort, needs_office) values
  ('chief_executive','staff','Chief Executive (CEO)','Leads the company: results, money, offices, team and publishing. Private contact details, security settings and roles stay closed',1,false),
  ('operations_manager','staff','Operations manager','Keeps daily work moving in every office',2,false),
  ('country_manager','staff','Country manager','Runs one country office and its team',15,true),
  ('people_manager','staff','People manager (HR)','Keeps staff records, offices and leave up to date',18,false),
  ('finance_manager','staff','Finance manager','Plans, prices, subscriptions and payment questions',19,false),
  ('support_manager','staff','Support manager','Runs the help desk, its hours, saved replies and results',20,false),
  ('trade_officer','staff','Trade rules officer','Keeps country and trade rules correct, each with its official source',21,false),
  ('privacy_officer','staff','Privacy officer','Privacy requests, incidents and the duties under POPIA and other privacy laws',22,false),
  ('government_relations','staff','Government relations','Confirms public bodies and works with them',23,false),
  ('commercial_manager','staff','Sponsorship and sales','Sponsored places and business partners',24,false),
  ('communications_manager','staff','Communications','Website wording, news, campaigns and email design',25,false),
  ('technical_admin','staff','Technical support','System health, outside services and team sign-in security. No member records',26,false);
update app.roles set needs_office = true where code = 'regional_manager';
insert into app.role_permissions (role_code, permission_code)
select r, p from (values
  ('chief_executive', array['workforce.read','workforce.manage','offices.manage','office.dashboard','dashboard.read','partners.manage','orgs.find','users.find','cases.read','finance.read','plans.manage','sponsor.manage','country.manage','institutions.approve','integrations.read','audit.read','security.read','staff.lock','compliance.manage','rules.manage','tickets.handle','tickets.billing','tickets.manage','inbox.handle','site.edit','site.publish','content.edit','content.publish','email.manage','impact.record']),
  ('operations_manager', array['workforce.read','workforce.manage','office.dashboard','dashboard.read','partners.manage','orgs.find','users.find','cases.read','tickets.handle','tickets.manage','inbox.handle','impact.record','institutions.approve']),
  ('country_manager', array['workforce.read','workforce.manage','office.dashboard','dashboard.read','partners.manage','orgs.find','users.find','cases.read','tickets.handle']),
  ('regional_manager', array['tickets.handle']),
  ('people_manager', array['workforce.read','workforce.manage','offices.manage','staff.lock','security.read']),
  ('finance_manager', array['workforce.read','dashboard.read','finance.read','plans.manage','sponsor.manage','tickets.billing','orgs.find']),
  ('support', array['tickets.handle']),
  ('support_manager', array['workforce.read','dashboard.read','orgs.find','users.find','contacts.reveal','cases.read','support.request','inbox.handle','tickets.handle','tickets.manage','suspend.lift','recovery']),
  ('trade_officer', array['workforce.read','dashboard.read','rules.manage','content.edit','country.manage']),
  ('compliance_officer', array['rules.manage','security.read']),
  ('privacy_officer', array['workforce.read','dashboard.read','compliance.manage','inbox.handle','audit.read','security.read']),
  ('government_relations', array['workforce.read','dashboard.read','orgs.find','institutions.approve','partners.manage']),
  ('commercial_manager', array['workforce.read','dashboard.read','orgs.find','sponsor.manage','partners.manage']),
  ('communications_manager', array['workforce.read','dashboard.read','site.edit','site.publish','content.edit','email.manage']),
  ('technical_admin', array['workforce.read','integrations.read','security.read']),
  ('auditor', array['security.read'])) x(r, ps), unnest(ps) p;

-- ---------- Offices inside regions ----------
alter table app.offices add column kind text not null default 'regional' check (kind in ('head_office','regional','country')), add column parent_id uuid references app.offices,
  add column goals text, alter column country_code drop not null, alter column city drop not null,
  add constraint open_office_has_a_place check (status <> 'open' or (country_code is not null and city is not null)), add constraint not_its_own_parent check (parent_id <> id);
create index offices_parent on app.offices (parent_id);
create function app.office_within(child uuid, top uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  with recursive up as (select id, parent_id, 1 as step from offices where id = child union all select o.id, o.parent_id, step + 1 from offices o join up on o.id = up.parent_id where step < 6)
  select exists (select 1 from up where id = top) $$;

-- A role for one office counts only for permissions that are limited to that office's countries, and only while the office is open.
create or replace function app.staff_can(perm text) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select current_setting('app.staff', true) = 'on' and exists (
    select 1 from staff_roles s join users u on u.id = s.user_id
    join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
    join permissions p on p.code = perm
    left join offices o on o.id = s.office_id
    where s.user_id = uid() and s.ended_at is null and u.account_kind = 'staff' and u.status = 'active'
      and (s.office_id is null or (p.regional and o.status = 'open')))
$$;
create or replace function app.staff_office(perm text, office uuid) returns boolean
language sql stable security definer set search_path = app, pg_temp as $$
  select current_setting('app.staff', true) = 'on' and exists (
    select 1 from staff_roles s join users u on u.id = s.user_id
    join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
    left join offices o on o.id = s.office_id
    where s.user_id = uid() and s.ended_at is null and u.account_kind = 'staff' and u.status = 'active'
      and (s.office_id is null or (o.status = 'open' and app.office_within(office, s.office_id))))
$$;
-- The countries a person may work on. Null means every country.
create function app.staff_countries(perm text) returns text[]
language sql stable security definer set search_path = app, pg_temp as $$
  select case when bool_or(s.office_id is null) then null else coalesce(array_agg(distinct c) filter (where c is not null), '{}') end
  from staff_roles s join role_permissions rp on rp.role_code = s.role_code and rp.permission_code = perm
  left join offices o on o.id = s.office_id and o.status = 'open' left join lateral unnest(o.covers) c on true
  where s.user_id = uid() and s.ended_at is null and current_setting('app.staff', true) = 'on'
$$;
drop policy support_ask on app.support_access;
create policy support_ask on app.support_access for insert with check (staff_id = app.uid() and status = 'requested' and app.staff_in('support.request', app.org_country(organisation_id)));

-- ---------- Joining and leaving ----------
create table app.staff_invitations (
  id uuid primary key default gen_random_uuid(), email text not null, display_name text not null, job_title text not null,
  role_codes text[] not null check (cardinality(role_codes) between 1 and 6 and not 'super_admin' = any(role_codes)),
  office_id uuid references app.offices, manager_id uuid references app.users, message text,
  token_hash text not null unique, status text not null default 'open' check (status in ('open','accepted','declined','cancelled','expired')),
  invited_by uuid not null references app.users, accepted_by uuid references app.users,
  expires_at timestamptz not null default now() + interval '7 days', sent_at timestamptz not null default now(), sent_count int not null default 1,
  created_at timestamptz not null default now(), answered_at timestamptz
);
create unique index one_open_staff_invitation on app.staff_invitations (lower(email)) where status = 'open';
alter table app.user_consents drop constraint user_consents_document_check, add constraint user_consents_document_check check (document in ('adult','terms','privacy','marketing','whatsapp','staff_confidentiality'));
alter table app.staff_roles add column reviewed_at timestamptz, add column reviewed_by uuid references app.users;
alter table app.staff_profiles add column locked_at timestamptz, add column locked_by uuid references app.users, add column lock_reason text;
create table app.recovery_codes (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users on delete cascade,
  code_hash text not null unique, created_at timestamptz not null default now(), used_at timestamptz
);
create index recovery_codes_user on app.recovery_codes (user_id) where used_at is null;
create index audit_refused on app.audit_logs (created_at desc) where result <> 'ok';
insert into app.system_settings (key, value) values
  ('staff_security', '{"session_hours": 12, "idle_minutes": 60, "review_days": 90, "email_domains": []}') on conflict do nothing;

-- ---------- Help desk ----------
create table app.support_tickets (
  id uuid primary key default gen_random_uuid(), ref text not null unique default 'H-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8)),
  user_id uuid references app.users on delete set null, name text not null, email text not null, organisation_id uuid references app.organisations on delete set null,
  guest_keys text[] not null default '{}', -- hashes. Each email to a visitor carries its own key; the last ten work
  channel text not null default 'chat' check (channel in ('chat','form','staff')), place text not null default 'site' check (place in ('site','portal','app')),
  category text not null check (category in ('account','listing','merchant','company_check','billing','safety','technical','privacy','other')),
  subject text not null, status text not null default 'open' check (status in ('open','waiting','solved','closed')), -- waiting = for the member's answer
  priority text not null default 'normal' check (priority in ('low','normal','high','urgent')),
  country_code char(2) references app.country_config, office_id uuid references app.offices, assigned_to uuid references app.users,
  first_reply_due timestamptz, first_replied_at timestamptz, solved_at timestamptz,
  rating int check (rating between 1 and 5), rating_note text,
  customer_read_at timestamptz not null default now(), last_customer_at timestamptz not null default now(), last_staff_at timestamptz, customer_told_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index tickets_open on app.support_tickets (category, country_code, first_reply_due) where status in ('open','waiting');
create index tickets_mine on app.support_tickets (assigned_to, updated_at desc) where status in ('open','waiting');
create index tickets_member on app.support_tickets (user_id, updated_at desc);
create index tickets_recent on app.support_tickets (updated_at desc);
create table app.support_messages (
  id bigint generated always as identity primary key, ticket_id uuid not null references app.support_tickets on delete cascade,
  side text not null check (side in ('member','staff','system')), author_id uuid references app.users on delete set null,
  internal boolean not null default false, body text not null check (length(body) <= 5000), created_at timestamptz not null default now(),
  check (not internal or side <> 'member')
);
create index support_messages_ticket on app.support_messages (ticket_id, id);
create table app.support_replies (
  id uuid primary key default gen_random_uuid(), title text not null, body text not null, category text,
  created_by uuid references app.users, updated_at timestamptz not null default now()
);
insert into app.support_replies (title, body, category) values
  ('Thank you and next step', 'Thank you for writing to Afrivexis. I am looking at this now and will come back to you here.', null),
  ('Never share a code', 'Afrivexis staff never ask for your password, PIN or six-digit code. If someone asked you for one, please tell us who it was and do not answer them.', 'safety'),
  ('How a company check works', 'You ask for a check on your company page, under Verification. A person looks at the official register and the documents you name. We tell you there and by email when it is done.', 'company_check'),
  ('Apply on the official page', 'Afrivexis shows the notice, but you apply with the body that published it. Open the notice and press the link to the original page. Never pay anyone to apply for a tender.', 'listing');
insert into app.system_settings (key, value) values ('help_desk', '{"timezone": "Africa/Johannesburg", "days": [1,2,3,4,5], "opens": "08:00", "closes": "17:00", "reply_hours": {"urgent": 1, "high": 4, "normal": 9, "low": 18},
  "team_name": "Afrivexis Support", "welcome": "Hello, and welcome to Afrivexis. How can we help?", "away": "We are closed now. Leave your question and a person will answer when we open."}') on conflict do nothing;

create function app.ticket_perm(category text) returns text language sql immutable set search_path = app, pg_temp as $$
  select case category when 'billing' then 'tickets.billing' when 'privacy' then 'compliance.manage' else 'tickets.handle' end $$;
-- Each team sees only its own questions, and an office sees only its own countries.
create function app.staff_ticket(category text, country text, office uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select staff_can(ticket_perm(category)) and (staff_in(ticket_perm(category), country) or (office is not null and staff_office(ticket_perm(category), office))) $$;

-- ---------- Branded email ----------
create table app.email_templates (
  key text primary key, name text not null, sent_when text not null, subject text not null, body text not null, button text,
  words text[] not null default '{}', updated_by uuid references app.users, updated_at timestamptz not null default now()
);
insert into app.email_templates (key, name, sent_when, subject, body, button, words) values
  ('staff_invitation','Staff invitation','Someone is invited to the admin panel','{inviter} invited you to join the Afrivexis team',E'Hello {name},\n\nYou are invited to join Afrivexis as {job}. Your access: {roles}, {office}.\n{message}\nThe link works once, for this email address only, until {expires}. You will choose a password and set up an authenticator app on your phone.\n\nIf you did not expect this, ignore this email.','Accept the invitation','{inviter,name,job,roles,office,message,expires}'),
  ('ticket_received','Question received','A member sends a new question','We have your question ({ref})',E'Hello {name},\n\nThank you for writing to us about “{subject}”. A person will answer. {when}\n\nWe never ask for your password, PIN or six-digit code.','Open the conversation','{name,ref,subject,when}'),
  ('ticket_reply','Answer from support','Staff answer a question','New answer to your question ({ref})',E'Hello {name},\n\n{agent} from {team} wrote:\n\n{message}','Read and reply','{name,ref,agent,team,message,subject}'),
  ('ticket_solved','Question solved','Staff mark a question as solved','Is your question solved? ({ref})',E'Hello {name},\n\nWe marked “{subject}” as solved. If something is still wrong, answer within 7 days and it opens again.\n\nPlease tell us how we did. It takes one press.','Tell us how we did','{name,ref,subject}'),
  ('security_alert','Security message','A sign-in setting of an account changes','{title}',E'Hello {name},\n\n{text}\n\nIf this was not you, change your password now and tell us at once.','Check my security','{name,title,text}');
insert into app.system_settings (key, value) values ('email_brand', '{"sender_name": "Afrivexis", "support_name": "Afrivexis Support", "reply_to": "", "footer": "Connecting Africa to Opportunity.", "accent": "#e0a11b"}') on conflict do nothing;
alter table app.email_outbox add column template text, add column button text, add column stream text not null default 'notice' check (stream in ('notice','support','security')), add column events jsonb not null default '[]';
create index outbox_recent on app.email_outbox (created_at desc);

-- ---------- Duties that come with staff access, support and trade ----------
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('staff_access','Staff access','Give each person only the access their work needs','Roles are set in the admin panel and checked on every request. Keep this true: review every role on time and end access on the day someone leaves.','Information Regulator, POPIA section 19','https://inforegulator.org.za/popia/','ZA',true,20),
  ('staff_confidential','Staff access','Have every staff member sign a confidentiality agreement','People who handle personal information for us must treat it as confidential. A lawyer writes the agreement and it is signed before the invitation is sent.','Information Regulator, POPIA section 20','https://inforegulator.org.za/popia/','ZA',true,21),
  ('deputy_officers','Privacy','Name deputy Information Officers if you need them','The owner or the CEO is usually the Information Officer. Record who it is and register any deputies before they start.','Information Regulator, POPIA sections 55 and 56','https://inforegulator.org.za/popia/','ZA',true,22),
  ('cross_border','Privacy','Confirm the rules for information that leaves South Africa','Regional offices in other countries and service providers abroad count as a transfer. A lawyer confirms the ground and the contracts.','Information Regulator, POPIA section 72','https://inforegulator.org.za/popia/','ZA',true,23),
  ('cybercrime','Staff access','Ask a lawyer whether we must report cybercrime to the police','Section 54 of the Cybercrimes Act puts a reporting duty, within 72 hours where possible, on electronic communications service providers and financial institutions. Confirm whether Afrivexis is one and whether the section is in force.','Cybercrimes Act 19 of 2020, section 54','https://www.gov.za/documents/cybercrimes-act-19-2020-1-jun-2021-0000','ZA',true,24),
  ('work_records','Our team','Keep work records for staff in South Africa','Time worked and pay are kept for three years from the last entry.','Department of Employment and Labour, Basic Conditions of Employment Act section 31','https://www.labour.gov.za/','ZA',false,25),
  ('ke_privacy','Regional offices','Before an office opens in Kenya: privacy law','Check registration with the Data Commissioner (section 18), the 72 hours to report a breach (section 43) and the proof needed before data leaves Kenya (section 48).','Office of the Data Protection Commissioner, Data Protection Act 2019','https://www.odpc.go.ke/','KE',false,30),
  ('ng_privacy','Regional offices','Before an office opens in Nigeria: privacy law','Check registration as a controller of major importance, a data protection officer, and the 72 hours to report a breach (section 40).','Nigeria Data Protection Commission, Data Protection Act 2023 and GAID 2025','https://ndpc.gov.ng/','NG',false,31),
  ('gh_privacy','Regional offices','Before an office opens in Ghana: privacy law','Check registration with the Commission.','Data Protection Commission, Data Protection Act 2012 (Act 843)','https://dataprotection.org.gh/','GH',false,32),
  ('trade_claims','Trade','Never promise a lower duty','Under the AfCFTA and regional agreements, a product gets a lower duty only with proof of origin that customs accepts. Pages on Afrivexis explain the rule, link to the official source and say when it was checked.','South African Revenue Service, rules of origin','https://www.sars.gov.za/customs-and-excise/rules-of-origin/','ZA',true,40),
  ('trade_review','Trade','Check the trade rules again on time','Each country and trade rule has a date for the next check. A rule that is past its date is not shown as current.','African Continental Free Trade Area Secretariat','https://au-afcfta.org/',null,false,41)
on conflict (code) do nothing;

-- ---------- Row-level security ----------
do $$ declare n text; begin
  foreach n in array array['access_areas','staff_invitations','recovery_codes','support_tickets','support_messages','support_replies','email_templates'] loop execute format('alter table app.%I enable row level security', n); end loop;
  foreach n in array array['support_tickets','support_replies','email_templates'] loop execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n); end loop;
end $$;
create policy r on app.access_areas for select using (app.staff_can('workforce.read'));
create policy r on app.staff_invitations for select using (app.staff_can('staff.manage') or app.staff_can('staff.invite'));
create policy r on app.support_tickets for select using (user_id = app.uid() or app.staff_ticket(category, country_code, office_id));
create policy u on app.support_tickets for update using (app.staff_ticket(category, country_code, office_id)) with check (true); -- a ticket may be passed to a team or office the sender can't see
create policy r on app.support_messages for select using (exists (select 1 from app.support_tickets t where t.id = ticket_id and (app.staff_ticket(t.category, t.country_code, t.office_id) or (t.user_id = app.uid() and not internal))));
create policy r on app.support_replies for select using (app.staff_can('tickets.handle') or app.staff_can('tickets.billing') or app.staff_can('tickets.manage'));
create policy w on app.support_replies for all using (app.staff_can('tickets.manage')) with check (app.staff_can('tickets.manage'));
create policy r on app.email_templates for select using (app.staff_can('email.manage'));
create policy w on app.email_templates for update using (app.staff_can('email.manage'));
-- Recovery codes have no policy, so no request can read them. Only the server compares them.
revoke insert, update, delete on app.access_areas, app.staff_invitations, app.recovery_codes, app.support_messages from app_user;
revoke insert, delete on app.support_tickets, app.email_templates from app_user;
revoke insert, update, delete on app.roles, app.permissions, app.role_permissions, app.staff_roles from app_user;
revoke execute on function app.owner_gets_new_permissions(), app.guard_role_permission() from public;
-- An office sees its own colleagues, not everybody's record.
drop policy sp_dir on app.staff_profiles;
create policy sp_dir on app.staff_profiles for select using (user_id = app.uid() or app.staff_office('workforce.read', office_id));
-- People who confirm public bodies see those requests, and no suspensions.
drop policy cases_staff on app.admin_cases;
create policy cases_staff on app.admin_cases for select using (
  app.staff_in('cases.read', coalesce(app.org_country(organisation_id), app.user_country(user_id)))
  or (kind = 'institution_approval' and app.staff_in('institutions.approve', app.org_country(organisation_id)))
  or (user_id = app.uid() and kind in ('suspension','appeal')));
create or replace function app.case_names(cid uuid) returns jsonb language sql stable security definer set search_path = app, pg_temp as $$
  select jsonb_build_object('person', u.display_name, 'organisation', o.name) from admin_cases c left join users u on u.id = c.user_id left join organisations o on o.id = c.organisation_id
  where c.id = cid and (staff_can('cases.read') or (c.kind = 'institution_approval' and staff_can('institutions.approve'))) $$;
drop policy sub_read on app.subscriptions;
create policy sub_read on app.subscriptions for select using (user_id = app.uid() or (organisation_id is not null and app.can(organisation_id, 'billing.read')) or app.staff_can('plans.manage') or app.staff_can('finance.read'));

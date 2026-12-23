-- Every job won through Afrivexis is followed from the agreed dates to proof of the finished work. Also the public gallery of sites and finished work.
insert into app.permissions (code, scope, description, read_only, international) values
  ('projects.read', 'organisation', 'See the jobs the organisation won or gave', true, true),
  ('projects.manage', 'organisation', 'Agree dates, send progress and proof, and confirm finished work', false, true),
  ('projects.check', 'staff', 'Check proof of finished work and decide cases about jobs', false, false);
insert into app.role_permissions (role_code, permission_code)
  select r, 'projects.read' from unnest(array['owner','admin','procurement','sales','finance']) r
  union all select r, 'projects.manage' from unnest(array['owner','admin','procurement','sales']) r
  union all select r, 'projects.check' from unnest(array['super_admin','reviewer','moderator','support']) r;

create sequence app.project_ref;
create table app.projects (
  id uuid primary key default gen_random_uuid(), ref text not null unique default 'JOB-' || lpad(nextval('app.project_ref')::text, 5, '0'),
  origin text not null check (origin in ('rfq','bid','direct')),
  rfq_id uuid unique references app.rfqs on delete set null, bid_id uuid unique references app.bids on delete set null, opportunity_id uuid references app.opportunities on delete set null,
  contractor_org uuid not null references app.organisations, client_org uuid references app.organisations, client_name text not null,
  kind text not null default 'goods' check (kind in ('goods','services','works')), title text not null, description text, country_code char(2) not null references app.country_config, place text,
  value numeric(18,2) check (value >= 0), currency char(3),
  -- agreeing: no dates yet. planned: dates agreed. checking: the finished work is sent with proof. ended: closed without a finished job.
  status text not null default 'agreeing' check (status in ('agreeing','planned','in_progress','checking','completed','ended')),
  starts_at timestamptz, due_at timestamptz, first_due_at timestamptz, started_at timestamptz, finished_at timestamptz, finish_sent_at timestamptz, completed_at timestamptz,
  completed_by text check (completed_by in ('client','team')), progress int not null default 0 check (progress between 0 and 100),
  proof_note text, proof_reference text, sent_back int not null default 0,
  was_late boolean not null default false,    -- the work was sent after the date both sides agreed
  ask jsonb,                                  -- one open question from one side to the other: new dates, or to end early
  rules_accepted_at timestamptz, rules_accepted_by uuid references app.users, rules_version text,
  related boolean not null default false,     -- someone belongs to both sides, so it never counts in a track record
  client_may_be_named boolean not null default false, paid text check (paid in ('on_time','late','no')),
  ended_reason text, ended_by text check (ended_by in ('contractor','client','team','system')), fault text check (fault in ('contractor','client','nobody')),
  late_warned_at timestamptz, last_update_at timestamptz,
  created_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (contractor_org is distinct from client_org),
  check (status in ('agreeing','ended') or (starts_at is not null and due_at is not null and rules_accepted_at is not null)),
  check (due_at is null or starts_at is null or due_at > starts_at),
  check (status not in ('in_progress','checking','completed') or started_at is not null),
  check (status not in ('checking','completed') or (finished_at is not null and proof_note is not null)),
  check ((status = 'completed') = (completed_by is not null)),
  check (status <> 'ended' or ended_reason is not null)
);
create index projects_contractor on app.projects (contractor_org, created_at desc);
create index projects_client on app.projects (client_org, created_at desc) where client_org is not null;
create index projects_running on app.projects (due_at) where status in ('agreeing','planned','in_progress','checking');
create trigger touch before update on app.projects for each row execute function app.touch();

-- What happened, in order. Nothing here is ever changed.
create table app.project_events (
  id bigint generated always as identity primary key, project_id uuid not null references app.projects on delete cascade,
  kind text not null, side text not null check (side in ('contractor','client','team','system')), actor_id uuid references app.users,
  note text, data jsonb, created_at timestamptz not null default now()
);
create index project_events_by on app.project_events (project_id, id);

-- A question for our team. Staff see a job only while one of these is open, or when they decide an appeal.
create table app.project_cases (
  id uuid primary key default gen_random_uuid(), project_id uuid references app.projects on delete cascade, organisation_id uuid references app.organisations, -- the organisation it is about
  reason text not null check (reason in ('late','no_dates','no_answer','proof','new_dates','end','problem','fraud','report')), details text not null,
  opened_side text not null check (opened_side in ('contractor','client','team','system')), opened_by uuid references app.users,
  answer text, answered_at timestamptz, answer_due timestamptz not null,
  status text not null default 'open' check (status in ('open','second','decided','appealed','closed')), -- closed: the two sides settled it before we decided
  outcome text check (outcome in ('none','confirm','send_back','more_time','end')), measure text check (measure in ('none','warning','hold','ban')), measure_org uuid references app.organisations,
  held_at timestamptz, held_org uuid references app.organisations,                            -- this case stops the organisation from taking new work
  note text, decided_by uuid references app.users, decided_at timestamptz, second_by uuid references app.users, second_note text,
  appeal text, appealed_at timestamptz, appeal_by uuid references app.users, appeal_result text check (appeal_result in ('upheld','overturned')), appeal_note text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (project_id is not null or organisation_id is not null),
  check (measure is null or measure = 'none' or measure_org is not null),
  check (status <> 'decided' or decided_by is not null),
  check (second_by is null or second_by <> decided_by),                                       -- nobody bans a business alone
  check (appeal_by is null or (appeal_by <> decided_by and appeal_by is distinct from second_by)),
  check (status <> 'decided' or measure <> 'ban' or second_by is not null)
);
create unique index one_open_case on app.project_cases (project_id) where status in ('open','second') and project_id is not null;
create index project_cases_waiting on app.project_cases (created_at) where status in ('open','second','appealed');
create index project_cases_org on app.project_cases (organisation_id);
create index project_cases_measure on app.project_cases (measure_org) where measure_org is not null;
create trigger touch before update on app.project_cases for each row execute function app.touch();

-- "hold": no new work until it is lifted, while running jobs can still be finished. A ban also stops the people who owned the business from starting again.
alter table app.organisations add column work_hold_at timestamptz;
create table app.org_bans (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations, case_id uuid references app.project_cases,
  registration_number text, people uuid[] not null default '{}', created_at timestamptz not null default now(), lifted_at timestamptz
);
create unique index one_ban on app.org_bans (organisation_id) where lifted_at is null;
create function app.registration_key(n text) returns text language sql immutable set search_path = pg_catalog as $$ select nullif(regexp_replace(upper(n), '[^A-Z0-9]', '', 'g'), '') $$;
create function app.ban_ends() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  update org_bans set lifted_at = now() where organisation_id = new.id and lifted_at is null;
  update project_cases set held_at = null where held_org = new.id and measure = 'ban';
  update organisations set work_hold_at = (select max(held_at) from project_cases where held_org = new.id) where id = new.id;
  return new;
end $$;
create trigger ban_ends after update of status on app.organisations for each row when (old.status = 'suspended' and new.status = 'active') execute function app.ban_ends();

-- Industrial sites, roads, buildings and other work a merchant wants to show. Linked to a job here, it carries the client's confirmation.
create table app.showcases (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, project_id uuid unique references app.projects on delete set null,
  slug text not null unique, title text not null, summary text not null,
  kind text not null check (kind in ('factory','warehouse','road','building','bridge','water','energy','mining','farm','equipment','delivery','other')),
  stage text not null check (stage in ('site','under_way','completed')), country_code char(2) not null references app.country_config, place text, started_on date, finished_on date,
  client_name text, client_agreed boolean not null default false,
  status text not null default 'draft' check (status in ('draft','in_review','live','refused','hidden')),
  review_note text, reviewed_by uuid references app.users, reviewed_at timestamptz, published_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (status <> 'live' or reviewed_by is not null), check (client_name is null or client_agreed), check (finished_on is null or started_on is null or finished_on >= started_on)
);
create index showcases_live on app.showcases (published_at desc) where status = 'live';
create index showcases_org on app.showcases (organisation_id);
create index showcases_waiting on app.showcases (updated_at) where status = 'in_review';
create trigger touch before update on app.showcases for each row execute function app.touch();

-- The same picture can be proof on a private job and, when the merchant chooses, part of the public gallery.
alter table app.media add column project_id uuid references app.projects on delete cascade, add column showcase_id uuid references app.showcases on delete cascade, add column stage text check (stage in ('before','during','finished'));
do $$ declare c text; begin
  select conname into strict c from pg_constraint where conrelid = 'app.media'::regclass and contype = 'c' and pg_get_constraintdef(oid) like '%num_nonnulls(story_id, opportunity_id, offering_id)%';
  execute format('alter table app.media drop constraint %I', c);
end $$;
alter table app.media add constraint media_one_place check (num_nonnulls(story_id, opportunity_id, offering_id, coalesce(project_id, showcase_id)) <= 1),
  add constraint media_stage check (stage is null or num_nonnulls(project_id, showcase_id) > 0);
create index media_project on app.media (project_id) where project_id is not null;
create index media_showcase on app.media (showcase_id) where showcase_id is not null;
-- A deleted gallery entry never takes the proof on a job with it.
create function app.keep_proof() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  update media set showcase_id = null, status = case when status = 'broken' then status else 'waiting' end, reviewed_by = null, reviewed_at = null where showcase_id = old.id and project_id is not null;
  return old;
end $$;
create trigger keep_proof before delete on app.showcases for each row execute function app.keep_proof();

do $$ declare n text; begin
  foreach n in array array['projects','project_events','project_cases','org_bans','showcases'] loop execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop;
end $$;
create function app.project_visible(pid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from projects p where p.id = pid and (can(p.contractor_org, 'projects.read') or (p.client_org is not null and can(p.client_org, 'projects.read'))
    or (staff_in('projects.check', p.country_code) and exists (select 1 from project_cases c where c.project_id = p.id and c.status in ('open','second','appealed'))))) $$;
create policy r on app.projects for select using (app.project_visible(id));
create policy r on app.project_events for select using (app.project_visible(project_id));
create policy r on app.project_cases for select using ((organisation_id is not null and app.can(organisation_id, 'projects.read')) or (measure_org is not null and app.can(measure_org, 'projects.read')) or (project_id is not null and app.project_visible(project_id)) or app.staff_can('projects.check'));
create policy r on app.showcases for select using (status = 'live' or app.can(organisation_id, 'company.edit') or app.staff_can('content.publish'));
drop policy r on app.media;
create policy r on app.media for select using (app.can(organisation_id, 'company.edit') or app.can(organisation_id, 'opps.submit') or app.staff_can('content.publish') or (project_id is not null and app.project_visible(project_id)));

alter table app.user_reports drop constraint user_reports_target_type_check;
alter table app.user_reports add constraint user_reports_target_type_check check (target_type in ('opportunity','company','article','rfq','message','user','event','group_post','assistant_answer','story','media','showcase'));
insert into app.feature_flags (key, enabled, description, area, before_on) values
  ('projects', true, 'Jobs won here are followed to proof of the finished work', 'Companies', null),
  ('showcases', true, 'Public gallery of sites and finished work, checked by staff first', 'Companies', null);
-- Days. Staff change them in the admin panel. The published job rules name the same numbers, so change both together.
insert into app.system_settings (key, value) values ('project_rules', '{"remind_after": 3, "no_dates_after": 14, "lapse_after": 30, "warn_after": 7, "case_after": 14, "confirm_within": 10, "update_every": 14, "answer_within": 7, "appeal_within": 30, "most_send_backs": 3}');

insert into app.legal_documents (slug, title, purpose, must_accept, required_before_launch, sort) values ('job-rules', 'Job rules', 'What both sides promise when a job is won through Afrivexis, and what happens when it is not finished.', false, true, 10);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('job_rules','Content','Confirm the job rules, holds and bans','Ask a lawyer to check that the rules are fair, that a business is heard before a ban, that the appeal is real, and what we may say in public about unfinished work.','Information Regulator','https://inforegulator.org.za/','ZA',true,47);
insert into app.articles (kind, slug, title, summary, body, status, version, needs_legal_review, sort, published_at) values ('legal', 'job-rules', 'Job rules', 'Finish what you win, or lose your place here.', '**This is a draft. A lawyer has not approved it yet.**

These rules cover every job won through Afrivexis. The contract, the price and the payment stay between the client and the business that does the work. Afrivexis is not part of the contract.

## When you win
- Record the job. A job won through a request for prices is recorded by itself. If you won a tender that you found here, mark your bid as won.
- Agree a start and a finish date with the client. Do this within 14 days.
- By agreeing the dates you accept these rules.

## While you work
- Say when you start.
- Send news of your progress at least every 14 days, with pictures when the work can be seen.
- Ask for a new date before the old one passes, and say why.
- Tell us about a problem early. Delays are not always your fault, and a problem you report stops the clock while we look at it.

## When you finish
- Say when you finished, describe what you delivered, and add proof: pictures, or the number of a signed delivery note or completion certificate.
- The client confirms the work, or sends it back with a reason and a date.
- If the client does not answer within 10 days, or is not on Afrivexis, our team checks the proof.

## When work is late
1. You get a reminder on the first day.
2. After 7 days you get a written warning.
3. After 14 days our team opens a case. You cannot send new quotations while that late job is open.
4. A person decides. We can give more time, record a warning, stop you from taking new work, or ban your business.

Lying about a job, false proof and fraud can stop new work at once.

## Bans
- We ask you for your side first, and give you at least 7 days to answer.
- Two people on our team must agree to a ban. No computer decides it.
- A banned business loses its public page and cannot post, quote or ask for quotations. Its owners cannot open another merchant account.
- You can appeal within 30 days. Somebody who was not part of the decision looks at it again.

## What clients promise
- Give the business access to the site and the information it needs.
- Answer within 10 days when work is sent as finished.
- Say honestly if the work is done, and pay as agreed.
- Clients who break these rules get the same warnings, holds and bans.

## What others can see
- A company page shows how many jobs were finished and confirmed, how many were on time, and how many we recorded as not finished.
- The price and the private messages on a job are never public. The client is named only if the client agrees.
- Jobs between businesses that share an owner or team member never count.
- Our team can open a job only while it has a question or a case for us.

## A wrong decision
Use **Appeal** on the case, or write to us. If we were wrong, we correct the record.', 'published', 'draft-1', true, 10, now());

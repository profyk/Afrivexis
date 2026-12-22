-- Knowledge content (guides, reports, lessons, help, legal, country and sector pages), the
-- entrepreneur journey, skills, mentors, programmes and impact measurement.
create table app.articles (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('help','legal','lesson','guide','report','country','sector','page')),
  slug text not null, title text not null, summary text not null default '', body text not null default '',
  country_code char(2) references app.country_config, sector_id uuid references app.sectors,
  topic text, audience text, access text not null default 'public' check (access in ('public','member','professional','enterprise')),
  status text not null default 'draft' check (status in ('draft','in_review','published','archived')),
  version text not null default '1', needs_legal_review boolean not null default false,
  authority text, data_period text, methodology text, assumptions text, limitations text,
  confidence text check (confidence in ('high','medium','low')),
  minutes int, sort int not null default 0,
  author_id uuid references app.users, reviewer_id uuid references app.users,
  effective_on date, published_at timestamptz, last_reviewed_on date,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  search tsvector generated always as (setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', summary), 'B') || setweight(to_tsvector('english', left(body, 50000)), 'C')) stored,
  unique (kind, slug, version),
  -- A report cannot go out without its method and limits.
  check (not (kind = 'report' and status = 'published') or (methodology is not null and limitations is not null and data_period is not null and reviewer_id is not null)),
  check (not (kind = 'guide' and status = 'published') or (authority is not null and reviewer_id is not null and last_reviewed_on is not null))
);
create unique index one_published_article on app.articles (kind, slug) where status = 'published';
create index articles_search on app.articles using gin (search);
create table app.article_sources (
  id uuid primary key default gen_random_uuid(), article_id uuid not null references app.articles on delete cascade,
  title text not null, publisher text, url text not null check (url ~ '^https?://'), accessed_on date, sort int not null default 0
);
create function app.article_visible(aid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from articles a where a.id = aid and (a.status = 'published' or staff_can('content.edit'))) $$;
create table app.learning_progress (
  user_id uuid references app.users on delete cascade, article_id uuid references app.articles on delete cascade,
  completed_at timestamptz not null default now(), primary key (user_id, article_id)
);

create table app.journey_steps (
  id uuid primary key default gen_random_uuid(), position int not null unique,
  title text not null, purpose text not null, tasks text[] not null, lesson_slug text, link text
);
create table app.business_ideas (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users on delete cascade,
  name text not null, problem text, customer text, solution text, evidence text, revenue text, costs text, next_test text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table app.journey_progress (
  user_id uuid references app.users on delete cascade, step_id uuid references app.journey_steps on delete cascade,
  tasks_done int[] not null default '{}', notes text, completed_at timestamptz,
  updated_at timestamptz not null default now(), primary key (user_id, step_id)
);
create table app.mentor_profiles (
  user_id uuid primary key references app.users on delete cascade,
  headline text not null, about text not null, topics text[] not null default '{}', country_code char(2) references app.country_config,
  availability text, status text not null default 'pending' check (status in ('pending','listed','refused','paused')),
  reviewed_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table app.mentor_requests (
  id uuid primary key default gen_random_uuid(), mentor_id uuid not null references app.mentor_profiles on delete cascade,
  user_id uuid not null references app.users on delete cascade, message text not null,
  status text not null default 'pending' check (status in ('pending','accepted','declined','completed')),
  created_at timestamptz not null default now()
);
create unique index one_open_mentor_request on app.mentor_requests (mentor_id, user_id) where status = 'pending';
create table app.skills_profiles (
  user_id uuid primary key references app.users on delete cascade,
  headline text not null default '', summary text, skills text[] not null default '{}',
  work_types text[] not null default '{}', visibility text not null default 'private' check (visibility in ('private','applications','members')),
  updated_at timestamptz not null default now()
);
create table app.skills_entries (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users on delete cascade,
  kind text not null check (kind in ('qualification','experience','portfolio','reference')),
  title text not null, organisation text, started_on date, ended_on date, description text, url text,
  verification_status text not null default 'self_reported' check (verification_status in ('self_reported','checked')),
  created_at timestamptz not null default now()
);

create table app.programmes (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  name text not null, description text not null, sponsor_name text, is_public boolean not null default false,
  status text not null default 'draft' check (status in ('draft','active','completed','cancelled')),
  starts_on date, ends_on date, created_by uuid not null references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table app.cohorts (
  id uuid primary key default gen_random_uuid(), programme_id uuid not null references app.programmes on delete cascade,
  name text not null, starts_on date, ends_on date, milestones text[] not null default '{}', created_at timestamptz not null default now()
);
create table app.cohort_members (
  id uuid primary key default gen_random_uuid(), cohort_id uuid not null references app.cohorts on delete cascade,
  user_id uuid not null references app.users on delete cascade,
  status text not null default 'invited' check (status in ('invited','active','completed','withdrawn','declined')),
  consented_at timestamptz, milestones_done int[] not null default '{}', created_at timestamptz not null default now(),
  unique (cohort_id, user_id), check (status in ('invited','declined') or consented_at is not null)
);
create function app.programme_manager(pid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from programmes p where p.id = pid and can(p.organisation_id, 'programme.manage')) $$;
create function app.cohort_manager(cid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from cohorts c where c.id = cid and programme_manager(c.programme_id)) $$;
create function app.in_programme(pid uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from cohorts c join cohort_members m on m.cohort_id = c.id where c.programme_id = pid and m.user_id = uid()) $$;

create table app.metric_definitions (
  code text primary key, name text not null, definition text not null, data_source text not null,
  basis text not null check (basis in ('system_recorded','self_reported','independently_verified')),
  deduplication text not null, evidence_required text not null, limitations text not null,
  automatic boolean not null default false, sort int not null default 0
);
create table app.metric_observations (
  id uuid primary key default gen_random_uuid(), metric_code text not null references app.metric_definitions,
  period_start date not null, period_end date not null, value numeric not null check (value >= 0),
  basis text not null check (basis in ('self_reported','independently_verified')),
  evidence text not null, organisation_id uuid references app.organisations,
  recorded_by uuid not null references app.users, verified_by uuid references app.users, verified_at timestamptz,
  created_at timestamptz not null default now(), check (period_end >= period_start),
  check (basis <> 'independently_verified' or (verified_by is not null and verified_by <> recorded_by))
);
create table app.assistant_queries (
  id uuid primary key default gen_random_uuid(), user_id uuid references app.users on delete cascade,
  question text not null, answer text, outcome text not null check (outcome in ('answered','sources_only','no_evidence','declined','failed')),
  retrieved jsonb not null default '[]', model text, prompt_version text,
  input_tokens int, output_tokens int, feedback text check (feedback in ('helpful','wrong','outdated')), feedback_note text,
  created_at timestamptz not null default now()
);
create index assistant_user_day on app.assistant_queries (user_id, created_at);

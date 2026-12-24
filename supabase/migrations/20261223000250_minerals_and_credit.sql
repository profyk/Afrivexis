-- The guide to Africa's minerals, and credit for the people who find or invent something.
-- The guide is public. A report is private: the person sees it, and staff who handle credit open it one at a time, on the record.
insert into app.feature_flags (key, enabled, description, area) values
  ('minerals', true, 'The guide to Africa''s minerals: what each looks like, where it is found and what it is used for', 'Learning'),
  ('credit', true, 'People report a find, an invention or old knowledge, get dated proof, and can ask for public credit', 'Learning');
alter table app.trade_rules drop constraint if exists trade_rules_topic_check;
alter table app.trade_rules add constraint trade_rules_topic_check check (topic ~ '^[a-z_]{3,20}$');

-- ---------- The guide ----------
create table app.minerals (
  slug text primary key check (slug ~ '^[a-z][a-z0-9-]{1,40}$'), name text not null, also text not null default '',
  kind text not null check (kind in ('precious','gem','metal','energy','everyday','care')),
  find text not null check (find in ('precious','diamond','gem','ore','radioactive','asbestos','heritage')),   -- what a finder should do first
  looks text not null, tell text not null, uses text[] not null, mined text not null, careful text not null default '',
  pictures jsonb not null default '[]' check (jsonb_typeof(pictures) = 'array'), sources jsonb not null default '[]' check (jsonb_typeof(sources) = 'array'),
  checked_on date not null, sort int not null default 100, active boolean not null default true, updated_by uuid references app.users, updated_at timestamptz not null default now()
);
create table app.mineral_places (
  id uuid primary key default gen_random_uuid(), mineral text not null references app.minerals on update cascade on delete cascade, country_code char(2) not null check (country_code ~ '^[A-Z]{2}$'),
  place text not null, note text not null default '', source_url text not null check (source_url ~ '^https?://'), sort int not null default 100, unique (mineral, country_code)
);
create index mineral_places_country on app.mineral_places (country_code);

-- ---------- Credit ----------
create table app.credit_reports (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users, ref text not null unique check (ref ~ '^AFX-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$'),
  kind text not null check (kind in ('mineral','invention','knowledge')), title text not null, story text not null, country_code char(2) not null check (country_code ~ '^[A-Z]{2}$'),
  mineral text references app.minerals on update cascade on delete set null, happened_on date, others text,      -- everybody else who helped
  place text, share_place boolean not null default false,                                                          -- staff read the place only when the person allows it
  protection text check (protection in ('none','provisional','granted','unsure')), told_officials boolean not null default false,
  status text not null default 'draft' check (status in ('draft','sent','reading','answered','closed')), sent_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), check ((status = 'draft') = (sent_at is null))
);
create index credit_reports_owner on app.credit_reports (user_id, created_at desc);
create index credit_reports_queue on app.credit_reports (sent_at) where status in ('sent','reading');
create trigger touch before update on app.credit_reports for each row execute function app.touch();

-- Every dated step. Each one holds the fingerprint of the one before, so nobody can slip something in or change a date later without a trace.
create table app.credit_entries (
  id bigint generated always as identity primary key, report_id uuid not null references app.credit_reports on delete cascade, step int not null check (step > 0),
  kind text not null check (kind in ('sent','added','answer')), body text not null, by_staff boolean not null default false, author_id uuid references app.users, made_at timestamptz not null,
  record text not null,                                                                                             -- the exact words that were dated, for the person only
  digest text not null check (digest = encode(sha256(convert_to(record, 'UTF8')), 'hex')), unique (report_id, step)
);
create index credit_entries_digest on app.credit_entries (digest);
create table app.credit_pictures (
  id uuid primary key default gen_random_uuid(), report_id uuid not null references app.credit_reports on delete cascade, about text not null, path text not null, sha256 text not null, size_bytes int not null,
  entry_step int, created_at timestamptz not null default now()    -- empty until it is part of a dated step
);
create index credit_pictures_report on app.credit_pictures (report_id);
-- What the public reads. The person writes it or agrees to it; staff only approve or refuse. It never holds the exact place.
create table app.credit_honours (
  id uuid primary key default gen_random_uuid(), report_id uuid not null unique references app.credit_reports on delete cascade, slug text not null unique, name text not null, title text not null, story text not null,
  country_code char(2) not null, kind text not null check (kind in ('mineral','invention','knowledge')), adult boolean not null, understands boolean not null,
  status text not null default 'waiting' check (status in ('waiting','shown','refused','withdrawn')), checked text, note text, reviewed_by uuid references app.users, reviewed_at timestamptz, shown_at timestamptz,
  updated_at timestamptz not null default now(), check (adult and understands), check (status <> 'shown' or (reviewed_by is not null and checked is not null))
);
create index credit_honours_shown on app.credit_honours (shown_at desc) where status = 'shown';
create trigger touch before update on app.credit_honours for each row execute function app.touch();

create function app.credit_history() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin raise exception 'A dated step cannot be changed'; end $$;
create trigger never_changes before update on app.credit_entries for each row execute function app.credit_history();

-- ---------- Who may read and write ----------
insert into app.permissions (code, scope, description, regional, area) values ('credit.handle', 'staff', 'Read reports of finds and inventions, answer them, and decide on public credit', true, 'safety');
insert into app.role_permissions (role_code, permission_code) values ('super_admin', 'credit.handle'), ('reviewer', 'credit.handle') on conflict do nothing;
do $$ declare n text; begin foreach n in array array['minerals','mineral_places','credit_reports','credit_entries','credit_pictures','credit_honours'] loop
  execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;
create policy r on app.minerals for select using (active or app.staff_can('content.edit'));
create policy r on app.mineral_places for select using (true);
-- Staff have no direct way in: the desk reads through the system and writes down who opened what.
create policy r on app.credit_reports for select using (user_id = app.uid());
create policy r on app.credit_entries for select using (exists (select 1 from app.credit_reports c where c.id = report_id and c.user_id = app.uid()));
create policy r on app.credit_pictures for select using (exists (select 1 from app.credit_reports c where c.id = report_id and c.user_id = app.uid()));
create policy r on app.credit_honours for select using (status = 'shown' or exists (select 1 from app.credit_reports c where c.id = report_id and c.user_id = app.uid()));

insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('credit_promises', 'Minerals and inventions', 'Confirm what a dated report may promise', 'A lawyer reads the pages on credit and the certificate. They say that a report proves only what we received and when, and that it is not a patent, a licence or a right to a mineral.', 'Companies and Intellectual Property Commission', 'https://www.cipc.co.za/', 'ZA', true, 56),
  ('credit_duties', 'Minerals and inventions', 'Agree what we do when a report shows a crime or a danger', 'People may write that they hold raw gold or a rough diamond, or that they found something radioactive. Decide with a lawyer when we must tell the authorities, what we keep, and how we say this before somebody sends a report.', 'Department of Mineral and Petroleum Resources', 'https://www.dmpr.gov.za/', 'ZA', true, 57),
  ('credit_knowledge', 'Minerals and inventions', 'Protect the knowledge of communities', 'Old knowledge often belongs to a whole community. Ask a lawyer how consent works under the Protection, Promotion, Development and Management of Indigenous Knowledge Act 6 of 2019 before we publish any.', 'Department of Science, Technology and Innovation', 'https://www.gov.za/documents/acts/protection-promotion-development-and-management-indigenous-knowledge-act-6-2019', 'ZA', true, 58);

-- The industry pages lead to the guide and the lessons.
insert into app.sector_tools (sector_id, label, text, path, feature, sort) select s.id, x.l, x.t, x.p, x.f, x.n from (values
  ('mining','Africa’s minerals','See what each one looks like, where it is found and what it is used for.','/minerals','minerals',4),
  ('mining','Start a legal mining company','The steps from an idea to a licence.','/learn/start-a-mining-company',null,5),
  ('mining','The cost of illegal mining','The dangers, and where to get help.','/learn/illegal-mining',null,6)
) x(l_code, l, t, p, f, n) join app.sectors s on s.code = x.l_code;

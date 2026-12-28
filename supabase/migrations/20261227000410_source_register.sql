-- Every source we publish from is confirmed by a person, for a limited time, and the record says who did it and how.
alter table app.data_sources
  add column inside boolean not null default false,   -- a way in, such as "submitted by a member", and not a source of its own
  add column state text not null default 'waiting' check (state in ('waiting','confirmed','refused')),
  add column confirmed_at timestamptz, add column confirm_again_on date,
  add column added_by uuid references app.users, add column confirmed_by uuid references app.users,
  add constraint confirmed_says_when check (state <> 'confirmed' or (confirmed_at is not null and confirm_again_on is not null));
update app.data_sources set inside = true where code in ('member','official','official_site');

-- The websites of a source. An address below it, such as data.example.org, counts as well.
create table app.source_sites (
  host text primary key check (host ~ '^[a-z0-9-]+(\.[a-z0-9-]+)+$' and host !~ '^www\.'),
  source_id uuid not null references app.data_sources on delete cascade, created_at timestamptz not null default now()
);
create index source_sites_of on app.source_sites (source_id);
insert into app.source_sites (host, source_id) select h, s.id from (values
  ('etenders.gov.za','etenders_za'), ('worldbank.org','worldbank'), ('tenders.go.ke','ke_ppip'), ('ppa.gov.gh','gh_ppa')) x(h, c) join app.data_sources s on s.code = x.c;

-- Every decision stays, also after a later one.
create table app.source_checks (
  id uuid primary key default gen_random_uuid(), source_id uuid not null references app.data_sources on delete cascade,
  decision text not null check (decision in ('confirmed','refused','waiting')), evidence_url text check (evidence_url ~ '^https?://'), note text not null check (length(note) between 5 and 2000),
  checked_by uuid references app.users, created_at timestamptz not null default now()
);
create index source_checks_of on app.source_checks (source_id, created_at desc);
alter table app.source_sites enable row level security;
alter table app.source_checks enable row level security;

create function app.url_host(u text) returns text language sql immutable as $$ select regexp_replace(lower(substring(u from '^https?://(?:[^/?#@]*@)?([^/:?#]+)')), '^www\.', '') $$;

-- Everything we show with a link to where it comes from. Only the API reads it, for the source desk.
create view app.cited_sources as
  select 'opportunity' as kind, id::text as item, title, source_url as url, country_code::text, app.opp_public(status) as live, last_checked_at::date as checked_on, (last_checked_at + interval '14 days')::date as again_on from app.opportunities where source_url is not null
  union all select 'headline', id::text, title, url, country_code, status = 'live', published_at::date, null from app.headlines
  union all select 'story', id::text, title, source_url, null, status = 'live', reviewed_at::date, null from app.stories where source_url is not null
  union all select 'guide', a.slug, a.title || ': ' || s.title, s.url, null, a.status = 'published', s.accessed_on, null from app.article_sources s join app.articles a on a.id = s.article_id
  union all select 'trade_area', code, name, source_url, null, active, checked_on, check_again_on from app.trade_areas
  union all select 'trade_member', m.area_code || '-' || m.country_code, a.name || ': ' || m.country_code, m.source_url, m.country_code, a.active, m.checked_on, m.check_again_on from app.trade_area_members m join app.trade_areas a on a.code = m.area_code
  union all select 'trade_rule', id::text, title, source_url, country_code, active, checked_on, check_again_on from app.trade_rules
  union all select 'industry_fact', id::text, title, source_url, country_code, active, checked_on, check_again_on from app.sector_facts
  union all select 'gap_fact', f.id::text, g.title || ': ' || f.label, f.source_url, null, g.status = 'published', f.checked_on, f.check_again_on from app.gap_facts f join app.gaps g on g.id = f.gap_id
  union all select 'mineral', m.slug, m.name || ': ' || coalesce(s->>'title', ''), s->>'url', null, m.active, m.checked_on, null from app.minerals m cross join lateral jsonb_array_elements(m.sources) s where s->>'url' is not null
  union all select 'mineral_place', p.id::text, m.name || ': ' || p.place, p.source_url, p.country_code, m.active, m.checked_on, null from app.mineral_places p join app.minerals m on m.slug = p.mineral
  union all select 'country_figure', min(country_code || '-' || code), min(name) || ' (' || country_code || ')', url, country_code, true, max(retrieved_at)::date, null from app.country_indicators group by country_code, code, url;
revoke all on app.cited_sources, app.source_sites, app.source_checks from public, app_user;

insert into app.permissions (code, scope, description, regional, owner_only, area) values
  ('sources.confirm','staff','Confirm or refuse a source, and choose the rule for sources', false, false, 'research') on conflict (code) do nothing;
insert into app.role_permissions (role_code, permission_code) values ('super_admin','sources.confirm'), ('chief_executive','sources.confirm'), ('reviewer','sources.confirm'), ('compliance_officer','sources.confirm') on conflict do nothing;
-- Off: a source nobody confirmed gives a warning. On: nothing new is published from it. A refused source is always closed.
insert into app.system_settings (key, value) values ('source_rule', '{"only_confirmed": false}') on conflict (key) do nothing;

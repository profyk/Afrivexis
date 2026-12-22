-- Keeps lists quick when there are hundreds of thousands of notices. Measured with 500,000 rows, see docs/ARCHITECTURE.md.
set search_path = app, extensions;

-- "No closing date" sorts last and counts as open, so one expression answers both "is it open" and "which closes first".
create index opp_open_closing on app.opportunities ((coalesce(closes_at, 'infinity'::timestamptz)), id) where status in ('verified_active','unverified_lead','upcoming');
create index opp_open_category on app.opportunities (category, (coalesce(closes_at, 'infinity'::timestamptz)), id) where status in ('verified_active','unverified_lead','upcoming');
create index opp_newest on app.opportunities (first_published_at desc nulls last, id) where status in ('verified_active','unverified_lead','upcoming');
create index opp_sitemap on app.opportunities (created_at, id) where status in ('verified_active','unverified_lead','upcoming');
drop index app.opp_live;

-- Company search used to read every company's text each time. The words are now kept ready and indexed.
alter table app.company_profiles add column search tsvector;
create function app.company_words(org uuid) returns tsvector language sql stable set search_path = app, extensions as $$
  select setweight(to_tsvector('english', o.name), 'A') || setweight(to_tsvector('english', coalesce(c.tagline, '')), 'B') || to_tsvector('english', coalesce(c.description, ''))
    || setweight(to_tsvector('english', coalesce((select string_agg(concat_ws(' ', f.name, f.category, f.description), ' ') from company_offerings f where f.organisation_id = o.id and f.is_public), '')), 'B')
  from organisations o join company_profiles c on c.organisation_id = o.id where o.id = org $$;
create function app.keep_company_words() returns trigger language plpgsql security definer set search_path = app, extensions as $$
declare org uuid;
begin
  if tg_table_name = 'organisations' then org := new.id; elsif tg_op = 'DELETE' then org := old.organisation_id; else org := new.organisation_id; end if;
  update company_profiles set search = company_words(org) where organisation_id = org;
  return null;
end $$;
revoke execute on function app.keep_company_words() from public;
create trigger words after insert or update of tagline, description on app.company_profiles for each row execute function app.keep_company_words();
create trigger words after update of name on app.organisations for each row execute function app.keep_company_words();
create trigger words after insert or update or delete on app.company_offerings for each row execute function app.keep_company_words();
update app.company_profiles set search = app.company_words(organisation_id);
create index company_search on app.company_profiles using gin (search);
create index company_order on app.organisations (verification_level desc, name, id) where status = 'active';

-- Publishing from the admin panel to the website and phone app, and the legal and compliance desk.
-- Wording: every change is a row in site_changes, so anything can be compared and restored.
create table app.site_fields (
  key text primary key check (key ~ '^[a-z_]+\.[a-z0-9_]+$'), section text not null, label text not null, help text,
  kind text not null check (kind in ('text','longtext','url','email','phone','items','toggle')),
  max_length int not null default 300, required boolean not null default false,
  second_person boolean not null default false,          -- contact and company details need a second pair of eyes
  value jsonb not null, sort int not null default 0, updated_at timestamptz not null default now()
);
create table app.site_changes (
  id uuid primary key default gen_random_uuid(), key text not null references app.site_fields on delete cascade,
  value jsonb not null, note text, status text not null default 'draft' check (status in ('draft','in_review','scheduled','published','replaced','refused')),
  author_id uuid references app.users, reviewer_id uuid references app.users, publish_at timestamptz, published_at timestamptz,
  created_at timestamptz not null default now()
);
create index site_changes_key on app.site_changes (key, created_at desc);
create unique index one_live_site_value on app.site_changes (key) where status = 'published';
create table app.site_notices (
  id uuid primary key default gen_random_uuid(), title text not null, body text not null default '', link text check (link is null or link ~ '^(/|https://)'),
  level text not null default 'info' check (level in ('info','warning','incident')), surface text not null default 'both' check (surface in ('website','app','both')),
  signed_in_only boolean not null default false, status text not null default 'draft' check (status in ('draft','live','ended')),
  starts_at timestamptz not null default now(), ends_at timestamptz not null, created_by uuid not null references app.users,
  created_at timestamptz not null default now(), check (ends_at > starts_at)
);
create table app.site_redirects (
  from_path text primary key check (from_path ~ '^/[a-z0-9/_-]*$'), to_path text not null check (to_path ~ '^/[A-Za-z0-9/_#?=&-]*$'),
  created_by uuid references app.users, created_at timestamptz not null default now(), check (from_path <> to_path)
);

-- Pages and legal documents: scheduling, a plain summary of what changed, and renewed acceptance.
alter table app.articles drop constraint articles_status_check;
alter table app.articles add check (status in ('draft','in_review','scheduled','published','archived')),
  add column publish_at timestamptz, add column change_summary text, add column material_change boolean not null default false,
  add column seo_title text, add column seo_description text,
  add check (status <> 'scheduled' or publish_at is not null),
  add check (not material_change or change_summary is not null);
create table app.legal_documents (
  slug text primary key, title text not null, purpose text not null, must_accept boolean not null default false,
  required_before_launch boolean not null default true, sort int not null default 0
);
insert into app.legal_documents (slug, title, purpose, must_accept, required_before_launch, sort) values
  ('terms','Terms of use','The agreement between Afrivexis and each person who signs up.',true,true,1),
  ('privacy','Privacy notice','What personal information is collected, why, who receives it and people’s rights under POPIA.',true,true,2),
  ('cookies','Cookie notice','What is stored on a visitor’s device.',false,true,3),
  ('acceptable-use','Acceptable use rules','What members may not post or do, and what happens if they do.',false,true,4),
  ('disclaimer','Information disclaimer','The limits of listings, research and assistant answers.',false,true,5),
  ('paia-manual','PAIA manual','How to ask for records under the Promotion of Access to Information Act.',false,true,6),
  ('accessibility','Accessibility statement','How usable the site is for disabled people and how to report a problem.',false,true,7),
  ('billing-terms','Billing, cancellation and refunds','Needed only once paid plans are sold.',false,false,8),
  ('data-processing','Data processing agreement','For organisations that ask Afrivexis to handle personal information for them.',false,false,9);
insert into app.system_settings (key, value) values ('legal_required', '{}') on conflict do nothing;

-- Messages from the public website, including privacy and PAIA requests from people without accounts.
create table app.contact_messages (
  id uuid primary key default gen_random_uuid(), ref text not null unique default 'M-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8)),
  topic text not null check (topic in ('general','support','privacy','paia','partnership','press','report')),
  name text not null, email text not null, message text not null check (length(message) <= 5000), user_id uuid references app.users on delete set null,
  status text not null default 'open' check (status in ('open','in_progress','done','spam')), assigned_to uuid references app.users,
  due_on date, notes text, created_at timestamptz not null default now(), closed_at timestamptz
);
create index contact_open on app.contact_messages (due_on, created_at) where status in ('open','in_progress');

-- What the law asks of Afrivexis itself, who owns it, and proof that it was done.
create table app.compliance_register (
  id uuid primary key default gen_random_uuid(), code text not null unique, area text not null, title text not null, detail text not null,
  authority text not null, url text not null check (url ~ '^https://'), country_code char(2) references app.country_config,
  article_slug text references app.legal_documents, before_launch boolean not null default true,
  status text not null default 'not_started' check (status in ('not_started','in_progress','done','not_applicable')),
  owner_user uuid references app.users, due_on date, done_on date, renews_on date, evidence text, lawyer_confirmed boolean not null default false,
  sort int not null default 0, updated_at timestamptz not null default now(),
  check (status <> 'done' or (done_on is not null and evidence is not null))
);
create table app.incidents (
  id uuid primary key default gen_random_uuid(), title text not null, kind text not null check (kind in ('personal_data','security','outage','fraud')),
  severity text not null check (severity in ('low','medium','high')), details text not null,
  status text not null default 'open' check (status in ('open','contained','closed')), discovered_at timestamptz not null, people_affected int,
  regulator_told_at timestamptz, people_told_at timestamptz, lessons text, lead_user uuid references app.users, created_by uuid not null references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, article_slug, sort) values
  ('company','Company','Register the company','Choose the legal form, register it, then fill in the legal name, registration number and address under Website wording.','CIPC','https://www.cipc.co.za/','ZA',null,1),
  ('info_officer','Privacy','Register the Information Officer','POPIA expects the head of the organisation, or someone they appoint, to be registered as Information Officer.','Information Regulator','https://inforegulator.org.za/','ZA','privacy',2),
  ('popia_notice','Privacy','Publish a reviewed privacy notice','A lawyer checks the draft, including the service providers that store data outside South Africa.','Information Regulator','https://inforegulator.org.za/popia/','ZA','privacy',3),
  ('operators','Privacy','Sign data agreements with service providers','Supabase, Railway, Vercel, Resend and the AI provider each handle personal information for Afrivexis.','Information Regulator','https://inforegulator.org.za/popia/','ZA',null,4),
  ('breach_plan','Privacy','Test the data incident steps','Security compromises are reported through the Information Regulator’s online portal, and affected people are told.','Information Regulator','https://inforegulator.org.za/portal/','ZA',null,5),
  ('marketing','Privacy','Keep marketing opt-in only','Under POPIA, not opting out does not count as consent. Afrivexis asks separately and records the answer.','Information Regulator','https://inforegulator.org.za/popia/','ZA','privacy',6),
  ('paia','Access to information','Publish the PAIA manual','A manual explaining what records are held and how to request them.','Information Regulator','https://inforegulator.org.za/','ZA','paia-manual',7),
  ('ect43','Website','Show the supplier details required for online sales','Section 43 of the ECT Act lists what a website that sells must show, such as full name and legal status, addresses, registration number, price and refund policy.','Electronic Communications and Transactions Act, section 43','https://www.acts.co.za/electronic-communications-and-transactions-act-2002/43__information_to_be_provided','ZA','terms',8),
  ('terms_review','Website','Have the terms and disclaimer reviewed','The published text is a draft until a lawyer has approved it.','Your lawyer','https://www.lssa.org.za/','ZA','terms',9),
  ('tender_licence','Data','Get written confirmation of the tender data licence','National Treasury states the licence in different ways. All allow reuse. Ask for one written answer before selling paid plans.','National Treasury','https://data.etenders.gov.za/','ZA',null,10),
  ('trademark','Brand','Check and register the Afrivexis name','Search the trade marks register before spending on the brand.','CIPC','https://www.cipc.co.za/','ZA',null,11);
update app.compliance_register set before_launch = false where code in ('ect43','trademark');

insert into app.permissions (code, scope, description) values
  ('site.edit','staff','Edit website wording, notices and redirects'), ('site.publish','staff','Publish website wording and notices'),
  ('compliance.manage','staff','Run the compliance register, incidents and privacy requests'), ('inbox.handle','staff','Answer messages from the website');
insert into app.roles (code, scope, name, description, sort) values ('compliance_officer','staff','Legal and compliance','Legal documents, privacy requests, incidents and the compliance register',16);
insert into app.role_permissions (role_code, permission_code) values
  ('super_admin','site.edit'),('super_admin','site.publish'),('super_admin','compliance.manage'),('super_admin','inbox.handle'),
  ('content_editor','site.edit'),('reviewer','site.edit'),('reviewer','site.publish'),('support','inbox.handle'),('regional_manager','inbox.handle'),
  ('compliance_officer','content.edit'),('compliance_officer','legal.publish'),('compliance_officer','compliance.manage'),('compliance_officer','inbox.handle'),('compliance_officer','dashboard.read'),('compliance_officer','workforce.read'),('compliance_officer','audit.read');

do $$ declare n text; begin
  foreach n in array array['site_fields','site_changes','site_notices','site_redirects','legal_documents','contact_messages','compliance_register','incidents'] loop execute format('alter table app.%I enable row level security', n); end loop;
  foreach n in array array['site_fields','compliance_register','incidents'] loop execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n); end loop;
end $$;
create policy r on app.site_fields for select using (true);
create policy r on app.site_redirects for select using (true);
create policy r on app.legal_documents for select using (true);
create policy r on app.site_changes for select using (app.staff_can('site.edit'));
create policy w on app.site_changes for insert with check (app.staff_can('site.edit') and author_id = app.uid() and status in ('draft','in_review'));
revoke insert, update, delete on app.site_fields, app.legal_documents from app_user;
revoke update, delete on app.site_changes from app_user;       -- history is never rewritten by a person
create policy r on app.site_notices for select using ((status = 'live' and now() between starts_at and ends_at and (not signed_in_only or app.uid() is not null)) or app.staff_can('site.edit'));
create policy w on app.site_notices for all using (app.staff_can('site.edit')) with check (app.staff_can('site.edit') and (status <> 'live' or app.staff_can('site.publish')));
create policy w on app.site_redirects for all using (app.staff_can('site.publish')) with check (app.staff_can('site.publish'));
create policy inbox on app.contact_messages for select using (app.staff_can('inbox.handle') and (topic not in ('privacy','paia') or app.staff_can('compliance.manage')));
create policy inbox_edit on app.contact_messages for update using (app.staff_can('inbox.handle') and (topic not in ('privacy','paia') or app.staff_can('compliance.manage')));
revoke insert, delete on app.contact_messages from app_user;
create policy rw on app.compliance_register for all using (app.staff_can('compliance.manage')) with check (app.staff_can('compliance.manage'));
create policy rw on app.incidents for all using (app.staff_can('compliance.manage')) with check (app.staff_can('compliance.manage'));
revoke delete on app.compliance_register, app.incidents from app_user;
drop policy art_edit on app.articles;
create policy art_edit on app.articles for all using (app.staff_can('content.edit'))
  with check (app.staff_can('content.edit') and (kind <> 'legal' or status not in ('published','scheduled') or app.staff_can('legal.publish')));
-- People can read a legal document before it takes effect.
drop policy art_read on app.articles;
create policy art_read on app.articles for select using (status = 'published' or (kind = 'legal' and status in ('scheduled','archived') and reviewer_id is not null) or app.staff_can('content.edit'));

insert into app.site_fields (key, section, label, help, kind, max_length, required, second_person, value, sort) values
  ('home.title','Home page','Main heading',null,'text',90,true,false,'"Connecting Africa to Opportunity"',1),
  ('home.intro','Home page','Introduction','One or two short sentences under the heading.','longtext',300,true,false,'"Find tenders, funding and buyers. Show what your business can do. Start with South Africa, with more countries to follow."',2),
  ('home.steps','Home page','How it works','Each item has a title and a short text.','items',2000,true,false,'[{"title":"Find","text":"Search open tenders, funding and support programmes, each with a link to the original notice."},{"title":"Prepare","text":"See what is asked for, keep your documents ready and work on bids as a team."},{"title":"Connect","text":"Publish a company page, answer requests for quotation and meet buyers and suppliers."}]',3),
  ('home.audiences','Home page','Who it is for',null,'items',2500,true,false,'[{"title":"Entrepreneurs","text":"Turn an idea into a business, step by step.","url":"/impact"},{"title":"Small businesses","text":"Find work you qualify for and get quotation-ready.","url":"/opportunities"},{"title":"Buyers","text":"Ask several checked suppliers for quotations at once.","url":"/companies"},{"title":"Institutions","text":"Run programmes and report on real results.","url":"/institutions"}]',4),
  ('about.mission','About page','Mission',null,'longtext',600,true,false,'"Afrivexis is the African Business Access and Intelligence Network. We help people and businesses across Africa find real opportunities, prepare for them and meet the people behind them."',10),
  ('about.promises','About page','Promises',null,'items',2500,true,false,'[{"title":"Every listing shows its source","text":"You can always open the original notice, and see when we last checked it."},{"title":"Verified means checked","text":"A verification badge lists what was checked, by what method and when it expires."},{"title":"Paid placements are labelled","text":"Money never changes search results or verification."},{"title":"Your documents stay yours","text":"Our staff cannot open private records unless an Owner agrees."}]',11),
  ('company.legal_name','Company and contact','Legal name','Leave empty until the company is registered.','text',200,false,true,'""',20),
  ('company.registration_number','Company and contact','Registration number',null,'text',60,false,true,'""',21),
  ('company.directors','Company and contact','Office bearers',null,'text',400,false,true,'""',22),
  ('company.address','Company and contact','Physical address, also for legal documents',null,'longtext',400,false,true,'""',23),
  ('company.pending_note','Company and contact','Note shown while company details are empty',null,'text',200,false,false,'"Company registration details will appear here once registration is complete."',24),
  ('contact.email','Company and contact','Public email address','Must be a mailbox someone reads.','email',200,false,true,'""',25),
  ('contact.phone','Company and contact','Public phone number',null,'phone',40,false,true,'""',26),
  ('contact.information_officer','Company and contact','Information Officer','Name and email for privacy and PAIA requests.','text',200,false,true,'""',27),
  ('footer.links','Header and footer','Extra footer links','Title and address of each link.','items',2000,false,false,'[]',30),
  ('footer.social','Header and footer','Social media links',null,'items',1000,false,false,'[]',31),
  ('app.ios_url','Phone app','App Store link','The button appears once this is filled in.','url',300,false,false,'""',40),
  ('app.android_url','Phone app','Google Play link',null,'url',300,false,false,'""',41),
  ('seo.title','Search engines','Home page title for search engines',null,'text',70,true,false,'"Afrivexis: Connecting Africa to Opportunity"',50),
  ('seo.description','Search engines','Home page description for search engines',null,'text',170,true,false,'"Find tenders, funding, buyers and suppliers in Africa. Every listing links to its original source. Free to search."',51);
insert into app.site_changes (key, value, note, status, published_at) select key, value, 'First version', 'published', now() from app.site_fields;

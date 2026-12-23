-- Tutorials, news and updates from merchants, and the pictures and videos they add. A person looks at everything before the public does.
create table app.stories (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade, slug text not null unique,
  kind text not null check (kind in ('tutorial','news','update')), title text not null, summary text not null, body text not null default '',
  topic text not null check (topic in ('money','saving','debt','banking','insurance','business','digital','safety')), minutes int check (minutes between 1 and 600),
  promotes boolean not null default false, source_url text check (source_url ~ '^https?://'),
  status text not null default 'draft' check (status in ('draft','in_review','live','refused','hidden')),
  review_note text, reviewed_by uuid references app.users, reviewed_at timestamptz, published_at timestamptz,
  created_by uuid not null references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check (status <> 'live' or reviewed_by is not null),
  check (kind <> 'tutorial' or not promotes),               -- teaching never sells
  check (kind <> 'news' or source_url is not null)          -- news says where it comes from
);
create index stories_live on app.stories (published_at desc) where status = 'live';
create index stories_by_merchant on app.stories (organisation_id, created_at desc);
create index stories_waiting on app.stories (updated_at) where status = 'in_review';
create trigger touch before update on app.stories for each row execute function app.touch();

-- A picture or video belongs to one story, one opportunity, one product, or to the merchant's page when none of these is set.
create table app.media (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  story_id uuid references app.stories on delete cascade, opportunity_id uuid references app.opportunities on delete cascade, offering_id uuid references app.company_offerings on delete cascade,
  kind text not null check (kind in ('picture','video')), about text not null check (length(about) between 3 and 300),
  path text, width int, height int, size_bytes int, small_bytes int,
  provider text check (provider in ('youtube','vimeo','mux')), video_id text,
  upload_id text unique, asset_id text, seconds int,  -- only for videos uploaded here, which Mux stores and plays
  -- An uploaded video is 'processing' until Mux has it ready to play. What staff refuse is deleted, files included, and the merchant is told why.
  status text not null default 'waiting' check (status in ('processing','waiting','shown')), reviewed_by uuid references app.users, reviewed_at timestamptz,
  plays int not null default 0, enquiries int not null default 0,  -- totals only. Nothing says who watched
  sort int not null default 0, created_by uuid not null references app.users, created_at timestamptz not null default now(),
  check (num_nonnulls(story_id, opportunity_id, offering_id) <= 1),
  check (case kind when 'picture' then num_nulls(path, width, height, size_bytes, small_bytes) = 0 and num_nonnulls(provider, video_id, upload_id) = 0 else path is null and provider is not null and (video_id is not null or status = 'processing') end),
  check ((provider is not distinct from 'mux') = (upload_id is not null)),
  check (status <> 'processing' or upload_id is not null),
  check (status <> 'shown' or reviewed_by is not null)
);
create index media_org on app.media (organisation_id);
create index media_story on app.media (story_id) where story_id is not null;
create index media_opportunity on app.media (opportunity_id) where opportunity_id is not null;
create index media_offering on app.media (offering_id) where offering_id is not null;
create index media_waiting on app.media (created_at) where status = 'waiting';

-- Whatever removes the record of a picture or an uploaded video, its files follow. The worker empties this list.
create table app.storage_trash (path text primary key, place text not null default 'pictures' check (place in ('pictures','mux')), added_at timestamptz not null default now());
create function app.trash_media() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if old.path is not null then insert into storage_trash (path) values (old.path || '.webp'), (old.path || '-small.webp') on conflict do nothing; end if;
  if old.upload_id is not null then insert into storage_trash (path, place) values (old.upload_id, 'mux') on conflict do nothing; end if;
  return old;
end $$;
create trigger trash after delete on app.media for each row execute function app.trash_media();

do $$ declare n text; begin foreach n in array array['stories','media','storage_trash'] loop execute format('alter table app.%I enable row level security', n); end loop; end $$;
create policy r on app.stories for select using (status = 'live' or app.can(organisation_id, 'company.edit') or app.staff_can('content.publish'));
create policy r on app.media for select using (app.can(organisation_id, 'company.edit') or app.can(organisation_id, 'opps.submit') or app.staff_can('content.publish'));
revoke insert, update, delete on app.stories, app.media from app_user;
revoke all on app.storage_trash from app_user;

alter table app.user_reports drop constraint user_reports_target_type_check;
alter table app.user_reports add constraint user_reports_target_type_check check (target_type in ('opportunity','company','article','rfq','message','user','event','group_post','assistant_answer','story','media'));
insert into app.feature_flags (key, enabled, description, area, before_on) values
  ('stories', true, 'Tutorials, news and updates written by merchants, checked by staff first', 'Knowledge', null),
  ('media', true, 'Pictures and videos on posts, products and merchant pages, checked by staff first', 'Companies', null);
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('member_media','Content','Confirm the rules for pictures, videos and articles from members','Ask a lawyer how to handle copyright complaints, pictures of people and children, and how fast to remove unlawful content.','Information Regulator','https://inforegulator.org.za/','ZA',true,46);
-- Uploading a video is only for paid plans. Free plans have no line here, so their number is 0. Staff change the numbers under Plans and prices.
insert into app.plan_entitlements (plan_code, key, value, label) values
  ('professional', 'video_uploads', 2, 'Uploaded videos'), ('business', 'video_uploads', 5, 'Uploaded videos'),
  ('corporate', 'video_uploads', 25, 'Uploaded videos'), ('institution', 'video_uploads', 25, 'Uploaded videos');

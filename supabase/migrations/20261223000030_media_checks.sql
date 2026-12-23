-- A free automatic check looks at every picture and video before our team does. It puts warnings on what needs care, and refuses links that do not play.
alter table app.media
  add column check_status text not null default 'due' check (check_status in ('due','clear','warned')),
  add column warnings text[] not null default '{}',        -- codes. app/checks.py explains each one
  add column checked_at timestamptz, add column check_tries int not null default 0, add column check_next timestamptz not null default now(),
  add column look bit(64);                                 -- a short number for how a picture looks, to find copies of it
-- 'broken': a video link that no longer plays for everyone. The merchant fixes it and asks for a new check, or removes it.
do $$ declare c text; begin
  select conname into strict c from pg_constraint where conrelid = 'app.media'::regclass and contype = 'c' and pg_get_constraintdef(oid) like '%processing%waiting%shown%' and pg_get_constraintdef(oid) not like '%reviewed_by%';
  execute format('alter table app.media drop constraint %I', c);
end $$;
alter table app.media add constraint media_status check (status in ('processing','waiting','shown','broken'));
create index media_checks_due on app.media (check_next) where status = 'waiting' and check_status = 'due';
create index media_same_video on app.media (video_id) where video_id is not null;

-- What our team refused, so the same picture or video is noticed when it comes back, from anybody. It holds no picture.
create table app.refused_media (
  id bigint generated always as identity primary key, organisation_id uuid references app.organisations on delete set null,
  look bit(64), provider text, video_id text, created_at timestamptz not null default now()
);
create index refused_media_org on app.refused_media (organisation_id, created_at);
alter table app.refused_media enable row level security;
revoke all on app.refused_media from app_user;

-- Push notifications to the phone app, through Expo's push service.
set search_path = app, extensions;

create table app.push_devices (
  id uuid primary key default gen_random_uuid(), user_id uuid not null references app.users on delete cascade,
  token text not null unique check (token ~ '^Expo(nent)?PushToken\[[A-Za-z0-9_-]{10,100}\]$'),
  session_id uuid not null, platform text not null check (platform in ('android','ios')), name text not null default '',
  time_zone text not null default 'Africa/Johannesburg', quiet boolean not null default true,
  created_at timestamptz not null default now(), last_seen_at timestamptz not null default now()
);
comment on table app.push_devices is 'Phones on which somebody switched notifications on. Signing out ends the session, and then nothing more is sent';
comment on column app.push_devices.quiet is 'Nothing between nine at night and seven in the morning on this phone, except security and account notices';
create index push_devices_user on app.push_devices (user_id);

create table app.push_outbox (
  id uuid primary key default gen_random_uuid(), device_id uuid not null references app.push_devices on delete cascade, user_id uuid not null references app.users on delete cascade,
  notification_id uuid references app.notifications on delete cascade, -- the notice in the app, when it is shown there
  category text not null, title text not null, path text not null,
  status text not null default 'queued' check (status in ('queued','sent','delivered','failed','limit_reached','stopped')), attempts int not null default 0,
  next_attempt_at timestamptz not null default now(), ticket_id text, last_error text, created_at timestamptz not null default now(), sent_at timestamptz
);
comment on column app.push_outbox.next_attempt_at is 'While queued: when to send. Once sent: when to ask whether it arrived';
comment on column app.push_outbox.status is 'delivered = Apple or Google took it. No service can say that a person saw it';
create index push_due on app.push_outbox (next_attempt_at) where status = 'queued';
create index push_receipts on app.push_outbox (next_attempt_at) where status = 'sent';
create index push_device on app.push_outbox (device_id, sent_at);
create index push_person on app.push_outbox (user_id);
create index push_notice on app.push_outbox (notification_id);

alter table app.notification_preferences add column push boolean not null default true;
insert into app.system_settings (key, value) values ('push_rules', '{"daily_per_phone": 20}') on conflict do nothing;
insert into app.feature_flags (key, enabled, description, area, before_on) values
  ('push', false, 'Notifications on the phone for people who switch them on in the app', 'Alerts', 'An Expo account with a token on the server, the Google and Apple keys in Expo, and a test on a real Android phone and a real iPhone');

alter table app.push_devices enable row level security;
alter table app.push_outbox enable row level security;
create policy r on app.push_devices for select using (user_id = app.uid());
create policy r on app.push_outbox for select using (user_id = app.uid());
revoke insert, update, delete on app.push_devices, app.push_outbox from app_user;

-- ---------- What we tell people ----------
update app.articles set body = replace(replace(body,
  '| WhatsApp number, only if you link it | To send alerts you chose | Your consent |',
  E'| WhatsApp number, only if you link it | To send alerts you chose | Your consent |\n| A code for your phone, its model and time zone, only if you switch on phone notifications | To send notifications to that phone, and not at night | Your consent |'),
  'Meta (WhatsApp, only if you link it)', 'Meta (WhatsApp, only if you link it), Expo, Google and Apple (phone notifications, only if you switch them on)')
  where kind = 'legal' and slug = 'privacy' and version = 'draft-1';
insert into app.articles (kind, slug, title, summary, body, status, version, sort, published_at) values ('help', 'phone-notifications', 'Notifications on your phone', 'How to start and stop.',
E'In the phone app, open **Account, What we may tell you about** and press **Turn on**. Your phone then asks if Afrivexis may send notifications. Choose what you want to hear about on the same page.\n\nNothing comes between 9 at night and 7 in the morning, except messages about your account and security. You can change that for each phone.\n\nA notification can show on a locked screen, so we keep it to one line. You read the rest in the app. To hide that line too, change how notifications show in the settings of your phone.\n\nSigning out stops them on that phone. We never ask for money, a password or a code in a notification.', 'published', '1', 10, now());

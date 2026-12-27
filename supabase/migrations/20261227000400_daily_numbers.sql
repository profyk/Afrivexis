-- How many people used Afrivexis each day. Counts only: nobody can be found in this table.
create table app.daily_numbers (
  day date not null, key text not null check (key in ('active','merchants','app','web','android','ios')), country_code text not null default '', n bigint not null check (n >= 0),
  primary key (key, day, country_code)
);
alter table app.daily_numbers enable row level security;
comment on table app.daily_numbers is 'Counts of members who used Afrivexis on a day, by country and kind of device. Written by the job "counts". The empty country is for people who gave none';
create index if not exists users_last_seen on app.users (last_seen_at) where account_kind = 'customer';
create index if not exists audit_by_action on app.audit_logs (action, created_at);

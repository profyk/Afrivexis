-- Starting prices in rand, chosen 2026-12-22. They are untested, so every paid plan stays marked as a guide.
alter table app.subscription_plans alter column currency set default 'ZAR', add column price_from boolean not null default false;
update app.subscription_plans set currency = 'ZAR';
update app.subscription_plans set price_minor = 9900, description = 'For a one-person business: instant alerts and the tender readiness check.' where code = 'professional';
update app.subscription_plans set price_minor = 39900, description = 'For a small team: matching, more quotation requests and more places.' where code = 'business';
update app.subscription_plans set price_minor = 250000, price_from = true, description = 'For a large company: buying tools, reports and a bigger team.' where code = 'corporate';
update app.subscription_plans set description = 'For banks, investors and agencies: campaigns, research and programmes. By quotation.' where code = 'institution';
update app.subscription_plans set description = 'For everyone: finding opportunities, learning and a basic profile.' where code = 'explorer';

insert into app.plan_entitlements (plan_code, key, value, label)
select p, k, 1, l from (values
  ('instant_alerts', 'Instant alerts', array['professional','business','corporate','institution']),
  ('readiness', 'Tender readiness check', array['professional','business','corporate','institution']),
  ('matching', 'Matches for your company', array['business','corporate','institution'])) x(k, l, plans), unnest(plans) p;

-- vat: undecided, included, excluded or not_registered. Nothing can be sold while it is undecided.
insert into app.system_settings (key, value) values ('pricing', '{"yearly_months_free": 2, "founding_limit": 500, "vat": "undecided"}');

alter table app.subscriptions
  add column billing_interval text not null default 'month' check (billing_interval in ('month','year')),
  add column founding_number int unique check (founding_number > 0),
  add column locked_price_minor int check (locked_price_minor >= 0),
  add column locked_currency char(3);
-- The first paying members keep their price. The lock stops two payments taking the same place.
create function app.founding_price() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
declare used int; most int; p subscription_plans;
begin
  if new.origin <> 'payment' then return new; end if;
  select * into p from subscription_plans where code = new.plan_code;
  if coalesce(p.price_minor, 0) = 0 then return new; end if;
  perform pg_advisory_xact_lock(hashtext('founding_price'));
  select coalesce(max(founding_number), 0) into used from subscriptions;
  select (value ->> 'founding_limit')::int into most from system_settings where key = 'pricing';
  if used < coalesce(most, 0) then
    new.founding_number := used + 1; new.locked_price_minor := p.price_minor; new.locked_currency := p.currency;
  end if;
  return new;
end $$;
create trigger founding_price before insert on app.subscriptions for each row execute function app.founding_price();

-- Instant alerts are a paid extra once plans are on sale. A lapsed plan falls back to one alert a day.
create function app.instant_alerts(u uuid, o uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select not coalesce((select enabled from feature_flags where key = 'billing'), false) or exists (
    select 1 from subscriptions s join plan_entitlements e on e.plan_code = s.plan_code and e.key = 'instant_alerts' and e.value > 0
    where s.status = 'active' and (s.ends_at is null or s.ends_at > now()) and (s.user_id = u or s.organisation_id = o)) $$;

-- One-off services. A price stays empty until it is decided, and an unpriced service is never shown to the public.
create table app.service_fees (
  code text primary key, name text not null, description text not null, price_minor int check (price_minor >= 0), currency char(3) not null default 'ZAR',
  is_public boolean not null default false, updated_at timestamptz not null default now(), check (not is_public or price_minor is not null)
);
alter table app.service_fees enable row level security;
create policy read_fees on app.service_fees for select using (is_public or app.staff_can('plans.manage'));
create policy staff_fees on app.service_fees for all using (app.staff_can('plans.manage')) with check (app.staff_can('plans.manage'));
grant select on app.service_fees to app_user;
grant update (name, description, price_minor, currency, is_public, updated_at) on app.service_fees to app_user;
insert into app.service_fees (code, name, description) values
  ('deep_due_diligence', 'Deeper due diligence', 'A longer check of a business or an investor. The fee pays for the work, never for the result. The basic check stays free.');

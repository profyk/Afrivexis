-- Paying Afrivexis online for plans and invoices. Card numbers are typed at the payment provider and never reach us.
-- Money that merchants' clients owe them is not part of this: Afrivexis never holds it.

-- ---------- Saved cards ----------
-- `token` lets the provider charge the card again, and only together with our secret key. Nobody reads this table except the server itself.
create table app.payment_cards (
  id uuid primary key default gen_random_uuid(), user_id uuid references app.users on delete cascade, organisation_id uuid references app.organisations on delete cascade,
  token text not null, email text not null, signature text, brand text, last4 text check (last4 ~ '^\d{4}$'), exp_month int check (exp_month between 1 and 12), exp_year int check (exp_year between 2000 and 2100), bank text,
  added_by uuid references app.users, created_at timestamptz not null default now(), removed_at timestamptz,
  check ((user_id is null) <> (organisation_id is null))
);
comment on column app.payment_cards.removed_at is 'The worker tells the provider to forget the card, then deletes this row';
create unique index one_card_user on app.payment_cards (user_id) where removed_at is null and user_id is not null;
create unique index one_card_org on app.payment_cards (organisation_id) where removed_at is null and organisation_id is not null;

alter table app.subscriptions
  add column auto_renew boolean not null default false, add column card_id uuid references app.payment_cards on delete set null,
  add column cancelled_at timestamptz, add column renewal_notice_for date;
comment on column app.subscriptions.renewal_notice_for is 'The renewal day the member was already told about';

-- ---------- Payments ----------
create table app.payments (
  id uuid primary key default gen_random_uuid(), reference text not null unique, test boolean not null,
  purpose text not null check (purpose in ('invoice','plan')), origin text not null default 'member' check (origin in ('member','renewal')),
  user_id uuid references app.users, organisation_id uuid references app.organisations, started_by uuid references app.users,
  invoice_id uuid references app.invoices on delete set null, subscription_id uuid references app.subscriptions on delete set null,
  plan_code text references app.subscription_plans, billing_interval text check (billing_interval in ('month','year')), price_minor int, line jsonb, period_start date, period_end date,
  keep_card boolean not null default false, amount_minor bigint not null check (amount_minor > 0), currency char(3) not null default 'ZAR', checkout_url text,
  status text not null default 'started' check (status in ('started','paid','failed','abandoned')), failure text,
  received_minor bigint, fee_minor bigint, channel text, provider_id text, paid_at timestamptz,
  settled boolean not null default false,                                     -- the plan was given, or the invoice marked as paid
  problem text,                                                               -- why a person must look at it
  dispute text check (dispute in ('open','won','lost')), dispute_due timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check ((user_id is null) <> (organisation_id is null)), check (status <> 'paid' or (paid_at is not null and received_minor is not null)),
  check (purpose = 'invoice' or (plan_code is not null and billing_interval is not null and price_minor is not null and line is not null)), check (settled <= (status = 'paid'))
);
create index payments_user on app.payments (user_id, created_at desc);
create index payments_org on app.payments (organisation_id, created_at desc);
create index payments_invoice on app.payments (invoice_id);
create index payments_subscription on app.payments (subscription_id);
create index payments_open on app.payments (created_at) where status = 'started';
create index payments_look on app.payments (created_at) where problem is not null or dispute = 'open';
create index payments_day on app.payments (created_at desc);
create trigger touch before update on app.payments for each row execute function app.touch();

-- Money that arrived stays on record. What we asked for never changes afterwards.
create function app.guard_payment() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if tg_op = 'DELETE' then
    if old.status = 'paid' then raise exception 'A payment that arrived is never deleted' using errcode = 'check_violation'; end if;
    return old;
  end if;
  if (new.reference, new.amount_minor, new.currency, new.test, new.purpose) is distinct from (old.reference, old.amount_minor, old.currency, old.test, old.purpose)
     or (new.user_id, new.organisation_id) is distinct from (old.user_id, old.organisation_id)
     or (old.status = 'paid' and (new.status, new.received_minor, new.paid_at) is distinct from (old.status, old.received_minor, old.paid_at)) then
    raise exception 'A payment never changes' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger guard_payment before update or delete on app.payments for each row execute function app.guard_payment();

-- ---------- Money back ----------
create table app.refunds (
  id uuid primary key default gen_random_uuid(), payment_id uuid not null references app.payments, credit_note_id uuid references app.invoices, reference text not null unique,
  amount_minor bigint not null check (amount_minor > 0), reason text not null, kind text not null default 'staff' check (kind in ('staff','cooling_off','outside')),
  status text not null default 'queued' check (status in ('queued','pending','needs_attention','processed','failed')), failure text, asked_by uuid references app.users,
  checked_at timestamptz, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index refunds_payment on app.refunds (payment_id);
create index refunds_note on app.refunds (credit_note_id);
create index refunds_open on app.refunds (created_at) where status <> 'processed';
create trigger touch before update on app.refunds for each row execute function app.touch();
-- Two people, or one person twice, can never give back more than arrived.
create function app.guard_refund() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
declare most bigint; used bigint;
begin
  select received_minor into most from payments where id = new.payment_id and status = 'paid' for update;
  select coalesce(sum(amount_minor), 0) into used from refunds where payment_id = new.payment_id and status <> 'failed' and id <> new.id;
  if most is null or (new.status <> 'failed' and used + new.amount_minor > most) then raise exception 'More than was paid' using errcode = 'check_violation'; end if;
  return new;
end $$;
create trigger guard_refund before insert or update on app.refunds for each row execute function app.guard_refund();

alter table app.invoices drop constraint invoices_paid_how_check, add constraint invoices_paid_how_check check (paid_how in ('bank_transfer','card','online','other'));

-- ---------- Row-level security ----------
do $$ declare n text; begin
  foreach n in array array['payment_cards','payments','refunds'] loop execute format('alter table app.%I enable row level security', n); execute format('revoke all on app.%I from app_user', n); end loop;
end $$;
grant select on app.payments, app.refunds to app_user;
create policy r on app.payments for select using (app.staff_can('finance.read') or user_id = app.uid() or (organisation_id is not null and app.can(organisation_id, 'billing.read')));
create policy r on app.refunds for select using (exists (select 1 from app.payments p where p.id = payment_id));
revoke execute on function app.guard_payment(), app.guard_refund() from public;

-- ---------- Email ----------
insert into app.email_templates (key, name, sent_when, subject, body, button, words) values
  ('payment_failed','Card payment failed','A renewal could not be taken from the saved card','We could not take the payment for {number}',E'Hello {name},\n\nWe tried to take {total} for invoice {number} from your card, and the bank said no. This is often a limit, an expired card or not enough money.\n\nWe will try again within a few days. You can also open the invoice and pay with another card or from your bank. Your plan keeps working until {until}.\n\nWe never ask for your card number, PIN or code by email, phone or WhatsApp.','Open the invoice','{name,number,total,until}'),
  ('payment_reminder','Payment reminder','An invoice for a plan is past its date','Invoice {number} is not paid yet',E'Hello {name},\n\nInvoice {number} of {total} was to be paid by {due}, and we have not received it.\n\nPay by {until} to keep your plan. After that it ends by itself, you owe nothing, and your account goes on with the free plan. If you have paid already, thank you. A bank transfer can take a few days.','Open the invoice','{name,number,total,due,until}'),
  ('plan_renews','Yearly plan renews soon','Two weeks before a yearly plan is paid again','Your {plan} plan renews on {date}',E'Hello {name},\n\nYour {plan} plan renews for one year on {date}. We will take {total} from your card ending in {card}.\n\nIf you want to stop, or use another card, do it before that day on your plan page. Nothing else is needed to go on.','See your plan','{name,plan,date,total,card}'),
  ('plan_ended','Plan ended','A plan ended because it was not paid','Your {plan} plan has ended',E'Hello {name},\n\nWe did not receive the payment for your {plan} plan, so it ended today. You owe nothing for it.\n\nYour account and everything in it stay, on the free plan. You can choose a plan again whenever you like.','See the plans','{name,plan}'),
  ('refund_sent','Money on its way back','A refund was sent to the bank','We sent {total} back to you',E'Hello {name},\n\nWe sent {total} back the way you paid. The bank can take up to 10 working days to show it.\n\nReason: {reason}','See your plan and invoices','{name,total,reason}');

update app.feature_flags set before_on = 'The payment provider, company details and VAT are set up, and one test payment and refund went well' where key = 'billing';
insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('pay_cooling_off','Money','Let people take back an online purchase within seven days','Section 44 of the Electronic Communications and Transactions Act lets a consumer cancel a service within seven days of agreeing to it, with a full refund within 30 days. The plan page does this for every new plan. Ask the lawyer which exceptions apply.','Electronic Communications and Transactions Act 25 of 2002, section 44','https://www.gov.za/documents/electronic-communications-and-transactions-act','ZA',true,54),
  ('pay_information','Money','Show who we are, the full price and the refund rules before someone pays','Section 43 asks for the legal name, registration number, address, full price with tax, how to pay, how to cancel, and a chance to check the order before it is final. Section 6 of our terms still says nothing is on sale: change it with the lawyer.','Electronic Communications and Transactions Act 25 of 2002, section 43','https://www.gov.za/documents/electronic-communications-and-transactions-act','ZA',true,55),
  ('pay_cards','Money','Keep card numbers out of our systems','People type their card at the payment provider. We keep only the brand, the last four digits, the end date and a code that is useless without our key. Ask the provider which yearly card-security form (PCI DSS) we must fill in.','PCI Security Standards Council','https://www.pcisecuritystandards.org/','ZA',true,56),
  ('pay_operator','Privacy','Name the payment provider in the privacy notice','We send the payer’s email address and the amount. The provider sees the card or bank details. Sign its data agreement and add it to the notice.','Information Regulator, POPIA sections 20 and 21','https://inforegulator.org.za/','ZA',true,57)
on conflict (code) do nothing;

-- Invoices for paid plans and paid services: numbered without gaps, frozen once sent, corrected only by a credit note.

insert into app.permissions (code, scope, description, regional, owner_only, area) values
  ('invoices.manage','staff','Make, send and credit invoices, and record payments', false, false, 'money'),
  ('billing.details','staff','Set the company, VAT and bank details that stand on every invoice', false, true, 'money')
on conflict (code) do nothing;
insert into app.role_permissions (role_code, permission_code) values ('finance_manager', 'invoices.manage'), ('chief_executive', 'invoices.manage') on conflict do nothing;

-- ---------- Who sends the invoice ----------
-- One row. It starts empty, because there is no registered company yet. Nothing can be sent until the owner fills it in.
create table app.billing_details (
  id boolean primary key default true check (id),
  legal_name text, registration_number text, address text, email text, phone text, vat_number text check (vat_number ~ '^4\d{9}$'),
  vat_rate numeric(5,2) not null default 15 check (vat_rate > 0 and vat_rate < 100),
  bank_name text, bank_account_name text, bank_account_number text, bank_branch_code text, bank_swift text,
  payment_days int not null default 7 check (payment_days between 0 and 90), note text check (length(note) <= 500),
  updated_by uuid references app.users, updated_at timestamptz not null default now()
);
insert into app.billing_details default values;
comment on column app.billing_details.vat_number is 'A South African VAT number has ten digits and starts with 4';

-- ---------- Who receives it ----------
create table app.billing_profiles (
  id uuid primary key default gen_random_uuid(), user_id uuid unique references app.users on delete cascade, organisation_id uuid unique references app.organisations on delete cascade,
  name text not null, address text not null, vat_number text, email text, reference text, updated_by uuid references app.users, updated_at timestamptz not null default now(),
  check ((user_id is null) <> (organisation_id is null))
);

create table app.invoice_counters (kind text not null, year int not null, last int not null, primary key (kind, year));
-- The row stays locked until the invoice is saved, so a number is never used twice and never skipped.
create function app.next_invoice_number(k text, y int) returns text language plpgsql security definer set search_path = app, pg_temp as $$
declare n int;
begin
  insert into invoice_counters values (k, y, 1) on conflict (kind, year) do update set last = invoice_counters.last + 1 returning last into n;
  return (case k when 'credit_note' then 'AFX-CN-' else 'AFX-' end) || y || '-' || lpad(n::text, greatest(5, length(n::text)), '0');
end $$;

create table app.invoices (
  id uuid primary key default gen_random_uuid(), kind text not null default 'invoice' check (kind in ('invoice','credit_note')), number text unique,
  status text not null default 'draft' check (status in ('draft','issued','paid','credited')),
  user_id uuid references app.users, organisation_id uuid references app.organisations, subscription_id uuid references app.subscriptions on delete set null,
  credits uuid references app.invoices, reason text,                         -- a credit note names the invoice it corrects, and why
  source text not null default 'staff' check (source in ('staff','automatic')), hold text, -- why an automatic invoice waits for a person
  issued_on date, due_on date, period_start date, period_end date,
  currency char(3) not null, lines jsonb not null check (jsonb_typeof(lines) = 'array' and jsonb_array_length(lines) between 1 and 30),
  -- standard: the pricing rule for VAT applies. zero: zero-rated, with the reason. The accountant decides which.
  vat_mode text not null default 'standard' check (vat_mode in ('standard','zero')), vat_reason text, vat_rule text check (vat_rule in ('included','excluded','not_registered')), vat_rate numeric(5,2),
  net_minor bigint not null default 0, vat_minor bigint not null default 0, total_minor bigint not null default 0 check (total_minor >= 0), credited_minor bigint not null default 0 check (credited_minor between 0 and total_minor),
  seller jsonb, buyer jsonb,                                                 -- copied when sent, so later changes never alter an old invoice
  paid_on date, paid_how text check (paid_how in ('bank_transfer','card','other')), paid_reference text, paid_by uuid references app.users,
  sent_at timestamptz, sent_count int not null default 0, created_by uuid references app.users, issued_by uuid references app.users,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  check ((user_id is null) <> (organisation_id is null)),
  check (vat_mode = 'standard' or vat_reason is not null),
  check ((kind = 'credit_note') = (credits is not null)), check (kind = 'invoice' or (status = 'issued' and reason is not null)),
  check (status = 'draft' or (number is not null and issued_on is not null and seller is not null and buyer is not null and vat_rule is not null)),
  check ((status = 'draft') <= (number is null)), check (status <> 'paid' or paid_on is not null)
);
create unique index one_automatic_invoice on app.invoices (subscription_id, period_start) where source = 'automatic';
create index invoices_org on app.invoices (organisation_id, issued_on desc);
create index invoices_user on app.invoices (user_id, issued_on desc);
create index invoices_state on app.invoices (status, due_on);
create index invoices_credits on app.invoices (credits);

-- A sent invoice is a tax record. Only its payment, its credit and when it was emailed can change.
create function app.guard_invoice() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
declare free text[] := array['status','credited_minor','paid_on','paid_how','paid_reference','paid_by','sent_at','sent_count','updated_at','subscription_id'];
begin
  if tg_op = 'DELETE' then
    if old.status <> 'draft' then raise exception 'A sent invoice is never deleted' using errcode = 'check_violation'; end if;
    return old;
  end if;
  if old.status <> 'draft' and (new.status = 'draft' or old.status = 'credited' and new.status <> 'credited' or (to_jsonb(new) - free) <> (to_jsonb(old) - free)) then
    raise exception 'A sent invoice never changes. Use a credit note' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger guard_invoice before update or delete on app.invoices for each row execute function app.guard_invoice();
create trigger touch before update on app.invoices for each row execute function app.touch();
create trigger touch before update on app.billing_profiles for each row execute function app.touch();

-- ---------- Email ----------
alter table app.email_outbox add column invoice_id uuid references app.invoices on delete cascade, drop constraint email_outbox_stream_check, add constraint email_outbox_stream_check check (stream in ('notice','support','security','billing'));
comment on column app.email_outbox.invoice_id is 'The PDF of this invoice goes with the email';
insert into app.email_templates (key, name, sent_when, subject, body, button, words) values
  ('invoice_issued','Invoice','An invoice is sent','Your Afrivexis invoice {number}',E'Hello {name},\n\nHere is your invoice {number} for {what}. The amount is {total}, to be paid by {due}.\n\nThe invoice is attached. Use {number} as the payment reference.\n\nStay safe: if an email ever says our bank details have changed, do not pay. Sign in and compare them with the invoice in your account first.','See the invoice','{name,number,what,total,due}'),
  ('invoice_paid','Payment received','Staff record that an invoice is paid','Thank you, we received your payment for {number}',E'Hello {name},\n\nWe received {total} for invoice {number} on {date}. Thank you.\n\nThe invoice, now marked as paid, is attached.','See the invoice','{name,number,total,date}'),
  ('credit_note','Credit note','An invoice is corrected or cancelled','Credit note {number} for invoice {invoice}',E'Hello {name},\n\nWe made credit note {number} of {total} for invoice {invoice}.\n\nReason: {reason}\n\nThe credit note is attached. Keep it with the invoice.','See the credit note','{name,number,invoice,total,reason}');

insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('invoice_company','Money','Put the company name and registration number on every invoice','The owner fills in the company details on the invoices page. Nothing can be sent before that. Section 32 of the Companies Act names invoices and receipts.','Companies and Intellectual Property Commission, Companies Act section 32','https://www.cipc.co.za/','ZA',true,50),
  ('invoice_vat','Money','Decide with an accountant about VAT','Registration is compulsory above R2.3 million of taxable supplies a year, from 1 April 2026, and possible from R120,000. Only a registered business may charge VAT. A tax invoice is due within 21 days of the supply, and above R5,000 it also needs the buyer’s name, address and VAT number. Ask how to treat members outside South Africa.','South African Revenue Service','https://www.sars.gov.za/businesses-and-employers/government/tax-invoices/','ZA',true,51),
  ('invoice_records','Money','Keep invoices and credit notes','Tax records are normally kept for five years, and the Companies Act asks for seven years for company records. We never delete a sent invoice, also when an account closes. Confirm the period with the accountant.','South African Revenue Service','https://www.sars.gov.za/','ZA',false,52),
  ('einvoicing','Money','Watch the plan for electronic invoices','SARS published a consultation paper in August 2026. Nothing is compulsory yet, and a phased start from 2030 is proposed.','South African Revenue Service','https://www.sars.gov.za/vat-modernisation-consultation-paper-august-2026/','ZA',false,53)
on conflict (code) do nothing;

-- ---------- Row-level security ----------
do $$ declare n text; begin
  foreach n in array array['billing_details','billing_profiles','invoice_counters','invoices'] loop execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop;
end $$;
-- Bank details reach a member only as part of their own invoice.
create policy r on app.billing_details for select using (app.staff_can('finance.read') or app.staff_can('billing.details'));
create policy r on app.billing_profiles for select using (user_id = app.uid() or (organisation_id is not null and app.can(organisation_id, 'billing.read')) or app.staff_can('finance.read'));
create policy r on app.invoices for select using (app.staff_can('finance.read') or (status <> 'draft' and (user_id = app.uid() or (organisation_id is not null and app.can(organisation_id, 'billing.read')))));
revoke execute on function app.next_invoice_number(text, int), app.guard_invoice() from public;

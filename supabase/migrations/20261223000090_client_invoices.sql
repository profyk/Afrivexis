-- Invoices that merchants send to their own clients. The merchant is the seller and is paid directly. Afrivexis never holds the money.

insert into app.feature_flags (key, enabled, description, area) values ('client_invoices', true, 'Merchants can invoice their own clients', 'Companies');
insert into app.permissions (code, scope, description, read_only, international) values
  ('sales.read', 'organisation', 'See invoices to clients and invoices from suppliers', true, true),
  ('sales.manage', 'organisation', 'Make and send invoices to clients, and record payments', false, true),
  ('sales.details', 'organisation', 'Change the business, VAT and bank details on invoices to clients', false, true);
insert into app.role_permissions (role_code, permission_code)
  select r, 'sales.read' from unnest(array['owner','admin','sales','finance']) r
  union all select r, 'sales.manage' from unnest(array['owner','admin','sales','finance']) r
  union all select r, 'sales.details' from unnest(array['owner','finance']) r;

-- ---------- The merchant's own details ----------
create table app.sales_details (
  organisation_id uuid primary key references app.organisations on delete cascade,
  legal_name text not null, registration_number text, address text not null, email text, phone text,
  vat_registered boolean not null, vat_number text, vat_rate numeric(5,2) not null default 15 check (vat_rate > 0 and vat_rate < 100), prices_include_vat boolean not null default false,
  currency char(3) not null default 'ZAR',
  bank_name text, bank_account_name text, bank_account_number text, bank_branch_code text, bank_swift text, other_payment text,   -- for example cash on delivery
  payment_days int not null default 30 check (payment_days between 0 and 120), note text, prefix text not null default 'INV' check (prefix ~ '^[A-Z0-9]{1,8}$'),
  updated_by uuid references app.users, updated_at timestamptz not null default now(),
  check (not vat_registered or vat_number is not null),
  check (other_payment is not null or (bank_name is not null and bank_account_name is not null and bank_account_number is not null))
);
create table app.sales_clients (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  name text not null, email text, address text, vat_number text, registration_number text, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index sales_clients_org on app.sales_clients (organisation_id, lower(name));

-- One row of numbers per merchant. It stays locked until the invoice is saved, so no number is used twice or skipped.
create table app.sales_counters (organisation_id uuid not null references app.organisations on delete cascade, kind text not null check (kind in ('invoice','credit_note')), last int not null, primary key (organisation_id, kind));
create function app.next_sales_number(org uuid, k text, prefix text) returns text language plpgsql security definer set search_path = app, pg_temp as $$
declare n int;
begin
  insert into sales_counters values (org, k, 1) on conflict (organisation_id, kind) do update set last = sales_counters.last + 1 returning last into n;
  return prefix || (case k when 'credit_note' then '-CN-' else '-' end) || lpad(n::text, greatest(5, length(n::text)), '0');
end $$;

create table app.sales_invoices (
  id uuid primary key default gen_random_uuid(), organisation_id uuid not null references app.organisations on delete cascade,
  kind text not null default 'invoice' check (kind in ('invoice','credit_note')), number text, status text not null default 'draft' check (status in ('draft','issued','paid','credited')),
  client_id uuid references app.sales_clients on delete set null,
  project_id uuid references app.projects on delete set null,
  client_org uuid references app.organisations,                              -- a client on Afrivexis, known from a job both sides agreed. It can open the invoice in its own account
  credits uuid references app.sales_invoices on delete cascade, reason text,
  issued_on date, due_on date, currency char(3) not null, reference text, note text,
  lines jsonb not null check (jsonb_typeof(lines) = 'array' and jsonb_array_length(lines) between 1 and 60),
  vat_registered boolean, prices_include_vat boolean, vat_rate numeric(5,2),
  net_minor bigint not null default 0, vat_minor bigint not null default 0, total_minor bigint not null default 0 check (total_minor >= 0),
  credited_minor bigint not null default 0 check (credited_minor between 0 and total_minor), paid_minor bigint not null default 0 check (paid_minor between 0 and total_minor),
  seller jsonb, buyer jsonb,                                                 -- copied when sent
  sent_at timestamptz, sent_count int not null default 0, reminded_at timestamptz,
  created_by uuid references app.users, issued_by uuid references app.users, created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique (organisation_id, number),
  check ((kind = 'credit_note') = (credits is not null)), check (kind = 'invoice' or (status = 'issued' and reason is not null)),
  check ((status = 'draft') = (number is null)), check (status <> 'draft' or client_id is not null), check (client_org is distinct from organisation_id),
  check (status = 'draft' or (issued_on is not null and seller is not null and buyer is not null and vat_registered is not null))
);
create index sales_invoices_org on app.sales_invoices (organisation_id, status, issued_on desc);
create index sales_invoices_received on app.sales_invoices (client_org, issued_on desc) where client_org is not null;
create index sales_invoices_credits on app.sales_invoices (credits) where credits is not null;
create index sales_invoices_project on app.sales_invoices (project_id) where project_id is not null;
create index sales_invoices_client on app.sales_invoices (client_id);

create table app.sales_payments (
  id uuid primary key default gen_random_uuid(), invoice_id uuid not null references app.sales_invoices on delete cascade, organisation_id uuid not null references app.organisations on delete cascade,
  paid_on date not null, amount_minor bigint not null check (amount_minor > 0), how text not null check (how in ('bank_transfer','cash','card','other')), reference text, created_by uuid references app.users, created_at timestamptz not null default now()
);
create index sales_payments_invoice on app.sales_payments (invoice_id);

-- Once sent, only payments, credits and sending change. It is deleted only when the merchant's organisation closes.
create function app.guard_sales_invoice() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
declare free text[] := array['status','credited_minor','paid_minor','sent_at','sent_count','reminded_at','updated_at','client_id','project_id'];
begin
  if tg_op = 'DELETE' then
    if old.status <> 'draft' and coalesce(current_setting('app.closing_org', true), '') <> old.organisation_id::text then raise exception 'A sent invoice is never deleted' using errcode = 'check_violation'; end if;
    return old;
  end if;
  if old.status <> 'draft' and (new.status = 'draft' or old.status = 'credited' and new.status <> 'credited' or (to_jsonb(new) - free) <> (to_jsonb(old) - free)) then
    raise exception 'A sent invoice never changes. Use a credit note' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger guard_sales_invoice before update or delete on app.sales_invoices for each row execute function app.guard_sales_invoice();
do $$ declare n text; begin foreach n in array array['sales_details','sales_clients','sales_invoices'] loop execute format('create trigger touch before update on app.%I for each row execute function app.touch()', n); end loop; end $$;

-- ---------- Email, in the merchant's name and through our address ----------
alter table app.email_outbox add column sales_invoice_id uuid references app.sales_invoices on delete cascade, add column from_name text, add column reply_to text,
  drop constraint email_outbox_stream_check, add constraint email_outbox_stream_check check (stream in ('notice','support','security','billing','client'));
comment on column app.email_outbox.from_name is 'The merchant who sends this to a client. The email says that it is not from us';
insert into app.email_templates (key, name, sent_when, subject, body, button, words) values
  ('client_invoice','Merchant: invoice to a client','A merchant sends an invoice to a client','Invoice {number} from {seller}',E'Hello {name},\n\n{seller} sent you invoice {number} for {total}, to be paid by {due}.\n\nThe invoice is attached and says how to pay. You pay {seller} directly. To answer them, reply to this email.\n\nStay safe: if someone writes that the bank details have changed, call {seller} on a number you already know before you pay.',null,'{name,number,seller,total,due}'),
  ('client_reminder','Merchant: payment reminder','A merchant reminds a client','Reminder: invoice {number} from {seller}',E'Hello {name},\n\nThis is a friendly reminder from {seller}. {total} is still open on invoice {number}, which was to be paid by {due}.\n\nThe invoice is attached. If you have already paid, please reply and tell them.',null,'{name,number,seller,total,due}'),
  ('client_paid','Merchant: thank you for the payment','A merchant thanks a client for the full payment','{seller} received your payment for {number}',E'Hello {name},\n\n{seller} recorded invoice {number} as paid. Thank you.\n\nThe invoice, now marked as paid, is attached.',null,'{name,number,seller}'),
  ('client_credit_note','Merchant: credit note to a client','A merchant corrects or cancels an invoice','Credit note {number} from {seller}',E'Hello {name},\n\n{seller} made credit note {number} of {total} for invoice {invoice}.\n\nReason: {reason}\n\nThe credit note is attached. Keep it with the invoice.',null,'{name,number,seller,total,invoice,reason}');

alter table app.user_reports drop constraint user_reports_target_type_check;
alter table app.user_reports add constraint user_reports_target_type_check check (target_type in ('opportunity','company','article','rfq','message','user','event','group_post','assistant_answer','story','media','showcase','client_invoice'));

-- ---------- Row-level security: the merchant, the client it was sent to, and our staff only while an Owner allows it ----------
do $$ declare n text; begin
  foreach n in array array['sales_details','sales_clients','sales_counters','sales_invoices','sales_payments'] loop execute format('alter table app.%I enable row level security', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop;
end $$;
create policy r on app.sales_details for select using (app.can(organisation_id, 'sales.read'));
create policy r on app.sales_clients for select using (app.can(organisation_id, 'sales.read'));
create policy r on app.sales_payments for select using (app.can(organisation_id, 'sales.read'));
create policy r on app.sales_invoices for select using (app.can(organisation_id, 'sales.read') or (status <> 'draft' and client_org is not null and app.can(client_org, 'sales.read')) or app.support_open(organisation_id));
revoke execute on function app.next_sales_number(uuid, text, text), app.guard_sales_invoice() from public;

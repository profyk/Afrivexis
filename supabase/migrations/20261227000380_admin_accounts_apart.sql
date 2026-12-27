-- An admin account is only for running Afrivexis. It never belongs to a business, whichever way somebody tries it.
-- Each side locks the person's row first, so joining a business and joining our team can't both succeed at the same moment.
create function app.admin_stays_apart() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin
  if tg_table_name = 'organisation_members' then
    if (select account_kind from users where id = new.user_id for share) = 'staff' then raise exception 'admin_account_only' using errcode = 'P0001'; end if;
  elsif exists (select 1 from organisation_members where user_id = new.id and status = 'active') then raise exception 'admin_account_only' using errcode = 'P0001'; end if;
  return new;
end $$;
revoke execute on function app.admin_stays_apart() from public;
create trigger admin_stays_apart before insert or update of user_id, status on app.organisation_members for each row when (new.status = 'active') execute function app.admin_stays_apart();
create trigger admin_stays_apart before update of account_kind on app.users for each row when (new.account_kind = 'staff' and old.account_kind <> 'staff') execute function app.admin_stays_apart();

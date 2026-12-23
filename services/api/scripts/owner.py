"""The owner of Afrivexis: the one Super Admin. Only someone with the server's database address can run this, and every step is in the audit log.

    uv run python -m scripts.owner set you@example.com                    the first owner, once
    uv run python -m scripts.owner recover you@example.com                lost the phone and the recovery codes: removes two-step sign-in
    uv run python -m scripts.owner transfer you@example.com new@example.com   hands ownership to another member of staff

Before `set`, sign up on the website, confirm the email address and turn on two-step sign-in. Everybody else is invited from the admin panel.
"""
import asyncio
import sys
from typing import Any

from app.db import Db, close_pool, open_pool, transaction
from app.notify import security_mail

LOCK = "select pg_advisory_xact_lock(hashtext('afrivexis_owner'))"


async def _person(db: Db, email: str) -> dict[str, Any]:
    u = await db.one("select id, status, account_kind, (select count(*) from auth.mfa_factors f where f.user_id = users.id and f.status = 'verified') as factors from users where lower(email) = lower(%(e)s)", e=email.strip())
    if not u or u["status"] != "active":
        raise SystemExit(f"{email} has no active account yet. Sign up on the website first.")
    return u


async def _note(db: Db, action: str, uid: Any, text: str) -> None:
    await db.insert("audit_logs", actor_kind="system", action=action, target_type="user", target_id=str(uid), reason=text, result="ok")


async def _appoint(db: Db, email: str) -> Any:
    u = await _person(db, email)
    if not u["factors"]:
        raise SystemExit(f"{email} must turn on two-step sign-in first, under Account, Security.")
    if await db.val("select 1 from organisation_members where user_id = %(u)s and status = 'active'", u=u["id"]):
        raise SystemExit(f"{email} belongs to an organisation. Staff use a separate account.")
    await db.run("update users set account_kind = 'staff' where id = %(u)s", u=u["id"])
    await db.insert("staff_roles", user_id=u["id"], role_code="super_admin")
    await db.run("insert into staff_profiles (user_id, job_title) values (%(u)s, 'Owner') on conflict (user_id) do update set job_title = 'Owner', status = 'active', locked_at = null", u=u["id"])
    return u["id"]


async def set_owner(email: str) -> str:
    async with transaction() as db:
        await db.run(LOCK)
        if await db.val("select 1 from staff_roles where role_code = 'super_admin' and ended_at is null"):
            raise SystemExit("Afrivexis has its owner already. Use transfer to hand it over.")
        await _note(db, "staff.owner_set", await _appoint(db, email), "Set from the server by scripts.owner")
    return "Done. Sign in at the admin address, then make your recovery codes under Security and invite your CEO under Team."


async def recover(email: str) -> str:
    async with transaction() as db:
        u = await _person(db, email)
        if not await db.val("select 1 from staff_roles where role_code = 'super_admin' and ended_at is null and user_id = %(u)s", u=u["id"]):
            raise SystemExit("This is only for the owner. The owner resets everyone else in the admin panel, under Security.")
        for sql in ("delete from auth.mfa_factors where user_id = %(u)s", "delete from auth.sessions where user_id = %(u)s", "delete from recovery_codes where user_id = %(u)s"):
            await db.run(sql, u=u["id"])
        await _note(db, "staff.owner_recovered", u["id"], "Two-step sign-in removed from the server by scripts.owner")
        await security_mail(db, u["id"], "Two-step sign-in was removed from the owner’s account", "This was done on the server. Sign in, set up a new authenticator and make new recovery codes now.")
    return "Done. Sign in with your password now and set up a new authenticator before you do anything else."


async def transfer(old: str, new: str) -> str:
    async with transaction() as db:
        await db.run(LOCK)
        was = await _person(db, old)
        if not await db.run("update staff_roles set ended_at = now() where role_code = 'super_admin' and ended_at is null and user_id = %(u)s", u=was["id"]):
            raise SystemExit(f"{old} is not the owner.")
        now = await _appoint(db, new)
        if not await db.val("select 1 from staff_roles where user_id = %(u)s and ended_at is null", u=was["id"]):
            await db.run("update users set account_kind = 'customer' where id = %(u)s", u=was["id"])
            await db.run("update staff_profiles set status = 'left' where user_id = %(u)s", u=was["id"])
        await db.run("delete from auth.sessions where user_id = %(u)s", u=was["id"])
        await _note(db, "staff.owner_changed", now, f"Handed over from the server by scripts.owner, from {was['id']}")
    return "Done. The new owner makes recovery codes first. Give the earlier owner another role by invitation if they stay."


async def main() -> None:
    jobs = {("set", 1): set_owner, ("recover", 1): recover, ("transfer", 2): transfer}
    job = jobs.get((sys.argv[1], len(sys.argv) - 2)) if len(sys.argv) > 1 else None
    if not job:
        raise SystemExit(__doc__)
    await open_pool()
    try:
        print(await job(*sys.argv[2:]))
    finally:
        await close_pool()


if __name__ == "__main__":
    asyncio.run(main())

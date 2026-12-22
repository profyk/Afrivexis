"""Makes the first two Super Admins. It works once, on an empty staff list, and is recorded in the audit log.

    uv run python -m scripts.first_admins first@example.com second@example.com

Both people first sign up on the website, confirm their email and turn on two-step sign-in.
After this, staff roles are given in the admin panel, where a new Super Admin needs both of these people.
"""
import asyncio
import sys

from app.db import close_pool, open_pool, transaction


async def make(emails: list[str]) -> str:
    emails = [e.strip().lower() for e in emails]
    if len(set(emails)) != 2:
        raise SystemExit("Give two different email addresses. One person alone can't run the platform.")
    async with transaction() as db:
        await db.run("select pg_advisory_xact_lock(hashtext('first_admins'))")
        if await db.val("select 1 from staff_roles where role_code = 'super_admin'"):
            raise SystemExit("There is already a Super Admin. Give roles in the admin panel.")
        for email in emails:
            u = await db.one("select id, status, (select count(*) from auth.mfa_factors f where f.user_id = users.id and f.status = 'verified') as factors from users where email = %(e)s", e=email)
            if not u or u["status"] != "active":
                raise SystemExit(f"{email} has no active account yet. Sign up on the website first.")
            if not u["factors"]:
                raise SystemExit(f"{email} must turn on two-step sign-in first, under Account, Security.")
            if await db.val("select 1 from organisation_members where user_id = %(u)s and status = 'active'", u=u["id"]):
                raise SystemExit(f"{email} belongs to an organisation. Staff use a separate account.")
            await db.run("update users set account_kind = 'staff' where id = %(u)s", u=u["id"])
            await db.insert("staff_roles", user_id=u["id"], role_code="super_admin")
            await db.run("insert into staff_profiles (user_id, job_title) values (%(u)s, 'Super Admin') on conflict do nothing", u=u["id"])
            await db.insert("audit_logs", actor_kind="system", action="staff.first_admin", target_type="user", target_id=str(u["id"]), reason="Set up from the server by scripts.first_admins", result="ok")
    return "Done. Both people can open /admin after they sign in with their code."


async def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    await open_pool()
    try:
        print(await make(sys.argv[1:]))
    finally:
        await close_pool()


if __name__ == "__main__":
    asyncio.run(main())

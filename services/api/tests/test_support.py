"""The help chat, the desk behind it, and how our emails look."""
import uuid
from datetime import UTC, datetime

from app import mail
from app.jobs import support_desk
from app.routers.support import due, is_open

from .conftest import organisation, sign_up, sql, staff
from .test_staff import make_office

RULES = {"timezone": "Africa/Johannesburg", "days": [1, 2, 3, 4, 5], "opens": "08:00", "closes": "17:00"}


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_reply_time_counts_working_hours():
    assert due(RULES, 2, at("2026-12-23 08:00")) == at("2026-12-23 10:00")
    assert due(RULES, 2, at("2026-12-23 14:30")) == at("2026-12-24 07:30")  # half an hour today, the rest tomorrow
    assert due(RULES, 9, at("2026-12-25 16:00")) == at("2026-12-28 15:00")  # Friday evening, so all of Monday
    assert is_open(RULES, at("2026-12-23 08:00")) and not is_open(RULES, at("2026-12-26 08:00"))


async def ask(p, category="listing", **kw):
    return await p.post("/support/tickets", {"category": category, "message": "The date looks wrong", **kw})


async def test_a_member_and_an_agent_talk():
    p, agent = await sign_up("Amina Bello"), await staff("support")
    await p.get("/me")
    t = await ask(p)
    row = next(x for x in (await agent.get("/desk/support"))["items"] if x["id"] == t["id"])
    assert row["subject"] == "The date looks wrong" and row["status"] == "open"
    await agent.post(f"/desk/support/{t['id']}/messages", {"body": "The register is slow today", "internal": True})
    await agent.post(f"/desk/support/{t['id']}/messages", {"body": "We asked the municipality."})
    assert (await p.get("/support/info"))["unread"] == 1
    seen = await p.get(f"/support/tickets/{t['id']}")
    assert [m["body"] for m in seen["messages"]] == ["The date looks wrong", "We asked the municipality."] and seen["messages"][1]["agent"] == "Staff"
    assert (await p.get("/support/info"))["unread"] == 0
    assert p.email not in str(await agent.get(f"/desk/support/{t['id']}"))
    await agent.post(f"/desk/support/{t['id']}/messages", {"body": "It is Thursday. We fixed it.", "then": "solved"})
    await p.post(f"/support/tickets/{t['id']}/rate", {"rating": 5, "note": "Quick"})
    await p.post(f"/support/tickets/{t['id']}/messages", {"body": "It is wrong again"})
    assert (await p.get(f"/support/tickets/{t['id']}"))["status"] == "open"
    assert (await (await sign_up()).call("GET", f"/support/tickets/{t['id']}")).status_code == 404


async def test_a_visitor_uses_a_key(anon):
    assert (await anon.call("POST", "/support/tickets", {"category": "other", "message": "Hello"})).status_code == 422
    t = await ask(anon, name="Visitor", email="visitor@example.com")
    path = f"/support/tickets/{t['id']}"
    assert (await anon.call("GET", path)).status_code == 404
    assert (await anon.call("GET", path, headers={"x-support-key": "wrong"})).status_code == 404
    key = {"x-support-key": t["key"]}
    assert (await anon.call("GET", path, headers=key)).headers["cache-control"] == "no-store"  # never kept by a shared computer or a cache on the way
    await anon.post(f"{path}/messages", {"body": "One more thing"}, headers=key)
    agent = await staff("support")
    await agent.post(f"/desk/support/{t['id']}/messages", {"body": "Here is the answer"})
    await sql("update support_tickets set last_staff_at = now() - interval '5 minutes', customer_read_at = now() - interval '1 hour' where id = %(t)s returning id", t=t["id"])
    await sql("update support_messages set created_at = now() - interval '5 minutes' where ticket_id = %(t)s returning id", t=t["id"])
    await support_desk()
    sent = await sql("select link, body_text from email_outbox where template = 'ticket_reply' and to_email = 'visitor@example.com'")
    assert len(sent) == 1 and "Here is the answer" in sent[0]["body_text"]
    await anon.get(path, headers={"x-support-key": sent[0]["link"].split("#key=")[1]})
    await support_desk()
    assert len(await sql("select 1 from email_outbox where template = 'ticket_reply' and to_email = 'visitor@example.com'")) == 1


async def test_each_team_sees_its_own_questions():
    p = await sign_up()
    await p.get("/me")
    bill, private, plain = await ask(p, "billing"), await ask(p, "privacy"), await ask(p, "account")
    for role, opens in (("support", plain), ("finance_manager", bill), ("privacy_officer", private)):
        who = await staff(role)
        ids = [t["id"] for t in (await who.get("/desk/support?size=100"))["items"]]
        for t in (bill, private, plain):
            assert (t["id"] in ids) == (t is opens), (role, t)
            assert (await who.call("GET", f"/desk/support/{t['id']}")).status_code == (200 if t is opens else 404)
            assert (await who.call("POST", f"/desk/support/{t['id']}/messages", {"body": "x"})).status_code == (201 if t is opens else 404)


async def test_a_question_moves_to_another_team_and_leaves_the_first():
    p, agent, money = await sign_up(), await staff("support"), await staff("finance_manager")
    await p.get("/me")
    t = await ask(p, "other")
    assert (await agent.call("POST", f"/desk/support/{t['id']}", {"assigned_to": money.id})).status_code == 422
    r = await agent.post(f"/desk/support/{t['id']}", {"category": "billing", "note": "About the yearly price"})
    assert not r["still_visible"]
    assert (await agent.call("GET", f"/desk/support/{t['id']}")).status_code == 404
    assert "yearly" in str((await money.get(f"/desk/support/{t['id']}"))["messages"])


async def test_offices_answer_their_own_countries():
    za, ke = await make_office("ZA"), await make_office("KE")
    here, there = await staff("support", office=za), await staff("support", office=ke)
    p = await sign_up()
    await p.get("/me")
    t = await ask(p)
    assert (await here.get(f"/desk/support/{t['id']}"))["country_code"] == "ZA"
    assert (await there.call("GET", f"/desk/support/{t['id']}")).status_code == 404
    await sql("update offices set status = 'closed' where id = any(%(o)s::uuid[]) returning id", o=[za, ke])


async def test_only_members_of_an_organisation_ask_for_it():
    p, other = await sign_up(), await sign_up()
    org = await organisation(p)
    await other.get("/me")
    assert (await other.call("POST", "/support/tickets", {"category": "other", "message": "x", "organisation_id": org})).status_code == 404


async def test_the_manager_sets_hours_and_saved_replies():
    boss, agent = await staff("support_manager"), await staff("support")
    r = await boss.post("/desk/support/replies", {"title": "Hours", "body": "We open at eight."})
    assert any(x["id"] == r["id"] for x in await agent.get("/desk/support/replies"))
    assert (await agent.call("DELETE", f"/desk/support/replies/{r['id']}")).status_code == 403
    await boss.delete(f"/desk/support/replies/{r['id']}")
    rules = await boss.get("/desk/support/settings")
    assert (await boss.call("PUT", "/desk/support/settings", {**rules, "timezone": "Mars/Base"})).status_code == 422
    assert (await boss.call("PUT", "/desk/support/settings", {**rules, "opens": "18:00"})).status_code == 422
    await boss.put("/desk/support/settings", rules)
    assert (await boss.get("/desk/support/results"))["total"]["asked"] > 0


async def test_contact_form_support_topic_lands_on_the_desk(anon):
    r = await anon.post("/site/contact", {"topic": "support", "name": "V", "email": "v@example.com", "message": "I can not sign in"})
    assert r["ref"].startswith("H-")


async def test_email_wording_is_safe_and_branded():
    ed = await staff("communications_manager")
    d = await ed.get("/desk/email")
    t = next(x for x in d["templates"] if x["key"] == "ticket_reply")
    body = {k: t[k] for k in ("subject", "body", "button")}
    assert (await ed.call("PUT", "/desk/email/templates/ticket_reply", {**body, "body": "Hello {password}"})).status_code == 422
    await ed.put("/desk/email/templates/ticket_reply", body)
    p = await ed.post("/desk/email/preview", {**body, "body": "<script>x</script> {name}", "key": "ticket_reply", "brand": d["brand"]})
    assert "<script>" not in p["html"] and "Amina" in p["html"] and p["from"].startswith("Afrivexis Support <")
    await ed.post("/desk/email/preview", {**body, "key": "ticket_reply", "brand": d["brand"], "send": True})
    assert (await sql("select to_email from email_outbox where subject like '[Test]%%' order by created_at desc limit 1"))[0]["to_email"] == ed.email
    assert ed.email not in str(await ed.get("/desk/email/log"))
    assert (await ed.call("PUT", "/desk/email/brand", {**d["brand"], "accent": "red;background:url(x)"})).status_code == 422


def test_sender_name_cannot_carry_a_second_address():
    assert mail.sender({}, {"sender_name": "Bank <x@y.z>", "support_name": "S"}).count("<") == 1


async def test_deleting_an_account_removes_its_questions():
    p = await sign_up()
    await p.get("/me")
    t = await ask(p)
    await p.post("/me/delete", {"when": "now"})
    assert not await sql("select 1 from support_tickets where id = %(t)s", t=t["id"])
    assert uuid.UUID(t["id"])


def test_sign_in_emails_use_the_same_frame():
    """Run `uv run python -m scripts.emails` when this fails."""
    from scripts.emails import FOLDER, pages
    for name, html in pages().items():
        assert (FOLDER / f"{name}.html").read_text() == html, name
        assert "{{ .Token" in html and "email-mark.png" in html

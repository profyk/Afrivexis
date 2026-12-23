"""Jobs won here are followed to proof of the finished work, and the public gallery of sites and finished work."""
from datetime import UTC, datetime, timedelta

from app.db import transaction
from app.projects import follow_up

from .conftest import Person, listing, member, organisation, sign_up, soon, sql, staff
from .test_checks import jpg, scene
from .test_stories import add, store, video_site  # noqa: F401 - fixtures

SITE = {"title": "Access road in Demo Valley", "summary": "Grading, base layers and drainage for a gravel access road.", "kind": "road", "stage": "completed", "country_code": "ZA", "finished_on": "2026-01-31"}


async def awarded():
    """A buyer picks a supplier through a request for prices."""
    buyer, seller = await sign_up("Buyer"), await sign_up("Seller")
    b, s = await organisation(buyer), await organisation(seller)
    await sql("update company_profiles set published = true, tagline = 'We make chairs' where organisation_id = %(o)s returning slug", o=s)
    r = await buyer.post(f"/organisations/{b}/rfqs", {"title": "Forty chairs", "description": "Forty office chairs with arms.", "visibility": "public", "country_code": "ZA", "currency": "ZAR", "closes_at": soon(), "items": [{"description": "Chair", "quantity": 40}]})
    await buyer.post(f"/rfqs/{r['id']}/publish")
    items = (await buyer.get(f"/rfqs/{r['id']}"))["items"]
    q = await seller.put(f"/rfqs/{r['id']}/quotation", {"organisation_id": s, "items": [{"rfq_item_id": items[0]["id"], "unit_price": 100}], "submit": True})
    await sql("update rfqs set closes_at = now() - interval '1 hour' where id = %(r)s returning id", r=r["id"])
    won = await buyer.post(f"/rfqs/{r['id']}/outcome", {"quotation_id": q["id"], "reason": "Best price and lead time"})
    return buyer, b, seller, s, won["project_id"], r["id"]


async def agreed(buyer, seller, pid, start=-1, due=20):
    await seller.post(f"/projects/{pid}/ask", {"starts_at": soon(start), "due_at": soon(due), "accept_rules": True})
    await buyer.post(f"/projects/{pid}/answer", {"accept": True})


async def back(pid, days, cols="created_at, starts_at, due_at, started_at, last_update_at, finish_sent_at, late_warned_at"):
    """Moves a job into the past, as if the days had gone by."""
    sets = ", ".join(f"{c.strip()} = {c.strip()} - make_interval(days => %(d)s)" for c in cols.split(","))
    await sql(f"update projects set {sets}, ask = case when ask is null then null else ask || jsonb_build_object('at', (ask->>'at')::timestamptz - make_interval(days => %(d)s)) end where id = %(p)s returning id", d=days, p=pid)


async def case_of(pid):
    return (await sql("select * from project_cases where project_id = %(p)s order by created_at desc limit 1", p=pid) or [None])[0]


def now(minutes=0):
    return (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat()


async def test_an_award_becomes_a_job_that_ends_with_proof_and_a_track_record(anon):
    buyer, b, seller, s, pid, _ = await awarded()
    job = await seller.get(f"/projects/{pid}")
    assert (job["status"], job["side"], job["my_turn"], float(job["value"])) == ("agreeing", "contractor", True, 4000)
    dates = {"starts_at": soon(-1), "due_at": soon(20)}
    assert "accept_rules" in (await seller.call("POST", f"/projects/{pid}/ask", dates)).json()["error"]["fields"]
    await seller.post(f"/projects/{pid}/ask", dates | {"accept_rules": True})
    assert (await seller.call("POST", f"/projects/{pid}/answer", {"accept": True})).status_code == 409  # nobody agrees with themselves
    assert (await buyer.get(f"/projects/{pid}"))["my_turn"]
    await buyer.post(f"/projects/{pid}/answer", {"accept": True})
    assert (await sql("select rules_version from projects where id = %(p)s", p=pid))[0]["rules_version"] == "draft-1"
    assert (await buyer.call("POST", f"/projects/{pid}/start", {"started_at": now()})).status_code == 409  # only the one who does the work
    assert (await seller.call("POST", f"/projects/{pid}/start", {"started_at": soon(1)})).status_code == 422
    await seller.post(f"/projects/{pid}/start", {"started_at": now(-60)})
    await seller.post(f"/projects/{pid}/updates", {"note": "Frames are welded", "progress": 40})
    done = {"finished_at": now(-1), "proof_note": "Forty chairs delivered and checked at the door."}
    assert (await seller.call("POST", f"/projects/{pid}/finish", done)).json()["error"]["code"] == "proof_missing"
    await seller.post(f"/projects/{pid}/finish", done | {"proof_reference": "DN-104"})
    assert (await anon.get(f"/companies/{s}"))["record"]["finished"] == 0  # saying so is not enough
    assert (await buyer.call("POST", f"/projects/{pid}/confirm", {"accept": False, "note": "Two chairs are broken"})).status_code == 422  # a date is needed
    await buyer.post(f"/projects/{pid}/confirm", {"accept": False, "note": "Two chairs are broken", "fix_by": soon(3)})
    assert (await seller.get(f"/projects/{pid}"))["status"] == "in_progress"
    await seller.post(f"/projects/{pid}/finish", done | {"finished_at": now(), "proof_reference": "DN-105"})
    await buyer.post(f"/projects/{pid}/confirm", {"accept": True, "name_ok": True})
    await buyer.post(f"/projects/{pid}/paid", {"paid": "on_time"})
    record = (await anon.get(f"/companies/{s}"))["record"]
    assert (record["finished"], record["on_time"], record["unfinished"], record["on_hold"]) == (1, 1, 0, False)
    assert [e["kind"] for e in reversed((await seller.get(f"/projects/{pid}"))["events"])] == ["won", "dates_asked", "dates_agreed", "started", "news", "finish_sent", "sent_back", "finish_sent", "confirmed", "paid"]
    assert (await buyer.get(f"/organisations/{b}/projects"))["items"][0]["status"] == "completed"
    assert (await buyer.get(f"/organisations/{b}/projects"))["record"]["paid_answers"] == 0  # too few to show


async def test_only_the_two_sides_see_a_job_and_staff_only_with_a_case():
    buyer, b, seller, s, pid, _ = await awarded()
    stranger, admin, reader = await sign_up(), await staff("super_admin"), await member(buyer, b, "finance")
    for p in (stranger, admin):
        assert (await p.call("GET", f"/projects/{pid}")).status_code == 404
    assert (await stranger.call("GET", f"/organisations/{s}/projects")).status_code == 404
    assert (await reader.get(f"/projects/{pid}"))["can"] == []
    assert (await reader.call("POST", f"/projects/{pid}/end", {"reason": "No longer needed"})).status_code == 403
    await agreed(buyer, seller, pid)
    cid = (await buyer.post(f"/projects/{pid}/problem", {"note": "Nobody answers our calls since last week."}))["id"]
    seen = await admin.get(f"/desk/projects/{cid}")
    assert seen["job"]["title"] == "Forty chairs" and "value" not in seen["job"] and "4000" not in str(seen["job"])
    assert not (await seller.get(f"/projects/{pid}"))["cases"][0]["answer"]
    await seller.post(f"/project-cases/{cid}/reply", {"organisation_id": s, "text": "Our phone line was down this week."})
    assert (await seller.get(f"/projects/{pid}"))["cases"][0]["answer"] and not (await buyer.get(f"/projects/{pid}"))["cases"][0]["answer"]
    await admin.post(f"/desk/projects/cases/{cid}", {"outcome": "none", "note": "Both sides are talking again."})
    assert (await admin.get(f"/desk/projects/{cid}"))["job"] is None
    assert (await admin.call("GET", f"/projects/{pid}")).status_code == 404


async def test_the_clock_reminds_warns_and_then_opens_a_case_but_never_decides():
    buyer, _, seller, s, pid, _ = await awarded()
    await agreed(buyer, seller, pid, due=1)
    await seller.post(f"/projects/{pid}/start", {"started_at": now()})
    await back(pid, 3)
    await follow_up()
    assert any(n["title"].startswith("This job is due") for n in (await seller.get("/me/notifications"))["items"])
    await back(pid, 6)
    await follow_up()
    await follow_up()
    assert (await sql("select count(*) as n from project_events where project_id = %(p)s and kind = 'warned'", p=pid))[0]["n"] == 1
    assert not await case_of(pid)
    await back(pid, 8)
    await follow_up()
    c = await case_of(pid)
    assert (c["reason"], str(c["organisation_id"]), c["measure"]) == ("late", s, None)
    assert (await seller.get(f"/organisations/{s}/projects"))["blocked"]
    r = await buyer.post(f"/organisations/{(await sql('select client_org from projects where id = %(p)s', p=pid))[0]['client_org']}/rfqs", {"title": "Ten desks", "description": "Ten plain desks for a school.", "visibility": "public", "country_code": "ZA", "currency": "ZAR", "closes_at": soon(), "items": [{"description": "Desk", "quantity": 10}]})
    await buyer.post(f"/rfqs/{r['id']}/publish")
    items = (await buyer.get(f"/rfqs/{r['id']}"))["items"]
    quote = {"organisation_id": s, "items": [{"rfq_item_id": items[0]["id"], "unit_price": 5}]}
    await seller.put(f"/rfqs/{r['id']}/quotation", quote)  # a draft is fine
    assert (await seller.call("PUT", f"/rfqs/{r['id']}/quotation", quote | {"submit": True})).json()["error"]["code"] == "on_hold"
    await seller.post(f"/projects/{pid}/ask", {"due_at": soon(5), "reason": "The steel came late"})
    await buyer.post(f"/projects/{pid}/answer", {"accept": True})  # both sides agree, so the case is settled
    assert (await case_of(pid))["status"] == "closed"
    await seller.put(f"/rfqs/{r['id']}/quotation", quote | {"submit": True})


async def test_a_ban_needs_a_hearing_two_people_and_can_be_appealed(anon):
    buyer, _, seller, s, pid, _ = await awarded()
    await agreed(buyer, seller, pid)
    await sql("update organisations set registration_number = '2020/111 222/07' where id = %(o)s returning id", o=s)
    one, two, three = await staff("moderator"), await staff("super_admin"), await staff("support")
    cid = (await buyer.post(f"/projects/{pid}/problem", {"note": "They took the deposit and left the site."}))["id"]
    ban = {"outcome": "end", "fault": "contractor", "measure": "ban", "against": "contractor", "note": "The business left the site and gave no reason."}
    assert (await one.call("POST", f"/desk/projects/cases/{cid}", ban)).json()["error"]["code"] == "not_heard"
    assert (await one.call("POST", f"/desk/projects/cases/{cid}", ban | {"against": "client"})).json()["error"]["code"] == "not_heard"
    await seller.post(f"/project-cases/{cid}/reply", {"organisation_id": s, "text": "We will not come back to this site."})
    assert (await (await staff("reviewer")).call("POST", f"/desk/projects/cases/{cid}", ban)).status_code == 403  # may check proof, may not ban
    assert (await one.post(f"/desk/projects/cases/{cid}", ban))["status"] == "second"
    assert (await seller.get(f"/organisations/{s}/projects"))["hold"]
    assert (await one.call("POST", f"/desk/projects/cases/{cid}/second", {"approve": True, "note": "I agree with myself"})).status_code == 403
    await two.post(f"/desk/projects/cases/{cid}/second", {"approve": True, "note": "Read the whole case"})
    assert (await anon.call("GET", f"/companies/{s}")).status_code == 404
    assert (await seller.call("POST", "/organisations", {"name": "New Name", "kind": "informal", "country_code": "ZA"})).status_code == 403
    assert (await (await sign_up()).call("POST", "/organisations", {"name": "Other Name", "kind": "registered", "country_code": "ZA", "registration_number": "2020-111222-07"})).status_code == 403
    mine = (await seller.get(f"/projects/{pid}"))["cases"][0]
    assert mine["measure"] == "ban" and mine["can_appeal"] and (await buyer.get(f"/projects/{pid}"))["cases"][0]["measure"] is None
    await seller.post(f"/project-cases/{cid}/appeal", {"organisation_id": s, "text": "The client locked us out of the site."})
    for p in (one, two):
        assert (await p.call("POST", f"/desk/projects/cases/{cid}/appeal", {"overturn": True, "note": "Looked at it again"})).status_code == 403
    await three.post(f"/desk/projects/cases/{cid}/appeal", {"overturn": True, "note": "The client did lock the gate"})
    record = (await anon.get(f"/companies/{s}"))["record"]
    assert (record["unfinished"], record["on_hold"]) == (0, False)
    await seller.post("/organisations", {"name": "New Name", "kind": "informal", "country_code": "ZA"})
    assert (await seller.call("POST", f"/project-cases/{cid}/appeal", {"organisation_id": s, "text": "And once more, please."})).status_code == 409


async def test_fraud_stops_new_work_at_once_and_a_refused_ban_ends_the_hold():
    buyer, _, seller, s, pid, _ = await awarded()
    await agreed(buyer, seller, pid)
    one, two = await staff("moderator"), await staff("moderator")
    cid = (await buyer.post(f"/projects/{pid}/problem", {"note": "The delivery note is a forgery."}))["id"]
    assert (await one.call("POST", f"/desk/projects/cases/{cid}/hold", {"reason": "Looks forged"})).status_code == 409  # not about fraud yet
    await one.post(f"/desk/projects/cases/{cid}/hear", {"about": "contractor", "fraud": True, "note": "Is the signature on your delivery note real?"})
    await one.post(f"/desk/projects/cases/{cid}/hold", {"reason": "Looks forged"})
    assert (await seller.get(f"/organisations/{s}/projects"))["blocked"]
    await sql("update project_cases set answer_due = now() - interval '1 minute' where id = %(c)s returning id", c=cid)
    await one.post(f"/desk/projects/cases/{cid}", {"outcome": "none", "measure": "ban", "against": "contractor", "note": "No answer about the forged note."})
    await two.post(f"/desk/projects/cases/{cid}/second", {"approve": False, "note": "The evidence is thin"})
    assert not (await seller.get(f"/organisations/{s}/projects"))["blocked"]


async def test_a_tender_from_outside_is_checked_by_our_team(anon, store):  # noqa: F811
    owner, researcher, reviewer = await sign_up(), await staff("researcher"), await staff("reviewer")
    org = await organisation(owner)
    oid = await listing(researcher, reviewer)
    bid = (await owner.post(f"/organisations/{org}/bids", {"opportunity_id": oid}))["id"]
    first = (await owner.patch(f"/bids/{bid}", {"stage": "won"}))["project_id"]
    assert (await owner.patch(f"/bids/{bid}", {"stage": "submitted"}))["project_id"] is None  # a slip of the finger
    pid = (await owner.patch(f"/bids/{bid}", {"stage": "won"}))["project_id"]
    assert first != pid and (await owner.get(f"/projects/{pid}"))["outside_client"]
    assert (await add_status(owner, org, pid)) == 409  # no dates yet
    await owner.post(f"/projects/{pid}/ask", {"starts_at": soon(-1), "due_at": soon(9), "accept_rules": True, "work": "works"})
    assert (await owner.get(f"/projects/{pid}"))["status"] == "planned"  # nobody to agree with
    assert (await owner.call("PATCH", f"/bids/{bid}", {"stage": "not_won"})).status_code == 409
    await owner.post(f"/projects/{pid}/start", {"started_at": now(-30)})
    done = {"finished_at": now(-1), "proof_note": "The road is graded and handed over.", "proof_reference": "CC-9"}
    assert (await owner.call("POST", f"/projects/{pid}/finish", done)).json()["error"]["code"] == "proof_missing"  # construction needs pictures
    pics = [await add(owner, org, place="project", target=pid, stage="finished") for _ in range(2)]
    assert not {x["id"] for x in pics} & {m["id"] for m in (await reviewer.get("/desk/stories"))["media"]}  # private pictures are not in the queue
    assert (await reviewer.call("POST", f"/desk/media/{pics[0]['id']}", {"approve": True})).status_code == 404
    await owner.post(f"/projects/{pid}/finish", done)
    assert (await owner.call("DELETE", f"/organisations/{org}/media/{pics[0]['id']}")).json()["error"]["code"] == "proof"
    c = await case_of(pid)
    assert c["reason"] == "proof"
    assert (await reviewer.call("POST", f"/desk/projects/cases/{c['id']}", {"outcome": "none", "note": "Nothing to decide here"})).status_code == 409
    await reviewer.post(f"/desk/projects/cases/{c['id']}", {"outcome": "confirm", "note": "Pictures and certificate match the notice."})
    assert (await sql("select completed_by from projects where id = %(p)s", p=pid))[0]["completed_by"] == "team"

    # The same pictures, when the merchant chooses them, in the public gallery.
    body = SITE | {"project_id": pid, "finished_on": str(datetime.now(UTC).date())}
    show = await owner.post(f"/organisations/{org}/showcases", body)
    assert (await owner.call("POST", f"/my-showcases/{show['id']}/status", {"status": "in_review"})).json()["error"]["code"] == "empty"
    assert len((await owner.get(f"/my-showcases/{show['id']}"))["job_pictures"]) == 2
    await owner.put(f"/my-showcases/{show['id']}/pictures", {"media_ids": [pics[0]["id"]]})
    await owner.post(f"/my-showcases/{show['id']}/status", {"status": "in_review"})
    row = next(r for r in await reviewer.get("/desk/showcases") if r["id"] == show["id"])
    assert len(row["media"]) == 1 and (await anon.call("GET", f"/showcases/{show['slug']}")).status_code == 404
    editor = await staff("content_editor", "super_admin")
    await editor.post(f"/desk/showcases/{show['id']}", {"approve": True, "note": "Clear pictures", "looked": True, "no_faces": True, "version": row["updated_at"]})
    page = await anon.get(f"/showcases/{show['slug']}")
    assert page["confirmed"]["by"] == "team" and page["confirmed"]["on_time"] and len(page["media"]) == 1
    assert (await anon.get("/showcases?kind=road"))["items"][0]["confirmed"]
    await editor.post(f"/desk/media/{pics[0]['id']}", {"approve": False, "note": "A number plate can be read"})
    assert not (await anon.get(f"/showcases/{show['slug']}"))["media"]
    await owner.delete(f"/my-showcases/{show['id']}")
    assert len((await owner.get(f"/projects/{pid}"))["media"]) == 2  # the proof stays


async def add_status(p, org, pid):
    from .test_stories import photo
    return (await p.call("POST", f"/organisations/{org}/media/picture", files={"file": ("a.jpg", photo())}, data={"about": "The road", "rights": "true", "place": "project", "target": pid})).status_code


async def test_a_job_record_needs_both_sides_and_a_silent_client_does_not_stop_it():
    winner, client, stranger = await sign_up(), await sign_up(), await sign_up()
    w, c, x = await organisation(winner), await organisation(client), await organisation(stranger)
    make = {"side": "contractor", "title": "Paint the clinic", "kind": "services"}
    assert (await winner.call("POST", f"/organisations/{w}/projects", make)).status_code == 422
    pid = (await winner.post(f"/organisations/{w}/projects", make | {"other_org": c}))["id"]
    assert (await stranger.call("POST", f"/organisations/{x}/media/video", {"url": "https://youtu.be/abcdefghijk", "about": "A video", "rights": True, "place": "project", "target": pid})).status_code == 404
    await client.post(f"/projects/{pid}/end", {"reason": "We do not know this business"})
    assert (await winner.get(f"/projects/{pid}"))["status"] == "ended"
    pid = (await winner.post(f"/organisations/{w}/projects", make | {"other_org": c}))["id"]
    await winner.post(f"/projects/{pid}/ask", {"starts_at": soon(1), "due_at": soon(60), "accept_rules": True})
    await back(pid, 31, "created_at")
    await follow_up()
    job = await winner.get(f"/projects/{pid}")
    assert job["status"] == "planned" and job["outside_client"]
    assert (await client.call("GET", f"/projects/{pid}")).status_code == 404


async def test_a_client_who_does_not_answer_gets_a_case_and_jobs_between_friends_never_count(anon):
    buyer, b, seller, s, pid, _ = await awarded()
    await agreed(buyer, seller, pid)
    await seller.post(f"/projects/{pid}/start", {"started_at": now(-5)})
    await seller.post(f"/projects/{pid}/finish", {"finished_at": now(), "proof_note": "All chairs were delivered today.", "proof_reference": "DN-1"})
    await back(pid, 11, "finish_sent_at")
    await follow_up()
    c = await case_of(pid)
    assert (c["reason"], str(c["organisation_id"])) == ("no_answer", b)
    await buyer.post(f"/projects/{pid}/confirm", {"accept": True})  # late is better than never
    assert (await case_of(pid))["status"] == "closed"
    async with transaction() as db:
        m = await db.insert("organisation_members", organisation_id=b, user_id=seller.id)
        await db.run("insert into member_roles values (%(m)s, 'finance')", m=m["id"])
    pid = (await seller.post(f"/organisations/{s}/projects", {"side": "contractor", "title": "Chairs for a friend", "other_org": b}))["id"]
    assert (await seller.get(f"/projects/{pid}"))["related"]
    assert (await anon.get(f"/companies/{s}"))["record"]["finished"] == 1


async def test_gallery_rules_and_the_job_rules_in_admin(anon, video_site):  # noqa: F811
    owner, admin = await sign_up(), await staff("super_admin")
    org = await organisation(owner)
    for bad in ({"client_name": "Example City"}, {"finished_on": None}, {"finished_on": "2999-01-01"}, {"started_on": "2026-03-01"}, {"project_id": org}):
        assert (await owner.call("POST", f"/organisations/{org}/showcases", SITE | bad)).status_code in (404, 422), bad
    s = await owner.post(f"/organisations/{org}/showcases", SITE | {"stage": "site", "kind": "factory", "finished_on": None})
    await owner.post(f"/organisations/{org}/media/video", {"url": "https://youtu.be/abcdefghijk", "about": "A walk through the factory", "rights": True, "place": "showcase", "target": s["id"], "stage": "during"})
    await owner.post(f"/my-showcases/{s['id']}/status", {"status": "in_review"})
    row = (await admin.get("/desk/showcases"))[0]
    ok = {"approve": True, "note": "Looks right", "looked": True, "no_faces": True, "version": row["updated_at"]}
    assert (await admin.call("POST", f"/desk/showcases/{s['id']}", ok | {"no_faces": False})).status_code == 409
    await admin.post(f"/desk/showcases/{s['id']}", ok)
    assert (await anon.get(f"/showcases/{s['slug']}"))["confirmed"] is None  # work from elsewhere is never called confirmed
    assert any(p["path"].endswith(s["slug"]) for p in await anon.get("/meta/sitemap/showcases"))
    await owner.put(f"/my-showcases/{s['id']}", SITE | {"stage": "under_way", "finished_on": None})
    assert (await anon.call("GET", f"/showcases/{s['slug']}")).status_code == 404
    rules = (await admin.get("/desk/projects"))["rules"]
    assert (await admin.call("PUT", "/desk/projects/rules", rules | {"warn_after": 20, "reason": "Too soon"})).status_code == 422
    await admin.put("/desk/projects/rules", rules | {"reason": "Checked with the lawyer"})
    cid = (await admin.post("/desk/projects/cases", {"organisation_id": org, "details": "A newspaper says this road was abandoned."}))["id"]
    assert (await owner.get(f"/organisations/{org}/projects"))["cases"][0]["can_reply"]
    assert (await owner.call("POST", f"/organisations/{org}/close", {"confirm_name": "x"})).status_code == 422
    await owner.post(f"/project-cases/{cid}/reply", {"organisation_id": org, "text": "That was another business."})
    await admin.post(f"/desk/projects/cases/{cid}", {"outcome": "none", "note": "It was another business."})
    assert isinstance(anon, Person)


async def test_proof_that_somebody_else_already_used_is_pointed_out_to_the_team(store, video_site):  # noqa: F811
    owner, other, admin = await sign_up(), await sign_up(), await staff("content_editor", "reviewer", "moderator")
    org, theirs = await organisation(owner), await organisation(other)
    await add(other, theirs, jpg(scene(70)))
    pid = (await owner.post(f"/organisations/{org}/projects", {"title": "Clinic roof", "side": "contractor", "client_name": "Demo clinic", "kind": "works"}))["id"]
    await owner.post(f"/projects/{pid}/ask", {"starts_at": soon(-1), "due_at": soon(9), "accept_rules": True})
    await owner.post(f"/projects/{pid}/start", {"started_at": now(-30)})
    pic = await add(owner, org, jpg(scene(70)), place="project", target=pid, stage="finished")
    await add(owner, org, jpg(scene(71)), place="project", target=pid, stage="finished")
    link = await owner.post(f"/organisations/{org}/media/video", {"url": "https://youtu.be/abcdefghijk", "about": "The roof goes on", "rights": True, "place": "project", "target": pid, "stage": "during"})
    await sql("update media set status = 'broken', warnings = '{video_gone}' where id = %(m)s returning id", m=link["id"])
    assert link["id"] not in [m["id"] for m in (await owner.get(f"/projects/{pid}"))["media"]]
    assert (await owner.post(f"/organisations/{org}/media/{link['id']}/again"))["ok"]
    assert all("warnings" not in m for m in (await owner.get(f"/projects/{pid}"))["media"])  # only our team reads them
    await owner.post(f"/projects/{pid}/finish", {"finished_at": now(-1), "proof_note": "The roof is on and does not leak."})
    c = await case_of(pid)
    seen = {m["id"]: [w["code"] for w in m["warnings"]] for m in (await admin.get(f"/desk/projects/{c['id']}"))["job"]["media"]}
    assert seen[pic["id"]] == ["copy"]

    await sql("update app.feature_flags set enabled = true where key = 'billing' returning key")
    try:
        links = [(await owner.get(f"/organisations/{org}/media?place={p}{t}"))["links"] for p, t in (("project", f"&target={pid}"), ("company", ""))]
        assert links == [{"allowed": None, "used": 0}, {"allowed": 1, "used": 0}]  # proof never uses up the plan
    finally:
        await sql("update app.feature_flags set enabled = false where key = 'billing' returning key")

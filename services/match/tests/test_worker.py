"""From a change in the database to a match, as the worker's own role."""
import asyncio
import time

import psycopg
import pytest

from match_worker import compare
from match_worker.db import transaction

from .conftest import business, found, need, product, sql, work

pytestmark = pytest.mark.usefixtures("world")


async def test_a_farmer_in_nigeria_and_a_fertiliser_company_in_south_africa_find_each_other():
    farmer, factory = await business("NG", "farming", published=False), await business("ZA", "agri_inputs")
    offer = await product(factory, minimum_order="10 tonnes", lead_time_days=21)
    n = await need(farmer, amount=20, unit="tonne")
    await work()
    [m] = await found()
    assert (m["need_id"], m["buyer_org"], m["seller_org"], m["offer_id"], m["closeness"]) == (n, farmer, factory, offer, "close")
    assert {"item", "reach", "amount"} <= {r["what"] for r in m["reasons"]} and not await sql("select 1 from match_queue")


@pytest.mark.parametrize("first", ["need", "offer"])
async def test_the_order_makes_no_difference(first):
    farmer, factory = await business("NG"), await business("ZA", "agri_inputs")
    for what in (("need", "offer") if first == "need" else ("offer", "need")):
        await (need(farmer) if what == "need" else product(factory))
        await work()
    assert len(await found()) == 1


async def test_only_what_may_be_seen_is_compared():
    farmer = await business("NG")
    await product(await business("ZA", published=False))
    await product(await business("ZA"), is_public=False)
    await product(await business("ZA"), review_status="waiting")
    await product(await business("ZA"), reach=("KE",))
    await need(farmer)
    seller = await business("ZA")
    await product(seller)
    await need(farmer, visibility="private")
    await need(farmer, state="closed")
    await work()
    assert [m["seller_org"] for m in await found()] == [seller]


async def test_a_match_ends_when_one_side_goes():
    farmer, factory = await business("NG"), await business("ZA")
    n, offer = await need(farmer), await product(factory)
    await work()
    await sql("update organisations set status = 'suspended' where id = %(o)s", o=factory)
    await work()
    assert not await found() and len(await found("gone")) == 1
    await sql("update organisations set status = 'active' where id = %(o)s", o=factory)
    await work()
    assert len(await found()) == 1
    await sql("delete from company_offerings where id = %(i)s", i=offer)
    await work()
    assert not await found()
    await product(factory)
    await work()
    assert len(await found()) == 1
    await sql("update business_needs set state = 'met' where id = %(i)s", i=n)
    await work()
    assert not await found()


async def test_one_line_for_each_business_with_its_best_offer():
    farmer, factory = await business("NG", "farming"), await business("ZA")
    best = await product(factory, "Fertiliser")
    await product(factory, "Machine for making fertiliser bags")
    await need(farmer)
    await work()
    [m] = await found()
    assert m["offer_id"] == best
    await sql("delete from company_offerings where id = %(i)s", i=best)
    other = await product(factory, "Urea fertiliser", reach=())
    await work()
    [m] = await found()
    assert m["offer_id"] == other and m["closeness"] == "look"


async def test_a_dismissed_match_comes_back_only_for_another_need():
    farmer, factory = await business("NG"), await business("ZA")
    n, _ = await need(farmer), await product(factory)
    await work()
    await sql("update business_matches set buyer_state = 'dismissed'")
    await sql("update business_needs set details = 'Before the rains' where id = %(i)s", i=n)
    await work()
    assert (await found())[0]["buyer_state"] == "dismissed"
    await sql("update business_needs set title = 'Urea fertiliser', version = version + 1 where id = %(i)s", i=n)
    await work()
    assert (await found())[0]["buyer_state"] == "new"


async def test_blocked_businesses_never_meet():
    farmer, factory = await business("NG"), await business("ZA")
    await need(farmer), await product(factory)
    await work()
    await sql("insert into organisation_blocks (organisation_id, blocked_org) values (%(a)s, %(b)s)", a=factory, b=farmer)
    await work()
    assert not await found()


async def test_a_bad_record_waits_longer_each_time_and_holds_up_nobody(monkeypatch):
    farmer, factory = await business("NG"), await business("ZA")
    await need(farmer)
    await product(factory)
    real = compare.WORK["offer"]

    async def broken(_):
        raise ValueError("bad record")
    monkeypatch.setitem(compare.WORK, "offer", broken)
    await work()
    assert [r["tries"] for r in await sql("select tries from match_queue")] == [1]
    monkeypatch.setitem(compare.WORK, "offer", real)
    await sql("update match_queue set free_at = now()")
    await work()
    assert len(await found()) == 1


async def test_several_copies_share_the_queue():
    farmer = await business("NG")
    for _ in range(12):
        await product(await business("ZA"))
    await need(farmer)
    await asyncio.gather(*(work() for _ in range(3)))
    assert len(await found()) == 12 and not await sql("select 1 from match_queue")


async def test_switched_off_nothing_is_compared():
    await sql("update feature_flags set enabled = false where key = 'business_matching'")
    await need(await business("NG"))
    await product(await business("ZA"))
    await work()
    assert not await found() and await sql("select 1 from match_queue")


@pytest.mark.parametrize("secret", ["select email from users", "select body from messages", "select path from files", "select * from payments", "select token from push_devices", "select public_email from company_profiles"])
async def test_the_worker_cannot_read_people_or_messages(secret):
    with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.UndefinedColumn)):
        async with transaction() as db:
            await db.all(secret)


async def test_a_hundred_thousand_offers_are_fast():
    """The numbers in docs/ARCHITECTURE.md come from this test. The limits here are wide, because the computers of GitHub differ."""
    farmer, factory = await business("NG", "farming"), await business("ZA", "agri_inputs")
    await sql("""insert into match_offers (id, kind, organisation_id, country_code, names, terms, head, sectors, reach, anywhere, facts)
        select gen_random_uuid(), 'product', %(o)s, 'ZA', array['thing' || i %% 5000], array['thing' || i %% 5000, 'word' || i %% 300], 'thing' || i %% 5000, '{}', '{NG}', false, '{"name": "Thing"}' from generate_series(1, 95000) i""", o=factory)
    await sql("""insert into match_offers (id, kind, organisation_id, country_code, names, terms, head, sectors, reach, anywhere, facts)
        select gen_random_uuid(), 'product', %(o)s, 'ZA', '{fertiliser}', '{fertiliser}', 'fertiliser', '{agri_inputs}', '{NG}', false, '{"name": "Fertiliser"}' from generate_series(1, 5000) i""", o=factory)
    await sql("analyze match_offers")
    n = await need(farmer)
    start = time.perf_counter()
    assert await compare.need(n) == 1
    popular = time.perf_counter() - start
    offer = await product(factory, "Fertiliser")
    start = time.perf_counter()
    await compare.offer(offer)
    new_offer = time.perf_counter() - start
    print(f"\n100,000 offers: a need for a popular word {popular:.2f} s, a new offer {new_offer:.2f} s")
    assert popular < 3 and new_offer < 1

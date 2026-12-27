"""Fills a database with made-up records, each one named "Demo". It never runs in production.

    SUPABASE_SECRET_KEY=... uv run python -m scripts.demo

On staging it also needs DEMO_PASSWORD, a new secret of at least 16 characters, because the local password below is public.
"""
import asyncio
import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from app import feed, invoices, sales
from app.config import settings
from app.context import create_account
from app.db import close_pool, open_pool, transaction

PASSWORD = "demo-only-password-2026"  # local accounts only  # noqa: S105
PEOPLE = [("owner@demo.test", "Demo Owner", None), ("buyer@demo.test", "Demo Buyer", None), ("bank@demo.test", "Demo Bank Officer", None), ("city@demo.test", "Demo City Officer", None), ("fund@demo.test", "Demo Fund Manager", None), ("youth@demo.test", "Demo Young Person", None), ("seller@demo.test", "Demo Export Manager", None),
          ("admin@demo.test", "Demo Owner Admin", "super_admin"), ("ceo@demo.test", "Demo Chief Executive", "chief_executive"), ("support@demo.test", "Demo Support Agent", "support"), ("money@demo.test", "Demo Finance Manager", "finance_manager"), ("research@demo.test", "Demo Researcher", "researcher"), ("review@demo.test", "Demo Reviewer", "reviewer"), ("editor@demo.test", "Demo Editor", "content_editor")]
DEMO = "This is a made-up demo record. Nobody is really offering this."


async def account(http: httpx.AsyncClient, email: str, name: str, versions: dict[str, str], password: str) -> str:
    r = await http.post("/auth/v1/admin/users", json={"email": email, "password": password, "email_confirm": True, "user_metadata": {"display_name": name, "adult": True, "accepted_terms": versions["terms"], "country": "ZA"}})
    r.raise_for_status()
    return r.json()["id"]


async def main() -> None:
    s = settings()
    here = all(urlsplit(u).hostname in ("127.0.0.1", "localhost") for u in (s.database_url, s.supabase_url))
    if s.environment == "staging":
        password = os.environ.get("DEMO_PASSWORD", "")
        if len(password) < 16 or password == PASSWORD:
            raise SystemExit("On staging, set DEMO_PASSWORD to a new secret of at least 16 characters.")
    elif s.is_live or not here:
        raise SystemExit("Demo records only go into a database on this computer, or into staging.")
    else:
        password = PASSWORD
    await open_pool()
    async with transaction() as db:
        if await db.val("select 1 from users where email = 'owner@demo.test'"):
            raise SystemExit("The demo records are already here.")
        versions = await db.val("select value from system_settings where key = 'legal_versions'")
    ids: dict[str, str] = {}
    async with httpx.AsyncClient(base_url=s.supabase_url, headers={"apikey": s.supabase_secret_key, "authorization": f"Bearer {s.supabase_secret_key}"}) as http:
        for email, name, _ in PEOPLE:
            ids[email.split("@")[0]] = await account(http, email, name, versions, password)
    now, today = datetime.now(UTC), date.today()
    async with transaction() as db:
        if s.environment == "local":  # the browser tests use it. Elsewhere it stays off until Profy opens it
            await db.run("update feature_flags set enabled = true where key = 'business_matching'")
        for email, name, role in PEOPLE:
            u = ids[email.split("@")[0]]
            await create_account(db, UUID(u), email, name, "ZA", False, versions)
            if role:
                await db.run("update users set account_kind = 'staff' where id = %(u)s", u=u)
                await db.insert("staff_roles", user_id=u, role_code=role)
                await db.insert("staff_profiles", "user_id", user_id=u, job_title=name.removeprefix("Demo "))
        sector = {r["code"]: r["id"] for r in await db.all("select id, code from sectors where parent_id is null")}
        region = {r["name"]: r["id"] for r in await db.all("select id, name from country_regions where country_code = 'ZA'")}
        src = {r["code"]: r["id"] for r in await db.all("select id, code from data_sources")}

        async def org(owner: str, name: str, slug: str, sectors: list[str], town: str, province: str, types: list[str], tagline: str, about: str, details: dict | None = None, **kw) -> str:
            o = (await db.insert("organisations", created_by=ids[owner], **({"kind": "registered", "supplies": True, "buys": True, "country_code": "ZA"} | kw), name=name))["id"]
            m = await db.insert("organisation_members", organisation_id=o, user_id=ids[owner])
            await db.run("insert into member_roles values (%(m)s, 'owner')", m=m["id"])
            for x in sectors:
                await db.run("insert into company_sectors (organisation_id, sector_id) values (%(o)s, %(s)s)", o=o, s=sector[x])
            await db.run("""insert into company_profiles (organisation_id, slug, published, tagline, description, company_types, city, region_id, size_range, languages, operating_countries, export_markets, sector_details, capacity, public_email, visibility)
                values (%(o)s, %(s)s, true, %(t)s, %(a)s, %(ct)s, %(c)s, %(r)s, '10-49', '{English}', '{ZA}', '{BW,NA}', %(d)s, 'Demo capacity: 500 units a month', 'hello@demo.test', '{"public_email": true}')
                on conflict (organisation_id) do update set slug = excluded.slug, published = true, tagline = excluded.tagline, description = excluded.description, company_types = excluded.company_types, city = excluded.city, region_id = excluded.region_id,
                size_range = excluded.size_range, sector_details = excluded.sector_details, operating_countries = excluded.operating_countries, export_markets = excluded.export_markets, capacity = excluded.capacity, public_email = excluded.public_email, visibility = excluded.visibility""",
                         o=o, s=slug, t=tagline, a=f"{about}\n\n{DEMO}", ct=types, c=town, r=region.get(province), d=details or {})
            await db.insert("company_offerings", organisation_id=o, kind="product", name=f"Demo product from {name.removeprefix('Demo ')}", description="A made-up product.")
            return o

        works = await org("owner", "Demo Furniture Works", "demo-furniture-works", ["manufacturing"], "Polokwane", "Limpopo", ["manufacturer"], "School desks and steel furniture, made in Limpopo", "We cut, weld and finish school and office furniture.", verification_level=2, verified_on=today, verification_expires_on=today + timedelta(days=300))
        if not await db.val("select 1 from subscriptions where organisation_id = %(o)s and status = 'active'", o=works):
            await db.insert("subscriptions", organisation_id=works, plan_code="business", note="Demo only", granted_by=ids["admin"])
        freight = await org("buyer", "Demo Coastal Freight", "demo-coastal-freight", ["logistics"], "Durban", "KwaZulu-Natal", ["logistics"], "Refrigerated and dry loads from Durban to Gauteng", "A small fleet that runs weekly routes.")
        await org("buyer", "Demo Valley Growers", "demo-valley-growers", ["agriculture"], "Tzaneen", "Limpopo", ["producer", "exporter"], "Avocados and citrus from forty small farms", "A growers' group that packs and exports together.")
        roads = await org("buyer", "Demo Road Builders", "demo-road-builders", ["construction"] if "construction" in sector else [], "Mthatha", "Eastern Cape", ["contractor"], "Gravel roads, culverts and drainage", "A small civil works team with its own grader.")
        trains = await org("buyer", "Demo Inland Rail", "demo-inland-rail", ["logistics"], "Kimberley", "Northern Cape", ["logistics"], "Bulk and container trains on the freight network", "A small private train company.")

        async def paper(org: str, code: str, details: str, applies: bool = True, confirmed: bool = True) -> None:
            seen = {"status": "confirmed", "source": "Made-up check for the demo", "note": "Confirmed for the demo", "confirmed_until": today + timedelta(days=200), "reviewed_by": ids["review"], "reviewed_at": now} if confirmed else {}
            await db.insert("transport_papers", organisation_id=org, requirement_code=code, applies=applies, details=f"Demo: {details}", number="DEMO-0000" if applies else None, created_by=ids["buyer"], **seen)

        async def carry(org: str, mode: str, title: str, text: str, start: tuple[str, str], end: tuple[str, str], goods: list[str], often: str, tonnes: int | None, price: int | None, unit: str | None, **kw) -> None:
            await db.insert("transport_services", organisation_id=org, mode=mode, title=title, description=f"{text}\n\n{DEMO}", from_place=start[0], from_country=start[1], to_place=end[0], to_country=end[1], goods=goods, frequency=often, max_load_tonnes=tonnes, price_from=price, currency="ZAR", price_unit=unit, carried_by="own", promised_at=now, promised_by=ids["buyer"], created_by=ids["buyer"], **kw)

        for code, details in {"za_operator": "Eight trucks, each with an operator card.", "za_drivers": "Eleven drivers. We check every permit each month.", "za_council": "Registered with the council.", "za_injury": "Letter of good standing for this year."}.items():
            await paper(freight, code, details)
        await paper(freight, "za_border", "Permit for Botswana.", confirmed=False)
        for code, details in {"za_rail_permit": "Permit to run freight trains.", "za_rail_access": "Access contract with the owner of the track.", "za_injury": "Letter of good standing for this year."}.items():
            await paper(trains, code, details)
        await paper(trains, "za_rail_labour", "No agreement covers our workers yet. We follow the basic law on hours and pay.", applies=False)
        await carry(freight, "road", "Refrigerated loads, Durban to Johannesburg", "Three trips a week with cold trailers. We load at the port or at your cold store, and send the temperature record after each trip.", ("Durban", "ZA"), ("Johannesburg", "ZA"), ["refrigerated", "general"], "weekly", 30, 18500, "load", both_ways=True, tracking=True, insured=True, vehicles="Five refrigerated trailers")
        await carry(freight, "road", "Containers from Durban harbour to Gaborone", "Import containers to Botswana, with customs papers prepared by your agent.", ("Durban", "ZA"), ("Gaborone", "BW"), ["containers"], "on_request", 28, None, None)
        await carry(trains, "rail", "Bulk trains, Kimberley to Gqeberha", "Ore, grain and containers by train, on fixed days. We arrange the trucks at both ends with registered partners.", ("Kimberley", "ZA"), ("Gqeberha", "ZA"), ["bulk", "containers"], "weekly", 4000, None, None, vehicles="Two locomotives and sixty wagons")
        sky = await org("buyer", "Demo Highveld Air Cargo", "demo-highveld-air-cargo", ["logistics"], "Kempton Park", "Gauteng", ["logistics"], "Air cargo from Johannesburg to the rest of Africa", "A small cargo airline with two aircraft.")
        ships = await org("buyer", "Demo Two Oceans Shipping", "demo-two-oceans-shipping", ["logistics"], "Cape Town", "Western Cape", ["logistics"], "Container ships along the coast of Africa", "A small shipping line with one ship.")
        gate = await org("buyer", "Demo Gateway Forwarding", "demo-gateway-forwarding", ["logistics"], "Durban", "KwaZulu-Natal", ["logistics"], "Forwarding, customs clearing and storage at the harbour", "A team that brings goods in and sends them out.")
        for who, papers in {sky: {"za_air_licence": "Licence for flights with cargo.", "za_air_international": "Licence for cargo flights in Africa.", "za_air_certificate": "Certificate for cargo flights.", "za_air_cargo": "A regulated agent screens our cargo.", "za_air_reports": "Registered as an air carrier.", "za_air_labour": "Agreement with the union of our workers.", "za_injury": "Letter for this year."},
                            ships: {"za_ship": "One ship, with valid certificates.", "za_crew": "Every seafarer has an agreement.", "za_sea_reports": "Registered as a sea carrier.", "za_injury": "Letter for this year."},
                            gate: {"za_forwarding": "Registered as a forwarder.", "za_forwarding_clearing": "We hold our own licence.", "za_clearing": "Licence for this year.", "za_storage": "Licence for one warehouse.", "za_injury": "Letter for this year."}}.items():
            for code, details in papers.items():
                await paper(who, code, details)
        harbour = ("Durban harbour", "ZA")
        await carry(sky, "air", "Air cargo, Johannesburg to Nairobi", "Fresh food, medicine and parts on fixed days. We help you with the air waybill and the screening.", ("Johannesburg", "ZA"), ("Nairobi", "KE"), ["general", "refrigerated"], "weekly", 18, 42, "kilogram", vehicles="Two cargo aircraft", tracking=True)
        await carry(sky, "air", "Charter flights from Lanseria", "A whole aircraft for urgent parts, or for a team that must reach a site.", ("Lanseria", "ZA"), ("Upington", "ZA"), ["general", "people"], "on_request", 2, None, None, vehicles="One aircraft with nine seats")
        await carry(ships, "sea", "Containers, Cape Town to Mombasa", "Full and shared containers, with a stop in Beira and Dar es Salaam.", ("Cape Town", "ZA"), ("Mombasa", "KE"), ["containers", "refrigerated"], "monthly", 9000, None, None, through=["MZ", "TZ"], vehicles="One container ship, 700 containers", both_ways=True)
        await carry(gate, "forwarding", "Forwarding by sea and air", "We book the ship or aircraft, prepare the papers and follow the goods to your door.", harbour, harbour, ["general", "containers"], "on_request", 500, None, None, through=["CN", "KE", "ZM"], tracking=True)
        await carry(gate, "clearing", "Customs clearing in Durban", "We prepare the declaration, pay the duty for you against the official document, and tell you when the goods are released.", harbour, harbour, [], "on_request", None, 1850, "declaration")
        await carry(gate, "storage", "Warehouse beside the harbour", "Dry storage by the pallet, also for goods that wait for customs.", harbour, harbour, ["general", "containers"], "on_request", 3000, 95, "pallet each month", vehicles="4,000 m² of dry space")
        growers = await db.val("select organisation_id from company_profiles where slug = 'demo-valley-growers'")

        async def grow(kind: str, name: str, text: str, quantity: int, unit: str, often: str, start: int, end: int, price: float | None, price_unit: str | None, **kw) -> None:
            await db.insert("farm_produce", organisation_id=growers, kind=kind, name=name, description=f"{text}\n\n{DEMO}", quantity=quantity, unit=unit, how_often=often, available_from=today + timedelta(days=start), available_until=today + timedelta(days=end), price_from=price, currency="ZAR" if price else None, price_unit=price_unit,
                            country_code="ZA", promised_at=now, promised_by=ids["buyer"], created_by=ids["buyer"], **({"town": "Tzaneen", "region_id": region.get("Limpopo"), "handover": "both"} | kw))

        await db.insert("farm_papers", organisation_id=growers, requirement_code="za_farm_mark", details="Demo: our mark is registered.", number="DEMO-0000", created_by=ids["buyer"], status="confirmed", source="Made-up check for the demo", note="Confirmed for the demo", confirmed_until=today + timedelta(days=200), reviewed_by=ids["review"], reviewed_at=now)
        await db.insert("farm_papers", organisation_id=growers, requirement_code="za_farm_premises", details="Demo: certificate for our packing kitchen.", number="DEMO-0000", created_by=ids["buyer"])
        await grow("fruit", "Hass avocados", "Picked by hand and sorted by size. Forty small farms fill one order together.", 20, "tonne", "monthly", 0, 90, 24, "kg", quality="class_1", pack="4 kg cartons", cold_store=True, several_farms=True, exports_to=["BW", "NA"])
        await grow("vegetables", "Spinach", "Cut and tied in the morning.", 400, "bunch", "weekly", 0, 60, 12, "bunch", quality="class_1", handover="collect")
        await grow("vegetables", "Butternut", "Dry and hard, ready for storage.", 600, "bag", "once", 21, 80, None, None, quality="unclassified", pack="10 kg bags")
        await grow("eggs", "Large eggs", "Sorted and packed on the farm.", 150, "tray", "weekly", 0, 120, 75, "tray", pack="30 eggs in a tray", handover="deliver")
        await grow("livestock", "Bonsmara heifers", "Eighteen months old, raised on the farm.", 12, "head", "once", 0, 30, None, None, healthy_at=now, handover="collect")
        await grow("processed", "Mango atchar", "Made in our own kitchen. This one waits for a paper, so buyers do not see it.", 200, "each", "monthly", 0, 120, 48, "jar", pack="800 g jars")
        pumps = await org("buyer", "Demo Clear Water Works", "demo-clear-water-works", ["water"], "Polokwane", "Limpopo", ["contractor"], "Boreholes, pumps and tanks for villages and schools", "We drill, fit solar pumps and train people to look after them.", {"water_work": ["Borehole drilling", "Pumps", "Rainwater tanks"]})
        await db.insert("company_offerings", organisation_id=pumps, kind="product", name="Demo solar borehole pump", description=f"Lifts water from 80 metres with four panels.\n\n{DEMO}", sector_id=sector["water"], condition="new", made_in="ZA", price_from=28500, currency="ZAR", price_unit="set")
        beds = await org("buyer", "Demo Clinic Supplies", "demo-clinic-supplies", ["health"], "Bloemfontein", "Free State", ["manufacturer"], "Beds, screens and trolleys for clinics", "We make steel furniture for clinics.", {"health_work": ["Hospital supplies"], "sahpra_licence": "DEMO-0000"})
        for name, about, seen in (("Demo clinic bed", "Steel bed with wheels and side rails.", True), ("Demo examination trolley", "This one waits for a person, so buyers do not see it.", False)):
            await db.insert("company_offerings", organisation_id=beds, kind="product", name=name, description=f"{about}\n\n{DEMO}", sector_id=sector["health"], condition="new", made_in="ZA", **({"review_status": "approved", "reviewed_by": ids["review"], "reviewed_at": now} if seen else {"review_status": "waiting"}))

        # Mining, oil and gas: one company with everything confirmed, and one that still waits for a gas paper.
        ridge = await org("buyer", "Demo Ridge Minerals", "demo-ridge-minerals", ["mining"], "Emalahleni", "Mpumalanga", ["mining"], "Coal and chrome with a test report for every batch", "A small trading and crushing company.")
        fuels = await org("buyer", "Demo Savanna Fuels", "demo-savanna-fuels", ["oil_gas"], "Polokwane", "Limpopo", ["oil_gas"], "Diesel and gas brought to farms, sites and kitchens", "A small family fuel company.")

        async def dig(org: str, activity: str, title: str, text: str, offers: list[str], place: str, province: str, looked: bool = True, **kw) -> None:
            a = await db.insert("extractives_adverts", organisation_id=org, activity=activity, title=title, description=f"{text}\n\n{DEMO}", offers=offers, place=place, region_id=region.get(province), promised_at=now, promised_by=ids["buyer"], created_by=ids["buyer"], **kw)
            if looked:
                await db.run("update extractives_adverts set review_status = 'approved', review_note = 'Looked at for the demo', reviewed_by = %(u)s, reviewed_at = now() where id = %(a)s", a=a["id"], u=ids["review"])

        for who, codes in ((ridge, ("ext_source", "ext_injury", "ext_workers")), (fuels, ("ext_wholesale", "ext_fuel_source", "ext_injury"))):
            for code in codes:
                await db.insert("extractives_papers", organisation_id=who, requirement_code=code, details="Demo: see the number on the paper.", number="DEMO-0000", created_by=ids["buyer"], status="confirmed", source="Made-up check for the demo", note="Confirmed for the demo", confirmed_until=today + timedelta(days=200), reviewed_by=ids["review"], reviewed_at=now)
        await db.insert("extractives_papers", organisation_id=fuels, requirement_code="ext_gas_storage", details="Demo: certificate for our gas store.", number="DEMO-0000", created_by=ids["buyer"])
        await dig(ridge, "traded_minerals", "Washed coal for boilers", "Washed and screened peas, loaded from Monday to Saturday. You get the test report of the batch before you pay.", ["coal"], "Emalahleni", "Mpumalanga", grade="Heat value 26, ash 14%", tested_by="Made-up laboratory, this month", monthly_volume=4000, volume_unit="tonnes", minimum_order="One truck, 34 tonnes", delivery="both", price_from=1150, currency="ZAR", price_unit="tonne")
        await dig(ridge, "traded_minerals", "Chrome concentrate", "From one mine, with the papers of its mining right for each load.", ["chrome"], "Rustenburg", "North West", grade="Chrome 42%, moisture 6%", monthly_volume=1500, volume_unit="tonnes", delivery="collect")
        await dig(ridge, "mining_services", "Crushing and screening at your site", "A mobile crusher with a trained crew of eight. We bring our own water truck.", ["crushing_screening", "contract_mining"], "Emalahleni", "Mpumalanga", price_from=68, currency="ZAR", price_unit="tonne")
        await dig(fuels, "fuel_bulk", "Diesel for farms and building sites", "Diesel with 50 parts of sulphur, measured by the meter on our truck. You may take a sample before we pump.", ["diesel"], "Polokwane", "Limpopo", monthly_volume=300000, volume_unit="litres", minimum_order="1 500 litres", delivery="delivered")
        await dig(fuels, "lpg", "Gas in cylinders of 19 and 48 kg", "This one waits for a paper, so buyers do not see it.", ["lpg"], "Polokwane", "Limpopo", looked=False, delivery="delivered")
        bank = await org("bank", "Demo Community Bank", "demo-community-bank", ["finance_services"], "Johannesburg", "Gauteng", ["professional_services"], "Teaching people how money works", "A made-up bank.", kind="institution", institution_type="bank", institution_status="approved", official_url="https://demo.test")
        city = await org("city", "Demo City Municipality", "demo-city-municipality", ["government"] if "government" in sector else [], "Demo City", "Eastern Cape", [], "A made-up municipality", "Used to show how an official body shares its notices.", kind="institution", institution_type="government", institution_status="approved", official_url="https://demo.test", publisher_domains=["demo.test"], publisher_until=today + timedelta(days=365), publisher_set_by=ids["admin"], publisher_evidence="Demo only", supplies=False)

        async def opp(title: str, category: str, kind: str, buyer: str, days: float | None, text: str, sectors: list[str] = [], status: str = "verified_active", details: dict | None = None, province: str | None = None, **kw) -> None:  # noqa: B006
            r = await db.insert("opportunities", title=f"Demo: {title}", category=category, type=kind, buyer_name=buyer, country_code="ZA", closes_at=now + timedelta(days=days) if days else None, description=f"{text}\n\n{DEMO}", status=status, details=details or {}, region_id=region.get(province or ""),
                                source_url="https://demo.test/notice", published_on=today - timedelta(days=3), created_by=ids["research"], last_checked_at=now, first_published_at=now,
                                **({"source_id": src["official_site"], "confidence": "high"} | kw), **({"verified_at": now, "verified_by": ids["review"]} if status == "verified_active" else {}))
            for x in sectors:
                await db.run("insert into opportunity_sectors (opportunity_id, sector_id) values (%(o)s, %(s)s)", o=r["id"], s=sector[x])

        await opp("Supply and delivery of 1,200 school desks", "procurement", "tender", "Demo Department of Education", 18, "Desks for twelve primary schools.", ["manufacturing"], province="Limpopo", procurement_class="goods", value_min=900000, value_max=1400000, currency="ZAR", eligibility="Registered businesses with a valid tax status.", submission_method="Tender box", submission_instructions="Place the signed bid in the tender box named in the notice.")
        await opp("Transport of medical supplies between clinics", "procurement", "quotation", "Demo District Health Office", 5, "Weekly delivery to nine clinics, with cold storage.", ["logistics"], province="KwaZulu-Natal", procurement_class="services")
        await opp("Repairs to a rural access road", "procurement", "tender", "Demo City Municipality", 26, "Four kilometres of gravel road.", ["construction"] if "construction" in sector else [], province="Eastern Cape", procurement_class="works", source_id=src["official"], official=True, submitted_by_org=city)
        await opp("Three boreholes with solar pumps for village schools", "procurement", "tender", "Demo City Municipality", 16, "Drill, test and equip three boreholes, and train two caretakers at each school.", ["water"], province="Eastern Cape", procurement_class="works")
        await opp("Clean water start-up grant", "funding", "grant", "Demo Enterprise Fund", 28, "For small companies that bring safe water to homes.", ["water"], value_max=200000, currency="ZAR")
        await opp("Seed grant for first-time business owners", "funding", "grant", "Demo Enterprise Fund", 40, "Up to R50,000 for tools and stock.", [], for_groups=["youth", "first_business"], value_max=50000, currency="ZAR", eligibility="People aged 18 to 35 who own a new business.")
        await opp("Engineering bursary for 2027", "funding", "scholarship", "Demo Skills Trust", 33, "Fees, books and a monthly allowance.", [], for_groups=["youth"])
        await opp("Twelve-month retail learnership", "work", "learnership", "Demo Stores", 12, "Learn at a store near you while you earn an allowance.", [], details={"pay": "training"}, for_groups=["youth"])
        await opp("Food business accelerator", "support_programme", "accelerator", "Demo Growth Hub", 21, "Ten weeks of coaching for small food makers.", ["agriculture"])
        await opp("Buyer looking for 20 tonnes of avocados a month", "trade", "buyer_request", "Demo Fresh Imports", 15, "Export quality, packed in 4 kg cartons.", ["agriculture"])
        await opp("New community market and cold store", "community_project", "infrastructure", "Demo City Municipality", None, "A market for eighty traders, with shared cold storage.", ["agriculture"], details={"stage": "funded"}, province="Eastern Cape")
        await opp("Imported notice waiting for a check", "procurement", "tender", "Demo Water Board", 9, "Supply of pipes and fittings.", ["manufacturing"], status="unverified_lead", source_id=src["etenders_za"], confidence="unknown")

        fund = await db.insert("investor_profiles", slug="demo-ubuntu-ventures", name="Demo Ubuntu Ventures", kind="fund", user_id=ids["fund"], created_by=ids["fund"], about=f"We back small manufacturers and farms with patient money.\n\n{DEMO}", offers="Money, a mentor and introductions to buyers.", how_to_apply="Publish your case, then send us a contact request.",
                               instruments=["equity", "revenue_share"], stages=["trading", "growing"], country_codes=["ZA"], sector_ids=[sector["manufacturing"], sector["agriculture"]], amount_min=500000, amount_max=5000000, audience="public", published=True, checked_on=today, check_expires_on=today + timedelta(days=300), understood_risks_at=now)
        c = await db.insert("campaigns", organisation_id=bank, slug="demo-know-your-money", title="Demo: Know your money", summary="Four short lessons on budgets, saving, debt and bank charges.", topic="money", country_code="ZA", starts_on=today, ends_on=today + timedelta(days=60), status="live", reviewed_by=ids["editor"], reviewed_at=now, created_by=ids["bank"], audience="Anyone who earns or trades")
        for i, (t, b) in enumerate([("Write a one-page budget", "List what comes in. List what goes out. The gap tells you what to do next."), ("Keep business money apart", "Use a separate account from the first sale, even when the amounts are small."), ("What a loan really costs", "Add every fee to the interest, then compare the total you repay.")]):
            await db.insert("campaign_parts", campaign_id=c["id"], kind="lesson", title=t, body=b, minutes=4, sort=i)
        for org_, who, kind, title, summary, body, kw in [
            (works, "owner", "tutorial", "How to price what you make", "Three steps to a price that covers your costs and pays you.", "## 1. Add up the material\n\nWrite down everything you use for one item, also screws, paint and packaging.\n\n## 2. Add your time and running costs\n\nCount the hours, and a share of rent, power and transport.\n\n## 3. Add your profit\n\n- Look at what others ask for the same quality.\n- Leave room for a discount on large orders.", {"topic": "business", "minutes": 4}),
            (works, "owner", "update", "Our second workshop is open", "We can now make 800 desks a month.", "Visit us on any weekday.", {"topic": "business", "promotes": True}),
            (bank, "bank", "news", "New rules for small business accounts", "What a made-up notice says, in plain words.", "This demo item shows how news links to where it comes from.", {"topic": "banking", "source_url": "https://demo.test/news"})]:
            await db.insert("stories", organisation_id=org_, slug="demo-" + title.lower().replace(" ", "-"), kind=kind, title=f"Demo: {title}", summary=summary, body=f"{body}\n\n{DEMO}", status="live", published_at=now, reviewed_by=ids["review"], reviewed_at=now, created_by=ids[who], **kw)
        # Jobs at three moments: waiting for the client, running, and finished with a public page.
        async def job(title: str, kind: str, by: str, who: str, client: str, client_name: str, status: str, begin: int, due: int, events: list[tuple[str, str, str | None, int]], **kw) -> str:
            p = await db.insert("projects", origin="direct", contractor_org=by, client_org=client, client_name=client_name, kind=kind, title=f"Demo: {title}", description=DEMO, country_code="ZA", status=status, created_by=ids[who], rules_accepted_at=now, rules_accepted_by=ids[who], rules_version="draft-1",
                                starts_at=now + timedelta(days=begin), due_at=now + timedelta(days=due), first_due_at=now + timedelta(days=due), started_at=now + timedelta(days=begin), created_at=now + timedelta(days=begin - 9), **kw)
            for k, side, note, day in [("won", "contractor", None, begin - 9), ("dates_agreed", "client", None, begin - 5), ("started", "contractor", None, begin), *events]:
                await db.insert("project_events", project_id=p["id"], kind=k, side=side, note=note, data={"progress": 60} if k == "news" else None, created_at=now + timedelta(days=day))
            return p["id"]
        await job("Forty tables for the packing shed", "goods", works, "owner", growers, "Demo Valley Growers", "in_progress", -12, 9, [("news", "contractor", "Twenty-four tables are welded and painted.", -4)], progress=60, last_update_at=now - timedelta(days=4), value=88000, currency="ZAR", place="Tzaneen")
        await job("Gravel access road, section one", "works", roads, "buyer", city, "Demo City Municipality", "checking", -50, 3, [("finish_sent", "contractor", "Two kilometres graded, with four culverts.", -1)], progress=100, finished_at=now - timedelta(days=1), finish_sent_at=now - timedelta(days=1), proof_note="Two kilometres graded and compacted, with four culverts. Handed over on site.", proof_reference="DEMO-CC-1", place="Demo City")
        done = await job("Desks for six classrooms", "goods", works, "owner", city, "Demo City Municipality", "completed", -70, -30, [("finish_sent", "contractor", "All desks delivered.", -34), ("confirmed", "client", "Good work, on time.", -32)], progress=100, finished_at=now - timedelta(days=34), finish_sent_at=now - timedelta(days=34), completed_at=now - timedelta(days=32), completed_by="client", client_may_be_named=True, proof_note="Two hundred and forty desks delivered to six classrooms and signed for.", proof_reference="DEMO-DN-7", place="Demo City")
        for org_, who, kind, stage, title, summary, kw in [
            (works, "owner", "delivery", "completed", "Desks for six classrooms", "Two hundred and forty steel and wood desks, made in our workshop and put in place.", {"project_id": done, "client_name": "Demo City Municipality", "client_agreed": True, "place": "Demo City", "started_on": today - timedelta(days=70), "finished_on": today - timedelta(days=34)}),
            (works, "owner", "factory", "site", "Our workshop in Polokwane", "Cutting, welding and a paint line under one roof, with room for 800 desks a month.", {"place": "Polokwane"}),
            (roads, "buyer", "road", "under_way", "Gravel access road under construction", "Grading, base layers and culverts on a rural access road.", {"place": "Demo City", "started_on": today - timedelta(days=50)})]:
            await db.insert("showcases", organisation_id=org_, slug="demo-" + title.lower().replace(" ", "-"), kind=kind, stage=stage, title=f"Demo: {title}", summary=f"{summary}\n\n{DEMO}", country_code="ZA", status="live", published_at=now, reviewed_by=ids["review"], reviewed_at=now, created_by=ids[who], **kw)
        # A buyer looks for a machine: African makers come first, then a seller from abroad who passed every step.
        for name, about, price, unit in [("Demo maize mill, 500 kg an hour", "A hammer mill made and repaired in Limpopo.", 38000, "each"), ("Demo steel school desk", "A welded double desk with a wooden top.", 950, "each")]:
            await db.insert("company_offerings", organisation_id=works, kind="product", name=name, description=f"{about}\n\n{DEMO}", sector_id=sector["manufacturing"], condition="new", made_in="ZA", price_from=price, currency="ZAR", price_unit=unit, delivers_to=["ZA", "BW", "NA", "ZM", "KE", "AO"], origin_proof=["SADC"])
        mills = await org("seller", "Demo Global Mills", "demo-global-mills", ["manufacturing", "agriculture"], "Pune", "", ["manufacturer", "exporter"], "Milling machines for grain, made in a made-up factory", "We make small and medium mills.",
                          country_code="IN", international=True, buys=False, registration_number="DEMO-0001", official_url="https://demo.test/mills", verification_level=2, verified_on=today, verification_expires_on=today + timedelta(days=365))
        await db.run("delete from company_offerings where organisation_id = %(o)s", o=mills)
        await db.run("update company_profiles set operating_countries = '{}', export_markets = '{ZA,ZM,KE}' where organisation_id = %(o)s", o=mills)
        check = await db.insert("verification_cases", organisation_id=mills, level=2, status="approved", requested_by=ids["seller"], reason_code="evidence_sufficient", decided_by=ids["review"], decided_at=now, expires_on=today + timedelta(days=365))
        for k, what in [("company_register", "Company registration"), ("identity", "The people in charge"), ("address", "Factory address"), ("sanctions", "Sanctions lists")]:
            await db.insert("verification_checks", case_id=check["id"], check_type=k, what_was_checked=what, method="Demo only, nothing was checked", result="confirmed", checked_by=ids["review"])
        await db.insert("subscriptions", organisation_id=mills, plan_code="international", note="Demo only", granted_by=ids["admin"])
        machine = {"organisation_id": mills, "kind": "product", "sector_id": sector["manufacturing"], "category": "Maize mill", "made_in": "IN", "currency": "USD", "price_unit": "each", "delivers_to": ["ZA", "ZM", "KE"], "lawful": True}
        await db.insert("company_offerings", name="Demo maize mill, 2 tonnes an hour", description=f"Electric hammer mill with a steel frame. 380 volt, 37 kW.\n\n{DEMO}", condition="new", price_from=4200, minimum_order="1 machine", lead_time_days=45, delivery_terms="CIF", hs_code="843780", warranty="12 months on parts",
                        after_sales="Spare parts are sent from the factory. There is no repair partner in Africa yet.", review_status="approved", review_note="Demo only", reviewed_by=ids["admin"], reviewed_at=now, **machine)
        await db.insert("company_offerings", name="Demo rebuilt maize sheller", description=f"Rebuilt sheller with new bearings.\n\n{DEMO}", condition="refurbished", price_from=900, delivery_terms="FOB", review_status="waiting", **machine)
        r = await db.insert("rfqs", organisation_id=works, title="Demo: 300 sheets of 1.6 mm steel", description=f"Cold rolled sheet for desk frames.\n\n{DEMO}", visibility="public", country_code="ZA", currency="ZAR", closes_at=now + timedelta(days=9), status="open", created_by=ids["owner"], delivery="supplier_delivers", delivery_location="Polokwane")
        await db.insert("rfq_items", rfq_id=r["id"], description="Steel sheet 1.6 mm, 1225 by 2450", quantity=300, unit="sheet")
        await db.insert("events", organisation_id=bank, title="Demo: Ask a banker, live", kind="webinar", description=f"Bring your questions about business accounts.\n\n{DEMO}", starts_at=now + timedelta(days=8), ends_at=now + timedelta(days=8, hours=1), status="published", created_by=ids["bank"], country_code="ZA")
        await db.insert("offices", name="Demo Southern Africa office", slug="demo-southern-africa", region="Southern Africa", country_code="ZA", city="Johannesburg", covers=["ZA"], status="open", is_public=True, hours="Monday to Friday, 08:00 to 16:30")
        head = await db.insert("offices", name="Demo Head office", slug="demo-head-office", kind="head_office", region="Head office", country_code="ZA", city="Johannesburg", covers=["ZA"], status="open")
        await db.run("update offices set parent_id = %(h)s where slug = 'demo-southern-africa'", h=head["id"])
        south = await db.val("select id from offices where slug = 'demo-southern-africa'")
        await db.run("update staff_profiles set office_id = %(o)s where user_id = %(u)s", o=south, u=ids["support"])
        for who, kind, subject, words, extra in [
            ("owner", "company_check", "How long does the company check take?", "I asked for level two last week. How long does it take?", {}), ("buyer", "listing", "The closing date looks wrong", "The notice says Friday, the municipality told me Thursday.", {}),
            ("youth", "account", "I changed my phone", "My code app was on my old phone. How do I sign in?", {"priority": "high"}), ("bank", "billing", "Yearly price for ten people", "Can we pay once a year, and what does it cost for ten people?", {})]:
            t = await db.insert("support_tickets", "id", user_id=ids[who], name=next(n for e, n, _ in PEOPLE if e.startswith(f"{who}@")), email=f"{who}@demo.test", category=kind, subject=f"Demo: {subject}", country_code="ZA", office_id=south, first_reply_due=now + timedelta(hours=6), **extra)
            await db.insert("support_messages", ticket_id=t["id"], side="member", author_id=ids[who], body=words)
            if kind == "company_check":
                await db.insert("support_messages", ticket_id=t["id"], side="staff", author_id=ids["support"], body="Thank you for writing. We check against the official register first, which takes about three working days.")
                await db.insert("support_messages", ticket_id=t["id"], side="staff", author_id=ids["support"], internal=True, body="The register was offline on Monday. Look again tomorrow.")
                await db.run("update support_tickets set status = 'waiting', first_replied_at = now(), last_staff_at = now(), customer_told_at = now(), assigned_to = %(u)s where id = %(t)s", u=ids["support"], t=t["id"])
        # Invoices need company details. These are plainly made up: no such company, bank or account exists.
        await db.run("""update billing_details set legal_name = 'Demo Company (made up)', registration_number = '0000/000000/00', address = E'1 Demo Street\nJohannesburg\n2000', email = 'accounts@demo.test',
            bank_name = 'Demo Bank', bank_account_name = 'Demo Company', bank_account_number = '000000000', bank_branch_code = '000000', note = 'This is a made-up demo record. Do not pay it.'""")
        await db.run("update system_settings set value = value || '{\"vat\": \"not_registered\"}' where key = 'pricing'")
        await db.insert("billing_profiles", organisation_id=works, name="Demo Furniture Works", address="14 Demo Road\nPolokwane\n0699", email="accounts@demo.test", reference="PO-104")
        for text, price, paid in (("Business plan, one month", 39900, True), ("Business plan, one month", 39900, False), ("Business plan, one year", 399000, None)):
            i = await db.insert("invoices", organisation_id=works, currency="ZAR", created_by=ids["money"], lines=invoices.lines_json([{"description": f"Demo: {text}", "quantity": 1, "unit_minor": price, "amount_minor": price}]))
            if paid is not None:
                await invoices.issue(db, i["id"], UUID(ids["money"]))
            if paid:
                await invoices.mark_paid(db, i["id"], invoices.today(), "bank_transfer", "Demo", UUID(ids["money"]))
        # The same merchant invoices its own clients: one of them is on Afrivexis, through a finished job.
        await db.insert("sales_details", "organisation_id", organisation_id=works, legal_name="Demo Furniture Works (made up)", registration_number="0000/000000/00", address="14 Demo Road\nPolokwane\n0699", email="accounts@demo.test", vat_registered=True, vat_number="4000000000", prices_include_vat=False,
                        bank_name="Demo Bank", bank_account_name="Demo Furniture Works", bank_account_number="000000000", bank_branch_code="000000", note="This is a made-up demo record. Do not pay it.")
        school = (await db.insert("sales_clients", organisation_id=works, name="Demo Primary School", email="school@demo.test", address="2 School Lane\nPolokwane\n0699"))["id"]
        council = (await db.insert("sales_clients", organisation_id=works, name="Demo City Municipality", email="city@demo.test", address="1 Civic Square\nDemo City"))["id"]
        for client, job, words, paid in ((council, done, [("Demo: school desk, steel and wood", "240", 69500, "standard"), ("Demo: delivery and fitting", "1", 850000, "standard")], 5_000_000), (school, None, [("Demo: reading table", "6", 129900, "standard")], None), (school, None, [("Demo: repair of chairs", "3.5", 32000, "standard"), ("Demo: donated school books, zero-rated", "1", 45000, "zero")], 0)):
            i = await db.insert("sales_invoices", organisation_id=works, client_id=client, project_id=job, client_org=city if job else None, currency="ZAR", created_by=ids["owner"], reference="PO-2218" if job else None, lines=invoices.lines_json([sales.line(w, Decimal(q), price, v) for w, q, price, v in words]))
            if paid is not None:
                await sales.issue(db, i["id"], UUID(ids["owner"]), email=False)
            if paid:
                await db.insert("sales_payments", invoice_id=i["id"], organisation_id=works, paid_on=invoices.today(), amount_minor=paid, how="bank_transfer", reference="Demo deposit", created_by=ids["owner"])
                await sales.settle(db, i["id"])
        # The news feed: one headline is live, one waits for a second person, and the youth account follows two merchants.
        for title, why, live in (("Demo: New cold store opens near the border", "Farmers may keep fruit fresh for longer before it crosses the border.", True), ("Demo: Port adds a night shift", "Containers may move faster after sunset.", False)):
            await db.insert("headlines", title=title, source_name="Demo Newspaper", url=f"https://example.org/{'cold-store' if live else 'port'}", why=f"{why} {DEMO}", country_code="ZA", happened_on=today, created_by=ids["research"], **({"status": "live", "published_by": ids["admin"], "published_at": now} if live else {}))
        for merchant in (works, growers):
            await db.insert("follows", "organisation_id", user_id=ids["youth"], organisation_id=merchant)
        assert fund
    await feed.notice_offers()
    await close_pool()
    print("Demo records added. Every demo account uses", "the secret in DEMO_PASSWORD" if s.environment == "staging" else f"the password: {PASSWORD}")
    print("\n".join(e for e, _, _ in PEOPLE))


if __name__ == "__main__":
    asyncio.run(main())

"""The rules, without a database."""
import json
from datetime import date
from pathlib import Path

import pytest

from match_worker import rules
from match_worker.words import Reader

SAME = {"fertilizer": "fertiliser", "fertilizers": "fertiliser", "engrais": "fertiliser", "mbolea": "fertiliser", "npk": "fertiliser", "maïs": "maize", "cattle feed": "animal_feed", "animal feed": "animal_feed", "cold room": "cold_storage", "transport": "freight"}
READ = Reader(SAME)
TODAY = date(2026, 12, 27)
AROUND = rules.Around({"farming": "agriculture", "agri_inputs": "agriculture", "freight": "logistics", "ict": None}, {("agriculture", "logistics")}, {})


def need(title="Fertiliser", country="NG", kind="product", org="buyer", sectors=("agri_inputs",), from_country=None, **facts):
    r = READ.read(title)
    return rules.Need(kind, org, country, from_country, r.names, r.terms, r.head, sectors, facts)


def offer(name="NPK fertilizer 50 kg bags", text="", country="ZA", kind="product", org="seller", sectors=("agri_inputs",), reach=("NG", "ZA"), **facts):
    r = READ.read(name, text)
    return rules.Offer(kind, org, country, r.names, r.terms, r.head, sectors, reach, not reach, {"name": name, **facts})


def compare(n, o, around=AROUND):
    return rules.compare(n, o, around, TODAY)


def why(r, what):
    return next((x for x in r.reasons if x["what"] == what), None)


def test_a_farmer_in_nigeria_meets_a_fertiliser_company_in_south_africa():
    r = compare(need(amount=20, unit="tonne", needed_by="2027-03-01"), offer(minimum_order="10 tonnes", lead_time_days=21))
    assert r.closeness == "close" and r.points == 40 + 20 + 15 + 8 + 5
    assert {x["what"]: x["fits"] for x in r.reasons} == {"item": "yes", "reach": "yes", "industry": "yes", "amount": "yes", "date": "yes"}


@pytest.mark.parametrize("title", ["Engrais", "mbolea", "Fertilizers for maize", "20 tonnes of fertiliser", "Urgently need fertilizer, delivered monthly"])
def test_other_words_and_languages_mean_the_same(title):
    assert compare(need(title), offer()).closeness == "close"


@pytest.mark.parametrize("wants,has", [("Cattle", "Cattle feed"), ("Fertiliser for maize", "White maize"), ("Cattle feed", "Poultry vaccines"), ("Office chairs", "Chair repair machine"), ("Solar pump", "Solar geyser")])
def test_a_shared_word_is_not_enough(wants, has):
    r = compare(need(wants, sectors=()), offer(has, sectors=()))
    assert r is None or r.closeness == "look"


def test_a_seller_who_forgot_the_countries_is_worth_a_look_and_never_more():
    bare = compare(need(sectors=()), offer(reach=(), sectors=()))
    assert bare and bare.closeness == "look"
    full = compare(need(amount=20, unit="tonne"), offer(reach=(), minimum_order="10 tonnes"))
    assert full and full.closeness == "look"


def test_how_near_a_seller_is_never_changes_the_points():
    here, africa, away = (compare(need(), offer(country=c, international=i)) for c, i in (("NG", False), ("ZA", False), ("CN", True)))
    assert [r.near for r in (here, africa, away)] == ["country", "africa", "abroad"] and africa.points == away.points
    assert compare(need(sectors=("farming",)), offer()).near == "africa"  # also between two industries


def test_everything_on_our_supply_lists_can_be_found():
    lists = json.loads((Path(__file__).parents[2] / "api" / "app" / "supply_lists.json").read_text("utf-8"))
    for title, kind, sector in {(t, "product" if k == "machine" else k, s) for x in lists for _, t, k, _, s in x["items"]}:
        r = compare(need(title, kind=kind, sectors=(sector,)), offer(title, kind=kind, sectors=(sector,)))
        assert r and r.closeness == "close", title


def test_hiring_a_machine_is_a_service_and_the_machine_is_what_counts():
    assert compare(need("Excavator hire", kind="service", sectors=("hire",)), offer("Excavators for rent", kind="service", sectors=("hire",))).closeness == "close"
    assert compare(need("Excavator hire", kind="service", sectors=()), offer("Car hire", kind="service", sectors=())) is None


def test_the_buyer_says_how_far_to_look():
    away, africa, here = offer(country="CN", international=True), offer(), offer(country="NG")
    assert [compare(need(look="africa"), o) is not None for o in (away, africa, here)] == [False, True, True]
    assert [compare(need(look="country"), o) is not None for o in (away, africa, here)] == [False, False, True]


def test_codes_and_numbers_are_not_words():
    assert READ.read("Fertiliser NPK x20b 50kg").names == ["fertiliser"]


def test_something_else_never_matches():
    assert compare(need("Fertiliser"), offer("Laptops")) is None


def test_a_country_that_is_not_served_stops_the_match():
    assert compare(need(country="KE"), offer(reach=("NG", "ZA"))) is None


def test_what_we_do_not_know_is_a_question_and_never_close():
    r = compare(need(), offer(reach=(), minimum_order="10 tonnes"))
    assert r.closeness == "look" and why(r, "reach")["fits"] == "unknown" and why(r, "amount")["label"] == "unknown"
    assert why(compare(need(), offer(reach=(), markets=["NG"])), "reach")["fits"] == "partly"


def test_home_country_counts_without_a_list():
    assert why(compare(need(country="ZA"), offer(reach=("NG",))), "reach")["fits"] == "yes"


def test_a_small_order_is_told_and_not_hidden():
    r = compare(need(amount=500, unit="kg"), offer(minimum_order="10 tonnes"))
    assert why(r, "amount")["fits"] == "partly" and "10 tonnes" in why(r, "amount")["text"]


def test_the_budget_is_for_the_buyer_only():
    facts = {"amount": 2, "unit": "tonne", "budget": 30000, "currency": "ZAR"}
    r = compare(need(**facts), offer(price_from=12, price_unit="per kg", currency="ZAR"))
    assert why(r, "price") == {"what": "price", "fits": "yes", "text": "The starting price fits your budget.", "label": "estimate", "side": "buyer"}
    assert why(compare(need(**facts), offer(price_from=20, price_unit="kg", currency="ZAR")), "price")["fits"] == "partly"
    assert why(compare(need(**facts), offer(price_from=12, price_unit="kg", currency="USD")), "price") is None  # we never guess a rate
    assert all("budget" not in x["text"] for x in r.reasons if x["side"] == "both")


def test_a_part_of_the_amount_is_a_part():
    r = compare(need("Maize", amount=20, unit="tonne"), offer("White maize", kind="produce", quantity=5000, unit="kg"))
    assert why(r, "amount")["fits"] == "partly"


def test_transport_needs_the_same_route():
    n = need("Move fertiliser", kind="transport", country="ZW", from_country="ZA")
    truck = {"kind": "transport", "reach": ("ZA", "ZW"), "sectors": ("freight",)}
    assert compare(n, offer("Johannesburg to Harare", from_country="ZA", to_country="ZW", **truck)).points >= 60
    assert compare(n, offer("Harare to Johannesburg", from_country="ZW", to_country="ZA", both_ways=True, **truck))
    assert compare(n, offer("Harare to Johannesburg", from_country="ZW", to_country="ZA", both_ways=False, **truck)) is None
    assert compare(n, offer("Fertiliser")) is None


def test_goals_help_a_little():
    goals = rules.Around(AROUND.parents, AROUND.links, {"seller": {"export": ["NG"]}})
    assert compare(need(), offer(), goals).points == compare(need(), offer()).points + 5


def test_nobody_matches_themselves():
    assert compare(need(org="x"), offer(org="x")) is None


@pytest.mark.parametrize("text,out", [("10 tonnes", ("kg", 10000)), ("from 1 500 kg", ("kg", 1500)), ("2,000 litres", ("l", 2000)), ("one truck", None), (None, None), ("5 bags", None)])
def test_amounts_in_words(text, out):
    assert rules.in_words(text) == out

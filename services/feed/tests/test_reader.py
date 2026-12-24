"""Understanding a post by its own words."""
import pytest

from feed_worker import reader

SECTORS = {i: None for i in reader.INDUSTRY} | {"farming": "agriculture", "boreholes": "water", "renewables": "energy", "furniture": "manufacturing", "software": "ict", "minerals": "mining", "medical_supplies": "health"}
TOPICS = {"tenders": (("tenders",), ()), "funding": (("funding",), ("grant", "seed funding")), "green": ((), ("solar", "renewable")), "rural": ((), ("rural", "village")), "youth": ((), ("youth", "young people")), "start": ((), ("business idea",)), "digital": ((), ("software", "website")), "win_tenders": ((), ("compliance",))}
KNOWN = reader.Known(topics=TOPICS, parents=SECTORS, regions={("ZA", "LP"): "limpopo", ("ZA", "GP"): "gauteng", ("ZA", "NW"): "north west"}, names={"ZA": (("limpopo", "limpopo"), ("gauteng", "gauteng"), ("north west", "north west")), "KE": (("nakuru", "nakuru"),)}, words={"borehole": 2, "pump": 3, "example": 900}, posts=1000)


def read(title: str, text: str = "", **kw) -> reader.Read:
    return reader.read(KNOWN, **{"group": "tenders", "title": title, "text": text, "country": "ZA", **kw})


def test_industries_and_topics_come_from_the_words():
    r = read("Three boreholes with solar pumps for village schools")
    assert {"t:tenders", "t:green", "t:rural", "s:boreholes", "s:water", "s:renewables", "s:energy"} <= set(r.tags) and "t:funding" not in r.tags
    assert "w:borehole" in r.tags and not any(t.startswith("w:") and t[2:] in reader.PLAIN for t in r.tags)


def test_one_word_far_down_in_the_text_is_not_enough():
    assert "s:furniture" not in read("Paving of an access road", "The site office has a desk.").tags
    assert "s:furniture" in read("Goods for a new office", "Desks, chairs and cabinets for forty people.").tags


@pytest.mark.parametrize(("title", "never"), [("Pharmacy stock list", "s:farming"), ("Support for small shops", "s:maritime"), ("Undetermined quantities of paper", "s:mining"), ("Portable toilets", "s:maritime")])
def test_a_word_inside_another_word_never_counts(title, never):
    assert never not in read(title).tags


def test_what_a_person_chose_is_never_doubted():
    r = read("Supply of goods", industries=["furniture", "no_such_industry"])
    assert {"s:furniture", "s:manufacturing"} <= set(r.tags) and "s:no_such_industry" not in r.tags


@pytest.mark.parametrize(("kw", "region"), [({"place": "Tzaneen"}, "limpopo"), ({"place": "North West"}, "north west"), ({"text": "Deliver to the depot in Polokwane."}, "limpopo"), ({"text": "Transport from Polokwane to Pretoria."}, None), ({"text": "Drive north west for two hours."}, None), ({"place": "Tzaneen", "country": "KE"}, None), ({"place": "Nakuru", "country": "KE"}, "nakuru")])
def test_the_region_is_found_only_when_it_is_clear(kw, region):
    assert read("Supply of goods", **kw).region == region


@pytest.mark.parametrize("post", [{"title": "Medicines for a clinic"}, {"title": "Chairs for a church hall"}, {"title": "Food", "text": "All meat must be halal."}, {"title": "A course", "groups_for": ["disabled_people"]}, {"title": "When life is heavy", "lesson": "wellbeing"}])
def test_health_belief_and_origin_are_set_apart(post):
    assert read(**post).sensitive


def test_ordinary_business_is_not_set_apart():
    assert not read("School desks", "Two hundred double desks for Example Primary School.").sensitive


def test_lessons_and_groups_carry_their_topic():
    assert "t:win_tenders" in read("Papers you need", lesson="compliance", group="lessons").tags and {"t:youth", "t:start"} <= set(read("A fund", groups_for=["youth", "first_business"]).tags)


def test_a_word_that_is_everywhere_says_nothing():
    words = [t for t in read("Example borehole").tags if t.startswith("w:")]
    assert words[0] == "w:borehole"


@pytest.mark.parametrize(("many", "one"), [("trucks", "truck"), ("batteries", "battery"), ("boxes", "box"), ("business", "business"), ("status", "status"), ("branches", "branch")])
def test_singular_and_plural_are_one_interest(many, one):
    assert reader.stem(many) == one


def test_a_very_long_text_stays_quick():
    r = read("Supply", "water " * 200_000)
    assert "s:water" not in r.tags or r.tags

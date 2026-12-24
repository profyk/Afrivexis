"""The order of the posts. Every promise we make to people about their feed has a test here."""
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from feed_worker import rank
from feed_worker.rank import Post, Who

NOW = datetime(2027, 1, 10, 12, tzinfo=UTC)
W = rank.weights()
LIMPOPO, GAUTENG = uuid.uuid4(), uuid.uuid4()


def post(grp: str = "tenders", *tags: str, hours: float = 10, days_left: float | None = None, country: str | None = "ZA", **kw) -> Post:
    return Post("opportunity", uuid.uuid4(), grp, NOW - timedelta(hours=hours), NOW + timedelta(days=days_left) if days_left is not None else None, country=country, tags=tags, **kw)


def first(posts, who, w=W):
    return rank.order(posts, who, w, NOW)[0].post


def points(p, who, w=W) -> float:
    return sum(x[2] for x in rank.score(p, who, w, NOW))


def test_what_someone_chose_counts_more_than_what_was_learned():
    chosen, learned = post("funding", "t:funding", hours=30), post("events", "t:events", hours=30)
    assert first([learned, chosen], Who("ZA", topics=frozenset({"funding"}), tastes={"t:events": 20, "k:events": 20})) == chosen


def test_an_industry_a_country_and_a_region_lift_a_post():
    who = Who("ZA", LIMPOPO, industries={"farming": "farming", "agriculture": "farming"})
    near, far, other, abroad = post(tags_ := "tenders", "s:farming", region=LIMPOPO), post(tags_, "s:farming", region=GAUTENG), post(tags_, "s:mining", region=GAUTENG), post(tags_, "s:mining", country="KE")
    assert points(near, who) > points(far, who) > points(other, who) > points(abroad, who)


def test_a_post_from_abroad_for_your_country_counts_nearly_as_much():
    who = Who("ZA")
    assert points(post(country="KE", reaches=("ZA",)), who) > points(post(country="KE"), who) and points(post(), who) > points(post(country="KE", reaches=("ZA",)), who)


def test_new_posts_come_first_and_a_closing_date_helps_only_in_time():
    who = Who("ZA")
    assert first([post(hours=200), new := post(hours=1)], who) == new
    assert points(post(days_left=3), who) > points(post(days_left=30), who) and points(post(days_left=3), who) > points(post(days_left=.2), who)


def test_an_old_post_that_fits_beats_a_new_one_that_does_not():
    assert first([post("events", hours=0), fits := post("funding", "t:funding", hours=400)], Who("ZA", topics=frozenset({"funding"}))) == fits


def test_seen_and_read_posts_make_room():
    who = Who("ZA")
    assert points(post(), who) > points(post(times=2), who) > points(post(times=4), who) and points(post(times=50), who) == points(post(times=5), who) and points(post(did=("opened",)), who) < points(post(), who)


def test_one_kind_never_fills_the_page():
    posts = [post("tenders", hours=n / 10) for n in range(100)] + [post(g, hours=20 + n) for g in ("funding", "work", "events") for n in range(10)]
    kinds = Counter(p.post.grp for p in rank.order(posts, Who("ZA"), W, NOW)[:20])
    assert len(kinds) == 4 and kinds["tenders"] <= 12


def test_one_merchant_has_two_posts_in_twenty():
    a = uuid.uuid4()
    out = rank.order([post("products", hours=n / 10, org=a) for n in range(30)] + [post("products", hours=100, org=uuid.uuid4()) for _ in range(60)], Who("ZA"), W, NOW)
    where = [n for n, p in enumerate(out) if p.post.org == a]
    assert len(where) >= 4 and all(sum(x <= y < x + 20 for y in where) <= 2 for x in range(len(out)))


def test_everyone_sees_something_from_other_countries_and_industries():
    who = Who("ZA", topics=frozenset({"funding"}), industries={"farming": "farming"})
    fits = [post("funding", "t:funding", "s:farming", hours=n) for n in range(60)]
    out = rank.order([*fits, *(post("tenders", "s:mining", hours=99) for _ in range(20)), *(post("tenders", "s:mining", country="KE", hours=99) for _ in range(20))], who, W, NOW)[:24]
    new = [p for p in out if rank.why(p)[0][0] == "different"]
    assert len(new) == 4 and {p.post.country for p in new} == {"ZA", "KE"}
    assert not any(rank.why(p)[:1] == [["different", ""]] for p in rank.order(fits, who, {**W, "explore": 0}, NOW))


def test_what_someone_hides_again_and_again_is_not_offered_as_something_different():
    who = Who("ZA", topics=frozenset({"funding"}), tastes={"k:tenders": -20, "s:mining": -20})
    out = rank.order([*(post("funding", "t:funding") for _ in range(10)), *(post("tenders", "s:mining", country="KE") for _ in range(10))], who, W, NOW)
    assert [p.post.grp for p in out[:10]] == ["funding"] * 10


def test_people_like_you():
    who = Who("ZA", LIMPOPO, industries={"farming": "farming"})
    crowd = rank.crowds(who)
    assert f"ZA:{LIMPOPO}|s:farming" in crowd and "ZA|s:farming" in crowd and rank.crowds(Who(topics=frozenset({"funding"}))) == []
    saved, plain = post(crowds={crowd[0]: 40}, hours=30), post(hours=20)
    out = rank.order([plain, saved], who, W, NOW)
    assert out[0].post == saved and ["crowd", "s:farming"] in rank.why(out[0])
    assert points(post(crowds={crowd[0]: 5}), who) < points(post(crowds={crowd[0]: 20}), who) <= points(post(crowds={crowd[0]: 9000}), who)


def test_what_someone_said_when_joining_counts_a_little():
    p = post("funding", "t:funding")
    assert points(p, Who("ZA")) < points(p, Who("ZA", labels=("entrepreneur",))) < points(p, Who("ZA", topics=frozenset({"funding"})))


def test_no_learned_score_is_ever_worth_more_than_its_weight():
    p = post("tenders", *(f"w:{n}" for n in range(9)), "t:a", "s:b")
    assert points(p, Who("ZA", tastes={t: 1000 for t in (*p.tags, "k:tenders")})) - points(p, Who("ZA")) <= W["learned"] + .001


def test_weights_of_a_country_and_region_replace_the_general_ones():
    w = rank.weights({"topic": 10, "fresh": 5}, {"topic": 40}, {"region": 60, "paid": 99}, None)
    assert (w["topic"], w["fresh"], w["region"], w["country"]) == (40, 5, 60, W["country"]) and "paid" not in w


def test_nothing_about_payment_is_known_here():
    assert not {"paid", "plan", "sponsor", "price", "verified"} & {*Post._fields, *Who._fields, *W}


def test_the_same_person_gets_the_same_order_all_day():
    posts = [post(g, hours=n) for g in ("tenders", "funding", "events") for n in range(30)]
    a, b = rank.order(posts, Who("ZA"), W, NOW, "seed"), rank.order(list(reversed(posts)), Who("ZA"), W, NOW, "seed")
    assert [p.post.id for p in a] == [p.post.id for p in b] and len({p.post.id for p in a}) == 90


@pytest.mark.parametrize("who", [Who(), Who("KE"), Who("ZA", LIMPOPO, tastes={"t:x": -5})])
def test_someone_who_told_us_nothing_still_has_a_full_feed(who):
    assert len(rank.order([post(hours=n, country=c) for n in range(40) for c in ("ZA", "KE", None)], who, W, NOW)) == 120 and rank.order([], who, W, NOW) == []

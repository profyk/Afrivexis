"""What the website shows without its backend comes from here, so it must be complete and hold nothing private."""
from scripts.saved_pages import collect, names, questions, steady


async def test_every_public_page_is_saved():
    found = await collect()
    for path in ("/site", "/meta", "/meta/pricing", "/content?kind=lesson", "/content/lesson/choose-an-idea", "/content/legal/terms", "/readiness", "/trade", "/transport/rules", "/verification/levels", "/safety/advice", "/growth/countries/ZA"):
        assert path in found, path
    for s in found["/meta"]["sectors"]:
        assert f"/sectors/{s['code']}" in found
    assert not [p for p in found if p.startswith(("/me", "/admin", "/desk", "/orgs", "/support")) and not p.startswith("/meta")]


def test_an_address_is_asked_once_for_each_choice():
    kind = {"name": "kind", "in": "query", "required": False, "schema": {"anyOf": [{"enum": ["eggs", "meat"]}, {"type": "null"}]}}
    assert questions({"parameters": [kind]}) == ["kind=eggs", "kind=meat", ""]
    assert questions({"parameters": [kind, {"name": "page", "in": "query", "required": False, "schema": {"type": "integer"}}]}) == [""]


def test_a_new_database_does_not_change_a_page():
    a = {"/x": {"id": "11111111-1111-4111-8111-111111111111", "slug": "one", "updated_at": "today"}}
    b = {"/x": {"id": "22222222-2222-4222-8222-222222222222", "slug": "one", "updated_at": "tomorrow"}}
    ids: dict[str, str] = {}
    names([a, b], ids)
    assert len(set(ids.values())) == 1
    same = ids[a["/x"]["id"]]
    a["/x"]["id"] = b["/x"]["id"] = same
    assert steady(b, a) == a

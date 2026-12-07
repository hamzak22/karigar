"""F9 worker search end to end (REQ-SRCH-1 to 5, BR-10, BR-13)."""

import pytest

from tests.factories import ELECTRICIAN, ISLAMABAD, LAHORE, PLUMBER, register, sql, worker

pytestmark = pytest.mark.db


async def _search(client, acc, **params):  # type: ignore[no-untyped-def]
    res = await client.get("/api/workers", headers=acc.headers, params=params)
    assert res.status_code == 200, res.text
    return res.json()


def _ids(page: dict) -> list[int]:
    return [w["worker_id"] for w in page["items"]]


def _rate(url: str, worker_id: int, avg: str, count: int) -> None:
    sql(
        url,
        "UPDATE worker_profiles SET avg_rating = %s, rating_count = %s WHERE user_id = %s",
        avg,
        count,
        worker_id,
    )


async def test_req_srch_1_only_workers_with_a_skill_and_never_yourself(db_client):
    me = await worker(db_client)  # a worker searching sees others, not themselves
    other = await worker(db_client)
    no_skills = await register(db_client, "WORKER")
    customer = await register(db_client)

    page = await _search(db_client, me)
    assert _ids(page) == [other.user_id]
    assert no_skills.user_id not in _ids(await _search(db_client, customer))
    assert set(_ids(await _search(db_client, customer))) == {me.user_id, other.user_id}


async def test_req_srch_2_filters_by_trade_and_city_one_row_per_worker(db_client):
    customer = await register(db_client)
    both = await worker(db_client, {PLUMBER: 900, ELECTRICIAN: 700})
    plumber = await worker(db_client, {PLUMBER: 800})
    in_lahore = await worker(db_client, {PLUMBER: 600}, city_id=LAHORE)

    all_ = await _search(db_client, customer)
    assert sorted(_ids(all_)) == sorted([both.user_id, plumber.user_id, in_lahore.user_id])
    row = next(w for w in all_["items"] if w["worker_id"] == both.user_id)
    assert row["hourly_rate"] == 700  # lowest rate without a trade filter
    assert [s["category"]["name_en"] for s in row["skills"]] == ["Electrician", "Plumber"]
    assert "phone" not in row  # BR-10

    plumbers = await _search(db_client, customer, category_id=PLUMBER, city_id=ISLAMABAD)
    assert sorted(_ids(plumbers)) == sorted([both.user_id, plumber.user_id])
    rates = {w["worker_id"]: w["hourly_rate"] for w in plumbers["items"]}
    assert rates[both.user_id] == 900  # the rate for the trade searched for

    electricians = await _search(db_client, customer, category_id=ELECTRICIAN)
    assert _ids(electricians) == [both.user_id]


async def test_req_srch_3_min_rating_and_availability(db_client, schema):
    customer = await register(db_client)
    good = await worker(db_client)
    shown_as_4_3 = await worker(db_client)
    busy = await worker(db_client, availability="BUSY")
    offline = await worker(db_client, availability="OFFLINE")
    _rate(schema, good.user_id, "4.80", 5)
    _rate(schema, shown_as_4_3.user_id, "4.25", 4)  # shown as 4.3 (BR-13), so it passes 4.3
    _rate(schema, busy.user_id, "4.90", 2)

    rated = await _search(db_client, customer, min_rating=4.3)
    assert sorted(_ids(rated)) == sorted([good.user_id, shown_as_4_3.user_id, busy.user_id])
    assert offline.user_id not in _ids(rated)

    available = await _search(db_client, customer, available_only="true")
    assert sorted(_ids(available)) == sorted([good.user_id, shown_as_4_3.user_id])
    item = next(w for w in available["items"] if w["worker_id"] == shown_as_4_3.user_id)
    assert item["avg_rating"] == 4.3


async def test_req_srch_4_sort_by_rating_or_rate(db_client, schema):
    customer = await register(db_client)
    cheap = await worker(db_client, {PLUMBER: 500})
    top = await worker(db_client, {PLUMBER: 1500})
    mid = await worker(db_client, {PLUMBER: 1000})
    _rate(schema, top.user_id, "5.00", 3)
    _rate(schema, mid.user_id, "4.00", 9)

    by_rating = await _search(db_client, customer)  # default sort
    assert _ids(by_rating) == [top.user_id, mid.user_id, cheap.user_id]
    by_rate = await _search(db_client, customer, sort="rate")
    assert _ids(by_rate) == [cheap.user_id, mid.user_id, top.user_id]


async def test_req_srch_5_pages(db_client):
    customer = await register(db_client)
    for _ in range(3):
        await worker(db_client)
    first = await _search(db_client, customer, size=2)
    second = await _search(db_client, customer, size=2, page=2)
    assert (len(first["items"]), first["has_more"]) == (2, True)
    assert (len(second["items"]), second["has_more"]) == (1, False)
    assert not set(_ids(first)) & set(_ids(second))


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"category_id": 999}, "category_id"),
        ({"city_id": 999}, "city_id"),
        ({"sort": "full_name"}, "sort"),  # sort orders come from a fixed list (NFR-SEC-4)
        ({"min_rating": 6}, "min_rating"),
        ({"size": 21}, "size"),
    ],
)
async def test_req_srch_bad_filters_are_422(db_client, params, field):
    customer = await register(db_client)
    res = await db_client.get("/api/workers", headers=customer.headers, params=params)
    assert res.status_code == 422
    assert field in res.json()["fields"]


async def test_search_needs_a_session(db_client):
    assert (await db_client.get("/api/workers")).status_code == 401

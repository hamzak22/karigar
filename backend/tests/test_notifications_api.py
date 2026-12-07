"""F10 notifications end to end (REQ-NTF-2 to 6)."""

import pytest

from tests.factories import place_bid, post_job, register, worker

pytestmark = pytest.mark.db


async def _list(client, acc, **params):  # type: ignore[no-untyped-def]
    res = await client.get("/api/notifications", headers=acc.headers, params=params)
    assert res.status_code == 200, res.text
    return res.json()


async def _unread(client, acc) -> int:  # type: ignore[no-untyped-def]
    res = await client.get("/api/notifications/unread-count", headers=acc.headers)
    assert res.status_code == 200, res.text
    return res.json()["unread"]


async def _three_bids(client):  # type: ignore[no-untyped-def]
    """A customer with three NEW_BID notifications, oldest first in `jobs`."""
    customer = await register(client)
    jobs = []
    for i in range(3):
        job = await post_job(client, customer, title=f"Tap number {i}")
        await place_bid(client, await worker(client), job["job_id"])
        jobs.append(job)
    return customer, jobs


async def test_req_ntf_2_3_list_is_newest_first_with_refs(db_client):
    customer, jobs = await _three_bids(db_client)
    page = await _list(db_client, customer)
    items = page["items"]
    assert [n["type"] for n in items] == ["NEW_BID"] * 3
    assert [n["ref_id"] for n in items] == [j["job_id"] for j in reversed(jobs)]
    assert all(n["ref_type"] == "JOB" and not n["is_read"] for n in items)
    assert "Tap number 2" in items[0]["message"]

    first = await _list(db_client, customer, size=2)
    assert (len(first["items"]), first["has_more"]) == (2, True)


async def test_req_ntf_4_unread_count(db_client):
    customer, _ = await _three_bids(db_client)
    assert await _unread(db_client, customer) == 3
    other = await register(db_client)
    assert await _unread(db_client, other) == 0


async def test_req_ntf_5_mark_one_read_is_idempotent(db_client):
    customer, _ = await _three_bids(db_client)
    target = (await _list(db_client, customer))["items"][1]
    url = f"/api/notifications/{target['notification_id']}/read"
    for _ in range(2):
        res = await db_client.post(url, headers=customer.headers)
        assert res.status_code == 200
        assert res.json()["is_read"] is True
    assert await _unread(db_client, customer) == 2
    unread = await _list(db_client, customer, unread_only="true")
    assert target["notification_id"] not in [n["notification_id"] for n in unread["items"]]
    assert len(unread["items"]) == 2


async def test_req_ntf_5_mark_all_read(db_client):
    customer, _ = await _three_bids(db_client)
    res = await db_client.post("/api/notifications/read-all", headers=customer.headers)
    assert res.json() == {"updated": 3}
    assert await _unread(db_client, customer) == 0
    res = await db_client.post("/api/notifications/read-all", headers=customer.headers)
    assert res.json() == {"updated": 0}


async def test_req_ntf_5_owner_only(db_client):
    customer, _ = await _three_bids(db_client)
    nid = (await _list(db_client, customer))["items"][0]["notification_id"]
    stranger = await register(db_client)

    res = await db_client.post(f"/api/notifications/{nid}/read", headers=stranger.headers)
    assert res.status_code == 404
    assert res.json()["code"] == "NOTIFICATION_NOT_FOUND"
    assert (await _list(db_client, stranger))["items"] == []
    await db_client.post("/api/notifications/read-all", headers=stranger.headers)
    assert await _unread(db_client, customer) == 3  # untouched by the stranger

    res = await db_client.post("/api/notifications/999999/read", headers=customer.headers)
    assert res.status_code == 404


async def test_notifications_need_a_session(db_client):
    assert (await db_client.get("/api/notifications/unread-count")).status_code == 401

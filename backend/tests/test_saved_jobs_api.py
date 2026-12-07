"""F11 saved jobs end to end (REQ-SAVE-1 to 5)."""

import pytest

from tests.factories import (
    ELECTRICIAN,
    LAHORE,
    accept,
    place_bid,
    post_job,
    register,
    sql,
    worker,
)

pytestmark = pytest.mark.db


async def _save(client, acc, job_id: int):  # type: ignore[no-untyped-def]
    return await client.put(f"/api/saved-jobs/{job_id}", headers=acc.headers)


async def _saved(client, acc, **params):  # type: ignore[no-untyped-def]
    res = await client.get("/api/saved-jobs", headers=acc.headers, params=params)
    assert res.status_code == 200, res.text
    return res.json()


async def test_req_save_1_3_save_list_and_flag_in_feed_and_detail(db_client):
    customer = await register(db_client)
    w = await worker(db_client)
    older = await post_job(db_client, customer, title="Older tap job")
    newer = await post_job(db_client, customer, title="Newer tap job")

    assert (await _save(db_client, w, newer["job_id"])).status_code == 204
    assert (await _save(db_client, w, older["job_id"])).status_code == 204

    page = await _saved(db_client, w)
    assert [s["job"]["job_id"] for s in page["items"]] == [older["job_id"], newer["job_id"]]
    assert all(s["available"] and s["job"]["is_saved"] for s in page["items"])
    assert page["items"][0]["job"]["address_detail"] is None  # still hidden (BR-10)

    feed = (await db_client.get("/api/jobs/feed", headers=w.headers)).json()
    assert {j["job_id"]: j["is_saved"] for j in feed["items"]} == {
        older["job_id"]: True,
        newer["job_id"]: True,
    }
    other = await worker(db_client)
    detail = (await db_client.get(f"/api/jobs/{older['job_id']}", headers=other.headers)).json()
    assert detail["is_saved"] is False  # per worker


async def test_req_save_2_saving_twice_changes_nothing(db_client, schema):
    customer = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, customer)
    assert (await _save(db_client, w, job["job_id"])).status_code == 204
    first = sql(schema, "SELECT saved_at FROM saved_jobs WHERE job_id = %s", job["job_id"])
    assert (await _save(db_client, w, job["job_id"])).status_code == 204
    assert sql(schema, "SELECT saved_at FROM saved_jobs WHERE job_id = %s", job["job_id"]) == first


async def test_req_save_4_closed_jobs_stay_flagged(db_client):
    customer = await register(db_client)
    w = await worker(db_client)
    rival = await worker(db_client)
    cancelled = await post_job(db_client, customer, title="Job to cancel")
    taken = await post_job(db_client, customer, title="Job someone else gets")
    for job in (cancelled, taken):
        assert (await _save(db_client, w, job["job_id"])).status_code == 204

    await db_client.post(f"/api/jobs/{cancelled['job_id']}/cancel", headers=customer.headers)
    bid = await place_bid(db_client, rival, taken["job_id"])
    await accept(db_client, customer, bid["bid_id"])

    items = {s["job"]["job_id"]: s for s in (await _saved(db_client, w))["items"]}
    assert items[cancelled["job_id"]]["available"] is False
    assert items[cancelled["job_id"]]["job"]["status"] == "CANCELLED"
    assert items[taken["job_id"]]["available"] is False
    assert items[taken["job_id"]]["job"]["status"] == "IN_PROGRESS"
    # Still saved, so saving again is fine; a closed job not saved yet cannot be saved.
    assert (await _save(db_client, w, taken["job_id"])).status_code == 204
    res = await _save(db_client, rival, cancelled["job_id"])
    assert res.status_code == 404  # a cancelled public job is not visible to a non-bidder


async def test_req_save_5_unsave_is_idempotent(db_client):
    customer = await register(db_client)
    w = await worker(db_client)
    job = await post_job(db_client, customer)
    await _save(db_client, w, job["job_id"])
    for _ in range(2):
        res = await db_client.delete(f"/api/saved-jobs/{job['job_id']}", headers=w.headers)
        assert res.status_code == 204
    assert (await _saved(db_client, w))["items"] == []


async def test_save_only_jobs_you_can_see(db_client):
    customer = await register(db_client)
    plumber = await worker(db_client)
    electrician = await worker(db_client, {ELECTRICIAN: 900})
    far_away = await worker(db_client, city_id=LAHORE)
    job = await post_job(db_client, customer)  # a plumbing job in Islamabad

    for outsider in (electrician, far_away):
        res = await _save(db_client, outsider, job["job_id"])
        assert (res.status_code, res.json()["code"]) == (404, "JOB_NOT_FOUND")
    res = await _save(db_client, plumber, 999999)
    assert res.status_code == 404

    direct = await post_job(
        db_client, customer, visibility="DIRECT", target_worker_id=plumber.user_id
    )
    assert (await _save(db_client, plumber, direct["job_id"])).status_code == 204
    other_plumber = await worker(db_client)
    assert (await _save(db_client, other_plumber, direct["job_id"])).status_code == 404


async def test_save_own_job_is_refused(db_client):
    w = await worker(db_client)
    job = await post_job(db_client, w)
    res = await _save(db_client, w, job["job_id"])
    assert (res.status_code, res.json()["code"]) == (422, "OWN_JOB")


async def test_saved_jobs_need_worker_mode(db_client):
    customer = await register(db_client)
    res = await db_client.get("/api/saved-jobs", headers=customer.headers)
    assert (res.status_code, res.json()["code"]) == (403, "NOT_A_WORKER")

"""Helpers that build accounts and data through the real API (or SQL where no API exists yet).

City ids follow the seed order of insertion: 1 Islamabad, 2 Rawalpindi, 3 Lahore, ...
Category ids: 1 Electrician, 2 Plumber, 3 Carpenter, ... (see seeds/catalog.sql).
"""

import itertools
from dataclasses import dataclass

import httpx
import psycopg

_seq = itertools.count(1)

ISLAMABAD, LAHORE = 1, 3
ELECTRICIAN, PLUMBER = 1, 2


@dataclass
class Account:
    user_id: int
    token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


async def register(
    client: httpx.AsyncClient, role: str = "CUSTOMER", city_id: int = ISLAMABAD, name: str = ""
) -> Account:
    n = next(_seq)
    res = await client.post(
        "/api/auth/register",
        json={
            "full_name": name or f"User Number{n}",
            "email": f"user{n}@example.com",
            "phone": f"0300{n:07d}",
            "password": "karigar123",
            "city_id": city_id,
            "role": role,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return Account(body["user"]["user_id"], body["access_token"])


async def worker(
    client: httpx.AsyncClient,
    skills: dict[int, int] | None = None,
    city_id: int = ISLAMABAD,
    availability: str = "AVAILABLE",
) -> Account:
    """A worker with the given {category_id: hourly_rate} skills and availability."""
    acc = await register(client, "WORKER", city_id)
    skills = {PLUMBER: 800} if skills is None else skills
    res = await client.put(
        "/api/workers/me/skills",
        headers=acc.headers,
        json={"skills": [{"category_id": c, "hourly_rate": r} for c, r in skills.items()]},
    )
    assert res.status_code == 200, res.text
    res = await client.put(
        "/api/workers/me", headers=acc.headers, json={"availability": availability}
    )
    assert res.status_code == 200, res.text
    return acc


def job_payload(**overrides: object) -> dict:
    return {
        "category_id": PLUMBER,
        "title": "Kitchen tap leaking",
        "description": "The mixer tap drips all night long.",
        "city_id": ISLAMABAD,
        "area": "F-7/2",
        "address_detail": "House 12, Street 30",
        "budget": 2000,
        "visibility": "PUBLIC",
        **overrides,
    }


async def post_job(client: httpx.AsyncClient, owner: Account, **overrides: object) -> dict:
    res = await client.post("/api/jobs", headers=owner.headers, json=job_payload(**overrides))
    assert res.status_code == 201, res.text
    return res.json()


def sql(url: str, query: str, *params: object) -> list[tuple]:
    with psycopg.connect(url, autocommit=True) as conn:
        cur = conn.execute(query, params)
        return cur.fetchall() if cur.description else []


def add_bid(url: str, job_id: int, worker_id: int, amount: int = 1500) -> int:
    """Place a PENDING bid directly, skipping the F5 checks (for setting up other tests)."""
    return sql(
        url,
        "INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes) "
        "VALUES (%s, %s, %s, 'FLAT', 60) RETURNING bid_id",
        job_id,
        worker_id,
        amount,
    )[0][0]


def bid_payload(**overrides: object) -> dict:
    return {"amount": 1500, "fee_type": "FLAT", "eta_minutes": 60, **overrides}


async def place_bid(
    client: httpx.AsyncClient, bidder: Account, job_id: int, **overrides: object
) -> dict:
    res = await client.post(
        f"/api/jobs/{job_id}/bids", headers=bidder.headers, json=bid_payload(**overrides)
    )
    assert res.status_code == 201, res.text
    return res.json()


async def accept(client: httpx.AsyncClient, owner: Account, bid_id: int) -> dict:
    res = await client.post(f"/api/bids/{bid_id}/accept", headers=owner.headers)
    assert res.status_code == 201, res.text
    return res.json()


async def change_status(
    client: httpx.AsyncClient, acc: Account, booking_id: int, status: str, reason: str | None = None
) -> httpx.Response:
    body: dict = {"status": status}
    if reason is not None:
        body["reason"] = reason
    return await client.patch(f"/api/bookings/{booking_id}/status", headers=acc.headers, json=body)


@dataclass
class Booked:
    customer: Account
    worker: Account
    job: dict
    booking: dict

    @property
    def booking_id(self) -> int:
        return self.booking["booking_id"]


async def booked(
    client: httpx.AsyncClient,
    status: str = "SCHEDULED",
    customer: Account | None = None,
    hired: Account | None = None,
    amount: int = 1500,
) -> Booked:
    """A customer, a worker and a booking between them, moved to `status` through the API."""
    customer = customer or await register(client)
    hired = hired or await worker(client)
    job = await post_job(client, customer)
    bid = await place_bid(client, hired, job["job_id"], amount=amount)
    booking = await accept(client, customer, bid["bid_id"])
    steps = {
        "SCHEDULED": [],
        "IN_PROGRESS": [(hired, "IN_PROGRESS", None)],
        "AWAITING_CONFIRMATION": [
            (hired, "IN_PROGRESS", None),
            (hired, "AWAITING_CONFIRMATION", None),
        ],
        "COMPLETED": [
            (hired, "IN_PROGRESS", None),
            (hired, "AWAITING_CONFIRMATION", None),
            (customer, "COMPLETED", None),
        ],
        "CANCELLED": [(customer, "CANCELLED", "Plans changed")],
    }[status]
    for acc, to, reason in steps:
        res = await change_status(client, acc, booking["booking_id"], to, reason)
        assert res.status_code == 200, res.text
        booking = res.json()
    return Booked(customer, hired, job, booking)


def notifications(url: str, user_id: int) -> list[tuple]:
    return sql(
        url,
        "SELECT type, ref_type, ref_id FROM notifications WHERE user_id = %s "
        "ORDER BY notification_id",
        user_id,
    )

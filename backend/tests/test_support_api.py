"""Help & support requests end to end."""

import asyncio

import pytest

from app.services.support import MAX_UNRESOLVED
from tests.factories import booked, notifications, register, sql

pytestmark = pytest.mark.db


def _payload(**overrides: object) -> dict:
    return {
        "topic": "BOOKING",
        "subject": "Worker did not arrive",
        "message": "The booking was for 10 am and nobody came or called.",
    } | overrides


async def _send(client, acc, **overrides):  # type: ignore[no-untyped-def]
    return await client.post(
        "/api/support/tickets", headers=acc.headers, json=_payload(**overrides)
    )


async def test_support_send_list_and_open(db_client):
    user = await register(db_client)
    first = await _send(db_client, user, topic="ACCOUNT", subject="  Change e-mail  ")
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["subject"] == "Change e-mail"  # trimmed
    assert body["status"] == "OPEN"
    assert body["reply"] is None
    assert body["booking_id"] is None
    second = (await _send(db_client, user, topic="OTHER")).json()

    page = (await db_client.get("/api/support/tickets", headers=user.headers)).json()
    assert [t["ticket_id"] for t in page["items"]] == [second["ticket_id"], body["ticket_id"]]

    res = await db_client.get(f"/api/support/tickets/{body['ticket_id']}", headers=user.headers)
    assert res.status_code == 200
    assert res.json() == body


async def test_support_team_reply_is_shown(db_client, schema):
    user = await register(db_client)
    ticket = (await _send(db_client, user)).json()
    sql(
        schema,
        "UPDATE support_tickets SET status = 'RESOLVED', reply = 'Sorted, sorry about that.' "
        "WHERE ticket_id = %s",
        ticket["ticket_id"],
    )
    res = await db_client.get(f"/api/support/tickets/{ticket['ticket_id']}", headers=user.headers)
    body = res.json()
    assert body["status"] == "RESOLVED"
    assert body["reply"] == "Sorted, sorry about that."
    assert body["updated_at"] > ticket["updated_at"]  # the trigger touched it


async def test_support_only_your_own_tickets(db_client):
    owner = await register(db_client)
    other = await register(db_client)
    ticket = (await _send(db_client, owner)).json()
    res = await db_client.get(f"/api/support/tickets/{ticket['ticket_id']}", headers=other.headers)
    assert res.status_code == 404
    assert res.json()["code"] == "TICKET_NOT_FOUND"
    page = (await db_client.get("/api/support/tickets", headers=other.headers)).json()
    assert page["items"] == []


async def test_support_booking_link_must_be_yours(db_client):
    b = await booked(db_client)
    stranger = await register(db_client)
    booking_id = b.booking["booking_id"]

    for party in (b.customer, b.worker):
        res = await _send(db_client, party, booking_id=booking_id)
        assert res.status_code == 201, res.text
        assert res.json()["booking_id"] == booking_id

    res = await _send(db_client, stranger, booking_id=booking_id)
    assert res.status_code == 404
    assert res.json()["code"] == "BOOKING_NOT_FOUND"
    res = await _send(db_client, stranger, booking_id=999_999)
    assert res.status_code == 404


async def test_support_field_rules(db_client):
    user = await register(db_client)
    cases = {
        "subject": _payload(subject="  a "),
        "message": _payload(message="Too short"),
        "topic": _payload(topic="REFUND"),
    }
    for field, payload in cases.items():
        res = await db_client.post("/api/support/tickets", headers=user.headers, json=payload)
        assert res.status_code == 422, field
        assert field in res.json()["fields"], res.json()
    res = await db_client.post(
        "/api/support/tickets", headers=user.headers, json=_payload(status="RESOLVED")
    )
    assert res.status_code == 422  # the client cannot set the status


async def test_support_cap_on_waiting_requests(db_client, schema):
    user = await register(db_client)
    ids = []
    for _ in range(MAX_UNRESOLVED):
        res = await _send(db_client, user)
        assert res.status_code == 201
        ids.append(res.json()["ticket_id"])
    res = await _send(db_client, user)
    assert res.status_code == 409
    assert res.json()["code"] == "TOO_MANY_OPEN_TICKETS"

    sql(schema, "UPDATE support_tickets SET status = 'RESOLVED' WHERE ticket_id = %s", ids[0])
    assert (await _send(db_client, user)).status_code == 201


async def test_support_cap_holds_under_a_race(db_client, schema):
    user = await register(db_client)
    for _ in range(MAX_UNRESOLVED - 1):
        assert (await _send(db_client, user)).status_code == 201
    results = await asyncio.gather(*(_send(db_client, user) for _ in range(5)))
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409, 409]
    rows = sql(schema, "SELECT count(*) FROM support_tickets WHERE user_id = %s", user.user_id)
    assert rows[0][0] == MAX_UNRESOLVED


async def test_support_needs_sign_in(db_client):
    res = await db_client.get("/api/support/tickets")
    assert res.status_code == 401


def _team_edit(url: str, ticket_id: int, assignments: str) -> None:
    """What the team does in the Supabase dashboard: a plain UPDATE on the row."""
    sql(url, f"UPDATE support_tickets SET {assignments} WHERE ticket_id = %s", ticket_id)  # noqa: S608


async def test_support_team_edits_notify_the_user(db_client, schema):
    user = await register(db_client)
    other = await register(db_client)
    ticket = (await _send(db_client, user, subject="Worker did not arrive")).json()
    tid = ticket["ticket_id"]
    assert notifications(schema, user.user_id) == []  # sending one notifies nobody

    _team_edit(schema, tid, "status = 'IN_PROGRESS'")
    _team_edit(schema, tid, "reply = 'We have called the worker.'")
    _team_edit(
        schema, tid, "reply = 'We have called the worker.', status = 'IN_PROGRESS'"
    )  # no change
    _team_edit(schema, tid, "reply = 'Refund agreed.', status = 'RESOLVED'")  # reply wins
    _team_edit(schema, tid, "status = 'OPEN'")  # reopened: nothing
    _team_edit(schema, tid, "status = 'RESOLVED'")

    assert notifications(schema, user.user_id) == [
        ("SUPPORT_IN_PROGRESS", "TICKET", tid),
        ("SUPPORT_REPLY", "TICKET", tid),
        ("SUPPORT_REPLY", "TICKET", tid),
        ("SUPPORT_RESOLVED", "TICKET", tid),
    ]
    assert notifications(schema, other.user_id) == []

    page = (await db_client.get("/api/notifications", headers=user.headers)).json()
    newest = page["items"][0]
    assert newest["message"] == "Your request was marked resolved: Worker did not arrive"
    assert (newest["ref_type"], newest["ref_id"]) == ("TICKET", tid)
    count = (await db_client.get("/api/notifications/unread-count", headers=user.headers)).json()
    assert count == {"unread": 4}


async def test_support_long_subject_fits_the_message(db_client, schema):
    user = await register(db_client)
    ticket = (await _send(db_client, user, subject="x" * 100)).json()
    _team_edit(schema, ticket["ticket_id"], "reply = 'Done.'")
    rows = sql(schema, "SELECT length(message) FROM notifications WHERE user_id = %s", user.user_id)
    assert rows[0][0] <= 200

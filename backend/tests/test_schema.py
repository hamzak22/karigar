"""Schema-level rules (SRS section 6): constraints that hold no matter what the code does.

Needs a disposable PostgreSQL: set TEST_DATABASE_URL. The schema is dropped and rebuilt.
"""

from collections.abc import Iterator

import migrate  # scripts/ is put on sys.path by conftest
import psycopg
import pytest
from psycopg import errors

pytestmark = pytest.mark.db


@pytest.fixture
def db(schema: str) -> Iterator[psycopg.Connection]:
    """One transaction per test, rolled back afterwards."""
    with psycopg.connect(schema) as conn:
        yield conn
        conn.rollback()


def _user(db, email: str, role: str = "CUSTOMER", phone: str = "+923001234567") -> int:  # type: ignore[no-untyped-def]
    uid = db.execute(
        "INSERT INTO users (full_name, email, phone, password_hash, registered_as, city_id) "
        "VALUES ('Test', %s, %s, 'x', %s, 1) RETURNING user_id",
        (email, phone, role),
    ).fetchone()[0]
    if role == "WORKER":
        db.execute("INSERT INTO worker_profiles (user_id) VALUES (%s)", (uid,))
    return uid


def _job(db, customer: int, visibility: str = "PUBLIC", target: int | None = None) -> int:  # type: ignore[no-untyped-def]
    return db.execute(
        "INSERT INTO jobs (customer_id, category_id, city_id, title, description, area, "
        "visibility, target_worker_id) VALUES (%s, 1, 1, 'Leaking tap', 'Kitchen tap leaks',"
        " 'F-7', %s, %s) RETURNING job_id",
        (customer, visibility, target),
    ).fetchone()[0]


def _bid(db, job: int, worker: int, amount: int = 1500, eta: int = 60) -> int:  # type: ignore[no-untyped-def]
    return db.execute(
        "INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes) "
        "VALUES (%s, %s, %s, 'FLAT', %s) RETURNING bid_id",
        (job, worker, amount, eta),
    ).fetchone()[0]


def _raises(db, exc: type[Exception], sql: str, params: tuple = ()) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(exc), db.transaction():  # savepoint keeps the test transaction usable
        db.execute(sql, params)


def test_migrations_are_recorded_and_seed_is_idempotent(schema):
    with psycopg.connect(schema, autocommit=True) as conn:
        assert migrate.applied_versions(conn) == {
            "001",
            "002",
            "003",
            "004",
            "005",
            "006",
            "007",
            "008",
        }
        assert migrate.up(conn) == []
        migrate.seed(conn)
        assert conn.execute("SELECT count(*) FROM service_categories").fetchone()[0] == 6
        assert conn.execute("SELECT count(*) FROM cities").fetchone()[0] == 6


def test_req_auth_2_email_unique_case_insensitive(db):
    _user(db, "a@karigar.pk")
    with pytest.raises(errors.UniqueViolation), db.transaction():
        _user(db, "A@Karigar.PK")


def test_req_auth_3_phone_must_be_normalised(db):
    with pytest.raises(errors.CheckViolation), db.transaction():
        _user(db, "p@karigar.pk", phone="03001234567")


def test_req_auth_5_worker_profile_defaults(db):
    wid = _user(db, "w@karigar.pk", role="WORKER")
    row = db.execute(
        "SELECT availability, avg_rating, rating_count FROM worker_profiles WHERE user_id=%s",
        (wid,),
    ).fetchone()
    assert row == ("OFFLINE", 0, 0)


def test_req_prof_3_4_skill_rate_range_and_one_per_category(db):
    wid = _user(db, "w@karigar.pk", role="WORKER")
    db.execute("INSERT INTO worker_skills VALUES (%s, 1, 800)", (wid,))
    _raises(db, errors.UniqueViolation, "INSERT INTO worker_skills VALUES (%s, 1, 900)", (wid,))
    _raises(db, errors.CheckViolation, "INSERT INTO worker_skills VALUES (%s, 2, 0)", (wid,))
    _raises(db, errors.CheckViolation, "INSERT INTO worker_skills VALUES (%s, 2, 100001)", (wid,))


def test_req_job_4_direct_job_needs_target_and_public_has_none(db):
    cid = _user(db, "c@karigar.pk")
    wid = _user(db, "w@karigar.pk", role="WORKER")
    _job(db, cid, "DIRECT", wid)
    with pytest.raises(errors.CheckViolation), db.transaction():
        _job(db, cid, "DIRECT", None)
    with pytest.raises(errors.CheckViolation), db.transaction():
        _job(db, cid, "PUBLIC", wid)


def test_req_bid_3_br_4_one_bid_per_worker_per_job(db):
    cid = _user(db, "c@karigar.pk")
    wid = _user(db, "w@karigar.pk", role="WORKER")
    job = _job(db, cid)
    _bid(db, job, wid)
    with pytest.raises(errors.UniqueViolation), db.transaction():
        _bid(db, job, wid, amount=1200)


def test_tbd_4_eta_must_be_a_listed_option(db):
    cid = _user(db, "c@karigar.pk")
    wid = _user(db, "w@karigar.pk", role="WORKER")
    job = _job(db, cid)
    with pytest.raises(errors.CheckViolation), db.transaction():
        _bid(db, job, wid, eta=45)


def test_req_book_5_br_6_one_booking_per_job_and_per_bid(db):
    cid = _user(db, "c@karigar.pk")
    w1 = _user(db, "w1@karigar.pk", role="WORKER", phone="+923001111111")
    w2 = _user(db, "w2@karigar.pk", role="WORKER", phone="+923002222222")
    job = _job(db, cid)
    b1, b2 = _bid(db, job, w1), _bid(db, job, w2)
    insert = (
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type) "
        "VALUES (%s, %s, %s, %s, 1500, 'FLAT')"
    )
    db.execute(insert, (job, b1, cid, w1))
    _raises(db, errors.UniqueViolation, insert, (job, b2, cid, w2))


def test_req_life_7_cancelled_booking_records_who_when_why(db):
    cid = _user(db, "c@karigar.pk")
    wid = _user(db, "w@karigar.pk", role="WORKER")
    job = _job(db, cid)
    bid = _bid(db, job, wid)
    bk = db.execute(
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type) "
        "VALUES (%s, %s, %s, %s, 1500, 'FLAT') RETURNING booking_id",
        (job, bid, cid, wid),
    ).fetchone()[0]
    _raises(
        db,
        errors.CheckViolation,
        "UPDATE bookings SET status='CANCELLED' WHERE booking_id=%s",
        (bk,),
    )
    db.execute(
        "UPDATE bookings SET status='CANCELLED', cancelled_at=now(), cancelled_by=%s, "
        "cancel_reason='Not needed' WHERE booking_id=%s",
        (cid, bk),
    )


def test_req_rev_2_3_rating_range_and_one_review_per_booking(db):
    cid = _user(db, "c@karigar.pk")
    wid = _user(db, "w@karigar.pk", role="WORKER")
    job = _job(db, cid)
    bid = _bid(db, job, wid)
    bk = db.execute(
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type, "
        "status, started_at, completed_at) VALUES (%s, %s, %s, %s, 1500, 'FLAT', 'COMPLETED', "
        "now(), now()) RETURNING booking_id",
        (job, bid, cid, wid),
    ).fetchone()[0]
    review = "INSERT INTO reviews (booking_id, customer_id, worker_id, rating) VALUES (%s,%s,%s,%s)"
    _raises(db, errors.CheckViolation, review, (bk, cid, wid, 6))
    _raises(db, errors.CheckViolation, review, (bk, cid, wid, 0))
    db.execute(review, (bk, cid, wid, 5))
    _raises(db, errors.UniqueViolation, review, (bk, cid, wid, 4))


def test_req_srch_2_search_view_lists_only_workers_with_skills(db):
    with_skill = _user(db, "w1@karigar.pk", role="WORKER", phone="+923001111111")
    _user(db, "w2@karigar.pk", role="WORKER", phone="+923002222222")
    db.execute("INSERT INTO worker_skills VALUES (%s, 1, 800)", (with_skill,))
    ids = {r[0] for r in db.execute("SELECT worker_id FROM v_worker_search")}
    assert ids == {with_skill}
    cols = [c.name for c in db.execute("SELECT * FROM v_worker_search LIMIT 0").description]
    assert "phone" not in cols  # BR-10


# --- BR-1 revised: one account can be on both sides, but never deals with itself ---------------


def _booking(db, job: int, bid: int, customer: int, worker: int) -> int:  # type: ignore[no-untyped-def]
    return db.execute(
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type, "
        "status, started_at, completed_at) VALUES (%s, %s, %s, %s, 1500, 'FLAT', 'COMPLETED', "
        "now(), now()) RETURNING booking_id",
        (job, bid, customer, worker),
    ).fetchone()[0]


def _constraint(db, sql: str, params: tuple = ()) -> str:  # type: ignore[no-untyped-def]
    with pytest.raises(errors.CheckViolation) as info, db.transaction():
        db.execute(sql, params)
    return info.value.diag.constraint_name


def test_br_1_a_worker_can_also_post_jobs(db):
    both = _user(db, "both@karigar.pk", role="WORKER")
    other = _user(db, "w2@karigar.pk", role="WORKER", phone="+923002222222")
    job = _job(db, both)
    _bid(db, job, other)  # someone else can bid on it


def test_br_1_no_bid_on_own_job(db):
    both = _user(db, "both@karigar.pk", role="WORKER")
    other = _user(db, "w2@karigar.pk", role="WORKER", phone="+923002222222")
    own = _job(db, both)
    sql = (
        "INSERT INTO bids (job_id, worker_id, amount, fee_type, eta_minutes) "
        "VALUES (%s, %s, 1500, 'FLAT', 60)"
    )
    assert _constraint(db, sql, (own, both)) == "no_self_bid"
    # also caught when an existing bid is moved onto the bidder's own job
    elsewhere = _job(db, other)
    bid = _bid(db, elsewhere, both)
    assert (
        _constraint(db, "UPDATE bids SET job_id = %s WHERE bid_id = %s", (own, bid))
        == "no_self_bid"
    )


def test_br_1_no_direct_request_to_self(db):
    both = _user(db, "both@karigar.pk", role="WORKER")
    sql = (
        "INSERT INTO jobs (customer_id, category_id, city_id, title, description, area, "
        "visibility, target_worker_id) VALUES (%s, 1, 1, 'Leaking tap', 'Kitchen tap leaks',"
        " 'F-7', 'DIRECT', %s)"
    )
    assert _constraint(db, sql, (both, both)) == "no_self_direct"


def test_br_1_no_self_booking_or_self_review(db):
    both = _user(db, "both@karigar.pk", role="WORKER")
    other = _user(db, "c@karigar.pk", phone="+923002222222")
    job = _job(db, other)
    bid = _bid(db, job, both)
    sql = (
        "INSERT INTO bookings (job_id, bid_id, customer_id, worker_id, agreed_price, fee_type) "
        "VALUES (%s, %s, %s, %s, 1500, 'FLAT')"
    )
    assert _constraint(db, sql, (job, bid, both, both)) == "no_self_booking"
    bk = _booking(db, job, bid, other, both)
    review = "INSERT INTO reviews (booking_id, customer_id, worker_id, rating) VALUES (%s,%s,%s,5)"
    assert _constraint(db, review, (bk, both, both)) == "no_self_review"

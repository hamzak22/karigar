"""Demo accounts, jobs and bookings, for showing Karigar without any setup.

Everything goes through the service layer, so passwords are hashed, the rules hold and the
notifications are written. It makes 2 customers and 10 workers in Islamabad and Lahore, with
jobs and bookings in every status, and reviews on the completed ones.

    python -m seeds.demo            # add the demo data (stops if it is already there)
    python -m seeds.demo --reset    # delete the demo accounts' data, then add it again

Run it from backend/, after `scripts/migrate.py up` and `seed`. It uses DATABASE_URL (or .env).
Every account signs in with DEMO_PASSWORD, by default "karigar123" (see README.md).
"""

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass, field

import psycopg

from app.core.config import Settings, get_settings
from app.core.db import Conn, Database
from app.schemas.auth import RegisterIn
from app.schemas.bids import BidIn, PriceRequestIn
from app.schemas.bookings import ReviewIn, StatusChangeIn
from app.schemas.jobs import DeclineIn, JobIn
from app.schemas.support import TicketIn
from app.schemas.workers import ProfileUpdateIn, SkillIn, SkillsIn
from app.services import auth, bids, bookings, jobs, reviews, saved_jobs, support, workers

DEFAULT_PASSWORD = "karigar123"  # noqa: S105 - public on purpose: demo accounts only
EMAIL = "{}.demo@example.com"  # example.com is reserved, so these can never be real people


@dataclass
class Worker:
    key: str
    name: str
    city: str
    skills: dict[str, int]  # trade: hourly rate
    years: int
    bio: str
    availability: str = "AVAILABLE"


CUSTOMERS = {"ayesha": ("Ayesha Malik", "Islamabad"), "omar": ("Omar Sheikh", "Lahore")}

WORKERS = [
    Worker("bilal", "Bilal Ahmed", "Islamabad", {"Plumber": 900}, 8,
           "Leaks, taps, geysers and bathroom fittings. I bring my own tools."),
    Worker("imran", "Imran Khan", "Islamabad", {"Plumber": 700, "Appliance Repair": 800}, 4,
           "Plumbing and washing machine repairs in all sectors."),
    Worker("tariq", "Tariq Mehmood", "Islamabad", {"Electrician": 1000, "AC Repair": 1200}, 12,
           "House wiring, DB boxes, UPS and split AC service."),
    Worker("naveed", "Naveed Iqbal", "Islamabad", {"Carpenter": 850}, 6,
           "Doors, wardrobes and kitchen cabinets.", "BUSY"),
    Worker("sajid", "Sajid Ali", "Islamabad", {"Painter": 600}, 3,
           "Interior and exterior paint, neat edges.", "OFFLINE"),
    Worker("rashid", "Rashid Butt", "Lahore", {"Electrician": 950}, 10,
           "Wiring, fans, lights and short circuits."),
    Worker("kashif", "Kashif Raza", "Lahore", {"AC Repair": 1300}, 7,
           "AC gas refill, service and installation."),
    Worker("waseem", "Waseem Akram", "Lahore", {"Plumber": 750, "Painter": 650}, 5,
           "Pipe work and painting for homes and shops."),
    Worker("fahad", "Fahad Hussain", "Lahore", {"Appliance Repair": 900}, 9,
           "Fridges, ovens and washing machines, all brands."),
    Worker("zahid", "Zahid Mirza", "Lahore", {"Carpenter": 800}, 2,
           "Furniture repairs and polish.", "BUSY"),
]  # fmt: skip


@dataclass
class Demo:
    """Writes the demo data; holds the ids it has made so far."""

    db: Database
    settings: Settings
    password: str
    cities: dict[str, int]
    trades: dict[str, int]
    users: dict[str, int] = field(default_factory=dict)

    async def account(self, key: str, name: str, city: str, role: str) -> None:
        out = await auth.register(
            self.db,
            self.settings,
            RegisterIn(
                full_name=name,
                email=EMAIL.format(key),
                phone=f"0300555{len(self.users) + 1:04d}",
                password=self.password,
                city_id=self.cities[city],
                role=role,  # type: ignore[arg-type]
            ),
        )
        self.users[key] = out.user.user_id

    async def worker(self, w: Worker) -> None:
        await self.account(w.key, w.name, w.city, "WORKER")
        me = self.users[w.key]
        skills = [
            SkillIn(category_id=self.trades[t], hourly_rate=rate) for t, rate in w.skills.items()
        ]
        await workers.replace_skills(self.db, me, SkillsIn(skills=skills))
        await self.available(w.key, "AVAILABLE", bio=w.bio, experience_years=w.years)

    async def available(self, key: str, availability: str, **more: object) -> None:
        data = ProfileUpdateIn(availability=availability, **more)  # type: ignore[arg-type]
        await workers.update_own(self.db, self.users[key], data)

    async def job(
        self, customer: str, trade: str, title: str, description: str, area: str,
        budget: int | None = None, to: str | None = None,
    ) -> int:  # fmt: skip
        out = await jobs.create(
            self.db,
            self.users[customer],
            JobIn(
                category_id=self.trades[trade],
                title=title,
                description=description,
                city_id=self.cities[CUSTOMERS[customer][1]],
                area=area,
                address_detail="House 12, Street 4",
                budget=budget,
                visibility="DIRECT" if to else "PUBLIC",
                target_worker_id=self.users[to] if to else None,
            ),
        )
        return out.job_id

    async def bid(
        self, worker: str, job_id: int, amount: int, eta: int, note: str = "", fee: str = "FLAT"
    ) -> int:
        data = BidIn(amount=amount, fee_type=fee, eta_minutes=eta, note=note)  # type: ignore[arg-type]
        return (await bids.submit(self.db, self.users[worker], job_id, data)).bid_id

    async def accept(self, customer: str, bid_id: int) -> int:
        return (await bookings.accept_bid(self.db, self.users[customer], bid_id)).booking_id

    async def move(self, who: str, booking_id: int, status: str, reason: str | None = None) -> None:
        data = StatusChangeIn(status=status, reason=reason)  # type: ignore[arg-type]
        await bookings.change_status(self.db, self.users[who], booking_id, data)

    async def done(
        self, customer: str, worker: str, trade: str, title: str, description: str, area: str,
        amount: int, stars: int | None, comment: str = "",
    ) -> int:  # fmt: skip
        """A job taken all the way to completed, with a review when `stars` is given."""
        job_id = await self.job(customer, trade, title, description, area)
        booking_id = await self.accept(customer, await self.bid(worker, job_id, amount, 60))
        await self.move(worker, booking_id, "IN_PROGRESS")
        await self.move(worker, booking_id, "AWAITING_CONFIRMATION")
        await self.move(customer, booking_id, "COMPLETED")
        if stars:
            review = ReviewIn(rating=stars, comment=comment)
            await reviews.submit(self.db, self.users[customer], booking_id, review)
        return booking_id


async def build(db: Database, settings: Settings, password: str = DEFAULT_PASSWORD) -> None:
    async with db.connection() as conn:
        cities = await (await conn.execute("SELECT name, city_id FROM cities")).fetchall()
        trades = await (
            await conn.execute("SELECT name_en, category_id FROM service_categories")
        ).fetchall()
    d = Demo(
        db,
        settings,
        password,
        {r["name"]: r["city_id"] for r in cities},
        {r["name_en"]: r["category_id"] for r in trades},
    )
    for key, (name, city) in CUSTOMERS.items():
        await d.account(key, name, city, "CUSTOMER")
    for w in WORKERS:
        await d.worker(w)

    # Completed bookings with reviews, so that profiles and search show ratings.
    await d.done(
        "ayesha",
        "bilal",
        "Plumber",
        "Bathroom tap replaced",
        "Old mixer tap needs to be replaced with a new one.",
        "F-7",
        1800,
        5,
        "Came on time and left the bathroom clean.",
    )
    await d.done(
        "ayesha",
        "bilal",
        "Plumber",
        "Blocked kitchen sink",
        "Water does not drain from the kitchen sink.",
        "F-7",
        1200,
        4,
        "Good work, a little late.",
    )
    await d.done(
        "ayesha",
        "imran",
        "Appliance Repair",
        "Washing machine not spinning",
        "It fills with water but the drum does not turn.",
        "F-7",
        2500,
        4,
    )
    await d.done(
        "ayesha",
        "tariq",
        "Electrician",
        "New lights in the lounge",
        "Fit six ceiling lights and one dimmer switch.",
        "F-7",
        4000,
        5,
        "Very neat wiring.",
    )
    await d.done(
        "omar",
        "rashid",
        "Electrician",
        "Ceiling fan making noise",
        "The bedroom fan wobbles and makes a loud noise.",
        "Gulberg III",
        900,
        4,
    )
    await d.done(
        "omar",
        "kashif",
        "AC Repair",
        "AC not cooling",
        "The split AC runs but the air is warm.",
        "Gulberg III",
        5500,
        5,
        "Cooling perfectly again.",
    )
    await d.done(
        "omar",
        "waseem",
        "Painter",
        "Paint one bedroom",
        "One 12 by 14 foot bedroom, two coats, off white.",
        "Gulberg III",
        14000,
        3,
        "Colour is good, some spots on the floor.",
    )
    # Completed and waiting for a review: shows the review form.
    await d.done(
        "ayesha",
        "naveed",
        "Carpenter",
        "Wardrobe door repair",
        "One wardrobe door has come off its hinges.",
        "F-7",
        2200,
        None,
    )

    # Marked done by the worker: shows the customer's confirmation buttons.
    job = await d.job(
        "ayesha",
        "Electrician",
        "Replace a hall light",
        "The old fitting is broken and a new one is ready to go up.",
        "F-7",
        1500,
    )
    booking = await d.accept("ayesha", await d.bid("tariq", job, 1400, 120))
    await d.move("tariq", booking, "IN_PROGRESS")
    await d.move("tariq", booking, "AWAITING_CONFIRMATION")

    # Scheduled, in progress and cancelled bookings.
    job = await d.job(
        "ayesha",
        "AC Repair",
        "AC service before summer",
        "Two split ACs need a full service and gas check.",
        "F-7",
        6000,
    )
    await d.accept("ayesha", await d.bid("tariq", job, 5500, 1440, "Both units, parts extra."))
    job = await d.job(
        "omar",
        "Appliance Repair",
        "Fridge not cooling",
        "The freezer works but the lower part stays warm.",
        "Gulberg III",
    )
    booking = await d.accept("omar", await d.bid("fahad", job, 900, 120, fee="HOURLY"))
    await d.move("fahad", booking, "IN_PROGRESS")
    job = await d.job(
        "omar",
        "Carpenter",
        "Fix a broken bed frame",
        "One side of the wooden bed frame is cracked.",
        "Gulberg III",
        3000,
    )
    booking = await d.accept("omar", await d.bid("zahid", job, 2800, 240))
    await d.move("omar", booking, "CANCELLED", "We bought a new bed instead")

    # Open jobs: with several bids, with none, and a direct request.
    job = await d.job(
        "ayesha",
        "Plumber",
        "Kitchen tap leaking",
        "The mixer tap drips all night; it may need a new cartridge.",
        "F-7",
        2000,
    )
    bid = await d.bid("bilal", job, 1800, 60, "I have the cartridge with me.")
    ask = PriceRequestIn(amount=1500, note="I already bought the washers.")
    await bids.ask_lower_price(db, d.users["ayesha"], bid, ask)
    await d.bid("imran", job, 1500, 240)
    job = await d.job(
        "omar",
        "Plumber",
        "Install a water pump",
        "New half horsepower pump, pipes are already in place.",
        "Gulberg III",
    )
    await saved_jobs.save(db, d.users["waseem"], job)
    job = await d.job(
        "omar",
        "AC Repair",
        "Move an AC to another room",
        "Take down one split AC and fit it in the next room.",
        "Gulberg III",
        7000,
    )
    await d.bid("kashif", job, 6500, 480, "Includes 10 feet of new pipe.")
    await d.job(
        "ayesha",
        "Plumber",
        "Geyser needs checking",
        "The geyser takes a long time to heat up.",
        "F-7",
        to="bilal",
    )

    # A declined direct request and a job cancelled by its owner.
    job = await d.job(
        "ayesha",
        "Painter",
        "Paint the front gate",
        "One iron gate, black gloss paint.",
        "F-7",
        to="sajid",
    )
    await jobs.decline(db, d.users["sajid"], job, DeclineIn(note="I am away this week."))
    job = await d.job(
        "omar",
        "Electrician",
        "Install a UPS",
        "Connect a new UPS to the lights and fans.",
        "Gulberg III",
    )
    await jobs.cancel(db, d.users["omar"], job)

    await support.create(
        db,
        d.users["ayesha"],
        TicketIn(
            topic="ACCOUNT",
            subject="Change my phone number",
            message="I have a new mobile number. How can I change it on my account?",
        ),
    )

    # Last, because an OFFLINE worker cannot be sent a direct request (BR-12).
    for w in WORKERS:
        if w.availability != "AVAILABLE":
            await d.available(w.key, w.availability)


class InUse(Exception):
    """A real account has dealings with a demo account, so the demo data cannot be removed."""


def _emails() -> list[str]:
    return [EMAIL.format(key) for key in (*CUSTOMERS, *(w.key for w in WORKERS))]


async def _demo_ids(conn: Conn) -> list[int]:
    cur = await conn.execute("SELECT user_id FROM users WHERE email = ANY(%s)", (_emails(),))
    return [r["user_id"] for r in await cur.fetchall()]


async def exists(db: Database) -> bool:
    async with db.connection() as conn:
        return bool(await _demo_ids(conn))


async def remove(db: Database) -> None:
    """Delete the demo accounts and everything between them. Real accounts are never touched:
    if one has a booking, job or bid with a demo account, nothing is deleted."""
    try:
        async with db.transaction() as conn:
            ids = await _demo_ids(conn)
            for sql in (
                "DELETE FROM reviews WHERE customer_id = ANY(%(ids)s) AND worker_id = ANY(%(ids)s)",
                "DELETE FROM bookings"
                " WHERE customer_id = ANY(%(ids)s) AND worker_id = ANY(%(ids)s)",
                "DELETE FROM bids USING jobs WHERE jobs.job_id = bids.job_id"
                " AND jobs.customer_id = ANY(%(ids)s) AND bids.worker_id = ANY(%(ids)s)",
                "DELETE FROM jobs WHERE customer_id = ANY(%(ids)s)",
                "DELETE FROM users WHERE user_id = ANY(%(ids)s)",
            ):
                await conn.execute(sql, {"ids": ids})
    except psycopg.errors.ForeignKeyViolation as exc:
        raise InUse from exc


async def run(reset: bool) -> None:
    settings = get_settings()
    db = Database(settings)
    await db.open()
    try:
        if await exists(db):
            if not reset:
                sys.exit("The demo data is already there. Use --reset to rebuild it.")
            await remove(db)
        await build(db, settings, os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD))
    except InUse:
        sys.exit("A real account has used a demo account's jobs or bids. Nothing was deleted.")
    finally:
        await db.close()
    print(f"demo data added: {len(CUSTOMERS)} customers, {len(WORKERS)} workers")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--reset", action="store_true", help="rebuild existing demo data")
    args = parser.parse_args()
    # psycopg's async driver cannot use Windows' default Proactor loop.
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(run(args.reset), loop_factory=factory)


if __name__ == "__main__":
    main()

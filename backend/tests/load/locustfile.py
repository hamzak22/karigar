"""Load test: 50 users, p95 under 200 ms on the busy endpoints (NFR-PERF-1, 5; TBD-9).

Signs in as the demo accounts (seeds/demo.py), so it needs the demo data. It posts jobs and
bids as them: run `python -m seeds.demo --reset` afterwards to clear those out.

    uv run --group load locust -f tests/load/locustfile.py --headless \
        -u 50 -r 5 -t 2m -H http://127.0.0.1:8001 --csv load

The exit code is 1 when a target is missed or any request fails.
"""

import os
import random

from locust import HttpUser, between, events, task
from locust.runners import WorkerRunner

PASSWORD = os.environ.get("DEMO_PASSWORD", "karigar123")
TARGET_MS = 200
# The endpoints NFR-PERF-5 names.
TARGETS = [
    ("GET", "/jobs/feed"),
    ("GET", "/workers"),
    ("POST", "/jobs/{id}/bids"),
    ("GET", "/notifications/unread-count"),
]

CUSTOMERS = ["ayesha", "omar"]
WORKERS = ["bilal", "imran", "tariq", "naveed", "rashid", "kashif", "waseem", "fahad", "zahid"]

tokens: dict[str, dict] = {}  # one login per account, shared by its users
bid_on: set[tuple[str, int]] = set()  # a worker may bid once per job


class KarigarUser(HttpUser):
    abstract = True
    wait_time = between(1, 3)
    accounts: list[str] = []

    def on_start(self) -> None:
        self.account = random.choice(self.accounts)  # noqa: S311
        if self.account not in tokens:
            res = self.client.post(
                "/api/auth/login",
                json={"email": f"{self.account}.demo@example.com", "password": PASSWORD},
                name="/auth/login",
            )
            tokens[self.account] = res.json()
        self.me = tokens[self.account]["user"]
        self.client.headers["Authorization"] = f"Bearer {tokens[self.account]['access_token']}"

    def get(self, path: str, **params: object) -> dict:
        return self.client.get(f"/api{path}", params=params, name=path).json()

    @task(3)
    def unread(self) -> None:
        self.get("/notifications/unread-count")

    @task(1)
    def bookings(self) -> None:
        self.get("/bookings")


class Customer(KarigarUser):
    weight = 2
    accounts = CUSTOMERS

    @task(4)
    def search(self) -> None:
        self.get("/workers", city_id=self.me["city"]["city_id"], size=10)

    @task(2)
    def my_jobs(self) -> None:
        self.get("/jobs/mine")

    @task(1)
    def post_job(self) -> None:
        self.client.post(
            "/api/jobs",
            json={
                "category_id": random.randint(1, 6),  # noqa: S311
                "title": "Load test job",
                "description": "Posted by the load test; safe to delete.",
                "city_id": self.me["city"]["city_id"],
                "area": "Load test",
                "visibility": "PUBLIC",
            },
            name="/jobs",
        )


class Worker(KarigarUser):
    weight = 3
    accounts = WORKERS

    @task(5)
    def feed_and_bid(self) -> None:
        for job in self.get("/jobs/feed")["items"]:
            key = (self.account, job["job_id"])
            if job["has_bid"] or key in bid_on:
                continue
            bid_on.add(key)
            self.client.post(
                f"/api/jobs/{job['job_id']}/bids",
                json={"amount": 1500, "fee_type": "FLAT", "eta_minutes": 60},
                name="/jobs/{id}/bids",
            )
            return

    @task(1)
    def my_bids(self) -> None:
        self.get("/bids/mine")


@events.quitting.add_listener
def check_targets(environment, **_: object) -> None:  # type: ignore[no-untyped-def]
    if isinstance(environment.runner, WorkerRunner):
        return
    ok = environment.stats.total.num_failures == 0
    for method, name in TARGETS:
        entry = environment.stats.get(name, method)
        p95 = entry.get_response_time_percentile(0.95)
        passed = entry.num_requests > 0 and p95 < TARGET_MS
        ok &= passed
        print(
            f"{'PASS' if passed else 'MISS'}  {method} {name}: "
            f"p95 {p95:.0f} ms over {entry.num_requests} requests (target {TARGET_MS} ms)"
        )
    environment.process_exit_code = 0 if ok else 1

"""Builds docs/traceability.md: requirement -> tests -> result (NFR-TST-1).

Test names carry the IDs they prove: `test_req_bid_3_...` in pytest, `REQ-UI-5 ...` in
Vitest and Playwright. Run all three suites first, so their result files exist:

    uv run pytest --junitxml=test-results/pytest.xml          # in backend/
    npm test && npm run test:e2e                              # in frontend/
    uv run python scripts/traceability.py                     # in backend/
"""

import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
RESULTS = [
    ROOT / "backend/test-results/pytest.xml",
    ROOT / "frontend/test-results/unit.xml",
    ROOT / "frontend/test-results/e2e.xml",
]
OUT = ROOT / "docs/traceability.md"

# The IDs the implementation guide mentions, as the highest number in each group. Check it
# against the SRS, which is the authority.
NUMBERED = {
    "REQ-AUTH": 12, "REQ-PROF": 7, "REQ-CAT": 5, "REQ-JOB": 10, "REQ-BID": 8, "REQ-BOOK": 7,
    "REQ-LIFE": 9, "REQ-REV": 6, "REQ-SRCH": 6, "REQ-NTF": 6, "REQ-SAVE": 5, "REQ-UI": 9,
    "REQ-COM": 8, "BR": 15,
}  # fmt: skip
OTHERS = [
    "NFR-ADP-1", "NFR-MNT-1", "NFR-MNT-2", "NFR-MNT-3", "NFR-PERF-1", "NFR-PERF-2", "NFR-PERF-3",
    "NFR-PERF-5", "NFR-PERF-6", "NFR-PERF-7", "NFR-REL-1", "NFR-REL-3", "NFR-SAF-2", "NFR-SAF-3",
    "NFR-SAF-5", "NFR-SEC-1", "NFR-SEC-2", "NFR-SEC-3", "NFR-SEC-4", "NFR-SEC-8", "NFR-SEC-9",
    "NFR-TST-1", "NFR-USE-1", "NFR-USE-2", "NFR-USE-3",
]  # fmt: skip

# Checked by a test that is not named after them: ID -> (test, what it shows). The meaning of each
# ID comes from the guide and the code comments. The script stops if a test no longer exists.
BY_OTHER_TEST = {
    "REQ-CAT-1": ("test_migrations_are_recorded_and_seed_is_idempotent", "The seeded trades"),
    "REQ-CAT-2": ("test_migrations_are_recorded_and_seed_is_idempotent", "The seeded trades"),
    "REQ-JOB-9": ("test_br_10_address_and_phone_only_after_booking", "Address hidden until booked"),
    "REQ-BID-8": ("test_req_job_3_feed_shows_only_matching_open_jobs", "The worker's feed"),
    "REQ-BOOK-2": (
        "test_req_book_1_3_accept_creates_booking_and_settles_bids",
        "A scheduled booking at the bid's price",
    ),
    "REQ-LIFE-6": ("test_br_8_transition_table", "The job follows its booking"),
    "REQ-REV-6": (
        "test_br_13_rating_shown_to_one_decimal_with_recent_reviews",
        "Recent reviews on the public profile",
    ),
    "BR-14": ("golden path", "The safety notice before the first booking"),
    "NFR-ADP-1": (
        "test_migrations_are_recorded_and_seed_is_idempotent",
        "Trades and cities come from one seed file that can be run again",
    ),
    "NFR-PERF-2": ("test_req_srch_5_pages", "Lists come in pages of at most 20"),
    "NFR-PERF-6": (
        "test_req_book_4_concurrent_accepts_create_one_booking",
        "20 simultaneous accepts",
    ),
    "NFR-SAF-2": ("golden path", "Accepting a bid asks first"),
    "NFR-SEC-1": ("test_req_auth_4_password_is_stored_as_argon2id_hash", "Argon2id hashes"),
    "NFR-SEC-2": (
        "test_req_auth_6_token_carries_user_id_worker_flag_and_24h_expiry",
        "Signed 24-hour tokens",
    ),
    "NFR-SEC-3": ("test_req_ntf_5_owner_only", "One example; each feature has its own owner test"),
    "NFR-SEC-9": (
        "test_req_auth_12_five_failures_block_for_sixty_seconds",
        "Login throttling",
    ),
}

# Checked by reading the code or by a measurement, or not yet.
BY_INSPECTION = {
    "REQ-PROF-7": "Every profile change is made on the caller's own id, taken from the token.",
    "REQ-COM-4": "`core/errors.py` gives each kind of error its status; the API tests check them.",
    "REQ-JOB-10": "Nothing in the code closes a job because of its age.",
    "REQ-NTF-1": "All types and messages are in `services/notification_templates.py`.",
    "REQ-NTF-6": "Services add notifications on the connection of the change they describe.",
    "REQ-UI-8": "Header with the bell on every screen. Log out is on the Account page, not in the "
    "header as the guide has it.",
    "REQ-COM-7": "**Not checked**: needs the Supabase database.",
    "NFR-MNT-2": "Measured by pytest-cov; see the test report.",
    "NFR-PERF-1": "**Missed for sending a bid** in the local load test; see the test report.",
    "NFR-PERF-5": "**Missed for sending a bid** in the local load test; see the test report.",
    "NFR-PERF-7": "`migrations/002_indexes.sql` has an index for each main list.",
    "NFR-REL-1": "Services run each change in one `db.transaction()`.",
    "NFR-SAF-5": "The lint rule `react/no-danger` bans raw HTML.",
    "NFR-SEC-4": "Values are bound parameters; ruff flags SQL built from text.",
    "NFR-TST-1": "This file.",
    "NFR-USE-2": "**Not done**: the plan is in [usability-check.md](usability-check.md).",
    "NFR-USE-3": "Every main screen is in the tab bar, one tap from anywhere.",
}

_SNAKE = re.compile(r"(?:^|_)((?:req|nfr)_[a-z]+|br)((?:_\d+)+)(?=_|$)")
_DASHED = re.compile(r"\b((?:REQ|NFR)-[A-Z]+-\d+|BR-\d+)\b")


def ids_in(name: str) -> set[str]:
    """`test_req_bid_5_6_x` -> REQ-BID-5 and REQ-BID-6; only numbers written out count."""
    found = set(_DASHED.findall(name))
    for group, numbers in _SNAKE.findall(name.split("[", 1)[0]):
        prefix = group.upper().replace("_", "-")
        found |= {f"{prefix}-{n}" for n in numbers.strip("_").split("_")}
    return found


def outcome(case: ElementTree.Element) -> str:
    if case.find("failure") is not None or case.find("error") is not None:
        return "failed"
    return "skipped" if case.find("skipped") is not None else "passed"


def main() -> None:
    missing = [str(p) for p in RESULTS if not p.exists()]
    if missing:
        sys.exit("Run the tests first; no results at " + ", ".join(missing))

    tests: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    totals: dict[str, int] = defaultdict(int)
    by_name: dict[str, list[str]] = defaultdict(list)
    for path in RESULTS:
        for case in ElementTree.parse(path).iter("testcase"):  # noqa: S314 - our own files
            result = outcome(case)
            totals[result] += 1
            name = case.get("name", "")
            shown = name.split("[", 1)[0] if name.startswith("test_") else name.split(" › ")[-1]
            by_name[shown].append(result)
            for req in ids_in(name):
                tests[req][shown].append(result)

    known = [f"{g}-{n}" for g, top in NUMBERED.items() for n in range(1, top + 1)] + OTHERS
    known += sorted(set(tests) - set(known))
    covered = [r for r in known if r in tests]
    rest = [r for r in known if r not in tests]
    bare = [r for r in rest if r not in BY_OTHER_TEST and r not in BY_INSPECTION]

    lines = [
        "# Traceability matrix",
        "",
        f"Generated by `backend/scripts/traceability.py` on {date.today():%d %B %Y}. "
        "Do not edit by hand.",
        "",
        f"Test results: {totals['passed']} passed, {totals['failed']} failed, "
        f"{totals['skipped']} skipped.",
        "",
        f"Of {len(known)} IDs, {len(covered)} have at least one test named after them, "
        f"{len(rest) - len(bare)} have a note instead of a named test and "
        f"{len(bare)} are not matched yet. A "
        "named test covers the part its name describes, which may not be the whole requirement.",
        "",
        "The ID list comes from the implementation guide, not the SRS, so check it against the SRS "
        "before submitting.",
        "",
        "## IDs with named tests",
        "",
        "| ID | Result | Tests |",
        "| --- | --- | --- |",
    ]
    for req in covered:
        results = [r for rs in tests[req].values() for r in rs]
        ok = results.count("passed")
        verdict = "Pass" if ok == len(results) else f"**{ok} of {len(results)} passed**"
        names = "<br>".join(f"`{n}`" for n in sorted(tests[req]))
        lines.append(f"| {req} | {verdict} | {names} |")
    lines += [
        "",
        "## Checked another way, or still open",
        "",
        "These IDs have no test named after them.",
        "",
        "| ID | How it was checked | Result |",
        "| --- | --- | --- |",
    ]
    for req in rest:
        if req in BY_OTHER_TEST:
            wanted, shows = BY_OTHER_TEST[req]
            hits = {n: rs for n, rs in by_name.items() if wanted in n}
            if not hits:
                sys.exit(f"{req}: no test result for {wanted!r}; update BY_OTHER_TEST")
            ok = all(r == "passed" for rs in hits.values() for r in rs)
            lines.append(f"| {req} | {shows}: `{wanted}` | {'Pass' if ok else '**Failed**'} |")
        elif req in BY_INSPECTION:
            note = BY_INSPECTION[req]
            result = "**Open**" if note.startswith("**") else "By inspection"
            lines.append(f"| {req} | {note} | {result} |")
    lines += [
        "",
        "## Not matched to a test yet",
        "",
        "The guide does not say what these IDs require. Look each one up in the SRS, then name the "
        "test that covers it or write a new one. Many belong to features that are tested above.",
        "",
        ", ".join(bare) + ".",
        "",
    ]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{OUT}: {len(covered)} named, {len(rest) - len(bare)} other, {len(bare)} open")


if __name__ == "__main__":
    main()

"""Login throttling (REQ-AUTH-12, NFR-SEC-9, BR-15).

After `max_failures` failed logins for one e-mail within `window_s`, further attempts for that
e-mail get HTTP 429 for `cooldown_s`. It is a short delay, never an account lock (BR-15):
when the cool-down ends, the counter starts again from zero.

State is in memory. Karigar runs as one Render instance, so that is enough; a restart simply
clears the counters. The clock is injectable so tests do not need to sleep.
"""

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass
class _Entry:
    failures: deque[float] = field(default_factory=deque)
    blocked_until: float = 0.0


class LoginThrottle:
    def __init__(
        self,
        max_failures: int = 5,
        window_s: float = 600.0,
        cooldown_s: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 10_000,
    ) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self.cooldown_s = cooldown_s
        self.clock = clock
        self.max_keys = max_keys
        self._entries: dict[str, _Entry] = {}

    @staticmethod
    def _key(email: str) -> str:
        return email.strip().lower()

    def retry_after(self, email: str) -> int:
        """Seconds until this e-mail may try again; 0 when it is not blocked."""
        entry = self._entries.get(self._key(email))
        if entry is None:
            return 0
        remaining = entry.blocked_until - self.clock()
        return max(0, int(remaining + 0.999))

    def record_failure(self, email: str) -> None:
        now = self.clock()
        if len(self._entries) >= self.max_keys:
            self._prune(now)
        entry = self._entries.setdefault(self._key(email), _Entry())
        while entry.failures and now - entry.failures[0] > self.window_s:
            entry.failures.popleft()
        entry.failures.append(now)
        if len(entry.failures) >= self.max_failures:
            entry.blocked_until = now + self.cooldown_s
            entry.failures.clear()

    def record_success(self, email: str) -> None:
        self._entries.pop(self._key(email), None)

    def _prune(self, now: float) -> None:
        stale = [
            k
            for k, e in self._entries.items()
            if e.blocked_until <= now and (not e.failures or now - e.failures[-1] > self.window_s)
        ]
        for k in stale:
            del self._entries[k]
        if len(self._entries) >= self.max_keys:  # still full: drop the oldest half
            for k in list(self._entries)[: self.max_keys // 2]:
                del self._entries[k]

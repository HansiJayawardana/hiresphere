"""Circuit breaker with closed / open / half-open states and retry helper."""
import time
import threading
from enum import Enum
from typing import Callable, TypeVar

T = TypeVar("T")


class State(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 5, recovery_timeout: float = 30.0):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._state = State.CLOSED
        self._failures = 0
        self._opened_at = 0.0
        self._lock = threading.Lock()

    @property
    def state(self) -> State:
        with self._lock:
            if self._state == State.OPEN:
                if time.time() - self._opened_at >= self.recovery_timeout:
                    self._state = State.HALF_OPEN
            return self._state

    def record_success(self):
        with self._lock:
            self._failures = 0
            self._state = State.CLOSED

    def record_failure(self):
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._state = State.OPEN
                self._opened_at = time.time()

    def call(self, fn: Callable[[], T], fallback: Callable[[], T] | None = None) -> T:
        st = self.state
        if st == State.OPEN:
            if fallback:
                return fallback()
            raise RuntimeError(f"Circuit open: {self.name}")

        try:
            result = fn()
            self.record_success()
            return result
        except Exception:
            self.record_failure()
            if fallback:
                return fallback()
            raise


def retry_with_backoff(fn: Callable[[], T], attempts: int = 3, base_delay: float = 0.3) -> T:
    last = None
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as e:
            last = e
            if attempt < attempts - 1:
                time.sleep(base_delay * (2 ** attempt))
    raise last  # type: ignore[misc]

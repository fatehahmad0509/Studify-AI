import time
from collections import defaultdict, deque


class FailureLimiter:
    """Anahtar başına son `window` saniyedeki başarısız denemeleri sayan basit bellek-içi sınırlayıcı.

    Tek süreç içindir; birden fazla worker/instance varsa IP bazlı sınırlama proxy'de yapılmalıdır.
    """

    def __init__(self, max_failures: int, window: float):
        self.max_failures = max_failures
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last_sweep = time.monotonic()

    def _prune(self, key: str) -> deque[float]:
        hits = self._hits[key]
        cutoff = time.monotonic() - self.window
        while hits and hits[0] < cutoff:
            hits.popleft()
        if not hits:
            self._hits.pop(key, None)
            return deque()
        return hits

    def is_blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max_failures

    def _sweep(self) -> None:
        """Bir daha hiç sorgulanmayan anahtarların bellekte sonsuza dek kalmasını önler."""
        now = time.monotonic()
        if now - self._last_sweep < self.window:
            return
        self._last_sweep = now
        for key in list(self._hits):
            self._prune(key)

    def record_failure(self, key: str) -> None:
        self._sweep()
        self._prune(key)
        self._hits[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)


login_limiter = FailureLimiter(max_failures=10, window=15 * 60)

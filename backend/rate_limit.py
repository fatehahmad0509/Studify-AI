import logging
import time
from collections import defaultdict, deque

from .config import get_settings


class FailureLimiter:
    """Simple in-memory limiter that counts failed attempts per key in the last `window` seconds.

    It is per-process; with multiple workers/instances, IP-based limiting should be done at the proxy.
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
        """Prevents keys that are never queried again from staying in memory forever."""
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


_warned_proxy = False


def client_ip(request, trusted_proxy_hops: int) -> str:
    """Client IP. Behind a proxy, the Nth-from-last X-Forwarded-For entry (the one the proxy added) is used;
    entries further left are untrusted because the client can forge them."""
    global _warned_proxy
    if trusted_proxy_hops == 0 and not _warned_proxy and request.headers.get("x-forwarded-for"):
        _warned_proxy = True
        logging.getLogger("studify").warning(
            "X-Forwarded-For seen but TRUSTED_PROXY_HOPS=0: all users are counted as one under the proxy IP. "
            "If you are behind a proxy, set TRUSTED_PROXY_HOPS (1 for Render)."
        )
    if trusted_proxy_hops > 0:
        parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(parts) >= trusted_proxy_hops:
            return parts[-trusted_proxy_hops]
    return request.client.host if request.client else "unknown"


login_limiter = FailureLimiter(max_failures=10, window=15 * 60)
# Limits a single IP trying many different emails (a per-email limit cannot catch this).
login_ip_limiter = FailureLimiter(max_failures=30, window=15 * 60)
# Every registration attempt counts (successful or not); this prevents creating unlimited accounts to bypass quotas.
register_limiter = FailureLimiter(max_failures=get_settings().register_max_per_hour, window=60 * 60)

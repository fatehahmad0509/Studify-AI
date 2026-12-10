import logging
import time
from collections import defaultdict, deque

from .config import get_settings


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


_warned_proxy = False


def client_ip(request, trusted_proxy_hops: int) -> str:
    """İstemci IP'si. Proxy arkasındaysa X-Forwarded-For'un sondan N. girdisi (proxy'nin eklediği) kullanılır;
    soldaki girdiler istemci tarafından sahtelenebildiği için güvenilmez."""
    global _warned_proxy
    if trusted_proxy_hops == 0 and not _warned_proxy and request.headers.get("x-forwarded-for"):
        _warned_proxy = True
        logging.getLogger("studify").warning(
            "X-Forwarded-For görüldü ama TRUSTED_PROXY_HOPS=0: tüm kullanıcılar proxy IP'si altında tek sayılır. "
            "Proxy arkasındaysanız TRUSTED_PROXY_HOPS ayarlayın (Render için 1)."
        )
    if trusted_proxy_hops > 0:
        parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(parts) >= trusted_proxy_hops:
            return parts[-trusted_proxy_hops]
    return request.client.host if request.client else "unknown"


login_limiter = FailureLimiter(max_failures=10, window=15 * 60)
# Farklı e-postalarla deneme yapan tek bir IP'yi sınırlar (e-posta bazlı sınır bunu yakalayamaz).
login_ip_limiter = FailureLimiter(max_failures=30, window=15 * 60)
# Her kayıt denemesi sayılır (başarılı olsun olmasın); sınırsız hesap açıp kota atlatmayı engeller.
register_limiter = FailureLimiter(max_failures=get_settings().register_max_per_hour, window=60 * 60)

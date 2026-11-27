"""Per-client limits for costly on-demand character enrichment."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic


class CharacterEnrichmentLimiter:
    """Allow a bounded number of distinct character enrichments per client IP."""

    def __init__(self, max_characters: int = 5, window_seconds: int = 24 * 60 * 60):
        self.max_characters = max_characters
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[tuple[float, str]]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, client_ip: str, character_slug: str) -> tuple[bool, int]:
        """Record an enrichment request and return (allowed, remaining quota)."""
        now = monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            requests = self._requests[client_ip]
            while requests and requests[0][0] <= cutoff:
                requests.popleft()

            requested = {slug for _, slug in requests}
            if character_slug not in requested and len(requested) >= self.max_characters:
                return False, 0

            if character_slug not in requested:
                requests.append((now, character_slug))
                requested.add(character_slug)
            return True, self.max_characters - len(requested)

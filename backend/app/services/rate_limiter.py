"""
Lightweight, zero-dependency in-memory sliding-window rate limiter for MingalarMate.

IMPORTANT DEPLOYMENT NOTE:
- This limiter stores timestamps in process memory (per Cloud Run container instance).
- It is a per-instance limit, NOT a global limit across multiple instances.
  With Cloud Run configured to max-instances=2, effective peak rate across instances
  can be up to 2x the per-instance limit, and counters reset on cold starts.
- For strict global rate limiting across many instances, use a shared store (e.g., Redis)
  or Google Cloud Armor.
"""

import os
import time
import threading
from collections import deque
from typing import Dict, Deque
from fastapi import HTTPException, Request


def get_client_ip(request: Request) -> str:
    """
    Extracts the client IP safely without trusting arbitrary client-supplied headers.

    - On Google Cloud Run (detected via the platform-injected K_SERVICE env var),
      Google Front End (GFE) appends the verified connecting client IP to the end
      of X-Forwarded-For. Reading the rightmost entry prevents clients from spoofing
      arbitrary IPs by prepending fake X-Forwarded-For values.
    - Outside Cloud Run (local development), X-Forwarded-For is ignored and
      request.client.host is used directly.
    """
    running_on_cloud_run = bool(os.getenv("K_SERVICE"))
    if running_on_cloud_run:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                return parts[-1]

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class InMemoryRateLimiter:
    """Thread-safe per-instance sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int = 60, max_tracked_ips: int = 5000):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_tracked_ips = max_tracked_ips
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, request: Request, detail: str = "Too many requests. Please wait a minute and try again.") -> None:
        ip = get_client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            # Periodic safety cap so memory stays bounded under high-cardinality traffic
            if len(self._hits) > self.max_tracked_ips:
                stale_keys = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
                for k in stale_keys:
                    del self._hits[k]
                if len(self._hits) > self.max_tracked_ips:
                    self._hits.clear()

            bucket = self._hits.get(ip)
            if bucket is None:
                bucket = deque()
                self._hits[ip] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=429,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)

    def reset(self) -> None:
        """Clears stored buckets (useful for unit tests)."""
        with self._lock:
            self._hits.clear()


# Shared endpoint limiters (per Cloud Run instance)
chat_rate_limiter = InMemoryRateLimiter(max_requests=15, window_seconds=60)
feedback_rate_limiter = InMemoryRateLimiter(max_requests=5, window_seconds=60)
experience_submit_limiter = InMemoryRateLimiter(max_requests=10, window_seconds=60)
experience_upload_limiter = InMemoryRateLimiter(max_requests=12, window_seconds=60)

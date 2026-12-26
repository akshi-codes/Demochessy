from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import time
from collections import deque

import httpx

_TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def normalize_ip_bucket(raw_ip: str) -> str:
    """Group IPv6 addresses by /64 prefix; unwrap IPv4-mapped IPv6; keep IPv4 exact."""
    cleaned = raw_ip.strip()
    if not cleaned or cleaned == "unknown":
        return "unknown"
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError:
        return "unknown"
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def mint_session_token(secret: str, client_id: str, ttl_seconds: int, now_s: int | None = None) -> str:
    """Create a stateless HMAC-SHA256 signed session token bound to client_id and expiry."""
    issued = int(time.time()) if now_s is None else now_s
    payload = {"cid": client_id, "exp": issued + ttl_seconds}
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_session_token(secret: str, token: str | None, now_s: int | None = None) -> str | None:
    """Return client_id if token signature and expiry are valid, else None."""
    if not token or "." not in token:
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    payload_b64, sig_b64 = parts
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(_b64url_encode(expected_sig), sig_b64):
        return None
    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    cid = payload.get("cid")
    exp = payload.get("exp")
    if not isinstance(cid, str) or not isinstance(exp, int):
        return None
    current = int(time.time()) if now_s is None else now_s
    if exp < current:
        return None
    return cid


async def verify_turnstile_token(
    secret_key: str,
    token: str,
    remote_ip: str | None = None,
    expected_hostname: str = "",
    expected_action: str = "",
) -> bool:
    """Verify Cloudflare Turnstile token including optional hostname and action checks."""
    if not secret_key or not token or len(token) > 4096:
        return False
    form: dict[str, str] = {"secret": secret_key, "response": token}
    if remote_ip and remote_ip != "unknown":
        form["remoteip"] = remote_ip
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(_TURNSTILE_VERIFY_URL, data=form)
            resp.raise_for_status()
            body = resp.json()
    except (httpx.HTTPError, ValueError):
        return False
    if body.get("success") is not True:
        return False
    if expected_hostname:
        actual_host = str(body.get("hostname", "")).strip().lower()
        if actual_host != expected_hostname.strip().lower():
            return False
    if expected_action:
        actual_action = str(body.get("action", "")).strip()
        if actual_action != expected_action.strip():
            return False
    return True


class SlidingWindowLimiter:
    """Simple in-memory per-key sliding-window rate limiter."""

    def __init__(self, limit: int, window_s: float = 60.0) -> None:
        self.limit = max(1, limit)
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now_s: float | None = None) -> bool:
        now = time.monotonic() if now_s is None else now_s
        cutoff = now - self.window_s
        bucket = self._hits.get(key)
        if bucket is None:
            bucket = deque()
            self._hits[key] = bucket
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(now)
        if len(self._hits) > 10_000:
            stale = [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]
            for k in stale:
                self._hits.pop(k, None)
        return True

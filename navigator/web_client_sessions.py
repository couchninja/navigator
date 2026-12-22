from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from time import perf_counter

from simulate.astronomy.constants import PointingTarget
from simulate.astronomy.simulation_clock import SimulationClock

NAVIGATOR_CLIENT_COOKIE = "navigator_client"
_MAX_SESSIONS = 500
_CLIENT_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


@dataclass
class WebClientSession:
    target: PointingTarget = PointingTarget.EARTH_ROTATION
    clock: SimulationClock = field(default_factory=SimulationClock)
    last_access: float = field(default_factory=perf_counter)


class WebClientRegistry:
    def __init__(self, *, max_sessions: int = _MAX_SESSIONS) -> None:
        self._max_sessions = max_sessions
        self._sessions: dict[str, WebClientSession] = {}

    def session(self, client_id: str) -> WebClientSession:
        if not is_valid_client_id(client_id):
            raise ValueError("invalid client id")
        now = perf_counter()
        entry = self._sessions.get(client_id)
        if entry is None:
            self._evict_if_needed()
            entry = WebClientSession(last_access=now)
            self._sessions[client_id] = entry
        else:
            entry.last_access = now
        return entry

    def _evict_if_needed(self) -> None:
        if len(self._sessions) < self._max_sessions:
            return
        oldest_id = min(self._sessions, key=lambda key: self._sessions[key].last_access)
        del self._sessions[oldest_id]


def is_valid_client_id(client_id: str) -> bool:
    return bool(_CLIENT_ID_PATTERN.fullmatch(client_id))


def new_client_id() -> str:
    return uuid.uuid4().hex


def parse_cookie_header(cookie_header: str | None) -> dict[str, str]:
    if not cookie_header:
        return {}
    cookies: dict[str, str] = {}
    for part in cookie_header.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        cookies[name.strip()] = value.strip()
    return cookies


def navigator_client_from_cookies(cookies: dict[str, str]) -> str | None:
    raw = cookies.get(NAVIGATOR_CLIENT_COOKIE)
    if raw is None or not is_valid_client_id(raw):
        return None
    return raw


def set_cookie_header(client_id: str) -> str:
    return f"{NAVIGATOR_CLIENT_COOKIE}={client_id}; Path=/; HttpOnly; SameSite=Lax"

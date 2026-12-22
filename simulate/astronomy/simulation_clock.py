"""Wall-clock-driven simulation time for the navigator and web scene."""

from __future__ import annotations

from threading import Lock
from time import perf_counter

from astropy import units as u
from astropy.time import Time

from simulate.astronomy.utils.ephemeris import current_time

TIME_SCALE_REALTIME = 1.0
TIME_SCALE_ONE_MINUTE_PER_SECOND = 60.0
TIME_SCALE_ONE_HOUR_PER_SECOND = 3600.0
TIME_SCALE_ONE_DAY_PER_SECOND = 86_400.0
TIME_SCALE_ONE_MONTH_PER_SECOND = 86_400.0 * 30.0

TIME_SCALE_PRESETS: dict[str, float] = {
    "realtime": TIME_SCALE_REALTIME,
    "minute": TIME_SCALE_ONE_MINUTE_PER_SECOND,
    "hour": TIME_SCALE_ONE_HOUR_PER_SECOND,
    "day": TIME_SCALE_ONE_DAY_PER_SECOND,
    "month": TIME_SCALE_ONE_MONTH_PER_SECOND,
}

TIME_SCALE_LABELS: dict[str, str] = {
    "realtime": "Realtime",
    "minute": "1 minute / second",
    "hour": "1 hour / second",
    "day": "1 day / second",
    "month": "1 month / second",
}


class SimulationClock:
    def __init__(self) -> None:
        self._lock = Lock()
        self._start_time: Time | None = None
        self._wall_start: float | None = None
        self._time_scaling = TIME_SCALE_REALTIME

    def reset(self) -> None:
        with self._lock:
            self._start_time = None
            self._wall_start = None
            self._time_scaling = TIME_SCALE_REALTIME

    def time_scaling(self) -> float:
        return self._time_scaling

    def active_preset(self) -> str | None:
        scale = self._time_scaling
        for name, preset_scale in TIME_SCALE_PRESETS.items():
            if scale == preset_scale:
                return name
        return None

    def time_scale_label(self) -> str:
        preset = self.active_preset()
        if preset is not None:
            return TIME_SCALE_LABELS[preset]
        return f"{self._time_scaling:g}×"

    def simulation_time(self) -> Time:
        with self._lock:
            self._ensure_initialized_locked()
            assert self._wall_start is not None
            assert self._start_time is not None
            elapsed = perf_counter() - self._wall_start
            return self._start_time + elapsed * self._time_scaling * u.second

    def set_time_scaling(self, scale: float) -> None:
        if scale <= 0.0:
            raise ValueError("time scale must be positive")
        with self._lock:
            self._ensure_initialized_locked()
            assert self._wall_start is not None
            assert self._start_time is not None
            elapsed = perf_counter() - self._wall_start
            now_sim = self._start_time + elapsed * self._time_scaling * u.second
            self._start_time = now_sim
            self._wall_start = perf_counter()
            self._time_scaling = scale

    def set_time_scale_preset(self, name: str) -> None:
        try:
            scale = TIME_SCALE_PRESETS[name]
        except KeyError as exc:
            raise ValueError(f"unknown time scale preset: {name}") from exc
        self.set_time_scaling(scale)

    def sync_to_realtime(self) -> None:
        with self._lock:
            self._start_time = current_time()
            self._wall_start = perf_counter()
            self._time_scaling = TIME_SCALE_REALTIME

    def reanchor_wall_clock(self) -> None:
        """Ignore wall time since the last anchor (e.g. after slow scene setup)."""
        with self._lock:
            self._ensure_initialized_locked()
            assert self._wall_start is not None
            self._wall_start = perf_counter()

    def time_scale_status_payload(self) -> dict[str, object]:
        time = self.simulation_time()
        preset = self.active_preset()
        return {
            "time_iso": time.iso,
            "time_scaling": self.time_scaling(),
            "preset": preset,
            "label": self.time_scale_label(),
            "presets": list(TIME_SCALE_PRESETS.keys()),
        }

    def _ensure_initialized_locked(self) -> None:
        if self._start_time is None:
            self._start_time = current_time()
            self._wall_start = perf_counter()


_GLOBAL_CLOCK = SimulationClock()


def global_simulation_clock() -> SimulationClock:
    return _GLOBAL_CLOCK


def reset_simulation_clock() -> None:
    _GLOBAL_CLOCK.reset()


def time_scaling() -> float:
    return _GLOBAL_CLOCK.time_scaling()


def active_preset() -> str | None:
    return _GLOBAL_CLOCK.active_preset()


def time_scale_label() -> str:
    return _GLOBAL_CLOCK.time_scale_label()


def simulation_time() -> Time:
    return _GLOBAL_CLOCK.simulation_time()


def set_time_scaling(scale: float) -> None:
    _GLOBAL_CLOCK.set_time_scaling(scale)


def set_time_scale_preset(name: str) -> None:
    _GLOBAL_CLOCK.set_time_scale_preset(name)


def sync_to_realtime() -> None:
    _GLOBAL_CLOCK.sync_to_realtime()


def reanchor_wall_clock() -> None:
    _GLOBAL_CLOCK.reanchor_wall_clock()


def time_scale_status_payload() -> dict[str, object]:
    return _GLOBAL_CLOCK.time_scale_status_payload()

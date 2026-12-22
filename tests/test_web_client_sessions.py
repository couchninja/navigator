import uuid

from navigator.web_client_sessions import (
    WebClientRegistry,
    is_valid_client_id,
    navigator_client_from_cookies,
    parse_cookie_header,
)
from simulate.astronomy.constants import PointingTarget
from simulate.astronomy.simulation_clock import TIME_SCALE_ONE_DAY_PER_SECOND


def test_client_id_validation() -> None:
    valid = uuid.uuid4().hex
    assert is_valid_client_id(valid)
    assert not is_valid_client_id("not-a-uuid")
    assert not is_valid_client_id(valid + "0")


def test_registry_isolates_clients() -> None:
    registry = WebClientRegistry()
    first_id = uuid.uuid4().hex
    second_id = uuid.uuid4().hex
    first = registry.session(first_id)
    second = registry.session(second_id)
    first.target = PointingTarget.SUN
    second.target = PointingTarget.MOON
    first.clock.set_time_scale_preset("day")
    second.clock.set_time_scale_preset("minute")
    assert registry.session(first_id).target == PointingTarget.SUN
    assert registry.session(second_id).target == PointingTarget.MOON
    assert registry.session(first_id).clock.time_scaling() == TIME_SCALE_ONE_DAY_PER_SECOND
    assert registry.session(second_id).clock.time_scaling() == 60.0


def test_parse_cookie_header() -> None:
    client_id = uuid.uuid4().hex
    cookies = parse_cookie_header(f"navigator_client={client_id}; other=value")
    assert navigator_client_from_cookies(cookies) == client_id

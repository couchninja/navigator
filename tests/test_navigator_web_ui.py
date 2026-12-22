import gzip
import json
import zlib
from collections.abc import Iterator
from typing import Any, cast

import pytest

from gpio.button_menu import ButtonMenu
from navigator.web_client_sessions import WebClientRegistry
from navigator.web_ui import (
    LogBuffer,
    _choose_content_encoding,
    _http_response,
    _index_html,
    _index_response_headers,
    _isolated_status_payload,
    _status_include_logs,
    _status_payload,
    _viewer_asset,
    _web_status_payload,
    begin_navigator_session,
    capture_stdout,
    navigator_session_id,
    web_listen_port,
    web_port_for_platform,
)
from simulate.astronomy.constants import PointingTarget


@pytest.fixture
def button_menu() -> Iterator[ButtonMenu]:
    menu = ButtonMenu()
    menu.__enter__()
    yield menu
    menu.__exit__(None, None, None)


def test_index_html_includes_target_buttons() -> None:
    begin_navigator_session()
    html = _index_html()
    session = navigator_session_id()
    assert f'name="navigator-session" content="{session}"' in html
    assert f"/viewer.js?v={session}" in html
    for target in PointingTarget:
        assert f'data-target="{target.value}"' in html
        assert target.label in html
    assert "Next target" not in html
    assert 'id="server-status"' in html
    assert "Server connected" in html
    assert "target-buttons-col" in html
    assert 'timeScale.preset === "realtime"' not in html
    assert "rgba(40, 80, 55" not in html


def test_status_payload_includes_target_and_logs(button_menu: ButtonMenu) -> None:
    log_buffer = LogBuffer()
    with capture_stdout(log_buffer):
        print("hello navigator")
    payload = _status_payload(button_menu, log_buffer, include_logs=True)
    assert payload["target"] == PointingTarget.EARTH_ROTATION.value
    assert payload["target_label"] == "Earth rotation"
    assert payload["speed_km_h"] is not None
    logs = payload["logs"]
    assert isinstance(logs, list)
    assert "hello navigator" in logs


def test_status_payload_omits_speed_for_sun(button_menu: ButtonMenu) -> None:
    button_menu.select_target(PointingTarget.SUN)
    payload = _status_payload(button_menu, LogBuffer(), include_logs=False)
    assert payload["speed_km_h"] is None


def test_status_payload_omits_logs_when_not_requested(button_menu: ButtonMenu) -> None:
    log_buffer = LogBuffer()
    with capture_stdout(log_buffer):
        print("hidden")
    payload = _status_payload(button_menu, log_buffer, include_logs=False)
    assert "logs" not in payload


def test_status_include_logs_query() -> None:
    assert not _status_include_logs("/api/status")
    assert _status_include_logs("/api/status?logs=1")
    assert _status_include_logs("/api/status?logs")


def test_status_payload_json_serializable(button_menu: ButtonMenu) -> None:
    payload = _status_payload(button_menu, LogBuffer(), include_logs=False)
    json.dumps(payload)


def test_web_status_payload_combines_ui_fields(button_menu: ButtonMenu) -> None:
    begin_navigator_session()
    payload = _web_status_payload(button_menu, LogBuffer(), include_logs=False)
    assert payload["target"] == PointingTarget.EARTH_ROTATION.value
    assert payload["session"] == navigator_session_id()
    time_scale = cast(dict[str, Any], payload["time_scale"])
    assert "preset" in time_scale
    assert time_scale["time_iso"]
    json.dumps(payload)


def test_web_port_differs_on_darwin() -> None:
    assert web_port_for_platform("darwin") == 18765
    assert web_port_for_platform("linux") == 8765


def test_web_listen_port_uses_port_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "8080")
    assert web_listen_port("linux") == 8080


def test_web_listen_port_falls_back_to_platform_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PORT", raising=False)
    assert web_listen_port("linux") == 8765


def test_viewer_asset_serves_earth_texture_from_dist() -> None:
    asset = _viewer_asset("/textures/land_shallow_topo_2048.jpg")
    assert asset is not None
    body, content_type = asset
    assert content_type == "image/jpeg"
    assert len(body) > 100_000


def test_viewer_asset_rejects_path_traversal() -> None:
    assert _viewer_asset("/textures/../web_ui.py") is None


def test_viewer_asset_rejects_standalone_shell_files() -> None:
    assert _viewer_asset("/index.html") is None
    assert _viewer_asset("/manifest.webmanifest") is None
    assert _viewer_asset("/workbox-deadbeef.js") is None
    assert _viewer_asset("/sw.js") is None


def test_isolated_status_payload_per_client(button_menu: ButtonMenu) -> None:
    begin_navigator_session()
    registry = WebClientRegistry()
    first_id = "a" * 32
    second_id = "b" * 32
    first = registry.session(first_id)
    second = registry.session(second_id)
    first.target = PointingTarget.SUN
    second.target = PointingTarget.MOON
    first.clock.set_time_scale_preset("day")
    second.clock.set_time_scale_preset("minute")
    log_buffer = LogBuffer()
    first_payload = _isolated_status_payload(first, log_buffer, include_logs=False)
    second_payload = _isolated_status_payload(second, log_buffer, include_logs=False)
    assert first_payload["target"] == PointingTarget.SUN.value
    assert second_payload["target"] == PointingTarget.MOON.value
    first_scale = cast(dict[str, Any], first_payload["time_scale"])
    second_scale = cast(dict[str, Any], second_payload["time_scale"])
    assert first_scale["preset"] == "day"
    assert second_scale["preset"] == "minute"
    shared_payload = _web_status_payload(button_menu, log_buffer, include_logs=False)
    assert shared_payload["target"] == PointingTarget.EARTH_ROTATION.value
    button_menu.select_target(PointingTarget.SUN)
    assert button_menu.selected_button["target"] == PointingTarget.SUN


def test_index_response_headers_sets_client_cookie_when_isolated() -> None:
    registry = WebClientRegistry()
    headers = _index_response_headers(
        client_isolation=True,
        cookie_header=None,
        registry=registry,
    )
    cookie = headers["Set-Cookie"]
    assert cookie.startswith("navigator_client=")
    assert "HttpOnly" in cookie
    client_id = cookie.removeprefix("navigator_client=").split(";", 1)[0]
    assert registry.session(client_id).target == PointingTarget.EARTH_ROTATION


def test_navigator_session_changes_each_run() -> None:
    first = begin_navigator_session()
    second = begin_navigator_session()
    assert len(first) == 32
    assert len(second) == 32
    assert first != second
    assert navigator_session_id() == second


def test_choose_content_encoding_respects_quality() -> None:
    assert _choose_content_encoding("gzip, deflate, br") == "gzip"
    assert _choose_content_encoding("deflate, gzip;q=0.8") == "deflate"
    assert _choose_content_encoding("deflate;q=0.5, gzip") == "gzip"


def test_http_response_gzip_when_accepted() -> None:
    body = b'{"data":"' + b"x" * 600 + b'"}'
    raw = _http_response(200, body, "application/json", accept_encoding="gzip")
    header, payload = raw.split(b"\r\n\r\n", 1)
    assert b"Content-Encoding: gzip\r\n" in header
    assert gzip.decompress(payload) == body


def test_http_response_skips_small_and_images() -> None:
    small = _http_response(200, b"{}", "application/json", accept_encoding="gzip")
    assert b"Content-Encoding:" not in small

    jpeg = b"\xff\xd8" + b"x" * 600
    image = _http_response(200, jpeg, "image/jpeg", accept_encoding="gzip")
    assert b"Content-Encoding:" not in image


def test_http_response_deflate_when_requested() -> None:
    body = b"alpha " * 200
    raw = _http_response(200, body, "text/plain", accept_encoding="deflate")
    header, payload = raw.split(b"\r\n\r\n", 1)
    assert b"Content-Encoding: deflate\r\n" in header
    assert zlib.decompress(payload) == body

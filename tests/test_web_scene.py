import json

import numpy as np
from astropy import units as u
from astropy.coordinates import SkyCoord
from trimesh.transformations import transform_points

from gpio.button_config import pointing_target_button_rgba
from simulate.astronomy.constants import PointingTarget
from simulate.astronomy.earth_sun_scene import pointing_arrow_name
from simulate.astronomy.simulation_clock import SimulationClock, set_time_scale_preset, time_scaling
from simulate.astronomy.web_scene import reset_web_scene_cache, scene_snapshot_payload


def _path_world_segment(path: dict) -> np.ndarray:
    matrix = np.array(path["matrix"], dtype=float).reshape(4, 4).T
    segment = path["segments"][0]
    points = np.array(segment, dtype=float)
    return transform_points(points, matrix)


def test_scene_snapshot_json_serializable() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.EARTH_ROTATION)
    json.dumps(payload)
    body_names = {body["name"] for body in payload["bodies"]}
    assert "earth" in body_names
    assert "sun" in body_names
    assert "observer" in body_names
    assert "time_iso" not in payload
    assert "pointing_target" not in payload
    path_names = {path["name"] for path in payload["paths"]}
    assert "earth_orbit" in path_names
    assert "moon_orbit" in path_names
    assert "iss_orbit" not in path_names
    arrow_names = {arrow["name"] for arrow in payload["arrows"]}
    assert pointing_arrow_name(PointingTarget.EARTH_ROTATION) in arrow_names
    assert "cmb_dipole_arrow" in arrow_names
    assert len(arrow_names) == len(PointingTarget) + 1


def test_scene_snapshot_includes_all_pointing_arrows_regardless_of_target() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.MOON)
    arrow_names = {arrow["name"] for arrow in payload["arrows"]}
    for target in PointingTarget:
        assert pointing_arrow_name(target) in arrow_names
    assert "cmb_dipole_arrow" in arrow_names


def test_moon_stays_on_orbit_path_at_high_time_scale() -> None:
    from astropy.time import Time

    from simulate.astronomy.constants import CAMERA_DISTANCE_EARTH_RADII, EARTH_RADIUS_AU, ROOT_FRAME
    from simulate.astronomy.earth_sun_scene import build_earth_sun_scene, update_earth_sun_scene
    from simulate.astronomy.simulation_clock import set_time_scale_preset

    set_time_scale_preset("day")
    reset_web_scene_cache()
    time = Time("2026-06-15T12:00:00", scale="utc")
    scene = build_earth_sun_scene(time)
    camera_distance = CAMERA_DISTANCE_EARTH_RADII * EARTH_RADIUS_AU
    last_moon = None
    for day in range(3):
        t = time + day * u.day
        last_orbit, last_moon, last_iss = update_earth_sun_scene(
            scene,
            t,
            None,
            camera_distance,
            last_moon_orbit_time=last_moon,
            last_iss_orbit_time=None,
        )
        _ = last_orbit, last_iss
        moon_transform, geometry_name = scene.graph.get("moon", ROOT_FRAME)
        moon = moon_transform[:3, 3]
        orbit_transform, orbit_geometry_name = scene.graph.get("moon_orbit", ROOT_FRAME)
        orbit = scene.geometry[orbit_geometry_name]
        orbit_points = transform_points(orbit.vertices[orbit.entities[0].points], orbit_transform)
        moon_on_orbit = float(np.min(np.linalg.norm(orbit_points - moon, axis=1)))
        assert moon_on_orbit < 1e-5, f"day offset {day}"


def test_moon_orbit_loops_near_earth() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.MOON)
    earth = next(body for body in payload["bodies"] if body["name"] == "earth")
    moon = next(body for body in payload["bodies"] if body["name"] == "moon")
    moon_orbit = next(path for path in payload["paths"] if path["name"] == "moon_orbit")
    earth_position = np.array(earth["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    moon_position = np.array(moon["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    orbit_points = _path_world_segment(moon_orbit)
    distances_from_earth = np.linalg.norm(orbit_points - earth_position, axis=1)
    mean_distance = float(np.mean(distances_from_earth))
    assert 0.002 < mean_distance < 0.003
    moon_on_orbit = float(np.min(np.linalg.norm(orbit_points - moon_position, axis=1)))
    assert moon_on_orbit < 1e-6


def test_iss_stays_on_orbit_path_between_rebuilds() -> None:
    from astropy.time import Time

    from simulate.astronomy.constants import CAMERA_DISTANCE_EARTH_RADII, EARTH_RADIUS_AU, ROOT_FRAME
    from simulate.astronomy.earth_sun_scene import build_earth_sun_scene, update_earth_sun_scene
    from simulate.astronomy.simulation_clock import set_time_scale_preset

    set_time_scale_preset("realtime")
    reset_web_scene_cache()
    time = Time("2026-06-15T12:00:00", scale="utc")
    scene = build_earth_sun_scene(time)
    scene.metadata["pointing_target"] = PointingTarget.ISS
    camera_distance = CAMERA_DISTANCE_EARTH_RADII * EARTH_RADIUS_AU
    last_orbit, last_moon, last_iss = update_earth_sun_scene(
        scene,
        time,
        None,
        camera_distance,
        last_moon_orbit_time=None,
        last_iss_orbit_time=None,
    )
    for minutes in range(1, 16):
        t = time + minutes * u.minute
        last_orbit, last_moon, last_iss = update_earth_sun_scene(
            scene,
            t,
            last_orbit,
            camera_distance,
            last_moon_orbit_time=last_moon,
            last_iss_orbit_time=last_iss,
        )
        iss_transform, _ = scene.graph.get("iss", ROOT_FRAME)
        iss = iss_transform[:3, 3]
        orbit_transform, orbit_geometry_name = scene.graph.get("iss_orbit", ROOT_FRAME)
        orbit = scene.geometry[orbit_geometry_name]
        orbit_points = transform_points(orbit.vertices[orbit.entities[0].points], orbit_transform)
        iss_on_orbit = float(np.min(np.linalg.norm(orbit_points - iss, axis=1)))
        assert iss_on_orbit < 1e-5, f"minute offset {minutes}"


def test_iss_orbit_omitted_when_not_pointing_at_iss() -> None:
    reset_web_scene_cache()
    scene_snapshot_payload(PointingTarget.ISS)
    payload = scene_snapshot_payload(PointingTarget.MOON)
    path_names = {path["name"] for path in payload["paths"]}
    assert "iss_orbit" not in path_names


def test_iss_orbit_loops_near_earth() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.ISS)
    earth = next(body for body in payload["bodies"] if body["name"] == "earth")
    iss = next(body for body in payload["bodies"] if body["name"] == "iss")
    iss_orbit = next(path for path in payload["paths"] if path["name"] == "iss_orbit")
    earth_position = np.array(earth["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    iss_position = np.array(iss["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    geocentric_distance = float(np.linalg.norm(iss_position - earth_position))
    assert 0.00004 < geocentric_distance < 0.0002
    orbit_points = _path_world_segment(iss_orbit)
    iss_on_orbit = float(np.min(np.linalg.norm(orbit_points - iss_position, axis=1)))
    assert iss_on_orbit < 1e-6


def test_observer_arrow_color_matches_button_for_target() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.SUN)
    observer_arrow = next(a for a in payload["arrows"] if a["name"] == pointing_arrow_name(PointingTarget.SUN))
    expected = pointing_target_button_rgba(PointingTarget.SUN)
    assert observer_arrow["color"] == expected[:3]


def test_inertial_to_root_rotation_aligns_galactic_center_with_sagittarius() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.MILKY_WAY_CENTER)
    rotation = np.array(payload["inertial_to_root_rotation"], dtype=float).reshape(3, 3).T
    galactic_center = next(body for body in payload["bodies"] if body["name"] == "galactic_center")
    marker_direction = np.array(galactic_center["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    marker_direction /= np.linalg.norm(marker_direction)

    sgr_a = SkyCoord(ra=266.416 * u.deg, dec=-29.0078 * u.deg, frame="icrs").transform_to(
        "geocentricmeanecliptic",
    )
    ecliptic_direction = np.array(sgr_a.cartesian.xyz.value, dtype=float)
    ecliptic_direction /= np.linalg.norm(ecliptic_direction)

    sky_direction = rotation @ ecliptic_direction
    assert np.dot(sky_direction, marker_direction) > 0.999


def test_scene_snapshot_omits_ephemeris_orbit_paths_when_disabled() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.MOON, include_ephemeris_orbit_paths=False)
    path_names = {path["name"] for path in payload["paths"]}
    assert "earth_orbit" not in path_names
    assert "moon_orbit" not in path_names
    assert "galactic_orbit" not in path_names
    assert "earth_axis" in path_names


def test_scene_snapshot_omits_viewer_static_metadata() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.EARTH_ROTATION)
    assert set(payload.keys()) == {
        "simulation_time_iso",
        "inertial_to_root_rotation",
        "bodies",
        "paths",
        "parametric_orbits",
        "arrows",
    }
    body = next(item for item in payload["bodies"] if item["name"] == "earth")
    assert "label" not in body


def test_scene_snapshot_includes_observer_velocity_arrow_geometry() -> None:
    reset_web_scene_cache()
    payload = scene_snapshot_payload(PointingTarget.EARTH_ROTATION)
    observer_arrow = next(
        a for a in payload["arrows"] if a["name"] == pointing_arrow_name(PointingTarget.EARTH_ROTATION)
    )
    assert observer_arrow["distance_anchor"] == "observer"
    assert len(observer_arrow["base"]) == 3
    assert len(observer_arrow["direction"]) == 3


def test_pointing_arrow_matches_trimesh_graph_in_root_frame() -> None:
    from simulate.astronomy import web_scene
    from simulate.astronomy.constants import ROOT_FRAME

    reset_web_scene_cache()
    target = PointingTarget.MOON
    payload = scene_snapshot_payload(target)
    from simulate.astronomy.simulation_clock import global_simulation_clock

    scene = web_scene._ensure_scene(global_simulation_clock())
    graph_world, _ = scene.graph.get("observer_velocity_arrow", ROOT_FRAME)
    payload_arrow = next(a for a in payload["arrows"] if a["name"] == pointing_arrow_name(target))
    graph_direction = graph_world[:3, 2].astype(float)
    graph_direction /= np.linalg.norm(graph_direction)
    assert np.allclose(graph_direction, payload_arrow["direction"], atol=1e-6)
    assert np.allclose(graph_world[:3, 3], payload_arrow["base"], atol=1e-6)


def test_observer_velocity_arrow_shaft_starts_beyond_observer_marker() -> None:
    reset_web_scene_cache()
    from simulate.astronomy.constants import OBSERVER_VELOCITY_ARROW_SHAFT_START_OBSERVER_RADIUS_MULTIPLE

    payload = scene_snapshot_payload(PointingTarget.EARTH_ROTATION)
    observer = next(body for body in payload["bodies"] if body["name"] == "observer")
    observer_arrow = next(
        a for a in payload["arrows"] if a["name"] == pointing_arrow_name(PointingTarget.EARTH_ROTATION)
    )
    observer_position = np.array(observer["matrix"], dtype=float).reshape(4, 4).T[:3, 3]
    arrow_base = np.array(observer_arrow["base"], dtype=float)
    gap = np.linalg.norm(arrow_base - observer_position)
    expected_gap = OBSERVER_VELOCITY_ARROW_SHAFT_START_OBSERVER_RADIUS_MULTIPLE * observer["radius"]
    assert np.isclose(gap, expected_gap, rtol=1e-6, atol=2e-11)


def test_scene_snapshot_per_clock_does_not_mutate_global() -> None:
    reset_web_scene_cache()
    set_time_scale_preset("hour")
    assert time_scaling() == 3600.0
    local = SimulationClock()
    local.set_time_scale_preset("day")
    json.dumps(scene_snapshot_payload(PointingTarget.EARTH_ROTATION, clock=local))
    assert time_scaling() == 3600.0
    local.set_time_scale_preset("minute")
    assert local.time_scaling() == 60.0

import json
import subprocess
from types import SimpleNamespace

import pytest

from panel.controller import Controller
from phone.node.heartbeat import battery_safe, collect_heartbeat, collect_telemetry, sign_heartbeat, verify_heartbeat


def commands(battery, wifi):
    def run(command, **kwargs):
        assert kwargs == {"capture_output": True, "text": True, "timeout": 10, "check": True}
        value = battery if command == ["termux-battery-status"] else wifi
        if isinstance(value, Exception):
            raise value
        return SimpleNamespace(stdout=json.dumps(value))
    return run


def test_collects_only_panel_telemetry():
    result = collect_telemetry(run=commands(
        {"percentage": 82, "plugged": "PLUGGED_USB", "temperature": 30},
        {"supplicant_state": "COMPLETED", "ssid": "private-network"},
    ))
    assert result == {"battery": 82, "charging": True, "wifi": True}


@pytest.mark.parametrize("plugged", ["PLUGGED_AC", "PLUGGED_USB", "PLUGGED_WIRELESS"])
def test_external_power(plugged):
    assert collect_telemetry(run=commands({"plugged": plugged}, {})) == {"charging": True}


def test_disconnected_and_unplugged():
    assert collect_telemetry(run=commands(
        {"plugged": "UNPLUGGED"}, {"supplicant_state": "DISCONNECTED"}
    )) == {"charging": False, "wifi": False}


@pytest.mark.parametrize("value", [-1, 101, True, 3.5, "50", None])
def test_bad_battery_readings_are_omitted(value):
    assert collect_telemetry(run=commands({"percentage": value}, {})) == {}


def test_failed_commands_do_not_invent_readings():
    assert collect_telemetry(run=commands(
        FileNotFoundError(), subprocess.TimeoutExpired("wifi", 10)
    )) == {}


def test_nested_wifi_and_bad_shapes():
    assert collect_telemetry(run=commands(
        {"plugged": [], "status": []},
        {"supplicant_info": {"wifi_info": {"supplicant_state": "COMPLETED"}}},
    )) == {"wifi": True}


def test_plugged_but_not_charging():
    assert collect_telemetry(run=commands(
        {"plugged": "PLUGGED_USB", "status": "NOT_CHARGING"}, {}
    )) == {"charging": False}


def test_heartbeat_matches_panel_contract(tmp_path):
    snapshot = {
        "node_id": "phone", "model_id": None, "tier": None, "queue_depth": 0,
        "current_job": None, "power": None, "disk": None, "ram": None,
        "last_error": None, "allowance_state": None, "sequence": 1,
        "progress_version": 0, "battery": 1, "wifi": True,
    }
    heartbeat = collect_heartbeat(snapshot, run=commands(
        {"percentage": 72, "plugged": "UNPLUGGED"}, {}
    ))
    assert heartbeat["battery"] == 72
    assert heartbeat["charging"] is False
    assert "wifi" not in heartbeat
    assert snapshot["battery"] == 1
    heartbeat["signature"] = "verified-by-test"
    controller = Controller(tmp_path, heartbeat_verifier=lambda _: True)
    controller.heartbeat(heartbeat)
    assert controller.nodes()["phone"]["heartbeat"]["battery"] == 72


def test_heartbeat_signatures_bind_node_and_fields():
    key = b"x" * 32
    heartbeat = {"node_id": "phone", "sequence": 1}
    heartbeat["signature"] = sign_heartbeat(heartbeat, key)
    assert verify_heartbeat(heartbeat, key)
    heartbeat["sequence"] = 2
    assert not verify_heartbeat(heartbeat, key)


@pytest.mark.parametrize("battery,expected", [
    ({"temperature": 39, "percentage": 80}, True),
    ({"temperature": 40, "percentage": 80}, False),
    ({"temperature": 20, "percentage": 19}, False),
    ({"temperature": float("nan"), "percentage": 80}, False),
    ({}, False),
])
def test_battery_safety_fails_closed(battery, expected):
    assert battery_safe(run=commands(battery, {})) is expected

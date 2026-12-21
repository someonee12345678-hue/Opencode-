"""Collect phone telemetry for the panel's heartbeat sender."""

import json
import subprocess


def _read_json(command, run):
    try:
        result = run([command], capture_output=True, text=True, timeout=10, check=True)
        value = json.loads(result.stdout)
        return value if isinstance(value, dict) else {}
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return {}


def collect_telemetry(*, run=subprocess.run):
    """Return only readings that Termux reported unambiguously."""
    battery = _read_json("termux-battery-status", run)
    wifi = _read_json("termux-wifi-connectioninfo", run)
    readings = {}
    percentage = battery.get("percentage")
    if type(percentage) is int and 0 <= percentage <= 100:
        readings["battery"] = percentage
    plugged = battery.get("plugged")
    status = battery.get("status")
    if plugged == "UNPLUGGED" or status in ("DISCHARGING", "NOT_CHARGING"):
        readings["charging"] = False
    elif plugged in ("PLUGGED_AC", "PLUGGED_USB", "PLUGGED_WIRELESS"):
        readings["charging"] = True
    state = wifi.get("supplicant_state")
    if not isinstance(state, str):
        info = wifi.get("supplicant_info")
        info = info if isinstance(info, dict) else {}
        wifi_info = info.get("wifi_info")
        state = wifi_info.get("supplicant_state") if isinstance(wifi_info, dict) else None
    if state == "COMPLETED":
        readings["wifi"] = True
    elif state in ("DISCONNECTED", "INACTIVE", "INTERFACE_DISABLED", "SCANNING"):
        readings["wifi"] = False
    return readings


def collect_heartbeat(snapshot, *, run=subprocess.run):
    """Add phone readings to a caller-supplied panel heartbeat snapshot."""
    heartbeat = dict(snapshot)
    for field in ("battery", "charging", "wifi"):
        heartbeat.pop(field, None)
    heartbeat.update(collect_telemetry(run=run))
    return heartbeat

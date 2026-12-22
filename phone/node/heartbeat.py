"""Collect phone telemetry for the panel's heartbeat sender."""

import hashlib
import hmac
import json
import math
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


def battery_safe(*, run=subprocess.run):
    """Refuse night work when battery temperature or charge is unknown."""
    reading = _read_json("termux-battery-status", run)
    temperature, percentage = reading.get("temperature"), reading.get("percentage")
    return (type(temperature) in (int, float) and math.isfinite(temperature)
            and 0 <= temperature < 40 and type(percentage) is int
            and 20 <= percentage <= 100)


def collect_heartbeat(snapshot, *, run=subprocess.run):
    """Add phone readings to a caller-supplied panel heartbeat snapshot."""
    heartbeat = dict(snapshot)
    for field in ("battery", "charging", "wifi"):
        heartbeat.pop(field, None)
    heartbeat.update(collect_telemetry(run=run))
    return heartbeat


def sign_heartbeat(heartbeat, key):
    """Sign the canonical heartbeat payload with a separately provisioned key."""
    if not isinstance(key, bytes) or len(key) < 32 or "signature" in heartbeat:
        raise ValueError("invalid heartbeat signing input")
    encoded = json.dumps(heartbeat, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False).encode()
    return hmac.new(key, encoded, hashlib.sha256).hexdigest()


def verify_heartbeat(heartbeat, key):
    """Verify a signed phone heartbeat for use with the panel controller."""
    if not isinstance(heartbeat, dict) or heartbeat.get("node_id") != "phone":
        return False
    data = dict(heartbeat)
    signature = data.pop("signature", None)
    if not isinstance(signature, str):
        return False
    try:
        return hmac.compare_digest(signature, sign_heartbeat(data, key))
    except (ValueError, TypeError):
        return False

"""Hardware configuration persistence for switches and Raspberry Pi 4B BCM pins."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "hardware_config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "simulation_mode": True,
    "platform": "raspberry_pi_4b",
    "gpio_pins_bcm": {
        "encoder_ec11": {"clk": 17, "dt": 27, "sw": 22},
        "softkeys": {"softkey_1": 5, "softkey_2": 6, "softkey_3": 13, "softkey_4": 19},
        "home_button": 26,
        "toggle_switches": {"sw1": 23, "sw2": 24},
    },
    "switches": {"sw1": "UNASSIGNED", "sw2": "UNASSIGNED"},
    "available_functions": [
        "UNASSIGNED",
        "RF_PWR",
        "SYS_ARM",
        "MUTE_AUDIO",
        "NIGHT_MODE",
    ],
}


def load_hardware_config() -> Dict[str, Any]:
    """Load hardware_config.json, creating it with defaults if missing."""
    if not CONFIG_PATH.exists():
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")
        return json.loads(json.dumps(DEFAULT_CONFIG))

    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_hardware_config(config: Dict[str, Any]) -> None:
    """Persist hardware configuration to config/hardware_config.json."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def set_switch_function(switch_id: str, function_name: str) -> Dict[str, Any]:
    """Update a switch's assigned function and persist to disk."""
    config = load_hardware_config()
    valid_funcs: List[str] = config.get("available_functions", DEFAULT_CONFIG["available_functions"])
    if switch_id in ("sw1", "sw2") and function_name in valid_funcs:
        config.setdefault("switches", {})[switch_id] = function_name
        save_hardware_config(config)
    return config

"""Central State Manager for MISLAB // OS with persistent config/settings.json."""

from __future__ import annotations

import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.alert_manager import alert_manager
from backend.apps import AppManifest, SoftkeyConfig, registry
from backend.lora_service import lora_service
from backend.pod_manager import pod_manager
from backend.telemetry import collect_telemetry

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "config" / "settings.json"

DEFAULT_SETTINGS: Dict[str, Any] = {
    "simulation_mode": True,
    "platform": "raspberry_pi_4b",
    "pod_auto_open": True,
    "standby_timeout_min": 5,  # 0=Off, 1, 5, 15
    "gpio_pins_bcm": {
        "encoder_ec11": {"clk": 17, "dt": 27, "sw": 22},
        "softkeys": {"softkey_1": 5, "softkey_2": 6, "softkey_3": 13, "softkey_4": 19},
        "home_button": 26,
        "toggle_switches": {"sw1": 23, "sw2": 24},
    },
    "switches": {
        "sw1": "UNASSIGNED",
        "sw2": "UNASSIGNED",
        "available_functions": ["UNASSIGNED", "RF_PWR", "SYS_ARM", "MUTE", "NIGHT_MODE"],
        "invert_encoder": False,
    },
    "net_rf": {
        "wifi_ssid": "",
        "tailscale_enabled": True,
        "bluetooth_enabled": False,
        "bt_device": "NONE",
        "lora_freq_mhz": 915.0,
        "lora_sf": 7,
        "lora_bw_khz": 125,
    },
    "display": {
        "brightness": 100,
        "theme": "DAY",
    },
    "gps_time": {
        "home_lat": "-33.4489",
        "home_lon": "-70.6693",
        "time_format": "LOCAL",
    },
}

CONFIG_TABS = ["NET/RF", "SWITCHES", "DISPLAY", "GPS/TIME", "SYSTEM"]

STANDBY_SOFTKEYS = [
    SoftkeyConfig(index=1, label="APPS", action="open_launcher", enabled=True),
    SoftkeyConfig(index=2, label="CONFIG", action="open_config", enabled=True),
    SoftkeyConfig(index=3, label="TEST", action="run_test", enabled=True),
    SoftkeyConfig(index=4, label="DIM", action="cycle_dim", enabled=True),
]

CONFIG_SOFTKEYS = [
    SoftkeyConfig(index=1, label="PREV", action="cfg_prev_tab", enabled=True),
    SoftkeyConfig(index=2, label="NEXT", action="cfg_next_tab", enabled=True),
    SoftkeyConfig(index=3, label="SAVE", action="cfg_save", enabled=True),
    SoftkeyConfig(index=4, label="BACK", action="go_home", enabled=True),
]


def load_system_config() -> Dict[str, Any]:
    if not SETTINGS_PATH.exists():
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps(DEFAULT_SETTINGS, indent=2) + "\n", encoding="utf-8")
        return json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        for k, v in DEFAULT_SETTINGS.items():
            if k not in data:
                data[k] = json.loads(json.dumps(v))
        return data
    except Exception:
        return json.loads(json.dumps(DEFAULT_SETTINGS))


def save_system_config(config: Dict[str, Any]) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def scan_wifi_networks() -> List[Dict[str, Any]]:
    try:
        res = subprocess.run(
            ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list"],
            capture_output=True, text=True, timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            nets, seen = [], set()
            for line in res.stdout.strip().splitlines():
                parts = line.split(":")
                ssid = parts[0].strip() if parts else ""
                if not ssid or ssid in seen:
                    continue
                seen.add(ssid)
                nets.append({
                    "ssid": ssid,
                    "signal": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 75,
                    "security": parts[2] if len(parts) > 2 and parts[2] else "OPEN",
                })
            if nets:
                return nets[:6]
    except Exception:
        pass
    return [
        {"ssid": "MISLAB-BASE-5G", "signal": 94, "security": "WPA2"},
        {"ssid": "GS-TELEMETRY-AP", "signal": 81, "security": "WPA2"},
        {"ssid": "STARLINK-UPLINK", "signal": 68, "security": "WPA2"},
        {"ssid": "FIELD-MESH-01", "signal": 52, "security": "OPEN"},
    ]


def scan_bluetooth_devices() -> List[Dict[str, str]]:
    try:
        res = subprocess.run(["bluetoothctl", "devices"], capture_output=True, text=True, timeout=2)
        if res.returncode == 0 and res.stdout.strip():
            devs = []
            for line in res.stdout.strip().splitlines():
                parts = line.split(" ", 2)
                if len(parts) == 3:
                    devs.append({"mac": parts[1], "name": parts[2]})
            if devs:
                return devs[:4]
    except Exception:
        pass
    return [
        {"mac": "AA:BB:CC:11:22:01", "name": "MISLAB-BT-SERIAL"},
        {"mac": "AA:BB:CC:11:22:02", "name": "GPS-BT-RECEIVER"},
        {"mac": "AA:BB:CC:11:22:03", "name": "COMMS-HEADSET"},
    ]


def pair_bluetooth_device(mac: str, name: str, simulation_mode: bool) -> Dict[str, Any]:
    if simulation_mode or not mac:
        return {"ok": True, "simulated": True, "message": f"SIM: PAIRED {name}"}
    try:
        for cmd in (
            ["bluetoothctl", "power", "on"],
            ["bluetoothctl", "pair", mac],
            ["bluetoothctl", "trust", mac],
            ["bluetoothctl", "connect", mac],
        ):
            subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        return {"ok": True, "simulated": False, "message": f"PAIRED {name}"}
    except Exception as exc:
        return {"ok": False, "simulated": False, "message": f"BT ERR: {exc}"}


class StateManager:
    """Central OS state manager with Pods, Alerts, Bench Instrument, Mission Clock & Standby."""

    def __init__(self) -> None:
        self.config: Dict[str, Any] = load_system_config()
        self.active_view: str = "standby"
        self.config_tab: int = 0
        self.config_item_idx: int = 0
        self.selected_slot: int = 0
        self.current_page: int = 0

        self.sw1: bool = False
        self.sw2: bool = False
        self.gpio_live: Dict[str, Any] = {
            "sw1": 0, "sw2": 0, "key1": 0, "key2": 0, "key3": 0, "key4": 0,
            "home": 0, "enc_sw": 0, "enc_dir": 0,
        }

        # Smart Standby (Screensaver)
        self.screensaver_active: bool = False
        self.last_activity_ts: float = time.time()

        # Bench / Instrument state
        self.bench: Dict[str, Any] = {
            "mode": "SCOPE",  # SCOPE | PWM | UART
            "scope_scale": "3.3V",  # 3.3V | 12V
            "scope_timebase_ms": 10,  # 1, 2, 5, 10, 20, 50
            "scope_hold": False,
            "pwm_mode": "DUTY",  # DUTY | SERVO
            "pwm_duty": 50,  # 0..100
            "pwm_servo_deg": 90,  # 0..180
            "pwm_enabled": False,
            "uart_logs": ["[UART 115200] READY ON 3.3V TX/RX"],
        }

        # Mission Clock / Chrono state
        self.clock: Dict[str, Any] = {
            "met_running": False,
            "met_elapsed": 0.0,
            "met_last_tick": time.time(),
            "laps": [],
            "cd_seconds": 60,
            "cd_remaining": 60,
            "cd_running": False,
            "cd_last_tick": time.time(),
        }

        self._event_seq: int = 0
        self.last_event: Optional[Dict[str, Any]] = None
        self.telemetry: Dict[str, Any] = collect_telemetry()

    def tick_background(self) -> bool:
        """Called periodically by main.py to update Pod, Mission Clock, and Standby."""
        changed = False
        now = time.time()

        # 1. Poll Pod
        pod_evt = pod_manager.poll_serial(bool(self.config.get("simulation_mode", True)))
        if pod_evt == "ATTACHED":
            alert_manager.trigger("INFO", f"POD ATTACHED: {pod_manager.pod_id}")
            if self.config.get("pod_auto_open", True):
                self.active_view = "bench_instrument"
            changed = True
        elif pod_evt == "DETACHED":
            alert_manager.trigger("INFO", "POD DETACHED (TIMEOUT)")
            if self.active_view == "bench_instrument":
                self.active_view = "standby"
            changed = True
        elif pod_evt == "ERROR":
            alert_manager.trigger("CAUTION", "POD UART FRAME ERROR")
            changed = True

        # 2. Mission Clock MET & Countdown
        if self.clock["met_running"]:
            dt = now - self.clock["met_last_tick"]
            self.clock["met_elapsed"] += dt
            self.clock["met_last_tick"] = now
            changed = True

        if self.clock["cd_running"]:
            dt = now - self.clock["cd_last_tick"]
            self.clock["cd_last_tick"] = now
            self.clock["cd_remaining"] = max(0.0, self.clock["cd_remaining"] - dt)
            if self.clock["cd_remaining"] <= 0.0:
                self.clock["cd_running"] = False
                alert_manager.trigger("CAUTION", "TIMER ZERO")
            changed = True

        # 3. Smart Standby Inactivity Check
        timeout_min = int(self.config.get("standby_timeout_min", 5))
        if timeout_min > 0 and not self.screensaver_active:
            if (now - self.last_activity_ts) >= (timeout_min * 60):
                self.screensaver_active = True
                changed = True

        # 4. Reset momentary GPIO pulse indicators after 1s tick
        for k in ("key1", "key2", "key3", "key4", "home", "enc_sw", "enc_dir"):
            if self.gpio_live.get(k, 0) != 0:
                self.gpio_live[k] = 0
                changed = True

        return changed

    def refresh_telemetry(self) -> Dict[str, Any]:
        self.telemetry = collect_telemetry()
        return self.to_payload()

    def _record_event(self, control: str, label: str) -> None:
        self._event_seq += 1
        self.last_event = {"seq": self._event_seq, "control": control, "label": label, "ts": time.time()}

    def get_total_pages(self) -> int:
        return max(1, math.ceil(len(registry.get_all()) / 4))

    def get_page_apps(self) -> List[AppManifest]:
        apps = registry.get_all()
        start = self.current_page * 4
        return apps[start : start + 4]

    def get_active_app(self) -> Optional[AppManifest]:
        if self.active_view in ("standby", "launcher", "config"):
            return None
        return registry.get_by_id(self.active_view)

    def get_softkeys(self) -> List[SoftkeyConfig]:
        if self.active_view == "standby":
            if alert_manager.active_alert is not None:
                return [
                    SoftkeyConfig(index=1, label="APPS", action="open_launcher", enabled=True),
                    SoftkeyConfig(index=2, label="CONFIG", action="open_config", enabled=True),
                    SoftkeyConfig(index=3, label="CLEAR", action="clear_alert", enabled=True),
                    SoftkeyConfig(index=4, label="DIM", action="cycle_dim", enabled=True),
                ]
            return STANDBY_SOFTKEYS
        if self.active_view == "config":
            return CONFIG_SOFTKEYS
        if self.active_view == "launcher":
            total_pages = self.get_total_pages()
            return [
                SoftkeyConfig(index=1, label="OPEN", action="open_selected", enabled=True),
                SoftkeyConfig(index=2, label="PREV", action="prev_page", enabled=total_pages > 1),
                SoftkeyConfig(index=3, label="NEXT", action="next_page", enabled=total_pages > 1),
                SoftkeyConfig(index=4, label="HOME", action="go_home", enabled=True),
            ]
        if self.active_view == "bench_instrument":
            bmode = self.bench["mode"]
            sk2 = "SCALE" if bmode == "SCOPE" else ("DUTY/DEG" if bmode == "PWM" else "-")
            sk3 = (
                ("RESUME" if self.bench["scope_hold"] else "HOLD")
                if bmode == "SCOPE"
                else (("OUT OFF" if self.bench["pwm_enabled"] else "OUT ON") if bmode == "PWM" else "CLEAR")
            )
            return [
                SoftkeyConfig(index=1, label="MODE", action="bench_mode", enabled=True),
                SoftkeyConfig(index=2, label=sk2, action="bench_sk2", enabled=(bmode != "UART")),
                SoftkeyConfig(index=3, label=sk3, action="bench_sk3", enabled=True),
                SoftkeyConfig(index=4, label="HOME", action="go_home", enabled=True),
            ]
        if self.active_view == "mission_clock":
            return [
                SoftkeyConfig(index=1, label="PAUSE" if self.clock["met_running"] else "START", action="clk_start_pause", enabled=True),
                SoftkeyConfig(index=2, label="LAP/MARK", action="clk_lap", enabled=True),
                SoftkeyConfig(index=3, label="RESET", action="clk_reset", enabled=True),
                SoftkeyConfig(index=4, label="CD START" if not self.clock["cd_running"] else "CD STOP", action="clk_cd_toggle", enabled=True),
            ]
        app = self.get_active_app()
        if app and len(app.softkeys) == 4:
            return app.softkeys
        return STANDBY_SOFTKEYS

    def _open_slot_on_page(self, slot_idx: int) -> None:
        page_apps = self.get_page_apps()
        if 0 <= slot_idx < len(page_apps):
            self.selected_slot = slot_idx
            self.active_view = page_apps[slot_idx].id

    def _execute_action(self, action: Optional[str]) -> None:
        if action == "open_launcher":
            self.active_view = "launcher"
        elif action == "open_config":
            self.active_view = "config"
        elif action == "run_test":
            alert_manager.trigger("CAUTION", "TEST CAUTION // SYS CHECK")
        elif action == "clear_alert":
            alert_manager.clear_active()
        elif action == "cycle_dim":
            levels = [100, 70, 40]
            curr = int(self.config["display"].get("brightness", 100))
            self.config["display"]["brightness"] = levels[(levels.index(curr) + 1) % len(levels)] if curr in levels else 100
            save_system_config(self.config)
        elif action == "open_selected":
            self._open_slot_on_page(self.selected_slot)
        elif action == "prev_page":
            total = self.get_total_pages()
            if total > 1:
                self.current_page = (self.current_page - 1) % total
                self.selected_slot = 0
        elif action == "next_page":
            total = self.get_total_pages()
            if total > 1:
                self.current_page = (self.current_page + 1) % total
                self.selected_slot = 0
        elif action == "cfg_prev_tab":
            self.config_tab = (self.config_tab - 1) % len(CONFIG_TABS)
            self.config_item_idx = 0
        elif action == "cfg_next_tab":
            self.config_tab = (self.config_tab + 1) % len(CONFIG_TABS)
            self.config_item_idx = 0
        elif action == "cfg_save":
            save_system_config(self.config)
        elif action == "lora_ping":
            lora_service.ping(self.config, self.sw1, self.sw2)
        elif action == "lora_sim_rx":
            lora_service.sim_rx()
        elif action == "lora_clear":
            lora_service.clear_logs()
        elif action == "bench_mode":
            modes = ["SCOPE", "PWM", "UART"]
            self.bench["mode"] = modes[(modes.index(self.bench["mode"]) + 1) % len(modes)]
        elif action == "bench_sk2":
            if self.bench["mode"] == "SCOPE":
                self.bench["scope_scale"] = "12V" if self.bench["scope_scale"] == "3.3V" else "3.3V"
            elif self.bench["mode"] == "PWM":
                self.bench["pwm_mode"] = "SERVO" if self.bench["pwm_mode"] == "DUTY" else "DUTY"
        elif action == "bench_sk3":
            if self.bench["mode"] == "SCOPE":
                self.bench["scope_hold"] = not self.bench["scope_hold"]
            elif self.bench["mode"] == "PWM":
                self.bench["pwm_enabled"] = not self.bench["pwm_enabled"]
            elif self.bench["mode"] == "UART":
                self.bench["uart_logs"] = []
        elif action == "clk_start_pause":
            self.clock["met_running"] = not self.clock["met_running"]
            self.clock["met_last_tick"] = time.time()
        elif action == "clk_lap":
            mins, secs = divmod(int(self.clock["met_elapsed"]), 60)
            hrs, mins = divmod(mins, 60)
            self.clock["laps"].insert(0, f"LAP {len(self.clock['laps']) + 1:02d} // {hrs:02d}:{mins:02d}:{secs:02d}")
            self.clock["laps"] = self.clock["laps"][:6]
        elif action == "clk_reset":
            self.clock["met_running"] = False
            self.clock["met_elapsed"] = 0.0
            self.clock["laps"] = []
        elif action == "clk_cd_toggle":
            if not self.clock["cd_running"] and self.clock["cd_remaining"] <= 0:
                self.clock["cd_remaining"] = self.clock["cd_seconds"]
            self.clock["cd_running"] = not self.clock["cd_running"]
            self.clock["cd_last_tick"] = time.time()
        elif action == "go_home":
            self.active_view = "standby"

    def _reset_momentary_gpio(self) -> None:
        for k in ("key1", "key2", "key3", "key4", "home", "enc_sw", "enc_dir"):
            self.gpio_live[k] = 0

    def _apply_switch_effects(self) -> None:
        sw_cfg = self.config.get("switches", {})
        night_active = (
            (sw_cfg.get("sw1") == "NIGHT_MODE" and self.sw1)
            or (sw_cfg.get("sw2") == "NIGHT_MODE" and self.sw2)
        )
        if sw_cfg.get("sw1") == "NIGHT_MODE" or sw_cfg.get("sw2") == "NIGHT_MODE":
            new_theme = "NIGHT" if night_active else "DAY"
            if self.config["display"].get("theme") != new_theme:
                self.config["display"]["theme"] = new_theme
                save_system_config(self.config)

    def handle_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        self.last_activity_ts = time.time()
        self._reset_momentary_gpio()
        event_type = payload.get("type")

        # Smart Standby: any hardware input wakes MFD and consumes that first touch
        if self.screensaver_active and event_type not in ("test_standby",):
            self.screensaver_active = False
            self._record_event("WAKE", "MFD WAKE")
            return self.to_payload()

        if event_type == "encoder_delta":
            raw_delta = int(payload.get("delta", 0))
            if raw_delta != 0:
                invert = bool(self.config["switches"].get("invert_encoder", False))
                step = (1 if raw_delta > 0 else -1) * (-1 if invert else 1)
                self.gpio_live["enc_dir"] = step
                if self.active_view == "launcher":
                    page_len = max(1, len(self.get_page_apps()))
                    self.selected_slot = (self.selected_slot + step) % page_len
                elif self.active_view == "config":
                    tab_counts = [10, 3, 5, 3, 5]
                    count = tab_counts[self.config_tab] if self.config_tab < len(tab_counts) else 1
                    self.config_item_idx = (self.config_item_idx + step) % count
                elif self.active_view == "bench_instrument":
                    if self.bench["mode"] == "SCOPE":
                        tbs = [1, 2, 5, 10, 20, 50]
                        curr_tb = self.bench["scope_timebase_ms"]
                        idx = tbs.index(curr_tb) if curr_tb in tbs else 3
                        self.bench["scope_timebase_ms"] = tbs[(idx + step) % len(tbs)]
                    elif self.bench["mode"] == "PWM":
                        if self.bench["pwm_mode"] == "DUTY":
                            self.bench["pwm_duty"] = max(0, min(100, self.bench["pwm_duty"] + step * 5))
                        else:
                            self.bench["pwm_servo_deg"] = max(0, min(180, self.bench["pwm_servo_deg"] + step * 5))
                elif self.active_view == "mission_clock":
                    self.clock["cd_seconds"] = max(10, min(3600, self.clock["cd_seconds"] + step * 10))
                    if not self.clock["cd_running"]:
                        self.clock["cd_remaining"] = self.clock["cd_seconds"]
                self._record_event("ENCODER", f"ENC {'+1' if step > 0 else '-1'}")

        elif event_type == "encoder_click":
            self.gpio_live["enc_sw"] = 1
            if self.active_view == "standby":
                self.active_view = "launcher"
            elif self.active_view == "launcher":
                self._open_slot_on_page(self.selected_slot)
            self._record_event("ENCODER", "ENC CLICK")

        elif event_type == "select_slot":
            slot = int(payload.get("slot", 0))
            if self.active_view == "launcher":
                if self.selected_slot == slot and payload.get("open_if_selected", False):
                    self._open_slot_on_page(slot)
                else:
                    self.selected_slot = slot
            self._record_event("TOUCH", f"SLOT 0{slot + 1}")

        elif event_type == "softkey":
            index = int(payload.get("index", 1))
            if 1 <= index <= 4:
                self.gpio_live[f"key{index}"] = 1
            target = next((sk for sk in self.get_softkeys() if sk.index == index), None)
            if target and target.enabled and target.action:
                self._execute_action(target.action)
            self._record_event(f"KEY_{index}", f"KEY {index}")

        elif event_type == "home":
            self.gpio_live["home"] = 1
            self.active_view = "standby"
            self._record_event("HOME", "HOME")

        elif event_type == "toggle_sw1":
            self.sw1 = not self.sw1
            self.gpio_live["sw1"] = 1 if self.sw1 else 0
            self._apply_switch_effects()
            self._record_event("SW1", f"SW1: {'ON' if self.sw1 else 'OFF'}")

        elif event_type == "toggle_sw2":
            self.sw2 = not self.sw2
            self.gpio_live["sw2"] = 1 if self.sw2 else 0
            self._apply_switch_effects()
            self._record_event("SW2", f"SW2: {'ON' if self.sw2 else 'OFF'}")

        elif event_type == "set_config_tab":
            idx = int(payload.get("tab", 0))
            if 0 <= idx < len(CONFIG_TABS):
                self.config_tab = idx
                self.config_item_idx = 0
            self._record_event("CONFIG", CONFIG_TABS[self.config_tab])

        elif event_type == "update_config":
            section = str(payload.get("section", ""))
            updates = payload.get("data", {})
            if section in ("pod_auto_open", "standby_timeout_min"):
                self.config[section] = updates
                save_system_config(self.config)
            elif section in self.config and isinstance(updates, dict):
                self.config[section].update(updates)
                save_system_config(self.config)
            self._record_event("CONFIG", f"SAVE {section.upper()}")

        elif event_type == "trigger_caution":
            level = str(payload.get("level", "CAUTION"))
            msg = str(payload.get("message", "MASTER CAUTION // TEST"))
            alert_manager.trigger(level, msg)
            self._record_event("ALERT", msg)

        elif event_type == "ack_caution":
            alert_manager.acknowledge()
            self._record_event("ALERT", "ACK")

        elif event_type == "clear_caution":
            alert_manager.clear_active()
            self._record_event("ALERT", "CLEARED")

        elif event_type == "lora_tx_msg":
            lora_service.tx_msg(str(payload.get("message", "")), self.config, self.sw1, self.sw2)
            self._record_event("LORA", "TX MSG")

        elif event_type == "sim_pod_toggle":
            res = pod_manager.sim_toggle_attach()
            if res == "ATTACHED":
                alert_manager.trigger("INFO", "POD ATTACHED: POD_BENCH")
                if self.config.get("pod_auto_open", True):
                    self.active_view = "bench_instrument"
            else:
                alert_manager.trigger("INFO", "POD DETACHED")
                if self.active_view == "bench_instrument":
                    self.active_view = "standby"
            self._record_event("POD", f"POD {res}")

        elif event_type == "sim_pod_error":
            pod_manager.sim_frame_error()
            alert_manager.trigger("CAUTION", "POD UART FRAME ERROR")
            self._record_event("POD", "POD ERROR")

        elif event_type == "test_standby":
            self.screensaver_active = True
            self._record_event("STANDBY", "SCREENSAVER ON")

        return self.to_payload()

    def to_payload(self) -> Dict[str, Any]:
        return {
            "type": "state_update",
            "active_view": self.active_view,
            "config_tab": self.config_tab,
            "config_item_idx": self.config_item_idx,
            "config_tabs": CONFIG_TABS,
            "selected_slot": self.selected_slot,
            "current_page": self.current_page + 1,
            "total_pages": self.get_total_pages(),
            "sw1": self.sw1,
            "sw2": self.sw2,
            "gpio_live": self.gpio_live,
            "screensaver_active": self.screensaver_active,
            "pod": pod_manager.to_dict(),
            "alerts": alert_manager.to_dict(),
            "master_caution": alert_manager.active_alert,
            "bench": self.bench,
            "mission_clock": {
                "met_running": self.clock["met_running"],
                "met_elapsed": int(self.clock["met_elapsed"]),
                "laps": self.clock["laps"],
                "cd_seconds": self.clock["cd_seconds"],
                "cd_remaining": int(self.clock["cd_remaining"]),
                "cd_running": self.clock["cd_running"],
            },
            "config": self.config,
            "softkeys": [sk.model_dump() for sk in self.get_softkeys()],
            "apps": [app.model_dump() for app in self.get_page_apps()],
            "total_apps": len(registry.get_all()),
            "active_app": self.get_active_app().model_dump() if self.get_active_app() else None,
            "lora_state": lora_service.get_state(),
            "telemetry": self.telemetry,
            "last_event": self.last_event,
        }


state_manager = StateManager()

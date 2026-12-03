"""Canonical OS, MFD Standby, Launcher, and Hardware Config state manager."""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional

from backend.apps import AppManifest, SoftkeyConfig, registry
from backend.config_manager import load_hardware_config, set_switch_function
from backend.telemetry import collect_telemetry


STANDBY_SOFTKEYS: List[SoftkeyConfig] = [
    SoftkeyConfig(index=1, label="APPS", action="open_launcher", enabled=True),
    SoftkeyConfig(index=2, label="SW CFG", action="open_sw_cfg", enabled=True),
    SoftkeyConfig(index=3, label="SELF-TEST", action="run_self_test", enabled=True),
    SoftkeyConfig(index=4, label="DIM", action="cycle_dim", enabled=True),
]

SW_CFG_SOFTKEYS: List[SoftkeyConfig] = [
    SoftkeyConfig(index=1, label="SW1/SW2", action="cfg_toggle_target", enabled=True),
    SoftkeyConfig(index=2, label="PREV", action="cfg_prev_func", enabled=True),
    SoftkeyConfig(index=3, label="NEXT", action="cfg_next_func", enabled=True),
    SoftkeyConfig(index=4, label="GUARDAR", action="cfg_save", enabled=True),
]


class OSState:
    """Holds and mutates the station's MFD view, Launcher pagination, switches, and telemetry."""

    def __init__(self) -> None:
        hw_cfg = load_hardware_config()
        self.active_view: str = "standby"
        self.selected_slot: int = 0
        self.current_page: int = 0
        self.sw1: bool = False
        self.sw2: bool = False
        self.sw1_label: str = hw_cfg.get("switches", {}).get("sw1", "UNASSIGNED")
        self.sw2_label: str = hw_cfg.get("switches", {}).get("sw2", "UNASSIGNED")
        self.available_functions: List[str] = hw_cfg.get(
            "available_functions",
            ["UNASSIGNED", "RF_PWR", "SYS_ARM", "MUTE_AUDIO", "NIGHT_MODE"],
        )
        self.simulation_mode: bool = bool(hw_cfg.get("simulation_mode", True))
        self.hardware_mode: str = "SIM MODE" if self.simulation_mode else "GPIO LIVE"
        self.dim_level: int = 100
        self.self_test_status: Optional[Dict[str, Any]] = None

        # Interactive Switch Config Modal state
        self.sw_cfg_open: bool = False
        self.sw_cfg_target: str = "sw1"
        self.sw_cfg_index: int = 0

        self._event_seq: int = 0
        self.last_event: Optional[Dict[str, Any]] = None
        self.telemetry: Dict[str, Any] = collect_telemetry()

    def refresh_telemetry(self) -> Dict[str, Any]:
        """Update cached hardware telemetry."""
        self.telemetry = collect_telemetry()
        return self.to_payload()

    def _record_event(self, control: str, label: str) -> None:
        self._event_seq += 1
        self.last_event = {
            "seq": self._event_seq,
            "control": control,
            "label": label,
            "ts": time.time(),
        }

    def get_total_pages(self) -> int:
        apps = registry.get_all()
        return max(1, math.ceil(len(apps) / 4))

    def get_page_apps(self) -> List[AppManifest]:
        apps = registry.get_all()
        start = self.current_page * 4
        return apps[start : start + 4]

    def get_active_app(self) -> Optional[AppManifest]:
        if self.active_view in ("standby", "launcher"):
            return None
        return registry.get_by_id(self.active_view)

    def get_view_title(self) -> str:
        if self.active_view == "standby":
            return "SYSTEM MFD"
        if self.active_view == "launcher":
            return "APPS LAUNCHER"
        app = self.get_active_app()
        return f"SLOT 0{app.slot + 1}" if app else "MODULE"

    def get_softkeys(self) -> List[SoftkeyConfig]:
        if self.sw_cfg_open:
            return SW_CFG_SOFTKEYS
        if self.active_view == "standby":
            return STANDBY_SOFTKEYS
        if self.active_view == "launcher":
            total_pages = self.get_total_pages()
            return [
                SoftkeyConfig(index=1, label="ABRIR", action="open_selected", enabled=True),
                SoftkeyConfig(index=2, label="PREV", action="prev_page", enabled=total_pages > 1),
                SoftkeyConfig(index=3, label="NEXT", action="next_page", enabled=total_pages > 1),
                SoftkeyConfig(index=4, label="HOME", action="go_home", enabled=True),
            ]
        app = self.get_active_app()
        if app and len(app.softkeys) == 4:
            return app.softkeys
        return STANDBY_SOFTKEYS

    def _open_sw_cfg(self, target: str = "sw1") -> None:
        self.sw_cfg_open = True
        self.sw_cfg_target = target if target in ("sw1", "sw2") else "sw1"
        current_fn = self.sw1_label if self.sw_cfg_target == "sw1" else self.sw2_label
        if current_fn in self.available_functions:
            self.sw_cfg_index = self.available_functions.index(current_fn)
        else:
            self.sw_cfg_index = 0

    def _save_sw_cfg(self) -> None:
        chosen_fn = self.available_functions[self.sw_cfg_index]
        updated_cfg = set_switch_function(self.sw_cfg_target, chosen_fn)
        self.sw1_label = updated_cfg.get("switches", {}).get("sw1", self.sw1_label)
        self.sw2_label = updated_cfg.get("switches", {}).get("sw2", self.sw2_label)
        self.sw_cfg_open = False

    def _open_slot_on_page(self, slot_idx: int) -> None:
        page_apps = self.get_page_apps()
        if 0 <= slot_idx < len(page_apps):
            self.selected_slot = slot_idx
            self.active_view = page_apps[slot_idx].id

    def _execute_action(self, action: Optional[str]) -> None:
        if action == "open_launcher":
            self.active_view = "launcher"
            self.self_test_status = None
        elif action == "open_sw_cfg":
            self._open_sw_cfg("sw1")
        elif action == "run_self_test":
            self.self_test_status = {
                "result": "ALL SYSTEMS NOMINAL",
                "ts": time.time(),
            }
        elif action == "cycle_dim":
            levels = [100, 70, 40]
            next_idx = (levels.index(self.dim_level) + 1) % len(levels) if self.dim_level in levels else 0
            self.dim_level = levels[next_idx]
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
        elif action == "go_home":
            self.sw_cfg_open = False
            self.active_view = "standby"
            self.self_test_status = None
        elif action == "cfg_toggle_target":
            next_target = "sw2" if self.sw_cfg_target == "sw1" else "sw1"
            self._open_sw_cfg(next_target)
        elif action == "cfg_prev_func":
            self.sw_cfg_index = (self.sw_cfg_index - 1) % len(self.available_functions)
        elif action == "cfg_next_func":
            self.sw_cfg_index = (self.sw_cfg_index + 1) % len(self.available_functions)
        elif action == "cfg_save":
            self._save_sw_cfg()

    def handle_event(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Process an incoming hardware or UI event and return updated state."""
        event_type = payload.get("type")

        if event_type == "encoder_delta":
            delta = int(payload.get("delta", 0))
            if delta != 0:
                step = 1 if delta > 0 else -1
                if self.sw_cfg_open:
                    self.sw_cfg_index = (self.sw_cfg_index + step) % len(self.available_functions)
                elif self.active_view == "launcher":
                    page_len = max(1, len(self.get_page_apps()))
                    self.selected_slot = (self.selected_slot + step) % page_len
                self._record_event("ENCODER", f"ENC {'+1' if step > 0 else '-1'}")

        elif event_type == "encoder_click":
            if self.sw_cfg_open:
                self._save_sw_cfg()
            elif self.active_view == "standby":
                self.active_view = "launcher"
                self.self_test_status = None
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

        elif event_type == "open_sw_cfg":
            target = str(payload.get("target", "sw1"))
            self._open_sw_cfg(target)
            self._record_event("SW_CFG", f"CFG {target.upper()}")

        elif event_type == "close_sw_cfg":
            self.sw_cfg_open = False
            self._record_event("SW_CFG", "CFG CANCEL")

        elif event_type == "set_sw_function":
            target = str(payload.get("target", self.sw_cfg_target))
            fn_name = str(payload.get("function", "UNASSIGNED"))
            if target in ("sw1", "sw2") and fn_name in self.available_functions:
                self.sw_cfg_target = target
                self.sw_cfg_index = self.available_functions.index(fn_name)
                self._save_sw_cfg()
                self._record_event("SW_CFG", f"{target.upper()} -> {fn_name}")

        elif event_type == "softkey":
            index = int(payload.get("index", 1))
            softkeys = self.get_softkeys()
            target = next((sk for sk in softkeys if sk.index == index), None)
            if target and target.enabled and target.action:
                self._execute_action(target.action)
            self._record_event(f"KEY_{index}", f"KEY {index}")

        elif event_type == "home":
            if self.sw_cfg_open:
                self.sw_cfg_open = False
            else:
                self.active_view = "standby"
                self.self_test_status = None
            self._record_event("HOME", "HOME")

        elif event_type == "toggle_sw1":
            self.sw1 = not self.sw1
            self._record_event("SW1", f"SW1: {'ON' if self.sw1 else 'OFF'}")

        elif event_type == "toggle_sw2":
            self.sw2 = not self.sw2
            self._record_event("SW2", f"SW2: {'ON' if self.sw2 else 'OFF'}")

        return self.to_payload()

    def to_payload(self) -> Dict[str, Any]:
        """Serialize current OS state for WebSocket broadcast or HTTP GET."""
        page_apps = [app.model_dump() for app in self.get_page_apps()]
        all_apps = [app.model_dump() for app in registry.get_all()]
        active_app = self.get_active_app()
        return {
            "type": "state_update",
            "active_view": self.active_view,
            "view_title": self.get_view_title(),
            "selected_slot": self.selected_slot,
            "current_page": self.current_page + 1,
            "total_pages": self.get_total_pages(),
            "sw1": self.sw1,
            "sw2": self.sw2,
            "sw1_label": self.sw1_label,
            "sw2_label": self.sw2_label,
            "hardware_mode": self.hardware_mode,
            "dim_level": self.dim_level,
            "self_test_status": self.self_test_status,
            "sw_cfg": {
                "open": self.sw_cfg_open,
                "target": self.sw_cfg_target,
                "selected_index": self.sw_cfg_index,
                "selected_function": self.available_functions[self.sw_cfg_index],
                "available_functions": self.available_functions,
            },
            "softkeys": [sk.model_dump() for sk in self.get_softkeys()],
            "apps": page_apps,
            "total_apps": len(all_apps),
            "active_app": active_app.model_dump() if active_app else None,
            "telemetry": self.telemetry,
            "last_event": self.last_event,
        }


os_state = OSState()

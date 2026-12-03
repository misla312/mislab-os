"""Magnetic 4-pin UART Pod Manager (handshake JSON over 3.3V serial or PC sim)."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, Optional

try:
    import serial
except ImportError:  # pragma: no cover
    serial = None


class PodManager:
    """Manages hot-plug detection and JSON handshake for external 4-pin UART Pods."""

    TIMEOUT_SEC = 1.2

    def __init__(self) -> None:
        self.state: str = "DETACHED"  # DETACHED | ATTACHED | ERROR
        self.pod_id: Optional[str] = None
        self.fw_version: Optional[str] = None
        self.last_seen: float = 0.0
        self.error_detail: Optional[str] = None
        self.serial_port: Any = None
        self._sim_attached: bool = False

    def sim_toggle_attach(self) -> str:
        """Toggle simulated POD_BENCH attachment (F1 in PC sim)."""
        self._sim_attached = not self._sim_attached
        if self._sim_attached:
            self.state = "ATTACHED"
            self.pod_id = "POD_BENCH"
            self.fw_version = "1.0"
            self.last_seen = time.time()
            self.error_detail = None
            return "ATTACHED"
        self.state = "DETACHED"
        self.pod_id = None
        self.fw_version = None
        self.error_detail = None
        return "DETACHED"

    def sim_frame_error(self) -> None:
        """Simulate a corrupted UART JSON frame (F2 in PC sim)."""
        self.state = "ERROR"
        self.error_detail = "UART FRAME CRC/JSON ERROR"

    def poll_serial(self, simulation_mode: bool) -> Optional[str]:
        """Poll physical UART or check simulation timeout. Returns transition event if any."""
        if simulation_mode:
            if self._sim_attached and self.state == "ATTACHED":
                self.last_seen = time.time()
            return None

        if serial is None:
            return None

        if self.serial_port is None:
            for dev in ("/dev/ttyAMA0", "/dev/ttyUSB0"):
                try:
                    self.serial_port = serial.Serial(dev, 115200, timeout=0.1)
                    break
                except Exception:
                    self.serial_port = None

        if self.serial_port is not None:
            try:
                self.serial_port.write(b'{"cmd":"PING"}\n')
                raw = self.serial_port.readline().decode("utf-8", errors="replace").strip()
                if raw:
                    data = json.loads(raw)
                    if "pod" in data:
                        was_detached = self.state != "ATTACHED"
                        self.state = "ATTACHED"
                        self.pod_id = str(data["pod"])
                        self.fw_version = str(data.get("fw", "1.0"))
                        self.last_seen = time.time()
                        self.error_detail = None
                        return "ATTACHED" if was_detached else None
            except json.JSONDecodeError:
                self.state = "ERROR"
                self.error_detail = "INVALID JSON FRAME"
                return "ERROR"
            except Exception:
                self.serial_port = None

        if self.state == "ATTACHED" and (time.time() - self.last_seen) > self.TIMEOUT_SEC:
            self.state = "DETACHED"
            self.pod_id = None
            self.fw_version = None
            self.error_detail = None
            return "DETACHED"

        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "pod_id": self.pod_id,
            "fw_version": self.fw_version,
            "error_detail": self.error_detail,
        }


pod_manager = PodManager()

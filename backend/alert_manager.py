"""Centralized Master Caution / Warning Alert Manager."""

from __future__ import annotations

import datetime
import time
from typing import Any, Dict, List, Optional


class AlertManager:
    """Manages INFO, CAUTION, and WARNING alerts with ACK and timestamped history."""

    def __init__(self) -> None:
        self.active_alert: Optional[Dict[str, Any]] = None
        self.history: List[Dict[str, Any]] = []

    def trigger(self, level: str, message: str) -> Dict[str, Any]:
        lvl = level.upper()
        if lvl not in ("INFO", "CAUTION", "WARNING"):
            lvl = "CAUTION"
        ts_str = datetime.datetime.now().strftime("%H:%M:%S")
        entry = {
            "level": lvl,
            "message": message,
            "ts": ts_str,
            "epoch": time.time(),
            "acked": lvl == "INFO",
        }
        self.history.append(entry)
        if len(self.history) > 100:
            self.history = self.history[-100:]
        if lvl in ("CAUTION", "WARNING"):
            self.active_alert = entry
        return entry

    def acknowledge(self) -> None:
        if self.active_alert:
            self.active_alert["acked"] = True

    def clear_active(self) -> None:
        self.active_alert = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "active": self.active_alert,
            "history": list(reversed(self.history[-30:])),
        }


alert_manager = AlertManager()

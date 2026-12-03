"""LoRa Serial & Simulation Service with SQLite logging for MISLAB // OS."""

from __future__ import annotations

import datetime
import random
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import serial
except ImportError:  # pragma: no cover
    serial = None

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "lora_logs.db"


class LoRaService:
    """Manages LoRa serial/simulated RX & TX packets, RF metrics, and SQLite logs."""

    def __init__(self) -> None:
        self.packets: List[Dict[str, Any]] = []
        self.rssi: Optional[int] = None
        self.snr: Optional[float] = None
        self.rx_count: int = 0
        self.loss_count: int = 0
        self.serial_port: Any = None
        self._init_db()

    def _init_db(self) -> None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS lora_packets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    node_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    rssi INTEGER,
                    snr REAL
                )
                """
            )
            conn.commit()

    def _log_packet(
        self,
        direction: str,
        node_id: str,
        payload: str,
        rssi: Optional[int] = None,
        snr: Optional[float] = None,
    ) -> Dict[str, Any]:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        pkt = {
            "ts": ts,
            "direction": direction,  # RX | TX | WARN
            "node_id": node_id,
            "payload": payload,
            "rssi": rssi,
            "snr": snr,
        }
        self.packets.append(pkt)
        if len(self.packets) > 150:
            self.packets = self.packets[-150:]

        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    "INSERT INTO lora_packets (ts, direction, node_id, payload, rssi, snr) VALUES (?, ?, ?, ?, ?, ?)",
                    (ts, direction, node_id, payload, rssi, snr),
                )
                conn.commit()
        except Exception:
            pass
        return pkt

    @staticmethod
    def is_tx_inhibited(config: Dict[str, Any], sw1: bool, sw2: bool) -> bool:
        """Block TX if either SW1 or SW2 is assigned to RF_PWR and is currently OFF."""
        sw_cfg = config.get("switches", {})
        if sw_cfg.get("sw1") == "RF_PWR" and not sw1:
            return True
        if sw_cfg.get("sw2") == "RF_PWR" and not sw2:
            return True
        return False

    def _try_serial_write(self, line: str, config: Dict[str, Any]) -> bool:
        if config.get("simulation_mode", True) or serial is None:
            return False
        if self.serial_port is None:
            for dev in ("/dev/ttyUSB0", "/dev/ttyAMA0"):
                try:
                    self.serial_port = serial.Serial(dev, 115200, timeout=0.2)
                    break
                except Exception:
                    self.serial_port = None
        if self.serial_port is not None:
            try:
                self.serial_port.write((line + "\n").encode("utf-8"))
                return True
            except Exception:
                self.serial_port = None
        return False

    def ping(self, config: Dict[str, Any], sw1: bool, sw2: bool) -> None:
        if self.is_tx_inhibited(config, sw1, sw2):
            self._log_packet("WARN", "LOCAL", "TX INHIBITED: RF_PWR OFF")
            return

        self._try_serial_write("PING", config)
        self._log_packet("TX", "LOCAL", "PING -> NODE_01")

        # Simulated PONG response
        rssi = random.randint(-96, -68)
        snr = round(random.uniform(4.5, 11.5), 1)
        self.rssi = rssi
        self.snr = snr
        self.rx_count += 1
        self._log_packet("RX", "NODE_01", "PONG // ACK", rssi=rssi, snr=snr)

    def sim_rx(self) -> None:
        rssi = random.randint(-104, -64)
        snr = round(random.uniform(2.0, 12.0), 1)
        bat_v = round(random.uniform(3.72, 4.18), 2)
        lat = round(-33.4489 + random.uniform(-0.005, 0.005), 4)
        lon = round(-70.6693 + random.uniform(-0.005, 0.005), 4)
        alt = random.randint(540, 620)
        self.rssi = rssi
        self.snr = snr
        self.rx_count += 1
        payload = f"BAT:{bat_v}V LAT:{lat} LON:{lon} ALT:{alt}m"
        self._log_packet("RX", "NODE_01", payload, rssi=rssi, snr=snr)

    def tx_msg(self, message: str, config: Dict[str, Any], sw1: bool, sw2: bool) -> None:
        clean = message.strip()
        if not clean:
            return
        if self.is_tx_inhibited(config, sw1, sw2):
            self._log_packet("WARN", "LOCAL", "TX INHIBITED: RF_PWR OFF")
            return
        self._try_serial_write(clean, config)
        self._log_packet("TX", "LOCAL", clean)

    def clear_logs(self) -> None:
        self.packets = []

    def get_state(self) -> Dict[str, Any]:
        return {
            "rssi": self.rssi,
            "snr": self.snr,
            "rx_count": self.rx_count,
            "loss_count": self.loss_count,
            "packets": self.packets,
        }


lora_service = LoRaService()

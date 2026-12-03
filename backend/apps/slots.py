"""Default MFD Launcher slot definitions for MISLAB // OS."""

from backend.apps.base import AppManifest, AppRegistry, SoftkeyConfig


def register_default_slots(target_registry: AppRegistry) -> None:
    """Register LORA TERMINAL, BENCH / INSTRUMENT, MISSION CLOCK, and DIAG / LOGS."""
    target_registry.register(
        AppManifest(
            id="lora_terminal",
            slot=0,
            name="LORA TERMINAL",
            subtitle="915 MHz // INTERNAL RF LOG",
            icon="radio",
            status="ONLINE",
            installed=True,
            softkeys=[
                SoftkeyConfig(index=1, label="PING", action="lora_ping", enabled=True),
                SoftkeyConfig(index=2, label="SIM RX", action="lora_sim_rx", enabled=True),
                SoftkeyConfig(index=3, label="TX MSG", action="lora_tx_prompt", enabled=True),
                SoftkeyConfig(index=4, label="CLEAR", action="lora_clear", enabled=True),
            ],
        )
    )

    target_registry.register(
        AppManifest(
            id="bench_instrument",
            slot=1,
            name="BENCH / INSTRUMENT",
            subtitle="POD_BENCH // SCOPE · PWM · UART",
            icon="scope",
            status="POD/DEMO",
            installed=True,
            softkeys=[
                SoftkeyConfig(index=1, label="MODE", action="bench_mode", enabled=True),
                SoftkeyConfig(index=2, label="SCALE", action="bench_sk2", enabled=True),
                SoftkeyConfig(index=3, label="HOLD", action="bench_sk3", enabled=True),
                SoftkeyConfig(index=4, label="HOME", action="go_home", enabled=True),
            ],
        )
    )

    target_registry.register(
        AppManifest(
            id="mission_clock",
            slot=2,
            name="MISSION CLOCK",
            subtitle="UTC · LOCAL · MET · COUNTDOWN",
            icon="clock",
            status="ONLINE",
            installed=True,
            softkeys=[
                SoftkeyConfig(index=1, label="START", action="clk_start_pause", enabled=True),
                SoftkeyConfig(index=2, label="LAP/MARK", action="clk_lap", enabled=True),
                SoftkeyConfig(index=3, label="RESET", action="clk_reset", enabled=True),
                SoftkeyConfig(index=4, label="CD START", action="clk_cd_toggle", enabled=True),
            ],
        )
    )

    target_registry.register(
        AppManifest(
            id="diag_logs",
            slot=3,
            name="DIAG / LOGS",
            subtitle="MASTER CAUTION & EVENT HISTORY",
            icon="logs",
            status="ONLINE",
            installed=True,
            softkeys=[
                SoftkeyConfig(index=1, label="ACK", action="ack_caution", enabled=True),
                SoftkeyConfig(index=2, label="-", action=None, enabled=False),
                SoftkeyConfig(index=3, label="-", action=None, enabled=False),
                SoftkeyConfig(index=4, label="HOME", action="go_home", enabled=True),
            ],
        )
    )

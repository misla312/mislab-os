/**
 * Global keyboard hardware simulator:
 *  - ArrowLeft / ArrowUp    : Rotary Encoder (-1)
 *  - ArrowRight / ArrowDown : Rotary Encoder (+1)
 *  - Enter                  : Encoder Click
 *  - 1, 2, 3, 4             : Physical Softkeys 1..4
 *  - Escape                 : Dedicated HOME button
 *  - Q / W                  : Physical Toggle Switches SW1 / SW2
 *  - F1 / F2                : Sim POD_BENCH Attach/Detach & Frame Error
 *  - A                      : ACK Master Caution / Warning
 */

export function initHardwareSimulator({ sendEvent, onLocalVisualPulse }) {
  window.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.altKey || event.metaKey) return;

    const key = event.key;

    if (key === "ArrowLeft" || key === "ArrowUp") {
      event.preventDefault();
      sendEvent({ type: "encoder_delta", delta: -1 });
      onLocalVisualPulse("ENCODER", "ENC -1");
      return;
    }

    if (key === "ArrowRight" || key === "ArrowDown") {
      event.preventDefault();
      sendEvent({ type: "encoder_delta", delta: 1 });
      onLocalVisualPulse("ENCODER", "ENC +1");
      return;
    }

    if (key === "Enter") {
      event.preventDefault();
      sendEvent({ type: "encoder_click" });
      onLocalVisualPulse("ENCODER", "ENC CLICK");
      return;
    }

    if (key === "1" || key === "2" || key === "3" || key === "4") {
      event.preventDefault();
      const index = Number(key);
      sendEvent({ type: "softkey", index });
      onLocalVisualPulse(`KEY_${index}`, `KEY ${index}`);
      return;
    }

    if (key === "Escape") {
      event.preventDefault();
      sendEvent({ type: "home" });
      onLocalVisualPulse("HOME", "HOME");
      return;
    }

    if (key === "q" || key === "Q") {
      event.preventDefault();
      sendEvent({ type: "toggle_sw1" });
      onLocalVisualPulse("SW1", "SW1 TOGGLE");
      return;
    }

    if (key === "w" || key === "W") {
      event.preventDefault();
      sendEvent({ type: "toggle_sw2" });
      onLocalVisualPulse("SW2", "SW2 TOGGLE");
      return;
    }

    if (key === "F1") {
      event.preventDefault();
      sendEvent({ type: "sim_pod_toggle" });
      onLocalVisualPulse("POD", "F1: POD");
      return;
    }

    if (key === "F2") {
      event.preventDefault();
      sendEvent({ type: "sim_pod_error" });
      onLocalVisualPulse("POD", "F2: POD ERR");
      return;
    }

    if (key === "a" || key === "A") {
      event.preventDefault();
      sendEvent({ type: "ack_caution" });
      onLocalVisualPulse("ALERT", "ACK");
    }
  });
}

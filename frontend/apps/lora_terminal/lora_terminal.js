import { openQwertyModal } from "/static/js/config_view.js";

let lastTxPromptSeq = 0;
let lastEncScrollSeq = 0;
let lastPacketCount = 0;
let lastScrollTop = 0;

export function renderLoraTerminal(app, { state, sendEvent }) {
  const lora = state.lora_state || { rssi: null, snr: null, rx_count: 0, loss_count: 0, packets: [] };
  const net = state.config?.net_rf || { lora_freq_mhz: 915.0, lora_sf: 7, lora_bw_khz: 125 };

  const container = document.createElement("div");
  container.className = "lora-terminal";

  container.innerHTML = `
    <div class="lora-metrics-bar">
      <div class="lora-metric">
        <span class="lora-m-label">RSSI (dBm)</span>
        <span class="lora-m-val">${lora.rssi !== null && lora.rssi !== undefined ? lora.rssi : "--"}</span>
      </div>
      <div class="lora-metric">
        <span class="lora-m-label">SNR (dB)</span>
        <span class="lora-m-val">${lora.snr !== null && lora.snr !== undefined ? lora.snr : "--"}</span>
      </div>
      <div class="lora-metric">
        <span class="lora-m-label">RX / LOSS</span>
        <span class="lora-m-val">${lora.rx_count} / ${lora.loss_count}</span>
      </div>
      <div class="lora-params">
        <span>${net.lora_freq_mhz} MHz</span>
        <span>SF${net.lora_sf} // ${net.lora_bw_khz}k</span>
      </div>
    </div>

    <div class="lora-log-list" id="lora-log-list">
      ${
        lora.packets.length === 0
          ? `<div class="lora-empty">NO PACKETS LOGGED // PRESS PING OR SIM RX</div>`
          : lora.packets
              .map((p) => {
                const cls =
                  p.direction === "TX"
                    ? "is-tx"
                    : p.direction === "WARN"
                    ? "is-warn"
                    : "is-rx";
                const sig =
                  p.rssi !== null && p.rssi !== undefined
                    ? ` [RSSI:${p.rssi} SNR:${p.snr}]`
                    : "";
                return `<div class="lora-log-row ${cls}">
                  <span class="lora-ts">${p.ts}</span>
                  <span class="lora-dir">${p.direction}</span>
                  <span class="lora-node">${p.node_id}</span>
                  <span class="lora-payload">${p.payload}${sig}</span>
                </div>`;
              })
              .join("")
      }
    </div>
  `;

  const logList = container.querySelector("#lora-log-list");
  if (logList) {
    if (lora.packets.length !== lastPacketCount) {
      lastPacketCount = lora.packets.length;
      requestAnimationFrame(() => {
        logList.scrollTop = logList.scrollHeight;
        lastScrollTop = logList.scrollTop;
      });
    } else {
      requestAnimationFrame(() => {
        logList.scrollTop = lastScrollTop;
      });
    }
    logList.addEventListener("scroll", () => {
      lastScrollTop = logList.scrollTop;
    });
  }

  // Encoder scroll through message history
  if (
    state.last_event &&
    state.last_event.control === "ENCODER" &&
    state.last_event.seq > lastEncScrollSeq
  ) {
    lastEncScrollSeq = state.last_event.seq;
    if (logList) {
      const delta = state.last_event.label.includes("+1") ? 48 : -48;
      requestAnimationFrame(() => {
        logList.scrollTop += delta;
        lastScrollTop = logList.scrollTop;
      });
    }
  }

  // Open QWERTY modal when Softkey 3 (TX MSG) is pressed
  if (
    state.last_event &&
    state.last_event.control === "KEY_3" &&
    state.last_event.seq > lastTxPromptSeq
  ) {
    lastTxPromptSeq = state.last_event.seq;
    setTimeout(() => {
      openQwertyModal("LORA TX MESSAGE", "", (msg) => {
        sendEvent({ type: "lora_tx_msg", message: msg });
      });
    }, 0);
  }

  return container;
}

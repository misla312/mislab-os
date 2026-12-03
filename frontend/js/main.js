import { StationWSClient } from "/static/js/ws_client.js";
import { initHardwareSimulator } from "/static/js/hardware_sim.js";
import { frontendRegistry } from "/static/js/app_registry.js";
import { renderConfigView } from "/static/js/config_view.js";

const osScreenEl = document.getElementById("os-screen");
const sysStatusBtnEl = document.getElementById("sys-status-btn");
const sysStatusTextEl = document.getElementById("sys-status-text");
const sw1TopEl = document.getElementById("sw1-top");
const sw2TopEl = document.getElementById("sw2-top");
const centralAreaEl = document.getElementById("central-area");
const softkeyBarEl = document.getElementById("softkey-bar");
const dimOverlayEl = document.getElementById("dim-overlay");
const hwEventHudEl = document.getElementById("hw-event-hud");
const hwEventLabelEl = document.getElementById("hw-event-label");

let currentState = null;
let lastEventSeq = 0;
let hudTimeout = null;
let standbyClockEl = null;

function updateViewportScale() {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  if (vw <= 805 && vh <= 485) {
    osScreenEl.style.transform = "scale(1)";
    return;
  }
  const scale = Math.min((vw - 24) / 800, (vh - 44) / 480);
  osScreenEl.style.transform = `scale(${Math.max(0.5, scale)})`;
}

function getFormattedTime() {
  const now = new Date();
  const isUtc = currentState?.config?.gps_time?.time_format === "UTC";
  const hh = String(isUtc ? now.getUTCHours() : now.getHours()).padStart(2, "0");
  const mm = String(isUtc ? now.getUTCMinutes() : now.getMinutes()).padStart(2, "0");
  const ss = String(isUtc ? now.getUTCSeconds() : now.getSeconds()).padStart(2, "0");
  return isUtc ? `${hh}:${mm}:${ss} UTC` : `${hh}:${mm}:${ss}`;
}

function updateClock() {
  if (standbyClockEl && document.body.contains(standbyClockEl)) {
    standbyClockEl.textContent = getFormattedTime();
  }
}

function triggerHudPulse(control, label) {
  if (hwEventLabelEl && hwEventHudEl) {
    hwEventLabelEl.textContent = label;
    hwEventHudEl.classList.add("active");
    if (hudTimeout) clearTimeout(hudTimeout);
    hudTimeout = setTimeout(() => hwEventHudEl.classList.remove("active"), 600);
  }
  if (control && control.startsWith("KEY_")) {
    const idx = Number(control.split("_")[1]);
    const btn = softkeyBarEl.querySelector(`[data-softkey-index="${idx}"]`);
    if (btn) {
      btn.classList.add("is-pressed");
      setTimeout(() => btn.classList.remove("is-pressed"), 160);
    }
  }
}

function renderTopBar(state) {
  const alert = state.master_caution;
  if (alert) {
    const isWarn = alert.level === "WARNING";
    const blinkCls = !alert.acked ? "is-blinking" : "";
    sysStatusBtnEl.className = `sys-status ${isWarn ? "is-warning" : "is-caution"} ${blinkCls}`;
    sysStatusTextEl.textContent = `${isWarn ? "MASTER WARNING" : "MASTER CAUTION"}: ${alert.message}`;
  } else {
    sysStatusBtnEl.className = "sys-status is-ok";
    const podTxt = state.pod?.state === "ATTACHED" ? "POD: ATT" : state.pod?.state === "ERROR" ? "POD: ERR" : "SYS OK";
    const metTxt = state.mission_clock?.met_running ? ` // MET` : "";
    sysStatusTextEl.textContent = `${podTxt}${metTxt}`;
  }

  sw1TopEl.textContent = `SW1: ${state.sw1 ? "ON" : "OFF"}`;
  sw1TopEl.className = state.sw1 ? "is-on" : "";
  sw2TopEl.textContent = `SW2: ${state.sw2 ? "ON" : "OFF"}`;
  sw2TopEl.className = state.sw2 ? "is-on" : "";

  const theme = state.config?.display?.theme || "DAY";
  osScreenEl.classList.toggle("theme-night", theme === "NIGHT");

  const brightness = Number(state.config?.display?.brightness ?? 100);
  dimOverlayEl.style.opacity = String(Math.max(0, (100 - brightness) / 110));

  if (state.last_event && state.last_event.seq > lastEventSeq) {
    lastEventSeq = state.last_event.seq;
    triggerHudPulse(state.last_event.control, state.last_event.label);
  }
}

function renderStandbyView() {
  const view = document.createElement("div");
  view.className = "standby-view";
  view.innerHTML = `
    <h1 class="standby-logo">MISLAB</h1>
    <div class="standby-clock" id="standby-clock">${getFormattedTime()}</div>
  `;
  standbyClockEl = view.querySelector("#standby-clock");
  return view;
}

function renderLauncherView(state) {
  const view = document.createElement("div");
  view.className = "launcher-view";

  const header = document.createElement("div");
  header.className = "launcher-header";
  header.innerHTML = `
    <span>APPS // MODULAR LAUNCHER</span>
    <span>PAGE ${state.current_page ?? 1}/${state.total_pages ?? 1}</span>
  `;

  const grid = document.createElement("div");
  grid.className = "launcher-grid";

  state.apps.forEach((app, idx) => {
    const isSelected = state.selected_slot === idx;
    const cell = document.createElement("div");
    cell.className = `slot-cell ${isSelected ? "is-selected" : ""}`;
    cell.innerHTML = `
      <div class="slot-top">
        <span>SLOT 0${app.slot + 1}</span>
        <span>${app.status}</span>
      </div>
      <div class="slot-name">${app.name}</div>
      <div class="slot-sub">${app.subtitle}</div>
    `;
    cell.addEventListener("click", () => {
      wsClient.sendEvent({ type: "select_slot", slot: idx, open_if_selected: true });
    });
    grid.appendChild(cell);
  });

  view.appendChild(header);
  view.appendChild(grid);
  return view;
}

function renderCentralArea(state) {
  if (state.active_view === "standby") {
    centralAreaEl.replaceChildren(renderStandbyView());
  } else if (state.active_view === "launcher") {
    centralAreaEl.replaceChildren(renderLauncherView(state));
  } else if (state.active_view === "config") {
    centralAreaEl.replaceChildren(
      renderConfigView(state, { sendEvent: (p) => wsClient.sendEvent(p) })
    );
  } else if (state.active_app) {
    centralAreaEl.replaceChildren(
      frontendRegistry.render(state.active_app, {
        onBackLauncher: () => wsClient.sendEvent({ type: "softkey", index: 1 }),
        sendEvent: (p) => wsClient.sendEvent(p),
        state,
      })
    );
  }
}

function renderSoftkeys(state) {
  softkeyBarEl.innerHTML = "";
  (state.softkeys || []).forEach((sk) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.dataset.softkeyIndex = String(sk.index);
    btn.className = `softkey-btn ${sk.enabled ? "" : "is-disabled"}`;
    btn.textContent = sk.label;
    btn.addEventListener("click", () => {
      wsClient.sendEvent({ type: "softkey", index: sk.index });
    });
    softkeyBarEl.appendChild(btn);
  });
}

function renderScreensaver(state) {
  let ss = document.getElementById("screensaver-overlay");
  if (!state.screensaver_active) {
    if (ss) ss.remove();
    return;
  }
  if (!ss) {
    ss = document.createElement("div");
    ss.id = "screensaver-overlay";
    ss.className = "screensaver-overlay";
    osScreenEl.appendChild(ss);
  }
  const podState = state.pod?.state || "DETACHED";
  const loraFreq = state.config?.net_rf?.lora_freq_mhz ?? 915.0;
  const alertTxt = state.master_caution ? state.master_caution.message : "NO ACTIVE ALERTS";
  ss.innerHTML = `
    <div class="ss-clock">${getFormattedTime()}</div>
    <div class="ss-meta">POD: ${podState} &nbsp;|&nbsp; LORA: ${loraFreq} MHz READY</div>
    <div class="ss-alert" style="color:${state.master_caution ? "var(--amber)" : "var(--gray)"};">${alertTxt}</div>
  `;
}

function renderState(state) {
  currentState = state;
  renderTopBar(state);
  renderCentralArea(state);
  renderSoftkeys(state);
  renderScreensaver(state);
}

const wsClient = new StationWSClient({
  onState: renderState,
  onConnectionChange: () => {},
});

sysStatusBtnEl.addEventListener("click", () => {
  if (currentState?.master_caution) {
    if (!currentState.master_caution.acked) {
      wsClient.sendEvent({ type: "ack_caution" });
    } else {
      wsClient.sendEvent({ type: "clear_caution" });
    }
  }
});

initHardwareSimulator({
  sendEvent: (payload) => wsClient.sendEvent(payload),
  onLocalVisualPulse: (control, label) => triggerHudPulse(control, label),
});

window.addEventListener("resize", updateViewportScale);
updateViewportScale();
setInterval(updateClock, 1000);
wsClient.connect();

/**
 * 5-tab CONFIG view + On-Screen QWERTY Touch Keyboard for MISLAB // OS.
 */

let cachedWifi = [];
let wifiLoaded = false;
let cachedBt = [];
let btLoaded = false;
let btPairStatus = "";
let powerConfirm = null; // "reboot" | "shutdown" | null
let powerStatusMsg = "";
let gitSyncMsg = "IDLE";
let gitSyncState = "idle"; // idle | syncing | updated | uptodate | error
let gitCurrentRev = "--";
let gitRevLoaded = false;
let lastHandledClickSeq = 0;

export function openQwertyModal(title, initialValue, onConfirm) {
  const modal = document.createElement("div");
  modal.className = "kbd-modal";
  let value = initialValue || "";
  let keyFocusIdx = 0;

  const rows = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L", "-"],
    ["Z", "X", "C", "V", "B", "N", "M", ".", "_", "DEL"],
    ["CANCEL", "SPACE", "OK"],
  ];
  const flatKeys = rows.flat();

  const pressKey = (k) => {
    if (k === "DEL") {
      value = value.slice(0, -1);
      render();
    } else if (k === "SPACE") {
      value += " ";
      render();
    } else if (k === "CANCEL") {
      cleanup();
      modal.remove();
    } else if (k === "OK") {
      cleanup();
      modal.remove();
      onConfirm(value);
    } else {
      value += k;
      render();
    }
  };

  const onKeyDown = (e) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      e.stopPropagation();
      keyFocusIdx = (keyFocusIdx - 1 + flatKeys.length) % flatKeys.length;
      render();
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      e.stopPropagation();
      keyFocusIdx = (keyFocusIdx + 1) % flatKeys.length;
      render();
    } else if (e.key === "Enter") {
      e.preventDefault();
      e.stopPropagation();
      pressKey(flatKeys[keyFocusIdx]);
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      cleanup();
      modal.remove();
    }
  };

  const cleanup = () => {
    window.removeEventListener("keydown", onKeyDown, true);
  };

  window.addEventListener("keydown", onKeyDown, true);

  const render = () => {
    let flatCounter = 0;
    modal.innerHTML = `
      <div class="kbd-display">
        <span style="color:var(--gray);font-size:12px;">${title}</span>
        <span>${value || "_"}</span>
      </div>
      <div class="kbd-rows">
        ${rows
          .map(
            (r) =>
              `<div class="kbd-row">${r
                .map((k) => {
                  const idx = flatCounter++;
                  const focusCls = idx === keyFocusIdx ? "enc-focus" : "";
                  const extraStyle =
                    k === "SPACE"
                      ? "flex:2;"
                      : k === "CANCEL"
                      ? "color:var(--gray);"
                      : k === "OK"
                      ? "color:var(--cyan);"
                      : "";
                  return `<button type="button" class="kbd-key ${focusCls}" data-k="${k}" style="${extraStyle}">${k}</button>`;
                })
                .join("")}</div>`
          )
          .join("")}
      </div>
    `;

    modal.querySelectorAll(".kbd-key").forEach((btn) => {
      btn.addEventListener("click", () => pressKey(btn.dataset.k));
    });
  };

  render();
  document.getElementById("central-area").appendChild(modal);
}

export function renderConfigView(state, { sendEvent }) {
  const wrapper = document.createElement("div");
  wrapper.className = "config-view";

  const tabsHtml = (state.config_tabs || [])
    .map(
      (name, idx) =>
        `<button type="button" class="config-tab-btn ${state.config_tab === idx ? "is-active" : ""}" data-tab="${idx}">${name}</button>`
    )
    .join("");

  wrapper.innerHTML = `
    <div class="config-tabs">${tabsHtml}</div>
    <div class="config-body" id="config-body"></div>
  `;

  wrapper.querySelectorAll(".config-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      powerConfirm = null;
      sendEvent({ type: "set_config_tab", tab: Number(btn.dataset.tab) });
    });
  });

  const body = wrapper.querySelector("#config-body");
  const tabName = (state.config_tabs || [])[state.config_tab] || "NET/RF";

  if (tabName === "NET/RF") {
    renderNetRfTab(body, state, sendEvent);
  } else if (tabName === "SWITCHES") {
    renderSwitchesTab(body, state, sendEvent);
  } else if (tabName === "DISPLAY") {
    renderDisplayTab(body, state, sendEvent);
  } else if (tabName === "GPS/TIME") {
    renderGpsTimeTab(body, state, sendEvent);
  } else if (tabName === "SYSTEM") {
    renderSystemTab(body, state, sendEvent);
  }

  const focusIdx = state.config_item_idx ?? 0;
  const focusedEl = body.querySelector(`[data-cfg-idx="${focusIdx}"]`);
  if (focusedEl) {
    focusedEl.classList.add("enc-focus");
    requestAnimationFrame(() => focusedEl.scrollIntoView({ block: "nearest" }));
  }

  if (
    state.last_event &&
    state.last_event.label === "ENC CLICK" &&
    state.last_event.seq > lastHandledClickSeq
  ) {
    lastHandledClickSeq = state.last_event.seq;
    if (focusedEl) {
      setTimeout(() => focusedEl.click(), 0);
    }
  }

  return wrapper;
}

function renderNetRfTab(body, state, sendEvent) {
  const net = state.config.net_rf;
  if (!wifiLoaded) {
    wifiLoaded = true;
    fetch("/api/wifi-scan")
      .then((r) => r.json())
      .then((d) => {
        cachedWifi = d.networks || [];
        const listEl = body.querySelector("#wifi-list");
        if (listEl) renderWifiRows(listEl, net, sendEvent);
      })
      .catch(() => {});
  }

  body.innerHTML = `
    <div class="cfg-section-title">WI-FI NETWORKS</div>
    <div class="wifi-list" id="wifi-list">
      <div class="wifi-item"><span>Scanning...</span></div>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">TAILSCALE TUNNEL</span>
      <button type="button" class="btn-flat ${net.tailscale_enabled ? "is-active" : ""}" id="btn-tailscale" data-cfg-idx="4">
        ${net.tailscale_enabled ? "ENABLED" : "DISABLED"}
      </button>
    </div>

    <div class="cfg-section-title" style="margin-top:4px;">LORA RF (${net.lora_freq_mhz} MHz)</div>
    <div class="cfg-row">
      <span class="cfg-label">SPREADING FACTOR</span>
      <button type="button" class="btn-flat is-active" id="btn-sf-cycle" data-cfg-idx="5">SF${net.lora_sf}</button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">BANDWIDTH</span>
      <button type="button" class="btn-flat is-active" id="btn-bw-cycle" data-cfg-idx="6">${net.lora_bw_khz} kHz</button>
    </div>

    <div class="cfg-section-title" style="margin-top:4px;">BLUETOOTH</div>
    <div class="cfg-row">
      <span class="cfg-label">BT RADIO</span>
      <button type="button" class="btn-flat ${net.bluetooth_enabled ? "is-active" : ""}" id="btn-bt-toggle" data-cfg-idx="7">
        ${net.bluetooth_enabled ? "ENABLED" : "DISABLED"}
      </button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">DEVICE</span>
      <button type="button" class="btn-flat" id="btn-bt-device" data-cfg-idx="8">${net.bt_device || "NONE"}</button>
    </div>
    <div class="cfg-row" style="border-bottom:none;">
      <span class="cfg-label">${btPairStatus || "PAIRING"}</span>
      <button type="button" class="btn-flat is-active" id="btn-bt-pair" data-cfg-idx="9">PAIR / CONNECT</button>
    </div>
  `;

  if (!btLoaded) {
    btLoaded = true;
    fetch("/api/bt-scan")
      .then((r) => r.json())
      .then((d) => {
        cachedBt = d.devices || [];
      })
      .catch(() => {});
  }

  body.querySelector("#btn-bt-toggle").addEventListener("click", () => {
    sendEvent({
      type: "update_config",
      section: "net_rf",
      data: { bluetooth_enabled: !net.bluetooth_enabled },
    });
  });

  body.querySelector("#btn-bt-device").addEventListener("click", () => {
    const names = ["NONE", ...cachedBt.map((d) => d.name)];
    const curr = net.bt_device || "NONE";
    const nextDev = names[(names.indexOf(curr) + 1) % names.length];
    btPairStatus = "";
    sendEvent({
      type: "update_config",
      section: "net_rf",
      data: { bt_device: nextDev, bluetooth_enabled: nextDev !== "NONE" ? true : net.bluetooth_enabled },
    });
  });

  body.querySelector("#btn-bt-pair").addEventListener("click", () => {
    const devName = net.bt_device || "NONE";
    if (devName === "NONE") {
      btPairStatus = "SELECT DEVICE FIRST";
      renderNetRfTab(body, state, sendEvent);
      return;
    }
    const devObj = cachedBt.find((d) => d.name === devName) || { mac: "", name: devName };
    btPairStatus = "PAIRING...";
    renderNetRfTab(body, state, sendEvent);
    fetch("/api/bt-pair", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(devObj),
    })
      .then((r) => r.json())
      .then((d) => {
        btPairStatus = d.message || "PAIRED";
        renderNetRfTab(body, state, sendEvent);
      });
  });

  renderWifiRows(body.querySelector("#wifi-list"), net, sendEvent, state.config_item_idx ?? 0);

  body.querySelector("#btn-tailscale").addEventListener("click", () => {
    sendEvent({
      type: "update_config",
      section: "net_rf",
      data: { tailscale_enabled: !net.tailscale_enabled },
    });
  });

  body.querySelector("#btn-sf-cycle").addEventListener("click", () => {
    const sfs = [7, 8, 9, 10, 11, 12];
    const nextSf = sfs[(sfs.indexOf(net.lora_sf) + 1) % sfs.length];
    sendEvent({
      type: "update_config",
      section: "net_rf",
      data: { lora_sf: nextSf },
    });
  });

  body.querySelector("#btn-bw-cycle").addEventListener("click", () => {
    const bws = [125, 250, 500];
    const nextBw = bws[(bws.indexOf(net.lora_bw_khz) + 1) % bws.length];
    sendEvent({
      type: "update_config",
      section: "net_rf",
      data: { lora_bw_khz: nextBw },
    });
  });
}

function renderWifiRows(listEl, net, sendEvent, focusIdx = -1) {
  if (!listEl) return;
  if (!cachedWifi.length) {
    listEl.innerHTML = `<div class="wifi-item"><span>No networks found</span></div>`;
    return;
  }
  listEl.innerHTML = cachedWifi
    .slice(0, 4)
    .map(
      (w, idx) => `
      <div class="wifi-item ${idx === focusIdx ? "enc-focus" : ""}" data-ssid="${w.ssid}" data-cfg-idx="${idx}">
        <span>${w.ssid} ${net.wifi_ssid === w.ssid ? "(ACTIVE)" : ""}</span>
        <span style="color:var(--gray)">${w.signal}% ${w.security}</span>
      </div>`
    )
    .join("");

  listEl.querySelectorAll(".wifi-item").forEach((row) => {
    row.addEventListener("click", () => {
      const ssid = row.dataset.ssid;
      openQwertyModal(`PASSWORD FOR ${ssid}`, "", () => {
        sendEvent({
          type: "update_config",
          section: "net_rf",
          data: { wifi_ssid: ssid },
        });
      });
    });
  });
}

function renderSwitchesTab(body, state, sendEvent) {
  const swCfg = state.config.switches;
  const funcs = swCfg.available_functions || ["UNASSIGNED", "RF_PWR", "SYS_ARM", "MUTE", "NIGHT_MODE"];
  const gpio = state.gpio_live || {};
  const pins = state.config.gpio_pins_bcm || {};

  const nextFunc = (curr) => funcs[(funcs.indexOf(curr) + 1) % funcs.length];

  body.innerHTML = `
    <div class="cfg-row">
      <span class="cfg-label">SW1 (BCM ${pins.toggle_switches?.sw1 ?? 23})</span>
      <button type="button" class="btn-flat is-active" id="btn-sw1-fn" data-cfg-idx="0">${swCfg.sw1}</button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">SW2 (BCM ${pins.toggle_switches?.sw2 ?? 24})</span>
      <button type="button" class="btn-flat is-active" id="btn-sw2-fn" data-cfg-idx="1">${swCfg.sw2}</button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">INVERT ENCODER</span>
      <button type="button" class="btn-flat ${swCfg.invert_encoder ? "is-amber" : ""}" id="btn-inv-enc" data-cfg-idx="2">
        ${swCfg.invert_encoder ? "INVERTED" : "NORMAL"}
      </button>
    </div>

    <div class="cfg-section-title" style="margin-top:4px;">GPIO LIVE (${state.config.simulation_mode ? "SIM" : "BCM"}) // EC11:${pins.encoder_ec11?.clk ?? 17}/${pins.encoder_ec11?.dt ?? 27}/${pins.encoder_ec11?.sw ?? 22} HOME:${pins.home_button ?? 26}</div>
    <div class="gpio-matrix">
      <div class="gpio-cell ${gpio.sw1 ? "is-high" : ""}"><span>SW1</span><span>${gpio.sw1 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.sw2 ? "is-high" : ""}"><span>SW2</span><span>${gpio.sw2 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.home ? "is-high" : ""}"><span>HOME</span><span>${gpio.home ?? 0}</span></div>
      <div class="gpio-cell ${gpio.key1 ? "is-high" : ""}"><span>KEY1</span><span>${gpio.key1 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.key2 ? "is-high" : ""}"><span>KEY2</span><span>${gpio.key2 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.key3 ? "is-high" : ""}"><span>KEY3</span><span>${gpio.key3 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.key4 ? "is-high" : ""}"><span>KEY4</span><span>${gpio.key4 ?? 0}</span></div>
      <div class="gpio-cell ${gpio.enc_sw ? "is-high" : ""}"><span>ENC_SW</span><span>${gpio.enc_sw ?? 0}</span></div>
      <div class="gpio-cell ${gpio.enc_dir ? "is-high" : ""}"><span>ENC_DIR</span><span>${gpio.enc_dir ?? 0}</span></div>
    </div>
  `;

  body.querySelector("#btn-sw1-fn").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "switches", data: { sw1: nextFunc(swCfg.sw1) } });
  });
  body.querySelector("#btn-sw2-fn").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "switches", data: { sw2: nextFunc(swCfg.sw2) } });
  });
  body.querySelector("#btn-inv-enc").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "switches", data: { invert_encoder: !swCfg.invert_encoder } });
  });
}

function renderDisplayTab(body, state, sendEvent) {
  const disp = state.config.display;
  const timeoutMin = state.config.standby_timeout_min ?? 5;
  body.innerHTML = `
    <div class="cfg-row">
      <span class="cfg-label">BRIGHTNESS (${disp.brightness}%)</span>
      <div style="display:flex;gap:10px;align-items:center;">
        <input type="range" id="rng-brightness" min="10" max="100" step="10" value="${disp.brightness}" />
        <button type="button" class="btn-flat is-active" id="btn-bright-cycle" data-cfg-idx="0">${disp.brightness}%</button>
      </div>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">DISPLAY THEME</span>
      <button type="button" class="btn-flat ${disp.theme === "NIGHT" ? "is-amber" : "is-active"}" id="btn-theme-cycle" data-cfg-idx="1">
        ${disp.theme === "NIGHT" ? "NIGHT (AMBER)" : "DAY (WHITE/CYAN)"}
      </button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">STANDBY TIMEOUT</span>
      <div style="display:flex;gap:8px;">
        <button type="button" class="btn-flat" id="btn-standby-timeout" data-cfg-idx="2">${timeoutMin === 0 ? "OFF" : `${timeoutMin} MIN`}</button>
        <button type="button" class="btn-flat is-active" id="btn-test-standby">TEST STANDBY</button>
      </div>
    </div>
    <div class="cfg-row" style="border-bottom:none;padding-top:10px;">
      <span class="cfg-label">${powerStatusMsg ? `<span style="color:var(--amber);">${powerStatusMsg}</span>` : "POWER CONTROL"}</span>
      <div style="display:flex;gap:10px;align-items:center;">
        ${
          powerConfirm
            ? `<span style="color:var(--amber);font-size:11px;">CONFIRM ${powerConfirm.toUpperCase()}?</span>
               <button type="button" class="btn-flat is-danger" id="btn-pwr-yes" data-cfg-idx="${powerConfirm === "reboot" ? 3 : 4}">YES</button>
               <button type="button" class="btn-flat" id="btn-pwr-no">NO</button>`
            : `<button type="button" class="btn-flat is-amber" id="btn-reboot" data-cfg-idx="3">REBOOT</button>
               <button type="button" class="btn-flat is-danger" id="btn-shutdown" data-cfg-idx="4">SHUTDOWN</button>`
        }
      </div>
    </div>
  `;

  body.querySelector("#rng-brightness").addEventListener("change", (e) => {
    sendEvent({ type: "update_config", section: "display", data: { brightness: Number(e.target.value) } });
  });
  body.querySelector("#btn-bright-cycle").addEventListener("click", () => {
    const levels = [100, 80, 60, 40, 20, 10];
    const nextB = levels[(levels.indexOf(disp.brightness) + 1) % levels.length];
    sendEvent({ type: "update_config", section: "display", data: { brightness: nextB } });
  });
  body.querySelector("#btn-theme-cycle").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "display", data: { theme: disp.theme === "DAY" ? "NIGHT" : "DAY" } });
  });
  body.querySelector("#btn-standby-timeout").addEventListener("click", () => {
    const opts = [0, 1, 5, 15];
    const nextT = opts[(opts.indexOf(timeoutMin) + 1) % opts.length];
    sendEvent({ type: "update_config", section: "standby_timeout_min", data: nextT });
  });
  body.querySelector("#btn-test-standby").addEventListener("click", () => {
    sendEvent({ type: "test_standby" });
  });

  if (powerConfirm) {
    const yesBtn = body.querySelector("#btn-pwr-yes");
    if (yesBtn) yesBtn.classList.add("enc-focus");
    yesBtn.addEventListener("click", () => {
      powerStatusMsg = "SENDING POWER CMD...";
      fetch(`/api/system/power/${powerConfirm}`, { method: "POST" })
        .then((r) => r.json())
        .then((d) => {
          powerStatusMsg = d.message || "DONE";
        })
        .catch(() => {
          powerStatusMsg = "POWER CMD ERR";
        })
        .finally(() => {
          powerConfirm = null;
          renderDisplayTab(body, state, sendEvent);
        });
    });
    body.querySelector("#btn-pwr-no").addEventListener("click", () => {
      powerConfirm = null;
      powerStatusMsg = "";
      renderDisplayTab(body, state, sendEvent);
    });
  } else {
    body.querySelector("#btn-reboot").addEventListener("click", () => {
      powerConfirm = "reboot";
      powerStatusMsg = "";
      renderDisplayTab(body, state, sendEvent);
    });
    body.querySelector("#btn-shutdown").addEventListener("click", () => {
      powerConfirm = "shutdown";
      powerStatusMsg = "";
      renderDisplayTab(body, state, sendEvent);
    });
  }
}

function renderGpsTimeTab(body, state, sendEvent) {
  const gt = state.config.gps_time;
  body.innerHTML = `
    <div class="cfg-row">
      <span class="cfg-label">HOME LATITUDE</span>
      <button type="button" class="btn-flat" id="btn-lat" data-cfg-idx="0">${gt.home_lat}</button>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">HOME LONGITUDE</span>
      <button type="button" class="btn-flat" id="btn-lon" data-cfg-idx="1">${gt.home_lon}</button>
    </div>
    <div class="cfg-row" style="border-bottom:none;">
      <span class="cfg-label">TIME FORMAT</span>
      <button type="button" class="btn-flat is-active" id="btn-fmt-cycle" data-cfg-idx="2">
        ${gt.time_format === "UTC" ? "UTC" : "LOCAL CLT"}
      </button>
    </div>
  `;

  body.querySelector("#btn-lat").addEventListener("click", () => {
    openQwertyModal("HOME LATITUDE", gt.home_lat, (val) => {
      sendEvent({ type: "update_config", section: "gps_time", data: { home_lat: val } });
    });
  });
  body.querySelector("#btn-lon").addEventListener("click", () => {
    openQwertyModal("HOME LONGITUDE", gt.home_lon, (val) => {
      sendEvent({ type: "update_config", section: "gps_time", data: { home_lon: val } });
    });
  });
  body.querySelector("#btn-fmt-cycle").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "gps_time", data: { time_format: gt.time_format === "LOCAL" ? "UTC" : "LOCAL" } });
  });
}

function renderSystemTab(body, state, sendEvent) {
  const t = state.telemetry || {};
  if (!gitRevLoaded) {
    gitRevLoaded = true;
    fetch("/api/system/git-info")
      .then((r) => r.json())
      .then((d) => {
        if (d.rev) {
          gitCurrentRev = d.rev;
          if (gitSyncState === "idle") {
            gitSyncMsg = `READY // HEAD ${d.rev}`;
          }
          const revEl = body.querySelector("#git-rev-val");
          const msgEl = body.querySelector("#git-sync-msg");
          if (revEl) revEl.textContent = `MISLAB // v1.0 (${d.rev})`;
          if (msgEl && gitSyncState === "idle") msgEl.textContent = gitSyncMsg;
        }
      })
      .catch(() => {});
  }

  const barPct =
    gitSyncState === "syncing"
      ? "55%"
      : gitSyncState === "idle"
      ? "0%"
      : "100%";
  const barCls = `git-sync-bar-fill is-${gitSyncState}`;

  body.innerHTML = `
    <div class="cfg-row">
      <span class="cfg-label">OS VERSION</span>
      <span class="cfg-val" id="git-rev-val">MISLAB // v1.0 (${gitCurrentRev})</span>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">DISK FREE</span>
      <span class="cfg-val">${t.disk_free_gb ?? "--"} / ${t.disk_total_gb ?? "--"} GB</span>
    </div>
    <div class="cfg-row" style="flex-direction:column;align-items:stretch;gap:5px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span class="cfg-label">GIT SYNC</span>
        <button type="button" class="btn-flat is-active" id="btn-git-sync" data-cfg-idx="0">SYNC &amp; RELOAD</button>
      </div>
      <div class="git-sync-status-wrap">
        <div class="git-sync-status-text" id="git-sync-msg">${gitSyncMsg}</div>
        <div class="git-sync-bar-track">
          <div class="${barCls}" style="width:${barPct};"></div>
        </div>
      </div>
    </div>
    <div class="cfg-row">
      <span class="cfg-label">POD AUTO-OPEN</span>
      <button type="button" class="btn-flat ${state.config.pod_auto_open ? "is-active" : ""}" id="btn-pod-auto" data-cfg-idx="1">
        ${state.config.pod_auto_open ? "ENABLED" : "DISABLED"}
      </button>
    </div>
    <div class="cfg-row" style="border-bottom:none;">
      <span class="cfg-label">ALERTS</span>
      <div style="display:flex;gap:6px;">
        <button type="button" class="btn-flat is-amber" id="btn-test-caution" data-cfg-idx="2">TEMP</button>
        <button type="button" class="btn-flat is-danger" id="btn-test-warn" data-cfg-idx="3">LORA</button>
        <button type="button" class="btn-flat is-active" id="btn-clear-alert" data-cfg-idx="4">CLEAR</button>
      </div>
    </div>
  `;

  body.querySelector("#btn-pod-auto").addEventListener("click", () => {
    sendEvent({ type: "update_config", section: "pod_auto_open", data: !state.config.pod_auto_open });
  });
  body.querySelector("#btn-test-caution").addEventListener("click", () => {
    sendEvent({ type: "trigger_caution", level: "CAUTION", message: "CPU TEMP HIGH" });
  });
  body.querySelector("#btn-test-warn").addEventListener("click", () => {
    sendEvent({ type: "trigger_caution", level: "WARNING", message: "LORA LINK LOST" });
  });
  body.querySelector("#btn-clear-alert").addEventListener("click", () => {
    sendEvent({ type: "clear_caution" });
  });

  body.querySelector("#btn-git-sync").addEventListener("click", () => {
    gitSyncState = "syncing";
    gitSyncMsg = "CONNECTING GITHUB // PULLING...";
    renderSystemTab(body, state, sendEvent);
    fetch("/api/system/git-sync", { method: "POST" })
      .then((r) => r.json())
      .then((d) => {
        if (d.rev) gitCurrentRev = d.rev;
        if (!d.ok) {
          gitSyncState = "error";
          gitSyncMsg = d.output || "SYNC FAILED";
          renderSystemTab(body, state, sendEvent);
          return;
        }
        if (d.updated) {
          gitSyncState = "updated";
          gitSyncMsg = `UPDATED -> ${d.rev} // RELOADING...`;
          renderSystemTab(body, state, sendEvent);
          setTimeout(() => {
            window.location.replace(`/?sync=${Date.now()}`);
          }, 900);
        } else {
          gitSyncState = "uptodate";
          gitSyncMsg = `UP TO DATE (${d.rev})`;
          renderSystemTab(body, state, sendEvent);
        }
      })
      .catch(() => {
        gitSyncState = "error";
        gitSyncMsg = "NETWORK / SERVER ERR";
        renderSystemTab(body, state, sendEvent);
      });
  });
}

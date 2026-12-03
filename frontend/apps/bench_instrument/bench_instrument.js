/**
 * BENCH / INSTRUMENT App: SCOPE (HTML5 Canvas), PWM/SERVO, UART SNIFFER.
 */

let scopeAnimId = null;

export function renderBenchInstrument(app, { state }) {
  if (scopeAnimId) {
    cancelAnimationFrame(scopeAnimId);
    scopeAnimId = null;
  }

  const b = state.bench || {};
  const pod = state.pod || { state: "DETACHED" };
  const container = document.createElement("div");
  container.className = "bench-view";

  const headerHtml = `
    <div class="bench-header">
      <span>BENCH // ${b.mode}</span>
      <span style="color:${pod.state === "ATTACHED" ? "var(--green)" : "var(--amber)"};">
        POD: ${pod.state}${pod.pod_id ? ` (${pod.pod_id})` : " (DEMO)"}
      </span>
    </div>
  `;

  if (b.mode === "SCOPE") {
    const vmax = b.scope_scale === "12V" ? 12.0 : 3.3;
    const vavg = (vmax * 0.52).toFixed(2);
    const freq = Math.round(1000 / Math.max(1, b.scope_timebase_ms) * 2.4);

    container.innerHTML = `
      ${headerHtml}
      <div class="scope-layout">
        <canvas id="scope-canvas" width="600" height="310"></canvas>
        <div class="scope-readouts">
          <div class="scope-stat"><span>SCALE</span><strong>0-${vmax}V</strong></div>
          <div class="scope-stat"><span>TIMEBASE</span><strong>${b.scope_timebase_ms} ms</strong></div>
          <div class="scope-stat"><span>Vmax</span><strong>${(vmax * 0.94).toFixed(2)} V</strong></div>
          <div class="scope-stat"><span>Vmin</span><strong>0.12 V</strong></div>
          <div class="scope-stat"><span>Vavg</span><strong>${vavg} V</strong></div>
          <div class="scope-stat"><span>FREQ</span><strong>${freq} Hz</strong></div>
          <div class="scope-stat"><span>TRIG</span><strong style="color:${b.scope_hold ? "var(--amber)" : "var(--green)"}">${b.scope_hold ? "HOLD" : "RUN"}</strong></div>
        </div>
      </div>
    `;

    const canvas = container.querySelector("#scope-canvas");
    const ctx = canvas.getContext("2d");
    let phase = 0;

    const drawScope = () => {
      if (!document.body.contains(canvas)) return;
      ctx.fillStyle = "#000000";
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      // Subtle 1px graticule
      ctx.strokeStyle = "#141920";
      ctx.lineWidth = 1;
      for (let x = 0; x < canvas.width; x += 60) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
        ctx.stroke();
      }
      for (let y = 0; y < canvas.height; y += 50) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
        ctx.stroke();
      }

      // Waveform
      ctx.strokeStyle = "#00E676";
      ctx.lineWidth = 2;
      ctx.beginPath();
      const cycles = Math.max(1, 20 / Math.max(1, b.scope_timebase_ms));
      for (let x = 0; x < canvas.width; x++) {
        const t = (x / canvas.width) * Math.PI * 2 * cycles + phase;
        const y = canvas.height / 2 - Math.sin(t) * (canvas.height * 0.36);
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();

      if (!b.scope_hold) {
        phase += 0.08;
      }
      scopeAnimId = requestAnimationFrame(drawScope);
    };
    drawScope();
  } else if (b.mode === "PWM") {
    const isDuty = b.pwm_mode === "DUTY";
    const val = isDuty ? b.pwm_duty : b.pwm_servo_deg;
    const maxVal = isDuty ? 100 : 180;
    const pct = Math.round((val / maxVal) * 100);

    container.innerHTML = `
      ${headerHtml}
      <div class="pwm-layout">
        <div class="pwm-big-val">${val}${isDuty ? "%" : "&deg;"}</div>
        <div class="pwm-sub">${isDuty ? "PWM DUTY CYCLE (1 kHz)" : "SERVO ANGLE (50 Hz)"}</div>
        <div class="pwm-bar-track">
          <div class="pwm-bar-fill" style="width:${pct}%;background:${b.pwm_enabled ? "var(--green)" : "var(--gray)"};"></div>
        </div>
        <div class="pwm-status" style="color:${b.pwm_enabled ? "var(--green)" : "var(--amber)"};">
          OUTPUT: ${b.pwm_enabled ? "ACTIVE" : "DISABLED"} // ENC TO ADJUST
        </div>
      </div>
    `;
  } else {
    const logs = b.uart_logs || [];
    container.innerHTML = `
      ${headerHtml}
      <div class="lora-log-list" id="uart-log-list">
        ${
          logs.length === 0
            ? `<div class="lora-empty">UART BUFFER CLEARED</div>`
            : logs.map((l) => `<div class="lora-log-row is-rx"><span class="lora-payload">${l}</span></div>`).join("")
        }
      </div>
    `;
  }

  return container;
}

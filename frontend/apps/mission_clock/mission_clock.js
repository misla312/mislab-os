/**
 * MISSION CLOCK / CHRONO App: Local, UTC, MET Stopwatch, Laps, and Countdown Timer.
 */

function fmtHMS(totalSec) {
  const s = Math.max(0, Math.floor(totalSec));
  const hrs = Math.floor(s / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const secs = s % 60;
  return `${String(hrs).padStart(2, "0")}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function renderMissionClock(app, { state }) {
  const clk = state.mission_clock || {};
  const now = new Date();
  const localStr = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}:${String(now.getSeconds()).padStart(2, "0")}`;
  const utcStr = `${String(now.getUTCHours()).padStart(2, "0")}:${String(now.getUTCMinutes()).padStart(2, "0")}:${String(now.getUTCSeconds()).padStart(2, "0")} UTC`;

  const container = document.createElement("div");
  container.className = "clock-view";

  const lapsHtml = (clk.laps || []).length
    ? clk.laps.map((l) => `<div class="lap-row">${l}</div>`).join("")
    : `<div class="lap-row" style="color:var(--gray);">NO LAPS MARKED</div>`;

  container.innerHTML = `
    <div class="clock-top-grid">
      <div class="clock-box">
        <span class="clock-lbl">LOCAL TIME</span>
        <strong class="clock-val">${localStr}</strong>
      </div>
      <div class="clock-box">
        <span class="clock-lbl">UTC TIME</span>
        <strong class="clock-val">${utcStr}</strong>
      </div>
    </div>

    <div class="clock-mid-grid">
      <div class="clock-box">
        <span class="clock-lbl">MET (MISSION ELAPSED)</span>
        <strong class="clock-big" style="color:${clk.met_running ? "var(--green)" : "var(--white)"};">${fmtHMS(clk.met_elapsed || 0)}</strong>
      </div>
      <div class="clock-box">
        <span class="clock-lbl">COUNTDOWN (ENC &plusmn;10s)</span>
        <strong class="clock-big" style="color:${clk.cd_running ? "var(--amber)" : "var(--cyan)"};">${fmtHMS(clk.cd_remaining ?? 60)}</strong>
      </div>
    </div>

    <div class="clock-laps">${lapsHtml}</div>
  `;

  return container;
}

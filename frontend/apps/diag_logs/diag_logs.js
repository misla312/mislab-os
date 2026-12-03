/**
 * DIAG / LOGS App: Master Caution / Warning & Event History.
 */

export function renderDiagLogs(app, { state }) {
  const history = state.alerts?.history || [];
  const container = document.createElement("div");
  container.className = "lora-terminal";

  container.innerHTML = `
    <div class="bench-header">
      <span>DIAGNOSTICS // ALERT &amp; EVENT LOGS</span>
      <span>[1] ACK ACTIVE ALERT</span>
    </div>
    <div class="lora-log-list">
      ${
        history.length === 0
          ? `<div class="lora-empty">NO EVENTS RECORDED</div>`
          : history
              .map((h) => {
                const cls =
                  h.level === "WARNING"
                    ? "is-warn"
                    : h.level === "CAUTION"
                    ? "is-warn"
                    : "is-rx";
                return `<div class="lora-log-row ${cls}">
                  <span class="lora-ts">${h.ts}</span>
                  <span class="lora-dir">${h.level}</span>
                  <span class="lora-payload">${h.message} ${h.acked ? "(ACK)" : "(ACTIVE)"}</span>
                </div>`;
              })
              .join("")
      }
    </div>
  `;

  return container;
}

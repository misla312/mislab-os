/**
 * Frontend dynamic module registry & minimal MFD view renderers.
 */
import { renderLoraTerminal } from "/static/apps/lora_terminal/lora_terminal.js";
import { renderBenchInstrument } from "/static/apps/bench_instrument/bench_instrument.js";
import { renderMissionClock } from "/static/apps/mission_clock/mission_clock.js";
import { renderDiagLogs } from "/static/apps/diag_logs/diag_logs.js";

class FrontendAppRegistry {
  constructor() {
    this.renderers = new Map();
  }

  register(appId, renderFn) {
    this.renderers.set(appId, renderFn);
  }

  render(app, ctx) {
    const customRenderer = this.renderers.get(app.id);
    if (customRenderer) {
      return customRenderer(app, ctx);
    }
    return renderUnmountedModuleView(app, ctx);
  }
}

export const frontendRegistry = new FrontendAppRegistry();
frontendRegistry.register("lora_terminal", renderLoraTerminal);
frontendRegistry.register("bench_instrument", renderBenchInstrument);
frontendRegistry.register("mission_clock", renderMissionClock);
frontendRegistry.register("diag_logs", renderDiagLogs);

export function renderUnmountedModuleView(app, { onBackLauncher }) {
  const container = document.createElement("div");
  container.className = "module-view";

  container.innerHTML = `
    <div style="display:flex;justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:10px;font-size:13px;">
      <span style="color:var(--amber);font-weight:700;">${app.name}</span>
      <span style="color:var(--gray);">ID: ${app.id.toUpperCase()}</span>
    </div>

    <div class="module-view-body">
      <h2>Módulo no instalado / Listo para montar</h2>
      <p>
        Slot modular preparado en <code>backend/apps/</code> y <code>app_registry.js</code>.
      </p>
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;border-top:1px solid var(--line);padding-top:12px;">
      <span style="font-size:12px;color:var(--gray);">ESC PARA VOLVER A MISLAB</span>
      <button type="button" class="btn-flat is-active" id="btn-back-launcher">VOLVER AL LAUNCHER</button>
    </div>
  `;

  container.querySelector("#btn-back-launcher").addEventListener("click", onBackLauncher);
  return container;
}

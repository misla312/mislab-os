/**
 * WebSocket client with automatic reconnection for the Kode Dot Station OS.
 */

export class StationWSClient {
  constructor({ onState, onConnectionChange }) {
    this.onState = onState;
    this.onConnectionChange = onConnectionChange;
    this.ws = null;
    this.reconnectTimer = null;
  }

  connect() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/ws`;

    this.onConnectionChange("connecting");
    this.ws = new WebSocket(url);

    this.ws.addEventListener("open", () => {
      this.onConnectionChange("online");
      if (this.reconnectTimer) {
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = null;
      }
    });

    this.ws.addEventListener("message", (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "state_update" && this.onState) {
          this.onState(data);
        }
      } catch (err) {
        console.error("Invalid WS message:", err);
      }
    });

    this.ws.addEventListener("close", () => {
      this.onConnectionChange("offline");
      this.scheduleReconnect();
    });

    this.ws.addEventListener("error", () => {
      this.onConnectionChange("offline");
    });
  }

  scheduleReconnect() {
    if (this.reconnectTimer) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, 1500);
  }

  sendEvent(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }
}

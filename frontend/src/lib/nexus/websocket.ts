// ============================================================================
// NEXUS WebSocket Client
// ============================================================================

import type { WSEvent, WSEventType } from "./types";

type EventHandler = (event: WSEvent) => void;

const WS_PORT = "8081";
const RECONNECT_DELAY = 3000;
const MAX_RECONNECT_ATTEMPTS = 10;

class NexusWebSocket {
  private ws: WebSocket | null = null;
  private handlers: Map<WSEventType, Set<EventHandler>> = new Map();
  private reconnectAttempts = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private isConnected = false;
  private connectionListeners: Set<(connected: boolean) => void> = new Set();

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    const protocol = typeof window !== "undefined" && window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/?XTransformPort=${WS_PORT}`;

    try {
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.isConnected = true;
        this.reconnectAttempts = 0;
        this.notifyConnectionListeners(true);
      };

      this.ws.onclose = () => {
        this.isConnected = false;
        this.notifyConnectionListeners(false);
        this.attemptReconnect();
      };

      this.ws.onerror = () => {
        this.isConnected = false;
        this.notifyConnectionListeners(false);
      };

      this.ws.onmessage = (event) => {
        try {
          const wsEvent: WSEvent = JSON.parse(event.data);
          this.dispatch(wsEvent);
        } catch {
          // ignore malformed messages
        }
      };
    } catch {
      this.attemptReconnect();
    }
  }

  private attemptReconnect() {
    if (this.reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) return;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);

    this.reconnectTimer = setTimeout(() => {
      this.reconnectAttempts++;
      this.connect();
    }, RECONNECT_DELAY * (this.reconnectAttempts + 1));
  }

  private dispatch(event: WSEvent) {
    const typeHandlers = this.handlers.get(event.type);
    if (typeHandlers) {
      typeHandlers.forEach((handler) => handler(event));
    }
    // Also dispatch to wildcard handlers
    const wildcardHandlers = this.handlers.get("*" as WSEventType);
    if (wildcardHandlers) {
      wildcardHandlers.forEach((handler) => handler(event));
    }
  }

  private notifyConnectionListeners(connected: boolean) {
    this.connectionListeners.forEach((listener) => listener(connected));
  }

  on(eventType: WSEventType, handler: EventHandler) {
    if (!this.handlers.has(eventType)) {
      this.handlers.set(eventType, new Set());
    }
    this.handlers.get(eventType)!.add(handler);
    return () => this.off(eventType, handler);
  }

  off(eventType: WSEventType, handler: EventHandler) {
    this.handlers.get(eventType)?.delete(handler);
  }

  onConnectionChange(listener: (connected: boolean) => void) {
    this.connectionListeners.add(listener);
    return () => this.connectionListeners.delete(listener);
  }

  send(data: unknown) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }

  get connected() {
    return this.isConnected;
  }

  disconnect() {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    this.reconnectAttempts = MAX_RECONNECT_ATTEMPTS;
    this.ws?.close();
    this.ws = null;
  }
}

// Singleton
export const nexusWs = new NexusWebSocket();

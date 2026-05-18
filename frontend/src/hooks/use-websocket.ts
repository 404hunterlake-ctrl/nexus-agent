// ============================================================================
// useWebSocket — React hook for NEXUS WebSocket events
// ============================================================================

"use client";

import { useEffect, useState, useCallback } from "react";
import { nexusWs } from "@/lib/nexus/websocket";
import type { WSEvent, WSEventType } from "@/lib/nexus/types";

export function useWebSocket(eventType?: WSEventType) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WSEvent | null>(null);

  useEffect(() => {
    const unsubConn = nexusWs.onConnectionChange(setConnected);
    let unsubEvent: (() => void) | undefined;

    if (eventType) {
      unsubEvent = nexusWs.on(eventType, (event) => {
        setLastEvent(event);
      });
    }

    nexusWs.connect();

    return () => {
      unsubConn();
      unsubEvent?.();
    };
  }, [eventType]);

  const send = useCallback((data: unknown) => {
    nexusWs.send(data);
  }, []);

  return { connected, lastEvent, send };
}

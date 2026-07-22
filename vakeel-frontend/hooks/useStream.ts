"use client";

import * as React from "react";
import { io, type Socket } from "socket.io-client";
import type { ContextGraph, QueryType, ResearchResult } from "@/lib/types";
import { MOCK_GRAPH, MOCK_RESULT } from "@/lib/mock-research";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "http://localhost:8000";
const CONNECT_TIMEOUT_MS = 1500;
const SIMULATED_TOKEN_INTERVAL_MS = 28;

export interface StreamHandlers {
  onToken: (chunk: string) => void;
  onComplete: (result: ResearchResult, graph: ContextGraph) => void;
}

type StopStream = () => void;

function simulateStream(handlers: StreamHandlers): StopStream {
  const words = MOCK_RESULT.answer.split(" ");
  let index = 0;
  let cancelled = false;

  const interval = setInterval(() => {
    if (cancelled) return;
    if (index >= words.length) {
      clearInterval(interval);
      handlers.onComplete(MOCK_RESULT, MOCK_GRAPH);
      return;
    }
    handlers.onToken((index === 0 ? "" : " ") + words[index]);
    index += 1;
  }, SIMULATED_TOKEN_INTERVAL_MS);

  return () => {
    cancelled = true;
    clearInterval(interval);
  };
}

// Streams a research answer over a socket.io connection. There is no research
// backend running yet, so a connection attempt that doesn't succeed within
// CONNECT_TIMEOUT_MS falls back to a locally simulated token stream built
// from lib/mock-research — the UI and its data contracts stay real and
// testable; only the transport degrades until a backend exists.
export function useResearchStream() {
  const start = React.useCallback(
    (query: string, queryType: QueryType, handlers: StreamHandlers): StopStream => {
      let settled = false;
      let stop: StopStream = () => {};
      let socket: Socket | null = null;

      const fallbackTimer = setTimeout(() => {
        if (settled) return;
        settled = true;
        socket?.disconnect();
        stop = simulateStream(handlers);
      }, CONNECT_TIMEOUT_MS);

      try {
        socket = io(WS_URL, { timeout: CONNECT_TIMEOUT_MS, reconnection: false });

        socket.on("connect", () => {
          if (settled) return;
          clearTimeout(fallbackTimer);
          settled = true;
          socket?.emit("research:query", { query, queryType });
        });

        socket.on("research:token", (chunk: string) => {
          handlers.onToken(chunk);
        });

        socket.on(
          "research:complete",
          (payload: { result: ResearchResult; graph: ContextGraph }) => {
            handlers.onComplete(payload.result, payload.graph);
            socket?.disconnect();
          }
        );

        socket.on("connect_error", () => {
          if (settled) return;
          clearTimeout(fallbackTimer);
          settled = true;
          stop = simulateStream(handlers);
        });
      } catch {
        if (!settled) {
          clearTimeout(fallbackTimer);
          settled = true;
          stop = simulateStream(handlers);
        }
      }

      return () => {
        clearTimeout(fallbackTimer);
        socket?.disconnect();
        stop();
      };
    },
    []
  );

  return { start };
}

export type StreamConnectionStatus = "idle" | "connecting" | "connected" | "reconnecting" | "offline";

// Reports live connection health for a given query id, with socket.io's
// built-in auto-reconnect. There is no research backend running yet, so in
// practice this settles to "offline" — an honest reflection of reality, not
// a bug. useResearchStream's simulated fallback is what actually renders the
// answer while this stays offline; the two are intentionally independent so
// the UI can show real connection state without it gating the demo content.
export function useStream(queryId: string | null): { status: StreamConnectionStatus } {
  const [status, setStatus] = React.useState<StreamConnectionStatus>("idle");

  React.useEffect(() => {
    if (!queryId) {
      setStatus("idle");
      return;
    }

    setStatus("connecting");
    const socket = io(WS_URL, {
      reconnection: true,
      reconnectionAttempts: 5,
      reconnectionDelay: 1000,
      timeout: CONNECT_TIMEOUT_MS,
    });

    socket.on("connect", () => setStatus("connected"));
    socket.on("disconnect", () => setStatus("reconnecting"));
    socket.on("reconnect_attempt", () => setStatus("reconnecting"));
    socket.on("reconnect_failed", () => setStatus("offline"));
    socket.on("connect_error", () => setStatus("offline"));

    return () => {
      socket.disconnect();
    };
  }, [queryId]);

  return { status };
}

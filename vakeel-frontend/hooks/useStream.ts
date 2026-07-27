"use client";

import * as React from "react";
import { api } from "@/lib/api";
import type {
  ContextGraph,
  GraphEdge,
  GraphNode,
  QueryType,
  ReasoningStep,
  ResearchResult,
} from "@/lib/types";

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL ?? "http://localhost:8000";
// The backend mounts the research socket under the versioned API prefix (see
// API_V1_PREFIX in vakeel-backend/app/main.py) — not at the WS host root.
const WS_PATH = "/api/v1/ws/research";

// http(s):// -> ws(s)://
function toSocketUrl(httpUrl: string): string {
  return httpUrl.replace(/^http/, "ws").replace(/\/$/, "");
}

// The query-type filter is a UI-only label; the backend classifies the real
// query_type itself and only takes this as a hint (see
// vakeel-backend/app/agents/planner.py), so an unmapped/"All" value is fine
// to send as null.
const VISA_CATEGORY_HINT: Partial<Record<QueryType, string>> = {
  "H-1B": "h1b",
  Asylum: "asylum",
  "Family-Based": "family",
  Removal: "removal",
  PERM: "perm",
};

export interface StreamHandlers {
  onToken: (chunk: string) => void;
  onComplete: (result: ResearchResult, graph: ContextGraph) => void;
  onError?: (message: string) => void;
  onStatus?: (message: string) => void;
  onClearStream?: () => void;
}

type StopStream = () => void;

// The WebSocket "complete" event carries the backend's ResearchResponse
// (see vakeel-backend/app/models/response.py), which differs slightly from
// the frontend's ResearchResult: reasoning steps use `step` not
// `step_number`, freshness info is a `freshness_warnings` list rather than a
// single `freshness_warning` string, and citations omit a few fields the UI
// expects. Normalize here so every component downstream can keep assuming
// the ResearchResult shape.
function normalizeResult(raw: any): ResearchResult {
  const reasoning_chain: ReasoningStep[] = Array.isArray(raw?.reasoning_chain)
    ? raw.reasoning_chain.map((s: any) => ({
        step_number: s.step_number ?? s.step,
        action: s.action,
        finding: s.finding,
        confidence: s.confidence,
      }))
    : [];

  const citations = Array.isArray(raw?.citations)
    ? raw.citations.map((c: any) => ({
        case_name: c.case_name,
        citation_string: c.citation_string,
        court: c.court ?? "",
        date: c.date ?? "",
        url: c.url ?? "",
        is_valid: c.is_valid ?? true,
        superseded_by: c.superseded_by ?? null,
      }))
    : [];

  const freshness_warning =
    Array.isArray(raw?.freshness_warnings) && raw.freshness_warnings.length > 0
      ? raw.freshness_warnings.join(" ")
      : raw?.freshness_warning ?? null;

  return {
    answer: raw?.answer ?? "",
    citations,
    confidence: raw?.confidence ?? 0,
    circuit_split: raw?.circuit_split ?? null,
    reasoning_chain,
    disclaimer: raw?.disclaimer ?? "",
    freshness_warning,
  };
}

// GET /research/{id}/graph (see ContextGraphResponse in response.py) returns
// nodes/edges with a flatter shape than the frontend's GraphNode/GraphEdge —
// e.g. `properties` + `relevance_score` + `timestamp` instead of a nested
// `metadata` object. Normalize so the graph panel doesn't need to know about
// the wire format.
function normalizeGraph(raw: any, queryId: string): ContextGraph {
  const nodes: GraphNode[] = Array.isArray(raw?.nodes)
    ? raw.nodes.map((n: any) => ({
        id: n.id,
        type: n.type,
        label: n.label,
        metadata: {
          ...(n.properties ?? {}),
          timestamp: n.timestamp,
        },
      }))
    : [];

  const edges: GraphEdge[] = Array.isArray(raw?.edges)
    ? raw.edges.map((e: any) => ({
        source: e.source,
        target: e.target,
        type: e.type,
        weight: e.weight,
      }))
    : [];

  return { nodes, edges, query_id: queryId };
}

// Streams a research answer over the backend's WebSocket at
// /api/v1/ws/research/{session_id} (vakeel-backend/app/api/websocket.py).
// That endpoint speaks a plain JSON message protocol over a raw WebSocket —
// it is NOT a socket.io server, so a socket.io client can never connect to
// it. This talks the browser's native WebSocket API instead, matching what
// the backend actually implements.
export function useResearchStream() {
  const start = React.useCallback(
    (
      query: string,
      queryType: QueryType,
      accessToken: string | undefined,
      handlers: StreamHandlers
    ): StopStream => {
      if (!accessToken) {
        handlers.onError?.("You must be signed in to run research queries.");
        return () => {};
      }

      const sessionId =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `sess_${Date.now()}_${Math.random().toString(16).slice(2)}`;

      const wsUrl = `${toSocketUrl(WS_BASE_URL)}${WS_PATH}/${sessionId}?token=${encodeURIComponent(
        accessToken
      )}`;

      let settled = false;
      const socket = new WebSocket(wsUrl);

      socket.addEventListener("open", () => {
        socket.send(
          JSON.stringify({
            query,
            visa_category: VISA_CATEGORY_HINT[queryType] ?? null,
          })
        );
      });

      socket.addEventListener("message", async (event) => {
        let message: any;
        try {
          message = JSON.parse(event.data);
        } catch {
          return;
        }

        switch (message.type) {
          case "stream":
            handlers.onToken(message.token ?? message.content ?? "");
            break;

          case "clear_stream":
            handlers.onClearStream?.();
            break;

          case "status":
            handlers.onStatus?.(message.message ?? "");
            break;

          case "tool_call":
            handlers.onStatus?.(`Searching: ${message.tool ?? "tool"}`);
            break;

          case "reasoning":
            handlers.onStatus?.(message.text ?? "");
            break;

          case "complete": {
            settled = true;
            const result = normalizeResult(message.result ?? {});
            const queryId: string = message.result?.id ?? sessionId;

            // Best-effort: the context graph is a nice-to-have side panel,
            // not the answer itself, so a failure here shouldn't block
            // showing the result the user actually asked for.
            let graph: ContextGraph = { nodes: [], edges: [], query_id: queryId };
            try {
              const rawGraph = await api.research.getGraph(queryId);
              graph = normalizeGraph(rawGraph, queryId);
            } catch {
              // no-op — empty graph is a fine fallback
            }

            handlers.onComplete(result, graph);
            socket.close();
            break;
          }

          case "error":
            settled = true;
            handlers.onError?.(message.message ?? "Research agent failed");
            socket.close();
            break;

          default:
            break;
        }
      });

      socket.addEventListener("close", (event) => {
        if (!settled && event.code !== 1000) {
          handlers.onError?.("Lost connection to the research service.");
        }
      });

      socket.addEventListener("error", () => {
        if (!settled) {
          handlers.onError?.("Couldn't connect to the research service.");
        }
      });

      return () => {
        settled = true;
        if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
          socket.close(1000);
        }
      };
    },
    []
  );

  return { start };
}
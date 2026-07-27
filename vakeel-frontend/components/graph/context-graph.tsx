"use client";

import * as React from "react";
import { Disclosure } from "@/components/shared/disclosure";
import { NODE_COLOR_BY_TYPE, useContextGraph } from "@/hooks/useContextGraph";
import type { ContextGraph as ContextGraphData, GraphNodeType } from "@/lib/types";

export interface ContextGraphProps {
  graph: ContextGraphData;
}

const LEGEND_LABEL: Record<GraphNodeType, string> = {
  EntityNode: "Entity",
  ChunkNode: "Chunk",
  ReasoningNode: "Reasoning",
  ToolCallNode: "Tool call",
};

function GraphCanvas({ graph }: { graph: ContextGraphData }) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const { svgRef, hoveredNode, tooltipPos } = useContextGraph(graph, containerRef);

  return (
    <div ref={containerRef} className="relative">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        {(Object.keys(LEGEND_LABEL) as GraphNodeType[]).map((type) => (
          <span key={type} className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: NODE_COLOR_BY_TYPE[type] }}
            />
            {LEGEND_LABEL[type]}
          </span>
        ))}
      </div>

      <svg ref={svgRef} className="h-[420px] w-full rounded-md border border-border bg-background" />

      {hoveredNode && (
        <div
          className="pointer-events-none fixed z-50 max-w-xs rounded-md border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg"
          style={{ left: tooltipPos.x + 12, top: tooltipPos.y + 12 }}
        >
          <p className="font-semibold">{hoveredNode.label}</p>
          <p className="mt-0.5 capitalize text-muted-foreground">{hoveredNode.type.replace("_", " ")}</p>
          {hoveredNode.metadata.description && (
            <p className="mt-1 text-muted-foreground">{hoveredNode.metadata.description}</p>
          )}
        </div>
      )}

      <p className="mt-3 text-xs text-muted-foreground">
        This graph shows how Vakeel.ai reasoned about your query. Drag nodes to
        rearrange, scroll to zoom, and click a node to highlight its connections.
      </p>
    </div>
  );
}

export function ContextGraph({ graph }: ContextGraphProps) {
  if (graph.nodes.length === 0) return null;

  return (
    <Disclosure label="View Context Graph">
      <GraphCanvas graph={graph} />
    </Disclosure>
  );
}

"use client";

import * as React from "react";
import * as d3 from "d3";
import type { ContextGraph, GraphEdgeType, GraphNode, GraphNodeType } from "@/lib/types";

export interface SimNode extends GraphNode, d3.SimulationNodeDatum {}

export interface SimLink extends d3.SimulationLinkDatum<SimNode> {
  type: GraphEdgeType;
  weight: number;
}

export const NODE_COLOR_BY_TYPE: Record<GraphNodeType, string> = {
  EntityNode: "hsl(var(--primary))",
  ChunkNode: "hsl(var(--secondary))",
  ReasoningNode: "hsl(var(--success))",
  ToolCallNode: "hsl(var(--warning))",
};


function linkNodeId(end: string | number | SimNode): string {
  return typeof end === "object" ? end.id : String(end);
}

export function useContextGraph(
  graph: ContextGraph | null,
  containerRef: React.RefObject<HTMLDivElement>
) {
  const svgRef = React.useRef<SVGSVGElement | null>(null);
  const [hoveredNode, setHoveredNode] = React.useState<GraphNode | null>(null);
  const [tooltipPos, setTooltipPos] = React.useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [selectedNodeId, setSelectedNodeId] = React.useState<string | null>(null);

  React.useEffect(() => {
    const svgEl = svgRef.current;
    const container = containerRef.current;
    if (!graph || !svgEl || !container) return;

    const width = container.clientWidth || 640;
    const height = 420;

    const nodes: SimNode[] = graph.nodes.map((n) => ({ ...n }));
    const nodeIds = new Set(nodes.map((n) => n.id));
    const links: SimLink[] = graph.edges
      .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))
      .map((e) => ({
        source: e.source,
        target: e.target,
        type: e.type,
        weight: e.weight,
      }));

    const svg = d3.select<SVGSVGElement, unknown>(svgEl);
    svg.selectAll("*").remove();
    svg.attr("viewBox", `0 0 ${width} ${height}`);

    const root = svg.append("g");

    const zoomBehavior = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.4, 2.5])
      .on("zoom", (event: d3.D3ZoomEvent<SVGSVGElement, unknown>) => {
        root.attr("transform", event.transform.toString());
      });
    svg.call(zoomBehavior);

    const simulation = d3
      .forceSimulation<SimNode>(nodes)
      .force(
        "link",
        d3
          .forceLink<SimNode, SimLink>(links)
          .id((d) => d.id)
          .distance(95)
      )
      .force("charge", d3.forceManyBody().strength(-240))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collide", d3.forceCollide(30));

    const edgeSelection = root
      .append("g")
      .selectAll<SVGLineElement, SimLink>("line")
      .data(links)
      .join("line")
      .attr("class", "graph-edge")
      .attr("stroke", "hsl(var(--border))")
      .attr("stroke-width", (d) => 1 + d.weight);

    const edgeLabelSelection = root
      .append("g")
      .selectAll<SVGTextElement, SimLink>("text")
      .data(links)
      .join("text")
      .attr("class", "edge-label")
      .attr("font-size", 8)
      .attr("fill", "hsl(var(--muted-foreground))")
      .attr("text-anchor", "middle")
      .text((d) => d.type.replace(/_/g, " "));

    const nodeSelection = root
      .append("g")
      .selectAll<SVGCircleElement, SimNode>("circle")
      .data(nodes)
      .join("circle")
      .attr("class", "graph-node")
      .attr("r", 10)
      .attr("fill", (d) => NODE_COLOR_BY_TYPE[d.type])
      .attr("stroke", "hsl(var(--background))")
      .attr("stroke-width", 2)
      .style("cursor", "pointer");

    const nodeLabelSelection = root
      .append("g")
      .selectAll<SVGTextElement, SimNode>("text")
      .data(nodes)
      .join("text")
      .attr("class", "node-label")
      .attr("font-size", 9)
      .attr("dy", 22)
      .attr("text-anchor", "middle")
      .attr("fill", "hsl(var(--foreground))")
      .text((d) => {
        const label = d.label ?? "";
        return label.length > 28 ? label.slice(0, 26) + "…" : label;
      });

    nodeSelection
      .on("mouseenter", (_event: PointerEvent, d: SimNode) => setHoveredNode(d))
      .on("mousemove", (event: PointerEvent) => setTooltipPos({ x: event.clientX, y: event.clientY }))
      .on("mouseleave", () => setHoveredNode(null))
      .on("click", (_event: PointerEvent, d: SimNode) => {
        setSelectedNodeId((prev) => (prev === d.id ? null : d.id));
      });

    const drag = d3
      .drag<SVGCircleElement, SimNode>()
      .on("start", (event: d3.D3DragEvent<SVGCircleElement, SimNode, SimNode>, d: SimNode) => {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
      })
      .on("drag", (event: d3.D3DragEvent<SVGCircleElement, SimNode, SimNode>, d: SimNode) => {
        d.fx = event.x;
        d.fy = event.y;
      })
      .on("end", (event: d3.D3DragEvent<SVGCircleElement, SimNode, SimNode>, d: SimNode) => {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
      });
    nodeSelection.call(drag);

    simulation.on("tick", () => {
      edgeSelection
        .attr("x1", (d) => (d.source as SimNode).x ?? 0)
        .attr("y1", (d) => (d.source as SimNode).y ?? 0)
        .attr("x2", (d) => (d.target as SimNode).x ?? 0)
        .attr("y2", (d) => (d.target as SimNode).y ?? 0);

      edgeLabelSelection
        .attr("x", (d) => (((d.source as SimNode).x ?? 0) + ((d.target as SimNode).x ?? 0)) / 2)
        .attr("y", (d) => (((d.source as SimNode).y ?? 0) + ((d.target as SimNode).y ?? 0)) / 2);

      nodeSelection.attr("cx", (d) => d.x ?? 0).attr("cy", (d) => d.y ?? 0);
      nodeLabelSelection.attr("x", (d) => d.x ?? 0).attr("y", (d) => d.y ?? 0);
    });

    return () => {
      simulation.stop();
    };
  }, [graph, containerRef]);

  React.useEffect(() => {
    const svgEl = svgRef.current;
    if (!svgEl || !graph) return;
    const svg = d3.select<SVGSVGElement, unknown>(svgEl);

    if (!selectedNodeId) {
      svg.selectAll(".graph-node").style("opacity", 1);
      svg.selectAll(".node-label").style("opacity", 1);
      svg.selectAll(".graph-edge").style("opacity", 1);
      svg.selectAll(".edge-label").style("opacity", 1);
      return;
    }

    const connected = new Set<string>([selectedNodeId]);
    graph.edges.forEach((edge) => {
      if (edge.source === selectedNodeId) connected.add(edge.target);
      if (edge.target === selectedNodeId) connected.add(edge.source);
    });

    svg
      .selectAll<SVGCircleElement, SimNode>(".graph-node")
      .style("opacity", (d) => (connected.has(d.id) ? 1 : 0.15));
    svg
      .selectAll<SVGTextElement, SimNode>(".node-label")
      .style("opacity", (d) => (connected.has(d.id) ? 1 : 0.15));
    svg
      .selectAll<SVGLineElement, SimLink>(".graph-edge")
      .style("opacity", (d) =>
        linkNodeId(d.source) === selectedNodeId || linkNodeId(d.target) === selectedNodeId ? 1 : 0.1
      );
    svg
      .selectAll<SVGTextElement, SimLink>(".edge-label")
      .style("opacity", (d) =>
        linkNodeId(d.source) === selectedNodeId || linkNodeId(d.target) === selectedNodeId ? 1 : 0.1
      );
  }, [selectedNodeId, graph]);

  return { svgRef, hoveredNode, tooltipPos, selectedNodeId, setSelectedNodeId };
}

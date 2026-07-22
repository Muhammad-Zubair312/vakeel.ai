"use client";

import { motion, useReducedMotion } from "framer-motion";

const NODES = [
  { id: "bia", x: 40, y: 100, label: "BIA", color: "hsl(var(--secondary))" },
  { id: "c9", x: 140, y: 40, label: "9th Cir.", color: "hsl(var(--primary))" },
  { id: "c5", x: 140, y: 160, label: "5th Cir.", color: "hsl(var(--primary))" },
  { id: "uscis", x: 240, y: 100, label: "USCIS", color: "hsl(var(--success))" },
];

const EDGES = [
  { from: "bia", to: "c9" },
  { from: "bia", to: "c5" },
  { from: "c9", to: "uscis" },
  { from: "c5", to: "uscis" },
];

function nodeById(id: string) {
  return NODES.find((n) => n.id === id)!;
}

export function MiniGraph() {
  const prefersReducedMotion = useReducedMotion();

  return (
    <svg
      viewBox="0 0 280 200"
      className="h-full w-full"
      role="img"
      aria-label="Diagram tracing a BIA holding through circuit courts to USCIS policy"
    >
      {EDGES.map((edge, i) => {
        const from = nodeById(edge.from);
        const to = nodeById(edge.to);
        return (
          <motion.line
            key={`${edge.from}-${edge.to}`}
            x1={from.x}
            y1={from.y}
            x2={to.x}
            y2={to.y}
            stroke="hsl(var(--border))"
            strokeWidth={1.5}
            initial={prefersReducedMotion ? undefined : { pathLength: 0, opacity: 0 }}
            whileInView={
              prefersReducedMotion ? undefined : { pathLength: 1, opacity: 1 }
            }
            viewport={{ once: true }}
            transition={{ duration: 0.6, delay: 0.15 * i, ease: "easeOut" }}
          />
        );
      })}

      {NODES.map((node, i) => (
        <g key={node.id}>
          <motion.circle
            cx={node.x}
            cy={node.y}
            r={7}
            fill={node.color}
            initial={prefersReducedMotion ? undefined : { scale: 0, opacity: 0 }}
            whileInView={
              prefersReducedMotion ? undefined : { scale: 1, opacity: 1 }
            }
            viewport={{ once: true }}
            transition={{ duration: 0.4, delay: 0.15 * i + 0.2 }}
          />
          {!prefersReducedMotion && (
            <motion.circle
              cx={node.x}
              cy={node.y}
              r={7}
              fill="none"
              stroke={node.color}
              strokeWidth={1.5}
              initial={{ scale: 1, opacity: 0.6 }}
              animate={{ scale: 2.2, opacity: 0 }}
              transition={{
                duration: 1.8,
                delay: 0.15 * i + 0.6,
                repeat: Infinity,
                repeatDelay: 1.2,
              }}
            />
          )}
          <text
            x={node.x}
            y={node.y + 22}
            textAnchor="middle"
            className="fill-muted-foreground font-mono-citation"
            fontSize={9}
          >
            {node.label}
          </text>
        </g>
      ))}
    </svg>
  );
}

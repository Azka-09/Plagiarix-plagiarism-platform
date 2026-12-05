/** Series colours validated for colour-blind separation and 3:1 contrast on white. */
export const SERIES = {
  semantic: "#047857",
  crossLingual: "#B8892F",
  code: "#3B6FB6",
} as const;

export const STATUS_COLORS = { completed: "#047857", failed: "#BE123C" } as const;

export const AXIS = { stroke: "#94A3B8", fontSize: 12, tickLine: false, axisLine: false } as const;
export const GRID = { stroke: "#E2E8F0", strokeDasharray: "3 3", vertical: false } as const;
export const TOOLTIP = {
  contentStyle: { borderRadius: 12, border: "1px solid #E2E8F0", fontSize: 12, color: "#172B4D" },
  cursor: { fill: "rgba(16, 42, 67, 0.04)" },
} as const;

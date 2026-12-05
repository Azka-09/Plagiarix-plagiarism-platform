export interface Highlight {
  start: number;
  end: number;
  kind: string;
  key: string | number;
}

export interface Segment {
  text: string;
  highlight?: Highlight;
}

/** Split ``text`` into plain and highlighted segments. Overlapping highlights keep the earliest. */
export function segmentText(text: string, highlights: Highlight[]): Segment[] {
  const sorted = [...highlights]
    .filter((h) => h.end > h.start && h.start >= 0 && h.start < text.length)
    .sort((a, b) => a.start - b.start);
  const segments: Segment[] = [];
  let cursor = 0;
  for (const h of sorted) {
    if (h.start < cursor) continue;
    if (h.start > cursor) segments.push({ text: text.slice(cursor, h.start) });
    const end = Math.min(h.end, text.length);
    segments.push({ text: text.slice(h.start, end), highlight: h });
    cursor = end;
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor) });
  return segments;
}

/** Set of 1-based line numbers covered by inclusive [start, end] ranges. */
export function linesInRanges(ranges: [number, number][]): Set<number> {
  const lines = new Set<number>();
  for (const [start, end] of ranges) for (let l = start; l <= end; l++) lines.add(l);
  return lines;
}

import { useEffect, useState } from "react";
import { compareApi } from "../services/endpoints";
import type { CompareCandidate } from "../types/api";
import { languageName } from "../utils/format";
import { Field, Select } from "./ui";

interface Props {
  kind: "document" | "code";
  left: number | null;
  right: number | null;
  onChange: (left: number | null, right: number | null) => void;
}

export function ComparePicker({ kind, left, right, onChange }: Props) {
  const [items, setItems] = useState<CompareCandidate[]>([]);
  useEffect(() => {
    compareApi.candidates(kind).then(setItems).catch(() => setItems([]));
  }, [kind]);

  const option = (c: CompareCandidate) => (
    <option key={c.id} value={c.id}>
      {c.label} {c.language ? `(${kind === "document" ? languageName(c.language) : c.language})` : ""}
    </option>
  );
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Field label="Left file" htmlFor="left">
        <Select id="left" value={left ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null, right)}>
          <option value="">Select a file…</option>
          {items.map(option)}
        </Select>
      </Field>
      <Field label="Right file" htmlFor="right">
        <Select id="right" value={right ?? ""} onChange={(e) => onChange(left, e.target.value ? Number(e.target.value) : null)}>
          <option value="">Select a file…</option>
          {items.map(option)}
        </Select>
      </Field>
    </div>
  );
}

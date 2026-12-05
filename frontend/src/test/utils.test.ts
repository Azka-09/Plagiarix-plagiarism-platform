import { describe, expect, it } from "vitest";
import { validateFiles } from "../utils/files";
import { formatScore, severity, textDirection } from "../utils/format";
import { linesInRanges, segmentText } from "../utils/highlight";

describe("segmentText", () => {
  it("splits text around highlights and skips overlaps", () => {
    const segs = segmentText("abcdefghij", [
      { start: 2, end: 5, kind: "exact", key: 1 },
      { start: 4, end: 6, kind: "paraphrase", key: 2 },
      { start: 7, end: 9, kind: "cross_lingual", key: 3 },
    ]);
    expect(segs.map((s) => s.text)).toEqual(["ab", "cde", "fg", "hi", "j"]);
    expect(segs[1].highlight?.key).toBe(1);
    expect(segs[3].highlight?.kind).toBe("cross_lingual");
  });

  it("ignores out-of-range highlights", () => {
    expect(segmentText("abc", [{ start: 10, end: 12, kind: "exact", key: 1 }])).toEqual([{ text: "abc" }]);
  });
});

describe("formatting helpers", () => {
  it("formats scores and severities", () => {
    expect(formatScore(null)).toBe("n/a");
    expect(formatScore(12.345)).toBe("12.3%");
    expect(severity(80)).toBe("high");
    expect(severity(30)).toBe("moderate");
    expect(severity(5)).toBe("low");
    expect(severity(undefined)).toBe("none");
  });

  it("uses right-to-left for Arabic-script languages", () => {
    expect(textDirection("ur")).toBe("rtl");
    expect(textDirection("ps")).toBe("rtl");
    expect(textDirection("pa")).toBe("ltr");
  });

  it("expands line ranges", () => {
    expect([...linesInRanges([[2, 4], [7, 7]])]).toEqual([2, 3, 4, 7]);
  });
});

describe("validateFiles", () => {
  const file = (name: string, size = 10) => new File(["x".repeat(size)], name);

  it("rejects unsupported, empty, oversized and duplicate files", () => {
    const existing = [file("a.txt")];
    const { accepted, problems } = validateFiles(
      [file("b.exe"), file("empty.txt", 0), file("big.pdf", 2 * 1024 * 1024), file("a.txt"), file("ok.docx")],
      existing,
      [".txt", ".pdf", ".docx"],
      10,
      1,
    );
    expect(accepted.map((f) => f.name)).toEqual(["ok.docx"]);
    expect(problems).toHaveLength(4);
  });

  it("enforces the file count limit", () => {
    const { accepted, problems } = validateFiles([file("a.txt"), file("b.txt"), file("c.txt")], [], [".txt"], 2, 1);
    expect(accepted).toHaveLength(2);
    expect(problems[0]).toMatch(/At most 2/);
  });
});

// client/src/chronicle/layout.test.ts
import { describe, expect, test } from "bun:test";
import type { Passage } from "./passages";
import { layoutChronicle } from "./layout";

// fake measurer: wraps every 10 chars
const measure = (text: string): string[] => {
  const out: string[] = [];
  for (let i = 0; i < text.length; i += 10) out.push(text.slice(i, i + 10));
  return out.length ? out : [""];
};

const opts = { width: 640, marginWidth: 140, font: "13px monospace", lineHeight: 20, measure };

const p = (seq: number, body: string, kind: Passage["kind"] = "prose", margin = ""): Passage =>
  ({ kind, body, author: "director", seq, margin });

describe("layoutChronicle", () => {
  test("is a pure deterministic function of passages+opts", () => {
    const ps = [p(1, "abcdefghijklmnop"), p(2, "short", "speech", "the adventurer")];
    const a = layoutChronicle(ps, opts);
    const b = layoutChronicle(ps, opts);
    expect(a).toEqual(b);
  });

  test("wraps body lines and stacks passages with a blank line between", () => {
    const l = layoutChronicle([p(1, "abcdefghijklmnop"), p(2, "xyz")], opts);
    expect(l.lines.map((x) => x.text)).toEqual(["abcdefghij", "klmnop", "xyz"]);
    expect(l.lines[2].y).toBe(l.lines[1].y + 2 * opts.lineHeight);
    expect(l.height).toBe(l.lines[2].y + opts.lineHeight);
  });

  test("empty passages → empty layout", () => {
    const l = layoutChronicle([], opts);
    expect(l.lines).toEqual([]);
    expect(l.height).toBe(0);
  });

  test("margins hang at the passage's first line", () => {
    const l = layoutChronicle([p(1, "abcdefghijklmnop", "prose", "before you")], opts);
    expect(l.margins).toEqual([{ text: "before you", y: l.lines[0].y, passageSeq: 1 }]);
  });

  test("figures are pre-formatted, not wrapped", () => {
    const fig = p(1, "┌───┐\n│ @ │\n└───┘", "figure", "fig. 1");
    const l = layoutChronicle([fig], opts);
    expect(l.lines.map((x) => x.text)).toEqual(["┌───┐", "│ @ │", "└───┘"]);
  });

  test("lines carry provenance for hit-testing", () => {
    const l = layoutChronicle([p(7, "abc", "ghost")], opts);
    expect(l.lines[0]).toMatchObject({ passageSeq: 7, kind: "ghost" });
  });
});

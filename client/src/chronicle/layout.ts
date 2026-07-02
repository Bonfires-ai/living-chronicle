// client/src/chronicle/layout.ts
/** Pure manuscript layout: passages → positioned lines (spec §5, D1).
 * Rendering is a separate concern (render.ts). The default measurer uses
 * Pretext; tests inject a fake to stay canvas-free. */
import { prepareWithSegments, layoutNextLine, type LayoutCursor } from "@chenglou/pretext";
import type { Passage } from "./passages";

export interface LaidLine {
  text: string; x: number; y: number;
  passageSeq: number; kind: Passage["kind"]; author: string;
}
export interface LaidMargin { text: string; y: number; passageSeq: number; }
export interface ChronicleLayout {
  lines: LaidLine[]; margins: LaidMargin[]; height: number; lineHeight: number;
}
export interface LayoutOpts {
  width: number; marginWidth: number; font: string; lineHeight: number;
  measure?: (text: string, font: string, maxWidth: number) => string[];
}

function pretextMeasure(text: string, font: string, maxWidth: number): string[] {
  const prepared = prepareWithSegments(text, font);
  const lines: string[] = [];
  let cursor: LayoutCursor = { segmentIndex: 0, graphemeIndex: 0 };
  while (true) {
    const line = layoutNextLine(prepared, cursor, maxWidth);
    if (!line) break;
    lines.push(line.text);
    cursor = line.end;
  }
  return lines.length ? lines : [""];
}

export function layoutChronicle(passages: Passage[], opts: LayoutOpts): ChronicleLayout {
  const measure = opts.measure ?? pretextMeasure;
  const bodyX = opts.marginWidth + 16;
  const bodyWidth = opts.width - bodyX;
  const lines: LaidLine[] = [];
  const margins: LaidMargin[] = [];
  let y = 0;

  for (const p of passages) {
    const textLines =
      p.kind === "figure" ? p.body.split("\n") : measure(p.body, opts.font, bodyWidth);
    if (p.margin) margins.push({ text: p.margin, y, passageSeq: p.seq });
    for (const t of textLines) {
      lines.push({ text: t, x: bodyX, y, passageSeq: p.seq, kind: p.kind, author: p.author });
      y += opts.lineHeight;
    }
    y += opts.lineHeight; // blank line between passages
  }
  const height = passages.length ? y - opts.lineHeight : 0;
  return { lines, margins, height, lineHeight: opts.lineHeight };
}

// client/src/chronicle/render.ts
/** Canvas draw of a ChronicleLayout. The lens (spec D3) is a margin density
 * flag: attribution margins always show; receipt margins (contain "·") only
 * with the lens on. */
import type { Passage, LexiconWord } from "./passages";
import type { ChronicleLayout } from "./layout";

export const PALETTE = {
  bg: "#0a0a0f",
  prose: "#c8c8d4",
  speech: "#d4a574",
  receipt: "#c8c8d4",
  ghost: "#8a7070",
  seal: "#55556a",
  forge_prompt: "#d4a574",
  figure: "#50c8c8",
  margin: "#6d5a9e",
  machinery: "#9a7fd6",
  gradeColors: ["#3d3a52", "#6a5f8a", "#b0a0d8", "#efe8ff"],
} as const;

export function styleFor(
  kind: Passage["kind"], _lens: boolean,
): { color: string; alpha: number } {
  const color =
    kind === "speech" ? PALETTE.speech
    : kind === "ghost" ? PALETTE.ghost
    : kind === "seal" ? PALETTE.seal
    : kind === "forge_prompt" ? PALETTE.forge_prompt
    : kind === "figure" ? PALETTE.figure
    : PALETTE.prose;
  return { color, alpha: kind === "ghost" ? 0.55 : 1 };
}

export function marginVisible(marginText: string, lens: boolean): boolean {
  if (lens) return true;
  return !marginText.includes("·");
}

/** Truncate `text` (appending "…") so it measures <= maxWidth. Returns `text`
 * unchanged if it already fits. Guards the 140px margin gutter (spec P1) from
 * overflowing into the body column. */
export function fitMargin(
  text: string, maxWidth: number, measure: (s: string) => number,
): string {
  if (measure(text) <= maxWidth) return text;
  if (measure("…") > maxWidth) return "…";
  let lo = 0;
  let hi = text.length;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (measure(text.slice(0, mid) + "…") <= maxWidth) lo = mid;
    else hi = mid - 1;
  }
  return text.slice(0, lo) + "…";
}

export function drawChronicle(
  ctx: CanvasRenderingContext2D,
  layout: ChronicleLayout,
  opts: { font: string; scrollY: number; lens: boolean; height: number; marginWidth: number },
): void {
  ctx.fillStyle = PALETTE.bg;
  ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  ctx.font = opts.font;
  ctx.textBaseline = "top";
  const top = opts.scrollY - layout.lineHeight;
  const bottom = opts.scrollY + opts.height;
  for (const line of layout.lines) {
    if (line.y < top || line.y > bottom) continue;
    const { color, alpha } = styleFor(line.kind, opts.lens);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.fillText(line.text, line.x, line.y - opts.scrollY);
  }
  ctx.globalAlpha = 1;
  ctx.fillStyle = PALETTE.margin;
  for (const m of layout.margins) {
    if (m.y < top || m.y > bottom) continue;
    if (!marginVisible(m.text, opts.lens)) continue;
    const text = fitMargin(m.text, opts.marginWidth - 12, (s) => ctx.measureText(s).width);
    ctx.fillText(text, 8, m.y - opts.scrollY);
  }
}

export function drawLexicon(
  ctx: CanvasRenderingContext2D,
  words: LexiconWord[],
  opts: { font: string; y: number; width: number },
): void {
  ctx.font = opts.font;
  ctx.textBaseline = "top";
  let x = 8;
  ctx.fillStyle = PALETTE.seal;
  const label = "your words · ";
  ctx.fillText(label, x, opts.y);
  x += ctx.measureText(label).width;
  for (const w of words) {
    ctx.fillStyle = PALETTE.gradeColors[w.grade];
    const chunk = w.isNew ? `${w.word} ← forged  ` : `${w.word}  `;
    ctx.fillText(chunk, x, opts.y);
    x += ctx.measureText(chunk).width;
    if (x > opts.width - 40) break;
  }
}

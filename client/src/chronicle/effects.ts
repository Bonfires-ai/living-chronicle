/** Pure per-glyph interpolators for the manuscript vignettes (spec §5).
 * Deterministic: phase from glyph index (Date/random are forbidden here so
 * frames are replayable in tests). The shell drives t from rAF timestamps. */

export interface Glyph { char: string; x: number; y: number; alpha: number; }

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

export function dissolveFrame(glyphs: Glyph[], t: number, driftPx = 40): Glyph[] {
  if (t <= 0) return glyphs.map((g) => ({ ...g }));
  const e = easeInOutCubic(Math.min(1, t));
  return glyphs.map((g, i) => {
    const phase = 0.6 + 0.4 * Math.abs(Math.sin(i * 2.399)); // deterministic per-glyph
    const wobble = Math.sin(i * 1.7 + t * 6) * 2 * (1 - e);
    return {
      char: g.char,
      x: g.x + wobble,
      y: g.y - driftPx * e * phase,
      alpha: Math.max(0, 1 - e),
    };
  });
}

export function migrateFrame(
  glyphs: Glyph[], dest: { x: number; y: number }, t: number,
): Glyph[] {
  if (t <= 0) return glyphs.map((g) => ({ ...g }));
  const e = easeInOutCubic(Math.min(1, t));
  const baseX = glyphs.length ? glyphs[0].x : dest.x;
  return glyphs.map((g) => {
    const offset = g.x - baseX; // preserve intra-word spacing at the destination
    const tx = dest.x + offset;
    return {
      char: g.char,
      x: g.x + (tx - g.x) * e,
      y: g.y + (dest.y - g.y) * e,
      alpha: 1,
    };
  });
}

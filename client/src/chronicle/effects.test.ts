// client/src/chronicle/effects.test.ts
import { describe, expect, test } from "bun:test";
import { dissolveFrame, easeInOutCubic, migrateFrame, type Glyph } from "./effects";

const g = (x: number, y: number): Glyph => ({ char: "a", x, y, alpha: 1 });

describe("effects interpolators", () => {
  test("dissolve: t=0 identity, t=1 faded and risen", () => {
    const start = [g(10, 100), g(20, 100)];
    expect(dissolveFrame(start, 0)).toEqual(start);
    const end = dissolveFrame(start, 1, 40);
    expect(end[0].alpha).toBe(0);
    expect(end[1].alpha).toBe(0);
    expect(end[0].y).toBeLessThan(100 - 20); // rose at least half the drift
  });

  test("dissolve is deterministic (no randomness)", () => {
    const start = [g(10, 100), g(20, 100), g(30, 100)];
    expect(dissolveFrame(start, 0.5)).toEqual(dissolveFrame(start, 0.5));
    // glyphs get distinct phases so the scatter isn't uniform
    const mid = dissolveFrame(start, 0.5);
    expect(new Set(mid.map((x) => x.y)).size).toBeGreaterThan(1);
  });

  test("migrate: t=0 at source, t=1 packed at destination", () => {
    const start = [g(200, 400), g(210, 400)];
    const dest = { x: 8, y: 580 };
    expect(migrateFrame(start, dest, 0)).toEqual(start);
    const end = migrateFrame(start, dest, 1);
    expect(end[0]).toMatchObject({ x: 8, y: 580, alpha: 1 });
    expect(end[1].x).toBeGreaterThan(end[0].x); // preserves glyph order spacing
  });

  test("easing endpoints", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
  });
});

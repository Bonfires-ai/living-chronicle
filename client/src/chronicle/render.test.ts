// client/src/chronicle/render.test.ts
import { describe, expect, test } from "bun:test";
import { PALETTE, fitMargin, marginVisible, styleFor } from "./render";

describe("chronicle styles", () => {
  test("kind colors come from the mmori palette", () => {
    expect(styleFor("speech", false).color).toBe(PALETTE.speech);
    expect(styleFor("figure", false).color).toBe(PALETTE.figure);
    expect(styleFor("ghost", false).alpha).toBeLessThan(1);
  });

  test("lens gates receipt margins but not attribution", () => {
    expect(marginVisible("before you", false)).toBe(true);
    expect(marginVisible("look() · LOOK · Δ reveal", false)).toBe(false);
    expect(marginVisible("look() · LOOK · Δ reveal", true)).toBe(true);
  });
});

describe("fitMargin", () => {
  const measure = (s: string) => s.length * 10;

  test("fits within maxWidth unchanged", () => {
    expect(fitMargin("short", 100, measure)).toBe("short");
  });

  test("truncates overflow, ends with ellipsis, and measures <= maxWidth", () => {
    const long = "◈ word forged · taught by: the adventurer";
    const out = fitMargin(long, 100, measure);
    expect(out).not.toBe(long);
    expect(out.endsWith("…")).toBe(true);
    expect(measure(out)).toBeLessThanOrEqual(100);
  });
});

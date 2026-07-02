// client/src/chronicle/render.test.ts
import { describe, expect, test } from "bun:test";
import { PALETTE, marginVisible, styleFor } from "./render";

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

import { describe, expect, test } from "bun:test";
import { WritingEdge, type ComprehendResult } from "./writing-edge";

function harness(results: Record<string, ComprehendResult>) {
  const pending: { fn: () => void; ms: number }[] = [];
  const calls: string[] = [];
  const edge = new WritingEdge({
    comprehend: async (text) => {
      calls.push(text);
      if (!(text in results)) throw new Error("down");
      return results[text];
    },
    schedule: (fn, ms) => {
      const item = { fn, ms };
      pending.push(item);
      return () => {
        const i = pending.indexOf(item);
        if (i >= 0) pending.splice(i, 1);
      };
    },
  });
  const flush = async () => {
    while (pending.length) pending.shift()!.fn();
    await Promise.resolve(); await Promise.resolve(); // let promises settle
  };
  return { edge, flush, calls };
}

const LOOK: ComprehendResult = { matched: true, predicate: "look", bound_ranges: [{ start: 0, end: 4, role: "verb" }] };

describe("WritingEdge", () => {
  test("debounce collapses keystrokes to one comprehend", async () => {
    const { edge, flush, calls } = harness({ look: LOOK });
    edge.onInput("l"); edge.onInput("lo"); edge.onInput("loo"); edge.onInput("look");
    await flush();
    expect(calls).toEqual(["look"]);
    expect(edge.state().annotation).toEqual(LOOK);
  });

  test("stale responses are abandoned", async () => {
    const { edge, flush } = harness({ look: LOOK, "go on": { matched: false, predicate: "", bound_ranges: [] } });
    edge.onInput("look");
    edge.onInput("go on"); // newer text before the first comprehend ran
    await flush();
    expect(edge.state().text).toBe("go on");
    expect(edge.state().annotation?.matched).toBe(false);
  });

  test("comprehend failure clears annotation and never throws", async () => {
    const { edge, flush } = harness({});
    edge.onInput("anything");
    await flush();
    expect(edge.state().annotation).toBeNull();
  });

  test("forge mode two-question flow", () => {
    const { edge } = harness({});
    edge.setMode("forge_form");
    edge.onInput("press on");
    expect(edge.submit()).toEqual({ action: "forge_form", form: "press on" });
    expect(edge.state().mode).toBe("forge_deed");
    edge.onInput("move me on");
    expect(edge.submit()).toEqual({ action: "forge", form: "press on", deed: "move" });
    expect(edge.state().mode).toBe("write");
  });

  test("write submit returns act and clears", () => {
    const { edge } = harness({});
    edge.onInput("look");
    expect(edge.submit()).toEqual({ action: "act", text: "look" });
    expect(edge.state().text).toBe("");
    expect(edge.submit()).toEqual({ action: "none" });
  });
});

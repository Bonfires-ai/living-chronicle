import { describe, expect, test } from "bun:test";
import type { Passage } from "./passages";
import { initialState, reduce } from "./store";

const p = (seq: number, kind: Passage["kind"] = "prose", extra: Partial<Passage> = {}): Passage =>
  ({ kind, body: `b${seq}`, author: "director", seq, ...extra });

describe("chronicle reducer", () => {
  test("orders by seq and dedupes", () => {
    let s = initialState();
    s = reduce(s, { type: "passages", passages: [p(2), p(1)] });
    s = reduce(s, { type: "passages", passages: [p(2), p(3)] });
    expect(s.passages.map((x) => x.seq)).toEqual([1, 2, 3]);
  });

  test("replay-then-live overlap is idempotent (deterministic replay)", () => {
    const stream = [p(1), p(2, "ghost"), p(3, "speech")];
    let a = initialState();
    a = reduce(a, { type: "passages", passages: stream });
    let b = initialState();
    b = reduce(b, { type: "passages", passages: stream.slice(0, 2) });
    b = reduce(b, { type: "passages", passages: stream }); // full replay over partial
    expect(b).toEqual(a);
  });

  test("figure passages upsert by figure_id keeping max revision", () => {
    let s = initialState();
    const fig = (seq: number, revision: number): Passage =>
      p(seq, "figure", { figure: { figure_id: "fig-room", renderer: "room-map", revision } });
    s = reduce(s, { type: "passages", passages: [fig(1, 1), fig(2, 3), fig(3, 2)] });
    expect(s.figures.get("fig-room")!.revision).toBe(3);
  });

  test("seal + forge flags", () => {
    let s = initialState();
    s = reduce(s, { type: "passages", passages: [p(1, "forge_prompt")] });
    expect(s.forgePending).toBe(true);
    s = reduce(s, { type: "passages", passages: [p(2, "prose", { margin: "◈ word forged · taught by: the adventurer" })] });
    expect(s.forgePending).toBe(false);
    s = reduce(s, { type: "passages", passages: [p(3, "seal")] });
    expect(s.sealed).toBe(true);
  });

  test("lexicon add + bump caps at 3 and marks new", () => {
    let s = initialState();
    s = reduce(s, { type: "lexicon_add", word: "look" });
    s = reduce(s, { type: "lexicon_bump", word: "look" });
    s = reduce(s, { type: "lexicon_bump", word: "look" });
    s = reduce(s, { type: "lexicon_bump", word: "look" });
    s = reduce(s, { type: "lexicon_bump", word: "look" });
    expect(s.lexicon[0].grade).toBe(3);
    s = reduce(s, { type: "lexicon_add", word: "press on", taughtBy: "the adventurer" });
    expect(s.lexicon[1]).toMatchObject({ word: "press on", grade: 1, isNew: true });
  });

  test("lexicon add with isNew:false is not marked forged", () => {
    let s = initialState();
    s = reduce(s, { type: "lexicon_add", word: "look", isNew: false });
    expect(s.lexicon[0]).toMatchObject({ word: "look", isNew: false });
  });
});

import { describe, expect, test } from "bun:test";
import { wsToActions } from "./ws-to-passage";

const counter = () => { let n = 100; return () => ++n; };

describe("wsToActions", () => {
  test("npc response becomes speech passage", () => {
    const a = wsToActions(
      { type: "tool_event", tool: "mm_npc_response", npc: "wanderer", summary: "hello" },
      counter(),
    );
    expect(a).toHaveLength(1);
    expect(a[0]).toMatchObject({ type: "passages" });
    const p = (a[0] as { passages: { kind: string; author: string; body: string }[] }).passages[0];
    expect(p).toMatchObject({ kind: "speech", author: "wanderer", body: "hello" });
  });

  test("cxn_fired becomes receipt", () => {
    const a = wsToActions({ type: "cxn_fired", cxn: "LOOK", actor_id: "p1" }, counter());
    const p = (a[0] as { passages: { kind: string; body: string }[] }).passages[0];
    expect(p.kind).toBe("receipt");
    expect(p.body).toContain("LOOK");
  });

  test("room_draw revealed becomes room figure", () => {
    const a = wsToActions(
      { type: "room_draw", kind: "revealed", entity: { uuid: "u1", name: "an iron blade" } },
      counter(),
    );
    const p = (a[0] as { passages: { kind: string; figure: { figure_id: string } }[] }).passages[0];
    expect(p.kind).toBe("figure");
    expect(p.figure.figure_id).toBe("fig-room");
  });

  test("unknown and deepened messages are ignored", () => {
    expect(wsToActions({ type: "presence" }, counter())).toEqual([]);
    expect(wsToActions({ type: "room_draw", kind: "deepened" }, counter())).toEqual([]);
  });
});

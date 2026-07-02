/** Adapter: existing opening WS messages → ChronicleStore actions.
 * WS passages are client-local flavor (persona beats); they take client-side
 * seq (caller guarantees no collision with server seq) and are NOT part of
 * the server replay log — v1 limitation, documented in the plan. */
import type { Passage } from "./passages";
import type { ChronicleAction } from "./store";

export function wsToActions(
  msg: Record<string, unknown>,
  nextClientSeq: () => number,
): ChronicleAction[] {
  switch (msg?.type) {
    case "tool_event": {
      if (msg.tool !== "mm_npc_response" || !msg.npc) return [];
      const p: Passage = {
        kind: "speech",
        body: String(msg.summary ?? ""),
        author: String(msg.npc),
        seq: nextClientSeq(),
      };
      return [{ type: "passages", passages: [p] }];
    }
    case "cxn_fired": {
      const p: Passage = {
        kind: "receipt",
        body: `◇ caught: ${String(msg.cxn ?? "")}`,
        author: String(msg.actor_id ?? "world"),
        seq: nextClientSeq(),
      };
      return [{ type: "passages", passages: [p] }];
    }
    case "room_draw": {
      if (msg.kind !== "revealed") return [];
      const entity = msg.entity as { uuid?: string; name?: string } | null;
      if (!entity?.name) return [];
      const seq = nextClientSeq();
      const p: Passage = {
        kind: "figure",
        body: entity.name,
        author: "world",
        seq,
        figure: { figure_id: "fig-room", renderer: "room-map", revision: seq },
      };
      return [{ type: "passages", passages: [p] }];
    }
    default:
      return [];
  }
}

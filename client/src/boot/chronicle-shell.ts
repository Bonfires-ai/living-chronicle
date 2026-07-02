// src/boot/chronicle-shell.ts
/** Chronicle boot (spec §4): one canvas manuscript, hidden input, lens on `~`.
 * HTTP passages + WS persona beats feed one reducer; render on change. */
import { initialState, reduce, type ChronicleState } from "../chronicle/store";
import type { Passage } from "../chronicle/passages";
import { layoutChronicle } from "../chronicle/layout";
import { drawChronicle, drawLexicon, PALETTE } from "../chronicle/render";
import { WritingEdge } from "../chronicle/writing-edge";
import { wsToActions } from "../chronicle/ws-to-passage";
import { WS_URL } from "../state/session";
import { apiPost } from "../state/api";

const FONT = '13px "Courier New", monospace';
const LINE_HEIGHT = 20;
const MARGIN_WIDTH = 140;

async function apiGet<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return (await r.json()) as T;
}

document.addEventListener("DOMContentLoaded", () => {
  const canvas = document.getElementById("chronicle") as HTMLCanvasElement;
  const input = document.getElementById("edge-input") as HTMLInputElement;
  const ctx = canvas.getContext("2d")!;

  let state: ChronicleState = initialState();
  let lens = false;
  let scrollY = 0;
  let pinToBottom = true;
  let playerId = "";
  let serverMaxSeq = 0;
  let clientSeqCounter = 0;
  const nextClientSeq = () => serverMaxSeq + 10_000 + ++clientSeqCounter;

  function dispatchPassages(passages: Passage[]): void {
    for (const p of passages) {
      if (p.seq < 10_000 && p.seq > serverMaxSeq) serverMaxSeq = p.seq;
    }
    state = reduce(state, { type: "passages", passages });
    render();
  }

  const edge = new WritingEdge({
    comprehend: async (text) =>
      apiPost<{ matched: boolean; predicate: string; bound_ranges: { start: number; end: number; role: string }[] }>(
        "/api/opening/comprehend", { player_id: playerId, text },
      ),
  });
  edge.onChange(() => render());

  function resize(): void {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    render();
  }
  window.addEventListener("resize", resize);

  function render(): void {
    const edgeHeight = 3 * LINE_HEIGHT;
    const bodyHeight = canvas.height - edgeHeight - LINE_HEIGHT;
    const layout = layoutChronicle(state.passages, {
      width: canvas.width, marginWidth: MARGIN_WIDTH, font: FONT, lineHeight: LINE_HEIGHT,
    });
    if (pinToBottom) scrollY = Math.max(0, layout.height - bodyHeight);
    drawChronicle(ctx, layout, { font: FONT, scrollY, lens, height: bodyHeight });

    // writing edge chrome
    const es = edge.state();
    ctx.fillStyle = "#12101e";
    ctx.fillRect(0, bodyHeight, canvas.width, edgeHeight);
    ctx.font = FONT;
    ctx.textBaseline = "top";
    const promptLabel =
      es.mode === "forge_form" ? 'he asks · "Say the form of it —" ' :
      es.mode === "forge_deed" ? 'he asks · "And the deed — what should the world do?" ' :
      "✎ ";
    ctx.fillStyle = es.mode === "write" ? PALETTE.seal : PALETTE.speech;
    ctx.fillText(promptLabel, 8, bodyHeight + 6);
    const promptW = ctx.measureText(promptLabel).width;

    // live binding underlines: bound spans brighten + purple underline
    const text = es.text;
    let x = 8 + promptW;
    for (let i = 0; i < text.length; i++) {
      const bound = es.annotation?.bound_ranges.some((r) => i >= r.start && i < r.end) ?? false;
      ctx.fillStyle = bound ? "#e8e2f8" : "#c8c8d4";
      ctx.fillText(text[i], x, bodyHeight + 6);
      const w = ctx.measureText(text[i]).width;
      if (bound) {
        ctx.fillStyle = PALETTE.machinery;
        ctx.fillRect(x, bodyHeight + 6 + 15, w, 1);
      }
      x += w;
    }
    ctx.fillStyle = PALETTE.machinery;
    ctx.fillText("▎", x, bodyHeight + 6);
    if (lens && es.annotation) {
      ctx.fillStyle = PALETTE.margin;
      const note = es.annotation.matched
        ? `assembling: ${es.annotation.predicate}(${es.annotation.bound_ranges.map((r) => r.role).join(", ")})`
        : "✗ nothing binds under your name";
      ctx.fillText(note, 8 + promptW, bodyHeight + 6 + LINE_HEIGHT);
    }

    drawLexicon(ctx, state.lexicon, { font: FONT, y: canvas.height - LINE_HEIGHT, width: canvas.width });
  }

  async function act(text: string): Promise<void> {
    try {
      const r = await apiPost<{ passages: Passage[]; won?: boolean; status: string }>(
        "/api/opening/act", { player_id: playerId, text },
      );
      dispatchPassages(r.passages ?? []);
      if (r.status === "narrated" || r.status === "executed") {
        state = reduce(state, { type: "lexicon_bump", word: text.split(/\s+/)[0].toLowerCase() });
        render();
      }
      if (state.forgePending) edge.setMode("forge_form");
    } catch { /* turn failed: keep the manuscript as-is */ }
  }

  async function forge(form: string, deed: "move"): Promise<void> {
    try {
      const r = await apiPost<{ passages: Passage[]; word: string; taught_by: string }>(
        "/api/opening/forge", { player_id: playerId, form, deed },
      );
      dispatchPassages(r.passages ?? []);
      state = reduce(state, { type: "lexicon_add", word: r.word, taughtBy: r.taught_by });
      render();
    } catch {
      edge.setMode("forge_form"); // in-character re-ask (spec §7)
      render();
    }
  }

  input.addEventListener("input", () => edge.onInput(input.value));
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "`" || ev.key === "~") {
      ev.preventDefault();
      lens = !lens;
      render();
      return;
    }
    if (ev.key === "Enter") {
      const r = edge.submit();
      input.value = "";
      if (r.action === "act") void act(r.text);
      else if (r.action === "forge") void forge(r.form, r.deed);
      render();
      return;
    }
    if (!ev.ctrlKey && !ev.metaKey && !ev.altKey) input.focus();
  });
  window.addEventListener("wheel", (ev) => {
    if (ev.deltaY < 0) pinToBottom = false;
    scrollY = Math.max(0, scrollY + ev.deltaY);
    render();
  });

  async function boot(): Promise<void> {
    resize();
    const s = await apiPost<{ player_id: string; passages: Passage[] }>(
      "/api/opening/start",
      { player_name: "wanderer", wallet_address: "0x" + "0".repeat(40) },
    );
    playerId = s.player_id;
    dispatchPassages(s.passages ?? []);
    state = reduce(state, { type: "lexicon_add", word: "look" });
    render();

    // WS persona beats → same reducer
    try {
      const ws = new WebSocket(`${WS_URL}/${playerId}`);
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data as string) as Record<string, unknown>;
          for (const action of wsToActions(msg, nextClientSeq)) {
            state = reduce(state, action);
          }
          render();
        } catch { /* ignore unparseable frames */ }
      };
      ws.onclose = () => {
        // reconnect-and-replay (spec §7): rebuild from the chronicle route
        void apiGet<{ passages: Passage[] }>(`/api/opening/chronicle/${playerId}`)
          .then((r) => dispatchPassages(r.passages));
      };
    } catch { /* WS optional — chronicle is fully playable without it */ }
    input.focus();
  }
  void boot();
});

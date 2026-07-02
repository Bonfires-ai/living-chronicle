import type { FigureRef, LexiconWord, Passage } from "./passages";

export interface ChronicleState {
  passages: Passage[];
  figures: Map<string, FigureRef & { body: string }>;
  lexicon: LexiconWord[];
  sealed: boolean;
  forgePending: boolean;
}

export type ChronicleAction =
  | { type: "passages"; passages: Passage[] }
  | { type: "lexicon_add"; word: string; taughtBy?: string; isNew?: boolean }
  | { type: "lexicon_bump"; word: string };

export function initialState(): ChronicleState {
  return { passages: [], figures: new Map(), lexicon: [], sealed: false, forgePending: false };
}

export function reduce(state: ChronicleState, action: ChronicleAction): ChronicleState {
  if (action.type === "lexicon_add") {
    if (state.lexicon.some((w) => w.word === action.word)) return state;
    return {
      ...state,
      lexicon: [
        ...state.lexicon.map((w) => ({ ...w, isNew: false })),
        { word: action.word, grade: 1 as const, taughtBy: action.taughtBy, isNew: action.isNew ?? true },
      ],
    };
  }
  if (action.type === "lexicon_bump") {
    return {
      ...state,
      lexicon: state.lexicon.map((w) =>
        w.word === action.word ? { ...w, grade: Math.min(3, w.grade + 1) as 0 | 1 | 2 | 3 } : w,
      ),
    };
  }

  // passages: merge, dedupe on seq, sort ascending
  const bySeq = new Map(state.passages.map((p) => [p.seq, p]));
  for (const p of action.passages) if (!bySeq.has(p.seq)) bySeq.set(p.seq, p);
  const passages = [...bySeq.values()].sort((a, b) => a.seq - b.seq);

  const figures = new Map(state.figures);
  let sealed = state.sealed;
  let forgePending = state.forgePending;
  for (const p of passages) {
    if (p.kind === "figure" && p.figure) {
      const prev = figures.get(p.figure.figure_id);
      if (!prev || p.figure.revision >= prev.revision) {
        figures.set(p.figure.figure_id, { ...p.figure, body: p.body });
      }
    }
    if (p.kind === "seal") sealed = true;
    if (p.kind === "forge_prompt") forgePending = true;
    // COUPLED CONTRACT: gateway/src/gateway/opening_script.py's on_forged()
    // margin f-string must keep the "◈ word forged" prefix — this is how
    // the client detects the forge resolved and clears forgePending.
    if (p.margin?.startsWith("◈ word forged")) forgePending = false;
  }
  return { passages, figures, lexicon: state.lexicon, sealed, forgePending };
}

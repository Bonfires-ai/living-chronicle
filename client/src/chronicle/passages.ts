export type PassageKind =
  | "prose" | "speech" | "receipt" | "figure" | "ghost" | "seal" | "forge_prompt";

export interface FigureRef {
  figure_id: string; anchor_entity?: string; renderer: string; revision: number;
}

export interface Passage {
  kind: PassageKind; body: string; author: string; seq: number;
  margin?: string; activation_id?: string; tx_id?: string; figure?: FigureRef | null;
}

export interface LexiconWord { word: string; grade: 0 | 1 | 2 | 3; taughtBy?: string; isNew?: boolean; }

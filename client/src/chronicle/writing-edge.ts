/** The composer (spec §4.4): debounced dry-run comprehension with
 * sequence-abandon, plus the two-question forge dialogue state machine.
 * Pure logic — DOM/keyboard wiring lives in the shell. */

export interface ComprehendResult {
  matched: boolean; predicate: string;
  bound_ranges: { start: number; end: number; role: string }[];
}
export interface EdgeState {
  text: string;
  annotation: ComprehendResult | null;
  mode: "write" | "forge_form" | "forge_deed";
  forgeForm: string;
}

type Schedule = (fn: () => void, ms: number) => () => void;
const defaultSchedule: Schedule = (fn, ms) => {
  const t = setTimeout(fn, ms);
  return () => clearTimeout(t);
};

export class WritingEdge {
  private _state: EdgeState = { text: "", annotation: null, mode: "write", forgeForm: "" };
  private _cancel: (() => void) | null = null;
  private _cb: (() => void) | null = null;

  constructor(
    private readonly opts: {
      comprehend: (text: string) => Promise<ComprehendResult>;
      debounceMs?: number;
      schedule?: Schedule;
    },
  ) {}

  state(): EdgeState { return { ...this._state }; }
  onChange(cb: () => void): void { this._cb = cb; }

  setMode(mode: EdgeState["mode"]): void {
    if (this._cancel) { this._cancel(); this._cancel = null; }
    this._state.mode = mode;
    this._state.text = "";
    this._state.annotation = null;
    this._notify();
  }

  onInput(text: string): void {
    this._state.text = text;
    if (this._cancel) { this._cancel(); this._cancel = null; }
    if (this._state.mode !== "write" || !text.trim()) {
      this._state.annotation = null;
      this._notify();
      return;
    }
    const schedule = this.opts.schedule ?? defaultSchedule;
    this._cancel = schedule(() => {
      const requested = text;
      this.opts.comprehend(requested).then(
        (result) => {
          if (this._state.text === requested) {   // sequence-abandon
            this._state.annotation = result;
            this._notify();
          }
        },
        () => {
          if (this._state.text === requested) {
            this._state.annotation = null;
            this._notify();
          }
        },
      );
    }, this.opts.debounceMs ?? 150);
  }

  submit():
    | { action: "act"; text: string }
    | { action: "forge_form"; form: string }
    | { action: "forge"; form: string; deed: "move" }
    | { action: "none" } {
    const text = this._state.text.trim();
    if (!text) return { action: "none" };
    if (this._state.mode === "forge_form") {
      // setMode clears text/annotation but leaves forgeForm untouched, so
      // capturing the form before the mode flip is enough — no re-set needed.
      const form = text;
      this._state.forgeForm = form;
      this.setMode("forge_deed");
      return { action: "forge_form", form };
    }
    if (this._state.mode === "forge_deed") {
      const form = this._state.forgeForm;
      this.setMode("write");
      return { action: "forge", form, deed: "move" };
    }
    if (this._cancel) { this._cancel(); this._cancel = null; }
    this._state.text = "";
    this._state.annotation = null;
    this._notify();
    return { action: "act", text };
  }

  private _notify(): void { this._cb?.(); }
}

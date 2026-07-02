# The Living Chronicle — from-scratch UI for the agentic substrate

**Date:** 2026-07-01
**Status:** Implemented (v1) — branch `chronicle/living-manuscript`, 2026-07-01; see Deviations below
**Scope:** v1 = the opening arc rebuilt as a Chronicle, with one construction-forging beat
**Repos touched:** `memento-mori` (client, gateway, engine glue); reads-only against `memory_kernel` capabilities that already exist

## Deviations (v1 as built)

- `POST /opening/comprehend` ships `guards_precheck: []` — the field is contract-shaped but guard computation is deferred (spec §6.1 promised content). Bind underlines + matched state work.
- WS persona passages take client-local seq (server seq + 10000 + counter) and are NOT in the server replay log — `GET /opening/chronicle` replays only server-composed passages.
- V1 dissolve / V2 migrate interpolators are shipped and tested (`client/src/chronicle/effects.ts`) but not yet wired into the shell's render loop — polish follow-up.
- V4 woodcut text-wrap deferred; figures render full-body-width as pre blocks (FigureBlock contract in place).
- Receipt passages carry empty `activation_id`/`tx_id` and coarse cxn names — `TurnOutcome` does not surface them; threading real ids through is a follow-up.
- Non-`no_match` clarify turns bypass OpeningScript, so they don't count toward the chapter seal's turn total.
- REAL-KERNEL SMOKE PASSED 2026-07-02: full six-beat arc in the browser against a live graph-memory kernel (docker, :8001) — real FCG comprehension, LOOK authored per player profile at /start, player construction forged live ("crawl on" → player.<id>.move.v1) and used to escape. Requirements discovered live and fixed: MOVE constructions need the direction noun-cxn lexicon; LOOK needs roles ["agent"] for a non-empty predicate; non-verb-biased words (e.g. "press") never POS-parse — forge now verifies bind after authoring and re-asks in character; kernel HTTP timeouts raised (FCG builds exceed httpx's 5s default; grammar images are content-hashed so warm authors are instant).
- WS persona passages sort after ALL server passages (client-seq offset scheme), so late persona beats render at the manuscript's end rather than near their triggering turn — acceptable for the short opening, interleaving scheme is a follow-up.
- The client does not yet reconnect the WS after a drop (single replay only) and does not persist player_id across refresh — refresh starts a new session; `GET /chronicle` resume is server-ready but client-unwired.
- Figure revisions are tracked in the store (D2 plumbing) but layout still prints every figure passage; in-place re-inking is a follow-up.

---

## 1. Vision

The current opening UI (typewriter prose pane + room viewport) glues two metaphors together and hides everything that makes the system agentic. This design replaces it with **one surface and one material: a manuscript**. The game is a chronicle that the player and the agents co-write. Everything the substrate computes becomes typography:

- The TxLog is the page — scrolling up is world history, including what happened before you woke.
- Comprehension is visible at the writing edge — words bind as you type, because FCG parsing is deterministic and cheap enough to run per keystroke. No LLM game can do this honestly.
- Constructions are per-person bindings (persona-qualified grammars) — your vocabulary is your character sheet, rendered by entrenchment as ink-weight.
- Provenance is marginalia — receipts (tx, construction, guards, deltas) and, later, citations into the passages where an agent learned a fact.
- Subsystems are **figures**: the map, a lesson diagram, later a chessboard — all render as revisioned figures printed into the text (the "system figure" contract). A construction is a syscall; a grammar bundle is a device driver; the world is the OS that arbitrary stateful systems mount into.

### The bottom-up Foxhole claim

Foxhole achieves a coherent persistent shared world top-down: one central simulation, conservation of goods, persistence of action. This stack derives the same three properties bottom-up:

- **One world state** = the shared KG projection, writable *only* by committed activations. The world is made of speech acts that landed.
- **Conservation** = the ledger discipline: UTXO no-double-spend, guards, all-or-nothing deltas.
- **Persistence** = the append-only TxLog + GM-rooms that keep running in the player's absence.

And where Foxhole's scarce good is materiel, ours is **language**: a construction exists only in the grammars of agents who know it, weighted by entrenchment. Teaching is the supply line. Words propagate agent-to-agent through provenance-stamped episodes — traceable, tradeable, hoardable.

### The larger shape (recorded, not in v1 scope)

- **The Chronicle** — the world surface (this spec).
- **The Rite** — the encounter screen, Pokémon-style: contested declare→resolve→commit cuts away to a ritual view; party = your grammar, moves = constructions, guards = type-effectiveness, entrenchment = move power. Resolution commits back into the chronicle as a written passage.
- **The Lexicon/Dex** — collection meta-game: constructions with provenance ("gotta catch 'em all").
- **The Ledger** — the substrate story above.

---

## 2. v1 scope

Rebuild the opening (`/api/opening/*`) as the Chronicle, with a six-beat arc whose centerpiece is the player **forging their own first construction**. Out of scope for v1: the Rite screen, the full dex screen, multi-room chronicles, citation-thread wiring to kernel provenance (the rendering contract ships; the kernel wiring comes with NPC memory beats), chain-epitaph artifact export (follow-up), wallet/char-creation.

---

## 3. Player experience — the six beats

1. **You wake with one word.** The chronicle opens mid-page: faded pre-history above the fold (rendered from the seed's TxLog — the world existed before you), epigraph, then your waking writes in. Lexicon: `look`, faint (never used).
2. **Look — the world prints a figure.** "look" binds live at the writing edge; the room arrives as **fig. 1** printed into the manuscript; the margin carries the receipt (activation, construction, deltas). `look` darkens one ink grade (entrenchment fired).
3. **The miss stays in character.** The player tries "go on" — nothing binds under their profile. The utterance is **never an error**: it falls through to the always-on innate tools (speak/narrate) and lands in the world as speech. On screen the letters dissolve as breath (V1 vignette) and a ghost line notes the world "took it for talk." The dying adventurer hears it and reacts — the director's `on_miss` beat is the hook into the lesson.
4. **The binding lesson.** The adventurer teaches what a word *is*: form bound to deed, per person. His "attack" meant slash-with-sword; his sister's meant shoot-with-bow — same word, different deed. The lesson diagram prints as **fig. 2** (even tutorials are figures). This is spoken lore for what the kernel literally does (persona-qualified constructions) and seeds class identity (a ranger is someone whose ATTACK binds to shoot).
5. **The forge.** A short director-driven dialogue in the writing edge's forge mode — two questions: *"Say the form of it"* (the player's own phrase, e.g. "press on") and *"What should the world do?"* (snaps to an engine-offered deed; v1: `move(direction)`). The answers compile a ConstructionSpec → the existing spec-driven `build_grammar` authors it **under the player's profile**, provenance-stamped `taught_by: the adventurer`. The phrase's glyphs migrate from the writing edge into the lexicon (V2 vignette). Another player might forge "crawl" — their chronicle reads differently forever.
6. **Your word, your escape.** The utterance that fell through as talk in beat 3 now binds live, guards check, the move commits, the escape passage writes, and the chapter seals: `— chapter I · the deep roads · 3 turns · 1 word forged · sealed —`.

The tutorial therefore teaches the actual game: words are bindings, bindings are yours, forge more.

---

## 4. UI architecture

One surface, five components. No panes; the director's lens from early brainstorming survives as a **density dial**, not a debug pane.

### 4.1 ChronicleDoc
The manuscript. Append-only list of typed passages:

```
Passage = {
  kind: "prose" | "speech" | "receipt" | "figure" | "ghost" | "seal" | "forge_prompt",
  body: string,            // or figure payload for kind=figure
  margin: MarginNote?,     // attribution, receipt, caption, citation ref
  author: string,          // "you" | npc id | "director"
  activation_id?: string,
  tx_id?: string,
  figure?: FigureRef,      // kind=figure only
}
```

Owns the typewriter scheduler (pacing engine reused from today's ProseLayer). Scrolling up is history because the data is history.

### 4.2 MarginGutter
Per-passage annotations: attribution, figure captions, receipts, citation links (↩, plumbing only in v1). **Lens toggle (hotkey `~`)**: player mode = attribution + captions only; director mode = full receipts (construction names, guard results, deltas, tx ids, scores). Same components, one flag.

### 4.3 FigureBlock — the system-figure contract
```
Figure = { figure_id, anchor_entity, renderer, revision, caption, payload }
```
v1 renderers: `room-map` (driven by the same reveal deltas the room viewport consumes today) and `binding-diagram` (static, beat 4). Chess/forge/shop arrive later as new renderers keyed to anchor entities — no UI rearchitecture.

**D2 — figures update in place:** one live figure per anchor per chapter; a new revision re-inks with a brief shimmer rather than reprinting, so the manuscript doesn't silt up with stale boards. Surrounding text does not reflow unless the figure's measured bounds grew.

### 4.4 WritingEdge
The composer, pinned at the bottom. Modes:
- **write** — debounced dry-run comprehend annotates live: bind underlines on exact glyph ranges, assembling-frame margin note, guard precheck. Enter commits the real turn. Degradation: if the dry-run is slow or down, annotations simply don't appear; typing never blocks; the committed turn is the source of truth.
- **forge** — the two-question binding dialogue rendered as an inset box; driven by `forge_prompt` passages from the director.

Implementation: hidden DOM input for keyboard/IME; text drawn on canvas.

### 4.5 LexiconStrip
The player's words rendered by entrenchment ink-grade (wq0 faint/unlearned-visible … wq3 heavy), newest marked. Click a word → provenance card (taught-by, times used) — the seed of the dex, not the dex.

### 4.6 Client state
One `ChronicleStore` (passages, figures, lexicon) mutated **only** by a message reducer. WS messages and HTTP turn responses feed the same reducer (one code path). Replay = feed a stored chapter through the reducer; the manuscript reproduces exactly.

---

## 5. Rendering — Pretext

**D1 — the manuscript renders on canvas via Pretext** (`@chenglou/pretext`: multiline text measurement/layout by pure arithmetic, no DOM reflow; rich-inline runs; per-grapheme geometry). Rationale over DOM: per-word ink-weight in mixed runs, letters as animatable objects, virtualized scroll over arbitrarily long TxLogs using arithmetic heights, true text-wrap around inset figures, and **deterministic layout** — the page is a pure function of `(passages, width)`, which enables replay tests and offscreen rendering of sealed chapters as artifacts (future chain epitaph). Rationale over the existing CharCell UnifiedCanvas: proportional measured typography, reflow, and glyph-level effects that a char grid cannot express. This evolves the client's canvas culture rather than pivoting to DOM. The old canvas shell remains intact on its own boot path.

Interaction = hit-testing measured ranges (Pretext exposes line/segment geometry).

### Pretext-native moves (v1 ships V1, V2, V4; V3 plumbing only)
- **V1 · The unwritten** — on a miss, the utterance's glyphs detach, drift up-page and fade (breath in cold air); a ghost line remains. Animate positions of known grapheme rects; the text never becomes a passage.
- **V2 · The forge migration** — on `build_grammar` success, the exact glyphs of the player's phrase lift from the writing edge and fly into the LexiconStrip slot (interpolate between two measured layouts). The word in your lexicon is literally the one you spoke.
- **V3 · Citation threads** — hover a cited speech → an ink thread draws from its glyph range up the margin to the source passage; off-screen sources pull the scroll. v1 ships the margin-citation render + anchor math only; kernel provenance wiring lands with NPC memory beats.
- **V4 · Woodcut figures** — prose wraps inset figures via Pretext's variable-width line iterator (`layoutNextLineRange`), like a printed book; figure revisions re-ink only their own glyphs.
- Also enabled (no dedicated v1 work): breath-paced dying speech with per-glyph waver; chapter-seal settling; offscreen chapter artifact export.

Palette and voice: existing mmori aesthetic (void `#0a0a0f`, purple `#8b5cf6` for machinery, gold `#d4a574` for NPC speech, cyan for figures, Courier).

---

## 6. Data flow & server contracts

### Five loops

1. **Keystroke loop.** WritingEdge debounce (~150 ms) → `POST /api/opening/comprehend` (dry-run; no effects, no tx):
   ```
   req:  { player_id, text }
   res:  { matched: bool, cxn_id?, frame?: {predicate, confidence},
           bound_ranges: [{start, end, role, entity_id?}],   // char offsets into text
           guards_precheck: [{guard, ok}] }
   ```
   The gateway maps kernel role fillers to char ranges (fillers are substrings of the utterance; the gateway locates them — first-match with role-order tiebreak; unmapped fillers simply produce no underline).

2. **Turn loop.** Enter → `POST /api/opening/act` → TurnRouter (unchanged 4-stage) → **response is passages, not a narration string**: the gateway's new **passage composer** builds `Passage[]` from the turn outcome + TxLog receipts (+ figure revisions from reveal deltas).

3. **Miss loop.** Comprehension miss → the raw utterance routes to the innate speak path (it lands in the world as speech; agents hear it) + director `on_miss` beat → response passages: `ghost` + the world's reaction. No clarify strings anywhere.

4. **Forge loop.** Director emits a `forge_prompt` passage → WritingEdge forge mode → two answers →
   ```
   POST /api/opening/forge
   req:  { player_id, form: "press on", deed: "move" }        // deed from an engine-offered enum
   res:  { cxn_id, word, taught_by }
   ```
   Gateway compiles ConstructionSpec (lexicon + form from the player's phrase; meaning/effect from the deed) → existing spec-driven `build_grammar` under the player's profile → `lexicon_update` + forged passage.

5. **Presence & replay.** WS carries async passages through the same reducer: message types `passage`, `figure_update`, `lexicon_update`, `chapter_seal`, `forge_prompt`. `GET /api/opening/chronicle/{player_id}` returns the full passage history (rebuilt from TxLog + narration log) so refresh reconstructs the manuscript; the pre-history "before you" passages are this route reaching back before the player's first activation.

### Reused vs new

| | Reused as-is | New |
|---|---|---|
| Engine | TurnRouter pipeline, EffectExecutor, TxLog/activation stamping, seed loader, reveal deltas, kernel comprehend + persona-scoped grammars | on-miss routing to innate speak + director `on_miss` beat |
| Gateway | WS hub, opening registry/session | dry-run comprehend route (+ char-range mapping), passage composer, forge route wrapping `build_grammar`, chronicle replay route, 5 WS message types |
| Client | WS client, store pattern, typewriter pacing | ChronicleDoc, MarginGutter, FigureBlock, WritingEdge, LexiconStrip on Pretext; ChronicleStore + reducer |

---

## 7. Error handling

- **Dry-run comprehend fails/slow:** no annotations; typing and Enter unaffected. Client abandons stale dry-run responses (sequence-tagged; only the latest text's response applies).
- **Forge failure** (`build_grammar` error/timeout): diegetic retry — *"The word slips. Say it again."* After 2 failures, the adventurer **gives his own word instead**: the gateway grants a pre-authored fallback construction (e.g. GO-DIRECTION) so the opening is always completable; the passage acknowledges the gift rather than the forge. Failure is logged loudly (grammar authoring failing mid-scene is a kernel bug to chase, not a player problem).
- **Forge input validation:** form phrase capped (~40 chars), must contain at least one word not already bound in the player's grammar; collision or empty → in-character re-ask.
- **WS disconnect:** on reconnect, client calls the chronicle replay route and rebuilds via the reducer, then re-applies live messages. Reducer is idempotent on `seq` (unique per player, assigned by the passage composer) — duplicate passages from replay-plus-live overlap are dropped.
- **Turn-response/WS race:** passages carry a per-player monotonic `seq` assigned by the passage composer; the reducer orders by `seq`, so HTTP and WS arrival order can't scramble the page.
- **Kernel comprehend down mid-scene:** every utterance takes the miss loop (speech). The opening cannot be completed without comprehension, so the gateway surfaces a status-line notice in director-lens mode only; player mode stays in character (the world "listens but does not answer").
- **Figure revision for unknown figure:** reducer materializes the figure at the passage position of its first revision (idempotent create-or-update).

---

## 8. Testing

- **Engine/gateway unit:** passage composer (turn outcome → passages, receipts match TxLog); char-range mapping (fillers → offsets, incl. repeated-substring and unmappable cases); forge spec compilation (phrase+deed → ConstructionSpec) and fallback-grant path; on-miss routing (miss → speech event + director beat, never clarify).
- **Contract tests (routes):** `/comprehend` dry-run causes zero TxLog writes; `/act` returns ordered `seq` passages; `/forge` authors under the player profile (subsequent `/comprehend` of the forged phrase matches); `/chronicle` replay equals the concatenation of all prior responses' passages.
- **Client unit:** reducer determinism (same passage stream → same store, idempotent under duplicates and reordering by `seq`); Pretext layout as pure function — snapshot line boxes for a fixed chapter at fixed width; hit-testing (click a bound word → its range).
- **E2E (gateway + client loop, headless):** the full six-beat arc — wake → look (fig. 1 renders) → miss ("go on" → ghost + adventurer beat) → lesson (fig. 2) → forge ("press on" → lexicon gains the word) → escape (chapter seal). Plus the forge-failure fallback arc.
- **Replay/determinism:** run the arc, snapshot the passage stream; replay through `GET /chronicle` + reducer; assert manuscripts identical.
- **Perf gate:** dry-run comprehend p50 under ~150 ms locally (else the debounce widens and live binding demotes to on-Enter annotation — a config, not a redesign).

Per project practice, benches/LLM-scored evaluation don't apply; this is deterministic surface area.

---

## 9. Decisions log

- **D1:** Manuscript renders on canvas via Pretext (not DOM, not the CharCell grid). Old canvas shell untouched on its own boot path.
- **D2:** Figures are revisioned in place (one live figure per anchor per chapter), re-ink shimmer on update.
- **D3:** Director's lens = margin density dial (hotkey `~`), not a separate pane.
- **D4:** Comprehension miss always routes to innate tools (speech) + director beat — no clarify strings in the opening.
- **D5:** The tutorial grants no words; the player forges their own (fallback gift only on repeated forge failure).
- **D6:** One reducer path for HTTP and WS passages, ordered by and idempotent on composer-assigned `seq`.

## 10. Follow-ups (explicitly deferred)

- The Rite encounter screen (contested declare→resolve→commit cutaway).
- Full Lexicon/Dex screen; construction trading/teaching between players and NPCs.
- Citation threads wired to kernel provenance (needs NPC memory beats in a room with history).
- Sealed-chapter artifact export → chain epitaph.
- Chronicle for GM-rooms (multi-agent interleaved passages — the reducer and passage contract are already agent-agnostic by design).

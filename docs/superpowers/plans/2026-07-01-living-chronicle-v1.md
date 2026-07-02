# Living Chronicle v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the memento-mori opening as a single-surface manuscript ("the Chronicle") with a six-beat arc where the player forges their own first construction, per spec `docs/superpowers/specs/2026-07-01-living-chronicle-ui-design.md`.

**Architecture:** Gateway composes typed `Passage` records (with per-player monotonic `seq`) from turn outcomes + an opening-script state machine; three new routes (`/opening/comprehend` dry-run, `/opening/forge`, `GET /opening/chronicle/{player_id}`). Client renders passages on canvas via Pretext (`@chenglou/pretext`) through one `ChronicleStore` reducer fed by both HTTP responses and a WS→passage adapter. The old opening shell stays intact on its own boot path.

**Tech Stack:** Python 3.12 / FastAPI / pytest (gateway+engine), TypeScript / bun test / `@chenglou/pretext` ^0.0.3 (client, already a dependency).

## Global Constraints

- **Base branch:** `canon` (commit `c192a7d`). Work on new branch `chronicle/living-manuscript`. Do NOT base on `ui/typewriter-kg-map` — it lacks the June-27 opening gateway series (LOOK authoring, `/opening/look`, reveal deltas).
- **UUIDs, never names** for lookups/matching (repo convention — see CLAUDE.md "Conventions").
- Python: `ruff format <touched files>` + `ruff check <touched files>` per task (NOT whole-tree); typecheck with `PYTHONPATH=.:src python -m basedpyright <changed files>` from the component dir.
- Client tests: `bun test` from `client/`. Gateway tests: `pytest` from `gateway/`. Engine tests: `pytest` from `engine/`.
- Never `git add -A`; stage files by name. Commit after each task.
- New gateway modules must not import at module top-level from `memento.*` heavy paths (follow the existing lazy-import-in-function style of `routes/opening.py`).
- The engine `TurnRouter` is shared with non-opening paths — do NOT change its clarify behavior. Miss-to-speech mapping happens in the gateway passage layer.
- Copy strings (epigraph, adventurer lines) exactly as given in tasks — they are authored copy.

## File Structure (locked)

```
gateway/src/gateway/passages.py            # NEW  Passage dataclass + PassageComposer (seq, per-player log)
gateway/src/gateway/opening_script.py      # NEW  Six-beat state machine (miss counter, forge stages, copy)
gateway/src/gateway/forge.py               # NEW  ConstructionSpec dict compile + author + fallback grant
gateway/src/gateway/routes/opening.py      # MOD  /act passages, + /comprehend, /forge, GET /chronicle/{id}
gateway/tests/test_passages.py             # NEW
gateway/tests/test_opening_script.py       # NEW
gateway/tests/test_opening_comprehend_route.py  # NEW
gateway/tests/test_opening_forge.py        # NEW
gateway/tests/test_opening_chronicle_route.py   # NEW
gateway/tests/test_opening_sixbeat_e2e.py  # NEW  full arc through TestClient

client/src/chronicle/passages.ts           # NEW  Passage/Figure/Lexicon types (mirror gateway shapes)
client/src/chronicle/store.ts              # NEW  ChronicleStore + reducer (seq-ordered, idempotent)
client/src/chronicle/ws-to-passage.ts      # NEW  adapter: existing WS msgs → reducer actions
client/src/chronicle/layout.ts             # NEW  pure Pretext layout: passages → positioned lines/figures
client/src/chronicle/render.ts             # NEW  canvas draw of a ChronicleLayout (+ ink-weight styles)
client/src/chronicle/writing-edge.ts       # NEW  hidden input, debounce dry-run, bind ranges, forge mode
client/src/chronicle/effects.ts            # NEW  pure interpolators for dissolve (V1) + migrate (V2)
client/src/boot/chronicle-shell.ts         # NEW  boot entry
client/chronicle.html                      # NEW  minimal page (canvas + hidden input)
client/package.json                        # MOD  add "build:chronicle" script
client/src/chronicle/*.test.ts             # NEW  bun tests alongside sources
```

Interfaces between tasks are specified per-task below; treat them as frozen contracts.

---

### Task 0: Branch + spec import + smoke

**Files:** none created (git only)

- [ ] **Step 1: Create the branch off canon**

```bash
git checkout -b chronicle/living-manuscript canon
git log --oneline -1   # expect: c192a7d feat(opening): gateway-driven room reveal on LOOK + ...
```

- [ ] **Step 2: Import the spec commit from ui/typewriter-kg-map**

```bash
git cherry-pick 810d69f
ls docs/superpowers/specs/2026-07-01-living-chronicle-ui-design.md   # must exist
```

(New-file cherry-pick; if it conflicts for any reason, `git cherry-pick --abort` then copy the file from `git show 810d69f:docs/superpowers/specs/2026-07-01-living-chronicle-ui-design.md` and commit with the same message.)

- [ ] **Step 3: Baseline smoke**

```bash
(cd gateway && python -m pytest -x -q 2>&1 | tail -3)
(cd engine && python -m pytest -x -q 2>&1 | tail -3)
(cd client && bun test 2>&1 | tail -3)
```

Expected: all green (or note pre-existing failures verbatim in the task report — do not fix unrelated failures).

- [ ] **Step 4: Commit the plan file itself if not present on this branch**

```bash
git show HEAD --stat | head -5
# if docs/superpowers/plans/2026-07-01-living-chronicle-v1.md is absent:
git checkout ui/typewriter-kg-map -- docs/superpowers/plans/2026-07-01-living-chronicle-v1.md 2>/dev/null || true
git add docs/superpowers/plans/2026-07-01-living-chronicle-v1.md
git commit -m "docs(chronicle): import v1 implementation plan" || true
```

---

### Task 1: Passage model + PassageComposer (gateway)

**Files:**
- Create: `gateway/src/gateway/passages.py`
- Test: `gateway/tests/test_passages.py`

**Interfaces:**
- Consumes: nothing (leaf module; stdlib only).
- Produces (frozen):
  - `Passage` dataclass: `kind: str` (one of `"prose"|"speech"|"receipt"|"figure"|"ghost"|"seal"|"forge_prompt"`), `body: str`, `author: str`, `seq: int`, `margin: str = ""`, `activation_id: str = ""`, `tx_id: str = ""`, `figure: dict | None = None`. Method `to_dict() -> dict` (plain JSON-safe dict, includes all fields).
  - `PassageComposer` class: `__init__(self) -> None`; `next(self, player_id: str, kind: str, body: str, author: str, *, margin: str = "", activation_id: str = "", tx_id: str = "", figure: dict | None = None) -> Passage` (assigns per-player monotonic seq starting at 1, appends to that player's log, returns it); `log(self, player_id: str) -> list[Passage]` (append-ordered copy); `drop(self, player_id: str) -> None`.
  - Module-level singleton: `composer = PassageComposer()`.

- [ ] **Step 1: Write the failing test**

```python
# gateway/tests/test_passages.py
"""Passage + PassageComposer — seq assignment, per-player logs, serialization."""

from gateway.passages import Passage, PassageComposer


def test_seq_is_per_player_monotonic_from_1():
    c = PassageComposer()
    a1 = c.next("alice", "prose", "one", "director")
    a2 = c.next("alice", "speech", "two", "adventurer")
    b1 = c.next("bob", "prose", "own world", "director")
    assert (a1.seq, a2.seq, b1.seq) == (1, 2, 1)


def test_log_returns_append_ordered_copy():
    c = PassageComposer()
    c.next("p", "prose", "x", "director")
    c.next("p", "ghost", "y", "you")
    log = c.log("p")
    assert [p.body for p in log] == ["x", "y"]
    log.append("junk")  # mutating the copy must not affect the composer
    assert len(c.log("p")) == 2


def test_drop_clears_player_log():
    c = PassageComposer()
    c.next("p", "prose", "x", "director")
    c.drop("p")
    assert c.log("p") == []


def test_to_dict_round_trip_fields():
    c = PassageComposer()
    p = c.next(
        "p", "receipt", "You look.", "you",
        margin="look() · LOOK", activation_id="a1", tx_id="t1",
        figure={"figure_id": "fig-room", "renderer": "room-map", "revision": 1},
    )
    d = p.to_dict()
    assert d["kind"] == "receipt"
    assert d["seq"] == 1
    assert d["figure"]["renderer"] == "room-map"
    assert d["margin"] == "look() · LOOK"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd gateway && python -m pytest tests/test_passages.py -q`
Expected: FAIL / import error (`No module named 'gateway.passages'`)

- [ ] **Step 3: Write the implementation**

```python
# gateway/src/gateway/passages.py
"""Passage — the unit of the Chronicle manuscript (spec §4.1, §6).

The gateway composes typed passages from turn outcomes; the client renders
them verbatim. `seq` is per-player monotonic and is the reducer's ordering
and idempotency key (spec D6).
"""

from __future__ import annotations

from dataclasses import dataclass, field


PASSAGE_KINDS = frozenset(
    {"prose", "speech", "receipt", "figure", "ghost", "seal", "forge_prompt"}
)


@dataclass
class Passage:
    kind: str
    body: str
    author: str
    seq: int
    margin: str = ""
    activation_id: str = ""
    tx_id: str = ""
    figure: dict | None = None

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "body": self.body,
            "author": self.author,
            "seq": self.seq,
            "margin": self.margin,
            "activation_id": self.activation_id,
            "tx_id": self.tx_id,
            "figure": self.figure,
        }


class PassageComposer:
    """Assign per-player monotonic seq and keep the replayable passage log."""

    def __init__(self) -> None:
        self._logs: dict[str, list[Passage]] = {}

    def next(
        self,
        player_id: str,
        kind: str,
        body: str,
        author: str,
        *,
        margin: str = "",
        activation_id: str = "",
        tx_id: str = "",
        figure: dict | None = None,
    ) -> Passage:
        if kind not in PASSAGE_KINDS:
            raise ValueError(f"unknown passage kind: {kind}")
        log = self._logs.setdefault(player_id, [])
        passage = Passage(
            kind=kind,
            body=body,
            author=author,
            seq=len(log) + 1,
            margin=margin,
            activation_id=activation_id,
            tx_id=tx_id,
            figure=figure,
        )
        log.append(passage)
        return passage

    def log(self, player_id: str) -> list[Passage]:
        return list(self._logs.get(player_id, []))

    def drop(self, player_id: str) -> None:
        self._logs.pop(player_id, None)


composer = PassageComposer()
```

- [ ] **Step 4: Run tests to verify pass**

Run: `cd gateway && python -m pytest tests/test_passages.py -q`
Expected: 4 passed

- [ ] **Step 5: Lint + typecheck + commit**

```bash
cd gateway && ruff format src/gateway/passages.py tests/test_passages.py && ruff check src/gateway/passages.py tests/test_passages.py
PYTHONPATH=.:src python -m basedpyright src/gateway/passages.py
git add src/gateway/passages.py tests/test_passages.py
git commit -m "feat(chronicle): Passage model + PassageComposer with per-player seq"
```

---

### Task 2: Opening script — the six-beat state machine (gateway)

**Files:**
- Create: `gateway/src/gateway/opening_script.py`
- Test: `gateway/tests/test_opening_script.py`

**Interfaces:**
- Consumes: `gateway.passages.PassageComposer` (Task 1 signatures).
- Produces (frozen):
  - `OpeningScript` class, one instance per player session:
    - `__init__(self, composer: PassageComposer, player_id: str) -> None`
    - `start_passages(self, epigraph: str, location_name: str, description: str) -> list[Passage]` — pre-history + epigraph + waking (beat 1).
    - `on_miss(self, utterance: str) -> list[Passage]` — ghost + in-character reaction; FIRST miss also emits the binding lesson (fig. 2) and a `forge_prompt` passage (beats 3–4).
    - `on_executed(self, narration: str, *, activation_id: str, tx_id: str, cxn_name: str, margin_receipt: str) -> list[Passage]` — receipt + prose.
    - `on_narrated(self, narration: str, *, activation_id: str, cxn_name: str) -> list[Passage]` — receipt for read-only turns (LOOK).
    - `on_won(self, narration: str) -> list[Passage]` — escape prose + `seal` passage (beat 6).
    - `on_forged(self, word: str, taught_by: str) -> list[Passage]` — the "word forged" passage (beat 5 completion).
    - `forge_pending(self) -> bool` — True after the forge_prompt until `on_forged`.
    - Attribute `miss_count: int`.
  - `ADVENTURER = "the adventurer"` module constant.
  - Authored copy constants (exact strings, used by tests): see implementation below.

- [ ] **Step 1: Write the failing test**

```python
# gateway/tests/test_opening_script.py
"""OpeningScript — six-beat state machine over the PassageComposer."""

from gateway.opening_script import (
    ADVENTURER,
    LESSON_FIG_BODY,
    OpeningScript,
)
from gateway.passages import PassageComposer


def make() -> OpeningScript:
    return OpeningScript(PassageComposer(), "player-1")


def test_start_passages_shape():
    s = make()
    ps = s.start_passages("the time of monsters", "the deep roads", "Cold stone.")
    kinds = [p.kind for p in ps]
    # pre-history prose, epigraph prose, location+description prose
    assert kinds[0] == "prose" and ps[0].author == "director"
    assert any("time of monsters" in p.body for p in ps)
    assert [p.seq for p in ps] == list(range(1, len(ps) + 1))


def test_first_miss_emits_ghost_reaction_lesson_and_forge_prompt():
    s = make()
    s.start_passages("e", "l", "d")
    ps = s.on_miss("go on")
    kinds = [p.kind for p in ps]
    assert kinds[0] == "ghost"
    assert "go on" in ps[0].body
    assert any(p.kind == "speech" and p.author == ADVENTURER for p in ps)
    assert any(p.kind == "figure" and p.figure["renderer"] == "binding-diagram" for p in ps)
    assert kinds[-1] == "forge_prompt"
    assert s.forge_pending() is True
    assert s.miss_count == 1


def test_second_miss_emits_ghost_and_short_reaction_only():
    s = make()
    s.start_passages("e", "l", "d")
    s.on_miss("go on")
    ps = s.on_miss("run away")
    kinds = [p.kind for p in ps]
    assert kinds[0] == "ghost"
    assert "figure" not in kinds  # lesson shown once
    assert "forge_prompt" not in kinds  # prompt not repeated as a new passage
    assert s.miss_count == 2


def test_on_forged_clears_pending_and_credits_teacher():
    s = make()
    s.start_passages("e", "l", "d")
    s.on_miss("go on")
    ps = s.on_forged("press on", ADVENTURER)
    assert s.forge_pending() is False
    assert any(p.kind == "prose" and "PRESS ON" in p.body for p in ps)
    assert any(ADVENTURER in p.margin for p in ps)


def test_on_won_emits_prose_then_seal_with_stats():
    s = make()
    s.start_passages("e", "l", "d")
    s.on_miss("go on")
    s.on_forged("press on", ADVENTURER)
    ps = s.on_won("The road lets you pass.")
    assert ps[-1].kind == "seal"
    assert "1 word forged" in ps[-1].body


def test_lesson_figure_body_is_the_authored_diagram():
    assert "attack" in LESSON_FIG_BODY and "bow" in LESSON_FIG_BODY
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd gateway && python -m pytest tests/test_opening_script.py -q`
Expected: FAIL (`No module named 'gateway.opening_script'`)

- [ ] **Step 3: Write the implementation**

```python
# gateway/src/gateway/opening_script.py
"""OpeningScript — deterministic six-beat director for the Chronicle opening.

Beats (spec §3): wake → look → miss-in-character → binding lesson → forge →
escape. The script owns the authored copy and the per-session beat state
(miss counter, forge pending, words forged). It NEVER talks to the engine —
routes call it with turn results and it returns composed passages.
"""

from __future__ import annotations

from gateway.passages import Passage, PassageComposer

ADVENTURER = "the adventurer"

PREHISTORY = (
    "…the lantern guttered twice and went out. Something dragged itself "
    "toward the stair and did not finish the climb."
)
WAKING = (
    "Cold stone under your back. The dark has a shape to it, and a sound: "
    "someone breathing badly, close by."
)
GHOST_TEMPLATE = (
    'You say it to the dark — "{utterance}" — and the dark takes it '
    "for talk, nothing more. The words carry; the world does not move."
)
MISS_REACTION_FIRST = (
    "The dying man huffs — almost a laugh. \"Words, is it. You're saying "
    "it. You're not doing it. Nobody ever bound that word to your hands.\""
)
MISS_REACTION_LATER = '"Still just talk," the dying man rasps. "Come here. Listen."'
LESSON_SPEECH = (
    '"Listen. A word is a binding. Form on one side, deed on the other, and '
    "you in between. When I said attack — it meant this arm, this edge, "
    "one cut. My sister said the same word from a hundred paces with a bow. "
    'Same word. Different deed. Hers, and mine."'
)
LESSON_FIG_BODY = (
    '"attack" ──┬── him: slash · with sword · one target, close\n'
    "            └── her: shoot · with bow · one target, far"
)
FORGE_PROMPT = (
    '"The road wants a word from you now. Not mine — I\'m done walking. '
    "Tell me what it looks like when YOU move on. Say the form of it — "
    'the words you\'d use."'
)


class OpeningScript:
    """Per-session beat state + authored copy → passages."""

    def __init__(self, composer: PassageComposer, player_id: str) -> None:
        self._c = composer
        self._pid = player_id
        self.miss_count = 0
        self._forge_pending = False
        self._words_forged = 0
        self._turns = 0

    # -- beat 1 ---------------------------------------------------------------

    def start_passages(
        self, epigraph: str, location_name: str, description: str
    ) -> list[Passage]:
        n = self._c.next
        return [
            n(self._pid, "prose", PREHISTORY, "director", margin="before you"),
            n(self._pid, "prose", epigraph, "director", margin="epigraph"),
            n(self._pid, "prose", f"— {location_name} —", "director"),
            n(self._pid, "prose", description or WAKING, "director", margin="you wake"),
        ]

    # -- beat 3/4 -------------------------------------------------------------

    def on_miss(self, utterance: str) -> list[Passage]:
        self.miss_count += 1
        self._turns += 1
        n = self._c.next
        out = [
            n(
                self._pid,
                "ghost",
                GHOST_TEMPLATE.format(utterance=utterance),
                "you",
                margin="✗ taken for talk",
            )
        ]
        if self.miss_count == 1:
            out.append(n(self._pid, "speech", MISS_REACTION_FIRST, ADVENTURER))
            out.append(n(self._pid, "speech", LESSON_SPEECH, ADVENTURER))
            out.append(
                n(
                    self._pid,
                    "figure",
                    LESSON_FIG_BODY,
                    "director",
                    margin="fig. 2 · a binding",
                    figure={
                        "figure_id": "fig-binding",
                        "anchor_entity": "",
                        "renderer": "binding-diagram",
                        "revision": 1,
                    },
                )
            )
            out.append(n(self._pid, "forge_prompt", FORGE_PROMPT, ADVENTURER))
            self._forge_pending = True
        else:
            out.append(n(self._pid, "speech", MISS_REACTION_LATER, ADVENTURER))
        return out

    # -- beat 5 ---------------------------------------------------------------

    def forge_pending(self) -> bool:
        return self._forge_pending

    def on_forged(self, word: str, taught_by: str) -> list[Passage]:
        self._forge_pending = False
        self._words_forged += 1
        return [
            self._c.next(
                self._pid,
                "prose",
                f"{word.upper()} is yours now — first of your words.",
                "director",
                margin=f"◈ word forged · taught by: {taught_by}",
            )
        ]

    # -- turn results ----------------------------------------------------------

    def on_executed(
        self,
        narration: str,
        *,
        activation_id: str,
        tx_id: str,
        cxn_name: str,
        margin_receipt: str,
    ) -> list[Passage]:
        self._turns += 1
        out = [
            self._c.next(
                self._pid,
                "receipt",
                narration or "It is done.",
                "you",
                margin=margin_receipt or cxn_name,
                activation_id=activation_id,
                tx_id=tx_id,
            )
        ]
        return out

    def on_narrated(
        self, narration: str, *, activation_id: str, cxn_name: str
    ) -> list[Passage]:
        self._turns += 1
        return [
            self._c.next(
                self._pid,
                "receipt",
                narration,
                "you",
                margin=cxn_name,
                activation_id=activation_id,
            )
        ]

    # -- beat 6 ---------------------------------------------------------------

    def on_won(self, narration: str) -> list[Passage]:
        n = self._c.next
        out = [n(self._pid, "prose", narration, "director")]
        out.append(
            n(
                self._pid,
                "seal",
                f"— chapter I · the deep roads · {self._turns} turns "
                f"· {self._words_forged} word forged · sealed —",
                "director",
                margin="chapter closes",
            )
        )
        return out
```

- [ ] **Step 4: Run tests to verify pass**

Run: `cd gateway && python -m pytest tests/test_opening_script.py tests/test_passages.py -q`
Expected: all passed

- [ ] **Step 5: Lint + typecheck + commit**

```bash
cd gateway && ruff format src/gateway/opening_script.py tests/test_opening_script.py && ruff check src/gateway/opening_script.py tests/test_opening_script.py
PYTHONPATH=.:src python -m basedpyright src/gateway/opening_script.py
git add src/gateway/opening_script.py tests/test_opening_script.py
git commit -m "feat(chronicle): OpeningScript six-beat state machine + authored copy"
```

---

### Task 3: Forge module — construction compile + author + fallback (gateway)

**Files:**
- Create: `gateway/src/gateway/forge.py`
- Test: `gateway/tests/test_opening_forge.py`

**Interfaces:**
- Consumes: `HttpComprehensionClient.author_grammar(constructions: list[dict], profile: str | None) -> bool` (exists at `engine/src/memento/cxn/kernel_client.py` on canon; raises `ComprehendError` on failure). `LOOK_CONSTRUCTION` shows the dict shape.
- Produces (frozen):
  - `compile_move_construction(player_id: str, form_phrase: str) -> dict` — returns the author-grammar construction dict:
    `{"construct_id": f"player.{player_id[:12]}.move.v1", "name": <first word upper>, "predicate": "move", "lemmas": [<first word lower>], "roles": ["agent", "location"], "lexicon": [], "form": [{"role": "verb"}, {"role": "location", "connective": " "}]}`
  - `class ForgeResult(TypedDict): cxn_id: str; word: str; taught_by: str; fallback: bool`
  - `async forge_word(author_client, player_id: str, form_phrase: str, deed: str) -> ForgeResult` — validates (`deed == "move"`, phrase 1–40 chars, first word not in `{"look"}`), calls `author_client.author_grammar([construction], profile=player_id)`; on exception retries ONCE; on second failure authors the fallback GO construction (`compile_move_construction(player_id, "go")`, `fallback=True`) — and if even that raises, propagates.
  - `class ForgeError(ValueError)` for validation failures (message is player-safe).
- Note: `author_client` is duck-typed — anything with `async author_grammar(constructions, profile=None)`.

- [ ] **Step 1: Write the failing test**

```python
# gateway/tests/test_opening_forge.py
"""forge_word — construction compile, author call, retry + fallback grant."""

import pytest

from gateway.forge import ForgeError, compile_move_construction, forge_word


class RecordingAuthor:
    def __init__(self, fail_times: int = 0):
        self.calls: list[tuple[list[dict], str | None]] = []
        self._fail_times = fail_times

    async def author_grammar(self, constructions, profile=None):
        self.calls.append((constructions, profile))
        if len(self.calls) <= self._fail_times:
            raise RuntimeError("kernel down")
        return True


def test_compile_shape_mirrors_authored_move():
    c = compile_move_construction("abcdef123456789", "press on")
    assert c["construct_id"] == "player.abcdef123456.move.v1"
    assert c["name"] == "PRESS"
    assert c["predicate"] == "move"
    assert c["lemmas"] == ["press"]
    assert c["roles"] == ["agent", "location"]
    assert c["form"] == [{"role": "verb"}, {"role": "location", "connective": " "}]


@pytest.mark.asyncio
async def test_forge_word_authors_under_player_profile():
    author = RecordingAuthor()
    r = await forge_word(author, "player-1", "press on", "move")
    assert r["fallback"] is False
    assert r["word"] == "press on"
    assert author.calls[0][1] == "player-1"
    assert author.calls[0][0][0]["lemmas"] == ["press"]


@pytest.mark.asyncio
async def test_forge_word_retries_once_then_succeeds():
    author = RecordingAuthor(fail_times=1)
    r = await forge_word(author, "p", "crawl on", "move")
    assert r["fallback"] is False
    assert len(author.calls) == 2


@pytest.mark.asyncio
async def test_forge_word_falls_back_to_go_after_two_failures():
    author = RecordingAuthor(fail_times=2)
    r = await forge_word(author, "p", "press on", "move")
    assert r["fallback"] is True
    assert r["word"] == "go"
    assert author.calls[-1][0][0]["lemmas"] == ["go"]


@pytest.mark.asyncio
async def test_forge_word_validation():
    author = RecordingAuthor()
    with pytest.raises(ForgeError):
        await forge_word(author, "p", "", "move")
    with pytest.raises(ForgeError):
        await forge_word(author, "p", "x" * 41, "move")
    with pytest.raises(ForgeError):
        await forge_word(author, "p", "look sharp", "move")  # collides with LOOK
    with pytest.raises(ForgeError):
        await forge_word(author, "p", "press on", "dance")  # unknown deed
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd gateway && python -m pytest tests/test_opening_forge.py -q`
Expected: FAIL (`No module named 'gateway.forge'`)

(If `pytest.mark.asyncio` errors: the gateway suite already uses async tests — match whatever marker/config `gateway/tests/test_opening_player_scene.py` uses, e.g. `anyio` or asyncio_mode=auto, and adjust decorators accordingly.)

- [ ] **Step 3: Write the implementation**

```python
# gateway/src/gateway/forge.py
"""forge_word — compile + author a player's own MOVE-predicate construction.

The forged construction mirrors the kernel's proven authored-MOVE shape
(memory_kernel tests/integration/test_game_grammar_comprehend.py):
verb lemma + location role with a space connective, predicate "move".
Authored under profile=player_id so the player's comprehend sees it
(kernel keys grammar by (bonfire_id, profile)).
"""

from __future__ import annotations

from typing import TypedDict

from gateway.log import get_logger

logger = get_logger(__name__)

RESERVED_FIRST_WORDS = frozenset({"look"})
DEEDS = frozenset({"move"})
MAX_FORM_LEN = 40


class ForgeError(ValueError):
    """Player-safe validation failure (message shown in character)."""


class ForgeResult(TypedDict):
    cxn_id: str
    word: str
    taught_by: str
    fallback: bool


def compile_move_construction(player_id: str, form_phrase: str) -> dict:
    first = form_phrase.strip().split()[0].lower()
    return {
        "construct_id": f"player.{player_id[:12]}.move.v1",
        "name": first.upper(),
        "predicate": "move",
        "lemmas": [first],
        "roles": ["agent", "location"],
        "lexicon": [],
        "form": [{"role": "verb"}, {"role": "location", "connective": " "}],
    }


async def forge_word(
    author_client, player_id: str, form_phrase: str, deed: str
) -> ForgeResult:
    phrase = (form_phrase or "").strip()
    if not phrase or len(phrase) > MAX_FORM_LEN:
        raise ForgeError("The word slips. Say it again — short and plain.")
    if deed not in DEEDS:
        raise ForgeError("The road only knows one deed yet: moving on.")
    first = phrase.split()[0].lower()
    if first in RESERVED_FIRST_WORDS:
        raise ForgeError("That word is already bound to your eyes. Another.")

    construction = compile_move_construction(player_id, phrase)
    for attempt in (1, 2):
        try:
            await author_client.author_grammar([construction], profile=player_id)
            return ForgeResult(
                cxn_id=construction["construct_id"],
                word=phrase,
                taught_by="the adventurer",
                fallback=False,
            )
        except Exception:
            logger.warning(
                "forge author attempt %d failed for %s", attempt, player_id,
                exc_info=True,
            )

    # Fallback gift (spec §7): the adventurer gives his own word instead.
    fallback = compile_move_construction(player_id, "go")
    await author_client.author_grammar([fallback], profile=player_id)
    return ForgeResult(
        cxn_id=fallback["construct_id"], word="go",
        taught_by="the adventurer", fallback=True,
    )
```

- [ ] **Step 4: Run tests to verify pass**

Run: `cd gateway && python -m pytest tests/test_opening_forge.py -q`
Expected: 6 passed

- [ ] **Step 5: Lint + typecheck + commit**

```bash
cd gateway && ruff format src/gateway/forge.py tests/test_opening_forge.py && ruff check src/gateway/forge.py tests/test_opening_forge.py
PYTHONPATH=.:src python -m basedpyright src/gateway/forge.py
git add src/gateway/forge.py tests/test_opening_forge.py
git commit -m "feat(chronicle): forge_word — player MOVE construction author + fallback"
```

---

### Task 4: Routes — passages on /act, new /comprehend, /forge, /chronicle

**Files:**
- Modify: `gateway/src/gateway/routes/opening.py`
- Test: `gateway/tests/test_opening_comprehend_route.py`, `gateway/tests/test_opening_chronicle_route.py`, extend `gateway/tests/test_opening_forge.py` (route section)

**Interfaces:**
- Consumes: Tasks 1–3 (`composer`, `OpeningScript`, `forge_word`, `ForgeError`); existing `opening_registry`, `opening_repos`, `build_comprehension()`; `TurnRouter.handle(text, actor_id) -> TurnOutcome` (`status: "executed"|"narrated"|"clarify"`, optional `narration`, `won`, `reason`); `TurnRouter._comprehension` for dry-run reuse — instead store the comprehension client per player: new module dict `opening_comprehension: dict[str, object]`.
- Produces (frozen HTTP contracts, spec §6):
  - `/opening/start` response gains `"passages": [<passage dict>...]` (script.start_passages) — existing fields unchanged. New module dicts: `opening_scripts: dict[str, OpeningScript]`, `opening_comprehension: dict[str, object]`.
  - `/opening/act` response: `{**turn_outcome_fields, "passages": [...]}`; clarify with `reason == "no_match"` → `script.on_miss` passages; other clarify reasons → a single `ghost` passage with the clarify message as margin; `executed` → `script.on_executed`; `narrated` → `script.on_narrated`; `won` → append `script.on_won` passages; win no longer drops `composer` log (chronicle survives; drop registry only).
  - `POST /opening/comprehend` `{player_id, text}` → `{"matched": bool, "cxn_id": str, "predicate": str, "bound_ranges": [{"start": int, "end": int, "role": str}], "guards_precheck": []}`. Dry-run: uses `opening_comprehension[player_id]`, writes NOTHING (no composer, no TxLog). 404 if unknown player. `bound_ranges` computed by `_map_ranges(text, roles)` (case-insensitive first occurrence, searching left-to-right in role order; unmapped fillers skipped).
  - `POST /opening/forge` `{player_id, form: str, deed: str}` → `{"cxn_id", "word", "taught_by", "fallback", "passages": [...]}` (script.on_forged). 404 unknown player; 400 with `{"detail": <player-safe msg>}` on `ForgeError`; 409 if `not script.forge_pending()`.
  - `GET /opening/chronicle/{player_id}` → `{"passages": [...]}` — full composer log (survives win).
- `_map_ranges` is a module function in `routes/opening.py`:

```python
def _map_ranges(text: str, roles: list[dict]) -> list[dict]:
    """Map role fillers to char offsets. First occurrence, left-to-right,
    resuming after the previous match so repeated substrings map in order."""
    ranges: list[dict] = []
    cursor = 0
    lower = text.lower()
    for r in roles:
        filler = (r.get("filler") or "").lower()
        if not filler:
            continue
        idx = lower.find(filler, cursor)
        if idx < 0:
            idx = lower.find(filler)  # fall back to anywhere
            if idx < 0:
                continue
        ranges.append({"start": idx, "end": idx + len(filler), "role": r.get("role", "")})
        cursor = idx + len(filler)
    return ranges
```

- [ ] **Step 1: Write the failing tests**

```python
# gateway/tests/test_opening_comprehend_route.py
"""Dry-run comprehend route — annotations without side effects."""

import pytest
from fastapi.testclient import TestClient

from gateway.routes import opening as opening_mod
from gateway.routes.opening import _map_ranges


def test_map_ranges_orders_and_repeats():
    text = "take the blade and the blade again"
    roles = [{"role": "theme", "filler": "the blade"},
             {"role": "extra", "filler": "the blade"}]
    r = _map_ranges(text, roles)
    assert r[0]["start"] == 5 and r[0]["end"] == 14
    assert r[1]["start"] > r[0]["start"]


def test_map_ranges_skips_unmappable():
    assert _map_ranges("go on", [{"role": "x", "filler": "zzz"}]) == []


@pytest.fixture()
def client(monkeypatch):
    # Build the app exactly the way existing opening tests do — copy the
    # fixture pattern from gateway/tests/test_opening_routes.py (fakes for
    # projection/mirror/memory/comprehension) and return its TestClient.
    from gateway.tests_support_opening import make_opening_test_client  # see Step 3b
    return make_opening_test_client(monkeypatch)


def test_comprehend_is_dry_and_shapes_response(client):
    start = client.post("/api/opening/start", json={
        "player_name": "tester",
        "wallet_address": "0x" + "0" * 40,
    }).json()
    pid = start["player_id"]
    before = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]

    resp = client.post("/api/opening/comprehend", json={"player_id": pid, "text": "look"})
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"matched", "cxn_id", "predicate", "bound_ranges", "guards_precheck"}

    after = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    assert len(after) == len(before)  # zero passages/log writes


def test_comprehend_unknown_player_404(client):
    assert client.post(
        "/api/opening/comprehend", json={"player_id": "nope", "text": "look"}
    ).status_code == 404
```

```python
# gateway/tests/test_opening_chronicle_route.py
"""Chronicle replay route + /act passage composition."""

import pytest


@pytest.fixture()
def client(monkeypatch):
    from gateway.tests_support_opening import make_opening_test_client
    return make_opening_test_client(monkeypatch)


def test_start_returns_passages_and_chronicle_replays_them(client):
    start = client.post("/api/opening/start", json={
        "player_name": "tester", "wallet_address": "0x" + "0" * 40,
    }).json()
    assert start["passages"], "start must return beat-1 passages"
    pid = start["player_id"]
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    assert replay == start["passages"]


def test_miss_act_composes_ghost_and_forge_prompt(client):
    start = client.post("/api/opening/start", json={
        "player_name": "tester", "wallet_address": "0x" + "0" * 40,
    }).json()
    pid = start["player_id"]
    r = client.post("/api/opening/act", json={"player_id": pid, "text": "gibberish word"}).json()
    kinds = [p["kind"] for p in r["passages"]]
    assert kinds[0] == "ghost"
    assert "forge_prompt" in kinds
    # replay includes start + act passages, seq strictly increasing
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    seqs = [p["seq"] for p in replay]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd gateway && python -m pytest tests/test_opening_comprehend_route.py tests/test_opening_chronicle_route.py -q`
Expected: FAIL (missing `_map_ranges`, `tests_support_opening`, routes)

- [ ] **Step 3a: Read the existing test fixture pattern**

Read `gateway/tests/test_opening_routes.py` and copy its app/DI-fake construction into a shared helper `gateway/src/gateway/tests_support_opening.py` (exported as `make_opening_test_client(monkeypatch)`); it must monkeypatch `opening_mod.build_projection/build_mirror/build_memory/build_comprehension` with the same fakes that file already uses, and disable the persona/scene best-effort hooks (monkeypatch `opening_mod._open_player_scene` and `opening_mod._seed_player_into_cxn_repo` to async no-ops, and ensure `request.app.state.cxn_repo` is absent). The canned `FakeComprehensionClient` must map: `"look"` → matched look frame, `"go on"` → matched move frame with role location="on", everything else → unmatched.

- [ ] **Step 3b: Implement the route changes in `routes/opening.py`**

Add imports and registries near the existing ones:

```python
from gateway.forge import ForgeError, forge_word
from gateway.opening_script import ADVENTURER, OpeningScript
from gateway.passages import composer

opening_scripts: dict[str, OpeningScript] = {}
opening_comprehension: dict[str, object] = {}
```

In `start_opening`, after step 7 (`opening_registry[player_uuid] = turn_router`):

```python
    opening_comprehension[player_uuid] = comprehension
    script = OpeningScript(composer, player_uuid)
    opening_scripts[player_uuid] = script
```

And in the response construction (step 8), compose beat-1 passages and include them:

```python
    start_passages = script.start_passages(
        OPENING_EPIGRAPH, manifest.name, manifest.description
    )
    return StartOpeningResponse(
        ...existing fields...,
        passages=[p.to_dict() for p in start_passages],
    )
```

(`StartOpeningResponse` gains `passages: list[dict] = []`.)

Rewrite `act_opening`'s tail (after `outcome = await turn_router.handle(...)`, keeping the persona best-effort block as-is) to compose passages:

```python
    script = opening_scripts.get(req.player_id)
    passages: list = []
    if script is not None:
        status = outcome.get("status")
        if status == "clarify" and outcome.get("reason") == "no_match":
            passages = script.on_miss(req.text)
        elif status == "clarify":
            passages = [
                composer.next(
                    req.player_id, "ghost", req.text, "you",
                    margin=str(outcome.get("message") or "nothing binds"),
                )
            ]
        elif status == "narrated":
            passages = script.on_narrated(
                str(outcome.get("narration") or ""),
                activation_id="", cxn_name="LOOK",
            )
        elif status == "executed":
            passages = script.on_executed(
                str(outcome.get("narration") or "You move."),
                activation_id="", tx_id="", cxn_name="MOVE",
                margin_receipt="move · committed",
            )
        if outcome.get("won"):
            passages = list(passages) + script.on_won(
                str(outcome.get("narration") or "The road goes on, into the dark.")
            )

    if outcome.get("won"):
        opening_registry.pop(req.player_id, None)
        opening_repos.pop(req.player_id, None)
        # NOTE: composer log + script intentionally survive the win so
        # GET /opening/chronicle can replay the sealed chapter.

    result = dict(outcome)
    result["passages"] = [p.to_dict() for p in passages]
    return result
```

Add the three new routes at the bottom:

```python
class ComprehendRequest(BaseModel):
    player_id: str = Field(..., min_length=1, max_length=64)
    text: str = Field(..., min_length=1, max_length=500)


@router.post("/opening/comprehend")
async def comprehend_opening(req: ComprehendRequest) -> dict:
    """Dry-run comprehension for the writing edge — NO side effects (spec §6.1)."""
    client = opening_comprehension.get(req.player_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Opening session not found.")
    try:
        frame = await client.comprehend(req.text, req.player_id)  # type: ignore[attr-defined]
    except Exception:
        logger.warning("dry-run comprehend failed (non-fatal)", exc_info=True)
        return {
            "matched": False, "cxn_id": "", "predicate": "",
            "bound_ranges": [], "guards_precheck": [],
        }
    roles = [dict(r) for r in (frame.get("roles") or [])]
    return {
        "matched": bool(frame.get("matched")),
        "cxn_id": "",
        "predicate": str(frame.get("predicate") or ""),
        "bound_ranges": _map_ranges(req.text, roles),
        "guards_precheck": [],
    }


class ForgeRequest(BaseModel):
    player_id: str = Field(..., min_length=1, max_length=64)
    form: str = Field(..., min_length=1, max_length=40)
    deed: str = Field(..., min_length=1, max_length=20)


@router.post("/opening/forge")
async def forge_opening(req: ForgeRequest) -> dict:
    """Forge the player's own construction (spec §6.4, beats 4–5)."""
    script = opening_scripts.get(req.player_id)
    if script is None:
        raise HTTPException(status_code=404, detail="Opening session not found.")
    if not script.forge_pending():
        raise HTTPException(status_code=409, detail="No word is being forged.")
    author = opening_comprehension.get(req.player_id)
    if author is None or not hasattr(author, "author_grammar"):
        raise HTTPException(status_code=503, detail="The forge is cold.")
    try:
        result = await forge_word(author, req.player_id, req.form, req.deed)
    except ForgeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    passages = script.on_forged(result["word"], result["taught_by"])
    return {**result, "passages": [p.to_dict() for p in passages]}


@router.get("/opening/chronicle/{player_id}")
async def chronicle_opening(player_id: str) -> dict:
    """Replay the full passage log (spec §6.5). Survives the win."""
    return {"passages": [p.to_dict() for p in composer.log(player_id)]}
```

Extend the fake comprehension in `tests_support_opening.py` with a recording `author_grammar(constructions, profile=None)` that, after being called, adds `"{lemma} on"` → matched move frame (so the six-beat e2e in Task 5 can escape with the forged word).

- [ ] **Step 4: Run tests**

Run: `cd gateway && python -m pytest tests/test_opening_comprehend_route.py tests/test_opening_chronicle_route.py tests/test_opening_forge.py tests/test_opening_routes.py -q`
Expected: all passed (existing `test_opening_routes.py` must stay green — `/act` keeps all its old fields).

- [ ] **Step 5: Lint + typecheck + commit**

```bash
cd gateway && ruff format src/gateway/routes/opening.py src/gateway/tests_support_opening.py tests/test_opening_comprehend_route.py tests/test_opening_chronicle_route.py && ruff check <same files>
PYTHONPATH=.:src python -m basedpyright src/gateway/routes/opening.py src/gateway/forge.py
git add src/gateway/routes/opening.py src/gateway/tests_support_opening.py tests/test_opening_comprehend_route.py tests/test_opening_chronicle_route.py tests/test_opening_forge.py
git commit -m "feat(chronicle): passage-composed /act + /comprehend + /forge + /chronicle routes"
```

---

### Task 5: Six-beat e2e (gateway)

**Files:**
- Test: `gateway/tests/test_opening_sixbeat_e2e.py`

**Interfaces:** Consumes Task 4's routes + `tests_support_opening.make_opening_test_client`.

- [ ] **Step 1: Write the arc test**

```python
# gateway/tests/test_opening_sixbeat_e2e.py
"""The full six-beat Chronicle arc through the HTTP surface (spec §3, §8)."""

import pytest


@pytest.fixture()
def client(monkeypatch):
    from gateway.tests_support_opening import make_opening_test_client
    return make_opening_test_client(monkeypatch)


def test_six_beat_arc(client):
    # Beat 1 — wake
    start = client.post("/api/opening/start", json={
        "player_name": "tester", "wallet_address": "0x" + "0" * 40,
    }).json()
    pid = start["player_id"]
    assert any(p["margin"] == "before you" for p in start["passages"])

    # Beat 2 — look binds (canned frame) and narrates
    r_look = client.post("/api/opening/act", json={"player_id": pid, "text": "look"}).json()
    assert r_look["status"] == "narrated"
    assert any(p["kind"] == "receipt" for p in r_look["passages"])

    # Beat 3 — the word you don't have (miss stays in character)
    r_miss = client.post("/api/opening/act", json={"player_id": pid, "text": "press on"}).json()
    kinds = [p["kind"] for p in r_miss["passages"]]
    assert kinds[0] == "ghost" and "forge_prompt" in kinds

    # Beat 5 — forge "press on"
    r_forge = client.post("/api/opening/forge", json={
        "player_id": pid, "form": "press on", "deed": "move",
    }).json()
    assert r_forge["fallback"] is False and r_forge["word"] == "press on"

    # Forge twice → 409 (no longer pending)
    assert client.post("/api/opening/forge", json={
        "player_id": pid, "form": "again", "deed": "move",
    }).status_code == 409

    # Beat 6 — the same utterance now executes and wins
    r_win = client.post("/api/opening/act", json={"player_id": pid, "text": "press on"}).json()
    assert r_win.get("won") is True
    assert r_win["passages"][-1]["kind"] == "seal"
    assert "1 word forged" in r_win["passages"][-1]["body"]

    # Replay reconstructs everything, seq-strict
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    seqs = [p["seq"] for p in replay]
    assert seqs == list(range(1, len(seqs) + 1))
    all_from_responses = (
        start["passages"] + r_look["passages"] + r_miss["passages"]
        + r_forge["passages"] + r_win["passages"]
    )
    assert replay == all_from_responses


def test_forge_fallback_arc(client, monkeypatch):
    """When authoring fails twice, the adventurer gives 'go' instead."""
    start = client.post("/api/opening/start", json={
        "player_name": "tester", "wallet_address": "0x" + "0" * 40,
    }).json()
    pid = start["player_id"]
    client.post("/api/opening/act", json={"player_id": pid, "text": "press on"})

    from gateway.routes import opening as opening_mod
    author = opening_mod.opening_comprehension[pid]
    calls = {"n": 0}
    real = author.author_grammar

    async def flaky(constructions, profile=None):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise RuntimeError("kernel down")
        return await real(constructions, profile=profile)

    monkeypatch.setattr(author, "author_grammar", flaky)
    r = client.post("/api/opening/forge", json={
        "player_id": pid, "form": "press on", "deed": "move",
    }).json()
    assert r["fallback"] is True and r["word"] == "go"
```

- [ ] **Step 2: Run to verify the arc**

Run: `cd gateway && python -m pytest tests/test_opening_sixbeat_e2e.py -q`
Expected: 2 passed. If the miss/forge/win flow breaks, fix the Task 4 wiring (this test is the acceptance gate for the server half).

- [ ] **Step 3: Full gateway suite + commit**

```bash
cd gateway && python -m pytest -q 2>&1 | tail -3
git add tests/test_opening_sixbeat_e2e.py
git commit -m "test(chronicle): six-beat arc e2e + forge fallback arc"
```

---

### Task 6: Client passage types + ChronicleStore reducer

**Files:**
- Create: `client/src/chronicle/passages.ts`, `client/src/chronicle/store.ts`
- Test: `client/src/chronicle/store.test.ts`

**Interfaces:**
- Consumes: nothing.
- Produces (frozen):

```typescript
// passages.ts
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
```

```typescript
// store.ts
export interface ChronicleState {
  passages: Passage[];                      // seq-ascending, unique seq
  figures: Map<string, FigureRef & { body: string }>;  // by figure_id, latest revision
  lexicon: LexiconWord[];
  sealed: boolean;
  forgePending: boolean;
}
export type ChronicleAction =
  | { type: "passages"; passages: Passage[] }
  | { type: "lexicon_add"; word: string; taughtBy?: string }
  | { type: "lexicon_bump"; word: string };   // grade +1 (max 3)
export function initialState(): ChronicleState;
export function reduce(state: ChronicleState, action: ChronicleAction): ChronicleState;
```

Reducer rules: `passages` action inserts by seq (dedupe on seq — spec D6), re-sorts ascending; a `figure` passage upserts `figures` keyed `figure.figure_id` keeping the highest `revision` (spec D2); a `seal` passage sets `sealed=true`; a `forge_prompt` sets `forgePending=true`; a passage whose margin starts with `"◈ word forged"` sets `forgePending=false`. Pure function; never mutates input state.

- [ ] **Step 1: Write the failing test**

```typescript
// client/src/chronicle/store.test.ts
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
});
```

- [ ] **Step 2: Run to verify fail**

Run: `cd client && bun test src/chronicle/store.test.ts`
Expected: FAIL (modules missing)

- [ ] **Step 3: Implement `passages.ts` (types above, verbatim) and `store.ts`**

```typescript
// client/src/chronicle/store.ts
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
  | { type: "lexicon_add"; word: string; taughtBy?: string }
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
        { word: action.word, grade: 1 as const, taughtBy: action.taughtBy, isNew: true },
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
    if (p.margin?.startsWith("◈ word forged")) forgePending = false;
  }
  return { passages, figures, lexicon: state.lexicon, sealed, forgePending };
}
```

- [ ] **Step 4: Run tests**

Run: `cd client && bun test src/chronicle/store.test.ts`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/passages.ts client/src/chronicle/store.ts client/src/chronicle/store.test.ts
git commit -m "feat(chronicle-client): passage types + seq-idempotent ChronicleStore reducer"
```

---

### Task 7: WS→passage adapter (client)

**Files:**
- Create: `client/src/chronicle/ws-to-passage.ts`
- Test: `client/src/chronicle/ws-to-passage.test.ts`

**Interfaces:**
- Consumes: Task 6 types; existing WS shapes (`client/src/types/ws-messages.ts`): `tool_event` (`{tool, npc?, summary}`), `cxn_fired` (`{cxn, construct_id?, actor_id?}`), `room_draw` (`{kind, entity?: {uuid, name}}` — see `opening-ws.ts` on canon).
- Produces (frozen): `wsToActions(msg: Record<string, unknown>, nextClientSeq: () => number) => ChronicleAction[]`.
  - WS passages are client-local (not in the server chronicle log): they get seq from `nextClientSeq()`, which the shell implements as `serverMaxSeq + 10_000 + counter` so they never collide with server seq (documented limitation: WS passages are not replayed by `GET /chronicle`; acceptable in v1 because persona beats are additive flavor — spec §6.5 note).
  - `tool_event` with `tool === "mm_npc_response"` and non-empty `npc` → one `speech` passage (author = npc, body = summary).
  - `cxn_fired` → one `receipt` passage (body `◇ caught: <cxn>`, author = actor_id or "world").
  - `room_draw` with `kind === "revealed"` and entity name → `passages` action containing a `figure` passage for `figure_id: "fig-room"`, `renderer: "room-map"`, `revision = nextClientSeq()` value, body = `entity.name` (the layout task renders room figures from accumulated reveals — see Task 8 note).
  - anything else → `[]`.

- [ ] **Step 1: Write the failing test**

```typescript
// client/src/chronicle/ws-to-passage.test.ts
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
```

- [ ] **Step 2: Run to verify fail** — `cd client && bun test src/chronicle/ws-to-passage.test.ts` → FAIL

- [ ] **Step 3: Implement**

```typescript
// client/src/chronicle/ws-to-passage.ts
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
```

- [ ] **Step 4: Run tests** — `cd client && bun test src/chronicle/` → all passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/ws-to-passage.ts client/src/chronicle/ws-to-passage.test.ts
git commit -m "feat(chronicle-client): WS→passage adapter for persona beats"
```

---

### Task 8: Pretext layout — passages → positioned manuscript (client)

**Files:**
- Create: `client/src/chronicle/layout.ts`
- Test: `client/src/chronicle/layout.test.ts`

**Interfaces:**
- Consumes: Task 6 `Passage`; `@chenglou/pretext` `prepareWithSegments(text, font)` + `layoutNextLine(prepared, cursor, maxWidth)` (exact usage pattern: `client/src/ui/typewriter.ts:36-45`).
- Produces (frozen):

```typescript
export interface LaidLine {
  text: string; x: number; y: number;        // px, top-left of baseline box
  passageSeq: number; kind: Passage["kind"]; author: string;
}
export interface LaidMargin { text: string; y: number; passageSeq: number; }
export interface ChronicleLayout {
  lines: LaidLine[]; margins: LaidMargin[]; height: number; lineHeight: number;
}
export interface LayoutOpts {
  width: number;                 // total px width
  marginWidth: number;           // px reserved for the gutter (default 140)
  font: string;                  // e.g. '13px "Courier New", monospace'
  lineHeight: number;            // px, e.g. 20
  measure?: (text: string, font: string, maxWidth: number) => string[];
  // ^ injectable line-breaker for tests; default impl uses Pretext.
}
export function layoutChronicle(passages: Passage[], opts: LayoutOpts): ChronicleLayout;
```

Rules: passages laid top-to-bottom in array order; body text wrapped to `width - marginWidth - 16` px; each passage's margin string becomes one `LaidMargin` at the passage's first line y; `figure` passages are laid as pre-formatted lines (split on `\n`, no wrapping); one blank line (lineHeight px) between passages; deterministic pure function of `(passages, opts)`.

- [ ] **Step 1: Write the failing test** (uses the injectable `measure` so tests don't need canvas/fonts)

```typescript
// client/src/chronicle/layout.test.ts
import { describe, expect, test } from "bun:test";
import type { Passage } from "./passages";
import { layoutChronicle } from "./layout";

// fake measurer: wraps every 10 chars
const measure = (text: string): string[] => {
  const out: string[] = [];
  for (let i = 0; i < text.length; i += 10) out.push(text.slice(i, i + 10));
  return out.length ? out : [""];
};

const opts = { width: 640, marginWidth: 140, font: "13px monospace", lineHeight: 20, measure };

const p = (seq: number, body: string, kind: Passage["kind"] = "prose", margin = ""): Passage =>
  ({ kind, body, author: "director", seq, margin });

describe("layoutChronicle", () => {
  test("is a pure deterministic function of passages+opts", () => {
    const ps = [p(1, "abcdefghijklmnop"), p(2, "short", "speech", "the adventurer")];
    const a = layoutChronicle(ps, opts);
    const b = layoutChronicle(ps, opts);
    expect(a).toEqual(b);
  });

  test("wraps body lines and stacks passages with a blank line between", () => {
    const l = layoutChronicle([p(1, "abcdefghijklmnop"), p(2, "xyz")], opts);
    // passage 1 → 2 lines, blank, passage 2 → 1 line
    expect(l.lines.map((x) => x.text)).toEqual(["abcdefghij", "klmnop", "xyz"]);
    expect(l.lines[2].y).toBe(l.lines[1].y + 2 * opts.lineHeight);
    expect(l.height).toBe(l.lines[2].y + opts.lineHeight);
  });

  test("margins hang at the passage's first line", () => {
    const l = layoutChronicle([p(1, "abcdefghijklmnop", "prose", "before you")], opts);
    expect(l.margins).toEqual([{ text: "before you", y: l.lines[0].y, passageSeq: 1 }]);
  });

  test("figures are pre-formatted, not wrapped", () => {
    const fig = p(1, "┌───┐\n│ @ │\n└───┘", "figure", "fig. 1");
    const l = layoutChronicle([fig], opts);
    expect(l.lines.map((x) => x.text)).toEqual(["┌───┐", "│ @ │", "└───┘"]);
  });

  test("lines carry provenance for hit-testing", () => {
    const l = layoutChronicle([p(7, "abc", "ghost")], opts);
    expect(l.lines[0]).toMatchObject({ passageSeq: 7, kind: "ghost" });
  });
});
```

- [ ] **Step 2: Run to verify fail** — `cd client && bun test src/chronicle/layout.test.ts` → FAIL

- [ ] **Step 3: Implement**

```typescript
// client/src/chronicle/layout.ts
/** Pure manuscript layout: passages → positioned lines (spec §5, D1).
 * Rendering is a separate concern (render.ts). The default measurer uses
 * Pretext; tests inject a fake to stay canvas-free. */
import { prepareWithSegments, layoutNextLine, type LayoutCursor } from "@chenglou/pretext";
import type { Passage } from "./passages";

export interface LaidLine {
  text: string; x: number; y: number;
  passageSeq: number; kind: Passage["kind"]; author: string;
}
export interface LaidMargin { text: string; y: number; passageSeq: number; }
export interface ChronicleLayout {
  lines: LaidLine[]; margins: LaidMargin[]; height: number; lineHeight: number;
}
export interface LayoutOpts {
  width: number; marginWidth: number; font: string; lineHeight: number;
  measure?: (text: string, font: string, maxWidth: number) => string[];
}

function pretextMeasure(text: string, font: string, maxWidth: number): string[] {
  const prepared = prepareWithSegments(text, font);
  const lines: string[] = [];
  let cursor: LayoutCursor = { segmentIndex: 0, graphemeIndex: 0 };
  while (true) {
    const line = layoutNextLine(prepared, cursor, maxWidth);
    if (!line) break;
    lines.push(line.text);
    cursor = line.end;
  }
  return lines.length ? lines : [""];
}

export function layoutChronicle(passages: Passage[], opts: LayoutOpts): ChronicleLayout {
  const measure = opts.measure ?? pretextMeasure;
  const bodyX = opts.marginWidth + 16;
  const bodyWidth = opts.width - bodyX;
  const lines: LaidLine[] = [];
  const margins: LaidMargin[] = [];
  let y = 0;

  for (const p of passages) {
    const textLines =
      p.kind === "figure" ? p.body.split("\n") : measure(p.body, opts.font, bodyWidth);
    if (p.margin) margins.push({ text: p.margin, y, passageSeq: p.seq });
    for (const t of textLines) {
      lines.push({ text: t, x: bodyX, y, passageSeq: p.seq, kind: p.kind, author: p.author });
      y += opts.lineHeight;
    }
    y += opts.lineHeight; // blank line between passages
  }
  return { lines, margins, height: y, lineHeight: opts.lineHeight };
}
```

(Note: `height` after the loop includes the trailing blank; the test asserts `height === lastLine.y + lineHeight` — with one trailing blank per passage the final `y` is `lastLine.y + 2*lineHeight`. Make the test's arithmetic authoritative: subtract the final blank before returning — `return { lines, margins, height: y - opts.lineHeight, lineHeight: opts.lineHeight }` when `passages.length > 0`, else height 0.)

- [ ] **Step 4: Run tests** — `cd client && bun test src/chronicle/layout.test.ts` → 5 passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/layout.ts client/src/chronicle/layout.test.ts
git commit -m "feat(chronicle-client): pure Pretext manuscript layout with margin gutter"
```

---

### Task 9: Canvas renderer + ink-weight styles (client)

**Files:**
- Create: `client/src/chronicle/render.ts`
- Test: `client/src/chronicle/render.test.ts`

**Interfaces:**
- Consumes: Task 8 `ChronicleLayout`; Task 6 `LexiconWord`.
- Produces (frozen):
  - `export const PALETTE = { bg: "#0a0a0f", prose: "#c8c8d4", speech: "#d4a574", receipt: "#c8c8d4", receiptMargin: "#6d5a9e", ghost: "#8a7070", seal: "#55556a", forge_prompt: "#d4a574", figure: "#50c8c8", margin: "#6d5a9e", machinery: "#9a7fd6", gradeColors: ["#3d3a52", "#6a5f8a", "#b0a0d8", "#efe8ff"] } as const;`
  - `styleFor(kind: Passage["kind"], lens: boolean): { color: string; alpha: number }` — ghost gets alpha 0.55; others 1.0; when `lens === false`, receipt margins are hidden by `marginVisible()`.
  - `marginVisible(marginText: string, lens: boolean): boolean` — attribution margins (no "·" separator) always visible; receipt-style margins (contain "·") only when lens is on.
  - `drawChronicle(ctx: CanvasRenderingContext2D, layout: ChronicleLayout, opts: { font: string; scrollY: number; lens: boolean; height: number }): void` — clears bg, draws visible lines/margins offset by scrollY (simple virtualization: skip lines outside `[scrollY - lineHeight, scrollY + height]`).
  - `drawLexicon(ctx, words: LexiconWord[], opts: { font: string; y: number; width: number }): void` — one strip line: `your words · ` then each word in `gradeColors[grade]`, `← forged` marker when `isNew`.
- Test the pure parts (`styleFor`, `marginVisible`) — canvas drawing itself is covered by the shell smoke in Task 12.

- [ ] **Step 1: Write the failing test**

```typescript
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
```

- [ ] **Step 2: Run to verify fail** — `cd client && bun test src/chronicle/render.test.ts` → FAIL

- [ ] **Step 3: Implement**

```typescript
// client/src/chronicle/render.ts
/** Canvas draw of a ChronicleLayout. The lens (spec D3) is a margin density
 * flag: attribution margins always show; receipt margins (contain "·") only
 * with the lens on. */
import type { Passage } from "./passages";
import type { LexiconWord } from "./passages";
import type { ChronicleLayout } from "./layout";

export const PALETTE = {
  bg: "#0a0a0f",
  prose: "#c8c8d4",
  speech: "#d4a574",
  receipt: "#c8c8d4",
  ghost: "#8a7070",
  seal: "#55556a",
  forge_prompt: "#d4a574",
  figure: "#50c8c8",
  margin: "#6d5a9e",
  machinery: "#9a7fd6",
  gradeColors: ["#3d3a52", "#6a5f8a", "#b0a0d8", "#efe8ff"],
} as const;

export function styleFor(
  kind: Passage["kind"], _lens: boolean,
): { color: string; alpha: number } {
  const color =
    kind === "speech" ? PALETTE.speech
    : kind === "ghost" ? PALETTE.ghost
    : kind === "seal" ? PALETTE.seal
    : kind === "forge_prompt" ? PALETTE.forge_prompt
    : kind === "figure" ? PALETTE.figure
    : PALETTE.prose;
  return { color, alpha: kind === "ghost" ? 0.55 : 1 };
}

export function marginVisible(marginText: string, lens: boolean): boolean {
  if (lens) return true;
  return !marginText.includes("·");
}

export function drawChronicle(
  ctx: CanvasRenderingContext2D,
  layout: ChronicleLayout,
  opts: { font: string; scrollY: number; lens: boolean; height: number },
): void {
  ctx.fillStyle = PALETTE.bg;
  ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  ctx.font = opts.font;
  ctx.textBaseline = "top";
  const top = opts.scrollY - layout.lineHeight;
  const bottom = opts.scrollY + opts.height;
  for (const line of layout.lines) {
    if (line.y < top || line.y > bottom) continue;
    const { color, alpha } = styleFor(line.kind, opts.lens);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.fillText(line.text, line.x, line.y - opts.scrollY);
  }
  ctx.globalAlpha = 1;
  ctx.fillStyle = PALETTE.margin;
  for (const m of layout.margins) {
    if (m.y < top || m.y > bottom) continue;
    if (!marginVisible(m.text, opts.lens)) continue;
    ctx.fillText(m.text, 8, m.y - opts.scrollY);
  }
}

export function drawLexicon(
  ctx: CanvasRenderingContext2D,
  words: LexiconWord[],
  opts: { font: string; y: number; width: number },
): void {
  ctx.font = opts.font;
  ctx.textBaseline = "top";
  let x = 8;
  ctx.fillStyle = PALETTE.seal;
  const label = "your words · ";
  ctx.fillText(label, x, opts.y);
  x += ctx.measureText(label).width;
  for (const w of words) {
    ctx.fillStyle = PALETTE.gradeColors[w.grade];
    const chunk = w.isNew ? `${w.word} ← forged  ` : `${w.word}  `;
    ctx.fillText(chunk, x, opts.y);
    x += ctx.measureText(chunk).width;
    if (x > opts.width - 40) break;
  }
}
```

- [ ] **Step 4: Run tests** — `cd client && bun test src/chronicle/render.test.ts` → 2 passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/render.ts client/src/chronicle/render.test.ts
git commit -m "feat(chronicle-client): canvas renderer with lens margin gating + lexicon strip"
```

---

### Task 10: WritingEdge — debounced dry-run + bind ranges + forge mode (client)

**Files:**
- Create: `client/src/chronicle/writing-edge.ts`
- Test: `client/src/chronicle/writing-edge.test.ts`

**Interfaces:**
- Consumes: `/api/opening/comprehend` contract (Task 4).
- Produces (frozen):

```typescript
export interface ComprehendResult {
  matched: boolean; predicate: string;
  bound_ranges: { start: number; end: number; role: string }[];
}
export interface EdgeState {
  text: string;
  annotation: ComprehendResult | null;   // stale-guarded: only latest text's result
  mode: "write" | "forge_form" | "forge_deed";
  forgeForm: string;                     // captured answer 1
}
export class WritingEdge {
  constructor(opts: {
    comprehend: (text: string) => Promise<ComprehendResult>;
    debounceMs?: number;                 // default 150
    now?: () => number;                  // injectable clock (tests)
    schedule?: (fn: () => void, ms: number) => () => void; // injectable timer, returns cancel
  });
  state(): EdgeState;
  setMode(mode: EdgeState["mode"]): void;
  onInput(text: string): void;           // debounces; annotates only in "write" mode
  /** Enter pressed. Returns what the shell should do. */
  submit(): { action: "act"; text: string }
        | { action: "forge_form"; form: string }
        | { action: "forge"; form: string; deed: "move" }
        | { action: "none" };
  onChange(cb: () => void): void;
}
```

Behavior: `onInput` stores text, cancels pending timer, schedules comprehend after debounce; the response is applied ONLY if `state.text` still equals the request's text (sequence-abandon, spec §7); comprehend rejections clear annotation silently. `submit()` in `write` mode returns `{action:"act"}` and clears text; in `forge_form` captures the form and flips to `forge_deed`; in `forge_deed` any non-empty input returns `{action:"forge", form, deed:"move"}` and flips back to `write`.

- [ ] **Step 1: Write the failing test**

```typescript
// client/src/chronicle/writing-edge.test.ts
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
      return () => pending.splice(pending.indexOf(item), 1);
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
    await flush();
    edge.onInput("go on"); // newer text
    // simulate the OLD annotation arriving late: annotation must track latest text only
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
```

- [ ] **Step 2: Run to verify fail** — `cd client && bun test src/chronicle/writing-edge.test.ts` → FAIL

- [ ] **Step 3: Implement**

```typescript
// client/src/chronicle/writing-edge.ts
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
          if (this._state.text === requested) {   // sequence-abandon (spec §7)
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
      this._state.forgeForm = text;
      this.setMode("forge_deed");
      return { action: "forge_form", form: text };
    }
    if (this._state.mode === "forge_deed") {
      const form = this._state.forgeForm;
      this.setMode("write");
      return { action: "forge", form, deed: "move" };
    }
    this._state.text = "";
    this._state.annotation = null;
    this._notify();
    return { action: "act", text };
  }

  private _notify(): void { this._cb?.(); }
}
```

(Note on the stale test: because the fake schedule runs BOTH pending comprehends at flush, the "look" response arrives when `state.text === "go on"` and is dropped, then the "go on" response applies — exactly the abandon behavior under test.)

- [ ] **Step 4: Run tests** — `cd client && bun test src/chronicle/writing-edge.test.ts` → 5 passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/writing-edge.ts client/src/chronicle/writing-edge.test.ts
git commit -m "feat(chronicle-client): WritingEdge — debounced dry-run + forge dialogue"
```

---

### Task 11: Effects — dissolve + migrate interpolators (client)

**Files:**
- Create: `client/src/chronicle/effects.ts`
- Test: `client/src/chronicle/effects.test.ts`

**Interfaces:**
- Consumes: nothing (pure math).
- Produces (frozen):

```typescript
export interface Glyph { char: string; x: number; y: number; alpha: number; }
/** V1 vignette: glyphs drift up and fade. t in [0,1]. Deterministic —
 * per-glyph phase comes from the glyph index, not Math.random(). */
export function dissolveFrame(glyphs: Glyph[], t: number, driftPx?: number): Glyph[];
/** V2 vignette: glyphs fly from source rects to a destination baseline.
 * t in [0,1], ease-in-out cubic. */
export function migrateFrame(
  glyphs: Glyph[], dest: { x: number; y: number }, t: number,
): Glyph[];
export function easeInOutCubic(t: number): number;
```

- [ ] **Step 1: Write the failing test**

```typescript
// client/src/chronicle/effects.test.ts
import { describe, expect, test } from "bun:test";
import { dissolveFrame, easeInOutCubic, migrateFrame, type Glyph } from "./effects";

const g = (x: number, y: number): Glyph => ({ char: "a", x, y, alpha: 1 });

describe("effects interpolators", () => {
  test("dissolve: t=0 identity, t=1 faded and risen", () => {
    const start = [g(10, 100), g(20, 100)];
    expect(dissolveFrame(start, 0)).toEqual(start);
    const end = dissolveFrame(start, 1, 40);
    expect(end[0].alpha).toBe(0);
    expect(end[0].y).toBeLessThan(100 - 20); // rose at least half the drift
  });

  test("dissolve is deterministic (no randomness)", () => {
    const start = [g(10, 100), g(20, 100), g(30, 100)];
    expect(dissolveFrame(start, 0.5)).toEqual(dissolveFrame(start, 0.5));
    // glyphs get distinct phases so the scatter isn't uniform
    const mid = dissolveFrame(start, 0.5);
    expect(new Set(mid.map((x) => x.y)).size).toBeGreaterThan(1);
  });

  test("migrate: t=0 at source, t=1 packed at destination", () => {
    const start = [g(200, 400), g(210, 400)];
    const dest = { x: 8, y: 580 };
    expect(migrateFrame(start, dest, 0)).toEqual(start);
    const end = migrateFrame(start, dest, 1);
    expect(end[0]).toMatchObject({ x: 8, y: 580, alpha: 1 });
    expect(end[1].x).toBeGreaterThan(end[0].x); // preserves glyph order spacing
  });

  test("easing endpoints", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
  });
});
```

- [ ] **Step 2: Run to verify fail** — `cd client && bun test src/chronicle/effects.test.ts` → FAIL

- [ ] **Step 3: Implement**

```typescript
// client/src/chronicle/effects.ts
/** Pure per-glyph interpolators for the Pretext-native vignettes (spec §5).
 * Deterministic: phase from glyph index (Date/random are forbidden here so
 * frames are replayable in tests). The shell drives t from rAF timestamps. */

export interface Glyph { char: string; x: number; y: number; alpha: number; }

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

export function dissolveFrame(glyphs: Glyph[], t: number, driftPx = 40): Glyph[] {
  if (t <= 0) return glyphs.map((g) => ({ ...g }));
  const e = easeInOutCubic(Math.min(1, t));
  return glyphs.map((g, i) => {
    const phase = 0.6 + 0.4 * Math.abs(Math.sin(i * 2.399)); // deterministic per-glyph
    const wobble = Math.sin(i * 1.7 + t * 6) * 2 * (1 - e);
    return {
      char: g.char,
      x: g.x + wobble,
      y: g.y - driftPx * e * phase,
      alpha: Math.max(0, 1 - e / Math.min(1, phase + 0.2)) * (t >= 1 ? 0 : 1),
    };
  });
}

export function migrateFrame(
  glyphs: Glyph[], dest: { x: number; y: number }, t: number,
): Glyph[] {
  if (t <= 0) return glyphs.map((g) => ({ ...g }));
  const e = easeInOutCubic(Math.min(1, t));
  const baseX = glyphs.length ? glyphs[0].x : dest.x;
  return glyphs.map((g) => {
    const offset = g.x - baseX; // preserve intra-word spacing at the destination
    const tx = dest.x + offset;
    return {
      char: g.char,
      x: g.x + (tx - g.x) * e,
      y: g.y + (dest.y - g.y) * e,
      alpha: 1,
    };
  });
}
```

(If `dissolveFrame` at `t=1` doesn't hit alpha exactly 0 for all glyphs with the formula above, simplify: `alpha: 1 - e` — the test only requires `alpha === 0` at t=1 and determinism. Prefer the simpler formula if in doubt.)

- [ ] **Step 4: Run tests** — `cd client && bun test src/chronicle/effects.test.ts` → 4 passed

- [ ] **Step 5: Commit**

```bash
git add client/src/chronicle/effects.ts client/src/chronicle/effects.test.ts
git commit -m "feat(chronicle-client): deterministic dissolve + migrate glyph interpolators"
```

---

### Task 12: Chronicle shell — boot, wiring, lens, build

**Files:**
- Create: `client/src/boot/chronicle-shell.ts`, `client/chronicle.html`
- Modify: `client/package.json` (add script `"build:chronicle": "bun build src/boot/chronicle-shell.ts --outfile chronicle.js"`)
- Test: manual smoke (steps below) + `cd client && bun test` stays green

**Interfaces:**
- Consumes: everything from Tasks 6–11; HTTP contracts from Task 4; `connectOpeningWs` pattern from `client/src/state/opening-ws.ts` (WS URL from `client/src/state/session.ts`).
- Produces: `chronicle.html` + built `chronicle.js` (served by the gateway static root like `index.html`/`app.js`).

- [ ] **Step 1: Write `client/chronicle.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Memento Mori — the Chronicle</title>
  <style>
    html, body { margin: 0; height: 100%; background: #0a0a0f; overflow: hidden; }
    #chronicle { display: block; width: 100vw; height: 100vh; }
    #edge-input { position: absolute; opacity: 0; pointer-events: none; left: -9999px; }
  </style>
</head>
<body>
  <canvas id="chronicle"></canvas>
  <input id="edge-input" autocomplete="off" autofocus />
  <script src="chronicle.js" type="module"></script>
</body>
</html>
```

- [ ] **Step 2: Write `client/src/boot/chronicle-shell.ts`**

```typescript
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
    for (const p of passages) serverMaxSeq = Math.max(serverMaxSeq, p.seq < 10_000 ? p.seq : serverMaxSeq);
    state = reduce(state, { type: "passages", passages });
    render();
  }

  const edge = new WritingEdge({
    comprehend: async (text) => {
      const r = await apiPost<{ matched: boolean; predicate: string; bound_ranges: { start: number; end: number; role: string }[] }>(
        "/api/opening/comprehend", { player_id: playerId, text },
      );
      return r;
    },
  });
  edge.onChange(render);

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

    // writing edge
    const es = edge.state();
    ctx.fillStyle = "#12101e";
    ctx.fillRect(0, bodyHeight, canvas.width, edgeHeight);
    ctx.font = FONT; ctx.textBaseline = "top";
    const promptLabel =
      es.mode === "forge_form" ? 'he asks · "Say the form of it —" ' :
      es.mode === "forge_deed" ? 'he asks · "And the deed — what should the world do?" ' :
      "✎ ";
    ctx.fillStyle = es.mode === "write" ? PALETTE.seal : PALETTE.speech;
    ctx.fillText(promptLabel, 8, bodyHeight + 6);
    const promptW = ctx.measureText(promptLabel).width;

    // live binding underlines (spec §4.4): bound spans in machinery purple
    const text = es.text;
    let x = 8 + promptW;
    for (let i = 0; i < text.length; i++) {
      const bound = es.annotation?.bound_ranges.some((r) => i >= r.start && i < r.end);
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
    if (ev.key === "`" || ev.key === "~") { lens = !lens; render(); return; }
    if (ev.key === "Enter") {
      const r = edge.submit();
      input.value = "";
      if (r.action === "act") void act(r.text);
      else if (r.action === "forge") void forge(r.form, r.deed);
      render();
      return;
    }
    input.focus();
  });
  window.addEventListener("wheel", (ev) => {
    pinToBottom = false;
    scrollY = Math.max(0, scrollY + ev.deltaY);
    const nearBottom = true; // recomputed next render; simple v1 heuristic:
    if (ev.deltaY > 0) pinToBottom = nearBottom && scrollY > 0 ? pinToBottom : false;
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
        // reconnect-and-replay (spec §7)
        void apiGet<{ passages: Passage[] }>(`/api/opening/chronicle/${playerId}`)
          .then((r) => dispatchPassages(r.passages));
      };
    } catch { /* WS optional — chronicle is fully playable without it */ }
    input.focus();
  }
  void boot();
});
```

- [ ] **Step 3: Add the build script and build**

In `client/package.json` scripts add: `"build:chronicle": "bun build src/boot/chronicle-shell.ts --outfile chronicle.js"`.

```bash
cd client && bun run build:chronicle
ls -la chronicle.js   # must exist, non-trivial size
bun test 2>&1 | tail -3   # whole client suite still green
npx tsc --noEmit 2>&1 | head -5 || true   # if tsconfig covers src/, fix any errors in chronicle files
```

- [ ] **Step 4: Manual smoke (document results in the task report)**

```bash
# from repo root — start the gateway the way local-dev does (see the local-dev
# skill / gateway README; NullComprehensionClient path needs no kernel):
(cd gateway && python -m uvicorn gateway.app:app --port 8600) &
# then open http://localhost:8600/chronicle.html
```

Verify: pre-history + epigraph render; typing shows the edge; Enter on gibberish produces the ghost + adventurer + forge prompt (NullComprehensionClient path — every utterance is a miss, which exercises beats 3–5); `~` toggles receipt margins. Kill the server after.

- [ ] **Step 5: Commit**

```bash
git add client/chronicle.html client/src/boot/chronicle-shell.ts client/package.json client/chronicle.js
git commit -m "feat(chronicle-client): chronicle shell boot — manuscript, edge, lens, WS"
```

---

### Task 13: Docs + final verification

**Files:**
- Modify: `docs/superpowers/specs/2026-07-01-living-chronicle-ui-design.md` (status → Implemented (v1), add "Deviations" section listing anything that changed during implementation)
- Test: full suites

- [ ] **Step 1: Run everything**

```bash
(cd gateway && python -m pytest -q 2>&1 | tail -3)
(cd engine && python -m pytest -q 2>&1 | tail -3)
(cd client && bun test 2>&1 | tail -3)
```

Expected: all green (minus any pre-existing failures recorded in Task 0).

- [ ] **Step 2: Update the spec status + deviations, commit**

```bash
git add docs/superpowers/specs/2026-07-01-living-chronicle-ui-design.md
git commit -m "docs(chronicle): mark v1 implemented + deviations log"
```

- [ ] **Step 3: Report**

Summarize: tasks completed, test counts, the manual-smoke observations from Task 12, and the two known v1 limitations (WS passages not in server replay log; `guards_precheck` returns `[]` — precheck deferred, the edge still shows bind ranges + matched state).

---

## Plan Self-Review Notes (already applied)

- **Spec coverage:** beats 1–6 (Tasks 2, 4, 5), five components (Tasks 6–12), routes (Task 4), replay (Tasks 4, 6), lens D3 (Task 9), forge fallback §7 (Tasks 3, 5), effects V1/V2 (Task 11 — wired into the shell as a follow-up polish, interpolators shipped + tested). NOT in v1 (per spec §2/§10): V3 citation threads, V4 woodcut wrap (figures render as plain pre blocks in v1 — the FigureBlock contract is in place), chapter artifact export, guards_precheck computation (returns `[]`, contract shaped).
- **Known simplification vs spec:** spec §6.1 promises `guards_precheck` content; v1 ships the field empty — recorded as a deviation in Task 13. Spec §5 V4 (text wraps around figures) deferred; figures occupy full body width.
- **Type consistency check:** `Passage.to_dict()` keys == client `Passage` interface fields; `bound_ranges` shape identical in Task 4 route, Task 10 `ComprehendResult`, Task 12 shell.

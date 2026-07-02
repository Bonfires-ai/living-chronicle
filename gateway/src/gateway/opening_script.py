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
    "\"The road wants a word from you now. Not mine — I'm done walking. "
    "Tell me what it looks like when YOU move on. Say the form of it — "
    "the words you'd use.\""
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
                # COUPLED CONTRACT: client/src/chronicle/store.ts matches this
                # margin with `startsWith("◈ word forged")` to clear
                # forgePending client-side. Keep the "◈ word forged" prefix
                # stable if either side changes.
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
        return [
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
        # When narration is empty, the receipt passage (on_executed/on_narrated)
        # already carries the closing line — emit only the seal so it isn't
        # printed twice (spec P2).
        out: list[Passage] = []
        if narration:
            out.append(n(self._pid, "prose", narration, "director"))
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

"""Passage — the unit of the Chronicle manuscript (spec §4.1, §6).

The gateway composes typed passages from turn outcomes; the client renders
them verbatim. `seq` is per-player monotonic and is the reducer's ordering
and idempotency key (spec D6).
"""

from __future__ import annotations

from dataclasses import dataclass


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
            # Shallow copy — callers of to_dict() must not be able to mutate
            # the stored Passage's figure dict through the returned dict.
            "figure": dict(self.figure) if self.figure is not None else None,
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
        # NOTE: returns the same Passage instances held in the internal log
        # (only the containing list is copied) — callers must treat the
        # returned Passage objects as read-only. Mutate via to_dict()'s
        # output (which is itself defensively copied), never in place.
        return list(self._logs.get(player_id, []))

    def drop(self, player_id: str) -> None:
        self._logs.pop(player_id, None)


composer = PassageComposer()

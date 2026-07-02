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

DIRECTIONS = ("on", "down", "up", "north", "south", "east", "west")
DIRECTION_LEXICON = [{"surface": d, "category": "noun-cxn"} for d in DIRECTIONS]


class ForgeError(ValueError):
    """Player-safe validation failure (message shown in character)."""


class ForgeResult(TypedDict):
    cxn_id: str
    word: str
    taught_by: str
    fallback: bool


def compile_move_construction(player_id: str, form_phrase: str) -> dict:
    stripped = form_phrase.strip()
    if not stripped:
        raise ForgeError("The word slips. Say it again — short and plain.")
    first = stripped.split()[0].lower()
    return {
        "construct_id": f"player.{player_id[:12]}.move.v1",
        "name": first.upper(),
        "predicate": "move",
        "lemmas": [first],
        "roles": ["agent", "location"],
        "lexicon": list(DIRECTION_LEXICON),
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
            if hasattr(author_client, "comprehend"):
                frame = await author_client.comprehend(f"{first} on", player_id)
                if not frame.get("matched"):
                    raise ForgeError(
                        "The road doesn't know that word as a deed. "
                        "Say it plainer — another word."
                    )
            return ForgeResult(
                cxn_id=construction["construct_id"],
                word=phrase,
                taught_by="the adventurer",
                fallback=False,
            )
        except ForgeError:
            raise
        except Exception:
            logger.warning(
                "forge author attempt %d failed for %s",
                attempt,
                player_id,
                exc_info=True,
            )

    # Fallback gift (spec §7): the adventurer gives his own word instead.
    fallback = compile_move_construction(player_id, "go")
    await author_client.author_grammar([fallback], profile=player_id)
    return ForgeResult(
        cxn_id=fallback["construct_id"],
        word="go",
        taught_by="the adventurer",
        fallback=True,
    )

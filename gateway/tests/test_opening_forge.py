"""forge_word — construction compile, author call, retry + fallback grant."""

import pytest

from gateway.forge import (
    DIRECTION_LEXICON,
    ForgeError,
    compile_move_construction,
    forge_word,
)


class RecordingAuthor:
    def __init__(self, fail_times: int = 0, comprehend_matched: bool = True):
        self.calls: list[tuple[list[dict], str | None]] = []
        self.comprehend_calls: list[tuple[str, str]] = []
        self._fail_times = fail_times
        self._comprehend_matched = comprehend_matched

    async def author_grammar(self, constructions, profile=None):
        self.calls.append((constructions, profile))
        if len(self.calls) <= self._fail_times:
            raise RuntimeError("kernel down")
        return True

    async def comprehend(self, text, actor_id, **kwargs):
        self.comprehend_calls.append((text, actor_id))
        return {"matched": self._comprehend_matched}


class AuthorOnly:
    """author_grammar only — no comprehend attribute (duck-type compat)."""

    def __init__(self):
        self.calls: list[tuple[list[dict], str | None]] = []

    async def author_grammar(self, constructions, profile=None):
        self.calls.append((constructions, profile))
        return True


def test_compile_shape_mirrors_authored_move():
    c = compile_move_construction("abcdef123456789", "press on")
    assert c["construct_id"] == "player.abcdef123456.move.v1"
    assert c["name"] == "PRESS"
    assert c["predicate"] == "move"
    assert c["lemmas"] == ["press"]
    assert c["roles"] == ["agent", "location"]
    assert c["lexicon"] == DIRECTION_LEXICON
    assert c["lexicon"] is not DIRECTION_LEXICON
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


@pytest.mark.asyncio
async def test_forge_word_raises_when_word_does_not_comprehend():
    author = RecordingAuthor(comprehend_matched=False)
    with pytest.raises(ForgeError):
        await forge_word(author, "p", "press on", "move")
    assert author.comprehend_calls == [("press on", "p")]


@pytest.mark.asyncio
async def test_forge_word_skips_verification_without_comprehend_attr():
    author = AuthorOnly()
    r = await forge_word(author, "p", "press on", "move")
    assert r["fallback"] is False
    assert r["word"] == "press on"

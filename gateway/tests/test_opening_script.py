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
    assert any(
        p.kind == "figure" and p.figure["renderer"] == "binding-diagram" for p in ps
    )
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


def test_on_won_empty_narration_seals_only():
    s = make()
    s.start_passages("e", "l", "d")
    s.on_miss("go on")
    s.on_forged("press on", ADVENTURER)
    ps = s.on_won("")
    assert len(ps) == 1
    assert ps[0].kind == "seal"

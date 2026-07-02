"""Passage + PassageComposer — seq assignment, per-player logs, serialization."""

from gateway.passages import PassageComposer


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


def test_unknown_kind_raises():
    import pytest

    c = PassageComposer()
    with pytest.raises(ValueError):
        c.next("p", "sonnet", "x", "director")


def test_to_dict_round_trip_fields():
    c = PassageComposer()
    p = c.next(
        "p",
        "receipt",
        "You look.",
        "you",
        margin="look() · LOOK",
        activation_id="a1",
        tx_id="t1",
        figure={"figure_id": "fig-room", "renderer": "room-map", "revision": 1},
    )
    d = p.to_dict()
    assert d["kind"] == "receipt"
    assert d["seq"] == 1
    assert d["figure"]["renderer"] == "room-map"
    assert d["margin"] == "look() · LOOK"

"""The full six-beat Chronicle arc through the HTTP surface (spec §3, §8)."""

import pytest


@pytest.fixture()
def client(monkeypatch):
    from gateway.tests_support_opening import make_opening_test_client

    return make_opening_test_client(monkeypatch)


def test_six_beat_arc(client):
    # Beat 1 — wake
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
    pid = start["player_id"]
    assert any(p["margin"] == "before you" for p in start["passages"])

    # Beat 2 — look binds (canned frame) and narrates
    r_look = client.post(
        "/api/opening/act", json={"player_id": pid, "text": "look"}
    ).json()
    assert r_look["status"] == "narrated"
    assert any(p["kind"] == "receipt" for p in r_look["passages"])

    # Beat 3 — the word you don't have (miss stays in character)
    r_miss = client.post(
        "/api/opening/act", json={"player_id": pid, "text": "press on"}
    ).json()
    kinds = [p["kind"] for p in r_miss["passages"]]
    assert kinds[0] == "ghost" and "forge_prompt" in kinds

    # Beat 5 — forge "press on"
    r_forge = client.post(
        "/api/opening/forge",
        json={
            "player_id": pid,
            "form": "press on",
            "deed": "move",
        },
    ).json()
    assert r_forge["fallback"] is False and r_forge["word"] == "press on"

    # Forge twice → 409 (no longer pending)
    assert (
        client.post(
            "/api/opening/forge",
            json={
                "player_id": pid,
                "form": "again",
                "deed": "move",
            },
        ).status_code
        == 409
    )

    # Beat 6 — the same utterance now executes and wins
    r_win = client.post(
        "/api/opening/act", json={"player_id": pid, "text": "press on"}
    ).json()
    assert r_win.get("won") is True
    assert r_win["passages"][-1]["kind"] == "seal"
    assert "1 word forged" in r_win["passages"][-1]["body"]

    # P2: the closing line must not be printed twice (once as the executed
    # receipt body, once as on_won's prose).
    win_bodies = [p["body"] for p in r_win["passages"]]
    occurrences = sum(
        body.count("The road goes on, into the dark.") for body in win_bodies
    )
    assert occurrences == 1

    # Replay reconstructs everything, seq-strict
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    seqs = [p["seq"] for p in replay]
    assert seqs == list(range(1, len(seqs) + 1))
    all_from_responses = (
        start["passages"]
        + r_look["passages"]
        + r_miss["passages"]
        + r_forge["passages"]
        + r_win["passages"]
    )
    assert replay == all_from_responses


def test_start_sets_default_profile_on_comprehension(client):
    """C1: start_opening must key the comprehension client's default profile
    to the player uuid, so a later comprehend() (with no explicit profile)
    is keyed the same way the forge authored under (profile=player_id) —
    otherwise forged words can never bind (see kernel_client.py C1 fix)."""
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
    pid = start["player_id"]

    from gateway.routes import opening as opening_mod

    comprehension = opening_mod.opening_comprehension[pid]
    assert comprehension.default_profile == pid


def test_forge_fallback_arc(client, monkeypatch):
    """When authoring fails twice, the adventurer gives 'go' instead."""
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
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
    r = client.post(
        "/api/opening/forge",
        json={
            "player_id": pid,
            "form": "press on",
            "deed": "move",
        },
    ).json()
    assert r["fallback"] is True and r["word"] == "go"

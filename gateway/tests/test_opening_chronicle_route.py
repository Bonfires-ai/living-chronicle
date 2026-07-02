"""Chronicle replay route + /act passage composition."""

import pytest


@pytest.fixture()
def client(monkeypatch):
    from gateway.tests_support_opening import make_opening_test_client

    return make_opening_test_client(monkeypatch)


def test_start_returns_passages_and_chronicle_replays_them(client):
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
    assert start["passages"], "start must return beat-1 passages"
    pid = start["player_id"]
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    assert replay == start["passages"]


def test_miss_act_composes_ghost_and_forge_prompt(client):
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
    pid = start["player_id"]
    r = client.post(
        "/api/opening/act", json={"player_id": pid, "text": "gibberish word"}
    ).json()
    kinds = [p["kind"] for p in r["passages"]]
    assert kinds[0] == "ghost"
    assert "forge_prompt" in kinds
    # replay includes start + act passages, seq strictly increasing
    replay = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    seqs = [p["seq"] for p in replay]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)

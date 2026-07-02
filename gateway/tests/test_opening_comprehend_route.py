"""Dry-run comprehend route — annotations without side effects."""

import pytest

from gateway.routes.opening import _map_ranges


def test_map_ranges_orders_and_repeats():
    text = "take the blade and the blade again"
    roles = [
        {"role": "theme", "filler": "the blade"},
        {"role": "extra", "filler": "the blade"},
    ]
    r = _map_ranges(text, roles)
    assert r[0]["start"] == 5 and r[0]["end"] == 14
    assert r[1]["start"] > r[0]["start"]


def test_map_ranges_skips_unmappable():
    assert _map_ranges("go on", [{"role": "x", "filler": "zzz"}]) == []


@pytest.fixture()
def client(monkeypatch):
    from gateway.tests_support_opening import make_opening_test_client

    return make_opening_test_client(monkeypatch)


def test_comprehend_is_dry_and_shapes_response(client):
    start = client.post(
        "/api/opening/start",
        json={
            "player_name": "tester",
            "wallet_address": "0x" + "0" * 40,
        },
    ).json()
    pid = start["player_id"]
    before = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]

    resp = client.post(
        "/api/opening/comprehend", json={"player_id": pid, "text": "look"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {
        "matched",
        "cxn_id",
        "predicate",
        "bound_ranges",
        "guards_precheck",
    }

    after = client.get(f"/api/opening/chronicle/{pid}").json()["passages"]
    assert len(after) == len(before)  # zero passages/log writes


def test_comprehend_unknown_player_404(client):
    assert (
        client.post(
            "/api/opening/comprehend", json={"player_id": "nope", "text": "look"}
        ).status_code
        == 404
    )

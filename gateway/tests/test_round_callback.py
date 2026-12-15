"""Tests for round close callback."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, call

from memento.round_manager import PlayerAction


@pytest.mark.asyncio
async def test_sends_each_action_to_matrix():
    from gateway.round_callback import make_round_callback

    mock_bridge = MagicMock()
    mock_bridge.connected = True
    mock_bridge.get_or_create_room = AsyncMock(return_value="!room123")
    mock_bridge.send_action = AsyncMock()
    mock_bridge.ensure_npcs_in_room = AsyncMock()
    mock_bridge.client = MagicMock()
    mock_bridge.client.room_send = AsyncMock()
    mock_bridge.token = "test-token"

    mock_ws_hub = MagicMock()
    mock_ws_hub.broadcast_to_location = AsyncMock()

    callback = make_round_callback(mock_bridge, mock_ws_hub)

    actions = [
        PlayerAction(player_id="p1", player_name="Kael", action="attack goblin"),
        PlayerAction(player_id="p2", player_name="Thane", action="search room"),
    ]

    await callback("The Threshold", actions)

    # One readable message per player, in order; agents respond to these directly
    assert mock_bridge.send_action.await_args_list == [
        call("!room123", "p1", "attack goblin"),
        call("!room123", "p2", "search room"),
    ]
    mock_bridge.ensure_npcs_in_room.assert_awaited_once_with("!room123")
    # No batch metadata message since the agent-driven game loop
    mock_bridge.client.room_send.assert_not_called()


@pytest.mark.asyncio
async def test_callback_noop_when_bridge_disconnected():
    from gateway.round_callback import make_round_callback

    mock_bridge = MagicMock()
    mock_bridge.connected = False

    callback = make_round_callback(mock_bridge, MagicMock())

    actions = [PlayerAction(player_id="p1", player_name="Kael", action="look")]
    await callback("tavern", actions)

    assert not mock_bridge.get_or_create_room.called

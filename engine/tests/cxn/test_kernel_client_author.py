import httpx
import pytest

from memento.cxn.kernel_client import LOOK_CONSTRUCTION, HttpComprehensionClient


@pytest.mark.asyncio
async def test_author_grammar_posts_look_construction():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["perm"] = request.headers.get("X-Permission")
        seen["token"] = request.headers.get("X-Internal-Token")
        import json

        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    c = HttpComprehensionClient(
        base_url="http://k", token="tok", bonfire_id="bf-1", client=client
    )
    ok = await c.author_grammar([LOOK_CONSTRUCTION])
    assert ok is True
    assert seen["url"] == "http://k/v1/bonfires/bf-1/kernel/author-grammar"
    assert seen["perm"] == "write" and seen["token"] == "tok"
    assert seen["body"]["constructions"][0]["construct_id"] == "mm.look.v1"
    assert seen["body"]["constructions"][0]["form"] == [{"role": "verb"}]


@pytest.mark.asyncio
async def test_author_grammar_includes_profile_when_given():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    c = HttpComprehensionClient(
        base_url="http://k", token="tok", bonfire_id="bf-1", client=client
    )
    await c.author_grammar([LOOK_CONSTRUCTION], profile="player-uuid-7")
    assert seen["body"]["profile"] == "player-uuid-7"

    # default (no profile) omits the key entirely
    seen.clear()
    await c.author_grammar([LOOK_CONSTRUCTION])
    assert "profile" not in seen["body"]


@pytest.mark.asyncio
async def test_comprehend_includes_default_profile_in_body():
    """C1: comprehend() must send the profile the forge authored under —
    the kernel keys grammar strictly by (bonfire_id, profile), so without
    this a forged word can never bind. Pin the request BODY, not just
    behavior."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"bonfire_id": "bf-1", "frame": None})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    c = HttpComprehensionClient(
        base_url="http://k",
        token="tok",
        bonfire_id="bf-1",
        client=client,
        default_profile="p1",
    )
    await c.comprehend("press on", "actor-1")
    assert seen["body"]["profile"] == "p1"
    assert seen["body"]["actor_id"] == "actor-1"
    assert seen["body"]["utterance"] == "press on"

    # explicit profile arg overrides default_profile
    seen.clear()
    await c.comprehend("press on", "actor-1", profile="p2")
    assert seen["body"]["profile"] == "p2"


@pytest.mark.asyncio
async def test_comprehend_omits_profile_when_none_set():
    """Baseline behavior preserved: no default_profile, no explicit profile
    → the key is ABSENT from the body entirely (not null)."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"bonfire_id": "bf-1", "frame": None})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    c = HttpComprehensionClient(
        base_url="http://k", token="tok", bonfire_id="bf-1", client=client
    )
    await c.comprehend("look", "actor-1")
    assert "profile" not in seen["body"]


@pytest.mark.asyncio
async def test_author_grammar_raises_on_non_200():
    from memento.cxn.types import ComprehendError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": "nope"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    c = HttpComprehensionClient(
        base_url="http://k", token="tok", bonfire_id="bf-1", client=client
    )
    with pytest.raises(ComprehendError):
        await c.author_grammar([LOOK_CONSTRUCTION])

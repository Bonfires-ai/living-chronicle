"""Shared test-app factory for the opening routes (Task 4: Chronicle routes).

Mirrors the DI-fake pattern in ``gateway/tests/test_opening_routes.py`` (fake
projection/mirror/memory/comprehension builders, no live kernel/KG/chain), but:

- Returns a synchronous ``fastapi.testclient.TestClient`` instead of a raw
  ``httpx.ASGITransport``/``AsyncClient`` pair, so route tests can use a plain
  sync ``client`` fixture.
- Never enters the TestClient as a context manager, so ``gateway.app``'s
  ``lifespan`` never runs — exactly like ``test_opening_routes.py``'s direct
  ASGITransport usage. That means ``app.state.cxn_repo`` never gets set and
  the persona/SceneCoordinator best-effort hooks in the routes are naturally
  skipped without needing to touch production code.
- Swaps in ``ForgeAwareFakeComprehension``, a comprehension fake that ALSO
  implements ``author_grammar`` so forged words can be dry-run-comprehended
  and later escaped with (Task 5 e2e).
- Resets the module-singleton state (``composer``, ``opening_scripts``,
  ``opening_comprehension``, ``opening_registry``, ``opening_repos``) on every
  call so tests never leak passages/state into each other.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from memento.cxn.types import ComprehendedFrame, FrameRole


class ForgeAwareFakeComprehension:
    """Comprehension fake canned for the opening beats + forge-learning.

    Canned:
      "look"  -> matched LOOK frame, no roles.
      "go on" -> matched MOVE frame, role location="on".
      anything else -> unmatched.

    Also implements ``author_grammar`` (the forge's author hook): recording
    every call, and from then on ``"{lemma} on"`` (for each authored
    construction's first lemma) comprehends as a matched MOVE frame with
    role location="on" — this is what lets a forged word (e.g. "press on")
    be comprehended and drive the escape turn.

    Profile-aware (mirrors HttpComprehensionClient/the real kernel): the
    route sets ``default_profile`` after building this fake (start_opening),
    same as it would for a real HttpComprehensionClient. Learned lemmas are
    stored keyed by the profile they were authored under and only match a
    comprehend() whose effective profile (explicit ``profile`` arg, else
    ``default_profile``) equals that authoring profile — this is what proves
    C1's profile-keying fix rather than papering over it with a global set.
    """

    def __init__(self) -> None:
        self.authored: list[tuple[list[dict], str | None]] = []
        self.default_profile: str | None = None
        self._learned_lemmas: dict[str | None, set[str]] = {}

    async def comprehend(
        self,
        utterance: str,
        actor_id: str,
        entity_hints: list[str] | None = None,
        allowed_construct_ids: list[str] | None = None,
        profile: str | None = None,
    ) -> ComprehendedFrame:
        text = utterance.strip()
        if text == "look":
            return ComprehendedFrame(
                predicate="look", roles=[], matched=True, raw_text=utterance
            )
        if text == "go on":
            return ComprehendedFrame(
                predicate="move",
                roles=[FrameRole(role="location", filler="on")],
                matched=True,
                raw_text=utterance,
            )
        effective_profile = profile if profile is not None else self.default_profile
        for lemma in self._learned_lemmas.get(effective_profile, set()):
            if text == f"{lemma} on":
                return ComprehendedFrame(
                    predicate="move",
                    roles=[FrameRole(role="location", filler="on")],
                    matched=True,
                    raw_text=utterance,
                )
        return ComprehendedFrame(
            predicate="", roles=[], matched=False, raw_text=utterance
        )

    async def author_grammar(
        self, constructions: list[dict], profile: str | None = None
    ) -> bool:
        self.authored.append((constructions, profile))
        for construction in constructions:
            lemmas = construction.get("lemmas") or []
            if lemmas:
                self._learned_lemmas.setdefault(profile, set()).add(
                    str(lemmas[0]).lower()
                )
        return True


def _fake_memory() -> object:
    from memento.memory.null_client import NullMemoryClient

    return NullMemoryClient()


def _fake_mirror() -> object:
    from memento.state.chain_mirror import NoopChainMirror

    return NoopChainMirror()


def _fake_projection() -> object:
    from memento.state.kg_projection import KgProjectionFake

    return KgProjectionFake()


async def _noop_seed_player_into_cxn_repo(
    cxn_repo: Any, player_uuid: str, player_name: str
) -> None:
    return None


async def _noop_open_player_scene(
    state: Any, player_uuid: str, player_name: str
) -> None:
    return None


def make_opening_test_client(monkeypatch) -> TestClient:
    """Build a fresh sync TestClient over ``gateway.app.app`` with the opening
    module's DI hooks faked out and its module-singleton state reset."""
    import gateway.passages as passages_mod
    import gateway.routes.opening as opening_mod
    from gateway.app import app
    from gateway.passages import PassageComposer

    comprehension = ForgeAwareFakeComprehension()

    monkeypatch.setattr(opening_mod, "build_comprehension", lambda: comprehension)
    monkeypatch.setattr(opening_mod, "build_memory", _fake_memory)
    monkeypatch.setattr(opening_mod, "build_mirror", _fake_mirror)
    monkeypatch.setattr(opening_mod, "build_projection", _fake_projection)

    # Neutralize the persona best-effort hooks (async no-ops). app.state.cxn_repo
    # is never set anyway (lifespan doesn't run, see module docstring), so the
    # persona branch in start_opening is already skipped — this is belt-and-braces.
    monkeypatch.setattr(
        opening_mod, "_seed_player_into_cxn_repo", _noop_seed_player_into_cxn_repo
    )
    monkeypatch.setattr(opening_mod, "_open_player_scene", _noop_open_player_scene)
    if hasattr(app.state, "cxn_repo"):
        monkeypatch.delattr(app.state, "cxn_repo", raising=False)

    # Reset per-player registries so tests never leak state into each other.
    monkeypatch.setattr(opening_mod, "opening_registry", {})
    monkeypatch.setattr(opening_mod, "opening_repos", {})
    opening_mod.opening_scripts.clear()
    opening_mod.opening_comprehension.clear()

    # Module-singleton composer: reset BOTH the name in gateway.passages and the
    # name already bound into gateway.routes.opening's namespace via
    # `from gateway.passages import composer` — replacing one does not replace
    # the other's binding.
    fresh_composer = PassageComposer()
    monkeypatch.setattr(passages_mod, "composer", fresh_composer)
    monkeypatch.setattr(opening_mod, "composer", fresh_composer)

    return TestClient(app)

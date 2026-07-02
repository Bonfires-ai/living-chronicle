"""I1: session eviction.

``_evict_oldest_if_full`` bounds the five per-player opening-session
registries so a long-running gateway with many abandoned (never-won)
sessions doesn't leak memory unboundedly. Test the helper directly —
driving MAX_OPENING_SESSIONS real /start calls through the route is too
heavy for a unit test.
"""

import gateway.routes.opening as opening_mod
from gateway.passages import PassageComposer


def _seed(registry, repos, scripts, comprehension, composer, pid: str) -> None:
    registry[pid] = object()
    repos[pid] = object()
    scripts[pid] = object()
    comprehension[pid] = object()
    composer.next(pid, "prose", "x", "you")


def test_evict_oldest_if_full_pops_from_all_five(monkeypatch):
    registry: dict[str, object] = {}
    repos: dict[str, object] = {}
    scripts: dict[str, object] = {}
    comprehension: dict[str, object] = {}
    composer = PassageComposer()

    monkeypatch.setattr(opening_mod, "opening_registry", registry)
    monkeypatch.setattr(opening_mod, "opening_repos", repos)
    monkeypatch.setattr(opening_mod, "opening_scripts", scripts)
    monkeypatch.setattr(opening_mod, "opening_comprehension", comprehension)
    monkeypatch.setattr(opening_mod, "composer", composer)
    monkeypatch.setattr(opening_mod, "MAX_OPENING_SESSIONS", 3)

    for i in range(3):
        _seed(registry, repos, scripts, comprehension, composer, f"p{i}")

    # Insertion-ordered: p0 is oldest.
    assert list(registry) == ["p0", "p1", "p2"]

    opening_mod._evict_oldest_if_full()

    assert "p0" not in registry
    assert "p0" not in repos
    assert "p0" not in scripts
    assert "p0" not in comprehension
    assert composer.log("p0") == []  # composer.drop() wiped the passage log too

    # Survivors untouched.
    assert list(registry) == ["p1", "p2"]
    assert "p1" in repos and "p2" in repos
    assert "p1" in scripts and "p2" in scripts
    assert "p1" in comprehension and "p2" in comprehension


def test_evict_oldest_if_full_is_noop_under_cap(monkeypatch):
    registry: dict[str, object] = {}
    repos: dict[str, object] = {}
    scripts: dict[str, object] = {}
    comprehension: dict[str, object] = {}
    composer = PassageComposer()

    monkeypatch.setattr(opening_mod, "opening_registry", registry)
    monkeypatch.setattr(opening_mod, "opening_repos", repos)
    monkeypatch.setattr(opening_mod, "opening_scripts", scripts)
    monkeypatch.setattr(opening_mod, "opening_comprehension", comprehension)
    monkeypatch.setattr(opening_mod, "composer", composer)
    monkeypatch.setattr(opening_mod, "MAX_OPENING_SESSIONS", 3)

    _seed(registry, repos, scripts, comprehension, composer, "p0")
    _seed(registry, repos, scripts, comprehension, composer, "p1")

    opening_mod._evict_oldest_if_full()

    assert list(registry) == ["p0", "p1"]

"""twin-guard: the digital twin's code layers as one Hermes Agent plugin.

Layout follows hermes-agent 0.19.0 (hermes_cli/plugins.py): a directory plugin
holds ``plugin.yaml`` and an ``__init__.py`` with ``register(ctx)``. Hermes
imports it by path as ``hermes_plugins.<slug>``, so modules here use relative
imports.

Skeleton stage: the rules are pure functions in their own modules, each with
tests. ``register`` wires no hooks yet; hook wiring is the next step, after the
pinned-install checks for ADR 0001.
"""

from . import addresses, gate, sanitizer  # noqa: F401  (re-exported for callers)

__all__ = ["addresses", "gate", "sanitizer", "register"]


def register(ctx):
    """Hermes entry point. Wires nothing yet (see module docstring)."""
    return None

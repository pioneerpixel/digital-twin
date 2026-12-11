"""twin-guard: the digital twin's code layers as one Hermes Agent plugin.

Layout follows hermes-agent 0.19.0 (hermes_cli/plugins.py): a directory plugin
holds ``plugin.yaml`` and an ``__init__.py`` with ``register(ctx)``. Hermes
imports it by path as ``hermes_plugins.<slug>``, so modules here use relative
imports. Wiring follows TWIN-TDD-001.
"""

import logging
import pathlib

from . import addresses, config, gate, hooks, label, sanitizer, sidecar  # noqa: F401

__all__ = ["addresses", "config", "gate", "hooks", "label", "sanitizer",
           "sidecar", "register", "CONFIG_PATH"]

CONFIG_PATH = pathlib.Path(__file__).resolve().parent / "twin.toml"
log = logging.getLogger("twin_guard")


def register(ctx, config_path=None):
    """Hermes entry point. On a configuration error, block every tool call."""
    try:
        cfg = config.load(config_path or CONFIG_PATH)
    except config.ConfigError as exc:
        log.error("twin-guard: %s", exc)
        ctx.register_hook("pre_tool_call", hooks.config_error_block(str(exc)))
        return None
    hooks.wire(ctx, hooks.Guard(cfg))
    return None

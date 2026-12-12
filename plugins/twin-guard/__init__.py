"""twin-guard: the digital twin's code layers as one Hermes Agent plugin.

Layout follows hermes-agent 0.19.0 (hermes_cli/plugins.py): a directory plugin
holds ``plugin.yaml`` and an ``__init__.py`` with ``register(ctx)``. Hermes
imports it by path as ``hermes_plugins.<slug>``, so modules here use relative
imports. Wiring follows TWIN-TDD-001.
"""

import logging
import pathlib

from . import (addresses, config, decision_log, gate, hooks, label,  # noqa: F401
               output_filter, sanitizer, sidecar)

__all__ = ["addresses", "config", "decision_log", "gate", "hooks", "label", "output_filter",
           "sanitizer",
           "sidecar", "register", "CONFIG_PATH"]

CONFIG_PATH = pathlib.Path(__file__).resolve().parent / "twin.toml"
log = logging.getLogger("twin_guard")


def register(ctx, config_path=None):
    """Hermes entry point. On any start-up error, block every tool call."""
    path = pathlib.Path(config_path or CONFIG_PATH)
    try:
        cfg = config.load(path)
        db = pathlib.Path(cfg["db_path"])
        conn = decision_log.open_db(db if db.is_absolute() else path.parent / db)
        decision_log.record_release(conn, cfg["release"])
    except Exception as exc:  # noqa: BLE001 (any start-up failure: fail closed)
        log.error("twin-guard: %s", exc)
        ctx.register_hook("pre_tool_call", hooks.config_error_block(str(exc)))
        ctx.register_hook("transform_llm_output", hooks.config_error_reply(str(exc)))
        ctx.register_middleware("llm_execution", hooks.config_error_execution(str(exc)))
        return None
    hooks.wire(ctx, hooks.Guard(cfg, conn))
    if cfg["verdict_command"]:
        ctx.register_command("verdict", hooks.verdict_command(conn),
                             description="Record a verdict on a logged decision",
                             args_hint="SPAN_ID right|wrong")
    return None

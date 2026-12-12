"""twin-guard: the digital twin's code layers as one Hermes Agent plugin.

Layout follows hermes-agent 0.19.0 (hermes_cli/plugins.py): a directory plugin
holds ``plugin.yaml`` and an ``__init__.py`` with ``register(ctx)``. Hermes
imports it by path as ``hermes_plugins.<slug>``, so modules here use relative
imports. Wiring follows TWIN-TDD-001.
"""

import logging
import pathlib

from . import (addresses, config, decision_log, gate, hooks, label,  # noqa: F401
               output_filter, redactor, sanitizer, sidecar)

__all__ = ["addresses", "config", "decision_log", "gate", "hooks", "label", "output_filter",
           "redactor", "sanitizer",
           "sidecar", "register", "CONFIG_PATH", "side_tasks_on"]

CONFIG_PATH = pathlib.Path(__file__).resolve().parent / "twin.toml"
log = logging.getLogger("twin_guard")


_OFF = {"false", "0", "no", "off"}


def side_tasks_on(hermes_config):
    """Hermes side tasks that call the provider outside middleware and are on
    (TWIN-TDD-001 2.10, R2). Anything but an explicit "off" value counts as on,
    since Hermes 0.19.0 defaults both to on."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    compression = cfg.get("compression") if isinstance(cfg.get("compression"), dict) else {}
    aux = cfg.get("auxiliary") if isinstance(cfg.get("auxiliary"), dict) else {}
    titles = aux.get("title_generation") if isinstance(aux.get("title_generation"), dict) else {}
    on = []
    for name, section in (("compression.enabled", compression),
                          ("auxiliary.title_generation.enabled", titles)):
        if str(section.get("enabled", True)).strip().lower() not in _OFF:
            on.append(name)
    return on


def _hermes_config():
    from hermes_cli.config import load_config_readonly   # Hermes 0.19.0
    return load_config_readonly()


def register(ctx, config_path=None, hermes_config=None):
    """Hermes entry point. On any start-up error, block every tool call and send
    nothing real to the model."""
    path = pathlib.Path(config_path or CONFIG_PATH)
    try:
        on = side_tasks_on(hermes_config if hermes_config is not None else _hermes_config())
        if on:
            raise config.ConfigError(
                "Hermes side tasks would send unredacted text; turn off: " + ", ".join(on))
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

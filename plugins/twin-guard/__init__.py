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
           "sidecar", "register", "CONFIG_PATH", "side_tasks_on", "self_learning_on",
           "write_approval_off"]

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


def _section(cfg, name):
    value = cfg.get(name) if isinstance(cfg, dict) else None
    return value if isinstance(value, dict) else {}


def _nudge_on(section, key):
    """Hermes 0.19.0 (agent/agent_init.py) runs ``int(value)`` with a default of 10
    and keeps 10 if that fails; the review starts only when the result is above 0."""
    try:
        return int(section.get(key, 10)) > 0
    except (TypeError, ValueError, OverflowError):
        return True


def self_learning_on(hermes_config):
    """Hermes features that write memory or skills without the principal's review
    and are on (TWIN-TDD-001 2.11). Each test mirrors how Hermes 0.19.0 reads
    the setting, so a value Hermes treats as on is never taken for off."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    on = []
    # Background review: agent/turn_finalizer.py starts it when a nudge interval is > 0.
    if _nudge_on(_section(cfg, "memory"), "nudge_interval"):
        on.append("memory.nudge_interval")
    if _nudge_on(_section(cfg, "skills"), "creation_nudge_interval"):
        on.append("skills.creation_nudge_interval")
    # Curator: agent/curator.py is_enabled() is bool(enabled), default True, so
    # only a false-like value (false, 0, null, empty) turns it off. "false" is on.
    if bool(_section(cfg, "curator").get("enabled", True)):
        on.append("curator.enabled")
    return on


_APPROVAL_ON = {"on", "true", "yes", "1", "approve", "enabled"}


def write_approval_off(hermes_config):
    """Hermes write approval settings that are off (TWIN-TDD-001 2.11, W1 A).
    Mirrors tools/write_approval.py _normalize_enabled in Hermes 0.19.0: a real
    bool, or one of a few strings; anything else (missing included) is off."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    off = []
    for name in ("memory", "skills"):
        value = _section(cfg, name).get("write_approval", False)
        on = value if isinstance(value, bool) else (
            isinstance(value, str) and value.strip().lower() in _APPROVAL_ON)
        if not on:
            off.append(name + ".write_approval")
    return off


def _hermes_write_approval_off():
    """Ask Hermes itself, since its gate fails open if it cannot load or read
    the config (tools/memory_tool.py, tools/skill_manager_tool.py)."""
    try:
        from tools import write_approval as wa       # Hermes 0.19.0
    except Exception:  # noqa: BLE001
        return ["memory.write_approval", "skills.write_approval"]
    return [s + ".write_approval" for s in ("memory", "skills")
            if not wa.write_approval_enabled(s)]


def _hermes_config():
    from hermes_cli.config import load_config_readonly   # Hermes 0.19.0
    return load_config_readonly()


def register(ctx, config_path=None, hermes_config=None):
    """Hermes entry point. On any start-up error, block every tool call and send
    nothing real to the model."""
    path = pathlib.Path(config_path or CONFIG_PATH)
    try:
        hermes = hermes_config if hermes_config is not None else _hermes_config()
        on = side_tasks_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes side tasks would send unredacted text; turn off: " + ", ".join(on))
        on = self_learning_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes would write memory or skills without review; set to 0 or false: "
                + ", ".join(on))
        off = write_approval_off(hermes)
        if hermes_config is None:
            off = sorted(set(off) | set(_hermes_write_approval_off()))
        if off:
            raise config.ConfigError(
                "Hermes would save memory or skill writes without staging; set to true: "
                + ", ".join(off))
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

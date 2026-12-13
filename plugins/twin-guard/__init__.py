"""twin-guard: the digital twin's code layers as one Hermes Agent plugin.

Layout follows hermes-agent 0.19.0 (hermes_cli/plugins.py): a directory plugin
holds ``plugin.yaml`` and an ``__init__.py`` with ``register(ctx)``. Hermes
imports it by path as ``hermes_plugins.<slug>``, so modules here use relative
imports. Wiring follows TWIN-TDD-001.

This module and ``hooks.py`` are the Hermes adapter (ADR 0006, TWIN-TDD-002):
only they may import Hermes or read Hermes settings. Every other module is the
harness-neutral core, checked by tests/test_boundary.py.
"""

import logging
import os
import pathlib
import stat

from . import (addresses, config, decision_log, engine, gate, hooks,  # noqa: F401
               label, output_filter, redactor, sanitizer, sidecar)

__all__ = ["addresses", "config", "decision_log", "engine", "gate", "hooks", "label",
           "output_filter", "redactor", "sanitizer",
           "sidecar", "register", "CONFIG_PATH", "side_tasks_on", "self_learning_on",
           "write_approval_off", "streaming_on", "user_profile_on", "replaceable",
           "approvals_bypassed"]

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


def self_learning_on(hermes_config):
    """Hermes features that write without passing twin-guard and are on
    (TWIN-TDD-001 2.11). Background review is allowed (decision W2 B): its writes
    pass twin-guard and are staged, since write approval is required too. The
    curator stays off: its fixed pass archives skills without hooks."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    # agent/curator.py is_enabled() is bool(enabled), default True, so only a
    # false-like value (false, 0, null, empty) turns it off. "false" is on.
    if bool(_section(cfg, "curator").get("enabled", True)):
        return ["curator.enabled"]
    return []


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


def streaming_on(hermes_config):
    """Streaming settings that are on (review H2, ADR 0001 amendment): with
    streaming, gateways send the raw reply before ``transform_llm_output`` runs.
    Missing counts as off, Hermes 0.19.0's default (TWIN-TCR-002, section 8)."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    on = []
    for name, section, key in (("streaming.enabled", "streaming", "enabled"),
                               ("display.streaming", "display", "streaming")):
        raw = cfg.get(section)
        value = raw.get(key) if isinstance(raw, dict) else raw   # a scalar counts too
        if value is not None and str(value).strip().lower() not in _OFF | {""}:
            on.append(name)
    return on


def approvals_bypassed(hermes_config):
    """Approval settings under which Hermes answers twin-guard's escalations
    without a person (review H2). Mirrors tools/approval.py in Hermes 0.19.0:
    ``approvals.mode`` off (YAML reads a bare ``off`` as false) and
    ``approvals.cron_mode`` approve, which auto-approves in cron sessions."""
    section = _section(hermes_config if isinstance(hermes_config, dict) else {}, "approvals")
    found = []
    mode = section.get("mode", "smart")
    if mode is False or (isinstance(mode, str) and mode.strip().lower() == "off"):
        found.append("approvals.mode")
    cron = section.get("cron_mode", "deny")
    # Only "deny" is accepted: YAML reads a bare off/yes/on as a bool, and Hermes
    # maps several spellings to approve, so anything else is refused.
    if not (isinstance(cron, str) and cron.strip().lower() == "deny"):
        found.append("approvals.cron_mode")
    return found


def user_profile_on(hermes_config):
    """The user profile (USER.md in every system prompt) unless explicitly off
    (review H2, ADR 0001, TWIN-SR-DC-02). Hermes's default is on."""
    cfg = hermes_config if isinstance(hermes_config, dict) else {}
    on = []
    for name, value in (("memory.user_profile_enabled",
                         _section(cfg, "memory").get("user_profile_enabled", True)),
                        ("user_profile_enabled", cfg.get("user_profile_enabled", False))):
        if value is None or str(value).strip().lower() not in _OFF:
            on.append(name)
    return on


def replaceable(paths, limit=None):
    """Paths this process could change, replace or create (review H3).

    For each path: the path itself, every ancestor up to the root, and, for a
    directory, everything under it. A path counts when it is writable, or when
    its directory is writable without the sticky bit protecting something
    another user owns (so it could be renamed, removed, or created if missing).
    An ancestor counts when it could be renamed: the twin could then move the
    whole tree aside and put its own in place. Stops after ``limit`` finds."""
    euid = os.geteuid() if hasattr(os, "geteuid") else None
    found, done = [], set()

    def movable(p):
        parent = p.parent
        if parent == p or not os.access(parent, os.W_OK):
            return False
        if not os.path.lexists(p):
            return True                         # missing: it could be created
        sticky = parent.stat().st_mode & stat.S_ISVTX
        return not (sticky and p.lstat().st_uid != euid)

    def check(p, ancestors):
        if str(p) in done:
            return
        done.add(str(p))
        try:
            bad = os.access(p, os.W_OK) or movable(p) or (
                ancestors and any(movable(a) for a in p.parents))
        except OSError:
            bad = True                          # can't tell: count it
        if bad:
            found.append(str(p))

    def full():
        return limit is not None and len(found) >= limit

    for top in paths:
        top = pathlib.Path(os.path.abspath(top))
        check(top, ancestors=True)
        if top.is_dir() and not top.is_symlink():
            for root, dirs, files in os.walk(top):
                for name in dirs + files:
                    check(pathlib.Path(root) / name, ancestors=False)
                    if full():
                        return found
        if full():
            return found
    return found


def _python_code_paths():
    """Every place this interpreter imports code from: ``sys.path`` (standard
    library, site-packages, Hermes itself) and the user site directory when it
    is on, since a planted ``usercustomize.py`` there runs at every start."""
    import site
    import sys
    paths = [p or os.getcwd() for p in sys.path]     # "" means the current directory
    if site.ENABLE_USER_SITE:
        paths.append(site.getusersitepackages())
    return paths


def _test_home(home):
    """A throwaway integration home (tests/integration/setup_home.sh): only with
    TWIN_GUARD_TEST_HOME=1 and a Hermes home under /tmp/, so a line planted in
    a real home's .env can't switch the guard-file check off."""
    if os.environ.get("TWIN_GUARD_TEST_HOME") != "1":
        return False
    try:
        parts = pathlib.Path(home).resolve().parts
    except OSError:
        return False
    return parts[:2] == ("/", "tmp") or parts[:3] == ("/", "private", "tmp")   # macOS


def _live_checks(path):
    """Start-up checks for the real install only (``register`` called by Hermes
    with no arguments): not root, guard files not replaceable, decision log
    outside the plugin directory (review H3)."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise config.ConfigError("Hermes runs as root, so file permissions can't protect "
                                 "twin-guard; run it as the twin's own user")
    plugin_dir = path.resolve().parent
    db = pathlib.Path(config.load(path)["db_path"])
    db = (db if db.is_absolute() else plugin_dir / db).resolve()
    if plugin_dir == db.parent or plugin_dir in db.parents:
        raise config.ConfigError("db_path must be outside the plugin directory, which "
                                 "must not be writable; use an absolute path")
    home = pathlib.Path(os.environ.get("HERMES_HOME") or pathlib.Path.home() / ".hermes")
    if not (home / "config.yaml").is_file():
        raise config.ConfigError(f"no Hermes config at {home / 'config.yaml'}, so it can't "
                                 "be checked; set HERMES_HOME to the twin's Hermes home")
    found = []
    if os.access(plugin_dir.parent, os.W_OK):
        found.append(str(plugin_dir.parent))    # a new plugin beside twin-guard runs too
    found += replaceable([plugin_dir, home / "config.yaml", home / ".env",
                          *_python_code_paths()], limit=6)
    if found and _test_home(home):
        log.warning("twin-guard: TEST HOME, guard files are writable: %s", ", ".join(found[:5]))
        return
    if found:
        raise config.ConfigError(
            "the twin's user could change twin-guard or Hermes settings; make these "
            "read-only to it (root-owned, directory not writable or sticky): "
            + ", ".join(found[:5]) + (f" and {len(found) - 5} more" if len(found) > 5 else ""))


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
        if config_path is None:
            _live_checks(path)
        hermes = hermes_config if hermes_config is not None else _hermes_config()
        on = side_tasks_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes side tasks would send unredacted text; turn off: " + ", ".join(on))
        on = self_learning_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes would change skills without review; set to false: "
                + ", ".join(on))
        on = streaming_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes would send the reply before the output filter; set to false: "
                + ", ".join(on))
        on = approvals_bypassed(hermes)
        if on:
            raise config.ConfigError(
                "Hermes would approve twin-guard's requests without asking anyone; set "
                "approvals.mode to manual or smart and approvals.cron_mode to deny: "
                + ", ".join(on))
        on = user_profile_on(hermes)
        if on:
            raise config.ConfigError(
                "Hermes would put the user profile in every prompt; set to false: "
                + ", ".join(on))
        off = write_approval_off(hermes)
        if hermes_config is None:
            off = sorted(set(off) | set(_hermes_write_approval_off()))
        if off:
            raise config.ConfigError(
                "Hermes would save memory or skill writes without staging; set to true: "
                + ", ".join(off))
        cfg, conn = engine.start(path)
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

#!/usr/bin/env python3
"""Refuse to start the twin unless twin-guard loads fully (review H1).

Hermes 0.19.0 logs a plugin that fails to import or register as a warning and
runs on without it (hermes_cli/plugins.py, ``_load_plugin``), so a broken
deploy would leave the twin with every tool and no guard. Run this with
Hermes's own Python, as the twin's user and with the twin's ``HERMES_HOME``,
before Hermes starts; a systemd unit runs it as ``ExecStartPre`` so a failure
keeps Hermes from starting:

    ExecStartPre=/opt/hermes/venv/bin/python /opt/twin/scripts/preflight.py

It loads plugins the way Hermes does, then checks that twin-guard is enabled,
loaded without error, and wired in full: a start-up refusal leaves it in its
fail-closed wiring, which is safe but means the twin can't work, so that fails
here too and the reason is printed. Because the plugin, ``config.yaml`` and
``.env`` are read-only to the twin's user (review H3), what loads here is what
Hermes will load.
"""

import sys

NAME = "twin-guard"
HOOKS = {"pre_llm_call", "pre_tool_call", "post_tool_call", "transform_tool_result",
         "transform_llm_output"}
MIDDLEWARE = {"llm_request", "llm_execution", "tool_request"}


def problems(manager):
    """What is wrong with twin-guard in a loaded Hermes plugin manager."""
    found = [p for p in getattr(manager, "_plugins", {}).values()
             if getattr(getattr(p, "manifest", None), "name", None) == NAME]
    if not found:
        return [f"{NAME} is not loaded: is it in plugins.enabled and in the plugins directory?"]
    if len(found) > 1:
        return [f"{len(found)} plugins are named {NAME}; keep exactly one"]
    plugin = found[0]
    out = []
    if getattr(plugin, "error", None):
        out.append(f"{NAME} failed to load: {plugin.error}")
    if not getattr(plugin, "enabled", False):
        out.append(f"{NAME} is not enabled")
    missing = sorted(HOOKS - set(getattr(plugin, "hooks_registered", ()) or ()))
    missing += sorted(MIDDLEWARE - set(getattr(plugin, "middleware_registered", ()) or ()))
    if missing:
        out.append(f"{NAME} is in its fail-closed mode (missing: {', '.join(missing)}); "
                   "the start-up refusal is in the log above")
    return out


def main():
    try:
        import hermes_cli.plugins as plugins       # Hermes 0.19.0
        manager = plugins.get_plugin_manager()
        manager.discover_and_load(force=True)
    except Exception as exc:  # noqa: BLE001
        print(f"preflight: can't load Hermes plugins: {exc!r}", file=sys.stderr)
        return 2
    found = problems(manager)
    for line in found:
        print(f"preflight: {line}", file=sys.stderr)
    if not found:
        print(f"preflight: {NAME} loaded and fully wired")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

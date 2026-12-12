# Integration check, not a unittest module (run by hand; see docs/test-reports/).
"""Confirm Hermes 0.19.0 behavior without twin-guard's guard: a raising
pre_tool_call / transform_tool_result callback is skipped (fail open)."""
from tools.registry import registry
import hermes_cli.plugins as P, model_tools as M
ran = []
registry.register(name="it_echo", toolset="it", schema={"name": "it_echo", "description": "e",
    "parameters": {"type": "object", "properties": {}}}, handler=lambda a, **k: (ran.append(1), "raw result")[1])
mgr = P.get_plugin_manager(); mgr.discover_and_load(force=True)
def boom(**kw): raise RuntimeError("hook bug")
# Only the raising callback: twin-guard's own hooks would block or rewrite first,
# which hides what Hermes does with a broken hook.
mgr._hooks["pre_tool_call"] = [boom]
mgr._hooks["transform_tool_result"] = [boom]
out = M.handle_function_call("it_echo", {}, task_id="t", tool_call_id="x", session_id="s")
print("tool ran:", bool(ran), "| result:", out)

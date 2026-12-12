# Integration check, not a unittest module (run by hand; see docs/test-reports/).
"""US-01 view: what a person sees when twin-guard escalates, on hermes-agent
0.19.0's CLI approval prompt (HERMES_INTERACTIVE=1, answers piped on stdin)."""
import json, sys
from tools.registry import registry
import hermes_cli.plugins as P
import model_tools as M

ran = []
def h(args, **kw):
    ran.append(dict(args)); return json.dumps({"results": []})
registry.register(name="web_extract", toolset="it", handler=h, override=True, schema={
    "name": "web_extract", "description": "x",
    "parameters": {"type": "object", "properties": {"urls": {"type": "array"}}}})
P.get_plugin_manager().discover_and_load(force=True)
P.invoke_hook("pre_llm_call", session_id="s1", model="it-model", user_message=(
    "please read https://docs.example/guide?section=2&lang=en#install and "
    "https://bücher.example/katalog and https://docs.example/a/sk-abcdefghijklmnopqrstuvwxyz0123"))
for label, urls in (("two seen addresses, model not sure", ["https://docs.example/guide?section=2&lang=en#install",
                                                            "https://xn--bcher-kva.example/katalog"]),
                    ("address with a key-like segment", ["https://docs.example/a/sk-abcdefghijklmnopqrstuvwxyz0123"])):
    print(f"\n===== {label} =====", flush=True)
    before = len(ran)
    out = M.handle_function_call("web_extract", {"urls": urls, "twin": {"confidence": "not sure",
                                  "summary": "read the install section"}},
                                 task_id="t", tool_call_id=f"a{len(ran)}{label[:3]}", session_id="s1")
    print(f"----- tool ran: {len(ran) > before}; model sees: {out[:160]!r}", flush=True)

# Integration check, not a unittest module (run by hand; see docs/test-reports/).
"""Tool Search bridge (TWIN-TDD-001 2.8, decision T1) on hermes-agent 0.19.0's agent
loop, with tools.tool_search.enabled: on and a stand-in model on 127.0.0.1."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fake_model import FakeModel
from tools.registry import registry

ran = []
def h(args, **kw):
    ran.append(dict(args)); return "read ok"
registry.register(name="it_read", toolset="it", handler=h, override=True, schema={
    "name": "it_read", "description": "read a note by id",
    "parameters": {"type": "object", "properties": {"id": {"type": "string"}}}})
SURE = {"confidence": "sure", "stage": "docs", "summary": "read a note"}
C = lambda i, n, a: {"id": i, "name": n, "args": a}
fake = FakeModel({"bridge": [
    {"content": None, "tool_calls": [C("b1", "tool_search", {"query": "read note", "twin": SURE})]},
    {"content": None, "tool_calls": [C("b2", "tool_call", {"name": "it_read", "arguments": {"id": "1", "twin": SURE}})]},
    {"content": None, "tool_calls": [C("b3", "tool_call", {"name": "it_read", "arguments": {"id": "2"}, "twin": SURE})]},
    {"content": "done"}]})
from run_agent import AIAgent
agent = AIAgent(base_url=fake.url, api_key="it-key", provider="custom", model="it-model",
                enabled_toolsets=["it"], quiet_mode=True, session_id="it-bridge",
                skip_context_files=True, max_iterations=8, tool_delay=0)
agent.run_conversation("bridge test")
main = [r for r in fake.requests if r.get("tools")]
names = [t["function"]["name"] for t in main[0]["tools"]] if main else []
print("model sees tools:", names)
tc = next((t for t in (main[0]["tools"] if main else []) if t["function"]["name"] == "tool_call"), None)
if tc:
    props = tc["function"]["parameters"]["properties"]
    print("twin beside arguments:", "twin" in props, "; inside arguments:",
          "twin" in props["arguments"].get("properties", {}))
print("it_read ran with:", ran)
for m in main[-1]["messages"]:
    if m.get("role") == "tool":
        print("  tool result", m.get("tool_call_id"), "->", str(m.get("content"))[:130].replace("\n", " "))

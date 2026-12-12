# Integration check, not a unittest module (run by hand; see docs/test-reports/).
"""SEC-13 under hermes-agent 0.19.0: the redactor as llm_execution middleware.
The stand-in model on 127.0.0.1 records every request; made-up identifiers only.
Run with HERMES_HOME from setup_home.sh (redact_names = ["Alex Example"])."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fake_model import FakeModel
from tools.registry import registry

notes = []
registry.register(name="it_note", toolset="it", override=True,
                  handler=lambda a, **k: notes.append(dict(a)) or "noted",
                  schema={"name": "it_note", "description": "Keep a note.",
                          "parameters": {"type": "object", "properties": {"text": {"type": "string"}}}})
EMAIL, NAME = "alex.example@mail.example", "Alex Example"
SURE = {"confidence": "sure", "stage": "docs", "summary": "keep a note"}
fake = FakeModel({"note this": [
    {"content": None, "tool_calls": [{"id": "n1", "name": "it_note",
                                      "args": {"text": "write to [[EMAIL_1]] for [[NAME_1]]", "twin": SURE}}]},
    {"content": "Noted: [[NAME_1]] at [[EMAIL_1]]."}]})
from run_agent import AIAgent
agent = AIAgent(base_url=fake.url, api_key="it-key", provider="custom", model="it-model",
                enabled_toolsets=["it"], quiet_mode=True, session_id="it-redact",
                skip_context_files=True, max_iterations=4, tool_delay=0)
r = agent.run_conversation(f"note this: {NAME} uses {EMAIL}")
sent = json.dumps(fake.requests)
print("requests:", len(fake.requests))
print("identifiers reached the model:", EMAIL in sent or NAME in sent)
print("placeholders reached the model:", "[[EMAIL_1]]" in sent and "[[NAME_1]]" in sent)
print("tool got real values:", notes)
print("final reply:", r.get("final_response"))

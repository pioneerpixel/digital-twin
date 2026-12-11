# Test Completion Report: twin-guard on hermes-agent 0.19.0 (integration)

Unique identifier: TWIN-TCR-001 · Issuing organization: {org} · Approval authority: {principal.name}
Status: draft · Date: 2026-12-11 · Prepared by: {principal.name}
Template: templates/test-completion-report.md (aligned with the structure of
ISO/IEC/IEEE 29119-3:2021, 7.4; UNCONFIRMED)

## Change history  (29119-3 5.2.4)

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-11 | First run of IT-1 to IT-5 against a pinned install |

## 1. Introduction and scope  (29119-3 5.2.6, 5.2.7)
Integration tests IT-1 to IT-5 of TWIN-TP-001 0.1, the condition for accepting ADR 0001.
Item under test: twin-guard at the main branch after PR 3, loaded by hermes-agent 0.19.0
through Hermes's own plugin loader. No model was called.

## 2. References  (29119-3 5.2.8)
TWIN-TP-001 0.1 (sections 8, 10.4); TWIN-TDD-001 0.1; TWIN-EVAL-001 0.1, gap 7;
ADR 0001. Scripts and lock file: `tests/integration/`.

## 3. Summary of testing performed  (29119-3 7.4.2)

Environment: a throwaway Python 3.12 virtual environment on a Linux x86_64 cloud
sandbox; `hermes-agent==0.19.0` and 60 dependencies installed with
`pip install --require-hashes` from the lock in `tests/integration/`. The wheel's
SHA-256 (bd0bac01...f327f) matches PyPI's listing. A temporary `HERMES_HOME` held
`config.yaml` (`plugins.enabled: [twin-guard]`), the plugin and a test `twin.toml`.
Three stand-in tools (`it_fetch`, `it_echo`, `it_send`) were registered so no real tool
touched the network. Calls went through `model_tools.handle_function_call`.

| Test | Expected | Result |
|---|---|---|
| Load | Hermes discovers and enables twin-guard; 2 hooks, 2 middleware registered | pass |
| IT-1 block | unseen address: tool does not run, model gets the block message | pass |
| IT-1 fail closed | internal error in `pre_tool_call`: tool does not run | pass (twin-guard's guard blocks) |
| IT-1 Hermes alone | a raising hook without the guard | tool runs, raw result returned: fail open confirmed (`it_failopen.py`) |
| IT-2 approval | `approve` escalates to Hermes's approval gate with twin-guard's message | pass; with no interactive user or gateway, Hermes blocks (fail closed) and shows the full message |
| IT-3 transform | result sanitized (tag characters gone) and labeled untrusted | pass |
| IT-3 fail closed | internal error in `transform_tool_result` | pass (result withheld) |
| Sidecar | `twin` added to all tool schemas by `llm_request`; stripped before the tool runs | pass |
| IT-5 tool paths | middleware then `pre_tool_call`, with `tool_call_id`, on every dispatch path | pass by source reading (see 4) |

IT-4 (`transform_llm_output`) was not run: twin-guard does not use that hook yet.

## 4. Deviations from planned testing  (29119-3 7.4.3)
- No agent loop or model: the agent's sequential and concurrent paths
  (`agent/tool_executor.py`, `agent/agent_runtime_helpers.py`) were checked by reading:
  both apply `tool_request` middleware and then `resolve_pre_tool_block` with the call's
  `tool_call_id`, then dispatch with both steps skipped, so each runs once.
- The approval prompt was not answered by a person (no TTY); what a person sees in the
  CLI or a gateway (US-01) is still open.

## 5. Test completion evaluation  (29119-3 7.4.4)
On the pinned version the hooks block, escalate and transform as the source shows, and
twin-guard's own error handling closes the fail-open gap. This meets ADR 0001's stated
acceptance condition, apart from IT-4 and the human view of an approval prompt.

## 6. Factors that blocked progress  (29119-3 7.4.5)
None.

## 7. Test measures  (29119-3 7.4.6)
9 checks run; 8 pass as expected; 1 confirms the known Hermes fail-open behavior.

## 8. Residual risks  (29119-3 7.4.7)
- The Tool Search bridge (`tool_call`): the agent unwraps it before middleware and
  hooks, so `pre_tool_call` sees the underlying tool's name (`agent/tool_executor.py`).
  The sidecar, though, is added to the bridge's schema, not to the underlying tool's,
  so calls through the bridge arrive without one and always escalate. Safe, but noisy:
  decide whether to disable the bridge.
- `code_execution` calls tools from inside a sandbox; it stays disabled (ADR 0001).
- Not run under a real model, so provider handling of the sidecar schema is unchecked.
- The lock file is for Linux x86_64; another platform needs its own hashed lock.

## 9. Test deliverables  (29119-3 7.4.8)
`tests/integration/it_run.py`, `tests/integration/it_failopen.py`, the lock file, this
report.

## 10. Reusable test assets  (29119-3 7.4.9)
Rerun on every Hermes upgrade (ADR 0001, Consequences): build a venv from a hashed lock,
set `HERMES_HOME` to a temporary directory as in section 3, run both scripts.

## 11. Lessons learned  (29119-3 7.4.10)
Reading the source first found the fail-open behavior before any code depended on it.

## 12. Glossary  (29119-3 5.2.9)
As in TWIN-TP-001.

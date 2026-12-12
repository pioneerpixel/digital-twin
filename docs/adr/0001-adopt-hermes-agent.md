# ADR 0001: Adopt Hermes Agent as the harness, extended by one plugin

## Context
The twin needs a harness: the code around the model that runs tools, enforces six of
the seven security layers and writes the decision log (TWIN-SRS-001). The principal's
rule is to reuse proven work before building (TWIN-SR-DC-01). Hermes Agent (Nous
Research, MIT, Python) was evaluated against all 52 requirements (TWIN-EVAL-001).
Findings: its plugin hooks can block or escalate any tool call (`pre_tool_call`),
replace tool results before the model sees them
(`transform_tool_result`) and replace the model's output before delivery
(`transform_llm_output`). Memory and skill writes can be staged for the principal's
review. Tools can be disabled one by one. Correction from reading the 0.19.0 source
(not the docs): a hook callback that raises an error is logged and skipped, so the tool
runs and the unchanged result reaches the model (fail open). Only an `approve`
escalation whose approval gate errors, denies or times out is blocked (fail closed).
No hook timeout was found. Conflicts: it loads a user profile (USER.md)
into the system prompt; its email gateway auto-replies over SMTP; its default installer
is `curl | bash`.

## Decision
We will adopt Hermes Agent as the harness and add the twin's code layers as one Python
plugin, "twin-guard", plus a locked-down `config.yaml`:
- twin-guard carries the ask/act gate, the seen-address and path rules, the sanitizer
  and untrusted label, identifier redaction, the output filter, the decision log, and
  the twin's own tools (save source, propose note, write draft file).
- Config: `user_profile_enabled: false`; `memory.write_approval: true`;
  `skills.write_approval: true`; disabled: terminal, code execution, browser, computer
  use, delegation, cron and the email gateway; file tools path-checked by twin-guard.
  Hermes's messaging gateways stay available as the principal's interface, with the
  allowlist set to the principal's accounts only (TWIN-SR-IF-01).
- Every twin-guard hook catches its own errors and fails closed itself: `pre_tool_call`
  returns block, `transform_tool_result` and `transform_llm_output` return a
  withheld-content placeholder. twin-guard does not rely on Hermes to fail closed.
- Install a pinned release from PyPI with hashes, not the install script. Pin the
  plugin's own dependencies the same way.

## Status
Accepted (Dec 11, 2026), on hermes-agent 0.19.0 (PyPI wheel sha256
bd0bac012aee38a60894781f4597dc29ee7bedb3448540249921f10d3bef327f). Proposed earlier the
same day. The acceptance condition was met in TWIN-TCR-001: on a hashed, pinned
install, twin-guard's hooks block, escalate and transform as the source shows, and
twin-guard's own error handling fails closed when a hook raises.
Open points (follow-ups, not conditions): IT-4 (`transform_llm_output`) once the output
filter uses it; what a person sees in a real approval prompt (US-01); calls through the
Tool Search bridge arrive without the sidecar and always escalate.
Amended Dec 12, 2026 (TWIN-TCR-002): the three open points are closed. The config also
sets `tools.tool_search.enabled: off` (decision T1, TWIN-TDD-001 2.8) and keeps
streaming off (`streaming.enabled: false`, `display.streaming: false`), because
`transform_llm_output` sees only the final reply. YOLO mode stays off.

## Consequences
- Positive: no harness to build; the twin's own code is one plugin, small enough to
  review in full; security layers sit in hooks that twin-guard makes fail closed.
- Negative: the plugin runs inside Hermes's process, so a bug in either can bypass the
  other; Hermes and the plugin must be pinned and reviewed together (Trusting Trust).
  Hook behavior may change between Hermes versions: re-run the twin's test set on every
  upgrade and bump `twin_prompt_version`. Hermes skips a hook that raises, so a bug
  in twin-guard's error handling would silently switch a layer off; the catch-all in
  each hook is safety-critical and tested.
- Neutral: Hermes's own session store (`state.db`) exists alongside the twin's
  decision log (ADR 0004); the twin's records don't depend on it.

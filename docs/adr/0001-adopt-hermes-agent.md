# ADR 0001: Adopt Hermes Agent as the harness, extended by one plugin

## Context
The twin needs a harness: the code around the model that runs tools, enforces six of
the seven security layers and writes the decision log (TWIN-SRS-001). The principal's
rule is to reuse proven work before building (TWIN-SR-DC-01). Hermes Agent (Nous
Research, MIT, Python) was evaluated against all 52 requirements (TWIN-EVAL-001).
Findings: its plugin hooks can block or escalate any tool call and fail closed
(`pre_tool_call`), replace tool results before the model sees them
(`transform_tool_result`) and replace the model's output before delivery
(`transform_llm_output`). Memory and skill writes can be staged for the principal's
review. Tools can be disabled one by one. Conflicts: it loads a user profile (USER.md)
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
- Install a pinned release from PyPI with hashes, not the install script. Pin the
  plugin's own dependencies the same way.

## Status
Proposed (Dec 11, 2026). Accept after a first install confirms the hooks behave as
documented (block, fail closed, transform), on the pinned version.

## Consequences
- Positive: no harness to build; the twin's own code is one plugin, small enough to
  review in full; security layers sit in hooks that fail closed.
- Negative: the plugin runs inside Hermes's process, so a bug in either can bypass the
  other; Hermes and the plugin must be pinned and reviewed together (Trusting Trust).
  Hook behavior may change between Hermes versions: re-run the twin's test set on every
  upgrade and bump `twin_prompt_version`.
- Neutral: Hermes's own session store (`state.db`) exists alongside the twin's
  decision log (ADR 0004); the twin's records don't depend on it.

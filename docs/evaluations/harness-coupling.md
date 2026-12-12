# Evaluation: how tightly twin-guard is tied to Hermes Agent

Document ID: TWIN-EVAL-002 · Version: 0.2 · Date: 2026-12-12 · Status: draft
Prepared by: {principal.name}
Against: digital-twin `main` at feb5591 (after PR #8), hermes-agent 0.19.0 (pinned).
Feeds: ADR 0006 (harness-neutral core, harness adapter).

## 1. Question and method

Question: if the twin moved to another harness, how much of twin-guard would have to
change? The target layout is ports and adapters (also called hexagonal architecture):
a core that holds every twin rule and never imports the harness, and a thin adapter
that turns the harness's hooks into calls on the core. The core defines what it needs
(the "ports"); the adapter supplies it. This is dependency inversion (the D in SOLID),
and it is what lets the core stay closed for modification while new harnesses are
added by extension (the O).

Method: read every module in `plugins/twin-guard/` and list each place that
(a) imports Hermes, (b) uses a Hermes API, or (c) relies on a data shape or behavior
that only Hermes defines. Hermes behavior is cited from the 0.19.0 source as already
recorded in TWIN-TDD-001 and TWIN-EVAL-001; nothing new was read from Hermes for this
report. No code was changed.

A second kind of coupling is kept apart: the model provider's wire format (the
OpenAI-style chat request and response). That belongs to the provider, not the
harness, and most harnesses pass it through, so it is listed separately in section 4.

## 2. Summary

- Already harness-neutral (about 955 of 1,365 lines, roughly 70%): `addresses`,
  `config`, `decision_log`, `gate`, `label`, `output_filter`, `redactor`, `sanitizer`
  and most of `sidecar`. None imports Hermes. Their only Hermes traces are comments
  and one constant (C8, C9).
- Mixed (410 lines): `hooks.py` (339) and `__init__.py` (71). Both are where Hermes is
  meant to live, but `hooks.Guard` also holds the twin's decision logic: the order in
  which rules run, the approval text, the seen-set bookkeeping and the log rows. That
  logic is harness-neutral in substance but written in Hermes's terms (hook names,
  keyword arguments, return directives).
- Direct Hermes imports: two, both lazy (inside a function) and both in the mixed
  files (C3, C4). No core module imports Hermes today, but nothing enforces that.

Verdict: the split is mostly there already. The one real knot is `hooks.Guard`, which
is both the adapter and the rule engine. Untying it is a move of existing code, not a
rewrite.

## 3. Coupling points

| # | Where | What ties it to Hermes | Kind | Belongs in |
|---|---|---|---|---|
| C1 | `__init__.py` `register(ctx)`; `plugin.yaml`; hyphenated directory and relative imports | Hermes's directory-plugin layout and entry point | packaging | adapter |
| C2 | `hooks.wire`; `__init__.register` error path | `ctx.register_hook`, `ctx.register_middleware`, `ctx.register_command` with Hermes hook names (`pre_tool_call`, `llm_request`, `llm_execution`, `tool_request`, `post_tool_call`, `transform_tool_result`, `transform_llm_output`) | API | adapter |
| C3 | `__init__._hermes_config` | imports `hermes_cli.config.load_config_readonly` | import | adapter |
| C4 | `hooks.Guard._shown_in_full` | imports `agent.redact.redact_sensitive_text` to check that an approval prompt is shown unshortened (US-01) | import | adapter (behind a port: "would this text be shown in full?") |
| C5 | `__init__.side_tasks_on` | reads Hermes config keys `compression.enabled` and `auxiliary.title_generation.enabled` and knows their defaults (decision R2). Pending work in the "Gate Hermes self-learning writes" thread adds `self_learning_on` beside it (Hermes `memory.nudge_interval`, `skills.creation_nudge_interval`, `curator.enabled`, maybe `*.write_approval`): same kind | behavior | adapter (behind a port: "list harness features that bypass the redactor") |
| C6 | `hooks.block`, `Guard._decide`, `Guard.llm_request`, `Guard.tool_request`, `Guard.transform_llm_output` | return values in Hermes's directive shapes: `{"action": "block" / "approve", "message"}`, `{"request": ...}`, `{"args": ...}`; empty string means "keep raw reply" | API | adapter (core returns a plain decision and text) |
| C7 | every `Guard` hook method | Hermes keyword arguments (`tool_call_id`, `session_id`, `turn_id`, `user_message`, `response_text`, `status`, `**_` for extras) | API | adapter (core takes its own named parameters) |
| C8 | `hooks.Guard.post_tool_call` | parses Hermes's built-in tool results: `web_search` as `data.web[].url`, `web_extract` as `results[].url / content / error` | data shape | adapter (one parser per harness tool, keyed by `seeds`) |
| C9 | `sidecar.BRIDGE_CALL` and the branch in `add_to_request` | Hermes Tool Search bridge `tool_call(name, arguments)` and how Hermes unwraps it (decision T1) | data shape | adapter (core takes "tools whose sidecar goes inside `arguments`" as a parameter) |
| C10 | `decision_log.STATUS` | the status words Hermes passes to `post_tool_call` (`ok`, `error`, `timeout`, `blocked`, `cancelled`) | vocabulary | adapter maps harness words to `OK` / `ERROR` / `UNSET`; core keeps only the three codes |
| C11 | `hooks.guarded` and the catch-all in `Guard.llm_execution` | compensate for Hermes failing open when a callback raises (TWIN-EVAL-001 4.7) | behavior | adapter (each harness needs its own fail-closed wrapping; the core may raise) |
| C12 | `Guard.pre_llm_call` (`self.models`) and the release check in `pre_tool_call` | the model name Hermes reports at `pre_llm_call` | data source | core keeps the check; adapter supplies the model name |
| C13 | `twin.example.toml`, `config.py` docstring | tool names `web_search`, `web_extract`, `tool_call`, and `verdict_command` "adds /verdict in Hermes" | configuration | stays in `twin.toml` (it describes this deployment), but tool names are the harness's names |
| C14 | `tests/test_hooks.py`, `tests/integration/` | tests drive the Hermes-shaped callbacks; integration runs real Hermes | tests | core tests move to the core API; adapter keeps thin wiring tests and the integration runs |

Comments that only cite Hermes as the reason for a lock or a choice (`decision_log`
thread lock, `redactor` per-session tables) are not coupling: the code works the same
under any caller.

## 4. Provider-format coupling (not harness)

| # | Where | What | Note |
|---|---|---|---|
| P1 | `redactor.redact_request`, `restore_response`, `stub_request` | walks an OpenAI-style chat request (`messages`, `tools`, `tool_choice`) and response (`choices[].message.content`, `tool_calls[].function.arguments`) | tied to the provider API, which Kilo.ai and most gateways share. Another harness on the same provider would hand over the same shape. Keep in core; add a shape only when a provider needs it. |
| P2 | `sidecar._schema_of`, `_name_of` | finds the parameter schema in chat-completions, responses and messages tool shapes | already format-tolerant; same note as P1 |

## 5. What a core API could look like

Inbound port (what any adapter calls), written as plain Python with the twin's own
words, not a harness's:

| Core call | Today inside | Returns |
|---|---|---|
| `note_user_message(session, text, model)` | `pre_llm_call` | nothing |
| `offer_sidecar(request)` / `take_sidecar(call_id, args)` | `llm_request`, `tool_request` | new request; args without sidecar |
| `check_tool_call(session, turn, call_id, tool, args)` | `pre_tool_call`, `_decide` | `Decision` (allow / escalate / block) plus message text |
| `tool_finished(call_id, status_code)` and `add_seen(session, urls, origin)` | `post_tool_call` | nothing |
| `clean_tool_result(tool, text)` | `transform_tool_result` | labeled, sanitized text |
| `filter_reply(text)` | `transform_llm_output` | filtered text |
| `redact(session, request)` / `restore(session, response)` | `llm_execution` | redacted request; restored response |

Outbound ports (what the core asks of the harness, supplied by the adapter): "would
this approval text be shown in full?" (C4), "which harness features send text around
the redactor?" (C5), and "which tools wrap other tools' arguments?" (C9).

With that in place a second harness needs: an entry point, a hook-to-call mapping,
result parsers for its own web tools, its own fail-closed wrapping, and answers to the
three outbound questions. The rules, the config, the log and the filters stay as they
are.

## 6. Options for the code (for decision)

| | Option | Effort | For | Against |
|---|---|---|---|---|
| A | Record the rule only: ADR 0006 plus a test that fails if any core module imports `hermes_cli`, `agent` or `tools`. Leave `hooks.Guard` as it is. | small | no code moves; stops new coupling | the rule engine stays written in Hermes's terms; a second harness would still mean untangling `Guard` first |
| B | Split inside the plugin: move the logic of `hooks.Guard` into a new harness-neutral module (`engine.py`) with the API in section 5; `hooks.py` and `__init__.py` become the Hermes adapter (C1 to C11 live only there); add the import-boundary test. One plugin directory, no packaging change. | medium (a move of about 200 lines plus test updates; behavior unchanged, all 158 tests must still pass) | the rule from ADR 0006 holds in code and is tested; new harness = new adapter file | one more module; test churn in `test_hooks.py` |
| C | Separate package: `twin_core` as its own installable package that the Hermes plugin depends on. | large | cleanest boundary; reusable without the plugin directory | packaging, pinning with hashes and install steps for a second harness we don't have; premature |

Decided (principal, Dec 12, 2026): B. Design in TWIN-TDD-002.

Recommendation was: B, as its own batch after the self-learning gate work lands, so the
two threads don't edit `hooks.py` and `__init__.py` at the same time. A is a subset of
B and could go first if B waits.

## 7. Limits

- Counts are lines of source including comments and blank lines.
- The core API in section 5 is a sketch to make the options concrete; names and
  signatures would be settled in a design (TWIN-TDD-001 or a new TDD) before any move.
- No second harness was examined. The adapter boundary is drawn from what twin-guard
  needs, not from another harness's hooks.

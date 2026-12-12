# Technical Design Document: twin-guard engine and Hermes adapter

Document ID: TWIN-TDD-002 · Version: 0.2 · Date: 2026-12-12 · Status: implemented
Author: {principal.name} · Reviewers: {principal.name}
Template: templates/design-proposal.md (house template; KEP crosswalk)

Draft markers: "?" = not yet confirmed by the principal; a check mark = confirmed.
Implements ADR 0006 by option B of TWIN-EVAL-002 section 6 (chosen by the principal,
Dec 12, 2026). Hermes facts are the ones already recorded in TWIN-TDD-001; nothing new
is read from Hermes here.

## 1. Context and objectives

### 1.1 Introduction
`hooks.Guard` is both the Hermes adapter and the twin's rule engine (TWIN-EVAL-002).
This design moves the rule logic into a new harness-neutral module, `engine.py`, with
an API in the twin's own words. `hooks.py` and `__init__.py` keep only what is
Hermes's: hook names, keyword arguments, return directives, tool result shapes, config
keys and fail-closed wrapping. Behavior does not change.

### 1.2 Goals & Non-Goals
Goals:
- G1. No core module imports a harness package or a non-standard-library package, and
  a test enforces it (ADR 0006).
- G2. Every coupling point C1 to C11 in TWIN-EVAL-002 sits in the adapter afterwards.
- G3. No behavior change: every existing test passes. Only tests that call the two
  changed core functions (`sidecar.add_to_request` for the bridge, `decision_log.close_row`
  with Hermes status words) change their call, as listed in 2.2. The Hermes-shaped tests in
  `tests/test_hooks.py` pass without edits, which shows the adapter still does what
  `Guard` did.
- G4. New Hermes-specific code from the self-learning work (start-up checks on Hermes
  config keys) lands in the adapter.

Non-Goals: a second adapter; a separate installable package (option C); new rules;
changing `twin.toml`; the provider wire format (TWIN-EVAL-002 section 4).

### 1.3 Success Evaluation
- The import-boundary test passes, and fails when a harness import is added to a core
  module (checked once by hand).
- Unit tests: all pass (158 at main feb5591, plus the self-learning batch's tests).
  `tests/test_hooks.py` unchanged.
- Integration: `tests/integration/it_agent.py` and `it_run.py` pass on pinned
  hermes-agent 0.19.0 in a throwaway venv, as in TWIN-TCR-002.
- `grep -n "hermes\|agent\.redact" plugins/twin-guard/` hits only `__init__.py`,
  `hooks.py`, `plugin.yaml` and comments.

## 2. Proposed solution

### 2.1 System Architecture Overview

```
Hermes hooks and middleware
        |
  hooks.py + __init__.py   (Hermes adapter: names, kwargs, directives, parsers,
        |                   config checks, fail-closed wrapping)
        v
  engine.Engine            (core: rule order, approval text, seen sets, sidecars,
        |                   log rows, model check)
        v
  addresses  config  decision_log  gate  label  output_filter  redactor
  sanitizer  sidecar       (core modules, unchanged except as noted in 2.2)
```

A module is core unless it is on the adapter list (`__init__.py`, `hooks.py`). So a new
file is held to the core rule by default.

### 2.2 Component Details

**engine.py (new, core).** Holds what `hooks.Guard` holds today: config, decision-log
connection, seen sets per session, pending sidecars per call, model per session, trace
per turn, open log rows per call, the lock, the redactor. Its public API:

| Call | Replaces | Returns or does |
|---|---|---|
| `Engine(config, conn, shown_in_full=None, wrapped_tools=())` | `Guard(config, conn)` | `shown_in_full(text) -> bool` is supplied by the adapter; when None, approval text counts as not shown in full and the call is blocked (fails closed, as today outside Hermes). `wrapped_tools`: tools whose sidecar goes inside `arguments` |
| `note_user_message(session, text, model=None)` | `pre_llm_call` | records the model; seeds addresses the person typed (origin "principal") |
| `offer_sidecar(request)` | `llm_request` | new request with the sidecar in every tool schema |
| `take_sidecar(call_id, args)` | `tool_request` | args without the sidecar; keeps the sidecar for the call |
| `check_tool_call(session, turn, call_id, tool, args)` | `pre_tool_call`, `_decide`, `_approval_text` | `Check(decision, message)`: a `gate.Decision` and text (None when allowed). Opens the log row |
| `tool_finished(call_id, status_code)` | first half of `post_tool_call` | closes the log row; `status_code` is `OK`, `ERROR` or `UNSET` |
| `seed_search(session, urls)` / `seed_pages(session, pages)` | second half of `post_tool_call` | sanitizes and adds search result addresses (origin "search") or links found in `(url, content)` pages (origin "link") |
| `clean_tool_result(tool, text)` | `transform_tool_result` | sanitized, labeled text |
| `filter_reply(text)` | `transform_llm_output` | filtered text; may be empty |
| `redact(session, request)` / `restore(session, response)` | inside `llm_execution` | redacted request; restores the response in place. May raise: the adapter handles errors |

`engine.start(config_path)` takes over start-up from `register`: load `twin.toml`, open
the database, record the release; returns `(config, conn)` or raises. The engine itself
raises on internal errors; it does not wrap itself, because how to fail closed depends
on the harness.

**hooks.py (adapter).** `Guard` becomes a thin class that holds an `Engine` and
exposes Hermes's callbacks with Hermes's keyword arguments. Each callback translates
and delegates:
- `pre_tool_call`: calls `check_tool_call`; maps `ALLOW -> None`,
  `BLOCK -> {"action": "block", ...}`, `ESCALATE -> {"action": "approve", ...}`.
- `post_tool_call`: maps Hermes status words (`ok`, `error`, `timeout`, `blocked`,
  `cancelled`) to codes and calls `tool_finished`; parses Hermes `web_search`
  (`data.web[].url`) and `web_extract` (`results[].url, content, error`) results by the
  tool's `seeds` value and calls `seed_search` or `seed_pages`.
- `transform_llm_output`: empty result becomes the withheld text (Hermes keeps the raw
  reply on an empty string).
- `llm_execution`: the existing never-raise-before-`next_call` logic, calling
  `redact` / `restore`.
- Supplies `shown_in_full` from `agent.redact.redact_sensitive_text` and
  `wrapped_tools={"tool_call"}` (Tool Search bridge, decision T1).
- Keeps `guarded`, `wire`, `verdict_command` and the `config_error_*` callbacks.
The test-facing names (`hooks.Guard`, `Guard.redact`, `hooks.wire`, `hooks.block`,
`ERROR_MARKER`, `WITHHELD`, `REPLY_WITHHELD`) stay, so `tests/test_hooks.py` runs
unchanged (confirmed in TWIN-TCR-006).

**__init__.py (adapter).** `register(ctx)` keeps the Hermes start-up checks
(`side_tasks_on`, and `self_learning_on` from the self-learning batch), calls
`engine.start`, builds the `Engine` and wires it.

**Changes to core modules.**
- `sidecar`: drop `BRIDGE_CALL`; `add_to_request(request, wrapped=())` takes the
  wrapped tool names. The default leaves the bridge branch off, so calling it without
  the argument changes only the bridge case. Tests that cover the bridge pass
  `wrapped={"tool_call"}`.
- `decision_log`: `close_row(..., status_code)` takes `OK` / `ERROR` / `UNSET`
  directly; anything else is stored as `ERROR` (same fallback as today). The Hermes word
  map moves to `hooks.py`.
- Comments that name Hermes only as context stay (TWIN-EVAL-002 section 3, last
  paragraph).

**tests/test_boundary.py (new).** Parses every core module with `ast` (no import, no
execution) and fails if it imports a harness package (`hermes_cli`, `agent`, `tools`,
`hermes_plugins`), a module not in `sys.stdlib_module_names`, or an adapter module
(`hooks`, the package `__init__`). Relative imports between core modules are allowed.

**tests/test_engine.py (new).** Drives `Engine` directly with no fake Hermes context:
one test per public call, plus the `shown_in_full=None` fail-closed case.

### 2.3 Security & Privacy
The trust boundary does not move: the engine and adapter run in Hermes's process as
today. Fail-closed handling stays where Hermes needs it (the adapter), and the engine
raising instead of returning a fallback means an adapter that forgets to wrap a call
would fail open under Hermes. That is why `guarded` stays on every callback and the
SEC-10 tests in `test_hooks.py` stay unchanged. Default for `shown_in_full` is "no",
so a missing check blocks instead of asking with shortened text.

### 2.4 Sequence Diagram(s)
A gated tool call after the split:

```
Hermes            hooks.Guard (adapter)          engine.Engine (core)
  | tool_request ->  take_sidecar(id, args) -------> keep sidecar
  | pre_tool_call -> check_tool_call(...) ---------> rules, gate, log row
  |               <- {"action": ...} or None  <---- Check(decision, text)
  | post_tool_call-> map status; parse result ----> tool_finished; seed_*
  | transform_tool_result -> clean_tool_result ----> sanitize + label
```

## 3. Further Considerations

### 3.1 Alternatives considered
Options A (rule and import test only) and C (separate package) in TWIN-EVAL-002
section 6. Also considered: rename `hooks.py` to `hermes_adapter.py`. Not done now:
it breaks every test import and gains only a name; can follow if a second adapter
arrives.

### 3.2 Risks and Trade-offs
- R1. The move silently changes a rule. Mitigated by G3: the Hermes-shaped tests stay
  unchanged and the integration run repeats.
- R2. Edit conflicts with the self-learning work in `__init__.py` and
  `hook-wiring.md`. Mitigated: code moves start only after that batch merges, from the
  new `main`.
- R3. The engine raises where `Guard` used to swallow. Mitigated by `guarded` on every
  adapter callback (2.3).

### 3.3 Future Goals
A second adapter only when a second harness is actually chosen. If it comes, the
three outbound questions (shown in full, side tasks that bypass the redactor, wrapped
tools) are the parts to answer for it.

## Test Plan
Unit: `test_boundary.py`, `test_engine.py`, all existing suites. Integration: repeat
TWIN-TCR-002's fake-model run on pinned hermes-agent 0.19.0; results go in a short test
completion report.

## Implementation History
- 2026-12-12: draft 0.1 (option B chosen by the principal).
- 2026-12-12: 0.2 implemented. 189 unit tests; `test_hooks.py` unchanged; integration
  outputs match `main` under hermes-agent 0.19.0 (TWIN-TCR-006). The Hermes word map is
  `hooks.STATUS`; the bridge name is `hooks.WRAPPED_TOOLS`.

## References
ADR 0001, ADR 0006; TWIN-EVAL-002; TWIN-TDD-001 (2.2, 2.6, 2.8, 2.10); TWIN-TCR-002.

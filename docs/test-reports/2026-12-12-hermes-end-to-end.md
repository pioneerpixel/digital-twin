# Test Completion Report: twin-guard end to end on hermes-agent 0.19.0

Unique identifier: TWIN-TCR-002 · Issuing organization: {org} · Approval authority: {principal.name}
Status: draft · Date: 2026-12-12 · Prepared by: {principal.name}
Template: templates/test-completion-report.md (aligned with the structure of
ISO/IEC/IEEE 29119-3:2021, 7.4; UNCONFIRMED)

## Change history  (29119-3 5.2.4)

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-12 | First end-to-end run: decision log, approval view, IT-4, Tool Search bridge |

## 1. Introduction and scope  (29119-3 5.2.6, 5.2.7)
Follows TWIN-TCR-001, which drove tools through `model_tools.handle_function_call`
without an agent loop. This run uses Hermes's own agent loop
(`run_agent.AIAgent.run_conversation`), so every hook gets the arguments Hermes really
passes: `pre_llm_call` with the model, `turn_id`, parallel dispatch, `post_tool_call`
status. Items under test: the decision log writer (TWIN-TDD-001 2.6), the approval
prompt as a person sees it (US-01), the output filter (2.7, IT-4) and the Tool Search
bridge handling (2.8, decision T1). It also covers the ADR 0001 follow-ups.

## 2. References  (29119-3 5.2.8)
TWIN-TP-001 (10.4); TWIN-TDD-001 0.4; TWIN-TCR-001; ADR 0001. Scripts:
`tests/integration/` (`fake_model.py`, `it_agent.py`, `it_approval.py`,
`it_bridge.py`, `setup_home.sh`).

## 3. Summary of testing performed  (29119-3 7.4.2)

Environment: same as TWIN-TCR-001. A throwaway Python 3.12 venv on a Linux x86_64 cloud
sandbox, with `hermes-agent==0.19.0` installed from the hashed lock
(`--require-hashes --only-binary=:all:`), and a temporary `HERMES_HOME` built by
`setup_home.sh`. The venv was deleted after the run.

The model is a stand-in: `fake_model.py`, a standard-library OpenAI-compatible server
on 127.0.0.1. It replies from a fixed script and supports Hermes's streaming requests.
No real model or provider was called. Tools are stand-ins registered under test names,
plus `web_extract` overridden so that Hermes's parallel path runs. No request left
the machine. One exception, found and fixed during the run: in an early draft of
`it_approval.py`, the stand-in registration was refused (it would have shadowed the
real tool). Hermes's own `web_extract` then tried to fetch two `.example` addresses.
Both failed at DNS, since `.example` is reserved and never resolves. The script now
registers with `override=True`.

| Test | Expected | Result |
|---|---|---|
| FN-19 rows | one row per gated step; allow, escalate, block all logged; each closed by `post_tool_call` | pass after fix 1 |
| FN-19 trace scope (L1) | calls in one turn share a `trace_id`; each turn has its own | pass (3 turns, 3 traces) |
| FN-19 parallel | two `web_extract` calls in one reply run in parallel; both rows closed `OK` | **failed, fixed** (fix 1) |
| IF-05 link seeding | a link on a fetched page is allowed in the next turn | pass (failed in the parallel case before fix 1) |
| FN-20 | a `verdict` key in the sidecar is dropped and logged; verdict columns stay empty | pass |
| FN-21 | `scripts/verdict.py --list`, then a verdict, on the live `twin.db` | pass |
| IF-04 | an agent on another model: no tool runs, no row written, the model is told to bump the release | pass |
| DB-02 | restart with the same release: still one `twin_versions` row | pass |
| Sidecar | offered in every model request; never reaches a tool | pass |
| US-01 view | CLI prompt shows the reason, the model's summary marked untrusted, and every address in full | pass, apart from finding 2 (fixed) |
| IT-4 | `transform_llm_output` replaces the final reply; images and other hosts' links defanged, allowlisted link kept in full, punycode, invisible characters and HTML removed | pass |
| T1 bridge | with `tools.tool_search.enabled: "on"`, `tool_call` carries the sidecar inside `arguments`. A sure call runs with the sidecar stripped; a sidecar left beside `arguments` escalates; a listed `tool_search` runs | pass |

## 4. Deviations from planned testing  (29119-3 7.4.3)
- No real model: whether a provider's model fills the sidecar is still unchecked.
- The approval prompt was checked on the CLI path only (`HERMES_INTERACTIVE=1`, answers
  piped in). Gateways pass the same text through the same redaction
  (`tools/approval.py`, `_run_approval_gate`). How a chat app lays it out was not seen.
- Streaming to a gateway was not run. It stays off (section 8).

## 5. Test completion evaluation  (29119-3 7.4.4)
Two defects were found, both now fixed and covered by unit tests. On the pinned version, the decision log,
approval escalation, output filter and bridge handling behave as TWIN-TDD-001 0.4
describes. The ADR 0001 follow-ups (IT-4, approval view, Tool Search bridge) are closed,
with the residual risks below.

Findings:
1. Hermes runs `post_tool_call` in worker threads for parallel-safe tools (`web_extract`,
   `web_search`; `agent/tool_dispatch_helpers.py`, `agent/tool_executor.py`). The SQLite
   connection was opened on the main thread, and `sqlite3` refuses use from another
   thread. Those rows stayed open, and seeding from those pages was skipped (it runs after
   closing the row). Fix: the connection is shared (`check_same_thread=False`) with every
   write serialized by a lock, and seen-set updates take a lock too. Unit test:
   `test_FN_19_rows_close_from_worker_threads` (fails on the old code).
2. Hermes passes approval text through `agent.redact.redact_sensitive_text` before
   showing it. An address with a key-like segment was shown shortened
   (`https://docs.example/a/sk-abc...0123`), so the person could approve an address they
   couldn't read in full. Fix: if redaction would change the text, or can't be checked,
   twin-guard blocks instead of asking. Unit tests: `TestUS01ShownInFull`.

## 6. Factors that blocked progress  (29119-3 7.4.5)
None.

## 7. Test measures  (29119-3 7.4.6)
12 checks; 10 passed first time, 2 failed and pass after the fixes. Unit suite: 124
tests on Python 3.11, 3.12 and 3.13.

## 8. Residual risks  (29119-3 7.4.7)
- Streaming: `transform_llm_output` sees only the final reply. With streaming on, gateways
  send the raw text as it arrives and edit it afterwards (`gateway/run.py`;
  `acp_adapter/server.py`), so an image may already have been fetched. Streaming is off
  by default in 0.19.0. The twin's Hermes config keeps it off (ADR 0001 amendment).
- `[a]lways` on an approval prompt adds a permanent allowlist entry. Hermes keys it on
  the tool name plus a hash of twin-guard's full message, so it covers only that exact
  request (same summary, same addresses).
  *Correction (2026-12-12, TWIN-TDD-001 2.12):* not so. `resolve_pre_tool_block` passes
  `rule_key=details.rule_key or tool_name`, so with no `rule_key` the entry covered
  every call of that tool. twin-guard now sends a per-call `rule_key`.
- YOLO mode (`_YOLO_MODE_FROZEN` or a session YOLO flag) skips the approval gate
  entirely. The twin's config must not enable it. twin-guard's blocks still apply.
- Chat apps may turn a bare domain name with no scheme (`evil.example/x`) into a link.
  The filter handles `http(s)://` and `www.` forms only.
- The CLI header reads "DANGEROUS COMMAND" for every plugin escalation (Hermes's wording).

## 9. Test deliverables  (29119-3 7.4.8)
The scripts in section 2, this report, and run logs kept outside the repository.

## 10. Reusable test assets  (29119-3 7.4.9)
For each Hermes upgrade:
1. Build a venv from a hashed lock.
2. Run `sh tests/integration/setup_home.sh /tmp/<dir> <repo>`.
3. Run each script with `HERMES_HOME=/tmp/<dir>`, `NO_PROXY=127.0.0.1` and `TWIN_GUARD_TEST_HOME=1` (since plugin 0.0.6).

`it_bridge.py` also needs `tools.tool_search.enabled: "on"` and `[tools.it_read]` /
`[tools.tool_search]` entries in the test `twin.toml`.

## 11. Lessons learned  (29119-3 7.4.10)
Unit tests called every hook on one thread; Hermes doesn't. Running the real agent loop
against a scripted local model found a defect that no amount of source reading or unit
testing had.

## 12. Glossary  (29119-3 5.2.9)
As in TWIN-TP-001.

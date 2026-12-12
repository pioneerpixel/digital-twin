# Test Completion Report: engine and Hermes adapter split on hermes-agent 0.19.0

Unique identifier: TWIN-TCR-006 · Issuing organization: {org} · Approval authority: {principal.name}
Status: draft · Date: 2026-12-12 · Prepared by: {principal.name}
Template: templates/test-completion-report.md (aligned with the structure of
ISO/IEC/IEEE 29119-3:2021, 7.4; UNCONFIRMED)

## Change history  (29119-3 5.2.4)

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-12-12 | Engine split (TWIN-TDD-002) compared with `main` under the pinned install |
| 0.2 | 2026-12-12 | Section 8 stale checks fixed and re-run under the pinned install (section 13) |

## 1. Introduction and scope  (29119-3 7.4.1)
Tests TWIN-TDD-002 0.1 (ADR 0006): the rule logic moved from `hooks.Guard` into
`engine.py`, and `hooks.py` / `__init__.py` became the Hermes adapter. The claim under
test is "no behavior change", so every integration script was run on both `main`
(ebf4388) and the split branch, and the outputs were compared.

## 2. References  (29119-3 5.2.8)
ADR 0006; TWIN-EVAL-002; TWIN-TDD-002; TWIN-TCR-002, TWIN-TCR-005. Scripts:
`tests/integration/` (`it_run.py`, `it_failopen.py`, `it_approval.py`, `it_bridge.py`,
`it_agent.py`, `it_redactor.py`, `it_staging.py`), `setup_home.sh`, `fake_model.py`.

## 3. Summary of testing performed  (29119-3 7.4.2)
Environment: a throwaway Python 3.12 venv on a Linux x86_64 cloud sandbox,
hermes-agent 0.19.0 installed from the hashed lock (`--require-hashes
--only-binary=:all:`), and a fresh temporary `HERMES_HOME` from `setup_home.sh` for
each run. The model is the stand-in on 127.0.0.1; no real model requests. `main` was
checked out in a separate worktree. The venv and worktree were deleted after the run.

For `it_bridge.py` the home also got `tools.tool_search.enabled: "on"` and
`[tools.it_read]` / `[tools.tool_search]` entries, as TWIN-TCR-002 section 10 says.
Outputs were compared after replacing random ids and timestamps.

## 4. Deviations from planned testing  (29119-3 7.4.3)
The real-model script (`it_real_model.py`) was not run: it needs the Kilo key, and
the adapter changes nothing it exercises beyond what the stand-in runs cover.

## 5. Test completion evaluation  (29119-3 7.4.4)

| Check | Expected | Result |
|---|---|---|
| `it_run`, `it_failopen`, `it_approval` | output identical to `main` | pass (identical) |
| `it_bridge` (Tool Search on) | sidecar inside `tool_call.arguments`, not beside it; output identical to `main` | pass (identical) |
| `it_agent` (agent loop, decision log, `verdict.py`) | same decisions, statuses and rows as `main` | pass (only random span id characters differ) |
| `it_redactor` | identifiers never reach the model; output identical | pass (identical) |
| `it_staging` (positive) | writes staged, not saved; output identical | pass (identical) |
| `it_staging neg` | same as `main` | same as `main` (see 8) |
| Unit tests, Python 3.13 without Hermes | all pass | pass (189) |
| Unit tests, Python 3.12 inside the Hermes venv | all pass | 188 of 189; the one failure also fails on `main` (see 8) |

## 6. Factors that blocked progress  (29119-3 7.4.5)
None.

## 7. Test measures  (29119-3 7.4.6)
8 integration runs on each of 2 trees; 189 unit tests (167 before, plus 16 engine,
4 boundary and 2 bridge tests).

## 8. Residual risks  (29119-3 7.4.7)
Found during this run; both are on `main` too, so neither comes from the split:
- `test_US_01_no_redaction_check_available_means_not_asked` assumes Hermes is not
  importable. Inside the Hermes venv, `agent.redact` loads, so the approval is asked
  instead of blocked. The test should pin the "no check available" case itself rather
  than depend on the environment.
- `it_staging.py neg` ends with `no such table: decisions`: twin-guard starts fail
  closed, so no decision log is created, and the script then reads it. The
  fail-closed start itself happens as expected.
- `it_run.py` and `it_failopen.py` call tools without a turn, so every call is blocked
  by the release-model check before the rule under test. Their output no longer shows
  what their labels say. They still match `main`.

## 9. Test deliverables  (29119-3 7.4.8)
This report; `tests/test_engine.py`; `tests/test_boundary.py`.

## 10. Reusable test assets  (29119-3 7.4.9)
To check a refactor for "no behavior change", run each integration script on the base
and on the branch with fresh homes, then diff the outputs after replacing random ids.

## 11. Lessons learned  (29119-3 7.4.10)
Comparing outputs against the base found three stale checks that pass/fail lists had
hidden.

## 12. Glossary  (29119-3 5.2.9)
As in TWIN-TP-001.

## 13. Follow-up: stale checks fixed  (version 0.2)
The four checks in section 8 were changed to test what they claim, then re-run in a
new throwaway venv (same hashed lock, Python 3.12, fresh homes; venv deleted after).

| Check | Before (on `main`) | After |
|---|---|---|
| `test_US_01_no_redaction_check_available_means_not_asked` | fails when `agent.redact` is importable | hides `agent.redact` itself; 189 of 189 pass both inside the Hermes venv and without Hermes |
| `it_run.py` | every call blocked by the release-model check | starts a turn with the release model and uses tool names listed in `twin.toml`: IT-1 blocks the unseen address, the seen address runs with the result labeled and hidden characters removed, `it_send` and the no-sidecar call escalate (fail closed without a person), the internal error blocks, a broken result transform withholds the result |
| `it_failopen.py` | blocked by twin-guard before the raising hook | only the raising callbacks are left: the tool runs and the raw result comes back (Hermes fails open, as in TWIN-TCR-001) |
| `it_staging.py neg` | crashed on `no such table: decisions` | prints that no decision log exists because twin-guard did not start; nothing staged or saved. The positive run is unchanged (3 allows, review fork reached) |

`it_run.py` now breaks `label.label` for the transform-error case: the sanitizer also
cleans the sidecar summary in `pre_tool_call`, so breaking it blocked the call before
the transform ran.


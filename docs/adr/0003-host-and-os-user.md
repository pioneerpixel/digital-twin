# ADR 0003: Run the twin on a small existing host, as its own user (interim)

## Context
The host is an existing machine that already runs another agent instance; its hardware
details are kept outside this repository. ✓ With a spend budget of 0, a paid VPS is out
for version 1. A Hermes instance with default settings writes memory freely and loads a
user profile (USER.md) into every system prompt, so an existing instance may hold
identity and private data. The twin must keep identity out of the model's context
(TWIN-SR-DC-02) and must review its self-written state (DC-04). Secondary write-ups
stress OS-level isolation as the strongest boundary for an agent. The host cannot run
large models locally.

## Decision
We will run the twin on that same host, under a dedicated OS user with its own
Hermes home directory, separate from the existing agent instance, which
stays as it is. The twin's user can read and write only the knowledge repository and its
own Hermes directory. The repository is a git working copy, so every change the twin
makes can be reviewed and reverted.

## Status
Proposed (Dec 11, 2026).

## Consequences
- Positive: no cost; no new hardware; the twin starts clean, with none of the existing
  instance's memory, profile or skills; a separate user limits what a compromised agent
  could touch; git makes the twin's writes reversible (which the ask/act gate relies on).
- Negative: a local private model isn't possible on this host; the twin runs only while
  the host is on; two agent instances share the host's memory and CPU.
- Planned: the twin may move to a VPS later ✓ (a new ADR then supersedes this one).
  Moving changes only the host and the config; the design stays the same.

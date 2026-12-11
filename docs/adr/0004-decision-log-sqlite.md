# ADR 0004: Store the decision log in SQLite

## Context
The decision log has three tables: `decisions` (signed off Dec 11), `twin_versions` and
voice verdicts (TWIN-SRS-001, section 14). One writer (the twin-guard plugin), one
reader at a time (the principal), modest volume. The principal knows SQL. Hermes keeps
its own sessions in a local SQLite file, so SQLite is already present.

## Decision
We will store the decision log in its own SQLite database file, `twin.db`, next to the
knowledge repository, separate from Hermes's `state.db`. twin-guard writes it with
Python's standard `sqlite3` module; the principal reads it with any SQLite client.
Schema changes are numbered migration files kept in the repository.

## Status
Proposed (Dec 11, 2026).

## Consequences
- Positive: one file, plain SQL, nothing to install or run; easy to back up and copy.
- Negative: not built for several concurrent writers; fine for one twin.
- Neutral: the OpenTelemetry-shaped columns make a later export to a tracing backend
  possible without changing the schema.

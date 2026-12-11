-- Decision log schema (TWIN-SRS-001 DB-01 to DB-03; ADR 0004; TWIN-TDD-001 2.6).
-- Attribute names: OpenTelemetry GenAI semantic conventions at commit
-- e684020119d3 (Development), dots replaced by underscores.
-- Times are Unix nanoseconds. Verdict columns are written only by the principal.

CREATE TABLE twin_versions (
    version         TEXT PRIMARY KEY,
    semconv_commit  TEXT NOT NULL,
    model           TEXT NOT NULL,
    policy          TEXT NOT NULL
);

CREATE TABLE decisions (
    trace_id                    TEXT NOT NULL CHECK (length(trace_id) = 32),
    span_id                     TEXT NOT NULL CHECK (length(span_id) = 16),
    parent_span_id              TEXT,
    start_time                  INTEGER NOT NULL,
    end_time                    INTEGER,
    status_code                 TEXT NOT NULL DEFAULT 'UNSET'
                                CHECK (status_code IN ('UNSET', 'OK', 'ERROR')),
    gen_ai_operation_name       TEXT NOT NULL,
    gen_ai_agent_id             TEXT NOT NULL,
    gen_ai_conversation_id      TEXT NOT NULL,
    gen_ai_request_model        TEXT NOT NULL,
    twin_prompt_version         TEXT NOT NULL REFERENCES twin_versions (version),
    twin_decision_stage         TEXT,
    twin_decision_summary       TEXT,
    twin_decision_reversible    INTEGER,
    twin_decision_cost          REAL,
    twin_decision_reaches       INTEGER,
    twin_decision_confidence    TEXT NOT NULL CHECK (twin_decision_confidence IN ('sure', 'not sure')),
    twin_decision_choice        TEXT NOT NULL CHECK (twin_decision_choice IN ('allow', 'block', 'escalate')),
    twin_decision_propensity    REAL NOT NULL,
    twin_decision_verdict       TEXT CHECK (twin_decision_verdict IN ('right', 'wrong')),
    twin_decision_verdict_time  INTEGER,
    PRIMARY KEY (trace_id, span_id)
);

CREATE TABLE voice_verdicts (
    trace_id      TEXT NOT NULL,
    span_id       TEXT NOT NULL,
    verdict       TEXT NOT NULL,
    verdict_time  INTEGER NOT NULL,
    PRIMARY KEY (trace_id, span_id)
);

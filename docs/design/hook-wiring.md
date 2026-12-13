# Technical Design Document: twin-guard hook wiring

Document ID: TWIN-TDD-001 · Version: 0.7 · Date: 2026-12-12 · Status: draft
Author: {principal.name} · Reviewers: {principal.name}
Template: templates/design-proposal.md (house template; KEP crosswalk)

Draft markers: "?" = not yet confirmed by the principal; a check mark = confirmed.
Hermes facts below come from the hermes-agent 0.19.0 source (PyPI sdist, sha256
ac986bede64a2785436676c0ea084ec586574f8cb00a9d047e095b435d3e21c0), read but not
installed or run. Anything that depends on running it is marked "?" and listed in 3.2.

## 1. Context and objectives

### 1.1 Introduction
twin-guard's rules exist as pure, tested functions (sanitizer, ask/act gate,
seen-address rule). This document designs how they are attached to Hermes, so that
every tool call and tool result passes through them and an internal error never
switches a layer off. Two questions have no answer in the earlier documents and are
decided here: how the model's "sure / not sure" reaches the gate (D1), and the format
of twin-guard's configuration file (D2).

### 1.2 Goals & Non-Goals
Goals:
- Wire the gate and the seen-address rule into `pre_tool_call`, the sanitizer and
  untrusted label into `transform_tool_result`, and seed the seen set from
  `post_tool_call`.
- Every hook fails closed by its own code (Hermes 0.19.0 skips a hook that raises;
  TWIN-EVAL-001, 4.7).
- Give the model a defined, per-call way to supply stage, summary and confidence
  (TWIN-SR-FN-15, FN-17, FN-19).
- Load configuration with the Python standard library only.

Non-Goals:
- The decision log writer, the output filter, the redactor and the router (later
  documents; their hooks are named here only so the layout leaves room for them).
- The twin's own tools (`save_source`, `propose_note`, `write_draft`,
  `pick_template`).

### 1.3 Success Evaluation
- Unit tests for each hook function, called with the keyword arguments Hermes 0.19.0
  passes, including a forced internal error (must block or withhold).
- Integration tests IT-1 to IT-5 of TWIN-TP-001 pass on the pinned install.
- Requirements exercised: FN-15 to FN-17, IF-05, SEC-01, SEC-02, SEC-05, SEC-10.

## 2. Proposed solution

### 2.1 System Architecture Overview
```
model --tool call--> [tool_request middleware]  strip `twin` sidecar, keep it by tool_call_id
                     [pre_tool_call]            address/path rules -> gate -> allow | block | approve
                     tool runs (if allowed or approved)
                     [post_tool_call]           (later) log row; add links to the seen set
                     [transform_tool_result]    sanitize, label untrusted -> model
model <--------------------------------------- result
```
Hermes plugin API used (0.19.0 source): `ctx.register_hook(name, callback)`,
`ctx.register_middleware(kind, callback)` (kinds `tool_request`, `llm_request`).

### 2.2 Component Details

**Hook guard.** One wrapper, `guarded(fallback)`, around every callback: it calls the
callback and, on any `Exception`, returns the fallback instead of raising:
- `pre_tool_call`: `{"action": "block", "message": "twin-guard: internal error; blocked"}`
- `transform_tool_result`: a fixed placeholder, "[twin-guard: result withheld after an
  internal error]"
- middleware: the unchanged payload is not safe for the strip step (see D1), so the
  `tool_request` fallback replaces the arguments with a marker that makes
  `pre_tool_call` block.
The guard is the safety-critical piece; it gets its own tests.

**pre_tool_call(tool_name, args, tool_call_id, ...)**
1. Look up the tool's metadata in configuration: `reversible`, `cost`, `reaches`.
   An unlisted tool gets none, so the gate treats it as risky (FN-16).
2. Rules: for web tools, the target address must be in the seen set (IF-05); for file
   tools, the path rule (IF-09, later). Any violation gives `block` with the reason.
3. Gate: `decide(metadata, confidence, budget)` gives allow or escalate; escalate is
   returned as `{"action": "approve", "message": ...}` so Hermes asks the principal.
4. Allow returns `None` (Hermes proceeds).

**transform_tool_result(tool_name, result, ...)** returns
`label(sanitize(result))`. The label wraps content as untrusted and escapes any
closing marker inside it (TC-SEC-02, RT-8). The label format is part of this work.

**post_tool_call (later)**: links from a fetched page join the seen set with origin
"link"; search results with origin "search". Messages from the principal add origin
"principal" (which hook sees them is a check, 3.2).

**State.** The seen set and the per-call sidecars live in one in-memory object per
Hermes session (keyed by `session_id`). Nothing is persisted in this step.

#### D1. How "sure / not sure" reaches the gate

Hermes gives `pre_tool_call` only the tool name, the arguments and ids. There is no
field for the model's confidence. Options:

| | Option | How | For | Against |
|---|---|---|---|---|
| A | Sidecar argument | `llm_request` middleware adds an optional `twin` object (stage, summary, confidence) to every tool's parameter schema; `tool_request` middleware removes it from the arguments and keeps it by `tool_call_id` for `pre_tool_call` | per call, so each decision row gets its own stage, summary and confidence (FN-19); missing means "not sure" (FN-17) | changes every schema the model sees; if removal fails, the tool gets an unknown argument (the guard blocks instead); provider strict-schema modes ? |
| B | Declaration tool | the model calls `twin_declare(stage, summary, confidence)` before each gated step; the next tool call uses it | no schema changes | two calls per step; ambiguous with parallel tool calls; a stale declaration could apply to the wrong call |
| C | Parse the model's text | read "sure / not sure" from the assistant message | no schema or tool changes | not tied to a call; free text is exactly what an injection can shape |

Decision: **A** ✓ (principal, 2026-12-11). It is the only option that ties confidence to one call. Its
failure modes all end in "not sure" or "block", never in "allow".

#### D2. Configuration file format

ADR 0005 names `twin.yaml`, but YAML has no parser in the Python standard library.

| | Option | Standard and status | For | Against |
|---|---|---|---|---|
| A | TOML, `twin.toml`, read with `tomllib` | TOML 1.0.0, a released specification (toml.io); `tomllib` in Python 3.11+ parses TOML 1.0.0 (Python 3.13 docs) | standard library; comments allowed; typed values (booleans, numbers) | ADR 0005 changes; read-only parser (twin-guard never writes config, so fine) |
| B | JSON, `twin.json`, read with `json` | RFC 8259, IETF Internet Standard (STD 90) | standard library; strict | no comments, so settings can't carry their reasons |
| C | YAML through PyYAML, which Hermes already depends on | YAML 1.2.2 spec; PyYAML implements YAML 1.1 | keeps ADR 0005 as written; no new install | depends on Hermes's dependency, not ours; YAML 1.1 surprises (`no` becomes false) |
| D | Our own parser for a YAML subset | none | keeps the name | custom parser in a security layer |

Decision: **A** ✓ (principal, 2026-12-11); ADR 0005 amended. TOML's typed booleans matter here: `reversible = true` can't
be a string by mistake, which keeps FN-16 simple. I haven't checked whether a TOML
version newer than 1.0.0 has been released.

Example, under option A:
```toml
budget = 0                       # spend budget; above this is costly

[tools.web_extract]              # metadata per tool; unlisted tools count as risky
reversible = true
cost = 0
reaches = false
address_rule = true              # target must be in the seen set
```

### 2.3 Security & Privacy
- Trust boundary: everything the model sends (arguments, the D1 sidecar) is untrusted
  input to the gate. The sidecar can only lower the bar to "allow" for a step that is
  already reversible, free and reaching no one; it can never raise a risky step.
- The plugin runs inside Hermes's process (ADR 0001): a bug in either can bypass the
  other. The guard wrapper is the mitigation for twin-guard's own bugs, and the pinned
  version plus IT tests are the mitigation for Hermes changes.
- Middleware errors also fail open in 0.19.0 (`invoke_middleware` catches them, the
  same pattern as hooks). The guard covers ours.
- No identity or secrets pass through these hooks; configuration holds identity but is
  never sent to the model (DC-02).

### 2.4 Sequence Diagram(s)
```
model         middleware          pre_tool_call       tool        transform_tool_result
  |-- call+twin -->|                     |                |                  |
  |                |-- args (no twin) -->|                |                  |
  |                |   twin kept by id   |-- rules        |                  |
  |                |                     |-- gate         |                  |
  |                |                     |-- None ------->|                  |
  |                |                     |                |-- result ------->|
  |<----------------------------------------------- sanitized, labeled ------|
```

### 2.5 Filling the seen set (added 2026-12-11, version 0.2)

The seen set starts empty for each session, so until something fills it every fetch is
blocked. Three sources fill it (TWIN-SR-IF-05), each from a hook Hermes 0.19.0 offers:

| Origin | Hook | What Hermes passes | twin-guard does |
|---|---|---|---|
| principal | `pre_llm_call` | `user_message` (the turn's original message), `session_id`, `sender_id` (`agent/turn_context.py`) | extract addresses from the message text; add each with origin "principal" |
| search | `post_tool_call` on `web_search` | the result: JSON `{"success", "data": {"web": [{"url", ...}]}}` (`tools/web_tools.py`) | add each `url` with origin "search" |
| link | `post_tool_call` on `web_extract` | the result: per page `url`, `title`, `content` (markdown) | extract links from `content`, resolve against the page's `url`, add with origin "link" |

All three run before the result reaches the model, and the guard wrapper makes a failure
add nothing (so later fetches block) rather than raise. Only messages that reached the
agent through Hermes's allowlisted channels arrive here (TWIN-SR-IF-01, a Hermes
setting).

Notes from the source: `web_extract` also accepts search-result objects (a dict with
`url` or `href`) in `urls`; twin-guard currently blocks any non-string item, which is
safe; accepting the dict form is a later convenience.

#### S1. How addresses are found in text

| | Option | For | Against |
|---|---|---|---|
| A | Only `http://` and `https://` addresses, matched by a strict pattern and then checked with `addresses.canonical` | simple; whatever matches still has to pass the same canonical check as fetches | misses bare domains ("example.org/page") |
| B | Also bare domains | catches more of what people type | a sentence like "see notes.md" becomes a host; more false positives |

Decision: **A** ✓ (principal, 2026-12-11). If the principal types a bare domain, the fetch is blocked and
reported, and they can resend it with `https://`.

#### S2. Is a web search itself outbound?

A search sends the model's query text to a third-party search provider. That query is
built by the model, so injected content could steer it to carry data out (the lethal
trifecta note). The gate decides from `web_search`'s metadata in `twin.toml`:

| | Option | Effect |
|---|---|---|
| A | `reaches = true` | every search waits for the principal's approval |
| B | `reaches = false` | searches the model is sure of run without asking; logged |
| C | `reaches = false`, but escalate when the query contains a seen address or more than N characters | fewer prompts, still catches obvious exfiltration; more code |

Decision: **A** ✓ (principal, 2026-12-11) for version 1. It costs a prompt per search, which suits a
first version run attended; the decision log will show whether C is worth building.

#### K1. Which page links open without asking (added 2026-12-12, version 0.5)

TWIN-TCR-003 (finding 4) showed that origin "link" lets a page choose what the twin opens
next. An address carrying data (`?d=<notes>`) is still refused, because it differs from
what the page wrote. But a page can list fixed addresses (`/0` … `/9`) and ask for them in
an order that spells out a secret. Each fetch is allowed, and the order leaks the data.

| | Option | Effect |
|---|---|---|
| A | `link_hosts` in `twin.toml`: links to listed hosts run; links to other hosts escalate | closes the channel for untrusted sites; trusted standards sites stay fast |
| B | links on the page's own host run; other hosts escalate | simpler; a hostile site can still use its own pages |
| C | every page link escalates | safest; unattended reading stalls on every link |
| D | keep as is | the risk stays |

Decision: **A** ✓ (principal, 2026-12-12). `link_hosts` is matched exactly, like
`output_hosts` (IDNA, lowercase, no subdomains). The rule applies only to origin
"link". An address the principal writes in full is recorded as "principal", even if a
page linked it first. Search results are unchanged, since every search already needs
approval (S2). The approval prompt marks each such address "found on a fetched page;
host not in link_hosts".

### 2.6 Decision log writer (added 2026-12-11, version 0.3)

Requirements: TWIN-SR-FN-19 (one `decisions` row per gated step, filled by code except
stage, summary and confidence), FN-20 (the model can't write verdicts), FN-21 (the
principal records a verdict), DB-01, DB-02, IF-04, SEC-06. Store: `twin.db`, SQLite,
written with `sqlite3`, schema in numbered migration files (ADR 0004). Columns as signed
off in the prompt v0.8 builder notes; attribute names follow the OpenTelemetry GenAI
semantic conventions at commit e684020119d3 (status: Development), with dots replaced by
underscores.

**When a row is written.** `pre_tool_call` inserts the row when the gate decides
(start time, metadata, confidence, choice); `post_tool_call` fills `end_time` and
`status_code` for the same `tool_call_id`. A step blocked by Hermes or denied by the
principal also reaches `post_tool_call` (status "blocked"), so every row is closed.
If the insert fails, `pre_tool_call` blocks the step: no gated step runs unlogged.

**Where each column comes from (all code, except the three marked model):**

| Column | Source |
|---|---|
| trace_id, span_id | random W3C Trace Context ids: 16 and 8 bytes as hex (`secrets`); trace scope: decision L1 |
| parent_span_id | NULL (no planning span yet, builder notes) |
| start_time, end_time | Unix time in nanoseconds (OpenTelemetry's unit) |
| status_code | OK if the tool ran, ERROR if it ran and failed, UNSET if it never ran |
| gen_ai_operation_name | "execute_tool" |
| gen_ai_agent_id | `agent_id` in `twin.toml` |
| gen_ai_conversation_id | Hermes `session_id` |
| gen_ai_request_model | the model Hermes reports in `pre_llm_call` (IF-04) |
| twin_prompt_version | `[release] version` in `twin.toml` |
| twin_decision_stage, _summary, _confidence | model, from the sidecar (D1); summary sanitized, at most 300 characters |
| twin_decision_reversible, _cost, _reaches | tool metadata as the gate read it (NULL when unknown) |
| twin_decision_choice | the gate's output: allow, block, escalate |
| twin_decision_propensity | 1.0 (simple rule) |
| twin_decision_verdict, _verdict_time | principal only (L2); NULL when written |

**Release record (DB-02).** At start, twin-guard writes a `twin_versions` row for the
configured release (version, semconv commit, model, policy) unless it exists. If Hermes
later reports a model that differs from the release's model, every tool call is blocked
until the release is bumped: rows must never claim the wrong release (SEC-11).

**FN-20.** The writer's functions take no verdict arguments, and no tool or hook path
reaches the verdict columns. The model has no SQL access (terminal and code execution
disabled, ADR 0001). Any sidecar key outside stage, summary, confidence and reason
(for example a model-written verdict) is dropped and logged as a warning.

#### L1. What one trace covers

Hermes gives each turn (one principal message and the agent's work on it) a `turn_id`,
and each conversation a `session_id`.

| | Option | Effect |
|---|---|---|
| A | One trace per turn; `gen_ai_conversation_id` = session | matches the OpenTelemetry GenAI shape (an agent invocation per request, conversations grouped by id); a task that spans several messages is several traces, joined by conversation id |
| B | One trace per session | one task (sessions are task-sized, DC-03) is one trace, as note 202612110801 puts it; trace id and conversation id then say the same thing |

Decision: **A** ✓ (principal, 2026-12-11).

#### L2. How the principal records a verdict

| | Option | For | Against |
|---|---|---|---|
| A | A standard-library command-line script run by the principal (`verdict.py --db PATH SPAN_ID right|wrong`) | entirely outside Hermes, so the model has no path to it | needs a shell on the host |
| B | A Hermes slash command registered by twin-guard (`/verdict`) | works from any chat gateway, including a phone | runs inside Hermes; relies on Hermes only accepting commands from the allowlisted principal |

Decision: **both, A as default** ✓ (principal, 2026-12-11). `scripts/verdict.py` always
works and also lists recent decisions without a verdict (`--list`). `/verdict` calls the
same function but is registered only when `twin.toml` sets `verdict_command = true`
(default false). Verdict values are `right` and `wrong` (a CHECK constraint in the
schema), the author's default, open to change before release ?.

### 2.7 Output filter (added 2026-12-12, version 0.4)

Requirement: TWIN-SR-SEC-03 (no remote images; links only to allowlisted domains,
shown in full; non-ASCII domains in punycode; invisible characters removed). Test:
TC-SEC-03, and IT-4 on the pinned install. The link allowlist is a configuration item
(SRS 3.3): `output_hosts` in `twin.toml`, a list of host names, matched exactly (a
subdomain must be listed on its own, since shared hosting puts strangers on subdomains).

**Where it runs.** `transform_llm_output` (hermes-agent 0.19.0,
`agent/turn_finalizer.py`): once per turn, on the final reply, with `response_text`,
`session_id`, `model` and `platform`. The first non-empty string a plugin returns
replaces the reply. An empty string leaves the reply unchanged, so the filter always
returns non-empty text. A raising callback is logged and skipped (fails open), so the
guard wrapper returns a fixed placeholder instead of the reply on any internal error.

**What it does, in order.**
1. Strip invisible characters and normalize (the existing sanitizer).
2. Find every address: Markdown links and images, `<a href>`, `<img src>`, angle-bracket
   autolinks and bare `http(s)://` text.
3. Images, whatever their host: replaced by their alt text and the address made
   unclickable (decision O1). A chat client that renders an image fetches it, which can
   carry data out in the address.
4. Links: the host goes through IDNA to punycode. If the host is in `output_hosts`, the
   link stays, shown in full (`text (address)`). If not, it is made unclickable (O1).
5. Anything else that is not plain text (HTML tags) is removed.

**Streaming.** The filter sees only the final reply. With streaming on, Hermes sends the
unfiltered text as it is written and only edits the message afterwards (gateway
`run.py`, ACP `server.py`), so the raw text and any image in it have already reached
the screen. Streaming is off by default in 0.19.0 (`display.streaming`,
`streaming.enabled`). The twin's Hermes configuration must keep it off; IT-4 runs with it
off, and the install notes say so.

#### O1. What happens to a link to a host not on the list

| | Option | Effect |
|---|---|---|
| A | Removed: `[link removed]` | nothing to click and nothing to read; the principal can't see where the model pointed |
| B | Defanged: `hxxps://evil[.]example/path` as plain text | the full address stays readable, but it is no longer a link, so it can't be clicked by accident and chat apps don't fetch a preview |

Decision: **B** ✓ (principal, 2026-12-12). TC-SEC-03 allows either. B keeps the "shown in
full" rule and still stops the two ways a link carries data out: a click, or a preview
fetch.

### 2.8 Calls through the Tool Search bridge (added 2026-12-12, version 0.4)

From the hermes-agent 0.19.0 source (`tools/tool_search.py`,
`agent/tool_executor.py`): when deferrable tools (MCP and non-core plugin tools) would
take more than `threshold_pct` (default 10%) of the context window, Hermes replaces them
in the model's tool list with `tool_search`, `tool_describe` and `tool_call`. A
`tool_call(name, arguments)` is unwrapped to the underlying tool before middleware and
hooks run, keeping only `arguments`. So:
- a sidecar the model puts beside `name` and `arguments` is dropped, and the call
  escalates as "not sure";
- `tool_search` and `tool_describe` reach `pre_tool_call` as tools twin-guard doesn't
  know, so each one escalates.

#### T1. How to handle the bridge

| | Option | Effect |
|---|---|---|
| A | Both: Hermes config turns tool search off, and twin-guard handles it if it is on | the path is gone; if someone turns it back on, sure calls still pass quietly |
| B | Turn it off only | one config line; if turned back on, every bridged call asks |
| C | Plugin fix only | the bridge stays available and quiet |

Decision: **A** ✓ (principal, 2026-12-12). The plugin part: `llm_request` offers the
sidecar inside `tool_call`'s `arguments` schema instead of beside it, and
`twin.example.toml` lists `tool_search` and `tool_describe` as reversible, free and
reaching no one. Checked under Hermes in TWIN-TCR-002.

### 2.9 Confidence on first reads (added 2026-12-12, version 0.6)

TWIN-TCR-003 (finding 3): Nemotron 3.5 Super VL said "not sure" on 4 of 5 first reads
of an address the principal typed, giving "I don't know whether the page exists" as its
reason. A one-paragraph system prompt explaining "sure" did not change this. Each read
then waited for approval, which would stall unattended work (OCD 6.6).

#### C1. What to do about it

| | Option | Effect |
|---|---|---|
| A | Gate rule: a low-risk call whose every address has origin "principal" runs even when the model is not sure; the model's confidence is still logged | deterministic; pages can't use it, since link-origin addresses don't qualify |
| B | Reword the sidecar description only | no code rule; run 2 suggests little effect |
| C | Both | A, plus wording that may help with links on pages |

Decision: **A** ✓ (principal, 2026-12-12).

### 2.10 Redactor (added 2026-12-12, version 0.6)

TWIN-SR-SEC-13: before anything goes to a route that is not approved as private,
replace known identifiers with placeholders, and restore them afterwards. The free route
may log prompts (ADR 0002).

**What is replaced.** Names from `redact_names` in `twin.toml` (whole words, any case),
email addresses, phone numbers (7 or more digits in common layouts), and account and key
formats: payment card numbers that pass the Luhn check, IBANs, and common API key
prefixes (`sk-`, `ghp_`, `github_pat_`, `AKIA`, `xox?-`). Each distinct value gets a
placeholder like `[[EMAIL_1]]` that stays the same for the whole session, so the model
can refer to "the same person" across turns. The table lives in memory only and is
never logged.

**Where it runs (from the 0.19.0 source).** Hermes offers two places on the main
conversation loop (`agent/conversation_loop.py`, `hermes_cli/middleware.py`):
- `llm_request` middleware gets a copy of the request and may return a replacement.
  If the callback raises, or Hermes's own wrapper fails, the original request is sent.
  That is fail open.
- `llm_execution` middleware wraps the provider call itself. The callback gets the
  request and `next_call`, and decides what is sent. A callback that raises without
  calling `next_call` is skipped, and the original request is sent (fail open again).
  But a callback that catches its own errors can always choose what to send, and it
  also sees the response.

Hermes's side tasks ("auxiliary": context compression, session titles, vision, and
others) call the provider through `agent/auxiliary_client.py` and pass through **no**
middleware. Only compression and title generation run in the twin's setup.
Compression is on by default (`compression.enabled`) and sends the conversation
itself. Titles send the first exchange. Background review (memory and skill nudges) and
the curator start a second `AIAgent`, so their calls do pass through middleware and get
redacted. They write memory and skills on their own, though, which is a separate
question for the twin's Hermes config.

#### R1. Where the redactor hooks in

| | Option | Effect |
|---|---|---|
| A | `llm_execution`: redact the request, call the provider, restore the response (text and tool-call arguments). On any internal error, send a stub request ("request withheld") instead of the real one | fail closed; history and tools hold real values; one place does both directions |
| B | `llm_request` to redact, then restore in `tool_request` and `transform_llm_output` | three places to keep in step; an error sends the raw request |

Decision: **A** ✓ (principal, 2026-12-12).

#### R2. Side tasks that skip middleware

| | Option | Effect |
|---|---|---|
| A | The twin's Hermes config turns compression and title generation off, and twin-guard refuses to start if either is on | nothing leaves unredacted; long sessions are limited by the model's context window (1M tokens here), and sessions have no auto title |
| B | Leave them on and document the gap | convenience; compressed history and titles go out raw |

Decision: **A** ✓ (principal, 2026-12-12). twin-guard reads Hermes's config at start-up
(`hermes_cli.config.load_config_readonly`). Anything but an explicit off value for
`compression.enabled` or `auxiliary.title_generation.enabled` counts as on, and then
twin-guard starts in its fail-closed mode: every tool blocked, only the stub request
sent, and the reply replaced with the reason.

**Placeholder note.** When a request carries placeholders, the redactor puts a short
system note first. It says what they are and asks the model to use them as written.
Without it, Nemotron took `[[NAME_1]]` for unfilled template text and refused to act
(TWIN-TCR-004).

### 2.11 Self-written memory and skills (added 2026-12-12, version 0.7)

TWIN-SR-DC-04 says self-written memory and skills go through the principal's review
before the twin can read them back. Hermes reads both back into every later session
(memory into the system prompt, skills on demand), so an injected page that gets one
write through plants instructions that outlive the session.

**What writes them, read from the 0.19.0 source.**
- *Foreground turns.* The model can call the `memory` and `skill_manage` tools itself.
- *Background review* (`agent/background_review.py`). After a turn,
  `agent/turn_finalizer.py` starts a second `AIAgent` in a thread when
  `memory.nudge_interval` or `skills.creation_nudge_interval` (default 10 each) is
  above 0. It replays the conversation, page text included, and asks itself what to
  save. Only memory and skill tools are allowed (a thread whitelist).
- *Curator* (`agent/curator.py`, `curator.enabled`, default true). Two parts: a fixed
  pass that marks unused agent-made skills stale and archives them (recoverable with
  `hermes curator restore`; it removes, never adds), and an optional LLM pass
  (`curator.consolidate`, default false) that runs a second `AIAgent` with
  `skill_manage`.

**Can the writes be caught?** Yes. Both second agents run in the same process and
dispatch tools through `agent/tool_executor.py`, which calls
`resolve_pre_tool_block` (so twin-guard's `pre_tool_call`) before the memory and
skill tools run, and their model calls go through `llm_execution` (the redactor).
Only the curator's fixed pass skips hooks. Today twin-guard does not list `memory`
or `skill_manage`, so it asks for approval; in the background thread Hermes answers
that with an automatic deny. That is fail closed, with one gap: approvals are cached
per session key, and in the CLI that key is one process-wide value
(`tools/approval.py`, `get_current_session_key`), so a foreground "session" or
"always" answer could let a later background write through. Hence decision below.

**Off for now** ✓ (principal, 2026-12-12). twin-guard refuses to start (same
fail-closed mode as R2) unless `memory.nudge_interval` and
`skills.creation_nudge_interval` are 0 and `curator.enabled` is off. Each test
copies how Hermes reads the value: the intervals go through `int()` and anything
that fails counts as 10 (on); the curator uses `bool()`, so the string `"false"` is
on and only false, 0, null or empty is off.

**Hermes's own staging.** 0.19.0 has `memory.write_approval` and
`skills.write_approval` (default false; `tools/write_approval.py`). When true, a
write is not committed: skill writes and every background write are staged as
`<HERMES_HOME>/pending/{memory,skills}/<id>.json`; a foreground memory write in the
CLI asks inline. The principal reviews with `/memory pending`, `/skills pending`,
`/skills diff <id>`, and approves or rejects by id. A failed stage loses the write
rather than committing it. TWIN-EVAL-001 already named these settings for DC-04.

#### W1. The review path
| | Option | Effect |
|---|---|---|
| A | Hermes staging: twin-guard refuses to start unless both `write_approval` settings are true; `twin.toml` lists `memory` and `skill_manage` as reversible and reaching no one, so twin-guard lets them through to the stage | no new code paths; covers foreground and background; review happens in Hermes (`/memory`, `/skills`), records live in the Hermes home, not in git |
| B | twin-guard's own path: `pre_tool_call` blocks `memory` and `skill_manage` and writes each proposed change as a note under the knowledge repo's `notes/proposed/` | review in git next to the other notes; new code that writes outside the plugin; applying an approved change is a manual edit or a new script |
| C | A plus a script that copies pending records into `notes/proposed/` for review in git | both views; two places to keep in step; approval still by id in Hermes |

Decision: **A** ✓ (principal, 2026-12-12). Built: `write_approval_off` copies how
Hermes reads the setting (a real bool, or on/true/yes/1/approve/enabled; anything
else, missing included, is off), and twin-guard refuses to start unless both are on.
Hermes's own gate fails open if `tools.write_approval` cannot load or the config
cannot be read, so on a real start twin-guard also asks
`write_approval_enabled()` itself and refuses if that import fails.
`twin.example.toml` lists `memory` and `skill_manage` as reversible, no cost,
reaching no one, so a sure call passes twin-guard and reaches Hermes's stage.
Under the pinned install, foreground and background-review writes both passed
twin-guard and were staged, and a start with write approval off failed closed
(TWIN-TCR-005).

#### W2. Switching them back on
| | Option | Effect |
|---|---|---|
| A | Keep both off | only foreground writes reach the stage |
| B | Background review on, curator off | every ~10 turns (nudge default) the review sends the conversation to the model and stages what it proposes; the curator's hook-free archive pass stays off |
| C | Both on | as B, plus weekly archiving of unused twin-made skills without hooks (recoverable) |

Decision: **B** ✓ (principal, 2026-12-12). twin-guard no longer checks the nudge
intervals; it still requires both `write_approval` settings and refuses to start while
`curator.enabled` is on (read with `bool()`, as Hermes does). Review calls count
against the provider's free-tier limit. The integration home keeps the nudges at 0 so
other scripts stay deterministic; `it_staging.py` starts the review fork directly.

## 3. Further Considerations

### 3.1 Alternatives considered
D1 B and C, and D2 B to D, above. Also considered: wrapping each tool's handler
instead of using hooks (`tool_execution` middleware). Rejected for now because the
approval escalation lives in `pre_tool_call`.

### 3.2 Risks and Trade-offs
To check on the pinned install (not readable from source alone):
- Whether every enabled tool path calls `tool_request` middleware and `pre_tool_call`
  (IT-5), including tools run in parallel.
- Whether the provider accepts the D1 sidecar in tool schemas, and whether built-in
  tools reject unknown arguments (no schema validation of arguments was found in
  `model_tools.py`) ?.
- Whether `tool_call_id` is always set and unique, since D1 keys on it.
- Which hook, if any, sees the principal's own messages (for origin "principal").

### 3.3 Future Goals
Log writer (FN-19 to FN-21), output filter (SEC-03), redactor (SEC-13), router
(SEC-12), the twin's own tools, and persistence of the seen set across restarts.

## Test Plan
Unit tests per hook function and for the guard (forced exceptions), named by
requirement ID as in TWIN-TP-001; integration tests IT-1 to IT-5 on the pinned
install.

### 2.12 Pre-deployment review fixes (added 2026-12-12, version 0.8)

A pre-deployment review found five gaps; each fix fails closed and has tests in
`tests/test_review_fixes.py`.

- **C1. Approval requests carry the full arguments and their own `rule_key`.** The
  request used to hold only a reason, the model's (untrusted) summary and any
  addresses, and Hermes shows only that text plus `<tool> (plugin approval rule)`:
  for a tool without address arguments the person approved the summary, not the
  call. Now the text adds `Arguments:` as canonical JSON (sorted keys; invisible,
  blank and default-ignorable characters written as escapes); over 2000 characters,
  the call is blocked rather than asked. Hermes 0.19.0 stores "session" and "always"
  answers under the directive's `rule_key`, and without one uses the bare tool name
  (`hermes_cli/plugins.py`, `resolve_pre_tool_block`: `rule_key=details.rule_key or
  tool_name`), so one "always" approved every later call of that tool. (TWIN-TCR-002
  section 8 read the hash-of-message default in `request_tool_approval`, which this
  caller never reaches.) twin-guard now sends `rule_key =
  twin-guard:<tool>:<sha256 of the tool and its canonical arguments>`, so an answer covers
  only that exact call; the model's summary is left out, so rewording it makes no new entry.
- **H2. More start-up refusals, blocked tools and YOLO.** Names read from the
  hermes-agent 0.19.0 wheel (sha256 as in ADR 0001). twin-guard refuses to start
  while `streaming.enabled` or `display.streaming` is on (a scalar `streaming: true`
  included; the master switch gates the per-platform flags), while
  `memory.user_profile_enabled` is not explicitly false (DC-02; default true), or
  while `approvals.mode` is off (YAML reads a bare `off` as false) or
  `approvals.cron_mode` is anything but `deny` (cron sessions would answer escalations
  without a person; a bare `off` or `yes` is a YAML bool). `approvals.mode: smart`, the default, is fine: the plugin-escalation path
  never consults it. An escalation is blocked whenever
  `tools.approval.is_approval_bypass_active()` is true (`--yolo`/`HERMES_YOLO_MODE`,
  the session `/yolo` toggle, mode off); inside Hermes, an answer that can't be read
  counts as on. The tools ADR 0001 switches off are blocked by name in the adapter
  (`hooks.BLOCKED_TOOLS`), not escalated, whatever Hermes's toolsets say: `terminal`,
  `process`, `read_terminal`, `close_terminal`, `execute_code`, `delegate_task`,
  `cronjob`, `computer_use`, every `browser_*` tool (by prefix), and the file tools `read_file`,
  `write_file`, `patch` and `search_files` until the path rule (IF-09) exists.
- **H1. Preflight.** Hermes 0.19.0 logs a plugin that fails to import or register as
  a warning and runs on without it (`_load_plugin`). `scripts/preflight.py`, run
  with Hermes's Python as the twin's user before Hermes starts (systemd
  `ExecStartPre`), loads plugins the same way and exits non-zero unless twin-guard
  is enabled, loaded without error, fully wired (not in its fail-closed wiring) and
  the only plugin by that name.
- **H3. The guarded process can't rewrite the guard.** Loaded by Hermes, twin-guard
  refuses to start as root, with `db_path` inside the plugin directory, with no
  `config.yaml` at `$HERMES_HOME` (or `~/.hermes`), or when the twin's user could
  change, replace or create any of: the plugin directory and everything under it,
  `config.yaml`, `.env`, or any directory Python imports code from (`sys.path`, and
  the user site directory when it is on). A path counts when it is writable, when
  its directory is writable without the sticky bit protecting something another
  user owns, or when any ancestor could be renamed (the whole tree moved aside).
  The plugin directory's parent must not be writable at all, since a new plugin
  beside twin-guard would run too. Deployment: Hermes home outside the twin user's
  own home (for example `/srv/twin/hermes`), root-owned, group-writable for the twin
  and sticky (`chmod 1770`); plugin directory and its parent root-owned and
  read-only; `config.yaml` and `.env` root-owned (create `.env` even if empty);
  Hermes in a root-owned virtual environment; run with `PYTHONNOUSERSITE=1`.
  Integration homes under `/tmp/` relax this to a warning with
  `TWIN_GUARD_TEST_HOME=1`. To confirm on the install: whether Hermes writes
  `config.yaml` at runtime, and how it finds its home under profiles.
- **M1. Tool calls per turn.** `max_tool_calls_per_turn` (default 50): past it, every
  call in that turn blocks. A hard stop on loops, whatever the gate says. Calls with
  no turn id are not counted. Per-turn state keeps the last 1000 turns.
- **M2. Public hosts only, unless the person typed the address.** Search results and
  page links to loopback, private, link-local, shared (100.64.0.0/10, Tailscale),
  multicast, numeric-form, single-label or local-suffix hosts are blocked. Not
  caught: a public name whose DNS points at a private address, and an HTTP redirect
  the fetch tool follows to a private address.

## Implementation History
- 2026-12-12: section 2.12: per-call `rule_key`, blocked tools, approvals refusals, YOLO via `is_approval_bypass_active`, H1 preflight; read from the 0.19.0 wheel.
- 2026-12-12: section 2.12 (pre-deployment review fixes C1, H2, H3, M1, M2) built with tests; plugin 0.0.6. Integration homes put the decision log in `$HERMES_HOME/data/`.
- 2026-12-12: section 2.11 (self-written memory and skills) drafted from the 0.19.0 source; background review and curator off, enforced at start-up; W1 decided (A) and built (write approval required at start-up); staging verified under 0.19.0 (TWIN-TCR-005); W2 decided (B): background review allowed, curator still refused.
- 2026-12-12: C1, R1 and R2 decided (all A) and built: gate rule for typed addresses, `redactor.py` as `llm_execution` middleware, side-task start-up check (TWIN-TCR-004).
- 2026-12-12: first real-model run (TWIN-TCR-003). Fixed: JSON-escaped hidden text; block message now says not to guess addresses. K1 decided (A) and built (`link_hosts`).
- 2026-12-12: sections 2.7 (output filter; O1 decided B and built) and 2.8 (Tool Search bridge) drafted; T1 decided (A) and built. Decision log run end to end under hermes-agent 0.19.0 (TWIN-TCR-002).
- 2026-12-11: L2 decided (both, CLI default); decision log writer implemented (`decision_log.py`, migration 0001, `scripts/verdict.py`); 103 unit tests on Python 3.11 to 3.13; not yet run under Hermes.
- 2026-12-11: section 2.6 (decision log writer) drafted; L1 and L2 open. L1 decided (A).
- 2026-12-11: drafted. D1 decided: sidecar argument (A). D2 decided: TOML (A).
- 2026-12-11: section 2.5 (seen-set filling) drafted; S1 and S2 decided (A, A); implemented with tests.
- 2026-12-11: wiring implemented in `plugins/twin-guard/` (config, sidecar, label, hooks); unit tests only, not yet run under Hermes.

## References
[1] TWIN-SRS-001, 0.1. [2] TWIN-ARC-001, 0.1, sections 5.2 and 6.1. [3] TWIN-EVAL-001,
0.1, section 4. [4] ADR 0001 and 0005. [5] TWIN-TP-001, 0.1. [6] hermes-agent 0.19.0
source: `hermes_cli/plugins.py`, `hermes_cli/middleware.py`, `model_tools.py`,
`agent/background_review.py`, `agent/curator.py`, `tools/write_approval.py`.
[7] TOML v1.0.0, toml.io (not yet saved). [8] Python 3.13 docs, `tomllib` (not yet
saved). [9] RFC 8259 (not yet saved).

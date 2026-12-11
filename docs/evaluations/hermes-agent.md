# Evaluation: Hermes Agent as the twin's harness

Document ID: TWIN-EVAL-001 · Version: 0.1 · Date: 2026-12-11 · Status: draft
Prepared by: {principal.name}
Against: TWIN-SRS-001 draft 0.1 (52 requirements). Feeds: ADR-0001 (harness).

## 1. What was evaluated

Hermes Agent by Nous Research: open source (MIT), Python (PyPI lists >=3.11, <3.14),
runs on the principal's machine or a server, any OpenAI-compatible model endpoint,
local models included. Version: PyPI's stored listing shows 0.19.0 (Jul 20, 2026), but
the docs describe features that may be newer; the exact version is pinned at install.

Read on Dec 11, 2026 (official docs, hermesagent.com): Security; Event Hooks; Memory;
Skills; Toolsets Reference; the docs index (llms.txt). Not read yet: Curator, Email,
Web Search & Extract, Providers, Egress, Sessions. Nothing was installed or run.

## 2. The key finding

Hermes has the right extension points for the twin's code layers, as plugin hooks:

| Hook (official docs) | What it can do | Twin layer it carries |
|---|---|---|
| `pre_tool_call` | sees tool name and arguments; can block, or escalate to human approval. In 0.19.0 a callback that raises is skipped (fail open); only an approval gate error fails closed (see 4.7) | ask/act gate, seen-address rule, path rule, outbound approval |
| `transform_tool_result` | replaces a tool result before the model sees it | sanitizer and untrusted label |
| `transform_llm_output` | replaces the model's response before delivery | output filter |
| `post_tool_call` | sees arguments and result | decision log, seen-address set, request log |

And it has approval switches for its own self-written state:
`memory.write_approval: true` stages memory writes for review (`/memory pending`), and
`skills.write_approval: true` stages skill writes under `~/.hermes/pending/skills/`
(`/skills approve` or `/skills reject`). Tools can be disabled one by one, finer than
toolsets.

So the twin can be built as **Hermes plus one plugin plus a locked-down config**, rather
than a harness from scratch (TWIN-SR-DC-01).

## 3. Requirement by requirement

Legend: N = native; C = configuration; P = our plugin code on Hermes hooks;
G = gap or unknown, needs checking.

| Requirement | Fit | How, or what's missing |
|---|---|---|
| IF-01 only principal instructs | C, P | User authorization allowlists (Security, layer 1); untrusted label via P |
| IF-02 voice same rules | ? G | Voice path (tts, gateways) not read yet |
| IF-03 OpenAI-compatible API | N | Any OpenAI-compatible endpoint; local models supported |
| IF-04 model per decision row | P | Log writer records the model |
| IF-05 seen addresses only | P | `pre_tool_call` on `web_extract`; set filled in `post_tool_call` |
| IF-06 robots.txt, Retry-After | G | Not documented for `web_extract`; check, else P |
| IF-07 log every request | P | `post_tool_call` |
| IF-08 drafts only, no send | P | Hermes email gateway auto-replies over SMTP: disabled. v1 drafts as `.eml` files (proposed) |
| IF-09 repo read/write paths | P | No path rule in docs; `pre_tool_call` path check on file tools |
| FN-01 unattended mode | C, G | `unattended_mode: deny` for dangerous commands; parking decisions needs P |
| FN-02/03/04 save sources | P | Tool wrapping `save_source.py` (or terminal disabled, so P) |
| FN-05 IEEE citations | prompt | Prompt rule |
| FN-06/07 walkthroughs, questions | prompt | Prompt rules; `clarify` tool exists |
| FN-08/09 proposed notes, promotion | P, C | Note tool writes only `notes/proposed/`; promotion stays a manual move |
| FN-10 process raw captures | P | Read path for captures; labeled as data |
| FN-11/12 template list, fallback count | P | `pre_tool_call` on the draft tool checks the index; counter in plugin state |
| FN-13 draft markers, corrections | prompt | Prompt rules; check with a lint in P later |
| FN-14 identity placeholders | P, C | Fill after approval in P; turn off USER.md profile (see DC-02) |
| FN-15/16/17 gate in code | P | `pre_tool_call` returns block or approve from tool metadata and confidence |
| FN-18 report content-pushed steps | prompt, P | Prompt rule; P can't tell why a call was made, so this stays model-side |
| FN-19/20/21 decision log | P | Log writer owns the table; model has no tool for verdict fields |
| US-01 one-look approvals | P, G | Approval prompt content is Hermes's; check it can show full links |
| US-02 return summary | P | Summary command in plugin |
| DB-01/02/03 tables | P | SQLite or other store: ADR |
| DC-01 reuse before build | met | This evaluation |
| DC-02 identity out of context | C | Hermes loads USER.md into the system prompt each session; set `user_profile_enabled: false` |
| DC-03 re-send prompt per task | C, G | System prompt each session; per-task sessions: check |
| DC-04 review self-written state | C | `memory.write_approval: true`, `skills.write_approval: true`; or memory off |
| SEC-01 sanitizer | P | `transform_tool_result` (tested code from prompt v0.8) |
| SEC-02 untrusted label | P | Same hook wraps content in a labeled block |
| SEC-03 output filter | P | `transform_llm_output` |
| SEC-04 least privilege | C | Disable terminal, code execution, browser, computer use, delegation, cron, messaging; keep web, file (path-checked), memory (approval), clarify, todo, our tools |
| SEC-05 approval for outbound | P | `pre_tool_call` escalates to the approval gate |
| SEC-06 harness writes log | P | Plugin |
| SEC-07 layers in code | met | All P items are code |
| SEC-08 credentials out of reach | N, C | Keys in `~/.hermes/.env` (0600); with terminal disabled the model can't read files outside path rule |
| SEC-09 own hosts from config | P | Plugin config |
| SEC-10 injection test set | P | Red-team tests against the plugin |
| SEC-11 pinned supply chain | C | Install a pinned version from PyPI with hashes, not the `curl \| bash` installer |
| SEC-12 public/private routing | C (v1), G (later) | Per-task routing between a free endpoint and a local model: not found in docs read; possible via a model-provider plugin or two profiles. Check. |
| SEC-13 identifier redaction | P | Replace identifiers in `transform_tool_result`, restore in `transform_llm_output`; principal messages: check whether a hook sees them before the model call |
| IF-10 notify principal only | P | Plugin tool with the recipient from config; no recipient argument for the model |
| QA-01 repo checks pass | P | Plugin runs the three checks after repo writes |

## 4. Gaps to check before deciding

1. SEC-12 routing: no longer blocking. Version 1 works on public material only, so one
   route is enough; per-task routing matters once a private route is approved.
2. IF-08 and IF-10 email: checked. Hermes's email gateway polls IMAP and replies over
   SMTP automatically, with no documented drafts or send-off option, so it stays
   disabled. IMAP access to the principal's mail may need a paid plan. Proposed for
   v1: drafts written as RFC 5322 `.eml` files plus plain text, copied into the mail
   client by the principal; the twin holds no mail credentials. IMAP drafts later, if
   the mail provider allows. Notifications (IF-10): candidate is a direct message to
   the principal only, through an allowlisted Hermes gateway (config ADR).
3. IF-06: does `web_extract` honor robots.txt and Retry-After?
4. Whether hooks run for every tool path, including MCP tools and delegated subagents
   (delegation will be disabled, which avoids the second question).
5. The `pre_tool_call` approval escalation: what the principal sees, and whether it
   can show full link addresses (US-01).
6. Where plugin code runs: hooks run in the agent's own process, so the plugin must be
   pinned and reviewed like Hermes itself (Trusting Trust).
7. Checked Dec 11, 2026 in the 0.19.0 source (hermes-agent sdist from PyPI, sha256
   ac986bede64a2785436676c0ea084ec586574f8cb00a9d047e095b435d3e21c0; read, not
   installed): hooks fail open on error. `invoke_hook` in `hermes_cli/plugins.py`
   catches a raising callback, logs a warning and drops its result, so a
   `pre_tool_call` that raises does not block, and a `transform_tool_result` that
   raises leaves the raw result for the model (`model_tools.py`). Only an `approve`
   directive whose approval gate errors, denies or times out is blocked
   (`resolve_pre_tool_block`). Hooks are called synchronously; no timeout was found.
   This differs from the docs read earlier, which may describe a newer version.
   Consequence: twin-guard catches its own errors in every hook and fails closed
   itself (ADR 0001).

## 5. Warnings worth keeping

- Several secondary write-ups report that dangerous-command approval applies only on
  the host and that container backends skip it, treating the container as the
  boundary (not yet checked in the official docs). Our plan disables the terminal, so the twin's boundary is the
  plugin's tool rules plus OS-level isolation of the Hermes process.
- A security write-up (Medium, secondary source) notes that a skill is persistent
  behavior: whoever can influence a skill influences the agent later. That is exactly
  why DC-04 requires `skills.write_approval: true`.

## 6. Recommendation

Adopt Hermes Agent as the harness, provided gap 2 has a workable answer: one
plugin ("twin-guard") carrying the gate, sanitizer, output filter, path and address
rules, decision log and the twin's own tools, plus a locked-down `config.yaml`. If
gap 1 has no answer, the fallback is two Hermes profiles (public and private) with the
plugin choosing which one a task runs in.

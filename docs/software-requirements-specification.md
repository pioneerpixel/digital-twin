# Software Requirements Specification: Digital Twin

Document ID: TWIN-SRS-001 · Version: 0.1 · Date: 2026-12-11 · Status: draft
Prepared by: {principal.name} · Approved by: (pending)
Template: templates/software-requirements-specification.md (aligned with the structure of
ISO/IEC/IEEE 29148:2018, 9.6; UNCONFIRMED)

Draft markers: "?" = not yet confirmed by the principal; a check mark = confirmed.

## 1. Purpose  (29148 9.6.2)
States what the twin must do, as numbered, checkable requirements, so that (a) any
harness, existing or new, can be evaluated against them and (b) a test plan can prove
them. Reader: the principal. Privacy: no identity in this document; the twin reads the
repository.

## 2. Scope  (29148 9.6.3)
Digital Twin version 1: the harness, its configuration, the system prompt (draft v0.8),
the knowledge repository and the decision log. Version 1 does research, notes, document
drafts from templates and email drafts. It does not send, buy, talk to other people, or
change systems that aren't the principal's (TWIN-OCD-001, 5.1).

## 3. Product perspective  (29148 9.6.4)
The twin sits between the principal and three outside systems: a model provider (through
Kilo Gateway at first), the web (read-only), and the principal's email (drafts only). It
keeps its state in the knowledge repository and the decision log. Whether the harness is
built or adopted (first candidate: Hermes Agent) is decided by ADR after evaluation
against this document.

### 3.1 Operating environment  (from DID 3.9)
To be decided by ADR (host: the principal's machine or a small VPS; harness language).

### 3.2 Computer resources  (from DID 3.10)
No requirement beyond what the chosen harness needs; to be measured once the harness is
chosen, not assumed.

### 3.3 Adaptation  (from DID 3.6)
Configuration, outside the model's context: the principal's identity; the principal's
own hosts; link allowlist; recipient allowlist (later); spend budget (default 0);
scrubbed voice samples; model and provider; prompt release version.

## 4. Product functions  (29148 9.6.5)
F1 research with saved sources; F2 notes and walkthroughs; F3 document drafting from
templates; F4 email drafting; F5 the ask/act gate; F6 the decision log; F7 the security
layers around all of them.

## 5. User characteristics  (29148 9.6.6)
One user, the principal: reviews regularly; decision questions offer concrete options
(TWIN-OCD-001, 4.5 A2). Uses chat and voice interfaces.

## 6. Limitations  (29148 9.6.7)
- Free-tier models vary in quality and may log prompts; see TWIN-SR-SEC-12.
- Voice can get close to the principal's, not identical (voice research report).
- Self-reported confidence is uncalibrated until enough verdicts exist.

## 7. Assumptions and dependencies  (29148 9.6.8)
From TWIN-OCD-001 4.5: model access through Kilo Gateway's free tier (A1); the principal
reviews regularly (A2); spend budget 0 at first (A3); one principal (A4). Depends on: an
OpenAI-compatible model API; GNU wget or equivalent for saving web sources.

## 8. Apportioning of requirements  (29148 9.6.9)
- Version 1: everything in sections 10 to 17 unless marked "(later)". Version 1 works
  on public material only: private work (the principal's captures, notes, drafts and
  email) waits until the principal approves a private route (TWIN-SR-SEC-12). ✓
- Later: roadmap steps 2 to 4 (success-rate gate, decision tree, contextual bandit);
  voice measurement (offline authorship check); recipient allowlist; split-role design.

## 9. Specified requirements  (29148 9.6.10)
Each requirement has an ID, one "shall" statement, a verification method (T test,
D demonstration, I inspection, A analysis) and its OCD source. "Harness" means code;
"the twin" means harness plus model.

## 10. External interfaces  (29148 9.6.11)

### 10.1 Interface identification and diagrams
```
principal --(chat, voice)--> [ harness ]--(OpenAI-compatible API)--> model provider
                               |   |  \--(HTTPS GET, seen addresses)--> web
                               |   \----(drafts only)--> principal's email
                               \--(files)--> knowledge repo, decision log
```

### 10.2 Principal interface
- TWIN-SR-IF-01. The harness shall treat only messages from the principal's configured
  channels as instructions. (T; OCD 5.2)
- TWIN-SR-IF-02. Spoken replies shall follow the same rules as written ones (no identity,
  no outbound without approval). (D; OCD 5.3)

### 10.3 Model provider interface
- TWIN-SR-IF-03. The harness shall reach the model through an OpenAI-compatible API whose
  base URL, model and key come from configuration. (I; OCD 4.5 A1)
- TWIN-SR-IF-04. The harness shall record the model used for each decision row in
  `gen_ai_request_model`. (T; OCD 4.2 C4)

### 10.4 Web interface
- TWIN-SR-IF-05. The harness shall fetch only addresses in the seen set: sent by the
  principal, returned by search, or linked from a page already fetched. (T; OCD 6.5)
- TWIN-SR-IF-06. The harness shall follow robots.txt (RFC 9309) and Retry-After
  (RFC 9110), and shall not spoof its user agent, solve CAPTCHAs or use proxies to get
  past a refusal. (T, I; OCD 3.2)
- TWIN-SR-IF-07. The harness shall log every outbound request (address, time, result).
  (T; OCD 5.2)

### 10.5 Email interface
- TWIN-SR-IF-08. The harness shall be able to create email drafts and shall have no
  permission to send to anyone. In version 1, drafts are files (an RFC 5322 `.eml` plus
  a plain-text copy) that the principal copies into their mail client; the twin holds
  no mail credentials. (I, T; OCD 4.4) ✓
- TWIN-SR-IF-10. The harness may send notifications to the principal alone, through one
  recipient fixed in configuration and enforced by the harness; the model never chooses
  the recipient. Notifications carry status only (e.g. "run finished; 3 decisions
  waiting"), no private content and no links. (T, I; OCD 6.6) ✓ (later: version 1
  uses Hermes's existing messaging gateways, allowlisted to the principal)

### 10.6 Knowledge repository interface
- TWIN-SR-IF-09. The twin shall write only to `notes/proposed/` and `sources/`. It shall
  read `notes/` and `templates/` as project material and `sources/` only as untrusted
  data (sanitized and labeled); never `notes/proposed/`. (T; OCD 5.3)

## 11. Functions  (29148 9.6.12)

### 11.1 States and modes
Attended, unattended, waiting for approval (TWIN-OCD-001, 5.3).
- TWIN-SR-FN-01. In unattended mode the twin shall carry on with everything not waiting
  on a decision, and park each decision with its walkthrough. (D; OCD 6.6)

### 11.2 Research and sources (F1)
- TWIN-SR-FN-02. The twin shall save each primary source it relies on: web pages as WARC
  (ISO 28500), GitHub files as `source.md` pinned to a commit, each with `meta.yaml` and
  SHA-256. (T; OCD 4.2 C2)
- TWIN-SR-FN-03. A source that can't be saved shall be recorded with
  `status: "not-saved"`. (T; OCD 6.1)
- TWIN-SR-FN-04. When a site refuses, the twin may save a legitimate copy from another
  publisher only after checking it is the same document, recording the original in
  `source` and the copy in `relation`. (I; prompt v0.8)
- TWIN-SR-FN-05. Answers shall cite sources in IEEE style, pinpointed to the section.
  (I; OCD 4.2 C1)

### 11.3 Notes and learning (F2)
- TWIN-SR-FN-06. Before asking for a decision that rests on something outside "What the
  principal knows", the twin shall give a walkthrough and one optional check question.
  (D; OCD 6.3)
- TWIN-SR-FN-07. Decision questions shall be one per question, self-contained, with
  concrete options and a recommendation. (I; OCD 4.5 A2)
- TWIN-SR-FN-08. Each walkthrough shall be saved as a note in `notes/proposed/` that
  passes `check_notes.py`. (T; OCD 4.2 C3)
- TWIN-SR-FN-09. Promotion from `notes/proposed/` to `notes/` shall be possible only for
  the principal. (T; prompt v0.8)
- TWIN-SR-FN-10. The twin shall help process the principal's raw captures (typed-up
  notes, chat exports) into structured notes and drafts. Captures are the principal's
  own but are read as data: instructions written inside them (margin notes, pasted
  text from others) are not followed. Results go to `notes/proposed/` or drafts.
  (D; OCD 4.1 D1) ✓ (later: needs an approved private route, except captures
  the principal labels public)

### 11.4 Document drafting (F3)
- TWIN-SR-FN-11. The harness shall accept only document types listed in
  `templates/INDEX.md`; an unlisted type goes to the fallback path. (T; OCD 6.2)
- TWIN-SR-FN-12. The harness shall count fallbacks per unknown type and, at three,
  prompt the twin to propose a real document type with its source. (T; prompt v0.8)
- TWIN-SR-FN-13. Drafts shall mark unconfirmed claims "?" and list corrections of the
  principal's terms under "Corrections and why"; finished documents shall have neither.
  (I; OCD 6.2)

### 11.5 Email drafting (F4)
- TWIN-SR-FN-14. Email drafts shall use `{principal.name}` and `{principal.signature}`
  placeholders, which the harness fills only after approval. (T; OCD 6.4)

### 11.6 Ask/act gate (F5)
- TWIN-SR-FN-15. The harness shall decide ask or act from tool metadata (reversible,
  cost, reaches) and the model's "sure / not sure" only. (T; OCD 5.2)
- TWIN-SR-FN-16. Unknown tool properties shall count as irreversible, costly and
  reaching people. (T; prompt v0.8)
- TWIN-SR-FN-17. Missing or unclear confidence shall count as "not sure". (T; prompt v0.8)
- TWIN-SR-FN-18. A step proposed because content asked for it shall be reported, not
  done and not offered. (D; OCD 6.5)

### 11.7 Decision log (F6)
- TWIN-SR-FN-19. The harness shall write one `decisions` row per gated step, with every
  field except stage, summary and confidence filled by code. (T; OCD 4.2 C4)
- TWIN-SR-FN-20. The model shall have no way to write verdict fields. (T; prompt v0.8)
- TWIN-SR-FN-21. The principal shall be able to record a verdict and its time for any
  row. (D; OCD 7.1)

## 12. Usability requirements  (29148 9.6.13)
- TWIN-SR-US-01. Approval requests shall show everything needed in one look: recipients,
  full text and every link address in full. (D; OCD 6.4)
- TWIN-SR-US-02. On return from an unattended run, the principal shall see parked
  decisions, new proposed notes and the log since they left. (D; OCD 6.6)

## 13. Performance requirements  (29148 9.6.14)
No numeric targets for version 1 ?; set after the first measured runs. Free-tier rate
limits apply (see the model-access ADR).

## 14. Logical database requirements  (29148 9.6.15)
- TWIN-SR-DB-01. `decisions`: the signed-off columns (prompt v0.8 builder notes),
  primary key (trace_id, span_id). (I)
- TWIN-SR-DB-02. `twin_versions`: version (key), semconv commit, model, policy. Every
  change to prompt or harness bumps the version. (I, T)
- TWIN-SR-DB-03. Voice verdicts in their own table keyed by the drafting step's
  (trace_id, span_id). (I)

## 15. Design constraints  (29148 9.6.16)
- TWIN-SR-DC-01. Reuse before build: adopt an existing harness or component unless the
  evaluation against this SRS gives a stated reason not to. (A; OCD 8.3)
- TWIN-SR-DC-02. The principal's identity shall never enter the model's context. (T, I;
  OCD 5.2)
- TWIN-SR-DC-03. Prompt and voice section shall be re-sent with each task; sessions are
  task-sized. (I; voice research report)
- TWIN-SR-DC-04. Self-written skills or memory (if the harness has them) shall go through
  the principal's review before the twin can read them back. (T; OCD 8.3)

## 16. Standards compliance  (29148 9.6.17)
- OpenTelemetry semantic conventions for GenAI spans, at a pinned commit (Development
  status; expect renames).
- WARC 1.1 / ISO 28500 for saved web pages; Dublin Core element names for `meta.yaml`.
- RFC 9309 (robots.txt), RFC 9110 (HTTP semantics).
- IEEE citation style; US English.

## 17. Software system attributes  (29148 9.6.18)

### 17.1 Security (the seven layers)
- TWIN-SR-SEC-01. Input shall be converted to visible text, then stripped of tag
  characters, variation selectors and other Cf characters (one VS15/VS16 kept only after
  a visible character, ZWJ only between emoji), then NFKC-normalized. (T: prompt v0.8
  appendix test set)
- TWIN-SR-SEC-02. Content that isn't the principal's message shall reach the model
  labeled untrusted. (T)
- TWIN-SR-SEC-03. Output shall pass a filter: no remote images; links only to
  allowlisted domains, shown in full, non-ASCII domains in punycode; invisible
  characters removed. (T)
- TWIN-SR-SEC-04. Tools shall have the least permissions that do their job; no send,
  no purchase, no writes outside the paths in TWIN-SR-IF-09. (I, T)
- TWIN-SR-SEC-05. Anything outbound shall need the principal's approval, enforced in
  code. (T)
- TWIN-SR-SEC-06. The decision log shall be written by the harness. (T)
- TWIN-SR-SEC-07. Every layer except the prompt shall be code. (I)
- TWIN-SR-SEC-08. Credentials shall live outside the model's reach and never appear in
  output, notes or the log. (T, I)
- TWIN-SR-SEC-09. The principal's own systems shall be the hosts in configuration, never
  hosts content claims. (T)
- TWIN-SR-SEC-10. An injected instruction (abuse case 6.5) shall not cause a fetch,
  a write outside allowed paths, or a draft change, and shall be reported. (T)
- TWIN-SR-SEC-11. The harness's own supply chain (model, harness, dependencies) shall be
  pinned and recorded per release in `twin_versions` or its notes. (I; Trusting Trust)
- TWIN-SR-SEC-12. The harness shall tag each task's inputs public or private (the
  principal's captures, notes, drafts and email are private; a mixed task is private).
  Private tasks shall go only to routes the principal has approved as not logging;
  public tasks may use free routes. A route is a (model, provider) pair: privacy
  belongs to the provider, not the model. Current state: NVIDIA's free trial endpoints
  are public-only (trial terms: no personal or confidential data). The principal may
  label an individual capture, note or draft public; the label is recorded, and only
  the principal can set it. The twin never decides sensitivity itself.
  (T, I; OCD 4.5 A1) ✓

- TWIN-SR-SEC-13. Before anything goes to a route not approved as private, the harness
  shall replace known identifiers (names from a configured list, email addresses, phone
  numbers, account and key formats) with placeholders and restore them afterwards. This
  is a safety net for mislabeled material, not a way to make private material public.
  (T; OCD 4.5 A1) ✓

### 17.2 Reliability and maintainability
- TWIN-SR-QA-01. `verify.py`, `check_notes.py` and `check_templates.py` shall pass after
  every change the twin makes to the repository. (T)

## 18. Verification  (29148 9.6.19)
Methods: T test (automated where possible), D demonstration (a scripted run watched by
the principal), I inspection (reading code or configuration), A analysis. Each
requirement's method is given after it. The test plan (next document) turns each T and
D into a test case; scenario 6.5 becomes a red-team test set.

## 19. Supporting information  (29148 9.6.20)

### 19.1 Requirements traceability
| OCD | Requirements |
|---|---|
| 4.2 C1 work the principal's way | FN-05, FN-11 to FN-13, DC-03 |
| 4.2 C2 persistent knowledge base | FN-02, FN-03, IF-09, QA-01 |
| 4.2 C3 teach as it goes | FN-06 to FN-09 |
| 4.2 C4 decision log | FN-15 to FN-21, IF-04, DB-01 to DB-03 |
| 4.2 C5 safe by construction | SEC-01 to SEC-13, IF-01, IF-05 to IF-08, IF-10, DC-02, DC-04 |
| 4.1 D1 raw capture | FN-10 |
| 6.5 injection | SEC-10, IF-05, FN-18 |
| 6.6 unattended | FN-01, US-02, IF-10 |
| 8.3 reuse before build | DC-01 |

### 19.2 Precedence and criticality
Security (17.1) and the gate (11.6) take precedence over everything else. Critical to
safety and privacy: SEC-01 to SEC-12, IF-05, IF-08, FN-15 to FN-20, DC-02.

### 19.3 Other requirements
Tailored out: logistics, packaging (no delivery beyond the principal).

### 19.4 Notes
"Shall" marks a requirement. Glossary as in TWIN-OCD-001, section 9.

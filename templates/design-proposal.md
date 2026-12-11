# Template: Design proposal (Technical Design Document)

Derived from: principal-sample-p1-tdd (the principal's own Technical Design Document
template); route: principal's house template
Real-world source: kep-template (kubernetes/enhancements, NNNN-kep-template/README.md);
route: canonical original (free), pin to a commit when saved.
Status: CHECKED. Headings are the principal's; the KEP template's table of contents was
read on Dec 11, 2026 (no commit hash visible; pin one when saving).
Life-cycle place: ISO/IEC/IEEE 15288:2023 "design definition".
Depends on: SRS, architecture description. Produces: ADRs for each decision taken.

## How this template was made

- Headings are the principal's own template, unchanged.
- Guidance comes from the matching KEP section (crosswalk below), which shows the shape
  is a real, widely reused one.
- KEP sections with no TDD heading are offered as optional additions at the end.

## Crosswalk (TDD -> KEP)

| TDD | KEP template |
|---|---|
| 1.1 Introduction | Summary; Motivation |
| 1.2 Goals & Non-Goals | Goals; Non-Goals |
| 1.3 Success Evaluation | (Goals: how we'll know it succeeded) |
| 2.1 System Architecture Overview | Proposal |
| 2.2 Component Details | Design Details |
| 2.3 Security & Privacy | (Risks and Mitigations) |
| 2.4 Sequence Diagram(s) | (Design Details) |
| 3.1 Alternatives considered | Alternatives |
| 3.2 Risks and Trade-offs | Risks and Mitigations; Drawbacks |
| 3.3 Future Goals | none |
| none | Test Plan; Implementation History; Production Readiness |

---

# Technical Design Document: {title}

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | in review | accepted | implemented}
Author: {principal.name} · Reviewers: {names}

## 1. Context and objectives
### 1.1 Introduction
<!-- One-paragraph summary a wide audience can follow, then why the change is needed
and what it brings. -->
### 1.2 Goals & Non-Goals
<!-- Goals: what this design must achieve. Non-Goals: what is deliberately out of scope,
to keep discussion focused. -->
### 1.3 Success Evaluation
<!-- How we'll know it succeeded: measurable criteria, linked to SRS requirement IDs
where they exist. -->

## 2. Proposed solution
### 2.1 System Architecture Overview
<!-- What the proposal actually is, at the level of building blocks and their
relationships. Link the architecture description. -->
### 2.2 Component Details
<!-- The nitty-gritty for each component: APIs, data models, behavior, error handling. -->
### 2.3 Security & Privacy
<!-- Threats, safeguards and data handling. Name the trust boundaries and what is trusted
along the build and supply chain. -->
### 2.4 Sequence Diagram(s)
<!-- Key interactions over time, as sequence diagrams. -->

## 3. Further Considerations
### 3.1 Alternatives considered
<!-- Other designs and why they weren't chosen. -->
### 3.2 Risks and Trade-offs
<!-- What could go wrong and how it's mitigated; the drawbacks of this design. -->
### 3.3 Future Goals
<!-- Follow-on work deliberately left for later. -->

## Optional additions (from the KEP template)
### Test Plan
<!-- How the design will be tested: unit, integration, end-to-end. Link the test plan. -->
### Implementation History
<!-- Dated milestones: proposed, accepted, implementation started, done. -->

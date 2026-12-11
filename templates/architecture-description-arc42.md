# Template: Architecture description (arc42)

Derived from: arc42-overview, the 12 template sections; route: standard (free; CC BY-SA 4.0)
Status: CHECKED against the arc42 site's overview page (Dec 11, 2026); source not yet saved.
The site shows no template version number; record the date retrieved instead.
License note: arc42 is CC BY-SA 4.0, so this template (a derivative) carries the same
license and credits arc42.
Life-cycle place: ISO/IEC/IEEE 15288:2023 "architecture definition".
Depends on: Software Requirements Specification (quality requirements, interfaces).
Related: ADRs (section 9 points to them), design proposal.

## How this template was made

- The 12 section names and order are arc42's. Guidance is our own summary of the
  arc42 overview's one-line descriptions.
- Section 9 holds a list of ADRs rather than the decisions themselves, so each decision
  has one home (the ADR file).

---

# Architecture: {system name}

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | approved}
Prepared by: {principal.name}
Based on the arc42 template (arc42.org), CC BY-SA 4.0.

## 1. Introduction and Goals
<!-- The essential requirements in brief, the top 3 to 5 quality goals, and the
stakeholders with what each expects. Link the SRS for detail. -->

## 2. Architecture Constraints
<!-- Rules and external constraints the architecture must respect: technical,
organizational, legal, conventions. -->

## 3. Context and Scope
<!-- The system as a black box: neighboring systems and users, and the external
interfaces. Business context and, where it matters, technical context. -->

## 4. Solution Strategy
<!-- The core ideas: key technology choices, top-level decomposition, how the top
quality goals are reached. -->

## 5. Building Block View
<!-- How the code is structured into building blocks, refined level by level
(level 1 = whitebox of the whole system). -->

## 6. Runtime View
<!-- The important runtime scenarios: how building blocks interact, including startup,
error and exception cases. -->

## 7. Deployment View
<!-- Infrastructure and hardware, and which building blocks run where. -->

## 8. Cross-cutting Concepts
<!-- Topics that apply across many building blocks: security, logging, error handling,
persistence, recurring patterns. -->

## 9. Architecture Decisions
<!-- List of ADRs (number, title, status, link). The decisions themselves live in the
ADR files. -->

## 10. Quality Requirements
<!-- Quality tree and concrete quality scenarios (stimulus -> response -> measure). -->

## 11. Risks and Technical Debt
<!-- Known problems and risks, ranked, each with a planned response. -->

## 12. Glossary
<!-- Important domain and technical terms with definitions. -->

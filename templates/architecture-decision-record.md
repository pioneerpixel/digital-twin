# Template: Architecture Decision Record (ADR)

Derived from: nygard-2011-adr, the post's section list and rules; route: canonical original (free)
Status: CHECKED against Michael Nygard, "Documenting Architecture Decisions," Cognitect
blog, Nov 15, 2011; source not yet saved.
Life-cycle place: written whenever an architecturally significant decision is made
(ISO/IEC/IEEE 15288:2023 "architecture definition" and "design definition").
Listed in: section 9 of the architecture description.

## Rules (from the original post)

- One decision per record, one or two pages, in lightweight markup (Markdown).
- Numbered in sequence; numbers are never reused.
- Kept in the project repository. The post suggests `doc/arch/adr-NNN.md`.
- A reversed decision is not deleted: mark it superseded (or deprecated) and point to
  the record that replaces it.

## How this template was made

- Sections and their order are Nygard's: Title, Context, Decision, Status,
  Consequences. Guidance is our own summary of what the post asks for.

---

# ADR {NNN}: {short noun phrase naming the decision}

## Context
<!-- The forces at play (technical, organizational, project-specific), stated neutrally
as facts. -->

## Decision
<!-- The response to those forces, in full active-voice sentences starting "We will". -->

## Status
<!-- proposed | accepted | deprecated | superseded by ADR {NNN} -->

## Consequences
<!-- The situation after the decision: positive, negative and neutral effects alike. -->

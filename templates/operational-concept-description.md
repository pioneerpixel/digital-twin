# Template: Operational Concept Description (OCD)

Derived from: dod-di-ipsc-81430a, Block 10.2 (content) and 10.1 (format); route: standard (free, US government)
Status: UNCONFIRMED. Headings taken from a text reproduction of the 1994 base DID
(DI-IPSC-81430, metacpan Docs::US_DOD::OCD). The official copy of revision A
(DI-IPSC-81430A, 10 Jan 2000) from ASSIST Quick Search is not yet saved or compared.
Life-cycle place: ISO/IEC/IEEE 15288:2023 technical processes "business or mission
analysis" and "stakeholder needs and requirements definition" (first in the library).
Feeds: Software Requirements Specification (next template).

## How this template was made

- Section numbers and titles follow the DID's Block 10.2 exactly, so documents written
  from it can be compared with others written to the DID.
- Guidance comments are our own summary of what each paragraph must contain.
- Tailoring follows the DID's own rule (10.1.6): a paragraph that doesn't apply keeps its
  number and title, followed by "Tailored out." and a reason. Nothing is deleted.
- Tailored out by default: contract number, CDRL item number and government-stock
  sourcing (contract-specific; we have no contract).
- Modernized wording (meaning unchanged):
  | DID term | Here |
  |---|---|
  | acquirer, developer, support agencies | sponsor, developers, operators and maintainers |
  | users/affected personnel | users and affected people |
  | CDRL, contract | tailored out |

## Format rules (from Block 10.1)

- Diagrams, tables and matrices may replace text wherever they are clearer.
- Title page: document ID, version, date, title, the system it applies to, who prepared
  it, distribution, and release/approval sign-off.
- Table of contents: every numbered paragraph, figure, table and appendix.
- Any paragraph may be split into several for readability.
- Prefer a reference to a standard data dictionary entry over repeating a definition.
- An existing document may stand in for a section if it holds the required content;
  reference it.

---

# Operational Concept Description: {system name}

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | approved}
Prepared by: {principal.name} · Approved by: {name, date}

## 1. Scope
### 1.1 Identification
<!-- Full identification of the system: name, abbreviations, identifiers, version and
release numbers. -->
### 1.2 System overview
<!-- What the system is for, its history, who sponsors, uses, develops, operates and
maintains it, where it runs, and related documents. -->
### 1.3 Document overview
<!-- Purpose and contents of this document, and any security or privacy considerations
in using it. -->

## 2. Referenced documents
<!-- Every document referenced: number, title, revision, date. IEEE-style numbered
references. -->

## 3. Current system or situation
### 3.1 Background, objectives, and scope
### 3.2 Operational policies and constraints
### 3.3 Description of current system or situation
<!-- Environment, major components and how they connect, external interfaces,
capabilities and functions, charts of how users see it, performance, quality
attributes, safety, security, privacy and continuity. Organize by states or modes
if it has them. -->
### 3.4 Users or involved personnel
<!-- Types of users, their organization, skills, responsibilities and interactions. -->
### 3.5 Support concept
<!-- Who supports it and how: facilities, equipment, software, repair criteria,
maintenance, supply. -->

## 4. Justification for and nature of changes
### 4.1 Justification for change
<!-- New or changed needs, and the deficiencies of the current system. -->
### 4.2 Description of needed changes
### 4.3 Priorities among the changes
<!-- Each change marked essential, desirable or optional; desirable and optional ones
ranked. -->
### 4.4 Changes considered but not included
<!-- And why. (Compare: "Non-Goals" in the design proposal template.) -->
### 4.5 Assumptions and constraints

## 5. Concept for a new or modified system
### 5.1 Background, objectives, and scope
### 5.2 Operational policies and constraints
### 5.3 Description of the new or modified system
<!-- Same topics as 3.3, for the new system. -->
### 5.4 Users/affected personnel
### 5.5 Support concept

## 6. Operational scenarios
<!-- One or more step-by-step scenarios showing the system's role, how users interact
with it, its interfaces, and every state or mode. -->

## 7. Summary of impacts
### 7.1 Operational impacts
### 7.2 Organizational impacts
### 7.3 Impacts during development

## 8. Analysis of the proposed system
### 8.1 Summary of advantages
<!-- Linked back to the deficiencies in 4.1. -->
### 8.2 Summary of disadvantages/limitations
### 8.3 Alternatives and trade-offs considered
<!-- (Compare: "Alternatives" in the design proposal template.) -->

## 9. Notes
<!-- Background, glossary, alphabetical acronyms and abbreviations, definitions. -->

## A. Appendixes
<!-- Supplementary material, lettered A, B, C; each referenced from the body. -->

---

## Repository files to add

sources/dod-di-ipsc-81430a/meta.yaml

```yaml
# Descriptive fields use Dublin Core names (ISO 15836). version, status, file, sha256 are this repo's own.
id: "dod-di-ipsc-81430a"
title: "Data Item Description: Operational Concept Description (OCD), DI-IPSC-81430A"
creator: "US Department of Defense"
identifier: "https://quicksearch.dla.mil/"
date_retrieved: ""
format: "application/pdf"
version: "A"
status: "not-saved"
file: ""
sha256: ""
date: "2000-01-10"
relation: "Revision A of DI-IPSC-81430 (1994), a MIL-STD-498 data item description; MIL-STD-498 was cancelled in 1998. Official copy: ASSIST Quick Search (public, no account). Template headings were read from a text reproduction of the 1994 base (metacpan Docs::US_DOD::OCD) and still need comparing with this revision."
```

Before saving: replace `identifier` with the document's own Quick Search address, check
the PDF is DI-IPSC-81430A, and check its revision history for the 2013 and 2021 entries
another index lists (likely notices, not new content).

templates/operational-concept-description.md: this file, from "# Operational Concept
Description" down to "## A. Appendixes", with the header lines above it.

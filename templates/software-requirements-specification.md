# Template: Software Requirements Specification (SRS)

Derived from: bsi-29148-2018-preview, contents list, Clause 9.6 (headings); route: preview (headings only)
Guidance from: dod-di-ipsc-81433a, Block 10.2; route: standard (free, US government)
Status: UNCONFIRMED. 29148 headings read from BSI's free preview of BS ISO/IEC/IEEE
29148:2018 (contents list only; clause text not read). DID guidance read from a text
reproduction of the 1994 base DID (metacpan Docs::US_DOD::SRS); the official
DI-IPSC-81433A (15 Dec 1999) is not yet saved or compared.
Claim allowed: "aligned with the structure of ISO/IEC/IEEE 29148:2018, 9.6". Never "conformant".
Life-cycle place: ISO/IEC/IEEE 15288:2023 "system requirements definition".
Depends on: Operational Concept Description. Feeds: architecture description, design
proposal, test plan (every requirement needs a test).

## How this template was made

- Section order and titles follow 29148:2018 clause 9.6 (the current standard), as listed
  in its contents. Section numbers here are our own (9.6.2 becomes 1, and so on); the
  29148 clause is noted on each heading. 9.6.1 "SRS overview" is not used as a
  section: its text is unread, and it most likely introduces the clause.
- The guidance under each heading comes from the DID paragraph that covers the same
  ground (crosswalk below). Where no DID paragraph matches, the guidance is marked
  "(no free source; heading only)": fill it from what the heading plainly asks.
- DID paragraphs with no 29148 heading are placed under the nearest 29148 heading and
  marked "(from DID x.y)".
- Interface requirements live in section 9 (External interfaces). The DID allows them in
  the SRS or in a separate Interface Requirements Specification; this library keeps them
  in the SRS, so there is no separate IRS template.

## Crosswalk (29148:2018 clause -> DID DI-IPSC-81433 paragraph)

| 29148 9.6 | DID 10.2 |
|---|---|
| 9.6.2 Purpose | 1.3 Document overview |
| 9.6.3 Scope | 1.1 Identification |
| 9.6.4 Product perspective | 1.2 System overview; 3.6 Adaptation; 3.9 Environment; 3.10 Computer resources |
| 9.6.5 Product functions | (summary of 3.2) |
| 9.6.6 User characteristics | 3.13 Personnel-related (users) |
| 9.6.7 Limitations | none |
| 9.6.8 Assumptions and dependencies | none |
| 9.6.9 Apportioning of requirements | none |
| 9.6.10 Specified requirements | 3 Requirements (introduction) |
| 9.6.11 External interfaces | 3.3 External interface requirements |
| 9.6.12 Functions | 3.1 States and modes; 3.2 Capability requirements |
| 9.6.13 Usability requirements | 3.13 Personnel-related (human factors); 3.14 Training |
| 9.6.14 Performance requirements | 3.2.x (performance parts); 3.10.2 Resource utilization |
| 9.6.15 Logical database requirements | 3.5 Internal data |
| 9.6.16 Design constraints | 3.12 Design and implementation constraints; 3.4 Internal interfaces |
| 9.6.17 Standards compliance | 3.12 (standards parts) |
| 9.6.18 Software system attributes | 3.11 Quality factors; 3.7 Safety; 3.8 Security and privacy |
| 9.6.19 Verification | 4 Qualification provisions |
| 9.6.20 Supporting information | 5 Traceability; 6 Notes; Appendixes; 3.15 Logistics; 3.16 Other; 3.17 Packaging; 3.18 Precedence |

## Rules for every requirement (from DID 10.2, section 3)

- Give each requirement a project-unique identifier (e.g. SRS-042).
- State it so it can be tested or otherwise checked objectively.
- Name its verification method (section 18) and trace it (section 19.1).

---

# Software Requirements Specification: {system name}

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | approved}
Prepared by: {principal.name} · Approved by: {name, date}

## 1. Purpose  (29148 9.6.2)
<!-- What this document is for and who reads it; any security or privacy considerations
in using it. -->

## 2. Scope  (29148 9.6.3)
<!-- Identify the software: name, abbreviations, identifiers, version and release. What
it will and won't do. -->

## 3. Product perspective  (29148 9.6.4)
<!-- How the software fits into the wider system: purpose, history, stakeholders,
operating sites, related documents. -->
### 3.1 Operating environment  (from DID 3.9)
<!-- Required hardware, operating system and other software it runs with. -->
### 3.2 Computer resources  (from DID 3.10)
<!-- Hardware; limits on CPU, memory, I/O, storage and network use and how they're
measured; required software with versions; network topology, rates and timing. -->
### 3.3 Adaptation  (from DID 3.6)
<!-- Installation-dependent data and parameters it must use or provide. -->

## 4. Product functions  (29148 9.6.5)
<!-- Short summary of the major functions; details go in section 11. -->

## 5. User characteristics  (29148 9.6.6)
<!-- Types of users and support staff, their skills and what they do. -->

## 6. Limitations  (29148 9.6.7)
<!-- (no free source; heading only) -->

## 7. Assumptions and dependencies  (29148 9.6.8)
<!-- (no free source; heading only) -->

## 8. Apportioning of requirements  (29148 9.6.9)
<!-- (no free source; heading only) -->

## 9. Specified requirements  (29148 9.6.10)
<!-- Introduction to sections 10 to 18; the per-requirement rules above apply. -->

## 10. External interfaces  (29148 9.6.11)
### 10.1 Interface identification and diagrams
<!-- Each external interface: identifier, the entities on each side, a diagram. -->
### 10.x {interface identifier}
<!-- For each interface, as applicable: priority; type (real-time transfer, storage and
retrieval, ...); data elements (name, type, size, units, range, accuracy, source);
data assemblies (records, messages, files, displays, reports); communication methods
(links, formatting, flow control, rates, routing, security); protocol (layer,
packeting, error control, synchronization, status); other characteristics. -->

## 11. Functions  (29148 9.6.12)
### 11.1 States and modes
<!-- Each distinct state or mode, or "none". Tie each requirement to the states it
applies in. -->
### 11.x {capability}
<!-- Requirements for one capability, including error handling and behavior under
emergency or degraded conditions. -->

## 12. Usability requirements  (29148 9.6.13)
<!-- Human factors and error prevention for users and support staff; training needs. -->

## 13. Performance requirements  (29148 9.6.14)
<!-- Timing, throughput, capacity; resource-use limits. -->

## 14. Logical database requirements  (29148 9.6.15)
<!-- Internal data, databases and data files, or "left to design". -->

## 15. Design constraints  (29148 9.6.16)
<!-- Constraints on architecture, languages, standards, expandability; internal
interfaces, or "left to design". -->

## 16. Standards compliance  (29148 9.6.17)
<!-- Standards the software must follow, with versions. -->

## 17. Software system attributes  (29148 9.6.18)
<!-- Quality requirements (reliability, availability, maintainability, ...); safety;
security and privacy (environment, risks, safeguards, policies, accountability). -->

## 18. Verification  (29148 9.6.19)
<!-- Methods: demonstration, test, analysis, inspection, special. The method for each
requirement, e.g. a table of requirement ID -> method. -->

## 19. Supporting information  (29148 9.6.20)
### 19.1 Requirements traceability
<!-- Each requirement to the system or stakeholder need it comes from, and back. -->
### 19.2 Precedence and criticality  (from DID 3.18)
<!-- Order of precedence or weights; which are critical to safety, security or privacy. -->
### 19.3 Other requirements  (from DID 3.15, 3.16, 3.17)
<!-- Logistics, packaging and delivery, anything else. Tailor out what doesn't apply. -->
### 19.4 Notes
<!-- Background, glossary, acronyms. -->

# Template: Interface Design Description (IDD)

Derived from: dod-di-ipsc-81436a, Block 10.2; route: standard (free, US government)
Status: UNCONFIRMED. Headings read from a text reproduction of the 1994 base DID
(metacpan Docs::US_DOD::IDD). That copy numbers "System overview" as 2.2, which breaks
the DID pattern; this template uses 1.2, matching every other DID. Check against the
official DI-IPSC-81436A when saved.
Life-cycle place: ISO/IEC/IEEE 15288:2023 "design definition".
Depends on: SRS section 10 (external interface requirements).
Use for: documenting how an interface between two systems actually works, the everyday
document of integration work. For a wire protocol meant for others to implement, use
the protocol specification template instead.

## How this template was made

- Numbers and titles follow the DID's Block 10.2. Guidance is our own summary.
- The seven per-interface characteristics (3.x.1 to 3.x.7) are the same list the SRS
  uses for interface requirements, so a requirement and its design line up item by item.
- Tailoring as in the OCD template: a paragraph that doesn't apply keeps its number and
  title, followed by "Tailored out." and a reason.

---

# Interface Design Description: {interface or system name}

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | approved}
Prepared by: {principal.name} · Approved by: {name, date}

## 1. Scope
### 1.1 Identification
<!-- The systems, interfacing entities and interfaces covered, with identifiers and
versions. -->
### 1.2 System overview
<!-- Purpose of the systems involved, history, who owns and operates each side. -->
### 1.3 Document overview
<!-- Purpose and contents of this document; security or privacy considerations. -->

## 2. Referenced documents
<!-- Every document referenced: number, title, revision, date. -->

## 3. Interface design
<!-- Introduction: state or mode dependencies, and design conventions needed to read
the rest. Other documents (an API spec, a schema) may be referenced instead of
repeated. -->
### 3.1 Interface identification and diagrams
<!-- Each interface: unique identifier, the entities on each side, a diagram. -->
### 3.x {interface identifier}
#### 3.x.1 Priority
<!-- Priority the interfacing entities give this interface. -->
#### 3.x.2 Type of interface
<!-- e.g. real-time transfer, storage and retrieval, request/response, event stream. -->
#### 3.x.3 Data elements
<!-- Each element: name, type, size, format, units, range, accuracy, source, security. -->
#### 3.x.4 Data element assemblies
<!-- Records, messages, files, displays, reports: structure and ordering. -->
#### 3.x.5 Communication methods
<!-- Links, message formatting, flow control, transfer rates, routing, addressing. -->
#### 3.x.6 Protocols
<!-- Layering, packeting, error control and recovery, synchronization, status. -->
#### 3.x.7 Other characteristics
<!-- Anything else, e.g. physical compatibility. Usually "Tailored out." -->

## 4. Requirements traceability
<!-- Each interface to the SRS requirements it meets, and back. -->

## 5. Notes
<!-- Background, glossary, acronyms. -->

## A. Appendixes
<!-- Supplementary material, lettered, referenced from the body. -->

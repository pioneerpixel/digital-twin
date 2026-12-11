# Template: Test plan

Derived from: vde-29119-3-2021-preview, contents list, Clauses 5.2 and 7.2 (headings);
route: preview (headings only)
Guidance from: dod-di-ipsc-81438a, Block 10.2; route: standard (free, US government)
Status: UNCONFIRMED. 29119-3 headings read from VDE Verlag's free preview of
ISO/IEC/IEEE 29119-3:2021 (contents list only; clause text not read). DID guidance read
from a text reproduction of the 1994 base Software Test Plan DID (metacpan
Docs::US_DOD::STP); the official DI-IPSC-81438A is not yet saved or compared.
Claim allowed: "aligned with the structure of ISO/IEC/IEEE 29119-3:2021, 7.2". Never
"conformant".
Life-cycle place: written during planning, straight after the SRS (MIL-STD-498 puts it
under 5.1, planning); run during ISO/IEC/IEEE 15288:2023 "verification".
Depends on: SRS (every requirement needs a test). Feeds: test completion report.

## How this template was made

- Section order and titles follow 29119-3:2021 clause 7.2, preceded by the common
  information elements from clause 5.2. Section numbers here are our own.
- Guidance comes from the DID paragraph covering the same ground (crosswalk below).
  Headings with no DID match are marked "(no free source; heading only)".

## Crosswalk (29119-3:2021 -> DID DI-IPSC-81438)

| 29119-3 | DID 10.2 |
|---|---|
| 5.2.1-5.2.9 Common information elements | 1 Scope; 2 Referenced documents; 7 Notes |
| 7.2.2 Context of testing | 1.4 Relationship to other plans; 4.2.x Items to be tested |
| 7.2.3 Assumptions and constraints | 4.1.3 General test conditions (partly) |
| 7.2.4 Stakeholders | 3.x.6 Participating organizations |
| 7.2.5 Testing communication | none |
| 7.2.6 Risk register | none |
| 7.2.7 Test strategy | 4.1.1 Levels; 4.1.2 Classes; 4.1.3 Conditions; 4.1.4 Progression; 4.1.5 Data recording; 3.x Test environment; 6 Traceability |
| 7.2.8 Testing activities and estimates | 4.2.x.y Planned tests |
| 7.2.9 Staffing | 3.x.7 Personnel; 3.x.8 Orientation plan |
| 7.2.10 Schedule | 5 Test schedules |

---

# Test Plan: {system name}

Unique identifier: {id} · Issuing organization: {org} · Approval authority: {name}
Status: {draft | approved} · Date: {YYYY-MM-DD} · Prepared by: {principal.name}

## Change history  (29119-3 5.2.4)
<!-- Version, date, author, summary of change. -->

## 1. Introduction  (29119-3 5.2.6)
<!-- What is being tested and why this plan exists. -->

## 2. Scope  (29119-3 5.2.7)
<!-- Software and versions covered; what is out of scope. -->

## 3. References  (29119-3 5.2.8)
<!-- SRS, design documents, standards, with versions. -->

## 4. Context of testing  (29119-3 7.2.2)
<!-- The items to be tested and how this plan relates to other plans. -->

## 5. Assumptions and constraints  (29119-3 7.2.3)
<!-- Conditions that apply to all or some tests; limits on time, tools, environments. -->

## 6. Stakeholders  (29119-3 7.2.4)
<!-- Who takes part in testing and what each is responsible for. -->

## 7. Testing communication  (29119-3 7.2.5)
<!-- (no free source; heading only) -->

## 8. Risk register  (29119-3 7.2.6)
<!-- (no free source; heading only) -->

## 9. Test strategy  (29119-3 7.2.7)
### 9.1 Test levels and types
<!-- Levels (unit, integration, system) and classes of test (functional, performance,
security, ...). -->
### 9.2 Test environment
<!-- Software, hardware, other materials, and how the environment is set up and
controlled. Licensing issues for any element. -->
### 9.3 Test progression and retesting
<!-- The order tests build on each other; when and how failed tests are rerun. -->
### 9.4 Data recording and analysis
<!-- How results are recorded, processed and kept. -->
### 9.5 Requirements traceability
<!-- Each test to the SRS requirements it covers, and each requirement to its tests. -->

## 10. Testing activities and estimates  (29119-3 7.2.8)
<!-- Each planned test: identifier, objective, level, type, method, requirements
covered, data, effort estimate. -->

## 11. Staffing  (29119-3 7.2.9)
<!-- People and skills needed, and any orientation or training before testing. -->

## 12. Schedule  (29119-3 7.2.10)
<!-- When each test activity happens. -->

## 13. Glossary  (29119-3 5.2.9)

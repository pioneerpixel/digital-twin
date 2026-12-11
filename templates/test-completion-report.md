# Template: Test completion report

Derived from: vde-29119-3-2021-preview, contents list, Clauses 5.2 and 7.4 (headings);
route: preview (headings only)
Guidance from: dod-di-ipsc-81440a, Block 10.2; route: standard (free, US government)
Status: UNCONFIRMED. 29119-3 headings read from VDE Verlag's free preview (contents list
only). DID guidance read from a text reproduction of the 1994 base Software Test Report
DID (metacpan Docs::US_DOD::STR), which numbers some headings oddly (1.0, 10.0); this
template follows the standard's pattern. The official DI-IPSC-81440A is not yet saved
or compared.
Claim allowed: "aligned with the structure of ISO/IEC/IEEE 29119-3:2021, 7.4". Never
"conformant".
Life-cycle place: ISO/IEC/IEEE 15288:2023 "verification", at the end of testing.
Depends on: test plan.

## How this template was made

- Section order and titles follow 29119-3:2021 clause 7.4, preceded by the clause 5.2
  common elements. Guidance from the matching DID paragraph (crosswalk below).
- The DID's detailed per-test results and test log belong, in 29119-3, to separate
  documents (8.9 actual results and test result, 8.10 test execution log). They are
  referenced here, not repeated.

## Crosswalk (29119-3:2021 -> DID DI-IPSC-81440)

| 29119-3 | DID 10.2 |
|---|---|
| 7.4.2 Summary of testing performed | 4.x.1 Summary of test results |
| 7.4.3 Deviations from planned testing | 4.x.3 Deviations from test cases/procedures |
| 7.4.4 Test completion evaluation | 3.1 Overall assessment; 3.2 Impact of test environment |
| 7.4.5 Factors that blocked progress | 4.x.2 Problems encountered |
| 7.4.6 Test measures | none |
| 7.4.7 Residual risks | 3.1 (remaining deficiencies) |
| 7.4.8 Test deliverables | none |
| 7.4.9 Reusable test assets | none |
| 7.4.10 Lessons learned | 3.3 Recommended improvements |
| (8.10 Test execution log) | 5 Test log |

---

# Test Completion Report: {system name}

Unique identifier: {id} · Issuing organization: {org} · Approval authority: {name}
Status: {draft | approved} · Date: {YYYY-MM-DD} · Prepared by: {principal.name}

## Change history  (29119-3 5.2.4)

## 1. Introduction and scope  (29119-3 5.2.6, 5.2.7)
<!-- What was tested, against which test plan and version. -->

## 2. References  (29119-3 5.2.8)
<!-- Test plan, SRS, test logs and result records. -->

## 3. Summary of testing performed  (29119-3 7.4.2)
<!-- Each test's completion status; pointers to details where results differed from
expected. -->

## 4. Deviations from planned testing  (29119-3 7.4.3)
<!-- Each deviation from the plan or procedures, why, and its effect on the validity of
the results. -->

## 5. Test completion evaluation  (29119-3 7.4.4)
<!-- Overall assessment of the software tested; how the test environment differs from
real operation and what that means for the results. -->

## 6. Factors that blocked progress  (29119-3 7.4.5)
<!-- Problems met: affected steps, problem reports, retries, restart points. -->

## 7. Test measures  (29119-3 7.4.6)
<!-- (no free source; heading only) -->

## 8. Residual risks  (29119-3 7.4.7)
<!-- Deficiencies and risks that remain, and their impact. -->

## 9. Test deliverables  (29119-3 7.4.8)
<!-- (no free source; heading only) -->

## 10. Reusable test assets  (29119-3 7.4.9)
<!-- (no free source; heading only) -->

## 11. Lessons learned  (29119-3 7.4.10)
<!-- Recommended improvements to design, operation or testing, or "None". -->

## 12. Glossary  (29119-3 5.2.9)

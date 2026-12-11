# Template: Protocol or interface specification (RFC style)

Derived from: rfc7322, Section 4 "Structure of an RFC"; route: standard (free; IETF/IAB)
Status: CHECKED against RFC 7322 (Informational, Sep 2014) as read on Dec 11, 2026; not
yet saved. A revision is in progress (draft-rpc-rfc7322bis, an Internet-Draft), and the
RFC Editor's web style guide updates some of 7322; check both when saving.
Life-cycle place: ISO/IEC/IEEE 15288:2023 "design definition".
Use for: a protocol, data format or interface that other people will implement. Not
for submission to the IETF (the RFC Editor supplies several parts itself); this uses
RFC structure because it's the best-tested shape for specifications.

## How this template was made

- Parts and order are RFC 7322 Section 4. Parts the RFC Editor supplies (first-page
  header, Status of This Memo, Copyright Notice) are replaced by our own document block.
- Required parts are marked (required); the rest are optional per RFC 7322.
- Citation style inside this document follows the RFC Style Guide ("Section 6.5 of
  [RFC4254]"), the one exception to the IEEE rule.

---

# {Title}  (required, 7322 Sec. 4.2)

Document ID: {id} · Version: {version} · Date: {YYYY-MM-DD} · Status: {draft | stable}
Author: {principal.name}

## Abstract  (required, 7322 Sec. 4.3)
<!-- A few sentences: what is specified and why. No citations. -->

## Table of Contents  (required, 7322 Sec. 4.7)

## 1. Introduction  (required, 7322 Sec. 4.8.1)
<!-- The problem, the scope, and how the document is organized. -->

## 2. Requirements Language  (optional, 7322 Sec. 4.8.2)
<!-- Include only if using MUST/SHOULD/MAY as defined in BCP 14 (RFC 2119, RFC 8174). -->

## 3. {Body sections}
<!-- Terminology, protocol overview, message formats, state machines, procedures, error
handling. As many sections as needed. -->

## N. IANA Considerations  (required in drafts, 7322 Sec. 4.8.3)
<!-- Registries or values this needs assigned, or "This document has no IANA actions." -->

## N+1. Internationalization Considerations  (optional, 7322 Sec. 4.8.4)
<!-- Expected whenever text, names or identifiers cross languages or scripts. -->

## N+2. Security Considerations  (required, 7322 Sec. 4.8.5)
<!-- Threats, what the protocol protects and doesn't, and what implementers must do. -->

## N+3. References  (7322 Sec. 4.8.6)
### N+3.1 Normative References
<!-- Documents an implementer must read. -->
### N+3.2 Informative References
<!-- Background only. -->

## Appendix A. {title}  (optional, 7322 Sec. 4.9)

## Acknowledgements  (optional, 7322 Sec. 4.10)

## Contributors  (optional, 7322 Sec. 4.11)

## Author's Address  (required, 7322 Sec. 4.12)
<!-- {principal.signature}, filled by the harness. -->

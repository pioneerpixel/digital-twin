# Template library: index

Built Dec 11, 2026. The twin picks document types only from this list (the harness
enforces it). Order is the ISO/IEC/IEEE 15288:2023 life-cycle order, which MIL-STD-498's
own paragraph order matches; templates were also built in this order, because later
documents refer back to earlier ones.

## Routes and what they let a document claim

| Route | Meaning | Claim allowed |
|---|---|---|
| standard (free) | Built from a free standard or specification, read in full | "follows {source}" |
| canonical original | Built from the original published form (a post, an example) | "follows the structure of {source}" |
| preview (headings only) | Headings from a paid standard's free preview; clause text unread | "aligned with the structure of {standard}", never "conformant" |
| house template | The principal's own template | none needed |

Status: CHECKED = matches the source as read; UNCONFIRMED = read from an unofficial
reproduction or a preview, still to compare with the official text. Nothing is saved
to the knowledge base yet (this workspace can't run wget); see "To finish" below.

## The library

| # | 15288 process | Document | File | Built from | Status |
|---|---|---|---|---|---|
| 1 | Business or mission analysis; stakeholder needs | Operational Concept Description | operational-concept-description.md | DI-IPSC-81430A (DID) | UNCONFIRMED |
| 2 | System requirements definition | Software Requirements Specification | software-requirements-specification.md | 29148:2018 9.6 headings (preview) + DI-IPSC-81433A guidance | UNCONFIRMED |
| 3 | Architecture definition | Architecture description | architecture-description-arc42.md | arc42 (12 sections) | CHECKED |
| 3 | Architecture and design definition | Architecture Decision Record | architecture-decision-record.md | Nygard 2011 | CHECKED |
| 4 | Design definition | Design proposal (TDD) | design-proposal.md | Principal's TDD + KEP template crosswalk | CHECKED |
| 4 | Design definition | Interface Design Description | interface-design-description.md | DI-IPSC-81436A (DID) | UNCONFIRMED |
| 4 | Design definition | Protocol or interface specification | protocol-specification-rfc.md | RFC 7322 Section 4 | CHECKED |
| 5 | Verification (planned) | Test plan | test-plan.md | 29119-3:2021 7.2 headings (preview) + DI-IPSC-81438A guidance | UNCONFIRMED |
| 6 | Implementation; transition | README | readme.md | Standard Readme spec | CHECKED |
| 6 | Transition; maintenance | Changelog | changelog.md | Keep a Changelog 2.0.0 | CHECKED |
| 7 | Verification (run) | Test completion report | test-completion-report.md | 29119-3:2021 7.4 headings (preview) + DI-IPSC-81440A guidance | UNCONFIRMED |
| 8 | Operation; maintenance | Postmortem | postmortem.md | Google SRE book example | CHECKED |

## Considered and left out

| Document | Why not |
|---|---|
| Interface Requirements Specification (DID 81434) | Interface requirements go in SRS section 10; the DID allows either |
| Software Design Description (DID 81435; IEEE 1016) | Covered by arc42 (building block and runtime views) plus the design proposal; IEEE 1016-2009 is inactive and paid |
| Database Design Description (DID 81437) | Covered by SRS section 14 and arc42 section 8 until a project needs more |
| Development, installation and transition plans (DIDs 81427-81429) | Contract-oriented; little use for one person's projects |
| Test case and procedure specifications (29119-3 8.3, 8.4) | Add when a project needs formal test cases; the test plan covers planning |
| Test status report (29119-3 7.3) | For long test campaigns; add when needed |

## To finish (needs the principal's machine)

1. Run the block below from the knowledge repo root. It creates a `meta.yaml` for each
   new source, all `not-saved`.
2. Web sources: `python3 scripts/save_source.py --all-unsaved`.
3. DIDs: download each official PDF from ASSIST Quick Search (public, no account), put
   its address in `identifier`, then save it. Compare each with its template and remove
   UNCONFIRMED, or fix what differs.
4. GitHub sources (KEP template, Standard Readme spec): pin a commit and save as
   `source.md`, as the README describes.
5. Copy the templates into `templates/`.

```sh
mk() {  # mk <id> <title> <creator> <identifier> <format> <version> <date> <relation>
  mkdir -p "sources/$1"
  {
    echo '# Descriptive fields use Dublin Core names (ISO 15836). version, status, file, sha256 are this repo'"'"'s own.'
    printf 'id: "%s"\ntitle: "%s"\ncreator: "%s"\nidentifier: "%s"\n' "$1" "$2" "$3" "$4"
    printf 'date_retrieved: ""\nformat: "%s"\nversion: "%s"\nstatus: "not-saved"\nfile: ""\nsha256: ""\n' "$5" "$6"
    if [ -n "$7" ]; then printf 'date: "%s"\n' "$7"; fi
    if [ -n "$8" ]; then printf 'relation: "%s"\n' "$8"; fi
  } > "sources/$1/meta.yaml"
}
mk dod-di-ipsc-81430a "Data Item Description: Operational Concept Description (OCD), DI-IPSC-81430A" "US Department of Defense" "https://quicksearch.dla.mil/" "application/pdf" "A" "2000-01-10" "MIL-STD-498 DID (standard cancelled 1998). Replace identifier with the Quick Search document address."
mk dod-di-ipsc-81433a "Data Item Description: Software Requirements Specification (SRS), DI-IPSC-81433A" "US Department of Defense" "https://quicksearch.dla.mil/" "application/pdf" "A" "1999-12-15" "MIL-STD-498 DID (standard cancelled 1998). Replace identifier with the Quick Search document address."
mk dod-di-ipsc-81436a "Data Item Description: Interface Design Description (IDD), DI-IPSC-81436A" "US Department of Defense" "https://quicksearch.dla.mil/" "application/pdf" "A" "" "MIL-STD-498 DID (standard cancelled 1998). Replace identifier with the Quick Search document address; fill in date."
mk dod-di-ipsc-81438a "Data Item Description: Software Test Plan (STP), DI-IPSC-81438A" "US Department of Defense" "https://quicksearch.dla.mil/" "application/pdf" "A" "" "MIL-STD-498 DID (standard cancelled 1998). Replace identifier with the Quick Search document address; fill in date."
mk dod-di-ipsc-81440a "Data Item Description: Software Test Report (STR), DI-IPSC-81440A" "US Department of Defense" "https://quicksearch.dla.mil/" "application/pdf" "A" "" "MIL-STD-498 DID (standard cancelled 1998). Replace identifier with the Quick Search document address; fill in date."
mk bsi-29148-2018-preview "BS ISO/IEC/IEEE 29148:2018 Requirements engineering (free preview: contents)" "BSI; ISO/IEC/IEEE" "https://webstore.ansi.org/preview-pages/BSI/preview_30357521.pdf" "application/pdf" "2018" "2018-11-30" "Publisher preview only; clause text not included. Full standard is paid (not bought)."
mk vde-29119-3-2021-preview "ISO/IEC/IEEE 29119-3:2021 Test documentation (free preview: contents)" "VDE Verlag; ISO/IEC/IEEE" "https://assets.vde-verlag.de/iec-normen/preview-pdf/info_isoiecieee29119-3%7Bed2.0%7Den.pdf" "application/pdf" "2021" "2021-10" "Publisher preview only; clause text not included. Full standard is paid (not bought)."
mk arc42-overview "arc42 template overview (12 sections)" "arc42 (Gernot Starke, Peter Hruschka)" "https://arc42.org/overview" "text/html" "" "" "CC BY-SA 4.0. No template version shown on the page."
mk nygard-2011-adr "Documenting Architecture Decisions" "Michael Nygard" "https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions" "text/html" "" "2011-11-15" ""
mk kep-template "KEP template (NNNN-kep-template/README.md)" "Kubernetes Authors" "https://github.com/kubernetes/enhancements/blob/COMMIT/keps/NNNN-kep-template/README.md" "text/markdown" "COMMIT" "" "GitHub source: replace COMMIT with the pinned commit and save as source.md."
mk rfc7322 "RFC Style Guide (RFC 7322)" "H. Flanagan; S. Ginoza" "https://www.rfc-editor.org/rfc/rfc7322" "text/html" "" "2014-09" "Informational. Revision in progress: draft-rpc-rfc7322bis (Internet-Draft); see also the RFC Editor's web style guide."
mk keepachangelog-2.0.0 "Keep a Changelog 2.0.0" "Olivier Lacan and contributors" "https://keepachangelog.com/en/2.0.0/" "text/html" "2.0.0" "2026-06-07" ""
mk standard-readme-spec "Standard Readme specification (spec.md)" "Richard Littauer and contributors" "https://github.com/RichardLitt/standard-readme/blob/COMMIT/spec.md" "text/markdown" "COMMIT" "" "GitHub source: replace COMMIT with the pinned commit and save as source.md. MIT license."
mk sre-book-example-postmortem "Example Postmortem (Site Reliability Engineering, Appendix)" "Google" "https://sre.google/sre-book/example-postmortem/" "text/html" "" "" ""
python3 scripts/build_index.py
```

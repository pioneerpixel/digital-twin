# Template: Postmortem (incident review)

Derived from: sre-book-example-postmortem (Google, Site Reliability Engineering, "Example
Postmortem"); route: canonical original (one published example, free online)
Status: CHECKED against the example's section list as read on Dec 11, 2026; not yet saved.
This is one published example, not a standard: label documents from it "follows the
structure of Google's SRE book example postmortem".
Life-cycle place: ISO/IEC/IEEE 15288:2023 "operation" and "maintenance", after an
incident.

## How this template was made

- Fields and order are the example's. Guidance is our own summary of what each holds.
- Blameless: describe contributing causes and systems, never fault a person. (Google's
  SRE book chapter "Postmortem Culture" is the source for this; not yet read or saved.)

---

# Postmortem: {short title} (incident {id})

Date: {YYYY-MM-DD}
Authors: {principal.name}
Status: {draft | complete, action items in progress | complete}

## Summary
<!-- One sentence: what happened. -->

## Impact
<!-- Effect on users, data, cost. Numbers where possible. -->

## Root Causes
<!-- The underlying conditions that made the incident possible. -->

## Trigger
<!-- The event that set it off. -->

## Resolution
<!-- What was done to mitigate and then fix it. -->

## Detection
<!-- How it was noticed, by what alert or person, and how quickly. -->

## Action Items

| Action Item | Type | Owner | Bug |
|---|---|---|---|
| {what} | {mitigate / prevent / process / other} | {who} | {tracking issue, TODO / DONE} |

## Lessons Learned
### What went well
### What went wrong
### Where we got lucky

## Timeline
<!-- Minute-by-minute, all times UTC. -->

## Supporting information
<!-- Links to dashboards, logs, commits, chat. -->

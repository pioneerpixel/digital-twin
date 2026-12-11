# ADR 0002: Model access for version 1

## Context
Version 1 works on public material only (TWIN-SRS-001, section 8). Version 1 has a
spend budget of 0 (a configuration setting).
Kilo's docs warn that Auto Free may route to providers that log prompts and outputs,
including NVIDIA's free endpoints, whose trial terms forbid personal or confidential
data. Privacy belongs to the provider in a (model, provider) route, not the model.
Kilo's own Hermes guide says Hermes works best with at least 64K tokens of context.
Nemotron 3 models are open-weight, so the same models could later run locally as a
private route.

## Decision
We will use NVIDIA Nemotron 3.5 Super VL (120B total, 12B active; text, image and
video input; up to 1M tokens of context; open weight), ✓ on a free route (Kilo Gateway or NVIDIA's own free endpoint), pinned in
configuration, for public material only. Reading PDFs and web pages directly suits the
twin's standards work. We will
not use Auto Free, because it chooses the provider per request and the route can't be
known in advance. The model must offer at least 64K tokens of context. Every call
passes identifier redaction first (TWIN-SR-SEC-13).

A private route is a later decision. The version 1 host (ADR 0003)
can't run a model this size, so a private route will need other hardware or a paid
provider with suitable terms.

## Status
Proposed (Dec 11, 2026). Model chosen. Open: which route (Kilo or NVIDIA's site), and
a later comparison against other models on the SRS's tasks, to confirm the
choice.

## Consequences
- Positive: one known route; costs nothing.
- Negative: everything sent may be logged by the provider, which is acceptable only
  because version 1 handles public material and redaction catches stray identifiers.
  Free-tier rate limits and model changes can interrupt work.
- Neutral: switching models later is a configuration change plus a version bump.

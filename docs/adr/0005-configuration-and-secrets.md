# ADR 0005: Configuration, secrets and the notification channel

## Context
Some settings must stay out of the model's context: the principal's identity, own hosts,
allowlists, spend budget, the private-name list for redaction, and the notification
recipient (TWIN-SRS-001, section 3.3; DC-02). Hermes keeps its settings in
`~/.hermes/config.yaml` and API keys in `~/.hermes/.env` (created 0600). Status
notifications must reach the principal alone (TWIN-SR-IF-10). Hermes has messaging
gateways with allowlisted users.

## Decision
We will keep configuration in three places:
- Hermes settings in `~/.hermes/config.yaml`, with a copy kept under version control
  in the repository so changes are reviewable (no secrets in it).
- Secrets (model API key, gateway tokens) in `~/.hermes/.env`, mode 0600, never in
  the repository.
- twin-guard's settings (identity, own hosts, allowlists, budget, redaction names,
  notification recipient) in `~/.hermes/plugins/twin-guard/twin.yaml`, read only by the
  plugin and never passed to the model. Identity fields stay out of version control.

Messaging channels are deferred: Hermes's own gateways already connect the principal to
the agent, with the allowlist set to the principal's accounts only. ✓ The twin adds
no channel of its own in version 1; status notifications (TWIN-SR-IF-10) come later.

## Status
Proposed (Dec 11, 2026).

## Consequences
- Positive: the model never sees identity or secrets; the configuration that shapes
  behavior is reviewable in git.
- Negative: three places to keep in step; a setup checklist is needed.
- Neutral: when notifications arrive (IF-10), the recipient is fixed in twin.yaml,
  never chosen by the model.

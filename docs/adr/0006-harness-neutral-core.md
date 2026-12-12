# ADR 0006: Keep the twin's rules in a harness-neutral core; Hermes code lives in an adapter

## Context
ADR 0001 adopts Hermes Agent as the harness and puts every twin rule in one Hermes
plugin, twin-guard. That choice stands. But the twin is meant to outlive any one
harness: what makes it the principal's twin is the knowledge repository, the system
prompt, `twin.toml` and twin-guard's rules (gate, seen addresses, sanitizer, label,
redactor, output filter, decision log), and none of those needs Hermes to work.
Hermes has known weak spots that could one day force a move: hooks fail open, some
side tasks call the provider outside middleware, and background features write memory
and skills on their own (ADR 0001; TWIN-TDD-001 2.10).

TWIN-EVAL-002 checked the code at feb5591. About 70% of twin-guard's lines are in
modules that never import Hermes. The rest is `hooks.py` and `__init__.py`, where
`hooks.Guard` is both the Hermes adapter and the rule engine: the decision logic is
written in Hermes's hook names, keyword arguments and return directives. Nothing
stops a core module from importing Hermes later.

The layout that fits is ports and adapters (hexagonal architecture), which applies
dependency inversion: the core defines what it needs, the adapter supplies it, and
the core never knows which harness is calling. Adding a harness then means adding an
adapter, without changing the core (open for extension, closed for modification).

## Decision
We will keep a harness-neutral core and a harness adapter inside twin-guard:
- The core is every module that holds a twin rule or record: today `addresses`,
  `config`, `decision_log`, `gate`, `label`, `output_filter`, `redactor`, `sanitizer`
  and `sidecar`, plus any module that takes over the rule logic now in `hooks.Guard`.
  Core modules import only the standard library and each other. They never import a
  harness package (for Hermes: `hermes_cli`, `agent`, `tools`, `hermes_plugins`).
- The core speaks in its own terms: plain function and method calls with the twin's
  names, returning plain values (a `gate.Decision`, text). Harness hook names,
  callback signatures, return directives, status words and tool result shapes are
  translated in the adapter.
- The Hermes adapter is `__init__.py` (entry point) and `hooks.py` (wiring). Only these
  may import Hermes, read Hermes configuration, know Hermes's tool result shapes, or
  wrap callbacks to make Hermes fail closed. New Hermes-specific code, such as
  start-up checks on Hermes config keys, goes there.
- Where the core needs something only the harness knows (whether approval text is shown
  in full, which harness features bypass the redactor, which tools wrap other tools'
  arguments), the core asks through a parameter or callable that the adapter provides.
- The model provider's wire format (OpenAI-style chat requests and responses) is not
  harness coupling and may stay in the core (TWIN-EVAL-002, section 4).
- A test will check that no core module imports a harness package, so the rule is
  enforced, not just written down.

How existing code is brought in line (moving the logic out of `hooks.Guard`) is a
separate decision, listed as options in TWIN-EVAL-002 section 6.

## Status
Proposed (Dec 12, 2026). Supplements ADR 0001; does not replace it.

## Consequences
- Positive: a move to another harness means writing a new adapter (entry point,
  hook mapping, tool result parsers, fail-closed wrapping) while the rules, config,
  log and filters stay unchanged. Core tests run without Hermes. Hermes upgrades touch
  only the adapter, which narrows what must be re-reviewed.
- Negative: one more layer to follow when reading the code; a call now crosses from
  hook to core. Some code that is short today (a hook that returns a directive)
  becomes two short pieces.
- Neutral: twin-guard stays one Hermes plugin directory; nothing about installing or
  pinning changes. `twin.toml` still names the harness's tools, since it describes
  this deployment.

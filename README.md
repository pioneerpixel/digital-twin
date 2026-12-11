# digital-twin

A framework for building a personal "digital twin": an agent that works the way
one specific person works, with their skill set and mindset.

It is built on Hermes Agent plus one Python plugin, **twin-guard**, which holds
the twin's safety rules (input sanitizing, the ask/act gate, and the seen-address
rule) as small, pure, tested functions.

## Public code, private knowledge

This repository is generic and holds no personal data. Everything that makes a
twin one particular person (knowledge, notes, prompts) lives in a separate,
private repository, and the framework reads it from a configured path. Never
commit personal data here.

## Approach

Docs, then design, then prototype. Standards first. Standard library first.

## Status

Early setup. Architecture docs, requirements, and ADRs come next; the twin-guard
plugin skeleton and its tests follow.

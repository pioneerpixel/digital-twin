"""The ``twin`` sidecar argument (TWIN-TDD-001, decision D1).

``add_to_request`` adds an optional ``twin`` object (stage, summary,
confidence, reason) to every tool schema in a model request.
``split`` removes it from a tool call's arguments. Both are pure: they return
new values and never change their inputs. Missing or malformed sidecars give
``None``, which the gate reads as "not sure" (FN-17).
"""

import copy

KEY = "twin"
STAGES = ("docs", "design", "prototype", "other")

SCHEMA = {
    "type": "object",
    "description": ("Your assessment of this step: task stage, a one-line summary "
                    "with no secrets or personal details, and whether you are sure "
                    "the step is right."),
    "properties": {
        "stage": {"type": "string", "enum": list(STAGES)},
        "summary": {"type": "string"},
        "confidence": {"type": "string", "enum": ["sure", "not sure"]},
        "reason": {"type": "string"},
    },
}


def _schema_of(tool):
    """The parameter schema inside one tool entry, in any of the request shapes
    Hermes sends (chat completions, responses, messages). None if not found."""
    if not isinstance(tool, dict):
        return None
    fn = tool.get("function")
    if isinstance(fn, dict) and isinstance(fn.get("parameters"), dict):
        return fn["parameters"]
    for key in ("parameters", "input_schema"):
        if isinstance(tool.get(key), dict):
            return tool[key]
    return None


def add_to_request(request):
    """Return a copy of ``request`` with the sidecar in every tool schema."""
    if not isinstance(request, dict) or not isinstance(request.get("tools"), list):
        return request
    new = copy.deepcopy(request)
    for tool in new["tools"]:
        schema = _schema_of(tool)
        if schema is None:
            continue
        props = schema.setdefault("properties", {})
        if isinstance(props, dict):
            props[KEY] = copy.deepcopy(SCHEMA)
    return new


def split(args):
    """Return (args without the sidecar, sidecar or None)."""
    if not isinstance(args, dict):
        return args, None
    clean = {k: v for k, v in args.items() if k != KEY}
    side = args.get(KEY)
    return clean, (dict(side) if isinstance(side, dict) else None)

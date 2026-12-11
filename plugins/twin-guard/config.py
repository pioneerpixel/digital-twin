"""twin-guard configuration: ``twin.toml`` (ADR 0005, TWIN-TDD-001 decision D2).

TOML 1.0.0, read with the standard library's ``tomllib`` (Python 3.11+).
Parsing is strict: an unknown key is an error, so a typo stops the plugin
instead of silently dropping a rule. Tool metadata values are kept as written;
the gate treats anything that is not exactly right as risky (FN-16).

Example::

    budget = 0

    [tools.web_extract]
    reversible = true
    cost = 0
    reaches = false
    address_args = ["urls"]
    seeds = "links"                  # links on fetched pages join the seen set

    [tools.web_search]
    reversible = true
    cost = 0
    reaches = true                   # decision S2: every search needs approval
    seeds = "search"                 # result addresses join the seen set
"""

import math
import pathlib
import tomllib
from types import MappingProxyType

TOP_KEYS = {"budget", "tools"}
TOOL_KEYS = {"reversible", "cost", "reaches", "address_args", "seeds"}
SEEDS = ("search", "links")


class ConfigError(ValueError):
    """The configuration is missing or invalid; twin-guard must not run open."""


def parse(text):
    """Parse and validate ``twin.toml`` text. Returns a read-only mapping."""
    try:
        data = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, TypeError) as exc:
        raise ConfigError(f"not valid TOML: {exc}") from None
    unknown = set(data) - TOP_KEYS
    if unknown:
        raise ConfigError(f"unknown top-level keys: {sorted(unknown)}")
    budget = data.get("budget", 0)
    if (isinstance(budget, bool) or not isinstance(budget, (int, float))
            or not math.isfinite(budget) or budget < 0):
        raise ConfigError("budget must be a number, 0 or more")
    tools = data.get("tools", {})
    if not isinstance(tools, dict):
        raise ConfigError("tools must be a table")
    checked = {}
    for name, meta in tools.items():
        if not isinstance(meta, dict):
            raise ConfigError(f"tools.{name} must be a table")
        unknown = set(meta) - TOOL_KEYS
        if unknown:
            raise ConfigError(f"tools.{name}: unknown keys {sorted(unknown)}")
        args = meta.get("address_args", [])
        if not (isinstance(args, list) and all(isinstance(a, str) and a for a in args)):
            raise ConfigError(f"tools.{name}.address_args must be a list of names")
        seeds = meta.get("seeds")
        if seeds is not None and seeds not in SEEDS:
            raise ConfigError(f"tools.{name}.seeds must be one of {list(SEEDS)}")
        checked[name] = MappingProxyType(dict(meta, address_args=tuple(args)))
    return MappingProxyType({"budget": budget, "tools": MappingProxyType(checked)})


def load(path):
    """Read and parse the file at ``path``; a missing file is a ConfigError."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror}") from None
    return parse(text)

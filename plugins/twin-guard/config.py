"""twin-guard configuration: ``twin.toml`` (ADR 0005, TWIN-TDD-001 decision D2).

TOML 1.0.0, read with the standard library's ``tomllib`` (Python 3.11+).
Parsing is strict: an unknown key is an error, so a typo stops the plugin
instead of silently dropping a rule. Tool metadata values are kept as written;
the gate treats anything that is not exactly right as risky (FN-16).

Example::

    budget = 0
    agent_id = "twin"
    db_path = "twin.db"              # relative paths are next to this file
    verdict_command = false          # true adds /verdict in Hermes (L2)

    [release]
    version = "0.1.0"
    semconv_commit = "e684020119d3d248cc9c9bebd2c822d7460354de"
    model = "provider/model-name"
    policy = "simple rule"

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

TOP_KEYS = {"budget", "tools", "agent_id", "db_path", "verdict_command", "release",
            "output_hosts", "link_hosts", "redact_names", "max_tool_calls_per_turn"}
MAX_TOOL_CALLS_DEFAULT = 50
RELEASE_KEYS = {"version", "semconv_commit", "model", "policy"}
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
    for key in ("agent_id", "db_path"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ConfigError(f"{key} must be a non-empty string")
    verdict_command = data.get("verdict_command", False)
    if not isinstance(verdict_command, bool):
        raise ConfigError("verdict_command must be true or false")
    max_calls = data.get("max_tool_calls_per_turn", MAX_TOOL_CALLS_DEFAULT)
    if isinstance(max_calls, bool) or not isinstance(max_calls, int) or max_calls < 1:
        raise ConfigError("max_tool_calls_per_turn must be a whole number, 1 or more")
    release = data.get("release")
    if not isinstance(release, dict) or set(release) != RELEASE_KEYS or not all(
            isinstance(v, str) and v for v in release.values()):
        raise ConfigError(f"[release] must set exactly {sorted(RELEASE_KEYS)} as strings")
    hosts = _host_list(data, "output_hosts")
    link_hosts = _host_list(data, "link_hosts")
    names = data.get("redact_names", [])
    if not (isinstance(names, list) and all(isinstance(n, str) and n.strip() for n in names)):
        raise ConfigError("redact_names must be a list of non-empty strings")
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
    return MappingProxyType({
        "budget": budget, "tools": MappingProxyType(checked),
        "agent_id": data["agent_id"], "db_path": data["db_path"],
        "verdict_command": verdict_command, "release": MappingProxyType(dict(release)),
        "output_hosts": hosts, "link_hosts": link_hosts,
        "redact_names": tuple(n.strip() for n in names),
        "max_tool_calls_per_turn": max_calls,
    })


def _host_list(data, key):
    """A list of bare host names, IDNA-encoded and lowercased, as a frozenset."""
    hosts = data.get(key, [])
    if not (isinstance(hosts, list) and all(isinstance(h, str) and h for h in hosts)):
        raise ConfigError(f"{key} must be a list of host names")
    try:
        hosts = frozenset(h.rstrip(".").encode("idna").decode("ascii").lower() for h in hosts)
    except UnicodeError:
        raise ConfigError(f"{key}: a host name is not valid") from None
    if any(not h or "/" in h or ":" in h or "@" in h for h in hosts):
        raise ConfigError(f"{key}: give bare host names, like docs.example")
    return hosts


def load(path):
    """Read and parse the file at ``path``; a missing file is a ConfigError."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc.strerror}") from None
    return parse(text)

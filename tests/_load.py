"""Load the twin-guard plugin package from its directory.

Hermes imports directory plugins by path (the directory name has a hyphen),
so the tests do the same, under the module name ``twin_guard``.
"""

import importlib.util
import pathlib
import sys

PLUGIN_DIR = pathlib.Path(__file__).resolve().parent.parent / "plugins" / "twin-guard"


def load():
    if "twin_guard" in sys.modules:
        return sys.modules["twin_guard"]
    spec = importlib.util.spec_from_file_location(
        "twin_guard", PLUGIN_DIR / "__init__.py",
        submodule_search_locations=[str(PLUGIN_DIR)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["twin_guard"] = module
    spec.loader.exec_module(module)
    return module


def example_toml():
    """``twin.example.toml`` with the decision log next to the config, for tests
    in a temporary directory (the example itself shows an absolute path)."""
    text = (PLUGIN_DIR / "twin.example.toml").read_text(encoding="utf-8")
    old = 'db_path = "/var/lib/twin/twin.db"'
    assert old in text, "update example_toml() to match twin.example.toml"
    return text.replace(old, 'db_path = "twin.db"')

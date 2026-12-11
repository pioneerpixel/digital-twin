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

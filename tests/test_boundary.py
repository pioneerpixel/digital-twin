"""ADR 0006: the core never imports a harness (TWIN-TDD-002 2.2).

Every module in plugins/twin-guard/ is core except the Hermes adapter
(``__init__.py`` and ``hooks.py``), so a new file is held to the rule by default.
Core modules may import only the standard library and each other. The check
reads the source with ``ast``; nothing is imported or run.
"""

import ast
import sys
import unittest

from tests._load import PLUGIN_DIR

ADAPTER = frozenset({"__init__.py", "hooks.py"})
ADAPTER_MODULES = frozenset({"hooks"})
HARNESS = frozenset({"hermes_cli", "agent", "tools", "hermes_plugins", "hermes_agent"})
DYNAMIC = frozenset({"importlib", "__import__"})


def core_files():
    return sorted(p for p in PLUGIN_DIR.glob("*.py") if p.name not in ADAPTER)


def problems(source, filename="<core>"):
    """Rule breaks in one module's source, as readable strings."""
    found = []
    for node in ast.walk(ast.parse(source, filename)):
        if isinstance(node, ast.Import):
            names = [(a.name, 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                names = [(node.module or "", node.level)]
                if not node.module:
                    names = [(a.name, node.level) for a in node.names]
            else:
                names = [(node.module or "", 0)]
        elif isinstance(node, ast.Name) and node.id in DYNAMIC:
            found.append(f"line {node.lineno}: dynamic import ({node.id})")
            continue
        else:
            continue
        for name, level in names:
            top = name.split(".")[0]
            if level:
                if level > 1 or top in ADAPTER_MODULES:
                    found.append(f"line {node.lineno}: imports the adapter or a parent ({name})")
            elif top in HARNESS:
                found.append(f"line {node.lineno}: imports harness package {name}")
            elif top in DYNAMIC:
                found.append(f"line {node.lineno}: dynamic import ({name})")
            elif top not in sys.stdlib_module_names:
                found.append(f"line {node.lineno}: imports non-standard package {name}")
    return found


class TestADR0006Boundary(unittest.TestCase):
    def test_ADR_0006_core_imports_no_harness(self):
        files = core_files()
        self.assertIn("engine.py", [p.name for p in files])
        for path in files:
            with self.subTest(module=path.name):
                self.assertEqual(problems(path.read_text(), str(path)), [])

    def test_ADR_0006_check_catches_breaks(self):
        """The check itself: each of these must be reported."""
        for src in ("from agent.redact import redact_sensitive_text",
                    "import hermes_cli.config",
                    "def f():\n    from tools import write_approval",
                    "from . import hooks",
                    "from .hooks import Guard",
                    "from .. import something",
                    "import yaml",
                    "import importlib",
                    "x = __import__('agent')"):
            with self.subTest(src=src):
                self.assertTrue(problems(src))

    def test_ADR_0006_check_allows_core_imports(self):
        for src in ("import json", "from urllib.parse import urlsplit",
                    "from . import sanitizer, gate", "from .engine import Check"):
            with self.subTest(src=src):
                self.assertEqual(problems(src), [])

    def test_ADR_0006_adapter_is_only_init_and_hooks(self):
        names = {p.name for p in PLUGIN_DIR.glob("*.py")}
        self.assertTrue(ADAPTER <= names)


if __name__ == "__main__":
    unittest.main()

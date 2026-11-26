"""The pipeline runs on the oldest Python pyproject allows (3.11): no 3.12-only syntax such as nested same-quote
f-strings (PEP 701)."""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY311 = shutil.which("python3.11")


@unittest.skipUnless(PY311, "python3.11 not installed")
class PythonFloorTest(unittest.TestCase):
    def test_every_module_compiles_on_311(self):
        files = [str(p) for d in ("pipeline", "tests") for p in sorted((ROOT / d).rglob("*.py"))]
        code = "import sys, ast\nbad = []\nfor f in sys.argv[1:]:\n    try: ast.parse(open(f, encoding='utf-8').read(), f)\n    except SyntaxError as e: bad.append(f'{f}:{e.lineno}')\nprint('\\n'.join(bad))"
        r = subprocess.run([PY311, "-c", code, *files], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

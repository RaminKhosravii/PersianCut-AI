import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SyntaxValidationTests(unittest.TestCase):
    def test_all_python_files_parse(self):
        files = list(ROOT.rglob("*.py"))
        self.assertTrue(files, "No Python files found")
        for path in files:
            with self.subTest(path=str(path)):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

if __name__ == "__main__":
    unittest.main()

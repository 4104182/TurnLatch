"""Permanent repo-wide AST security guards (C1)."""
import ast
import json
from pathlib import Path
import unittest

import models

REPO_ROOT = Path(__file__).resolve().parent


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts = [node.attr]
        cur = node.value
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _has_kw(node: ast.Call, kw: str) -> bool:
    return any(k.arg == kw for k in node.keywords)


def _active_non_test_py_files():
    return sorted(
        p for p in REPO_ROOT.rglob("*.py")
        if ".git" not in p.parts
        and "tests" not in p.parts
        and not p.name.startswith("test_")
        and p.name != "conftest.py"
    )


class TestC1AstSecurityGuards(unittest.TestCase):
    def test_no_http_calls_without_timeout_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                short = name.split(".")[-1]
                if short == "urlopen" or (
                    name.startswith("requests.")
                    and name not in (
                        "requests.Session",
                        "requests.adapters",
                        "requests.utils",
                        "requests.exceptions",
                    )
                ):
                    if not _has_kw(node, "timeout"):
                        violations.append(f"{rel}:{node.lineno}: {name} missing timeout=")
        self.assertEqual(violations, [], "HTTP timeout violations:\n" + "\n".join(violations))

    def test_no_subprocess_without_timeout_or_dangerous_calls_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                if name in ("subprocess.run", "subprocess.check_output", "subprocess.check_call"):
                    if not _has_kw(node, "timeout"):
                        violations.append(f"{rel}:{node.lineno}: {name} missing timeout=")
                if name in ("eval", "exec", "pickle.load", "pickle.loads", "os.system"):
                    violations.append(f"{rel}:{node.lineno}: forbidden {name}")
                if name == "yaml.load":
                    safe = any(
                        kw.arg == "Loader" and _call_name(kw.value).endswith(("SafeLoader", "CSafeLoader"))
                        for kw in node.keywords
                    )
                    if not safe:
                        violations.append(f"{rel}:{node.lineno}: unsafe yaml.load without SafeLoader")
                if any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                ):
                    violations.append(f"{rel}:{node.lineno}: {name} uses shell=True")
        self.assertEqual(violations, [], "Dangerous/subprocess violations:\n" + "\n".join(violations))

    def test_all_active_files_require_json_parse_constant_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                if name in ("json.loads", "json.load") and not _has_kw(node, "parse_constant"):
                    violations.append(f"{rel}:{node.lineno}: {name} missing parse_constant=")
        self.assertEqual(violations, [], "JSON parse_constant violations:\n" + "\n".join(violations))

    def test_reject_json_constant_helper(self):
        with self.assertRaises(ValueError):
            json.loads('{"x": NaN}', parse_constant=models._reject_json_constant)
        with self.assertRaises(ValueError):
            json.loads('{"x": Infinity}', parse_constant=models._reject_json_constant)


if __name__ == "__main__":
    unittest.main()

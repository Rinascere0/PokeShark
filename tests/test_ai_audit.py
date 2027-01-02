"""The behaviour audit's own account: the tool runs, its rows carry the truth beside the beliefs, and its compare
reads two files.  The games are few (two, the medium difficulty): what is checked is how the audit counts, never how
the computer plays -- nothing here says what it should choose (as ``tests/test_ai_arena.py`` says of the league)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def audit():
    """``tools/ai_audit.py``, which runs against any tree and is therefore not a package of its own."""
    spec = importlib.util.spec_from_file_location("ai_audit_tool", ROOT / "tools" / "ai_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AuditTests(unittest.TestCase):
    def test_the_audit_counts_and_the_compare_reads_it(self) -> None:
        tool = audit()
        first = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        first.close()
        second = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        second.close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["audit", "--tree", str(ROOT), "--games", "2", "--difficulty", "medium",
                                        "--pool", "all", "--out", first.name]), 0)
        record = json.loads(Path(first.name).read_text(encoding="utf-8"))
        self.assertEqual(record["summary"]["games"], 2)
        self.assertEqual(record["summary"]["done"], 2)
        self.assertGreater(record["summary"]["blows"], 0)
        self.assertGreater(record["summary"]["named_acts"], 0)
        self.assertTrue(0.0 <= record["summary"]["belief_accuracy"] <= 1.0)
        for game in record["games"]:
            self.assertEqual(len(game["true_roles"]), 5)
            for act in game["acts"]:
                self.assertTrue(0.0 <= act["p_true"] <= 1.0)
                self.assertTrue(0.0 <= act["p_own_side"] <= 1.0)
                self.assertIn(act["true_side"], ("lord", "rebel", "turncoat"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["audit", "--tree", str(ROOT), "--games", "2", "--difficulty", "medium",
                                        "--pool", "all", "--out", second.name]), 0)
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["compare", first.name, second.name]), 0)
        self.assertIn("blows", out.getvalue())
        Path(first.name).unlink()
        Path(second.name).unlink()

    def test_the_simple_difficulty_reads_the_simple_beliefs(self) -> None:
        tool = audit()
        tree = tool.Tree(str(ROOT), "pokeshark.engine", "pokeshark.data")
        self.assertIs(tree.beliefs_of["simple"], tree.simple_beliefs)
        self.assertIs(tree.beliefs_of["hard"], tree.infer)


if __name__ == "__main__":
    unittest.main()

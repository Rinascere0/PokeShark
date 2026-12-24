"""The rules read cards, heroes and skills by identifier.

A Chinese word in the engine is something it prints, never something it compares, looks something up by
or cuts a string at: that is what lets a theme change every word without a rule noticing.  The words
themselves are in ``data/``, which is not scanned.  An equipment rule has to name a card that is one.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from pokeshark.data.cards import CARD_KINDS, CARD_KIND_BY_ID, CardCategory
from pokeshark.data.heroes import SKILLS

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "pokeshark" / "engine"
CUTS = {"startswith", "endswith", "removeprefix", "removesuffix", "split", "rsplit", "partition", "rpartition",
        "index", "find", "count", "strip", "lstrip", "rstrip"}
EQUIPMENT_RULES = {"_has_equipment", "_equipment_id", "_equipment_slot"}


def chinese(node: ast.AST) -> list[tuple[int, str]]:
    """Every Chinese string constant under ``node``, also inside a set, a tuple or an f-string."""
    return [(part.lineno, part.value) for part in ast.walk(node)
            if isinstance(part, ast.Constant) and isinstance(part.value, str)
            and any("一" <= char <= "鿿" for char in part.value)]


def keyed_by_a_word(tree: ast.AST) -> list[tuple[int, str, str]]:
    """Where a Chinese word is compared, made a key of a table, or cuts a string: (line, how, word)."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            found += [(lineno, "compared with", text) for lineno, text in chinese(node)]
        elif isinstance(node, ast.Dict):
            for key in node.keys:
                found += [(lineno, "made a key of a table", text) for lineno, text in chinese(key)]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in CUTS:
            for argument in (*node.args, *(keyword.value for keyword in node.keywords)):
                found += [(lineno, "cut a string at", text) for lineno, text in chinese(argument)]
    return sorted(set(found))


class RuleKeysTests(unittest.TestCase):
    def modules(self) -> dict[str, ast.AST]:
        """Every module of the engine, the skills' framework and the heroes' skills included, by its path from
        the engine's directory."""
        paths = (*ENGINE.glob("*.py"), *ENGINE.glob("skills/*.py"), *ENGINE.glob("skills/heroes/*.py"))
        return {path.relative_to(ENGINE).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in sorted(paths)}

    def test_no_chinese_word_is_a_key_in_the_engine(self) -> None:
        trees = self.modules()
        self.assertIn("skills/rules.py", trees)                 # the skills are scanned, not only the turn engine
        self.assertGreaterEqual(len([name for name in trees if name.startswith("skills/heroes/")]), 50)
        for name, tree in trees.items():
            with self.subTest(module=name):
                self.assertEqual(keyed_by_a_word(tree), [])

    def test_the_scan_sees_a_rule_keyed_by_a_word_and_not_a_sentence(self) -> None:
        def scan(line: str) -> list[tuple[int, str, str]]:
            return keyed_by_a_word(ast.parse(line.strip()))

        for line in ("if kind == '杀': pass", "if kind in {'杀', '闪'}: pass", "{'桃': 1}[name]",
                     "label.endswith('判定')", "if f'{hero}杀' == text: pass", "'桃' in label",
                     "if damage in ('杀', '决斗'): pass"):
            with self.subTest(line=line):
                self.assertTrue(scan(line))
        for line in ("log(f'使用【{name}】')", "label.replace('弃置', '取得')", "'打出【' + name + '】'",
                     "ChoiceOption('pass', '放弃响应', 'pass')", "name = '杀'"):
            with self.subTest(line=line):
                self.assertEqual(scan(line), [])

    def test_an_equipment_rule_names_a_card_that_is_equipment(self) -> None:
        checked = 0
        for name, tree in self.modules().items():
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in EQUIPMENT_RULES and len(node.args) > 1
                        and isinstance(node.args[1], ast.Constant)):
                    checked += 1
                    with self.subTest(module=name, line=node.lineno, kind=node.args[1].value):
                        self.assertIs(CARD_KIND_BY_ID[node.args[1].value].category, CardCategory.EQUIPMENT)
        self.assertGreater(checked, 5)

    def test_the_words_are_in_the_data_where_the_scan_leaves_them(self) -> None:
        self.assertEqual(len(CARD_KINDS), 61)          # the 32 of the rules as taken over, the 军争 deck's 11 (2026-12-23) and
        # the 18 of the pack 万象天境 (16 environments and the two tricks that clear them; tests/test_environment_data.py)
        self.assertEqual(CARD_KIND_BY_ID["sha"].name, "杀")
        self.assertEqual(len(SKILLS), 219)          # the 40 of the twenty-five standard heroes, the 177 of the wild
        # kingdom, and the 2 the landlord's mode grants (斗地主's 飞扬 and 跋扈, under the landlord namespace)


if __name__ == "__main__":
    unittest.main()

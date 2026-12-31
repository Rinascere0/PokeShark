"""What every skill of the wild kingdom has to be.  A skill is written as a class in ``pokeshark/engine/skills/heroes/``
and registered by its id; these tests say of the whole of them: each one the data names is written and no other is,
each is named as the framework says (a trigger after a timing, a query after a query), each asks only in its own
name, each leaves on the table only what the data knows (a pile, a state), the engine reaches every timing it
declares and asks every query but the two it has not wired yet, and each hero's skills have their tests.

``docs/SKILLS.md`` says how a skill is written; a change that breaks one of these is a change of that framework.
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

from pokeshark.data.heroes import HEROES, SKILL_BY_NAME, STANDARD_HEROES
from pokeshark.data.marks import PILES, STATES
from pokeshark.engine.skills import QUERIES, SKILLS, TIMINGS, Skill, active, handlers_of

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "pokeshark" / "engine"
SKILLS_DIR = ENGINE / "skills"
HEROES_DIR = SKILLS_DIR / "heroes"
TESTS = ROOT / "tests"

WILD_HEROES = tuple(hero for hero in HEROES if hero not in STANDARD_HEROES)
STANDARD_SKILL_IDS = frozenset(skill_id.rsplit(".", 1)[-1] for hero in STANDARD_HEROES for skill_id in hero.skill_ids)
# a skill no hero carries is one a mode grants in play (斗地主's landlord holds 飞扬 and 跋扈, under the ``landlord``
# namespace): written in the data like any skill for its name and text, carried by the engine like the standard
# heroes' are, and in no hero module of the wild kingdom
MODE_SKILL_IDS = frozenset(definition.skill_id.rsplit(".", 1)[-1] for definition in SKILL_BY_NAME.values()
                           if definition.hero_id not in {hero.hero_id for hero in HEROES})
WILD_SKILL_IDS = frozenset(SKILL_BY_NAME) - STANDARD_SKILL_IDS - MODE_SKILL_IDS
ASKING = {"ask", "ask_cards", "ask_seats", "ask_one", "ask_yes"}
PILING = {"to_pile", "pile", "with_pile", "put", "pile_zone"}
NOT_WIRED = frozenset({"response_count"})
"""Queries the framework declares and no rule asks yet (``docs/PENDING_ISSUES.md``): can_use_card
is asked where the actions of a hand card are listed (掌声 answers it), since 皮可西's rewrite."""

# -- the ledger of the text's limits (2026-12-28) ----------------------------------------------------------------
#
# Where a skill's text says 限一次/限两次 and its class neither declares ``limit`` nor calls ``count_use``, the limit is kept
# somewhere a reading of the class does not reach.  Each entry says where.  A skill enters only after its code was read and
# the limit was found working; the test below fails on an entry the class has outgrown, so the table cannot grow stale.

A_LIMIT = re.compile(r"限(一次|两次)")
"""The words of a count in a skill's text -- and all this gate reads.  Every one of the eight skills that lost their limit
(#75, #76, #80) had it in these words.

What it does NOT read, on purpose: 首次 (降雨's first trick of a rainy turn, 影盾's first blow of a round -- eight skills
promise a first event of a scope, and whether a first is kept is a question of each skill's flag, not of a count);
每名角色限一张 (撕裂's one marked card a seat, a cap and not a use); 只可同时存在一次 (颊囊).  A wider pattern was
tried and named skills whose code was right (牵绊's 首次杀死 is its awakening), so the gate is kept to the words the
losses came in and says here where it stops: a skill that promises a limit in other words is not held by it."""

LIMIT_KEPT_ELSEWHERE = {
    "gupi": "serperior.py: `_under_cap` / `_count` of the module keep a flag a turn for each of the two effects (各效果每回合限两次)",
    "tieci": "ferrothorn.py: its own flag `tieji_seen` names the sources that were answered this turn (每回合每名来源限一次)",
    "qianban": "greninja.py: the limit is the sub-skill it grants -- once 牵绊's awakening takes its first item "
               "(the flag `qianban_two`), 变幻 asks `times_used(..., f\"bianhuan:{category}\", \"turn\")` in its ``ready`` "
               "and counts that key where it fires",
}


def constant_of(node: ast.ClassDef, name: str) -> str | None:
    """The string a class assigns to ``name`` at its top level."""
    for item in node.body:
        if isinstance(item, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in item.targets) \
                and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str):
            return item.value.value
    return None


def calls(node: ast.AST, name: str) -> bool:
    """Whether anything under ``node`` calls ``.name`` (``g.count_use(...)``: the engine's bookkeeping)."""
    return any(isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.func.attr == name
               for item in ast.walk(node))


def asks_own_count(node: ast.AST) -> bool:
    """Whether anything under ``node`` asks ``times_used(..., self.id, ...)`` -- the count of the skill it is written in."""
    for item in ast.walk(node):
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.func.attr == "times_used":
            for argument in item.args:
                if isinstance(argument, ast.Attribute) and isinstance(argument.value, ast.Name) \
                        and argument.value.id == "self" and argument.attr == "id":
                    return True
    return False


def module_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def hero_modules() -> dict[str, Path]:
    return {path.stem: path for path in sorted(HEROES_DIR.glob("*.py")) if path.stem != "__init__"}


def engine_trees() -> dict[str, ast.AST]:
    paths = (*ENGINE.glob("*.py"), *SKILLS_DIR.glob("*.py"), *HEROES_DIR.glob("*.py"))
    return {path.relative_to(ROOT).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in sorted(paths)}


def literals_called_with(tree: ast.AST, names: set[str], position: int | None) -> set[str]:
    """The string constants a call of one of ``names`` has at ``position`` (or at any position where it is None)."""
    found = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in names):
            continue
        arguments = node.args if position is None else node.args[position:position + 1]
        found |= {argument.value for argument in arguments if isinstance(argument, ast.Constant) and isinstance(argument.value, str)}
    return found


class RegistryTests(unittest.TestCase):
    def test_every_skill_the_data_names_is_written_once_and_no_other_is(self) -> None:
        self.assertEqual(len(WILD_HEROES), 85)
        self.assertEqual(len(WILD_SKILL_IDS), 177)
        self.assertEqual(frozenset(SKILLS), WILD_SKILL_IDS)
        self.assertFalse(frozenset(SKILLS) & STANDARD_SKILL_IDS)       # the standard heroes' are the engine's own
        self.assertFalse(frozenset(SKILLS) & MODE_SKILL_IDS)           # so are the modes' (斗地主's 飞扬/跋扈)

    def test_the_rules_say_of_each_what_the_data_says(self) -> None:
        for skill_id, skill in SKILLS.items():
            with self.subTest(skill=skill_id):
                definition = SKILL_BY_NAME[skill_id]
                self.assertEqual(skill.id, skill_id)
                self.assertEqual(skill.name, definition.name)
                self.assertEqual(skill.text, definition.description)
                self.assertEqual(skill.kind, definition.kind)

    def test_each_hero_module_carries_its_heros_skills_and_nothing_else(self) -> None:
        modules = hero_modules()
        self.assertEqual(frozenset(modules), frozenset(hero.hero_id for hero in WILD_HEROES))
        carried: set[str] = set()
        for hero_id, path in modules.items():
            tree = ast.parse(module_text(path))
            ids = {node.value.value for node in ast.walk(tree)
                   if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "id" for target in node.targets)
                   and isinstance(node.value, ast.Constant)}
            with self.subTest(hero=hero_id):
                self.assertTrue(ids, f"{path.name} names no skill")
                self.assertLessEqual(ids, WILD_SKILL_IDS)
                hero = next(item for item in WILD_HEROES if item.hero_id == hero_id)
                self.assertLessEqual({skill_id.rsplit(".", 1)[-1] for skill_id in hero.skill_ids}, ids)
            carried |= ids
        self.assertEqual(carried, WILD_SKILL_IDS)

    def test_a_skill_acts_only_at_a_timing_or_is_asked_only_a_query(self) -> None:
        for skill_id, skill in SKILLS.items():
            for how, what in handlers_of(skill):
                with self.subTest(skill=skill_id, how=how, what=what):
                    self.assertIn(what, TIMINGS if how == "on" else QUERIES)
        with self.assertRaises(TypeError):          # the framework refuses a handler named after nothing
            type("NamedAfterNothing", (Skill,), {"on_nobody_came": lambda self, g, ev: None})

    def test_no_timing_or_query_is_a_prefix_of_a_skill_or_another_one(self) -> None:
        names = [*TIMINGS, *QUERIES, *SKILLS]
        for first in names:
            for second in names:
                if first != second:
                    self.assertFalse(second.startswith(first + "_"), (first, second))

    def test_a_button_is_a_common_or_a_limited_skill_and_the_others_have_none(self) -> None:
        for skill_id, skill in SKILLS.items():
            with self.subTest(skill=skill_id):
                written = type(skill).use is not Skill.use
                self.assertEqual(written, active(skill))
                if skill.kind in ("locked", "awaken", "mission"):
                    self.assertFalse(written)
                    self.assertEqual(skill.limit, "")
                else:
                    self.assertIn(skill.limit, ("", "game", "round", "phase", "turn", "stage", "play"))
                if skill.kind == "limited":
                    self.assertEqual(skill.limit, "", "a limited skill is once in a game")

    def test_the_engine_reaches_every_timing_and_asks_every_query_it_declares(self) -> None:
        trees = engine_trees()
        text = "\n".join(module_text(ROOT / name) for name in trees)
        reached = literals_called_with(ast.parse(text), {"fire"}, 0)
        if '("on", "game_started")' in module_text(SKILLS_DIR / "rules.py"):
            reached.add("game_started")          # not fired: the engine asks the skills of it as it is made (``open_game``)
        asked = literals_called_with(ast.parse(text), {"modify", "modify_told", "so_is", "hooked", "applies"}, None)
        self.assertLessEqual(reached, set(TIMINGS))            # a timing nobody declared is a typo
        self.assertLessEqual(asked, set(QUERIES) | set(TIMINGS))
        self.assertEqual(set(TIMINGS) - reached, set(), "a timing no rule reaches")
        self.assertEqual(set(QUERIES) - asked, NOT_WIRED)

    def test_a_skill_asks_only_in_its_own_name(self) -> None:
        for hero_id, path in hero_modules().items():
            tree = ast.parse(module_text(path))
            ids = {node.value.value for node in ast.walk(tree)
                   if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "id" for target in node.targets)
                   and isinstance(node.value, ast.Constant)}
            kinds = literals_called_with(tree, ASKING, 1)
            with self.subTest(hero=hero_id):
                self.assertLessEqual(kinds, ids | {kind for kind in kinds if kind.startswith("ask:")}, "a prompt named after nothing of this hero")
                self.assertTrue(all(kind[4:].split(":")[0] in ids for kind in kinds if kind.startswith("ask:")),
                                "a prompt put to another player is named ask:<skill>[:step] of this hero's skill")

    def test_what_a_skill_leaves_on_the_table_is_what_the_data_knows(self) -> None:
        used_states: set[str] = set()
        used_piles: set[str] = set()
        for hero_id, path in hero_modules().items():
            tree = ast.parse(module_text(path))
            constants = {target.id: node.value.value for node in tree.body if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                         for target in node.targets if isinstance(target, ast.Name)}
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                    continue
                if node.func.attr in {"set_state", "in_state"} and len(node.args) > 1:
                    argument = node.args[1]
                    state = argument.value if isinstance(argument, ast.Constant) else constants.get(getattr(argument, "id", None))
                    with self.subTest(hero=hero_id, line=node.lineno):
                        self.assertIn(state, STATES)
                    used_states.add(state)
                if node.func.attr in PILING:
                    for argument in node.args:
                        pile = argument.value if isinstance(argument, ast.Constant) else constants.get(getattr(argument, "id", None))
                        if pile is not None and isinstance(pile, str) and pile.isidentifier() and pile not in {"skill", "self", "g"}:
                            with self.subTest(hero=hero_id, line=node.lineno, pile=pile):
                                self.assertIn(pile, PILES)
                            used_piles.add(pile)
        # "chained" is no skill's: the 铁索连环 sets it in the turn engine (the 军争 rules, 2026-12-23)
        self.assertEqual(used_states, set(STATES) - {"chained"}, "a state no skill brings about")
        self.assertEqual(used_piles, set(PILES), "a pile no skill fills")

    def test_a_skill_keeps_no_state_of_its_own(self) -> None:
        for skill_id, skill in SKILLS.items():
            with self.subTest(skill=skill_id):
                self.assertLessEqual(set(vars(skill)), {"name", "text", "label"})

    def test_the_computer_is_told_what_a_skill_is_like_in_its_own_words(self) -> None:
        tree = ast.parse(module_text(ENGINE / "ai.py"))

        def flattened(side):
            return list(side.elts) if isinstance(side, (ast.Tuple, ast.Set, ast.List)) else [side]

        words = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Compare):
                continue
            sides = (*[node.left], *node.comparators)
            if not any(isinstance(side, ast.Name) and side.id == "feature" for side in sides):
                continue
            for side in sides:
                for part in flattened(side):
                    if isinstance(part, ast.Constant) and isinstance(part.value, str):
                        words.add(part.value)
        self.assertIn("kill", words)
        for skill_id, skill in SKILLS.items():
            with self.subTest(skill=skill_id):
                self.assertIn(skill.ai_feature, words | {""})

    def test_every_hero_has_the_tests_of_its_skills(self) -> None:
        written = {path.stem.removeprefix("test_skill_") for path in TESTS.glob("test_skill_*.py")}
        self.assertEqual(written, frozenset(hero.hero_id for hero in WILD_HEROES))

    # -- the ledger of the text's limits (2026-12-28) ----------------------------------------------------------
    #
    # The user played a game where 盖欧卡's 根源 fired any number of times in one turn (#80): its text said 出牌阶段限一次, the
    # skill declared no ``limit`` and counted nothing, and nothing was red -- the word of the text had evaporated in the
    # writing.  Eight skills had gone that way in three rounds, each found by a player.  A limit is the one thing the text
    # promises that the engine cannot see is missing, so the ledger below holds every skill to its own text: where the text
    # says 限一次/限两次, the code keeps it -- and how the code keeps it is named, never guessed.

    def skill_classes(self) -> dict[str, tuple[str, ast.ClassDef]]:
        """Every skill class of the wild kingdom by its id, with the file it is written in."""
        found: dict[str, tuple[str, ast.ClassDef]] = {}
        for path in sorted(HEROES_DIR.glob("*.py")):
            for node in ast.walk(ast.parse(module_text(path))):
                if isinstance(node, ast.ClassDef):
                    skill_id = constant_of(node, "id")
                    if skill_id in WILD_SKILL_IDS:
                        found[skill_id] = (path.name, node)
        return found

    def test_where_the_text_says_a_limit_the_code_keeps_one(self) -> None:
        """78 skills say 限一次/限两次 in their text.  Each leaves one of three traces in its code -- it declares ``limit``
        (the engine counts it in ``run_skill`` and keeps the button off in ``may_use``), or its class calls ``count_use``
        (the pairs of the timing skills: ``count_use`` where it fires, ``times_used`` where it is asked), or it is an awaken
        skill (the framework's ``awaken`` counts once a game and ``spent`` asks).  Three keep it in a way a reading of the
        class cannot see; each is entered in ``LIMIT_KEPT_ELSEWHERE`` with where it is kept, and the test fails on a name
        that no longer needs the entry.  The eight of #80, #75 and #76 left none of the three."""
        classes = self.skill_classes()
        self.assertEqual(frozenset(classes), WILD_SKILL_IDS, "every skill of the wild kingdom is a class of a hero module")
        missing, stale = [], []
        for skill_id, skill in SKILLS.items():
            if skill_id not in WILD_SKILL_IDS or not A_LIMIT.search(skill.text):
                continue
            _, node = classes[skill_id]
            kept = (bool(skill.limit) or calls(node, "count_use") or skill.kind == "awaken"
                    or skill_id in LIMIT_KEPT_ELSEWHERE)
            if not kept:
                missing.append(skill_id)
            elif skill_id in LIMIT_KEPT_ELSEWHERE and (bool(skill.limit) or calls(node, "count_use")):
                stale.append(skill_id)
        self.assertEqual(missing, [], "the text says a limit and the code keeps none: declare `limit`, or count it "
                                      "(`count_use` where it fires, `times_used` where it is asked)")
        self.assertEqual(stale, [], "kept in the class now: take the entry out of LIMIT_KEPT_ELSEWHERE")

    def test_ready_asks_no_count_of_its_own_that_nobody_keeps(self) -> None:
        """``ready`` is asked what is on the table (a card to pay, a seat to choose) and never how often the skill was used:
        that is the engine's (``may_use``), read where ``limit`` says.  Until #80 four button skills asked
        ``times_used(self.id, "turn")`` of a count nothing wrote -- a check of a number that was always zero, so the button
        stood for ever.  A class that declares ``limit`` may ask it (the engine keeps that count); one that counts under a
        key of its own is asked by that key.  The eight of #80: four had this check, four had nothing at all."""
        for skill_id, (name, node) in self.skill_classes().items():
            ready = next((item for item in node.body if isinstance(item, ast.FunctionDef) and item.name == "ready"), None)
            if ready is None or not asks_own_count(ready):        # a timing skill has no button and no ``ready``
                continue
            with self.subTest(skill=f"{name}:{skill_id}"):
                self.assertTrue(bool(SKILLS[skill_id].limit),
                                f"ready asks times_used of {skill_id} and the class declares no limit: nothing keeps "
                                "that count.  Declare `limit = ...` and drop the check, or count it yourself under a key")


if __name__ == "__main__":
    unittest.main()

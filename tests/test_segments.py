"""A 段: what a person chooses between two effects of a skill, asked in ONE question -- the choices in the order the
skill's text puts them, ONE 确定, and 取消 for the whole (the user's rule of 2026-12-21, the 分水岭;
``engine/segments.py``).

Here is the mechanism as it works for any skill: how a 段 is laid out and read, that a computer is asked each
choice as it always was, that the person's button opens a skill and nothing is done of it before 确定, that a skill
got out of by 取消 before anything is done is not used, and what the table takes.  The skills written with a 段 are
英勇, 佯攻, 杂耍 and 升拳 (2026-12-21); what they do is tested in their heroes' modules, where every seat is asked as a
computer is.  What the pages read of a 段 is in ``tests/test_shark_presenter.py`` and ``tests/test_shark_client_js.py``.
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path
from unittest import mock

import pokeshark.engine.skills.rules as rules
from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.segments import BRANCH_MOST, NotAnAnswer, Slot, lay, segment_split
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.state import ControlType, snapshot_game_state
from pokeshark.table import PLAY, PROMPT, Computed, Refused, Table, TableSetup, fingerprint

from tests.skill_case import FIRST, PASS, Router, SkillCase, asked, clear_hand, equip, give

FIVE = ("terrakion", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""代拉基翁 with 关羽 and 赵云 next to it, 张飞 and 吕布 across: every other seat is at distance 1 (近战)."""
OPENING = ("shengquan", "yanggong", "yingyong", "zashua")
"""The skills whose button opens them, sorted: a card first, then the seat(s), as their text says."""
HEROES = Path(__file__).resolve().parent.parent / "pokeshark" / "engine" / "skills" / "heroes"


def seated(engine):
    """The scene's other seats are the computer's and P1 is the person's, with 段 asked of it."""
    for player in engine.state.players:
        player.control = ControlType.HUMAN if player.player_id == "P1" else ControlType.AI
    engine.segments = True
    return engine


def pressed(engine, skill_id: str):
    """The person's button of the skill is pressed (its action alone, as a page sends it); what is asked then."""
    action = next(item for item in engine.available_actions("P1") if item.action_id == f"skill:{skill_id}")
    engine.submit_action(action.intent)
    return engine.pending_request


def standing(engine) -> tuple:
    """What a skill changes when it is used: the public actions, what the person used, the lines said, everybody's vigour."""
    return (len(engine.public_action_history), sorted(engine._player("P1").flags.get("uses", {})), len(engine.logs),
            tuple(player.hp for player in engine.state.players))


def my_play(setup: TableSetup, needs: tuple[str, ...] = (), wearing: tuple[str, ...] = ()) -> Table:
    """A table of a game from ``setup`` played by the computer up to the person's first play phase, where the person
    is given ``needs`` to hold and ``wearing`` to have equipped; it waits there."""
    table = Table(setup)
    transition = table.start()
    for _ in range(2000):
        request = transition.request
        if request.kind == PLAY and request.seat == "P1":
            break
        transition = table.step(request.id, {"type": "presented"} if request.kind == "present" else table.computer_answer(request))
    clear_hand(table._engine)
    for kind in needs:
        give(table._engine, "P1", kind)
    for kind in wearing:
        equip(table._engine, "P1", kind)
    table._settle()
    return table


def json_like(value):
    """What the table made of the engine's tuples, as a JSON file carries it."""
    return json.loads(json.dumps(value))


def terrakion(case) -> tuple:
    """A scene of FIVE where P1 holds two 杀 and a 桃: the engine and the cards."""
    engine = seated(case.scene(FIVE))
    clear_hand(engine, "P1")
    return engine, give(engine, "P1", "sha", "sha", "tao")


def the_same(table: Table) -> tuple:
    return (snapshot_game_state(table._engine.state), len(table._engine.logs), len(table._engine.public_action_history),
            table.pending.id)


class LaidTests(SkillCase):
    """How a 段 is laid out and an answer of it is read: on what the rules offer in one scene."""

    def setUp(self) -> None:
        self.engine = seated(self.scene(FIVE))
        clear_hand(self.engine, "P1")
        self.kills = give(self.engine, "P1", "sha", "sha", "tao")
        yingyong = SKILLS["yingyong"]
        self.first = Slot.cards("yingyong:card", yingyong.name, "将一张【杀】当【决斗】使用。", self.kills[:2], category="use", pick="least")

    def seats(self, reach) -> Slot:
        return Slot.seats("yingyong:seat", "英勇", "选择此【决斗】的目标。", lambda before, named: reach(before[0][0]), holds=True)

    def test_the_places_are_told_in_their_order_and_what_comes_after_each_way_of_the_ones_before(self) -> None:
        laid = lay(self.engine, "P1", (self.first, self.seats(lambda card: SKILLS["yingyong"].targets(self.engine, "P1"))))
        self.assertEqual([(place["kind"], place["title"], place["least"], place["most"]) for place in laid.told],
                         [("yingyong:card", "英勇", 1, 1), ("yingyong:seat", "英勇", 1, 1)])
        self.assertEqual(laid.told[0]["after"], {"*": [f"use:{card}" for card in self.kills[:2]]})
        # the seats are the same whatever 杀 is chosen: said once, for any way the place before was filled
        self.assertEqual(laid.told[1]["after"], {"*": ["target:AI1", "target:AI2", "target:AI4", "target:AI3"]})
        self.assertEqual([option.choice_id for option in laid.options],
                         ["pass", *[f"use:{card}" for card in self.kills[:2]], "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        self.assertEqual(laid.stands, [{f"use:{card}": card for card in self.kills[:2]},
                                       {f"target:{seat}": seat for seat in ("AI1", "AI2", "AI4", "AI3")}])

    def test_what_a_place_offers_is_told_apart_by_what_was_chosen_before_it_and_a_way_that_leads_nowhere_is_not_offered(self) -> None:
        first, second = self.kills[:2]
        reach = {first: ("AI1", "AI2"), second: ("AI2",)}
        laid = lay(self.engine, "P1", (self.first, self.seats(reach.__getitem__)))
        self.assertEqual(laid.told[1]["after"], {f"use:{first}": ["target:AI1", "target:AI2"], f"use:{second}": ["target:AI2"]})
        # a 杀 after which nobody can be named is not offered at all
        reach[first] = ()
        laid = lay(self.engine, "P1", (self.first, self.seats(reach.__getitem__)))
        self.assertEqual(tuple(place["after"] for place in laid.told), ({"*": [f"use:{second}"]}, {"*": ["target:AI2"]}))
        # and where no way can be completed there is nothing to choose
        reach[second] = ()
        self.assertIsNone(lay(self.engine, "P1", (self.first, self.seats(reach.__getitem__))))

    def test_a_place_that_is_not_on_every_way_is_said_to_be_absent_there(self) -> None:
        first, second = self.kills[:2]
        seats = Slot.seats("yingyong:seat", "英勇", "…", lambda before, named: ("AI1",) if before[0][0] == second else None)
        laid = lay(self.engine, "P1", (self.first, seats))
        self.assertEqual(laid.told[1]["after"], {f"use:{first}": None, f"use:{second}": ["target:AI1"]})
        self.assertEqual(segment_split((f"use:{first}",), laid.told), [(f"use:{first}",)])           # the 段 ends after the card
        self.assertEqual(segment_split((f"use:{second}", "target:AI1"), laid.told), [(f"use:{second}",), ("target:AI1",)])

    def test_a_place_that_takes_several_before_another_is_told_apart_by_each_way_of_filling_it(self) -> None:
        # one or two of 关羽 and 张飞, then 赵云 -- and 吕布 too where 张飞 alone was named
        slots = (Slot.seats("first", "英勇", "…", ("AI1", "AI2"), least=1, most=2),
                 Slot.seats("second", "英勇", "…", lambda before, named: ("AI3", "AI4") if before[0] == ("AI2",) else ("AI3",)))
        laid = lay(self.engine, "P1", slots)
        self.assertEqual([(place["least"], place["most"]) for place in laid.told], [(1, 2), (1, 1)])
        self.assertEqual(laid.told[1]["after"], {"target:AI1": ["target:AI3"], "target:AI2": ["target:AI3", "target:AI4"],
                                                 "target:AI1 target:AI2": ["target:AI3"]})
        self.assertEqual(segment_split(("target:AI2", "target:AI3"), laid.told), [("target:AI2",), ("target:AI3",)])
        self.assertEqual(segment_split(("target:AI2", "target:AI4"), laid.told), [("target:AI2",), ("target:AI4",)])
        self.assertEqual(segment_split(("target:AI1", "target:AI3"), laid.told), [("target:AI1",), ("target:AI3",)])
        with self.assertRaises(NotAnAnswer):
            segment_split(("target:AI1", "target:AI4"), laid.told)                 # 吕布 only after 张飞 alone
        with self.assertRaises(NotAnAnswer):
            segment_split(("target:AI1", "target:AI2", "target:AI4"), laid.told)
        # a way of filling the first place after which the second, that asks for somebody, has nobody: the 段 is
        # not one to offer as it is written
        nobody = (slots[0], Slot.seats("second", "英勇", "…", lambda before, named: () if len(before[0]) == 2 else ("AI3",)))
        with self.assertRaisesRegex(ValueError, "nothing can be chosen"):
            lay(self.engine, "P1", nobody)
        # … while an option alone that leads nowhere is simply not offered (the test before)

    def test_an_answer_is_read_place_by_place_and_what_is_not_an_answer_is_said(self) -> None:
        told = [                                                                     # a card; then seats, after the first card only;
            {"kind": "a:card", "least": 1, "most": 1, "after": {"*": ["use:x", "use:y"]}},                  # then an option, after the seats
            {"kind": "a:seat", "least": 1, "most": 2, "after": {"use:x": ["target:P", "target:Q"], "use:y": None}},
            {"kind": "a:more", "least": 0, "most": 1, "after": {"target:P use:x": ["opt:1"],
                                                                 "target:P target:Q use:x": ["opt:2", "opt:3"],
                                                                 "target:Q use:x": ["opt:4"]}},
        ]
        self.assertEqual(segment_split(("use:x", "target:Q", "target:P", "opt:3"), told),
                         [("use:x",), ("target:Q", "target:P"), ("opt:3",)])         # as chosen, each in its place
        self.assertEqual(segment_split(("use:x", "target:P", "opt:1"), told), [("use:x",), ("target:P",), ("opt:1",)])
        self.assertEqual(segment_split(("use:x", "target:P"), told), [("use:x",), ("target:P",), ()])     # the last takes none
        self.assertEqual(segment_split(("use:y",), told), [("use:y",)])                              # the 段 ends after that card
        for chosen, reason in ((("use:x",), "bad_count"),                              # no seat after a card that asks for one
                               (("target:P",), "bad_count"),                          # a seat before the card
                               (("use:x", "target:P", "target:Q", "target:Q"), "bad_count"),     # the same seat twice
                               (("use:x", "use:y", "target:P"), "bad_count"),
                               (("use:y", "target:P"), "not_offered"),                 # a seat on the way that has none
                               (("use:y", "opt:3"), "not_offered"),
                               (("use:x", "target:P", "opt:3"), "not_offered"),       # an option that comes after both seats
                               (("use:x", "target:nowhere"), "not_offered")):
            with self.subTest(chosen=chosen), self.assertRaises(NotAnAnswer) as refused:
                segment_split(chosen, told)
            self.assertEqual((refused.exception.reason, refused.exception.detail != ""), (reason, True))
        with self.assertRaisesRegex(NotAnAnswer, "chosen twice"):
            segment_split(("use:x", "target:P", "target:P"), told)

    def test_an_option_is_not_offered_in_two_places_and_the_ways_are_not_more_than_a_page_is_told(self) -> None:
        with self.assertRaisesRegex(ValueError, "two places"):
            lay(self.engine, "P1", (Slot.seats("first", "英勇", "…", ("AI1",)), Slot.seats("second", "英勇", "…", ("AI1", "AI2"))))
        four = ("AI1", "AI2", "AI4", "AI3")
        first, second = self.kills[:2]

        def later(before, named):                                               # what the way of the first place decides
            return self.kills[1:2] if not before[0] else self.kills[:1]

        ways = (Slot.seats("first", "英勇", "…", four, least=0, most=4), Slot.cards("second", "英勇", "…", later, category="use"))
        told = lay(self.engine, "P1", ways).told
        self.assertEqual(len(told[1]["after"]), 2 ** 4)                         # every way of filling it, told apart
        self.assertEqual((told[1]["after"]["*"], told[1]["after"]["target:AI1 target:AI3"]),
                         ([f"use:{second}"], [f"use:{first}"]))                # … the way that chose nobody by "*" too
        self.assertEqual(segment_split((f"use:{second}",), told), [(), (f"use:{second}",)])
        self.assertEqual(segment_split(("target:AI2", f"use:{first}"), told), [("target:AI2",), (f"use:{first}",)])
        # told the same whatever was chosen before, it is said once
        same = lay(self.engine, "P1", (ways[0], Slot.cards("second", "英勇", "…", self.kills[:1], category="use"))).told
        self.assertEqual((same[0]["after"], same[1]["after"]), ({"*": [f"target:{seat}" for seat in four]}, {"*": [f"use:{first}"]}))
        with mock.patch("pokeshark.engine.segments.BRANCH_MOST", 10), self.assertRaisesRegex(ValueError, "16 ways"):
            lay(self.engine, "P1", ways)
        self.assertGreaterEqual(BRANCH_MOST, 512)


class OpensTests(unittest.TestCase):
    """Which skills open by a 段, and that the two halves of that are never apart."""

    def test_a_skill_that_opens_by_a_段_asks_one_first_of_all_in_use_and_no_other_skill_asks_one(self) -> None:
        self.assertEqual(sorted(skill.id for skill in SKILLS.values() if skill.opens), sorted(OPENING))
        for path in sorted(HEROES.glob("*.py")):
            for cls in (node for node in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(node, ast.ClassDef)):
                methods = [node for node in cls.body if isinstance(node, ast.FunctionDef)]
                says = any(isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "opens" for target in node.targets)
                           and isinstance(node.value, ast.Constant) and node.value.value is True for node in cls.body)
                asking = [method for method in methods if any(
                    isinstance(node, ast.YieldFrom) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
                    and node.value.func.attr == "ask_segment" for node in ast.walk(method))]
                if says or asking:
                    with self.subTest(skill=cls.name):
                        self.assertTrue(says and asking, f"{cls.name} opens: {says}; asks a 段: {bool(asking)}")
                for method in asking:
                    # a 段 is asked first of all where it is asked: nothing is chosen or done before it
                    yields = [node for node in ast.walk(method) if isinstance(node, (ast.Yield, ast.YieldFrom))]
                    self.assertIsInstance(min(yields, key=lambda node: node.lineno).value, ast.Call, method.name)
                    self.assertEqual(min(yields, key=lambda node: node.lineno).value.func.attr, "ask_segment", method.name)


class PersonTests(SkillCase):
    """The person's side, on the engine: the button opens the skill, the 段 is one question, nothing is done before
    确定, and 取消 is the whole not used."""

    def test_the_button_of_a_skill_that_opens_by_a_段_is_the_skill_alone_for_the_person_and_one_for_each_seat_for_a_computer(self) -> None:
        engine, _ = terrakion(self)
        self.assertEqual([item.action_id for item in engine.available_actions("P1") if item.action_id.startswith("skill:yingyong")],
                         ["skill:yingyong"])
        self.assertEqual(sorted(item.action_id for item in engine.available_actions("P1", person=False) if item.action_id.startswith("skill:yingyong")),
                         ["skill:yingyong:AI1", "skill:yingyong:AI2", "skill:yingyong:AI3", "skill:yingyong:AI4"])
        self.assertTrue(engine.is_legal_intent(ActionIntent("P1", skill_id="yingyong")))
        # seats named with it all the same stand, as they do for a computer (the table, where the seat is played for the person)
        self.assertTrue(engine.is_legal_intent(ActionIntent("P1", skill_id="yingyong", target_ids=("AI1",))))
        self.assertFalse(engine.is_legal_intent(ActionIntent("P1", skill_id="yingyong", target_ids=("AI1", "AI2"))))

    def test_a_skill_that_names_its_seat_with_the_button_keeps_it_there_for_the_person(self) -> None:
        # 炸蛋 is not written with a 段 yet: its seat stays on its button for the person too, named in the play
        # phase and followed by 确定 -- then its own question, with the way out of it (``WayOutTests``)
        engine = seated(self.scene(("exeggutor", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        self.assertFalse(SKILLS["zhadan"].opens)
        self.assertEqual(sorted(item.action_id for item in engine.available_actions("P1") if item.action_id.startswith("skill:zhadan")),
                         ["skill:zhadan:AI1", "skill:zhadan:AI2", "skill:zhadan:AI3", "skill:zhadan:AI4"])
        self.assertFalse(engine.is_legal_intent(ActionIntent("P1", skill_id="zhadan")))

    def test_the_段_is_one_question_with_the_way_out_and_nothing_is_done_before_it_is_answered(self) -> None:
        engine, kills = terrakion(self)
        before = standing(engine)
        request = pressed(engine, "yingyong")
        self.assertEqual((request.kind, request.title, request.message, request.player_id, request.min_choices, request.max_choices),
                         ("yingyong:card", "英勇", "将一张【杀】当【决斗】使用。", "P1", 0, 2))
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", f"use:{kills[0]}", f"use:{kills[1]}", "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        self.assertEqual([(place["kind"], place["message"], place["least"], place["most"]) for place in dict(request.context)["segment"]],
                         [("yingyong:card", "将一张【杀】当【决斗】使用。", 1, 1), ("yingyong:seat", "选择此【决斗】的目标。", 1, 1)])
        self.assertEqual((standing(engine), engine.segment_pending), (before, True))    # asked, nothing done
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertTrue(engine.is_human_turn)
        pressed(engine, "yingyong")                                           # … and it may be opened again

    def test_确定_sends_the_whole_and_the_skill_is_used_once(self) -> None:
        engine, kills = terrakion(self)
        mark = len(self.texts(engine))
        pressed(engine, "yingyong")
        engine.answer_prompt((f"use:{kills[1]}", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, ["sha", "tao"]))
        self.assertEqual((engine.times_used("P1", "yingyong:all", "turn"), engine.times_used("P1", "yingyong:AI1", "turn")), (1, 1))
        self.assertEqual((engine.public_action_history[-1].actor_id, engine.public_action_history[-1].kind_id,
                          engine.public_action_history[-1].target_ids), ("P1", "yingyong", ("AI1",)))   # whom its 段 chose
        self.told(engine, mark, "代拉基翁发动英勇，使用【决斗】。", "关羽未能打出【杀】，受到代拉基翁造成的1点伤害。")

    def test_what_is_not_an_answer_of_the_段_is_refused_and_nothing_moves(self) -> None:
        engine, kills = terrakion(self)
        pressed(engine, "yingyong")
        before, request = standing(engine), engine.pending_request
        for chosen in ((f"use:{kills[0]}",), ("target:AI1",), ("pass", f"use:{kills[0]}"), (f"use:{kills[0]}", "use:card:nowhere"),
                       (f"use:{kills[0]}", f"use:{kills[1]}", "target:AI1"), (f"use:{kills[0]}", "target:AI1", "target:AI2")):
            with self.subTest(chosen=chosen), self.assertRaises(ValueError):
                engine.answer_prompt(chosen)
            self.assertEqual((standing(engine), engine.pending_request), (before, request))

    def test_a_place_that_takes_several_takes_what_it_takes(self) -> None:
        # 杂耍: the card, then one seat and up to two more that that card can reach
        engine = seated(self.scene(("hawlucha", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1", "AI1", "AI3")
        kill, _ = give(engine, "P1", "sha", "tao")
        before = standing(engine)
        request = pressed(engine, "zashua")
        place = dict(request.context)["segment"][1]
        self.assertEqual((place["least"], place["most"], place["after"]), (1, 2, {"*": ["target:AI1", "target:AI3"]}))   # 关羽 and 赵云: a reach of one
        for chosen in ((f"use:{kill}",), ("target:AI1",), (f"use:{kill}", "target:AI1", "target:AI1")):
            with self.subTest(chosen=chosen), self.assertRaises(ValueError):
                engine.answer_prompt(chosen)
        self.assertEqual(standing(engine), before)
        mark = len(self.texts(engine))
        engine.answer_prompt((f"use:{kill}", "target:AI3", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI3")), (3, 3))         # 关羽 and 赵云, each struck once
        self.told(engine, mark, "发动杂耍，将【杀】", "当【杀】对赵云使用", "关羽受到摔角鹰人造成的1点杀伤害", "赵云受到摔角鹰人造成的1点杀伤害")

    def test_升拳_names_one_to_as_many_seats_as_it_may_in_the_段(self) -> None:
        engine = seated(self.scene(("blaziken", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        kill, flash = give(engine, "P1", "sha", "shan")
        equip(engine, "P1", "qinggang_sword")
        request = pressed(engine, "shengquan")
        # Y is 1: one seat; and the card may be the 青釭剑 that is worn (what the areas hold)
        self.assertEqual([(place["least"], place["most"]) for place in dict(request.context)["segment"]], [(1, 1), (1, 1)])
        self.assertIn(f"use:{flash}", [option.choice_id for option in request.options])
        engine.answer_prompt("pass")
        engine.grow_parameter("P1", "shengquan_y")                                # 加速 grew Y to 2
        engine._player("AI1").hp = self.hp(engine, "P1")                            # 关羽 now has as much vigour as the hero
        mark = len(self.texts(engine))
        request = pressed(engine, "shengquan")
        self.assertEqual([(place["message"], place["least"], place["most"]) for place in dict(request.context)["segment"]],
                         [("将一张牌当不计入次数的【杀】使用。", 1, 1), ("指定1至2名体力不小于你的角色。", 1, 2)])
        engine.answer_prompt((f"use:{kill}", "target:AI3", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.hp(engine, "AI3"), self.hp(engine, "AI1")), (3, 3))      # 赵云 and 关羽, both struck
        self.assertEqual(engine.times_used("P1", "shengquan:uses", "play"), 1)
        self.told(engine, mark, "升拳：将一张牌当不计入次数的【杀】对赵云、关羽使用")

    def test_what_the_rules_are_asked_to_tell_a_段_is_not_kept(self) -> None:
        # 龙头地鼠's 破格 draws a card each time a locked skill's question reaches it (PENDING 73): a question the
        # engine puts to light a page earns none
        engine = seated(self.scene(("terrakion", "excadrill", "guanyu", "zhangfei", "lvbu")))
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", "sha")
        mark = len(engine._pending), len(engine.logs)
        SKILLS["yingyong"].targets(engine, "P1")                                # one question of 英勇's seats, as it is put
        per_question = len(engine._pending) - mark[0], len(engine.logs) - mark[1]
        self.assertEqual(per_question, (1, 1))
        engine._pending.clear()
        del engine.logs[mark[1]:]
        walks: list[list[int]] = []
        laying = rules.lay

        def measuring(g, player_id, slots):
            walks.append([len(g._pending), len(g.logs)])                 # what stood when the 段 began to be told
            laid = laying(g, player_id, slots)
            walks.append([len(g._pending) - walks[0][0], len(g.logs) - walks[0][1]])     # what telling it asked
            return laid

        with mock.patch.object(rules, "lay", measuring):
            pressed(engine, "yingyong")
        # the seats are asked once for each of the two 杀 while the 段 is told -- and none of it is kept: after the
        # button was pressed stand the questions the way to it asked (what is offered, what is legal), no more
        self.assertEqual(len(walks), 2)
        self.assertGreater(walks[0][0], 0)
        self.assertEqual(walks[1], [2 * per_question[0], 2 * per_question[1]])
        self.assertEqual((len(engine._pending), len(engine.logs)), tuple(walks[0]))


class AskedAsAlwaysTests(SkillCase):
    """A computer seat -- and wherever the button named the seats -- is asked each place as the skill always asked it."""

    def test_杂耍_is_asked_for_its_card_and_then_for_the_seats_more_as_it_always_was(self) -> None:
        engine = seated(self.scene(("hawlucha", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", "shan")
        engine.segments = False
        route = Router({"zashua:card": FIRST, "zashua:extra": FIRST})
        self.play(engine, "skill:zashua:AI1", route)
        self.assertEqual(asked(route), [("P1", "zashua:card"), ("P1", "zashua:extra")])
        self.assertEqual((route.asked[0].message, route.asked[0].min_choices, route.asked[0].max_choices,
                          [option.choice_id for option in route.asked[0].options if option.category == "pass"]),
                         ("将一张牌当【杀】对关羽使用。", 1, 1, []))
        self.assertEqual((route.asked[1].message, route.asked[1].min_choices, route.asked[1].max_choices,
                          sorted(option.choice_id for option in route.asked[1].options)),
                         ("可为此【杀】增加至多两个额外的目标。", 0, 1, ["pass", "target:AI3"]))

    def test_升拳_asks_for_its_card_and_then_for_seats_more_only_while_more_may_be_named(self) -> None:
        engine = self.scene(("blaziken", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", "shan")
        route = Router({"shengquan:card": FIRST})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual(asked(route), [("P1", "shengquan:card")])            # Y is 1: nobody more
        self.assertEqual(engine.times_used("P1", "shengquan:uses", "play"), 1)
        engine = self.scene(("blaziken", "guanyu", "zhangfei", "zhaoyun", "lvbu"))     # X is 1: the next use is another game's
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", "shan")
        engine.grow_parameter("P1", "shengquan_y")                                # 加速 grew Y to 2
        route = Router({"shengquan:card": FIRST, "shengquan:more": FIRST})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual(asked(route), [("P1", "shengquan:card"), ("P1", "shengquan:more")])
        self.assertEqual((route.asked[1].message, route.asked[1].min_choices, route.asked[1].max_choices,
                          sorted(option.choice_id for option in route.asked[1].options)),
                         ("至多再指定几名体力不小于你的角色。", 0, 1, ["target:AI2", "target:AI3", "target:AI4"]))
        # (all the seats named with the button: none more is asked -- the hero's own module says so)

    def test_托管_after_the_button_was_pressed_lets_the_computer_answer_the_段_place_by_place(self) -> None:
        table = my_play(TableSetup(mode="duel", difficulty="medium", hero="terrakion", hero_pool="all", seed=20261208), ("sha", "shan"))
        table.step(table.pending.id, {"type": "action", "id": "skill:yingyong"})
        segment = table.pending
        self.assertTrue(table._engine.segment_pending)
        answer = table.computer_answer(segment)
        self.assertEqual((type(answer).__name__, answer["type"], len(answer["ids"])), ("Computed", "choice", 2))
        self.assertTrue(all(option_id in {option["id"] for option in segment.options} for option_id in answer["ids"]))
        transition = table.step(segment.id, answer)
        self.assertEqual((transition.request.kind, table._engine.segment_pending), (PLAY, False))

    def test_the_computer_s_answer_for_the_person_s_seat_starts_the_skill_as_a_computer_starts_it(self) -> None:
        table = my_play(TableSetup(mode="duel", difficulty="medium", hero="terrakion", hero_pool="all", seed=20261208), ("sha", "shan"))
        engine, request = table._engine, table.pending
        policy = engine.ai_by_player["P1"]

        class ByItsButton:
            """The computer's play that names 英勇's seat with its button, as the list a computer weighs has it."""

            def choose_action(self, view, actions):
                return next(action for action in actions if action.action_id == "skill:yingyong:AI1")

            def choose_option(self, view, asked):
                return policy.choose_option(view, asked)

        engine.ai_by_player["P1"] = ByItsButton()
        answer = table.computer_answer(request)
        self.assertEqual((answer, type(answer).__name__),
                         ({"type": "action", "id": "skill:yingyong", "targets": ["AI1"]}, "Computed"))
        transition = table.step(request.id, answer)
        self.assertEqual((transition.request.kind, transition.request.prompt), (PROMPT, "yingyong:card"))
        # the person's list has the button alone; the computer's answer names its seat with it, and the skill is
        # asked as a computer is asked: the card, no 取消
        self.assertEqual((transition.request.min_choices, [option["category"] for option in transition.request.options]),
                         (1, ["use"]))
        # the same answer by a page's hand (not the computer's) opens the skill for a person: 取消 is there
        table = my_play(TableSetup(mode="duel", difficulty="medium", hero="terrakion", hero_pool="all", seed=20261208), ("sha", "shan"))
        transition = table.step(table.pending.id, {"type": "action", "id": "skill:yingyong", "targets": ["AI1"]})
        self.assertEqual((transition.request.min_choices, [option["category"] for option in transition.request.options][:1]), (0, ["pass"]))


class WayOutTests(SkillCase):
    """A skill the person's button started can be got out of at its first question, before anything is done of it."""

    def infernape(self):
        engine = seated(self.scene(("infernape", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        return engine, give(engine, "P1", "sha", suit="hearts") + give(engine, "P1", "tao")

    def test_the_first_question_of_an_opened_skill_offers_取消_and_取消_does_nothing(self) -> None:
        engine, _ = self.infernape()
        before = standing(engine)
        request = pressed(engine, "dianran")
        self.assertEqual((request.kind, request.message), ("dianran:cost", "弃一张红色牌。"))   # 点燃 asks its cost as it always did
        self.assertEqual(([option.choice_id for option in request.options if option.category == "pass"], request.min_choices), (["pass"], 0))
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request), (before, None))
        self.assertIn("skill:dianran", [item.action_id for item in engine.available_actions("P1")])

    def test_answered_the_skill_is_used_however_the_rest_comes_out(self) -> None:
        engine, red = self.infernape()
        actions = len(engine.public_action_history)
        pressed(engine, "dianran")
        engine.answer_prompt(f"discard:{red[0]}")
        self.assertEqual((engine.public_action_history[-1].actor_id, engine.public_action_history[-1].kind_id), ("P1", "dianran"))
        self.assertEqual(engine.times_used("P1", "dianran", "play"), 1)
        self.assertEqual(engine.pending_request, None)

    def test_for_a_computer_and_where_段_are_off_the_question_is_as_it_always_was(self) -> None:
        engine = self.scene(("infernape", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", suit="hearts")
        route = Router({"dianran:cost": FIRST})
        self.play(engine, "skill:dianran", route)
        self.assertEqual(asked(route), [("P1", "dianran:cost")])
        self.assertEqual(([option.choice_id for option in route.asked[0].options if option.category == "pass"], route.asked[0].min_choices),
                         ([], 1))

    def test_once_anything_is_done_the_question_is_not_a_way_out(self) -> None:
        engine, kills = terrakion(self)
        yingyong = SKILLS["yingyong"]

        def does_then_asks(g, player_id, target_id=None):
            g.set_flag(player_id, "probe:armed", True)                       # something is done before the question
            return (yield from g.ask_cards(player_id, "yingyong:pay", yingyong.name, "弃置一张牌。", g.hand(player_id)))

        with mock.patch.object(yingyong, "use", does_then_asks):
            request = pressed(engine, "yingyong")
        self.assertEqual((request.kind, [option.choice_id for option in request.options if option.category == "pass"],
                          request.min_choices), ("yingyong:pay", [], 1))
        engine.answer_prompt(f"discard:{kills[2]}")
        self.assertEqual((engine.times_used("P1", "yingyong", "game"), engine.pending_request), (1, None))

    def test_a_question_of_another_skill_asked_on_the_way_is_not_the_way_out_and_its_no_does_not_end_the_skill(self) -> None:
        engine, _ = terrakion(self)
        naili, yingyong = SKILLS["naili"], SKILLS["yingyong"]
        said = []

        def asks_another(g, player_id, target_id=None):
            said.append("before")
            if (yield from g.ask_yes(naili, player_id, "可以摸一张牌。")):
                said.append("yes")
            said.append("after")
            yield from g.draw(player_id, 1, yingyong.name)

        with mock.patch.object(yingyong, "use", asks_another):
            request = pressed(engine, "yingyong")
        self.assertEqual((request.kind, [option.choice_id for option in request.options]), ("ask:naili", ["yes", "pass"]))   # 耐力's own question
        engine.answer_prompt("pass")
        self.assertEqual(said, ["before", "after"])                           # a no to 耐力 did not end 英勇
        self.assertEqual((engine.times_used("P1", "yingyong", "game"), len(self.cards(engine, "P1"))), (1, 4))   # … which did something: it is used


class TableTests(unittest.TestCase):
    """What the table takes and keeps of a 段."""

    def setUp(self) -> None:
        self.table = my_play(TableSetup(mode="five_player_identity", difficulty="medium", hero="terrakion", hero_pool="all", seed=20261207),
                             ("sha", "sha", "tao"))
        self.transition = self.table.step(self.table.pending.id, {"type": "action", "id": "skill:yingyong"})
        self.segment = self.transition.request

    def test_the_段_is_a_prompt_whose_options_say_which_place_they_are_chosen_in(self) -> None:
        segment = self.segment
        self.assertEqual((segment.kind, segment.prompt, segment.title, segment.message, segment.seat),
                         (PROMPT, "yingyong:card", "英勇", "将一张【杀】当【决斗】使用。", "P1"))
        self.assertEqual((segment.min_choices, segment.max_choices), (0, 2))
        self.assertEqual([(option["id"], option.get("slot"), option["category"]) for option in segment.options],
                         [("pass", None, "pass"), ("use:card:spades_7_standard_2", 0, "use"), ("use:card:spades_8_standard_1", 0, "use"),
                          ("target:AI4", 1, "target"), ("target:AI3", 1, "target"), ("target:AI1", 1, "target"), ("target:AI2", 1, "target")])
        self.assertEqual([place["kind"] for place in segment.context["segment"]], ["yingyong:card", "yingyong:seat"])
        view = self.table.view("P1")
        self.assertEqual(json_like(view["request"]["context"]["segment"][1]["after"]), {"*": ["target:AI4", "target:AI3", "target:AI1", "target:AI2"]})
        self.assertEqual(json.dumps(view), json.dumps(json.loads(json.dumps(view))))          # data a JSON file can carry

    def test_what_is_not_an_answer_of_a_段_is_refused_before_anything_moves(self) -> None:
        before = the_same(self.table)
        for ids, reason in ((["use:card:spades_7_standard_2"], "bad_count"), (["target:AI1"], "bad_count"),
                            (["pass", "use:card:spades_7_standard_2"], "bad_count"), (["use:card:none"], "not_offered"),
                            (["target:AI4", "use:card:spades_7_standard_2", "target:nowhere"], "not_offered"),
                            (["use:card:spades_7_standard_2", "target:AI4", "target:AI3"], "bad_count")):
            with self.subTest(ids=ids), self.assertRaises(Refused) as refused:
                self.table.step(self.segment.id, {"type": "choice", "ids": ids})
            self.assertEqual((refused.exception.reason, refused.exception.request_id), (reason, self.segment.id))
        self.assertEqual(the_same(self.table), before)

    def test_取消_is_a_whole_answer_and_the_game_goes_on_from_the_play_phase(self) -> None:
        transition = self.table.step(self.segment.id, {"type": "choice", "ids": ["pass"]})
        self.assertEqual((transition.request.kind, transition.request.seat, transition.events), (PLAY, "P1", ()))
        self.assertIn("skill:yingyong", [action["id"] for action in transition.request.actions])
        self.assertIn({"kind": "prompt", "answer": {"type": "choice", "ids": ["pass"]}}, self.table.record["steps"])

    def test_a_game_in_which_the_person_answered_a_段_plays_again_to_the_same_end(self) -> None:
        # a game nobody touched: the computer plays it up to the person's play phase where 英勇's button is on
        # with the cards it was dealt, the person answers its 段, and the computer plays it to its end
        for offset in range(16):
            table = Table(TableSetup(mode="duel", difficulty="medium", hero="terrakion", hero_pool="all", seed=20261207 + offset))
            transition = table.start()
            for _ in range(6000):
                request = transition.request
                if request is None:
                    break                                             # the game was over without it
                if request.kind == PLAY and request.seat == "P1" and "skill:yingyong" in {action["id"] for action in request.actions}:
                    break
                transition = table.step(request.id, {"type": "presented"} if request.kind == "present" else table.computer_answer(request))
            else:
                self.fail("the game does not end")
            if request is not None and request.kind == PLAY:
                break
        else:
            self.fail("no game of sixteen deals the hero what 英勇 takes")
        transition = table.step(request.id, {"type": "action", "id": "skill:yingyong"})
        segment = transition.request
        card = next(option["id"] for option in segment.options if option.get("slot") == 0)
        seat = next(option["id"] for option in segment.options if option.get("slot") == 1)
        table.step(segment.id, {"type": "choice", "ids": [card, seat]})
        while table.pending is not None:
            request = table.pending
            table.step(request.id, {"type": "presented"} if request.kind == "present" else table.computer_answer(request))
        record = table.record
        mine = ({"kind": "play", "answer": {"type": "action", "id": "skill:yingyong"}},
                {"kind": "prompt", "answer": {"type": "choice", "ids": [card, seat]}})
        for step in mine:
            self.assertIn(step, record["steps"])
        # the rest of the person's game was the computer's (托管): the record says which steps those are, and they
        # are the computer's again in the replay -- a skill the computer started for the person is started as a
        # computer starts it, by its seats, asked each choice as it always was: questions and all the same game
        theirs = [step for step in record["steps"] if step.get("computed")]
        self.assertGreater(len(theirs), 0)
        self.assertTrue(all(step not in mine for step in theirs))
        again = Table.replay(record)
        self.assertEqual(fingerprint(again), fingerprint(table))
        self.assertEqual([step["kind"] for step in again.record["steps"]], [step["kind"] for step in record["steps"]])
        # a record written before that was said (no step marked) plays to the same game and the same end
        before_that_day = {**record, "steps": [{"kind": step["kind"], "answer": step["answer"]} for step in record["steps"]]}
        older = Table.replay(before_that_day)
        self.assertEqual((snapshot_game_state(older._engine.state), older.record["outcome"]),
                         (snapshot_game_state(table._engine.state), record["outcome"]))

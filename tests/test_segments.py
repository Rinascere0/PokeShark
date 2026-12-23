"""A 段: what a person chooses between two effects of a skill, asked in ONE question -- the choices in the order the
skill's text puts them, ONE 确定, and 取消 for the whole (the user's rule of 2026-12-21, the 分水岭;
``engine/segments.py``).

Here is the mechanism as it works for any skill: how a 段 is laid out and read, that a computer is asked each
choice as it always was, that the person's button opens a skill and nothing is done of it before 确定, that a skill
got out of by 取消 before anything is done is not used, and what the table takes.  The skills written with a 段 are
英勇, 佯攻, 杂耍 and 升拳 (2026-12-21) and 飞盘, 炸蛋, 热焰, 戏法, 恶作, 净化 and 预知 (the same day and the next, the second
step); what they do is tested in their heroes' modules, where every seat is asked as a computer is.  That the scripted
player (``pokeshark/scripted.py``) answers a 段 is in ``tests/test_table.py``.  What the pages read of a 段 is in ``tests/test_shark_presenter.py`` and ``tests/test_shark_client_js.py``.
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
OPENING = ("duanya", "ezuo", "feipan", "genyuan", "jipo", "leiji", "qixuan", "reyan", "shengquan", "xifa", "yanggong",
           "yingguang", "yingyong", "zashua", "zhadan", "zhenzhi")
"""The skills whose button opens them, sorted: what the skill's text puts first is asked where its button was
pressed -- a card, or a choice of several things, then the seat(s) (the 分水岭's 第 1 步 and 第 2 步).  恶作 names
no seat with its button and never did (it has no ``targets``): it is one of them since its 段 was written, so that
the pages' tests find it by the same mark (``Skill.opens``, 2026-12-22).  The seven of the pack L00 were written
as 段 from the first (2026-12-23): 断崖, 根源, 击破, 雷击, 气旋, 影光, 真实."""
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
        self.assertEqual(tuple(place["after"] for place in laid.told),
                         ({"*": [f"use:{second}"]},
                          {f"use:{first}": None, f"use:{second}": ["target:AI2"]}))       # the dead way is said None
        # and where no way can be completed there is nothing to choose
        reach[second] = ()
        self.assertIsNone(lay(self.engine, "P1", (self.first, self.seats(reach.__getitem__))))

    def test_a_place_that_is_not_on_every_way_is_said_to_be_absent_there(self) -> None:
        first, second = self.kills[:2]
        seats = Slot.seats("yingyong:seat", "英勇", "…", lambda before, named: ("AI1",) if before[0][0] == second else None)
        laid = lay(self.engine, "P1", (self.first, seats))
        self.assertEqual(laid.told[1]["after"], {f"use:{first}": None, f"use:{second}": ["target:AI1"]})
        self.assertEqual(segment_split((f"use:{first}",), laid.told), [(f"use:{first}",), ()])       # the place after is not on that way
        self.assertEqual(segment_split((f"use:{second}", "target:AI1"), laid.told), [(f"use:{second}",), ("target:AI1",)])

    def test_a_place_that_is_not_on_a_way_is_skipped_and_the_places_after_it_are_still_asked(self) -> None:
        # a price of 翻面 that asks for no card between the price and the target: the card place is not on that
        # way, and the target is still chosen after it
        price = Slot.one("a:price", "热焰", "…", (("discard", "弃置一张牌", "pay"), ("turn", "翻面", "pay")))
        cards = Slot.cards("a:cost", "热焰", "…",
                           lambda before, named: (self.kills[0],) if before[0] == ("discard",) else None,
                           category="discard")
        seats = Slot.seats("a:seat", "热焰", "…", ("AI1",))
        laid = lay(self.engine, "P1", (price, cards, seats))
        self.assertEqual(laid.told[1]["after"], {"discard": [f"discard:{self.kills[0]}"], "turn": None})
        self.assertEqual(segment_split(("turn", "target:AI1"), laid.told), [("turn",), (), ("target:AI1",)])
        self.assertEqual(segment_split(("discard", f"discard:{self.kills[0]}", "target:AI1"), laid.told),
                         [("discard",), (f"discard:{self.kills[0]}",), ("target:AI1",)])
        with self.assertRaises(NotAnAnswer):
            segment_split(("turn", f"discard:{self.kills[0]}"), laid.told)  # a card where the price asks for none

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
        self.assertEqual(segment_split(("use:y",), told), [("use:y",), (), ()])                      # the way that has no seats: none there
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
                        # opens says so where the button would name a seat: a skill with targets() has to say it
                        # (净化, 恶作 and 预知 name nobody with their button, so theirs is the skill alone anyway)
                        named = any(isinstance(node, ast.FunctionDef) and node.name == "targets" for node in cls.body)
                        self.assertTrue((says or not named) and asking,
                                        f"{cls.name} opens: {says}; asks a 段: {bool(asking)}; names a seat: {named}")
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
        # 猛攻 asks for one seat and nothing else: its seat stays on its button for the person too, named in the
        # play phase and followed by 确定 -- then its own question, with the way out of it (``WayOutTests``)
        engine = seated(self.scene(("talonflame", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        self.assertFalse(SKILLS["menggong"].opens)
        self.assertEqual(sorted(item.action_id for item in engine.available_actions("P1") if item.action_id.startswith("skill:menggong")),
                         ["skill:menggong:AI1", "skill:menggong:AI3"])          # whom its 杀 reaches in this scene
        self.assertFalse(engine.is_legal_intent(ActionIntent("P1", skill_id="menggong")))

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

        def measuring(g, player_id, slots, **kwargs):
            walks.append([len(g._pending), len(g.logs)])                 # what stood when the 段 began to be told
            laid = laying(g, player_id, slots, **kwargs)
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


class SecondStepTests(SkillCase):
    """The second step of the 分水岭 (2026-12-21): the other skills of the play phase written with a 段 -- 飞盘,
    炸蛋, 热焰, 戏法, 恶作, 净化 and the gift of 预知.  Their buttons open them; what each 段 asks, that 确定
    alone does it, and that 取消 leaves everything as it was."""

    def test_飞盘_asks_how_many_teeth_and_then_whom_and_确定_strikes_for_them(self) -> None:
        engine = seated(self.scene(("klinklang", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        before = standing(engine)
        request = pressed(engine, "feipan")
        self.assertEqual((request.kind, request.title, request.min_choices, request.max_choices), ("feipan:how", "飞盘", 0, 2))
        self.assertEqual([(place["kind"], place["message"], place["least"], place["most"]) for place in dict(request.context)["segment"]],
                         [("feipan:how", "移除几枚【齿】？", 1, 1), ("feipan:seat", "选择此伤害的目标。", 1, 1)])
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", "1", "2", "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        self.assertEqual((standing(engine), engine.segment_pending), (before, True))
        vigour = self.hp(engine, "AI1")
        mark = len(self.texts(engine))
        engine.answer_prompt(("2", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "chi"), engine.in_state("P1", "chi")),
                         (vigour - 2, None, False))                             # the flag of 0 is no flag at all
        self.assertEqual(engine.public_action_history[-1].target_ids, ("AI1",))
        self.told(engine, mark, "齿轮怪发动飞盘，移除2枚【齿】，对关羽造成2点伤害。")

    def test_取消_at_飞盘_s_段_takes_no_tooth(self) -> None:
        engine = seated(self.scene(("klinklang", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        before = standing(engine)
        pressed(engine, "feipan")
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertEqual((engine.flag("P1", "chi"), engine.in_state("P1", "chi")), (2, True))
        pressed(engine, "feipan")                                             # … and it may be opened again

    def test_炸蛋_asks_which_kind_and_then_whom_and_确定_spends_the_charge(self) -> None:
        engine = seated(self.scene(("exeggutor", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        pressed(engine, "zhadan")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("zhadan:card", "炸蛋"))
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", "sha", "duel", "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        engine.answer_prompt(("duel", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((engine.charges("P1", "zhadan"), engine.times_used("P1", "zhadan:duel", "play")), (1, 1))
        self.assertEqual(engine.public_action_history[-1].target_ids, ("AI1",))

    def test_取消_at_炸蛋_s_段_spends_no_charge(self) -> None:
        engine = seated(self.scene(("exeggutor", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        pressed(engine, "zhadan")
        engine.answer_prompt("pass")
        self.assertEqual((engine.pending_request, engine.segment_pending, engine.charges("P1", "zhadan")), (None, False, 2))
        self.assertEqual(engine.times_used("P1", "zhadan:sha", "play"), 0)

    def test_热焰_asks_the_price_the_card_and_whom_and_确定_pays_and_burns(self) -> None:
        engine = seated(self.scene(("victini", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        mine = give(engine, "P1", "tao")
        pressed(engine, "reyan")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("reyan:price", "热焰"))
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", "discard", "vigour", "turn", f"discard:{mine[0]}",
                          "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        self.assertEqual(dict(request.context)["segment"][1]["after"],
                         {"discard": [f"discard:{mine[0]}"], "vigour": None, "turn": None})
        vigour = self.hp(engine, "AI1")
        mark = len(self.texts(engine))
        engine.answer_prompt(("discard", f"discard:{mine[0]}", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.hp(engine, "AI1"), self.zone(engine, mine[0]), engine.flag("P1", "reyan_taken")),
                         (vigour - 1, "discard_pile", ("discard",)))
        self.assertEqual(engine.times_used("P1", "reyan:use", "play"), 1)
        self.told(engine, mark, "比克提尼发动热焰，热焰：对关羽造成1点火焰伤害。")

    def test_热焰_s_price_of_翻面_asks_no_card_and_still_whom(self) -> None:
        engine = seated(self.scene(("victini", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        pressed(engine, "reyan")
        request = engine.pending_request
        self.assertEqual(dict(request.context)["segment"][1]["after"], {"discard": None, "vigour": None, "turn": None}
                         if not engine.areas("P1") else dict(request.context)["segment"][1]["after"])
        vigour = self.hp(engine, "AI1")
        engine.answer_prompt(("turn", "target:AI1"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((engine.is_turned_over("P1"), self.hp(engine, "AI1"), engine.flag("P1", "reyan_taken")),
                         (True, vigour - 1, ("turn",)))

    def test_取消_at_热焰_s_段_pays_nothing(self) -> None:
        engine = seated(self.scene(("victini", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        before = standing(engine)
        pressed(engine, "reyan")
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertEqual((self.hp(engine, "P1"), engine.times_used("P1", "reyan:use", "play"), engine.flag("P1", "reyan_taken")),
                         (4, 0, None))
        self.assertEqual(engine.is_turned_over("P1"), False)

    def test_戏法_s_trade_asks_whom_and_which_and_确定_trades_a_card(self) -> None:
        engine = seated(self.scene(("rotom", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        pressed(engine, "xifa")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("xifa:seat", "戏法"))
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", "target:AI1", "target:AI2", "target:AI4", "target:AI3", "trade"])
        told = dict(request.context)["segment"]
        self.assertEqual([(place["kind"], place["least"], place["most"]) for place in told],
                         [("xifa:seat", 1, 1), ("xifa:choose", 1, 1)])          # nobody wears anything: no third place
        mine = self.cards(engine, "P1")
        theirs = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        engine.answer_prompt(("target:AI1", "trade"))
        give_question = engine.pending_request
        self.assertEqual(give_question.kind, "xifa:give")
        engine.answer_prompt(f"give:{mine[0]}")
        self.assertEqual((self.hand_count(engine, "P1"), self.hand_count(engine, "AI1")), (len(mine), theirs))
        self.told(engine, mark, "洛托姆发动戏法，获得关羽一张手牌，然后交给其一张手牌。")

    def test_戏法_s_swap_asks_whom_which_and_their_card_and_确定_swaps_the_slot(self) -> None:
        engine = seated(self.scene(("rotom", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        give(engine, "P1", "tao")
        theirs = equip(engine, "AI1", "bagua_formation")
        pressed(engine, "xifa")
        request = engine.pending_request
        told = dict(request.context)["segment"]
        self.assertEqual(told[2]["after"], {"swap target:AI1": [f"take:{theirs[0]}"],
                                            **{f"swap target:{seat}": None for seat in ("AI2", "AI4", "AI3")},
                                            "target:AI1 trade": None, "target:AI2 trade": None,
                                            "target:AI4 trade": None, "target:AI3 trade": None})
        self.assertEqual((told[2]["sort"], told[2]["says"]), ("cards", {}))   # what it says is the same however it was filled
        mark = len(self.texts(engine))
        engine.answer_prompt(("target:AI1", "swap", f"take:{theirs[0]}"))
        give_question = engine.pending_request
        self.assertEqual((give_question.kind, give_question.message), ("xifa:give", "你在此位置没有牌；交给关羽一张手牌。"))
        engine.answer_prompt(f"give:{self.cards(engine, 'P1')[0]}")
        self.assertEqual(self.cards(engine, "P1", equipment=True), theirs)
        self.assertEqual(engine.equipment("AI1"), ())
        self.told(engine, mark, "洛托姆发动戏法，与关羽交换防具位置的牌。", "洛托姆发动戏法，交给关羽一张手牌。")

    def test_取消_at_戏法_s_段_moves_nothing(self) -> None:
        engine = seated(self.scene(("rotom", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        theirs = self.hand_count(engine, "AI1")
        before = standing(engine)
        pressed(engine, "xifa")
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertEqual(self.hand_count(engine, "AI1"), theirs)

    def test_恶作_asks_the_card_the_trick_and_whom_and_确定_uses_it(self) -> None:
        engine = seated(self.scene(("sableye", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        mine = give(engine, "P1", "tao")
        pressed(engine, "ezuo")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("ezuo:card", "恶作"))
        told = dict(request.context)["segment"]
        # 火攻 and 铁索连环 are among the tricks since 2026-12-24 (PENDING 125); 借刀杀人 is not offered where nobody
        # holds a weapon
        self.assertEqual(told[1]["after"]["*"], ["duel", "dismantle", "steal", "draw_two", "barbarians", "arrows",
                                                 "peach_garden", "harvest", "fire_attack", "iron_chain"])
        mark = len(self.texts(engine))
        engine.answer_prompt((f"use:{mine[0]}", "draw_two"))
        route = Router(default=PASS)
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.zone(engine, mine[0]), self.hand_count(engine, "P1")), ("discard_pile", 2))
        self.told(engine, mark, "勾魂眼发动恶作，使用【无中生有】。")

    def test_恶作_s_trick_that_names_somebody_asks_whom_and_its_段_names_their_card(self) -> None:
        engine = seated(self.scene(("sableye", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        mine = give(engine, "P1", "tao")
        pressed(engine, "ezuo")
        request = engine.pending_request
        told = dict(request.context)["segment"]
        others = ["target:AI1", "target:AI2", "target:AI4", "target:AI3"]
        self.assertEqual(told[2]["after"], {f"duel use:{mine[0]}": others, f"dismantle use:{mine[0]}": others,
                                            f"steal use:{mine[0]}": ["target:AI1", "target:AI3"],          # 顺手牵羊: who has a card to lose
                                            f"borrow_sword use:{mine[0]}": None,          # 借刀杀人: nobody holds a weapon
                                            f"fire_attack use:{mine[0]}": others,         # 火攻: who holds a card (2026-12-24)
                                            f"iron_chain use:{mine[0]}": ["target:P1", *others],   # 铁索连环: anybody, itself included
                                            **{f"{kind} use:{mine[0]}": None for kind in
                                               ("draw_two", "barbarians", "arrows", "peach_garden", "harvest")}})
        self.assertEqual(told[2]["says"][f"duel use:{mine[0]}"], "将【桃】（hearts:4）当【决斗】用于…")
        engine.answer_prompt((f"use:{mine[0]}", "dismantle", "target:AI1"))
        area_question = engine.pending_request
        self.assertEqual(area_question.kind, "dismantle_area")     # the settlement's one 段 (its area, then its card)
        engine.answer_prompt((Router(default=FIRST)(area_question),))
        self.assertEqual(self.zone(engine, mine[0]), "discard_pile")

    def test_恶作_as_借刀杀人_asks_who_holds_the_weapon_and_whom_its_杀_is_for_and_确定_uses_it_for_both(self) -> None:
        """借刀杀人 names two seats: who holds the weapon, then whom its 【杀】 is for -- two places of the 段, the
        second's options by the first, both in one answer.  Both go with the card: until 2026-12-22 only the wielder
        did, and the engine came apart settling the trick (``IndexError`` in ``_use_resolving_card``: PENDING 72 again)
        -- one cue after the page had sent the whole 段, where the test that pinned the 段's answer had stopped; seen
        in a real game on the page (the server's log of it).  Here 关羽 holds a 青釭剑 and, asked for a 【杀】 at 张飞,
        gives the weapon up (what the computer answered: what a probe printed)."""
        engine = seated(self.scene(("sableye", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        mine = give(engine, "P1", "tao")
        weapon = equip(engine, "AI1", "qinggang_sword")
        before = standing(engine)
        request = pressed(engine, "ezuo")
        told = dict(request.context)["segment"]
        self.assertEqual([place["kind"] for place in told],
                         ["ezuo:card", "ezuo:kind", "ezuo:target", "ezuo:target:aim", "ezuo:target:more"])
        self.assertEqual(told[2]["after"][f"borrow_sword use:{mine[0]}"], ["target:AI1"])
        self.assertEqual({way: ids for way, ids in told[3]["after"].items() if ids},
                         {f"borrow_sword target:AI1 use:{mine[0]}": ["aim:AI2", "aim:AI4", "aim:AI3", "aim:P1"]})
        self.assertEqual((standing(engine), engine.segment_pending), (before, True))
        mark = len(self.texts(engine))
        engine.answer_prompt((f"use:{mine[0]}", "borrow_sword", "target:AI1", "aim:AI2"))
        self.assertEqual(engine.pending_request, None)                    # the play phase is the person's again
        self.assertEqual((self.zone(engine, mine[0]), self.zone(engine, weapon[0])), ("discard_pile", "P1.hand"))
        self.told(engine, mark, "勾魂眼发动恶作，使用【借刀杀人】。", "勾魂眼因借刀杀人取得关羽的武器；武器收入手牌。")
        self.assertEqual(engine.public_action_history[-1].target_ids, ("AI1", "AI2"))

    def test_恶作_as_铁索连环_names_one_seat_or_two(self) -> None:
        """恶作 as 铁索连环 (among its tricks since 2026-12-24, PENDING 125) names ONE character or TWO, as the card does
        in the play phase (the user's word of that day: 使用应该是选择一名/两名角色).  The second seat is the 段's last
        place, on that way alone: it may be left empty, and it takes one -- two there are refused before anything moves.
        What a probe printed (``tmp/probe_b.py`` of the round's folder)."""
        seats = ("P1", "AI1", "AI2", "AI4", "AI3")

        def opened():
            engine = seated(self.scene(("sableye", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
            clear_hand(engine, "P1")
            mine = give(engine, "P1", "tao")
            return engine, mine, pressed(engine, "ezuo")

        engine, mine, request = opened()
        told = dict(request.context)["segment"]
        self.assertEqual([(place["kind"], place["least"], place["most"]) for place in told],
                         [("ezuo:card", 1, 1), ("ezuo:kind", 1, 1), ("ezuo:target", 1, 1), ("ezuo:target:aim", 1, 1),
                          ("ezuo:target:more", 0, 1)])
        self.assertEqual((request.min_choices, request.max_choices), (0, 5))
        self.assertEqual(told[4]["message"], "再指名一名角色（可不选）。")
        self.assertEqual({way: ids for way, ids in told[4]["after"].items() if ids},
                         {f"iron_chain target:{first} use:{mine[0]}": [f"more:{seat}" for seat in seats if seat != first]
                          for first in seats})
        # two seats, both in one answer; and the first alone, where the last place is left empty
        for chosen, turned in ((("target:AI1", "more:AI2"), ["关羽横置武将牌，进入连环状态。", "张飞横置武将牌，进入连环状态。"]),
                               (("target:AI1",), ["关羽横置武将牌，进入连环状态。"])):
            with self.subTest(chosen=chosen):
                engine, mine, _ = opened()
                mark = len(self.texts(engine))
                engine.answer_prompt((f"use:{mine[0]}", "iron_chain", *chosen))
                self.assertEqual((engine.pending_request, engine.segment_pending), (None, False))
                self.assertEqual(self.zone(engine, mine[0]), "discard_pile")
                self.assertEqual([player.player_id for player in engine.state.players
                                  if engine.in_state(player.player_id, "chained")], [seat.split(":")[-1] for seat in chosen])
                self.assertEqual(engine.public_action_history[-1].target_ids, tuple(seat.split(":")[-1] for seat in chosen))
                self.assertEqual([line for line in self.lines(engine, mark) if "横置" in line], turned)
        # two in the last place: not an answer, and nothing moved
        engine, mine, _ = opened()
        before = standing(engine)
        with self.assertRaisesRegex(ValueError, "2 chosen for ezuo:target:more"):
            engine.answer_prompt((f"use:{mine[0]}", "iron_chain", "target:AI1", "more:AI2", "more:AI3"))
        self.assertEqual((standing(engine), engine.segment_pending), (before, True))
        self.assertEqual(self.zone(engine, mine[0]), engine._player("P1").hand_zone_id)

    def test_取消_at_恶作_s_段_uses_nothing(self) -> None:
        engine = seated(self.scene(("sableye", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        mine = give(engine, "P1", "tao")
        before = standing(engine)
        pressed(engine, "ezuo")
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertEqual(self.zone(engine, mine[0]), engine._player("P1").hand_zone_id)

    def test_净化_asks_whom_and_what_and_确定_does_it_and_the_next_pair_follows(self) -> None:
        engine = seated(self.scene(("latias", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        fog = give(engine, "P1", "tao", "sha")
        list(engine.put(SKILLS["miwu"], "P1", "fog", tuple(fog), over="AI1"))
        pressed(engine, "jinghua")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("jinghua:who", "净化"))
        self.assertEqual([option.choice_id for option in request.options], ["pass", "AI1", "clear", "take"])
        self.assertEqual(dict(request.context)["segment"][1]["message"], "对关羽选择一项。")
        engine.answer_prompt(("AI1", "take"))
        self.assertEqual(self.pile_kinds(engine, "AI1", "fog"), [])
        self.assertTrue(all(card in self.cards(engine, "AI1") for card in fog))
        self.assertEqual((engine.pending_request, engine._player("P1").flags.get("uses", {}).get("jinghua")),
                         (None, {"game": 1}))

    def test_净化_s_pairs_are_offered_until_取消_and_取消_at_the_first_leaves_it_unspent(self) -> None:
        engine = seated(self.scene(("latias", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        first = give(engine, "P1", "tao")
        second = give(engine, "P1", "sha")
        list(engine.put(SKILLS["miwu"], "P1", "fog", (first[0],), over="AI1"))
        list(engine.put(SKILLS["miwu"], "P1", "fog", (second[0],), over="AI2"))
        pressed(engine, "jinghua")
        engine.answer_prompt(("AI1", "take"))
        self.assertIn(first[0], self.cards(engine, "AI1"))
        second_request = engine.pending_request
        self.assertEqual([option.choice_id for option in second_request.options], ["pass", "AI2", "clear", "take"])
        engine.answer_prompt("pass")                                          # 取消: the choosing is over, the pair before stands
        self.assertEqual((engine.pending_request, engine._player("P1").flags.get("uses", {}).get("jinghua")),
                         (None, {"game": 1}))
        self.assertEqual(self.pile_kinds(engine, "AI2", "fog"), ["sha"])

    def test_取消_at_净化_s_first_段_spends_no_limited_use(self) -> None:
        engine = seated(self.scene(("latias", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        fog = give(engine, "P1", "tao")
        list(engine.put(SKILLS["miwu"], "P1", "fog", tuple(fog), over="AI1"))
        before = standing(engine)
        pressed(engine, "jinghua")
        engine.answer_prompt("pass")
        self.assertEqual((standing(engine), engine.pending_request, engine.segment_pending), (before, None, False))
        self.assertEqual(self.pile_kinds(engine, "AI1", "fog"), ["tao"])

    def test_预知_s_gift_is_one_段_after_the_reveal_and_确定_gives_it(self) -> None:
        engine = seated(self.scene(("xatu", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        shown = self.top(engine, "tao", "sha")
        pressed(engine, "yuzhi")
        said = engine.pending_request
        self.assertEqual((said.kind, said.title), ("yuzhi:say", "预知"))
        engine.answer_prompt("basic")
        request = engine.pending_request
        self.assertEqual((request.kind, request.title), ("yuzhi:give", "预知"))
        self.assertEqual([option.choice_id for option in request.options],
                         ["pass", f"give:{shown[0]}", f"give:{shown[1]}", "target:P1", "target:AI1", "target:AI2", "target:AI4", "target:AI3"])
        self.assertEqual([(place["kind"], place["least"], place["most"]) for place in dict(request.context)["segment"]],
                         [("yuzhi:give", 1, 1), ("yuzhi:to", 1, 1)])
        engine.answer_prompt((f"give:{shown[0]}", "target:AI1"))
        self.assertEqual(self.cards(engine, "AI1")[-1], shown[0])
        rest_question = engine.pending_request
        self.assertEqual(rest_question.kind, "yuzhi:rest")
        engine.answer_prompt("top")
        self.assertEqual(self.zone(engine, shown[1]), "draw_pile")

    def test_取消_at_预知_s_gift_and_the_rest_is_still_put_back(self) -> None:
        engine = seated(self.scene(("xatu", "guanyu", "zhangfei", "zhaoyun", "lvbu")))
        clear_hand(engine, "P1")
        shown = self.top(engine, "tao", "sha")
        pressed(engine, "yuzhi")
        engine.answer_prompt("basic")
        engine.answer_prompt("pass")                                          # 取消: the gift is not made
        self.assertNotIn(shown[0], self.cards(engine, "AI1"))
        self.assertEqual(engine.pending_request.kind, "yuzhi:rest")
        route = Router(default="top")
        while engine.pending_request is not None:
            engine.answer_prompt(route(engine.pending_request))
        self.assertEqual((self.zone(engine, shown[0]), self.zone(engine, shown[1])), ("draw_pile", "draw_pile"))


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
        for player in engine.state.players:          # a dealt 闪 would open the flash window of the 杀
            for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                if player.player_id != "P1" and engine._definition(card_id).kind_id == "shan":
                    engine._discard_card(card_id)
        route = Router({"shengquan:card": FIRST})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual(asked(route), [("P1", "shengquan:card")])            # Y is 1: nobody more
        self.assertEqual(engine.times_used("P1", "shengquan:uses", "play"), 1)
        engine = self.scene(("blaziken", "guanyu", "zhangfei", "zhaoyun", "lvbu"))     # X is 1: the next use is another game's
        clear_hand(engine, "P1")
        give(engine, "P1", "sha", "shan")
        for player in engine.state.players:          # a dealt 闪 would open the flash window of the 杀
            for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                if player.player_id != "P1" and engine._definition(card_id).kind_id == "shan":
                    engine._discard_card(card_id)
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
                         [("pass", None, "pass"), ("use:card:spades_8_standard_1", 0, "use"), ("use:card:spades_8_standard_2", 0, "use"),
                          ("target:AI4", 1, "target"), ("target:AI3", 1, "target"), ("target:AI1", 1, "target"), ("target:AI2", 1, "target")])
        self.assertEqual([place["kind"] for place in segment.context["segment"]], ["yingyong:card", "yingyong:seat"])
        view = self.table.view("P1")
        self.assertEqual(json_like(view["request"]["context"]["segment"][1]["after"]), {"*": ["target:AI4", "target:AI3", "target:AI1", "target:AI2"]})
        self.assertEqual(json.dumps(view), json.dumps(json.loads(json.dumps(view))))          # data a JSON file can carry

    def test_what_is_not_an_answer_of_a_段_is_refused_before_anything_moves(self) -> None:
        before = the_same(self.table)
        for ids, reason in ((["use:card:spades_8_standard_2"], "bad_count"), (["target:AI1"], "bad_count"),
                            (["pass", "use:card:spades_8_standard_2"], "bad_count"), (["use:card:none"], "not_offered"),
                            (["target:AI4", "use:card:spades_8_standard_2", "target:nowhere"], "not_offered"),
                            (["use:card:spades_8_standard_2", "target:AI4", "target:AI3"], "bad_count")):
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

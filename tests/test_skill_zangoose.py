"""The skill of 猫鼬斩 (zangoose): 撕裂, and what the card it marks is to its holder."""

from __future__ import annotations

from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.ai import StrategicAI, make_personality_profile
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.data.modes import Difficulty, Identity

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, drive, option

DUEL = ("zangoose", "caocao")


class SilieTests(SkillCase):
    def cut(self, engine, card_id: str, *, declined: bool = False) -> Router:
        route = Router({"silie:cut": PASS} if declined else {"silie:cut": lambda r: option(r, value=card_id)})
        self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
        return route

    def test_a_sha_damage_cuts_one_card_of_the_target(self) -> None:
        engine = self.scene(DUEL)
        tao = self.give(engine, "AI1", "tao")[0]
        mark = len(self.texts(engine))
        route = self.cut(engine, tao)
        self.assertEqual(self.asked(route), [("P1", "silie:cut")])
        self.assertEqual(self.lines(engine, mark), [
            "曹操受到猫鼬斩造成的1点杀伤害，体力降至3。",
            "猫鼬斩发动撕裂，【桃】（hearts:4）获得【切裂】。",
        ])
        self.assertEqual(engine.flag("AI1", "cut_card"), tao)

    def test_an_equipment_card_can_be_the_cut_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")
        crossbow = self.equip(engine, "AI1", "crossbow")[0]
        mark = len(self.texts(engine))
        self.cut(engine, crossbow)
        self.assertEqual(self.lines(engine, mark), [
            "曹操受到猫鼬斩造成的1点杀伤害，体力降至3。",
            "猫鼬斩发动撕裂，【诸葛连弩】（clubs:A）获得【切裂】。",
        ])
        self.assertEqual(engine.flag("AI1", "cut_card"), crossbow)

    def test_a_second_cut_on_the_same_holder_is_not_asked(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        first = self.cut(engine, self.cards(engine, "AI1")[0])
        self.assertEqual([kind for _, kind in self.asked(first)], ["silie:cut"])
        mark = len(self.texts(engine))
        second = Router()
        self.harm(engine, "P1", "AI1", 1, second, kind=DamageKind.KILL)
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点杀伤害，体力降至2。"])
        self.assertEqual(self.asked(second), [])

    def test_a_skill_damage_is_no_sha(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"silie:cut": FIRST})
        self.harm(engine, "P1", "AI1", 1, route)
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点技能伤害，体力降至3。"])
        self.assertEqual(self.asked(route), [])
        self.assertFalse(engine.flag("AI1", "cut_card"))

    def test_saying_no_cuts_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = self.cut(engine, self.cards(engine, "AI1")[0], declined=True)
        self.assertEqual(self.asked(route), [("P1", "silie:cut")])
        self.assertEqual(self.lines(engine, mark), ["曹操受到猫鼬斩造成的1点杀伤害，体力降至3。"])
        self.assertFalse(engine.flag("AI1", "cut_card"))


class CutCardTests(SkillCase):
    """A card marked 切裂 stays with its holder while it lives (``_move`` keeps it): so it is not offered where the
    holder would play it, answer with it, pay with it, throw it away or give it.  Until 2026-12-16 every window that
    takes a card of the hand offered it: a cut 闪 answered every 杀, a cut 桃 brought its dying holder back for ever,
    and a cut 无懈可击 was used in one window for ever (PENDING 87)."""

    def mark(self, engine, player_id: str, card_id: str) -> None:
        engine.set_flag(player_id, "cut_card", card_id)

    def offered(self, route: Router) -> list[tuple[str, list[str]]]:
        """What each prompt of the route offered: its kind and the ids of its options."""
        return [(request.kind, [item.choice_id for item in request.options]) for request in route.asked]

    def test_a_cut_flash_is_not_answered_to_a_sha(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        flash = self.give(engine, "AI1", "shan")[0]
        self.mark(engine, "AI1", flash)
        self.give(engine, "P1", "sha")
        route = Router()
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.offered(route), [("jianxiong", ["take", "pass"])])
        self.assertEqual(self.cards(engine, "AI1"), [flash])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到猫鼬斩造成的1点杀伤害，体力降至3。",
        ])

    def test_a_cut_peach_is_not_offered_to_its_dying_holder(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        peach = self.give(engine, "AI1", "tao")[0]
        self.mark(engine, "AI1", peach)
        self.give(engine, "P1", "sha")
        engine._player("AI1").hp = 1
        route = Router()
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(route.asked, [])
        self.assertFalse(engine._player("AI1").alive)
        self.assertEqual(engine.state.result, "player_side_win")

    def test_a_cut_negate_is_not_offered_in_the_window(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        negate = self.give(engine, "AI1", "negate")[0]
        self.mark(engine, "AI1", negate)
        self.give(engine, "P1", "draw_two")
        route = Router()
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:draw_two", route))
        self.assertEqual(route.asked, [])
        self.assertEqual(self.cards(engine, "AI1"), [negate])
        self.assertEqual(len(self.cards(engine, "P1")), 2)
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【无中生有】。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
        ])

    def test_a_cut_sha_is_not_offered_for_a_duel(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        kill = self.give(engine, "AI1", "sha")[0]
        self.mark(engine, "AI1", kill)
        self.give(engine, "P1", "duel")
        route = Router({"AI1:jianxiong": PASS})
        self.assertTrue(self.play(engine, "play:duel", route))
        self.assertEqual([kind for _, kind in self.asked(route)], ["jianxiong"])
        self.assertEqual(self.cards(engine, "AI1"), [kill])
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_wusheng_and_longdan_do_not_take_the_cut_card(self) -> None:
        for hero, kind, skill in (("guanyu", "tao", "wusheng"), ("zhaoyun", "shan", "longdan")):
            with self.subTest(hero=hero):
                engine = self.scene(("caocao", hero))
                self.clear_hand(engine, "P1", "AI1")
                cut = self.give(engine, "AI1", kind)[0]
                self.mark(engine, "AI1", cut)
                self.it_is_the_turn_of(engine, "AI1")
                self.assertEqual(engine.available_actions("AI1"), ())
                whole = self.give(engine, "AI1", kind)[0]
                with_skill = [action.action_id for action in engine.available_actions("AI1") if action.intent.skill_id]
                self.assertEqual(with_skill, [f"skill:{skill}:{whole}:P1"])

    def test_zhiheng_is_not_started_for_a_cut_card_alone_and_is_not_paid_with_it(self) -> None:
        engine = self.scene(("caocao", "sunquan"))
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "AI1", "tao")[0]
        self.mark(engine, "AI1", cut)
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(engine.available_actions("AI1"), ())
        other = self.give(engine, "AI1", "sha")[0]
        route = Router({"zhiheng_cards": lambda request: option(request, value=other)})
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "skill:zhiheng", route, seat="AI1"))
        self.assertEqual(self.offered(route), [("zhiheng_cards", [f"discard:{other}"])])
        self.assertIn(cut, self.cards(engine, "AI1"))
        self.assertEqual(engine.flag("AI1", "cut_card"), cut)
        self.assertEqual(self.lines(engine, mark), ["孙权发动制衡，弃置1张牌（【杀】）并摸牌。"])

    def test_rende_is_not_started_for_a_cut_card_alone_and_does_not_give_it(self) -> None:
        engine = self.scene(("caocao", "liubei"))
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "AI1", "tao")[0]
        self.mark(engine, "AI1", cut)
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(engine.available_actions("AI1"), ())
        other = self.give(engine, "AI1", "sha")[0]
        route = Router({"rende_cards": lambda request: option(request, value=other)})
        self.assertTrue(self.play(engine, "skill:rende", route, seat="AI1"))
        self.assertEqual(self.offered(route), [("rende_cards", [f"rende:{other}"])])
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])

    def test_a_skill_asking_for_its_holder_s_cards_is_not_offered_the_cut_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        cut, other, third = (*self.give(engine, "AI1", "tao", "sha"), self.give(engine, "AI1", "shan")[0])
        self.mark(engine, "AI1", cut)
        cases = (
            ((cut, other), {}, (other,)),
            ((cut,), {}, ()),
            ((cut, other), {"least": 2}, ()),
            ((cut, other, third), {"least": 2}, (other, third)),
        )
        for cards, flags, expected in cases:
            with self.subTest(cards=len(cards), **flags):
                route = Router()
                chosen = self.drive(engine, engine.ask_cards("AI1", "probe:cards", "t", "m", cards, category="discard", pick="least", **flags), route)
                self.assertEqual(chosen, expected)
                self.assertEqual([request.kind for request in route.asked], ["probe:cards"] * bool(expected))
                for request in route.asked:
                    self.assertNotIn(f"discard:{cut}", [item.choice_id for item in request.options])

    def test_lijian_qingnang_and_jieyin_are_not_started_for_a_cut_card_alone(self) -> None:
        for hero, third, skill in (("diaochan", "guanyu", "lijian"), ("huatuo", "caocao", "qingnang"), ("sunshangxiang", "caocao", "jieyin")):
            with self.subTest(hero=hero):
                engine = self.scene(("caocao", hero, third), mode="two_heroes")
                self.clear_hand(engine, "P1", "AI1", "AI2")
                engine._player("P1").hp -= 1                  # wounded: someone for 青囊 and 结姻 to heal
                for where in ("hand", "equipment"):
                    with self.subTest(where=where):
                        engine.set_flag("AI1", "cut_card", None)       # the card of the case before may go back
                        self.clear_hand(engine, "AI1")
                        cut = (self.give if where == "hand" else self.equip)(engine, "AI1", "sha" if where == "hand" else "jueying")[0]
                        self.mark(engine, "AI1", cut)
                        self.it_is_the_turn_of(engine, "AI1")
                        self.assertEqual([action.action_id for action in engine.available_actions("AI1") if action.intent.skill_id == skill], [])

    def test_lijian_qingnang_and_jieyin_are_not_paid_with_the_cut_card(self) -> None:
        engine = self.scene(("caocao", "diaochan", "guanyu"), mode="two_heroes")
        self.clear_hand(engine, "P1", "AI1", "AI2")
        cut, whole = self.give(engine, "AI1", "sha", "duel")
        self.mark(engine, "AI1", cut)
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual([action.action_id for action in engine.available_actions("AI1") if action.intent.skill_id == "lijian"],
                         [f"skill:lijian:{whole}:P1:AI2"])
        for hero, third, skill, more in (("huatuo", "caocao", "qingnang", 1), ("sunshangxiang", "caocao", "jieyin", 2)):
            with self.subTest(hero=hero):
                engine = self.scene(("caocao", hero, third), mode="two_heroes")
                self.clear_hand(engine, "P1", "AI1", "AI2")
                engine._player("P1").hp -= 1
                cut, *rest = self.give(engine, "AI1", "sha", *(["shan"] * more))
                self.mark(engine, "AI1", cut)
                self.it_is_the_turn_of(engine, "AI1")
                route = Router({f"{skill}_cost": lambda request: tuple(item.choice_id for item in request.options)})
                mark = len(self.texts(engine))
                self.assertTrue(self.play(engine, f"skill:{skill}:P1", route, seat="AI1"))
                self.assertEqual(self.offered(route), [(f"{skill}_cost", [*map("discard:{}".format, rest)])])
                self.assertIn(cut, self.cards(engine, "AI1"))

    def test_the_serpent_spear_is_not_offered_for_one_card_and_a_cut_one_and_is_not_paid_with_it(self) -> None:
        for more in (1, 2):
            with self.subTest(more=more):
                engine = self.scene(DUEL)
                self.clear_hand(engine, "P1", "AI1")
                self.equip(engine, "AI1", "serpent_spear")
                cut, *rest = self.give(engine, "AI1", "shan", *(["shan"] * more))
                self.mark(engine, "AI1", cut)
                self.give(engine, "P1", "duel")
                route = Router({"AI1:duel_kill": "serpent_spear",
                                "AI1:serpent_spear_cost": lambda request: tuple(item.choice_id for item in request.options)})
                self.assertTrue(self.play(engine, "play:duel", route))
                asked = [("duel_kill", ["pass", "serpent_spear"]), ("serpent_spear_cost", [*map("cost:{}".format, rest)])] if more == 2 else []
                self.assertEqual([(kind, options) for kind, options in self.offered(route) if kind != "jianxiong"], asked)
                self.assertIn(cut, self.cards(engine, "AI1"))

    def lord_at_the_first_seat(self, engine) -> None:
        """P1 is the lord, and the seats stand in their order round the table (AI4 is next to P1)."""
        engine._player("P1").identity = Identity.LORD.value
        engine._player("P1").identity_public = True
        engine.state.players.sort(key=lambda player: (player.player_id != "P1", player.player_id))
        for index, player in enumerate(engine.state.players):
            player.seat_index = index

    def hujia_table(self, flashes: int):
        """The lord 曹操 at P1 is attacked by 张飞 (AI4); 甄姬 (AI1), the one of 魏 beside him, holds ``flashes``
        闪 of which the first is marked 切裂.  The lord's answer to the prompt of 闪 is the first of ``rules``."""
        engine = self.scene(("caocao", "zhenji", "guanyu", "lvbu", "zhangfei"))
        self.lord_at_the_first_seat(engine)
        self.clear_hand(engine, "P1", "AI1", "AI2", "AI3", "AI4")
        held = list(self.give(engine, "AI1", *(["shan"] * flashes)))
        self.mark(engine, "AI1", held[0])
        self.give(engine, "AI4", "sha")
        self.it_is_the_turn_of(engine, "AI4")
        return engine, held

    def test_hujia_is_not_answered_with_a_cut_flash(self) -> None:
        """The lord may always call for the guard -- he cannot see the hands of the others --, but a 闪 marked 切裂
        is not provided: nobody is asked, and the lord is told that nobody provided one."""
        engine, (cut,) = self.hujia_table(1)
        self.assertEqual(engine._hujia_providers("P1"), ())
        route = Router({"P1:flash": "hujia"})
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:kill:" + self.cards(engine, "AI4")[0] + ":P1", route, seat="AI4"))
        self.assertEqual([(seat, kind) for seat, kind in self.asked(route)], [("P1", "flash"), ("P1", "jianxiong")])
        self.assertEqual(self.lines(engine, mark), [
            "张飞使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "护驾无人提供【闪】。",
            "曹操受到张飞造成的1点杀伤害，体力降至3。",
        ])
        self.assertEqual(self.cards(engine, "AI1"), [cut])

    def test_hujia_is_answered_with_the_free_flash_beside_the_cut_one(self) -> None:
        engine, (cut, free) = self.hujia_table(2)
        self.assertEqual([player.player_id for player in engine._hujia_providers("P1")], ["AI1"])
        route = Router({"P1:flash": "hujia", "AI1:hujia": "flash:" + free})
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:kill:" + self.cards(engine, "AI4")[0] + ":P1", route, seat="AI4"))
        self.assertEqual(self.offered(route), [("flash", ["pass", "hujia"]), ("hujia", ["pass", "flash:" + free])])
        self.assertEqual(self.lines(engine, mark), [
            "张飞使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "甄姬提供【闪】；该闪视为曹操使用或打出。",
        ])
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertEqual(self.cards(engine, "AI1"), [cut])

    def test_jijiang_is_not_answered_with_a_cut_sha(self) -> None:
        engine = self.scene(("liubei", "caocao", "guanyu", "zhenji", "zhangfei"))
        engine._player("P1").identity = Identity.LORD.value
        engine._player("P1").identity_public = True
        self.clear_hand(engine, "P1", "AI1", "AI2", "AI3", "AI4")
        self.give(engine, "AI2", "negate", "negate")
        cut = self.give(engine, "AI2", "sha")[0]
        self.mark(engine, "AI2", cut)
        route = Router()
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "skill:jijiang", route))
        self.assertEqual([(seat, kind) for seat, kind in self.asked(route) if kind == "jijiang"], [])
        self.assertEqual(self.cards(engine, "AI2")[-1], cut)
        self.assertEqual(sum("无人提供" in line for line in self.lines(engine, mark)), 1)

    def test_fanjian_does_not_show_the_cut_card(self) -> None:
        """The card shown is taken at random: over six deals it is never the marked one."""
        for seed in range(20261211, 20261217):
            with self.subTest(seed=seed):
                engine = self.scene(("caocao", "zhouyu"), seed=seed)
                self.clear_hand(engine, "P1", "AI1")
                cut, whole = self.give(engine, "AI1", "sha", "duel")
                self.mark(engine, "AI1", cut)
                self.it_is_the_turn_of(engine, "AI1")
                route = Router({"P1:fan_jian_suit": FIRST})
                mark = len(self.texts(engine))
                self.assertTrue(self.play(engine, "skill:fanjian", route, seat="AI1"))
                self.assertEqual(self.asked(route), [("P1", "fan_jian_suit")])
                self.assertIn(f"周瑜反间展示【{CARD_KIND_BY_ID['duel'].name}】", "".join(self.lines(engine, mark)))
                self.assertEqual(self.zone(engine, cut), "AI1.hand")

    def test_ganglie_does_not_let_the_source_pay_two_cards_of_which_one_is_cut(self) -> None:
        for more in (1, 2):
            with self.subTest(more=more):
                engine = self.scene(("zangoose", "xiahoudun"))
                self.clear_hand(engine, "P1", "AI1")
                kill, cut, *rest = self.give(engine, "P1", "sha", "sha", *(["shan"] * more))
                self.mark(engine, "P1", cut)
                self.top(engine, "sha", suit="spades")             # the judgement of 刚烈 is black
                route = Router({"AI1:ganglie_trigger": YES, "P1:ganglie": "damage"})
                self.assertTrue(self.play(engine, "play:kill:" + kill + ":AI1", route))
                self.assertEqual(self.asked(route), [("AI1", "ganglie_trigger")] + [("P1", "ganglie")] * (more == 2))
                self.assertEqual(self.offered(route)[1:], [("ganglie", ["damage", *map("discard:{}".format, rest)])] * (more == 2))
                self.assertEqual(self.hp(engine, "P1"), 3)
                self.assertIn(cut, self.cards(engine, "P1"))

    def asked(self, route: Router) -> list[tuple[str, str]]:
        """What a route was asked, as (seat, kind of prompt)."""
        return [(request.player_id, request.kind) for request in route.asked]

    def test_no_skill_of_the_play_phase_takes_the_cut_card(self) -> None:
        """武圣, 龙胆, 奇袭 and 国色 by a card of the hand, 制衡 by one of the equipment (the deck has one of each
        horse: the whole one is another)."""
        for hero, where, kind, suit, with_whole, whole_kind in (
            ("guanyu", "hand", "tao", None, "skill:wusheng:{whole}:P1", None),
            ("zhaoyun", "hand", "shan", None, "skill:longdan:{whole}:P1", None),
            ("ganning", "hand", "sha", "spades", "skill:qixi:{whole}:P1", None),
            ("daqiao", "hand", "sha", "diamonds", "skill:guose:{whole}:P1", None),
            ("sunquan", "equipment", "zhuahuangfeidian", None, "skill:zhiheng:choose", "jueying"),
        ):
            with self.subTest(hero=hero, where=where):
                engine = self.scene(("caocao", hero))
                self.clear_hand(engine, "P1", "AI1")
                self.give(engine, "P1", "shan")
                put = self.give if where == "hand" else self.equip
                cut = put(engine, "AI1", kind, suit=suit)[0]
                self.mark(engine, "AI1", cut)
                self.it_is_the_turn_of(engine, "AI1")
                self.assertEqual([action.action_id for action in engine.available_actions("AI1") if action.intent.skill_id], [])
                whole = put(engine, "AI1", whole_kind or kind, suit=suit)[0]
                self.assertEqual([action.action_id for action in engine.available_actions("AI1") if action.intent.skill_id],
                                 [with_whole.format(whole=whole)])
                self.assertFalse(engine.is_legal_intent(
                    ActionIntent("AI1", skill_id=with_whole.split(":")[1], cost_card_ids=(cut,), target_ids=("P1",))))

    def test_the_qinglong_blade_does_not_follow_up_with_a_cut_sha(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.equip(engine, "AI1", "qinglong_blade")
        _first, cut = self.give(engine, "AI1", "sha", "sha")
        self.mark(engine, "AI1", cut)
        self.give(engine, "P1", "shan")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"P1:flash": FIRST})
        self.assertTrue(self.play(engine, "play:kill", route, seat="AI1"))
        self.assertEqual(self.asked(route), [("P1", "flash")])
        self.assertEqual(self.cards(engine, "AI1"), [cut])
        self.assertEqual(self.hp(engine, "P1"), 4)

    def test_the_qinglong_blade_is_not_paid_two_cards_of_which_one_is_cut_for_the_spear(self) -> None:
        """The spear's way to pay under the 青龙偃月刀: one weapon is the other's by 欺诈 (here lent by hand)."""
        for more in (1, 2):
            with self.subTest(more=more):
                engine = self.scene(DUEL)
                self.clear_hand(engine, "P1", "AI1")
                self.equip(engine, "AI1", "qinglong_blade")
                _first, cut, *rest = self.give(engine, "AI1", "sha", "sha", *(["shan"] * more))
                self.mark(engine, "AI1", cut)
                engine._lent["AI1"] = "serpent_spear"
                flash = self.give(engine, "P1", "shan")[0]
                self.it_is_the_turn_of(engine, "AI1")
                route = Router({"P1:flash": FIRST, "AI1:qinglong_followup": "continue:serpent_spear",
                                "AI1:serpent_spear_cost": lambda request: tuple(item.choice_id for item in request.options)})
                self.assertTrue(self.play(engine, "play:kill", route, seat="AI1"))
                asked = [("qinglong_followup", ["stop", "continue:serpent_spear"]),
                         ("serpent_spear_cost", [*map("cost:{}".format, rest)])] if more == 2 else []
                self.assertEqual([(kind, options) for kind, options in self.offered(route) if kind != "jianxiong"],
                                 [("flash", ["pass", f"flash:{flash}"])] + asked)
                self.assertIn(cut, self.cards(engine, "AI1"))

    def test_the_axe_is_not_paid_with_a_cut_card(self) -> None:
        """One free card is not two; with two, they are the costs offered; a card of the equipment marked 切裂 is no
        cost either."""
        for where, more, asked in (("hand", 1, False), ("hand", 2, True), ("equipment", 2, True)):
            with self.subTest(where=where, more=more):
                engine = self.scene(DUEL)
                self.clear_hand(engine, "P1", "AI1")
                self.equip(engine, "AI1", "axe")
                _kill, *rest = self.give(engine, "AI1", "sha", *(["shan"] * more))
                cut = self.give(engine, "AI1", "sha")[0] if where == "hand" else self.equip(engine, "AI1", "jueying")[0]
                self.mark(engine, "AI1", cut)
                self.give(engine, "P1", "shan")
                self.it_is_the_turn_of(engine, "AI1")
                route = Router({"P1:flash": FIRST, "AI1:axe_payment": PASS})
                self.assertTrue(self.play(engine, "play:kill", route, seat="AI1"))
                self.assertEqual(self.offered(route)[0][0], "flash")
                self.assertEqual(self.offered(route)[1:], [("axe_payment", ["pass", *map("discard:{}".format, rest)])] * asked)
                self.assertEqual(self.zone(engine, cut), "AI1.hand" if where == "hand" else "AI1.equipment")

    def test_jijiu_does_not_bring_anyone_back_with_a_cut_card(self) -> None:
        engine = self.scene(("guanyu", "huatuo", "caocao"), mode="two_heroes")
        engine._player("AI2").identity = "landlord"   # the deal is random; a dying landlord brings no compensation
        engine._player("AI2").identity_public = True
        self.clear_hand(engine, "P1", "AI1", "AI2")
        cut = self.give(engine, "AI1", "sha", suit="hearts")[0]
        self.mark(engine, "AI1", cut)
        self.give(engine, "P1", "sha")
        engine._player("AI2").hp = 1
        route = Router()
        self.assertTrue(self.play(engine, "play:kill:" + self.cards(engine, "P1")[0] + ":AI2", route))
        self.assertEqual(route.asked, [])
        self.assertFalse(engine._player("AI2").alive)

    def test_guicai_is_not_offered_for_a_cut_card_alone_and_not_with_it(self) -> None:
        engine = self.scene(("caocao", "simayi"))
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "AI1", "sha")[0]
        self.mark(engine, "AI1", cut)
        route = Router()
        self.drive(engine, engine._judge("P1", "probe"), route)
        self.assertEqual(route.asked, [])
        whole = self.give(engine, "AI1", "shan")[0]
        route = Router({"guicai": PASS})
        self.drive(engine, engine._judge("P1", "probe"), route)
        self.assertEqual(self.offered(route), [("guicai", ["pass", f"replace:{whole}"])])

    def test_liuli_does_not_throw_away_a_cut_card(self) -> None:
        engine = self.scene(("caocao", "daqiao", "guanyu"), mode="two_heroes")
        self.clear_hand(engine, "P1", "AI1", "AI2")
        cut = self.give(engine, "AI1", "shan")[0]
        self.mark(engine, "AI1", cut)
        self.give(engine, "P1", "sha")
        route = Router()
        self.assertTrue(self.play(engine, "play:kill:" + self.cards(engine, "P1")[0] + ":AI1", route))
        self.assertEqual(route.asked, [])
        self.assertEqual(self.cards(engine, "AI1"), [cut])
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_the_double_swords_do_not_ask_for_a_cut_card(self) -> None:
        engine = self.scene(("guanyu", "daqiao"))
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "AI1", "shan")[0]
        self.mark(engine, "AI1", cut)
        self.equip(engine, "P1", "double_swords")
        self.give(engine, "P1", "sha")
        route = Router({"P1:double_swords": YES})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("P1", "double_swords")])
        self.assertEqual(self.cards(engine, "AI1"), [cut])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(len(self.cards(engine, "P1")), 1)

    def test_the_game_that_went_on_for_forever_comes_to_an_end(self) -> None:
        """The arena's game of 2026-12-16: 猫鼬斩 cut the 无懈可击 of 司马懿, who was then asked in one window for
        ever (20,000 times in three seconds)."""
        roster = resolve_roster(mode_id="five_player_identity", player_hero_id="mudsdale", seed=20261872,
                                player_identity=Identity.TURNCOAT, hero_pool="all")
        state = create_match(roster, human_player_ids=frozenset())
        asked = []

        class Counted:
            def __init__(self, inner: StrategicAI) -> None:
                self.inner = inner

            def choose_action(self, view, actions):
                return self.inner.choose_action(view, actions)

            def choose_option(self, view, request):
                asked.append(request.kind)
                if len(asked) > 5000:
                    raise AssertionError("the game went on asking: " + ", ".join(asked[-6:]))
                return self.inner.choose_option(view, request)

        policies = {player.player_id: Counted(StrategicAI(
            difficulty=Difficulty.HARD if player.player_id == "P1" else Difficulty.MEDIUM,
            personality=make_personality_profile(player.hero_id, roster.seed))) for player in state.players}
        engine = GameEngine(state, ai_by_player=policies, auto_turn_limit=300)
        engine.start()
        while not engine.finished and engine.spectator_waiting:
            engine.continue_spectator(fast_forward=True)
        self.assertTrue(engine.finished)
        self.assertEqual(engine.ai_issues, [])
        # it ends by the rules and a side has won -- which side is the computer's play, not the rule (the lord's side until
        # #28; the rebels' since #29, whose skills of the standard heroes 司马懿 plays by at this table)
        self.assertEqual(engine.state.end_reason, "normal")
        self.assertIn(engine.state.result, {"lord_side_win", "rebel_side_win", "turncoat_side_win"})
        self.assertLess(state.turn_number, 300)             # by the rules, not by the limit of turns (the 45th until #27, the 33rd until #28, the 20th since #29)

    def test_dismantle_and_steal_do_not_name_the_cut_card_of_another_player(self) -> None:
        """What another player may discard or take (过河拆桥, 顺手牵羊) leaves the marked card out: a holder whose only
        card it is is no target; beside a free one, the free one alone is taken."""
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick = self.give(engine, "P1", "dismantle")[0]
        cut = self.give(engine, "AI1", "sha")[0]
        self.mark(engine, "AI1", cut)
        self.assertEqual((engine._has_interactable_card("AI1"), engine.card_targets("P1", "dismantle", trick)), (False, ()))
        route = Router()
        self.assertFalse(self.play(engine, "play:dismantle:" + trick + ":AI1", route))
        self.assertEqual((route.asked, self.kinds(engine, "AI1")), ([], ["sha"]))
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick = self.give(engine, "P1", "dismantle")[0]
        cut, free = self.give(engine, "AI1", "sha", "tao")
        self.mark(engine, "AI1", cut)
        mark = len(self.texts(engine))
        route = Router()
        self.assertTrue(self.play(engine, "play:dismantle:" + trick + ":AI1", route))
        self.assertEqual(self.offered(route), [("dismantle_area", ["hand"])])
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【过河拆桥】。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "过河拆桥弃置曹操的【桃】。",
        ])
        self.assertEqual((self.kinds(engine, "AI1"), self.cards(engine, "P1")), (["sha"], []))
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick = self.give(engine, "P1", "dismantle")[0]
        cut_worn, crossbow = self.equip(engine, "AI1", "jueying", "crossbow")
        self.mark(engine, "AI1", cut_worn)
        mark = len(self.texts(engine))
        route = Router()
        self.assertTrue(self.play(engine, "play:dismantle:" + trick + ":AI1", route))
        self.assertEqual(self.offered(route), [("dismantle_area", ["equipment"])])
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【过河拆桥】。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "过河拆桥弃置曹操的【诸葛连弩】。",
        ])
        self.assertEqual((self.cards(engine, "AI1", equipment=True), self.zone(engine, crossbow)), ([cut_worn], "discard_pile"))
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        trick = self.give(engine, "P1", "steal")[0]
        cut, free = self.give(engine, "AI1", "tao", "sha")
        self.mark(engine, "AI1", cut)
        mark = len(self.texts(engine))
        route = Router()
        self.assertTrue(self.play(engine, "play:steal:" + trick + ":AI1", route))
        self.assertEqual(self.offered(route), [("steal_area", ["hand"])])
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【顺手牵羊】。",
            "无懈响应链结束，当前目标的锦囊效果生效。",
            "顺手牵羊取得曹操的一张隐藏手牌。",
        ])
        self.assertEqual((self.kinds(engine, "AI1"), self.kinds(engine, "P1")), (["tao"], ["sha"]))

    def test_the_frost_sword_discards_no_cut_card(self) -> None:
        for cards, asked, vigour, lines in (
            (1, [("jianxiong", ["take", "pass"])], 3, ["曹操受到猫鼬斩造成的1点杀伤害，体力降至3。"]),
            (2, [("frost_sword", ["yes", "pass"])], 4, ["寒冰剑防止本次伤害，按顺序弃置：【桃】。"]),
        ):
            with self.subTest(cards=cards):
                engine = self.scene(DUEL)
                self.clear_hand(engine, "P1", "AI1")
                self.equip(engine, "P1", "frost_sword")
                kill = self.give(engine, "P1", "sha")[0]
                cut, *rest = self.give(engine, "AI1", *(["sha"] + ["tao"] * (cards - 1)))
                self.mark(engine, "AI1", cut)
                mark = len(self.texts(engine))
                route = Router({"frost_sword": YES})
                self.assertTrue(self.play(engine, "play:kill:" + kill + ":AI1", route))
                self.assertEqual(self.offered(route), asked)
                self.assertEqual(self.lines(engine, mark), ["猫鼬斩使用【杀】。", "【杀】已锁定曹操为实际目标。", *lines])
                self.assertEqual((self.kinds(engine, "AI1"), self.hp(engine, "AI1")), (["sha"], vigour))
        engine = self.scene(DUEL)                     # the marked card is equipped: the hand's free card goes, the equipment area is not named
        self.clear_hand(engine, "P1", "AI1")
        self.equip(engine, "P1", "frost_sword")
        kill = self.give(engine, "P1", "sha")[0]
        cut_worn = self.equip(engine, "AI1", "jueying")[0]
        self.give(engine, "AI1", "tao")
        self.mark(engine, "AI1", cut_worn)
        mark = len(self.texts(engine))
        route = Router({"frost_sword": YES})
        self.assertTrue(self.play(engine, "play:kill:" + kill + ":AI1", route))
        self.assertEqual(self.offered(route), [("frost_sword", ["yes", "pass"])])
        self.assertEqual(self.lines(engine, mark), [
            "猫鼬斩使用【杀】。", "【杀】已锁定曹操为实际目标。", "寒冰剑防止本次伤害，按顺序弃置：【桃】。"])
        self.assertEqual((self.cards(engine, "AI1", equipment=True), self.hp(engine, "AI1")), ([cut_worn], 4))

    def test_the_raid_takes_no_cut_card(self) -> None:
        """突袭: the one whose only card is marked is no one to take from."""
        engine = self.scene(("zhangliao", "caocao", "guanyu"), mode="two_heroes",
                           seed=20261102)             # 张辽 no landlord: no 跋扈 line (the default seed lays him one since 2026-12-24)
        self.clear_hand(engine)
        cut = self.give(engine, "AI1", "tao")[0]
        self.mark(engine, "AI1", cut)
        free = self.give(engine, "AI2", "sha")[0]
        mark = len(self.texts(engine))
        route = Router({"tuxi": YES})
        drive(engine, engine._start_turn(engine._player("P1")), route)
        self.assertEqual([(request.player_id, kind, [item.choice_id for item in request.options])
                          for (seat, kind), request in zip(self.asked(route), route.asked)], [
            ("P1", "tuxi", ["yes", "pass"]), ("P1", "tuxi_targets", ["target:AI2"])])
        self.assertEqual(self.lines(engine, mark), ["张辽的回合开始。", "张辽发动突袭，从关羽处随机获得一张手牌。"])
        self.assertEqual([self.kinds(engine, seat) for seat in ("P1", "AI1", "AI2")], [["sha"], ["tao"], []])
        engine = self.scene(("zhangliao", "caocao"))
        self.clear_hand(engine)
        cut = self.give(engine, "AI1", "tao")[0]
        self.mark(engine, "AI1", cut)
        route = Router({"tuxi": YES})
        drive(engine, engine._start_turn(engine._player("P1")), route)
        self.assertEqual(route.asked, [])
        self.assertEqual((self.hand_count(engine, "P1"), self.kinds(engine, "AI1")), (2, ["tao"]))
        for cut_first in (True, False):                 # the card is taken at random: it is never the marked one
            with self.subTest(cut_first=cut_first):
                engine = self.scene(("zhangliao", "caocao", "guanyu"), mode="two_heroes", seed=20261102)
                self.clear_hand(engine)
                cut, free = self.give(engine, "AI2", *(("tao", "sha") if cut_first else ("sha", "tao")))
                if not cut_first:
                    cut, free = free, cut
                self.mark(engine, "AI2", cut)
                mark = len(self.texts(engine))
                route = Router({"tuxi": YES})
                drive(engine, engine._start_turn(engine._player("P1")), route)
                self.assertEqual([(request.player_id, kind, [item.choice_id for item in request.options])
                                  for (seat, kind), request in zip(self.asked(route), route.asked)], [
                    ("P1", "tuxi", ["yes", "pass"]), ("P1", "tuxi_targets", ["target:AI2"])])
                self.assertEqual(self.lines(engine, mark), ["张辽的回合开始。", "张辽发动突袭，从关羽处随机获得一张手牌。"])
                self.assertEqual([self.kinds(engine, seat) for seat in ("P1", "AI1", "AI2")], [["sha"], [], ["tao"]])
                self.assertEqual(engine.held("AI2"), (cut,))

    def test_the_feedback_takes_no_cut_card(self) -> None:
        """反馈: the marked equipment card is not offered, the marked one is not taken from the hand (the pick is at
        random: both orders of the hand are tried), and a source whose only card it is has nothing to take."""
        engine = self.scene(("caocao", "simayi"))
        self.clear_hand(engine, "P1", "AI1")
        first = self.give(engine, "P1", "sha")[0]
        cut, crossbow = self.equip(engine, "P1", "jueying", "crossbow")
        self.mark(engine, "P1", cut)
        mark = len(self.texts(engine))
        route = Router({"fankui": "take:" + crossbow})
        self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
        self.assertEqual(self.offered(route), [("fankui", ["pass", "take:" + crossbow, "take_random_hand"])])
        self.assertEqual(self.lines(engine, mark), ["司马懿受到曹操造成的1点杀伤害，体力降至2。", "司马懿发动反馈，取得曹操一件装备。"])
        self.assertEqual((engine.held("P1"), self.kinds(engine, "AI1"), self.hp(engine, "AI1")), ((first,), ["crossbow"], 2))
        for cut_first in (True, False):
            with self.subTest(cut_first=cut_first):
                engine = self.scene(("caocao", "simayi"))
                self.clear_hand(engine, "P1", "AI1")
                cut, free = self.give(engine, "P1", *(("tao", "sha") if cut_first else ("sha", "tao")))
                if not cut_first:
                    cut, free = free, cut
                self.mark(engine, "P1", cut)
                mark = len(self.texts(engine))
                route = Router({"fankui": "take_random_hand"})
                self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
                self.assertEqual(self.offered(route), [("fankui", ["pass", "take_random_hand"])])
                self.assertEqual(self.lines(engine, mark), ["司马懿受到曹操造成的1点杀伤害，体力降至2。", "司马懿发动反馈，随机取得曹操一张隐藏手牌。"])
                self.assertEqual((engine.held("P1"), self.kinds(engine, "AI1"), self.zone(engine, free)), ((cut,), ["sha"], "AI1.hand"))
        engine = self.scene(("caocao", "simayi"))        # the hand's only card is marked; a crossbow is equipped
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "P1", "tao")[0]
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.mark(engine, "P1", cut)
        mark = len(self.texts(engine))
        route = Router({"fankui": "take:" + crossbow})
        self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
        self.assertEqual(self.offered(route), [("fankui", ["pass", "take:" + crossbow])])
        self.assertEqual((engine.held("P1"), self.kinds(engine, "AI1")), ((cut,), ["crossbow"]))
        engine = self.scene(("caocao", "simayi"))        # the marked card is all the source has
        self.clear_hand(engine, "P1", "AI1")
        cut = self.give(engine, "P1", "tao")[0]
        self.mark(engine, "P1", cut)
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "P1", "AI1", 1, route, kind=DamageKind.KILL)
        self.assertEqual(route.asked, [])
        self.assertEqual(self.lines(engine, mark), ["司马懿受到曹操造成的1点杀伤害，体力降至2。"])
        self.assertEqual((engine.held("P1"), self.cards(engine, "AI1")), ((cut,), []))

    def test_the_kirin_bow_discards_no_cut_horse(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1", "AI1")
        self.equip(engine, "P1", "kirin_bow")
        kill = self.give(engine, "P1", "sha")[0]
        cut, free = self.equip(engine, "AI1", "jueying", "dilu")
        self.mark(engine, "AI1", cut)
        mark = len(self.texts(engine))
        route = Router({"kirin_bow": "mount:" + free})
        self.assertTrue(self.play(engine, "play:kill:" + kill + ":AI1", route))
        self.assertEqual(self.offered(route)[0], ("kirin_bow", ["pass", "mount:" + free]))
        self.assertEqual(self.cards(engine, "AI1", equipment=True), [cut])
        self.assertEqual(self.zone(engine, free), "discard_pile")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def lord_table(self, heroes):
        engine = self.scene(heroes)
        engine._player("P1").identity = Identity.LORD.value
        engine._player("P1").identity_public = True
        return engine

    def test_jijiang_offers_no_pair_of_the_serpent_spear_that_has_the_cut_card(self) -> None:
        for cards, options in ((2, ["pass", "provide:wusheng:card:hearts_2_standard_1"]),
                               (3, ["pass", "provide:wusheng:card:hearts_2_standard_1", "provide:wusheng:card:hearts_2_standard_2",
                                    "provide:serpent_spear:card:hearts_2_standard_1|card:hearts_2_standard_2"])):
            with self.subTest(cards=cards):
                engine = self.lord_table(("liubei", "caocao", "guanyu", "zhenji", "zhangfei"))
                self.clear_hand(engine, "P1", "AI1", "AI2", "AI3", "AI4")
                self.equip(engine, "AI2", "serpent_spear")
                cut, *rest = self.give(engine, "AI2", "sha", *(["shan"] * (cards - 1)))
                self.mark(engine, "AI2", cut)
                mark = len(self.texts(engine))
                route = Router()
                self.assertTrue(self.play(engine, "skill:jijiang", route))
                self.assertEqual(self.offered(route), [("jijiang", options)])
                self.assertEqual(self.lines(engine, mark), ["激将无人提供【杀】。"])
                self.assertEqual((engine.held("AI2"), engine.hand("AI2")), ((cut, *rest), tuple(rest)))

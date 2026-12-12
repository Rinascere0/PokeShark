"""The skills of 波克基斯 (togekiss): 天恩 and 强运."""

from __future__ import annotations

from tests.skill_case import FIRST, LAST, PASS, YES, Router, SkillCase, give, it_is_the_turn_of, option, play, top


def the_kill_of_the_other_seat(engine, answers: dict) -> Router:
    """It is the other seat's turn; the hero has a 八卦阵 and one 桃, the top of the draw pile a hearts 桃 over a spades 杀;
    关羽 uses a 杀 at the hero.  What was asked on the way is in the Router returned."""
    it_is_the_turn_of(engine, "AI1")
    give(engine, "AI1", "sha")
    top(engine, "sha", suit="spades")
    top(engine, "tao", suit="hearts")
    route = Router({"flash": "bagua", **answers})
    play(engine, "play:kill", route, seat="AI1")
    return route


class TianenTests(SkillCase):
    def test_a_judgement_discards_a_card_shows_two_and_takes_one_of_them_as_the_judgement_card(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "bagua_formation")
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = the_kill_of_the_other_seat(engine, {"tianen": YES, "tianen:cost": FIRST, "tianen:judge": FIRST})
        self.assertEqual(self.hp(engine, "P1"), 3)                          # the hearts card was judged: a 闪
        self.assertEqual((self.kinds(engine, "P1"), self.suit_of(engine, self.cards(engine, "P1")[0])), (["sha"], "spades"))
        self.assertEqual(self.asked(route), [("P1", "flash"), ("P1", "tianen"), ("P1", "tianen:cost"), ("P1", "tianen:judge")])
        self.told(engine, mark, "波克基斯发动天恩，弃置【桃】。", "波克基斯发动天恩，亮出牌堆顶两张牌：【桃】", "【杀】",
                   "波克基斯发动天恩，获得【杀】", "波克基斯进行八卦阵判定，翻开【桃】", "八卦阵判定为红色，视为打出一张无色闪。")

    def test_the_other_card_may_be_made_the_judgement_card(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "bagua_formation")
        self.give(engine, "P1", "tao", "duel")
        mark = len(self.texts(engine))
        route = the_kill_of_the_other_seat(engine, {"tianen": YES, "tianen:cost": lambda request: option(request, words="决斗"),
                                                    "tianen:judge": LAST})
        self.assertEqual(self.hp(engine, "P1"), 2)                          # black: no 闪
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "tao"])         # its 桃 and the hearts card it obtained
        self.told(engine, mark, "波克基斯发动天恩，弃置【决斗】。", "波克基斯发动天恩，获得【桃】", "波克基斯进行八卦阵判定，翻开【杀】",
                   "八卦阵判定未能提供闪。", "波克基斯受到关羽造成的1点杀伤害，体力降至2。")

    def test_saying_no_judges_the_top_card_and_nothing_is_asked_with_nothing_to_pay(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "bagua_formation")
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = the_kill_of_the_other_seat(engine, {"tianen": PASS})
        self.assertEqual(self.asked(route), [("P1", "flash"), ("P1", "tianen")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.told(engine, mark, "波克基斯进行八卦阵判定，翻开【桃】", "八卦阵判定为红色，视为打出一张无色闪。")
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.top(engine, "tao")
        mark = len(self.texts(engine))
        route = Router()
        self.drive(engine, engine.judge("P1", "八卦阵"), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.told(engine, mark, "波克基斯进行八卦阵判定，翻开【桃】")


class QiangyunTests(SkillCase):
    def test_hearts_heals_one_or_makes_the_kill_two(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        engine._player("P1").hp = 2
        self.top(engine, "tao", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"qiangyun": YES, "qiangyun:hearts": "heal"})
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))
        self.assertEqual(self.asked(route), [("P1", "qiangyun"), ("P1", "qiangyun:hearts")])
        self.told(engine, mark, "波克基斯发动强运，进行一次判定。", "波克基斯进行强运判定，翻开【桃】", "波克基斯回复1点体力，当前3/3。",
                   "关羽受到波克基斯造成的1点杀伤害，体力降至3。")
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.top(engine, "tao", suit="hearts")
        self.play(engine, "play:kill", Router({"qiangyun": YES, "qiangyun:hearts": "more"}))
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_spades_draws_one_or_discards_a_card_of_the_target(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.top(engine, "sha", suit="spades")
        mark = len(self.texts(engine))
        route = Router({"qiangyun": YES, "qiangyun:spades": "draw"})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hand_count(engine, "P1"), 1)                   # the 杀 played, one drawn
        self.assertEqual(self.asked(route), [("P1", "qiangyun"), ("P1", "qiangyun:spades")])
        self.told(engine, mark, "波克基斯进行强运判定，翻开【杀】", "波克基斯摸1张牌。", "关羽受到波克基斯造成的1点杀伤害，体力降至3。")
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="hearts")                        # red: the 仁王盾 keeps off black only
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "renwang_shield")
        self.top(engine, "sha", suit="spades")
        route = Router({"qiangyun": YES, "qiangyun:spades": "discard", "qiangyun:take": lambda request: option(request, words="仁王盾")})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["tao"])   # the 仁王盾 is gone
        self.assertEqual(self.asked(route), [("P1", "qiangyun"), ("P1", "qiangyun:spades"), ("P1", "qiangyun:take")])
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_other_suits_saying_no_and_other_cards_do_nothing(self) -> None:
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.top(engine, "sha", suit="clubs")
        route = Router({"qiangyun": YES})
        self.play(engine, "play:kill", route)
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "P1")), (3, 0))   # a club: nothing more
        self.assertEqual(self.asked(route), [("P1", "qiangyun")])
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router({"qiangyun": PASS})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "qiangyun")])
        self.assertEqual(self.said(engine, "进行强运判定"), 0)
        engine = self.scene(("togekiss", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        route = Router()
        self.play(engine, "play:duel", route)
        self.assertEqual((self.asked(route), self.said(engine, "强运")), ([], 0))          # a 决斗 is no 杀

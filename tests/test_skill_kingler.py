"""The skills of 劈斩司令 (kingler): 利刃."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

HEROES = ("kingler", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 劈斩司令 with 曹操 next to it (the others ask nothing of their own)."""

class LirenTests(SkillCase):
    """利刃: when the hero's 杀 hurts a player, the hero may mark one of its cards 切裂.  The marked card cannot be
    used and is not lost while the mark stands; it ends when its holder hurts the hero.  A player carries one mark."""

    def test_a_kill_that_hurts_lets_the_hero_mark_one_of_the_targets_cards(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        self.give(engine, "AI1", "shan", "tao")
        crossbow = self.equip(engine, "AI1", "crossbow")[0]
        mark = len(self.texts(engine))
        route = Router({"liren": YES})
        self.harm(engine, "P1", "AI1", 1, route)                          # a damage that is not a 杀's: not offered
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([], 3))
        self.assertEqual(self.lines(engine, mark), ["曹操受到劈斩司令造成的1点技能伤害，体力降至3。"])
        mark = len(self.texts(engine))
        route = Router({"liren": YES, "liren:card": lambda request: option(request, value=crossbow)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [
            ("AI1", "flash"), ("P1", "liren"), ("P1", "liren:card"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertTrue(engine.is_cut("AI1", crossbow))
        self.assertTrue(engine.in_state("AI1", "cut"))
        self.assertEqual(engine.flag("AI1", "cut_card"), crossbow)
        self.assertIsNone(engine.weapon("AI1"))                           # the marked weapon does nothing
        self.assertEqual(self.kinds(engine, "AI1", equipment=True), ["shan", "tao", "crossbow"])
        self.told(engine, mark, "造成的1点杀伤害", "发动利刃，将曹操的一张装备牌标记为【切裂】")

    def test_a_marked_hand_card_can_be_neither_used_nor_lost_until_the_hero_is_hurt_by_its_holder(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        kill = self.give(engine, "AI1", "sha")[0]
        engine.cut("AI1", kill)                                             # marked 切裂, as 利刃 marks a card
        self.assertEqual((engine.flag("AI1", "cut_card"), self.hp(engine, "AI1")), (kill, 4))
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(self.action_ids(engine, seat="AI1"), [])          # the 杀 cannot be used ...
        mark = len(self.texts(engine))
        self.drive(engine, engine.discard(kill), Router())                 # ... nor thrown away
        self.assertEqual((self.kinds(engine, "AI1"), self.zone(engine, kill)), (["sha"], "AI1.hand"))
        self.told(engine, mark, "的牌处于【切裂】状态，不能失去")
        self.it_is_the_turn_of(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual((engine.is_cut("AI1", kill), engine.flag("AI1", "cut_card")), (False, None))
        self.told(engine, mark, "劈斩司令受到曹操造成的1点技能伤害", "发动利刃，受到了曹操造成的伤害，其牌的【切裂】状态取消")
        self.it_is_the_turn_of(engine, "AI1")
        self.assertEqual(len(self.action_ids(engine, seat="AI1")), 2)      # the 杀 is one to use again

    def test_the_hero_may_decline_and_a_player_carries_one_mark(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", "sha", "sha")
        self.give(engine, "AI1", "tao")
        the_tao = self.cards(engine, "AI1")[0]
        route = Router({"liren": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "liren"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.said(engine, "利刃"), 0)
        self.assertFalse(engine.in_state("AI1", "cut"))
        self.acted(engine, "play:kill", Router({"liren": YES, "liren:card": FIRST}))
        self.assertEqual(engine.flag("AI1", "cut_card"), the_tao)          # its one hidden hand card
        route = Router()
        self.acted(engine, "play:kill", route)                             # hurt by a 杀 a third time
        self.assertEqual(self.asked(route), [("AI1", "jianxiong")])        # a second mark is not offered
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(engine.flag("AI1", "cut_card"), the_tao)

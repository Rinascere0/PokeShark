"""The skills of 龙头地鼠 (excadrill): 破格."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, Router, SkillCase, YES


class PogeTests(SkillCase):
    def test_the_locked_skills_of_the_target_are_ignored_and_a_card_is_drawn_for_each(self) -> None:
        engine = self.scene(("excadrill", "clefable"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 2, Router())
        self.assertEqual(self.hp(engine, "AI1"), 1)                 # neither fixed to one nor kept off
        self.assertEqual(self.hand_count(engine, "P1"), 3)          # the 桃 and a card for each locked skill
        self.told(engine, mark, "龙头地鼠发动破格，无视皮可西的【天然】，摸一张牌。", "龙头地鼠发动破格，无视皮可西的【魔守】，摸一张牌。",
                   "龙头地鼠摸1张牌。", "皮可西受到龙头地鼠造成的2点技能伤害，体力降至1。")

    def test_a_damage_that_jianyan_would_keep_off_is_dealt_and_the_hero_draws(self) -> None:
        engine = self.scene(("excadrill", "mudsdale"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao")
        self.harm(engine, "P1", "AI1", 1, Router({"naili": YES, "naili:put": FIRST}))
        self.assertIn("jianyan", engine.skills_of("AI1"))                  # a locked skill another gains is ignored too
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router({"naili": PASS}))
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "P1")), (2, 1))
        self.told(engine, mark, "龙头地鼠发动破格，无视重泥挽马的【坚岩】，摸一张牌。", "龙头地鼠摸1张牌。",
                   "重泥挽马受到龙头地鼠造成的1点技能伤害，体力降至2。")
        engine = self.scene(("excadrill", "mudsdale"))                      # a skill that is not locked is asked as ever
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router()
        self.play(engine, "play:kill", route)
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([("AI1", "naili")], 3))

    def test_nothing_is_drawn_where_the_locked_skill_acts_on_someone_else(self) -> None:
        engine = self.scene(("caocao", "clefable", "excadrill"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 2, Router())
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hand_count(engine, "AI2"), 0)
        self.assertEqual(self.said(engine, "破格"), 0)
        self.told(engine, mark, "皮可西发动天然，伤害固定为1。", "皮可西的【魔守】防止了这次伤害。")

    def test_recovering_before_a_weavile_discards_nothing_and_draws_a_card_at_once(self) -> None:
        engine = self.scene(("excadrill", "weavile"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        self.drive(engine, engine.heal("P1", 1), Router())
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(engine._pending, [])
        self.told(engine, mark, "龙头地鼠回复1点体力，当前3/4。", "龙头地鼠发动破格，无视玛狃拉的【压迫】，摸一张牌。", "龙头地鼠摸1张牌。")

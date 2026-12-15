"""The skills of 龙头地鼠 (excadrill): 破格."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import FIRST, PASS, Router, SkillCase, YES


class PogeTests(SkillCase):
    def test_the_locked_skills_of_the_target_are_ignored_and_a_card_is_drawn_for_each(self) -> None:
        engine = self.scene(("excadrill", "aegislash"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine.gain("AI1", "jianzi")                        # both stances: 盾姿 from the start, 剑姿 gained here
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 2, Router())
        self.assertEqual(self.hp(engine, "AI1"), 1)                 # neither +1 held nor a draw for the hero: 剑姿 ignored
        self.assertEqual(self.hand_count(engine, "P1"), 2)          # the 桃 and one card for the ignored 剑姿 (盾姿 asks at a 杀 only)
        self.told(engine, mark, "龙头地鼠发动破格，无视坚盾剑怪的【剑姿】，摸一张牌。",
                   "龙头地鼠摸1张牌。", "坚盾剑怪受到龙头地鼠造成的2点技能伤害，体力降至1。")

    def test_a_locked_skill_another_gains_is_ignored_too(self) -> None:
        engine = self.scene(("excadrill", "aegislash"))
        self.clear_hand(engine)
        self.assertIn("dunzi", engine.skills_of("AI1"))                    # 盾姿, granted at the game's start
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.play(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)                 # undiminished: no extra discard asked, no -1
        self.assertEqual(self.hand_count(engine, "P1"), 1)          # the 桃 and one for the ignored skill
        self.told(engine, mark, "龙头地鼠发动破格，无视坚盾剑怪的【盾姿】，摸一张牌。", "龙头地鼠摸1张牌。",
                   "坚盾剑怪受到龙头地鼠造成的1点杀伤害，体力降至2。")
        engine = self.scene(("excadrill", "mudsdale"))                      # a skill that is not locked is asked as ever
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        route = Router()
        self.play(engine, "play:kill", route)
        self.assertEqual((self.asked(route), self.hp(engine, "AI1")), ([("AI1", "naili")], 3))

    def test_nothing_is_drawn_where_the_locked_skill_acts_on_someone_else(self) -> None:
        engine = self.scene(("caocao", "aegislash", "excadrill"))
        self.clear_hand(engine)
        sha = self.give(engine, "P1", "sha")[0]
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 2, Router(), kind=DamageKind.KILL, card_id=sha)
        self.assertEqual(self.hp(engine, "AI1"), 2)                 # 盾姿 lowered it: 曹操 had no card to pay
        self.assertEqual(self.hand_count(engine, "AI2"), 0)
        self.assertEqual(self.said(engine, "破格"), 0)
        self.told(engine, mark, "坚盾剑怪受到曹操造成的1点杀伤害，体力降至2。")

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

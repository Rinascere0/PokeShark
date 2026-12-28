"""The skills of 露奈雅拉 (lunala): 影盾, 影光, and the legendary 月轮."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import PASS, YES, Router, SkillCase, option, play, run

ALOLA = ("lunala", "caocao", "caocao", "caocao", "solgaleo")        # 索尔迦雷欧 sits out of reach, at AI4
SKILL = DamageKind.SKILL


class YingdunTests(SkillCase):
    def test_unwounded_the_first_blow_of_the_round_is_one_less(self) -> None:
        engine = self.scene(ALOLA)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=SKILL)
        self.assertEqual(self.hp(engine, "P1"), 2)           # 3 is 露奈雅拉's most: 2 became 1
        self.assertEqual([line for line in self.lines(engine, mark) if "影盾" in line], [])
        self.assertEqual(self.hand_count(engine, "P1"), before)

    def test_brought_to_nothing_it_draws(self) -> None:
        engine = self.scene(ALOLA)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, None, kind=SKILL)
        self.told(engine, mark, "发动影盾，伤害被防止，摸一张牌", "摸1张牌")
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (3, before + 1))

    def test_once_a_round(self) -> None:
        engine = self.scene(ALOLA)
        self.harm(engine, "AI1", "P1", 1, None, kind=SKILL)   # prevented: the round's window is spent
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, None, kind=SKILL)   # whole
        self.assertEqual([line for line in self.lines(engine, mark) if "影盾" in line], [])
        self.assertEqual(self.hp(engine, "P1"), 1)

    def test_wounded_the_blow_lands_whole(self) -> None:
        engine = self.scene(ALOLA)
        self.harm(engine, "AI1", "P1", 2, None, kind=SKILL)   # 2 became 1: wounded at 2
        self.harm(engine, "AI1", "P1", 1, None, kind=SKILL)   # unwounded no more, and the round's window spent
        self.assertEqual(self.hp(engine, "P1"), 1)


class YingguangTests(SkillCase):
    def test_a_black_card_is_a_duel(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        self.acted(engine, "skill:yingguang", Router({"yingguang:card": lambda r: option(r, value=black)}))
        self.told(engine, mark, "发动影光", "曹操受到露奈雅拉造成的1点决斗伤害")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual([line for line in self.lines(engine, mark) if "回复1点体力" in line], [])   # whole: nothing to heal

    def test_wounded_after_the_duel_it_heals(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.harm(engine, "AI1", "P1", 2, None, kind=SKILL)   # 影盾: 2 became 1
        self.assertEqual(self.hp(engine, "P1"), 2)
        mark = len(self.texts(engine))
        self.acted(engine, "skill:yingguang", Router({"yingguang:card": lambda r: option(r, value=black)}))
        self.told(engine, mark, "发动影光", "发动影光，已受伤，回复1点体力")
        self.assertEqual(self.hp(engine, "P1"), 3)

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of 盖欧卡's 根源 of the same shape)."""
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.acted(engine, "skill:yingguang", Router({"yingguang:card": lambda r: option(r, value=black)}))
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:yingguang")])


class YuelunTests(SkillCase):
    def test_a_black_card_out_of_the_turn_draws_and_pays(self) -> None:
        engine = self.scene(("solgaleo", "lunala", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")           # 露奈雅拉 at AI1 holds 月轮
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.give(engine, "AI1", "barbarians")   # what its turn opens with: every other seat needs a 杀
        theirs = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({
            "duel_kill": lambda r: option(r, value=black) if r.player_id == "P1" else PASS,
            "ask:yuelun": YES,
            "ask:yuelun:give": lambda r: option(r, category="give"),
        })
        self.assertTrue(play(engine, "play:barbarians", route, seat="AI1"))
        self.told(engine, mark, "索尔迦雷欧发动月轮，在回合外使用了黑色牌", "索尔迦雷欧摸1张牌",
                  "索尔迦雷欧为南蛮入侵打出【杀】")
        self.assertEqual(self.hand_count(engine, "P1"), 0)        # drew one, handed that one over
        self.assertEqual(self.hand_count(engine, "AI1"), theirs - 1 + 1)
        self.assertEqual(engine.times_used("AI1", "yuelun", "round"), 1)

    def test_the_holder_s_own_turn_and_a_red_card_are_not_windows(self) -> None:
        engine = self.scene(("solgaleo", "lunala", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")
        self.clear_hand(engine, "P1")
        red = self.give(engine, "P1", "sha", suit="hearts")[0]
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "barbarians")
        mark = len(self.texts(engine))
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"duel_kill": lambda r: option(r, value=red) if r.player_id == "P1" else PASS})
        self.assertTrue(play(engine, "play:barbarians", route, seat="AI1"))
        self.told(engine, mark, "索尔迦雷欧为南蛮入侵打出【杀】")
        self.assertEqual([line for line in self.lines(engine, mark) if "月轮" in line], [])

    def test_without_the_leading_the_legendary_never_acts(self) -> None:
        engine = self.scene(("solgaleo", "lunala", "caocao", "caocao", "caocao"))
        self.clear_hand(engine, "P1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "barbarians")
        mark = len(self.texts(engine))
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"duel_kill": lambda r: option(r, value=black) if r.player_id == "P1" else PASS})
        self.assertTrue(play(engine, "play:barbarians", route, seat="AI1"))
        self.assertEqual([line for line in self.lines(engine, mark) if "月轮" in line], [])

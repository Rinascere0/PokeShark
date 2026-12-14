"""The skills of 吉利蛋 (chansey): 祈愿 and 治愈."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase

DUEL = ("chansey", "caocao")
"""The scene of two: 吉利蛋 and 曹操."""


def wish_for(seat: str) -> Router:
    return Router({"qiyuan": YES, "qiyuan:cost": FIRST, "qiyuan:target": f"target:{seat}"})


class QiyuanTests(SkillCase):
    def test_at_the_end_of_its_turn_any_red_card_is_thrown_away_for_a_player(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        tao, = self.give(engine, "P1", "tao")
        self.give(engine, "P1", "sha", suit="spades")
        duel, = self.give(engine, "P1", "duel")                      # a red trick is a price now
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": YES, "qiyuan:cost": FIRST, "qiyuan:target": "target:AI1"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qiyuan"), ("P1", "qiyuan:cost"), ("P1", "qiyuan:target")])
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "duel"])              # every red card was offered
        self.assertEqual(self.zone(engine, tao), "discard_pile")
        self.assertEqual(engine.flag("AI1", "qiyuan"), ("P1", 4))
        self.assertTrue(engine.in_state("AI1", "wish"))
        self.told(engine, mark, "吉利蛋发动祈愿，弃置【桃】", "吉利蛋发动祈愿，曹操获得【愿】")

    def test_the_player_that_lost_two_or_more_heals_and_draws_at_its_preparation(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "shan", "shan")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        self.harm(engine, "P1", "AI1", 1, Router({"flash": PASS}))   # one lost: no harm, no ask (the 闪 was declined)
        self.harm(engine, "P1", "AI1", 1, Router())                  # two lost in all
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 3))
        self.assertFalse(engine.in_state("AI1", "wish"))
        self.assertEqual(engine.flag("AI1", "qiyuan"), None)
        self.told(engine, mark, "吉利蛋发动祈愿，移除曹操的【愿】。",
                   "吉利蛋发动祈愿，曹操累计减少了至少2点体力，回复1点体力并摸一张牌。")

    def test_the_player_that_lost_less_draws_two(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "shan", "shan")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        self.harm(engine, "P1", "AI1", 1, Router())                  # one lost only
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 4))
        self.told(engine, mark, "吉利蛋发动祈愿，曹操没有累计减少至少2点体力，摸两张牌。")

    def test_a_player_that_holds_a_wish_is_not_offered_the_target_again(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": YES, "qiyuan:cost": FIRST, "qiyuan:target": "target:P1"})
        self.fired(engine, "turn_ended", "P1", route)
        seat_ask = next(request for request in route.asked if request.kind == "qiyuan:target")
        self.assertNotIn("target:AI1", [o.choice_id for o in seat_ask.options])   # 每人一枚: 曹操 holds one already
        self.assertTrue(engine.in_state("P1", "wish"))               # the wish went to the hero itself


class ZhiyuTests(SkillCase):
    def test_a_dying_wish_holder_may_be_healed_once_a_round(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "shan")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        self.harm(engine, "P1", "AI1", 3, Router())                  # 曹操 down to one
        mark = len(self.texts(engine))
        route = Router({"rescue": "zhiyu"})
        self.harm(engine, "P1", "AI1", 1, route)                     # to nothing: dying, and the wish answers
        self.assertEqual(self.hp(engine, "AI1"), 1)                  # the wish removed, one healed: alive
        self.assertFalse(engine.in_state("AI1", "wish"))
        self.told(engine, mark, "吉利蛋发动治愈，移除曹操的【愿】，回复1点体力。")
        self.harm(engine, "P1", "AI1", 1, Router({"rescue": "zhiyu"}))
        self.assertEqual(self.hp(engine, "AI1"), 0)                  # once a round: not offered again, and dead

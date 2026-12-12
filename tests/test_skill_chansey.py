"""The skills of 吉利蛋 (chansey): 祈愿."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase

DUEL = ("chansey", "caocao")


def wish_for(seat: str) -> Router:
    return Router({"qiyuan": YES, "qiyuan:target": f"target:{seat}"})


class QiyuanTests(SkillCase):
    def test_at_the_end_of_its_turn_a_red_basic_card_is_thrown_away_for_a_player(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        tao, = self.give(engine, "P1", "tao")
        self.give(engine, "P1", "sha", suit="spades")
        self.give(engine, "P1", "duel")
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": YES, "qiyuan:cost": FIRST, "qiyuan:target": "target:AI1"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qiyuan"), ("P1", "qiyuan:cost"), ("P1", "qiyuan:target")])
        self.assertEqual(self.kinds(engine, "P1"), ["sha", "duel"])              # only the red basic card was offered
        self.assertEqual(self.zone(engine, tao), "discard_pile")
        self.assertEqual(engine.flag("AI1", "qiyuan"), ("P1", 4))
        self.told(engine, mark, "吉利蛋发动祈愿，弃置【桃】", "吉利蛋发动祈愿，祈愿曹操")

    def test_the_player_that_lost_no_more_than_one_draws_a_card_at_its_next_turn_start(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        engine._player("AI1").hp = 3
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router())
        self.assertEqual(self.kinds(engine, "AI1"), ["sha"])
        self.assertIsNone(engine.flag("AI1", "qiyuan"))
        self.assertEqual(self.lines(engine, mark), ["吉利蛋发动祈愿，曹操的祈愿结算。", "曹操摸1张牌。"])
        self.fired(engine, "turn_started", "AI1", Router())                      # it is settled once
        self.assertEqual(len(self.lines(engine, mark)), 2)

    def test_the_player_that_lost_more_recovers_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.fired(engine, "turn_ended", "P1", wish_for("AI1"))
        engine._player("AI1").hp = 2
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router())
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "AI1")), (3, 0))
        self.told(engine, mark, "吉利蛋发动祈愿，曹操的祈愿结算", "曹操回复1点体力，当前3/4")

    def test_it_may_wish_for_itself_and_the_wish_waits_for_that_players_turn(self) -> None:
        engine = self.scene(("chansey", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.fired(engine, "turn_ended", "P1", wish_for("P1"))
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_started", "AI1", Router())                      # another's turn: not yet
        self.assertEqual(self.lines(engine, mark), [])
        self.assertEqual(engine.flag("P1", "qiyuan"), ("P1", 4))
        self.fired(engine, "turn_started", "P1", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha"])
        self.assertIsNone(engine.flag("P1", "qiyuan"))
        self.told(engine, mark, "吉利蛋发动祈愿，吉利蛋的祈愿结算", "吉利蛋摸1张牌")

    def test_through_a_whole_turn_the_wish_settles_as_the_named_players_turn_begins(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.top(engine, "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": YES, "qiyuan:target": "target:AI1"})
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "qiyuan"), ("P1", "qiyuan:cost"), ("P1", "qiyuan:target")])
        self.assertEqual((engine.state.turn_number, engine.state.current_player_id), (5, "P1"))   # the hero's turn
        self.assertEqual(self.kinds(engine, "AI1"), ["sha", "tao", "steal"])        # the wished card came first
        self.assertIsNone(engine.flag("AI1", "qiyuan"))
        self.told(engine, mark, "吉利蛋的回合结束", "曹操的回合开始", "吉利蛋发动祈愿，曹操的祈愿结算", "曹操摸1张牌", "曹操摸了2张牌")

    def test_nothing_is_asked_when_it_says_no_or_has_no_red_basic_card(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qiyuan")])
        self.assertEqual(self.lines(engine, mark), [])
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        self.give(engine, "P1", "duel", suit="spades")
        mark = len(self.texts(engine))
        route = Router({"qiyuan": YES})
        self.fired(engine, "turn_ended", "P1", route)                            # its own turn's end: no red basic card
        self.fired(engine, "turn_ended", "AI1", route)                           # another's: not the skill's moment
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.lines(engine, mark), [])

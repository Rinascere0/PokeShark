"""The skills of 妖火红狐 (delphox): 魔术."""

from __future__ import annotations

from tests.skill_case import SEATS, Router, SkillCase

DUEL = ("delphox", "caocao")
FIVE = ("delphox", "guanyu", "zhangfei", "zhaoyun", "lvbu")


class MoshuTests(SkillCase):
    def test_the_whole_hand_is_thrown_away_and_a_card_is_taken_of_a_player_with_as_much_vigour(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:moshu", route)
        self.assertEqual(self.asked(route), [])                        # the cards are taken at random: nothing is asked
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI1")), (["shan"], []))
        self.assertEqual(self.lines(engine, mark), ["妖火红狐发动魔术，弃置【桃】、【杀】。"])
        self.assertNotIn("skill:moshu", self.action_ids(engine))      # once a play phase
        self.assertEqual(engine.times_used("P1", "moshu", "play"), 1)

    def test_only_the_players_with_at_least_as_much_vigour_give_a_card(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        for seat in SEATS[1:]:
            self.give(engine, seat, "shan")
        engine._player("AI2").hp = 2                                  # less than the hero's 3
        engine._player("AI4").hp = 2
        mark = len(self.texts(engine))
        self.acted(engine, "skill:moshu", Router())
        self.assertEqual([self.hand_count(engine, seat) for seat in SEATS], [2, 0, 1, 0, 1])
        self.assertEqual(self.kinds(engine, "P1"), ["shan", "shan"])
        self.assertEqual(self.lines(engine, mark), ["妖火红狐发动魔术，弃置【桃】。"])

    def test_no_button_where_nobody_can_be_taken_from_and_nothing_is_thrown_away_of_an_empty_hand(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "shan")
        engine._player("AI1").hp = 2
        self.assertNotIn("skill:moshu", self.action_ids(engine))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.assertNotIn("skill:moshu", self.action_ids(engine))
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:moshu", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["shan"])
        self.assertEqual(self.lines(engine, mark), [])

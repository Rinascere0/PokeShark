"""The skills of 玛机雅娜 (magearna): 机巧 and 魂心, over the one armour she begins with."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("magearna", "caocao")
THREE = ("magearna", "caocao", "guanyu")


class JiqiaoTests(SkillCase):
    def test_the_game_begins_with_one_armour_and_one_extra_kill(self) -> None:
        engine = self.scene(DUEL)
        self.assertEqual(engine.armour_points("P1"), 1)
        self.assertEqual((engine.modify("kill_limit", 1, player="P1"),
                          engine.modify("kill_limit", 1, player="AI1")), (2, 1))

    def test_the_first_kill_of_the_turn_draws_when_asked(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"jiqiao": "yes"})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "jiqiao"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual(self.lines(engine, mark), [
            "玛机雅娜使用【杀】。",
            "玛机雅娜发动机巧，机巧摸一张牌。",
            "玛机雅娜摸1张牌。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到玛机雅娜造成的1点杀伤害，体力降至3。",
        ])

    def test_saying_no_draws_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        for card_id in tuple(engine._zone("AI1.hand").card_ids):   # a dealt 闪 would answer the 杀 (2026-12-23 deck)
            if engine._definition(card_id).kind_id == "shan":
                engine._discard_card(card_id)
        mark = len(self.texts(engine))
        route = Router({"jiqiao": "pass"})
        self.play(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "jiqiao"), ("AI1", "jianxiong")])
        self.assertEqual(self.lines(engine, mark), [
            "玛机雅娜使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到玛机雅娜造成的1点杀伤害，体力降至3。",
        ])
        self.assertEqual(self.hand_count(engine, "P1"), 4)          # the dealt four, the sha gone

    def test_only_the_first_y_kills_of_the_turn_draw(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "shan")
        route = Router({"jiqiao": "yes"})
        self.play(engine, "play:kill", route)
        mark = len(self.texts(engine))
        route = Router({"jiqiao": "yes"})
        self.play(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "jiqiao"], [])
        self.assertEqual(self.lines(engine, mark), [
            "玛机雅娜使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到玛机雅娜造成的1点杀伤害，体力降至2。",
        ])                                                            # the second kill ran on X's extra budget


class HunxinTests(SkillCase):
    def a_killing_sha(self, engine, route: Router) -> None:
        """The hero kills 曹操 with the sha of the hand, in the game that laid 曹操 no rebel (seed 20261121 since
        2026-12-24, when the pool the unnamed seats are drawn from grew by the pack L00; 20261210 before):
        a kill the game does not end over, so the skill hears of it."""
        self.clear_hand(engine)
        self.clear_hand(engine, "AI1")
        self.clear_hand(engine, "AI2")
        engine._player("AI1").hp = 1
        self.give(engine, "P1", "sha")
        self.play(engine, "play:kill", route)

    def test_a_kill_lets_the_hero_grow_x_or_y_for_good(self) -> None:
        for grow, word, parameter in (("x", "X", "jiqiao_x"), ("y", "Y", "jiqiao_y")):
            with self.subTest(grow=grow):
                engine = self.scene(THREE, seed=20261121)
                mark = len(self.texts(engine))
                route = Router({"jiqiao": "pass", "hunxin:grow": grow})
                self.a_killing_sha(engine, route)
                self.assertEqual(self.asked(route), [("P1", "jiqiao"), ("P1", "hunxin:grow")])
                self.assertEqual(self.lines(engine, mark), [
                    "玛机雅娜使用【杀】。",
                    "【杀】已锁定曹操为实际目标。",
                    "曹操受到玛机雅娜造成的1点杀伤害，体力降至0。",
                    "曹操阵亡，身份公开。",
                    f"玛机雅娜发动魂心，魂心：机巧的{word}成长为2。",
                ])
                self.assertEqual(engine.parameter("P1", parameter, default=1), 2)

    def test_a_kill_that_ends_the_game_is_not_heard(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        engine._player("AI1").hp = 1
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({"jiqiao": "pass", "hunxin:grow": "x"})
        self.play(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route)], ["jiqiao"])
        self.assertTrue(engine.finished)
        self.assertEqual(engine.parameter("P1", "jiqiao_x", default=1), 1)

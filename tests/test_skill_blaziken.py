"""The skills of 火焰鸡 (blaziken): 升拳, the card played as an uncounted 杀 with its grown numbers, and 加速."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("blaziken", "caocao")
THREE = ("blaziken", "caocao", "guanyu")


class ShengquanTests(SkillCase):
    def test_the_kill_that_hurts_draws_z(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "dismantle")
        self.top(engine, "steal")                     # the card 升拳's kill draws is pinned
        mark = len(self.texts(engine))
        route = Router({"shengquan:card": "first"})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "P1"), ["dismantle", "steal"])
        self.assertEqual(self.lines(engine, mark), [
            "火焰鸡发动升拳，升拳：将一张牌当不计入次数的【杀】对曹操使用。",
            "火焰鸡发动升拳，使用【杀】。",
            "【杀】已锁定曹操为实际目标。",
            "曹操受到火焰鸡造成的1点杀伤害，体力降至3。",
            "火焰鸡摸1张牌。",
        ])
        # X is 1: the play phase has no second use
        self.assertFalse(self.play(engine, "skill:shengquan:AI1", route))

    def test_the_kill_of_升拳_is_not_the_phase_s_own(self) -> None:
        """升拳's text says 不计入次数, and `docs/SKILLS.md` ruled so: the 【杀】 it makes of a card leaves the phase's
        own unused.  (Until 2026-12-24 the `counted` of a 【杀】 made of a card reached a deemed use alone, and 升拳's
        took the phase's one -- found the day the pack L00's 雷击 needed the same way; what
        ``tmp/probe_shengquan_count.py`` of the round's folder printed.)"""
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")                # the kills pinned below are the hand's own: the deck 军争's deal
        self.give(engine, "P1", "dismantle", "sha", "sha")
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", Router({"shengquan:card": "first"})))
        self.assertEqual(self.hp(engine, "AI1"), 3)
        kills = {item.action_id for item in engine.available_actions("P1") if item.action_id.startswith("play:kill:")}
        self.assertEqual(len(kills), 2, kills)   # both 杀 of the hand, neither spent by 升拳's own

    def test_a_dodged_kill_draws_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "dismantle")
        self.give(engine, "AI1", "shan")
        route = Router({"shengquan:card": "first", "AI1:flash": "first"})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (4, ["dismantle"]))
        self.assertIn("曹操打出或视为打出【闪】。", self.texts(engine))

    def test_y_names_more_targets_of_no_less_vigour(self) -> None:
        engine = self.scene(THREE, seed=20261222)
        self.give(engine, "P1", "dismantle")
        engine.set_flag("P1", "parameter:shengquan_y", 2)
        for player in engine.state.players:           # a dealt 闪 would dodge the extra 杀 (2026-12-23 deck)
            for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                if player.player_id != "P1" and engine._definition(card_id).kind_id == "shan":
                    engine._discard_card(card_id)
        route = Router({"shengquan:card": "first", "shengquan:more": "first"})
        self.assertTrue(self.play(engine, "skill:shengquan:AI1", route))
        self.assertEqual(self.asked(route), [("P1", "shengquan:card"), ("P1", "shengquan:more"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 3))


    def test_the_seats_named_with_the_answer_are_all_of_them(self) -> None:
        # 2026-12-17, the user's word: the seats of 升拳 are named from the first click -- no ask for seats more
        from dataclasses import replace

        from tests.test_stage2_rules import submit

        engine = self.scene(THREE, seed=20261222)
        self.give(engine, "P1", "dismantle")
        engine.set_flag("P1", "parameter:shengquan_y", 2)
        for player in engine.state.players:           # a dealt 闪 would dodge the extra 杀 (2026-12-23 deck)
            for card_id in tuple(engine._zone(player.hand_zone_id).card_ids):
                if player.player_id != "P1" and engine._definition(card_id).kind_id == "shan":
                    engine._discard_card(card_id)
        intent = next(item.intent for item in engine.available_actions("P1")
                      if item.action_id == "skill:shengquan:AI1")
        self.assertEqual(engine.action_most("P1", next(item for item in engine.available_actions("P1")
                                                       if item.action_id == "skill:shengquan:AI1")), 2)
        asked = []

        def choose(request):
            asked.append(request.kind)
            return request.options[0].choice_id

        submit(engine, replace(intent, target_ids=("AI1", "AI2"), named_targets=True), choose)
        self.assertEqual(asked, ["shengquan:card", "jianxiong"])          # the ask for seats more never came
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 3))


class JiasuTests(SkillCase):
    def test_the_end_phase_grows_one_number_for_a_payment_and_a_charge(self) -> None:
        engine = self.scene(DUEL)
        mark = len(self.texts(engine))
        route = Router({"jiasu:pay": "max", "jiasu:which": "x"})
        self.finish_turn(engine, route)
        self.assertEqual((engine.charges("P1", "jiasu"), engine.parameter("P1", "shengquan_x")), (2, 2))
        self.assertEqual((engine._player("P1").max_hp, self.hp(engine, "P1")), (3, 3))
        self.assertEqual([line for line in self.lines(engine, mark) if "加速" in line or "体力上限" in line], [
            "火焰鸡减1点体力上限（当前3/3）。",
            "火焰鸡发动加速，加速：升拳的X成长为2。",
        ])

    def test_the_payment_may_be_vigour(self) -> None:
        engine = self.scene(DUEL)
        route = Router({"jiasu:pay": "hp", "jiasu:which": "z"})
        self.finish_turn(engine, route)
        self.assertEqual((engine.charges("P1", "jiasu"), engine.parameter("P1", "shengquan_z")), (2, 2))
        self.assertEqual((engine._player("P1").max_hp, self.hp(engine, "P1")), (4, 3))

    def test_where_the_skill_is_declined_nothing_is_spent(self) -> None:
        engine = self.scene(DUEL)
        route = Router({"jiasu:pay": "pass"})
        self.finish_turn(engine, route)
        self.assertEqual((engine.charges("P1", "jiasu"), engine.parameter("P1", "shengquan_x"),
                          engine._player("P1").max_hp), (3, 1, 4))

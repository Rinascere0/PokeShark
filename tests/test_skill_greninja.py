"""The skills of 忍蛙 (greninja): 变幻 reads the first card of the turn's first play phase; 牵绊 awakens on a kill."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase

DUEL = ("greninja", "caocao")
THREE = ("greninja", "caocao", "guanyu")


class BianhuanTests(SkillCase):
    def start(self, engine) -> Router:
        """The scene stands in the play phase: the phase's start is fired here (a laid-out game does it itself)."""
        self.drive(engine, engine.fire("play_started", only="P1"))
        return Router()

    def test_the_first_peach_heals_one_more(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "tao")
        self.start(engine)
        self.harm(engine, "AI1", "P1", 1)
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:tao", self.start(engine)))
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertIn("忍蛙发动变幻，变幻：此【桃】回复量+1。", self.lines(engine, mark))

    def test_the_kill_boost_survives_a_dodge_and_lands_on_the_next_kill(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")          # the one 闪 that answers; dealt ones would dodge both
        self.start(engine)
        route = Router({"AI1:flash": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.hp(engine, "AI1"), 4)          # dodged, the boost stays
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertIn("忍蛙发动变幻，变幻：此杀伤害+1。", self.texts(engine))

    def test_a_trick_resolves_into_a_deemed_snatch(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "dismantle")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "AI1", "dilu")         # a known card for the dismantle to eat; the 桃 stays for the snatch
        self.start(engine)
        route = Router({"bianhuan:target": "first", "dismantle_area": "equipment"})
        self.assertTrue(self.play(engine, "play:dismantle", route))
        self.assertEqual(self.asked(route), [("P1", "dismantle_area"), ("P1", "bianhuan:target"),
                                             ("P1", "steal_area")])
        self.assertEqual(self.kinds(engine, "P1")[-1], "tao")
        self.assertIn("忍蛙发动变幻，视为使用【顺手牵羊】对曹操。", self.texts(engine))

    def test_an_equipment_resolves_into_a_deemed_kill(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "AI1")
        self.start(engine)
        route = Router({"bianhuan:target": "first"})
        (shield,) = self.give(engine, "P1", "renwang_shield")
        self.assertTrue(self.play(engine, f"equip:renwang_shield:{shield}", route))
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertIn("忍蛙发动变幻，视为使用【杀】对曹操。", self.texts(engine))

    def test_only_the_first_card_of_the_phase_is_covered(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "tao")
        self.start(engine)
        self.harm(engine, "AI1", "P1", 1)
        route = Router({"bianhuan:target": "pass"})
        self.assertTrue(self.play(engine, "play:tao", route))
        self.give(engine, "P1", "dismantle")
        self.assertTrue(self.play(engine, "play:dismantle", route))       # the second card: no 变幻 window
        self.assertEqual(sum(1 for request in route.asked if request.kind == "bianhuan"), 0)


class QianbanTests(SkillCase):
    def test_the_awakening_may_cover_two_cards_of_different_categories(self) -> None:
        engine = self.scene(THREE, seed=20261210)
        self.give(engine, "P1", "sha", "dismantle")
        self.give(engine, "AI1", "tao")
        self.drive(engine, engine.fire("play_started", only="P1"))
        self.harm(engine, "P1", "AI1", 3)
        route = Router({"AI1:flash": "pass", "qianban:what": "two", "bianhuan:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertTrue(engine.flag("P1", "qianban_two"))
        self.assertIn("忍蛙发动牵绊，牵绊：【变幻】改为前两张，同类别每回合限一次。", self.texts(engine))
        # the second card is of another category: covered (the lord's penalty for the loyalist's death emptied
        # the hand: the card comes back)
        self.give(engine, "P1", "dismantle")
        self.assertTrue(self.play(engine, "play:dismantle", route))
        self.assertEqual(sum(1 for request in route.asked if request.kind == "bianhuan:target"), 1)

    def test_the_awakening_may_grow_the_vigour_and_the_draw(self) -> None:
        engine = self.scene(THREE, seed=20261210)
        self.give(engine, "P1", "sha")
        self.drive(engine, engine.fire("play_started", only="P1"))
        self.harm(engine, "P1", "AI1", 3)
        self.harm(engine, "AI2", "P1", 1)
        route = Router({"AI1:flash": "pass", "qianban:what": "grow"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual((engine._player("P1").max_hp, self.hp(engine, "P1")), (4, 3))
        self.assertTrue(engine.flag("P1", "qianban_draw"))
        event = self.drive(engine, engine.fire("draw_phase", only="P1", count=3))
        self.assertEqual(event.count, 4)
        self.assertIn("忍蛙发动牵绊，牵绊：加1点体力上限并回复1点体力，此后摸牌阶段多摸一张牌。", self.texts(engine))

    def test_no_awakening_where_the_kill_ends_the_game(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha")
        self.drive(engine, engine.fire("play_started", only="P1"))
        self.harm(engine, "P1", "AI1", 3)
        route = Router({"AI1:flash": "pass", "qianban:what": "grow"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertIsNone(engine.flag("P1", "qianban_done"))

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

    def test_an_environment_card_draws_for_one_and_may_move_one_local_environment(self) -> None:
        """The branch of the fourth kind (the pack 万象天境): whom to have draw (取消: nobody, and the move is not
        offered either), then which local environment to move and to whom."""
        engine = self.scene(DUEL, environments=True)
        self.give(engine, "P1", "sunny_day")
        engine.set_environment("spikes", "AI1", "AI1")
        self.start(engine)
        mark = len(self.texts(engine))
        route = Router({"bianhuan:draw": "target:AI1", "bianhuan:move": "pass"})
        self.assertTrue(self.play(engine, "play:sunny_day", route))
        self.assertEqual([request.kind for request in route.asked], ["bianhuan:draw", "bianhuan:move"])
        draw = route.asked[0]
        self.assertEqual([(option.choice_id, option.label) for option in draw.options],
                         [("pass", "不令其摸牌"), ("target:P1", "忍蛙"), ("target:AI1", "曹操")])
        self.assertEqual(self.hand_count(engine, "AI1"), 5)               # the draw
        self.assertEqual([item[0] for item in engine.environments_view()], ["weather", "AI1.hazard"])
        self.told(engine, mark, "忍蛙发动变幻，令曹操摸一张牌。", "曹操摸1张牌。")
        # the move: the 撒菱 over 曹操 to 忍蛙
        engine = self.scene(DUEL, environments=True)
        self.give(engine, "P1", "sunny_day")
        engine.set_environment("spikes", "AI1", "AI1")
        self.start(engine)
        mark = len(self.texts(engine))
        route = Router({"bianhuan:draw": "target:AI1",
                        "bianhuan:move": lambda request: next(item.choice_id for item in request.options if item.category != "pass"),
                        "bianhuan:to": lambda request: next(item.choice_id for item in request.options if item.category != "pass")})
        self.assertTrue(self.play(engine, "play:sunny_day", route))
        self.assertEqual([request.kind for request in route.asked], ["bianhuan:draw", "bianhuan:move", "bianhuan:to"])
        move = route.asked[1]
        self.assertEqual([(option.choice_id, option.label) for option in move.options],
                         [("pass", "不移动"), ("AI1.hazard", "撒菱（曹操）")])
        self.assertEqual([(option.choice_id, option.label) for option in route.asked[2].options],
                         [("pass", "不移动"), ("move:P1", "忍蛙")])
        self.assertEqual([(item[0], item[1], item[2] is not None, item[3], item[4]) for item in engine.environments_view()],
                         [("weather", "sunny_day", True, "P1", None),      # the played card is the weather's
                          ("P1.hazard", "spikes", False, "AI1", "P1")])    # the 撒菱 was set without one: moved whole
        self.told(engine, mark, "【撒菱】从曹操处移至忍蛙处")

    def test_declining_the_draw_moves_nothing(self) -> None:
        engine = self.scene(DUEL, environments=True)
        self.give(engine, "P1", "sunny_day")
        engine.set_environment("spikes", "AI1", "AI1")
        self.start(engine)
        route = Router({"bianhuan:draw": "pass"})
        self.assertTrue(self.play(engine, "play:sunny_day", route))
        self.assertEqual([request.kind for request in route.asked], ["bianhuan:draw"])
        self.assertEqual([item[0] for item in engine.environments_view()], ["weather", "AI1.hazard"])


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

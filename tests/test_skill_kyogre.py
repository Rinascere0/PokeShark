"""The skills of 盖欧卡 (kyogre): 降雨, 根源, and the legendary 汪洋."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, drive, option

HOENN = ("kyogre", "groudon", "caocao", "caocao", "caocao")


def weather(engine) -> str | None:
    return engine.environment_kind(None, "weather")


class JiangyuTests(SkillCase):
    def test_the_preparation_sets_the_rainy_weather(self) -> None:
        engine = self.scene(HOENN)
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"jiangyu": YES}))
        self.told(engine, mark, "将天气设为雨天")
        self.assertEqual(weather(engine), "rainy")

    def test_the_first_immediate_trick_of_a_rainy_turn_draws(self) -> None:
        engine = self.scene(HOENN)
        engine.set_environment("rainy", "P1")
        self.give(engine, "P1", "dismantle")
        self.give(engine, "AI1", "tao")
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, "play:dismantle", Router({})))
        self.told(engine, mark, "摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), before)   # the trick spent one, 降雨 drew one; the weather
        # itself draws nobody here -- under 雨天 the TARGET of a damage draws, and 过河拆桥 deals none


class GenyuanTests(SkillCase):
    def test_a_black_card_is_a_barbarians(self) -> None:
        engine = self.scene(HOENN)
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        mark = len(self.texts(engine))
        self.acted(engine, "skill:genyuan", Router({
            "genyuan:card": lambda r: option(r, value=black),
        }))
        self.told(engine, mark, "视为使用【南蛮入侵】")

    def test_rainy_the_untouched_seat_hands_a_card_over(self) -> None:
        engine = self.scene(HOENN)
        engine.set_environment("rainy", "P1")
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.give(engine, "AI1", "sha")          # the 杀 the seat answers with: it stays untouched
        mine = self.hand_count(engine, "P1")
        theirs = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({
            "genyuan:card": lambda r: option(r, value=black),
            "AI1:duel_kill": FIRST,               # the seat answers the 南蛮入侵 with the 杀
            "genyuan:take": lambda r: option(r, category="target"),
            "ask:genyuan:give": lambda r: option(r, category="give"),
        })
        self.acted(engine, "skill:genyuan", route)
        self.told(engine, mark, "发动根源，将【")
        self.assertEqual(self.hand_count(engine, "P1"), mine + 1)   # the black card spent; 降雨 and the handover drew (雨天
        # gives its draw to a target that was hurt: 固拉多 answered, the 曹操s are not 丰缘 characters for 汪洋)
        self.assertEqual(self.hand_count(engine, "AI1"), theirs - 2)  # the 杀 spent, one handed over

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of a game where it fired any number of times in one turn)."""
        engine = self.scene(HOENN)
        black = self.give(engine, "P1", "sha", suit="spades")[0]
        self.acted(engine, "skill:genyuan", Router({
            "genyuan:card": lambda r: option(r, value=black),
        }))
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:genyuan")])


class WangyangTests(SkillCase):
    def test_the_rainy_min_hand_draws_an_extra_and_pays_one(self) -> None:
        """The draw 雨天 gives: since 2027-01-03 the TARGET of a damage draws a card under the weather (until then the
        least hand of the table drew in the preparation), and 汪洋 hears of it as it heard of that one."""
        engine = self.scene(("groudon", "kyogre", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")           # 盖欧卡 at AI1 holds 汪洋
        engine.set_environment("rainy", "P1")
        self.clear_hand(engine, "P1")
        theirs = len(self.cards(engine, "AI1"))
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router({
            "environment_wangyang": YES,
            "environment_wangyang_give": lambda r: option(r, category="discard"),
        }))
        self.told(engine, mark, "雨天：固拉多摸一张牌", "汪洋：固拉多额外摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), 1)   # drew two, handed one over
        self.assertEqual(len(self.cards(engine, "AI1")), theirs + 1)
        self.assertEqual(engine.times_used("AI1", "wangyang", "round"), 1)

    def test_the_draw_of_the_rain_is_asked_once_a_round(self) -> None:
        engine = self.scene(("groudon", "kyogre", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")
        engine.set_environment("rainy", "P1")
        self.clear_hand(engine, "P1")
        self.harm(engine, "AI1", "P1", 1, Router({"environment_wangyang": YES}))
        mark = len(self.texts(engine))
        route = Router({"environment_wangyang": YES})
        self.harm(engine, "AI1", "P1", 1, route)
        self.assertEqual([request.kind for request in route.asked], [])            # spent this round
        self.told(engine, mark, "雨天：固拉多摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), 2)                          # two of the rain, one of 汪洋, one handed over

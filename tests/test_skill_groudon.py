"""The skills of 固拉多 (groudon): 日照, 断崖, and the legendary 大地."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, drive, option

HOENN = ("groudon", "kyogre", "caocao", "caocao", "caocao")


def weather(engine) -> str | None:
    return engine.environment_kind(None, "weather")


class RichaoTests(SkillCase):
    def test_the_preparation_sets_the_sunny_weather(self) -> None:
        engine = self.scene(HOENN)
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"richao": YES}))
        self.told(engine, mark, "将天气设为晴天")
        self.assertEqual(weather(engine), "sunny")

    def test_another_weather_costs_a_card(self) -> None:
        engine = self.scene(HOENN)
        engine.set_environment("rainy", "P1")
        self.give(engine, "P1", "tao")
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({
            "richao:set": lambda r: option(r, category="discard"),
        }))
        self.told(engine, mark, "将天气设为晴天")
        self.assertEqual(weather(engine), "sunny")
        self.assertEqual(self.hand_count(engine, "P1"), before - 1)

    def test_the_first_blow_of_a_sunny_turn_draws(self) -> None:
        engine = self.scene(HOENN)
        engine.set_environment("sunny", "P1")
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router({"richao": YES}))
        self.told(engine, mark, "摸1张牌")
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)


class DuanyaTests(SkillCase):
    def test_a_red_card_hurts_one_away(self) -> None:
        engine = self.scene(HOENN)
        red = self.give(engine, "P1", "tao")[0]
        mark = len(self.texts(engine))
        self.acted(engine, "skill:duanya", Router({
            "duanya:card": lambda r: option(r, value=red),
        }))
        self.told(engine, mark, "造成1点伤害")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_once_a_play_phase_it_is_not_offered_again(self) -> None:
        """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the
        user's report of 盖欧卡's 根源 of the same shape)."""
        engine = self.scene(HOENN)
        red = self.give(engine, "P1", "tao")[0]
        self.acted(engine, "skill:duanya", Router({
            "duanya:card": lambda r: option(r, value=red),
        }))
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("skill:duanya")])

    def test_sunny_the_hit_seat_discards_one(self) -> None:
        engine = self.scene(HOENN)
        engine.set_environment("sunny", "P1")
        red = self.give(engine, "P1", "tao")[0]
        self.give(engine, "AI1", "shan")
        before = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:duanya", Router({
            "duanya:card": lambda r: option(r, value=red),
        }))
        self.told(engine, mark, "发动断崖，弃置")
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.hand_count(engine, "AI1"), before - 1)


class DadiTests(SkillCase):
    def test_the_sunny_heal_keeps_its_cards(self) -> None:
        engine = self.scene(("kyogre", "groudon", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")           # 固拉多 at AI1 holds 大地
        engine.set_environment("sunny", "P1")
        self.give(engine, "P1", "shan", "shan")  # 手牌数不小于体力值
        vig = self.hp(engine, "P1")
        self.harm(engine, "AI1", "P1", 2, None)  # 已受伤
        kept = len(self.cards(engine, "P1"))
        mark = len(self.texts(engine))
        drive(engine, engine._environment_end(engine._player("P1")), Router({
            "environment_sunny": lambda r: option(r, category="heal"),
        }))
        self.told(engine, mark, "大地")
        self.assertEqual(self.hp(engine, "P1"), vig - 1)
        self.assertEqual(len(self.cards(engine, "P1")), kept)

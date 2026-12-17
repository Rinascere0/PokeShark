"""The skills of 土地云 (landorus): 威吓, which lays 【吓】 on the unmarked at the start of the play phase; 受惊, the marked one's softened blow."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase

FIVE = ("landorus", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 and 张飞 take the mark."""


def laid_mark(engine: SkillCase, marks: tuple[str, ...] = ("AI1", "AI3")) -> None:
    """【吓】 laid by hand, the way 威吓 leaves a seat."""
    for seat in marks:
        engine.set_state(seat, "scare", True)


class WeixiaTests(SkillCase):
    def test_two_unmarked_seats_take_the_mark_and_gain_shoujing(self) -> None:
        engine = self.scene(FIVE)
        self.assertEqual(self.hp(engine, "P1"), 4)
        mark = len(self.texts(engine))
        route = Router({"weixia": YES, "weixia:target": ("target:AI1", "target:AI2")})
        self.fired(engine, "play_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "weixia"), ("P1", "weixia:target")])
        self.assertEqual([engine.in_state(seat, "scare") for seat in ("AI1", "AI2", "AI3")], [True, True, False])
        self.assertEqual([("shoujing" in engine.skills_of(seat)) for seat in ("AI1", "AI2", "AI3")],
                         [True, True, False])
        self.told(engine, mark, "土地云发动威吓，威吓：关羽获得【吓】。", "关羽获得【受惊】。",
                  "土地云发动威吓，威吓：张飞获得【吓】。", "张飞获得【受惊】。")

    def test_only_the_seats_without_the_mark_are_offered(self) -> None:
        engine = self.scene(FIVE)
        laid_mark(engine, ("AI1", "AI3"))
        gen = engine.fire("play_started", player="P1")
        engine._generator = gen
        engine._drive(gen)
        request = engine.pending_request
        self.assertEqual(request.kind, "weixia")
        engine.answer_prompt("yes")
        request = engine.pending_request
        self.assertEqual(request.kind, "weixia:target")
        # the hero's own seat is among the seats without the mark (2026-12-17, the user's word)
        self.assertEqual([(item.category, item.value) for item in request.options],
                         [("target", "P1"), ("target", "AI2"), ("target", "AI4")])
        self.assertEqual((request.min_choices, request.max_choices), (0, 2))
        engine.answer_prompt(("target:P1", "target:AI2"))
        self.assertEqual([engine.in_state(seat, "scare") for seat in ("P1", "AI1", "AI2", "AI3", "AI4")],
                         [True, True, True, True, False])
        self.assertIn("shoujing", engine.skills_of("P1"))

    def test_the_may_is_mine_to_decline(self) -> None:
        engine = self.scene(FIVE)
        route = Router()
        self.fired(engine, "play_started", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "weixia")])
        self.assertEqual([engine.in_state(seat, "scare") for seat in ("AI1", "AI2", "AI3", "AI4")],
                         [False, False, False, False])


class ShoujingTests(SkillCase):
    def test_a_marked_seat_blow_is_softened_by_one_and_the_mark_is_spent(self) -> None:
        engine = self.scene(FIVE)
        route = Router({"weixia": YES, "weixia:target": ("target:AI1", "target:AI2")})
        self.fired(engine, "play_started", "P1", route)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 2, Router())
        self.assertEqual((self.hp(engine, "P1"), engine.in_state("AI1", "scare"),
                          "shoujing" in engine.skills_of("AI1")), (3, False, False))
        self.told(engine, mark, "关羽发动受惊，受惊：此伤害-1，移除【吓】。", "关羽失去【受惊】。",
                  "土地云受到关羽造成的1点技能伤害，体力降至3。")

    def test_the_mark_ends_at_the_end_phase_with_a_card_drawn(self) -> None:
        engine = self.scene(FIVE)
        route = Router({"weixia": YES, "weixia:target": ("target:AI1", "target:AI2")})
        self.fired(engine, "play_started", "P1", route)
        before = self.hand_count(engine, "AI2")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "AI2", Router())
        self.assertEqual((self.hand_count(engine, "AI2"), engine.in_state("AI2", "scare"),
                          "shoujing" in engine.skills_of("AI2")), (before + 1, False, False))
        self.told(engine, mark, "张飞摸1张牌。", "张飞发动受惊，受惊：移除【吓】。", "张飞失去【受惊】。")

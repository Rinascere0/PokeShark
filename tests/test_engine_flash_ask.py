"""The asking of a 闪: the person is put to the 八卦阵 alone, before any 闪 of the hand (2026-12-22, the
user's word: 发动八卦阵判定是优先于出闪的次序——先取消，才能闪，取消前不能选手牌).  What a seat that is not
the person's is asked stays the one question it always was, the judgement among the options of the 闪."""

from __future__ import annotations

from tests.skill_case import Router, SkillCase, option


class FlashAskTests(SkillCase):
    def the_kill_at_the_person(self, *, segments: bool = True):
        """P1 wears the 八卦阵 and holds a 闪; 关羽 strikes it; the engine stops at the asking."""
        engine = self.scene(("guanyu", "caocao"))
        engine.segments = segments
        self.clear_hand(engine)
        self.equip(engine, "P1", "bagua_formation")
        self.give(engine, "P1", "shan")
        kill = self.give(engine, "AI1", "sha")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        return engine, kill, mark

    def test_the_person_is_asked_the_judgement_alone_and_the_hand_after_declining(self) -> None:
        engine, kill, mark = self.the_kill_at_the_person()
        seen: list[tuple[str, tuple[str, ...]]] = []
        route = Router({"flash": lambda request: (seen.append((request.title, tuple(o.choice_id for o in request.options))),
                                                   option(request, category="pass"))[1]})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(seen, [("八卦阵", ("bagua", "pass")),
                                ("闪响应", ("pass", "flash:card:hearts_2_standard_1"))])
        self.assertEqual(self.hp(engine, "P1"), 3)                       # declined, then no 闪: the 杀 lands
        self.assertEqual([text for text in self.texts(engine)[mark:] if "八卦阵" in text], [])
        self.told(engine, mark, "曹操使用【杀】。", "关羽受到曹操造成的1点杀伤害，体力降至3。")

    def test_the_person_who_activates_judges_and_is_asked_nothing_more_where_it_is_red(self) -> None:
        engine, kill, mark = self.the_kill_at_the_person()
        self.top(engine, "sha", suit="hearts")
        route = Router({"flash": "bagua"})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual([seat for seat, kind in self.asked(route)], ["P1"])   # the judgement alone was the whole asking
        self.assertEqual(self.hp(engine, "P1"), 4)                       # the red judgement stood for the 闪
        self.told(engine, mark, "关羽进行八卦阵判定，翻开【杀】（hearts:10）。", "八卦阵判定为红色，视为打出一张无色闪。")

    def test_the_person_whose_judgement_fails_is_asked_the_hand_after_it(self) -> None:
        engine, kill, mark = self.the_kill_at_the_person()
        self.top(engine, "sha", suit="spades")
        route = Router({"flash": lambda request: option(request, category="bagua") if any(
            o.category == "bagua" for o in request.options) else option(request, category="flash")})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 4)                       # the judgement gave nothing, the 闪 answered
        self.told(engine, mark, "关羽进行八卦阵判定，翻开【杀】（spades:8）。", "八卦阵判定未能提供闪。",
                   "关羽打出或视为打出【闪】。")

    def test_what_is_not_the_person_s_is_asked_the_one_question_it_always_was(self) -> None:
        engine, kill, mark = self.the_kill_at_the_person(segments=False)
        seen: list[tuple[str, tuple[str, ...]]] = []
        route = Router({"flash": lambda request: (seen.append((request.title, tuple(o.choice_id for o in request.options))),
                                                   option(request, category="pass"))[1]})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(seen, [("闪响应", ("pass", "flash:card:hearts_2_standard_1", "bagua"))])
        self.assertEqual(self.hp(engine, "P1"), 3)

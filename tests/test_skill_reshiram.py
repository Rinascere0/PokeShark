"""The skills of 莱希拉姆 (reshiram): 真实, 青焰, and the legendary 真理."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

UNOVA = ("reshiram", "caocao", "caocao", "caocao", "zekrom")        # 捷克罗姆 sits out of reach, at AI4


def every_card(request) -> tuple[str, ...]:
    """Every card a prompt offers that is not the way out."""
    return tuple(item.choice_id for item in request.options if item.category != "pass")


class ZhenzhiTests(SkillCase):
    def test_the_seat_that_shows_ends_with_both_hands_open(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")            # the shown hands are pinned whole: dealt hands of the deck 军争
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        labels = []

        def answer(request) -> str:
            labels.extend(item.label for item in request.options)
            return "show"

        self.acted(engine, "skill:zhenzhi", Router({"ask:zhenzhi:answer": answer}))
        self.assertEqual(labels, ["展示所有手牌", "令莱希拉姆摸两张牌"])   # never the draft's ① and ② (2026-12-20)
        self.assertEqual([line for line in self.lines(engine, mark) if "展示所有手牌" in line][:2], [
            "莱希拉姆展示所有手牌：【桃】（hearts:4）、【闪】（hearts:2）。",
            "曹操展示所有手牌：。"])

    def test_the_seat_that_gives_draws_the_holder_two(self) -> None:
        engine = self.scene(UNOVA)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:zhenzhi", Router({"ask:zhenzhi:answer": "give"}))
        self.told(engine, mark, "摸2张牌")
        self.assertEqual(self.hand_count(engine, "P1"), before + 2)

    def test_it_is_used_once_a_play_phase(self) -> None:
        # 2026-12-26, the user's word: 一回合只能放一次 -- the skill said no scope, so nothing ever counted a
        # use and it went round any number of times in one play phase
        engine = self.scene(UNOVA)
        route = Router({"ask:zhenzhi:answer": "give"})
        self.acted(engine, "skill:zhenzhi", route)
        self.assertEqual(engine.times_used("P1", "zhenzhi", "play"), 1)
        self.assertFalse(self.play(engine, "skill:zhenzhi", route))     # the play phase has it no more
        self.finish_turn(engine)
        self.assertTrue(any(item.action_id.startswith("skill:zhenzhi")                             # the next play
                            for item in engine.available_actions("P1")))                           # phase has it again


class QingyanTests(SkillCase):
    def test_reds_not_fewer_than_blacks_the_blow_hurts_one_more(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")            # the deal of the deck 军争 holds a 火杀: the play takes its action
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")          # red, and nothing to answer with
        mark = len(self.texts(engine))
        route = Router({"qingyan": YES})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "发动青焰，红色不少于黑色，此【杀】对其伤害+1", "受到莱希拉姆造成的2点杀伤害")
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_blacks_not_fewer_the_shown_cards_answer_nothing(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        self.give(engine, "AI1", "sha", "sha", suit="spades")
        mark = len(self.texts(engine))
        route = Router({
            "qingyan": YES,
            "ask:qingyan:show": every_card,      # the target shows its whole hand: one red among three
            "qingyan:pick": "shown",
        })
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "黑色不少于红色，其不能以所选牌响应此【杀】", "受到莱希拉姆造成的1点杀伤害")
        self.assertEqual(self.hp(engine, "AI1"), 3)       # the 闪 it still held was not offered
        self.assertEqual(sorted(self.kinds(engine, "AI1")), ["sha", "sha", "shan"])
        self.assertEqual([line for line in self.lines(engine, mark) if "打出【闪】" in line], [])

    def test_the_pick_of_shown_or_hidden_is_two_answers_of_one_question(self) -> None:
        # 2026-12-26, the user's word: 展示或未展示 are the two answers of one question -- the 未展示 had the
        # category pass, which a page has as its 取消, and the button row showed the 展示 alone
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        (tao,) = self.give(engine, "AI1", "tao", suit="hearts")
        (shan,) = self.give(engine, "AI1", "shan")                    # red
        self.give(engine, "AI1", "sha", suit="spades")                # black
        shown = (f"show:{tao}",)
        mark = len(self.texts(engine))
        route = Router({"qingyan": YES, "ask:qingyan:show": lambda _request: shown, "qingyan:pick": "hidden"})
        self.assertTrue(self.play(engine, "play:kill", route))
        pick = next(request for request in route.asked if request.kind == "qingyan:pick")
        self.assertEqual([(item.choice_id, item.category) for item in pick.options],
                         [("shown", "show"), ("hidden", "hidden")])
        # the hidden two are one red among one black: both readings stand, and the 闪 cannot answer (forbidden)
        self.told(engine, mark, "红色不少于黑色，此【杀】对其伤害+1", "黑色不少于红色，其不能以所选牌响应此【杀】")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        for request in route.asked:
            if request.kind == "flash":
                self.assertFalse(any(item.value == shan for item in request.options))

    def test_the_shown_chosen_the_check_reads_the_shown_cards_alone(self) -> None:
        engine = self.scene(UNOVA)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        (tao,) = self.give(engine, "AI1", "tao", suit="hearts")
        self.give(engine, "AI1", "shan")                              # red, and not among the chosen: it answers
        mark = len(self.texts(engine))
        route = Router({"qingyan": YES, "ask:qingyan:show": lambda _request: (f"show:{tao}",),
                        "qingyan:pick": "shown"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "红色不少于黑色，此【杀】对其伤害+1")
        self.assertEqual([line for line in self.lines(engine, mark) if "不能以所选牌响应" in line], [])
        flash = next(request for request in route.asked if request.kind == "flash")
        self.assertTrue(any(item.category == "flash" for item in flash.options))


class ZhenliTests(SkillCase):
    def test_the_same_named_card_draws_one_and_the_shown_card_answers_nothing(self) -> None:
        engine = self.scene(("zekrom", "caocao", "caocao", "caocao", "reshiram"))
        engine.designate_leader("AI4")          # 莱希拉姆 at AI4 holds 真理
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")         # what the lot brings out
        self.give(engine, "P1", "sha", "tao")   # the same kind is in the user's hand
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        route = Router({"ask:zhenli": YES})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.told(engine, mark, "发动真理", "手牌中有同名牌，摸一张牌")
        self.assertEqual(self.hand_count(engine, "P1"), before)   # the 杀 spent, the card drawn
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(engine.times_used("AI4", "zhenli", "round"), 1)

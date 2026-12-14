"""The skills of 太阳精灵 (espeon): 远视 and 王牌."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, drive, option


def offered(engine, card_type: str) -> list[tuple[str, str]]:
    """What 王牌 offers the hero's only card as, for a card of ``card_type``: (the card, how it is played)."""
    return [(offer[1], offer[2]) for offer in engine.response_offers("P1", card_type)]


class YuanshiTests(SkillCase):
    def test_the_draw_phase_is_skipped_while_it_has_a_hand(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router())
        self.assertEqual(engine.state.turn_number, 5)                       # its next turn: the other seat's was played in between
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha"])
        self.assertEqual(self.said(engine, "太阳精灵摸了"), 0)
        self.told(engine, mark, "太阳精灵的回合结束。", "关羽的回合结束。", "太阳精灵的回合开始。", "太阳精灵发动远视，跳过摸牌阶段。")

    def test_with_no_hand_it_draws_two(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router())
        self.assertEqual(engine.state.turn_number, 5)
        self.assertEqual(self.hand_count(engine, "P1"), 2)
        self.assertEqual(self.said(engine, "远视"), 0)
        self.told(engine, mark, "太阳精灵的回合开始。", "太阳精灵摸了2张牌。")

    def test_losing_its_last_hand_card_draws_two_at_once(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.top(engine, "tao", "duel")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "duel"])         # drawn before the 杀 is resolved
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "太阳精灵发动远视，失去最后一张手牌，摸两张牌。", "太阳精灵摸2张牌。", "太阳精灵使用【杀】。",
                   "关羽受到太阳精灵造成的1点杀伤害，体力降至3。")

    def test_twice_a_turn_and_the_next_turn_draws_again(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.top(engine, "tao", "duel")
        mark = len(self.texts(engine))
        self.play(engine, "play:kill", Router())                            # the 杀 leaves: first draw of the turn
        for card_id in tuple(engine.hand("P1")):                            # the two drawn cards go, one by one
            drive(engine, engine._discard_with_loss_triggers(card_id))
        self.assertEqual(self.said(engine, "失去最后一张手牌"), 2)            # the second empty hand drew again
        for card_id in tuple(engine.hand("P1")):
            drive(engine, engine._discard_with_loss_triggers(card_id))
        self.assertEqual(self.said(engine, "失去最后一张手牌"), 2)            # twice a turn: the third is silent
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.finish_turn(engine, Router())                                  # to the hero's next turn: empty, so it draws
        self.top(engine, "tao", "duel")
        for card_id in tuple(engine.hand("P1")):
            drive(engine, engine._discard_with_loss_triggers(card_id))
        self.assertEqual(self.said(engine, "失去最后一张手牌"), 3)            # the next turn counts anew

    def test_a_card_shown_out_of_its_hand_by_another_skill_is_lost_where_it_goes(self) -> None:
        # 特攻 shows the last hand card and discards it: the loss is the discard, not the show, so 远视
        # draws its two at the discard, before the 杀 goes on to the 八卦阵 (the user's seventh list)
        engine = self.scene(("gardevoir", "espeon"))
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="spades")
        (tao,) = self.give(engine, "AI1", "tao", suit="hearts")
        self.equip(engine, "AI1", "bagua_formation")
        self.top(engine, "shan", "sha", "tao", suit="hearts")               # 远视 draws two, the judgement a hearts 桃
        mark = len(self.texts(engine))
        route = Router({"tegong": YES, "flash": "bagua"})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "tegong"), ("AI1", "flash")])
        self.assertEqual(self.zone(engine, tao), "discard_pile")
        self.assertEqual((self.hand_count(engine, "AI1"), self.kinds(engine, "AI1")), (2, ["shan", "sha"]))
        self.assertEqual(self.hp(engine, "AI1"), 3)                         # the judgement dodged the 杀
        self.assertEqual(self.lines(engine, mark), [
            "沙奈朵使用【杀】。",
            "太阳精灵展示【桃】（hearts:3）。",
            "沙奈朵发动特攻，展示的牌与此杀花色不同，弃置该牌。",
            "太阳精灵发动远视，失去最后一张手牌，摸两张牌。",
            "太阳精灵摸2张牌。",
            "太阳精灵弃置：【桃】。",
            "【杀】已锁定太阳精灵为实际目标。",
            "太阳精灵进行八卦阵判定，翻开【桃】（hearts:4）。",
            "八卦阵判定为红色，视为打出一张无色闪。",
        ])


class WangpaiTests(SkillCase):
    def test_its_only_hand_card_of_the_same_sort_answers_for_a_flash(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "sha")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"flash": lambda request: option(request, category="flash")})
        self.play(engine, "play:kill", route, seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.hand_count(engine, "P1"), 2)                  # 远视 drew two as the card left
        self.assertEqual(self.asked(route), [("P1", "flash")])
        self.told(engine, mark, "太阳精灵发动远视，失去最后一张手牌，摸两张牌。", "太阳精灵发动【王牌】，以此牌当【闪】打出。")

    def test_it_answers_as_a_kill_in_a_duel(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.give(engine, "AI1", "duel")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, category="kill")})
        self.play(engine, "play:duel", route, seat="AI1")
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (3, 3))
        self.assertEqual(self.asked(route), [("P1", "duel_kill")])
        self.told(engine, mark, "太阳精灵发动【王牌】，以此牌当【杀】打出。", "太阳精灵为决斗打出第1张【杀】。",
                   "关羽未能打出【杀】，受到太阳精灵造成的1点伤害。")

    def test_not_offered_with_two_cards_or_for_a_sort_that_is_not_the_cards(self) -> None:
        engine = self.scene(("espeon", "guanyu"))
        self.clear_hand(engine)
        (tao,) = self.give(engine, "P1", "tao")
        self.assertEqual(offered(engine, "shan"), [(tao, "王牌：当【闪】打出")])   # one basic card answers for another
        self.assertEqual(offered(engine, "sha"), [(tao, "王牌：当【杀】打出")])
        self.assertEqual(offered(engine, "negate"), [])                         # but for no trick
        self.assertEqual(offered(engine, "tao"), [])                            # nor for its own sort
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.assertEqual(offered(engine, "shan"), [])                           # two cards: nothing is offered
        self.clear_hand(engine)
        self.give(engine, "P1", "duel")
        self.assertEqual(offered(engine, "shan"), [])                           # a trick is no basic card

"""The skills of 美丽花 (bellossom): 生长, 茂盛 and the 花舞 it grants."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, clear_hand, drive, give, option, scene, seated

HEROES = ("bellossom", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 美丽花 with 曹操 next to it (the others ask nothing of their own)."""


def flowers_over(engine, *kinds: str) -> list[str]:
    """The hero has a 【花】 for each kind laid over its card, as 生长 lays them; their ids, the first laid first."""
    cards = give(engine, "P1", *kinds)
    drive(engine, engine.put(engine.skill_named("shengzhang"), "P1", "flower", cards), Router())
    return cards


def with_huawu(*kinds: str):
    """A scene where 茂盛 has happened at the start of the hero's turn: the hero has 花舞 and a 【花】 for each kind."""
    engine = scene(HEROES)
    clear_hand(engine)
    flowers_over(engine, *kinds)
    drive(engine, engine.fire("preparation", player="P1"), Router())
    return engine


class ShengzhangTests(SkillCase):
    """生长: whenever the hero uses or plays a clubs basic or trick card, it draws one and lays a card as a 【花】."""

    def test_a_clubs_card_used_lets_the_hero_draw_one_and_lay_a_flower(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "duel", suit="clubs")
        self.give(engine, "P1", "sha", "tao")
        self.top(engine, "shan")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"shengzhang": YES, "shengzhang:put": FIRST})
        self.acted(engine, "play:duel", route)
        self.assertEqual(self.asked(route), [("P1", "shengzhang"), ("P1", "shengzhang:put"), ("AI1", "jianxiong")])
        self.assertEqual(self.pile_kinds(engine, "P1", "flower"), ["sha"])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "shan"])         # drew one, laid the first of its cards
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.told(engine, mark, "使用【决斗】", "摸1张牌", "发动生长，将【杀】", "置于武将牌上方，称为【花】", "1点决斗伤害")

    def test_a_clubs_card_played_in_answer_counts_too(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        kill = self.give(engine, "P1", "sha", suit="clubs")[0]
        self.give(engine, "P1", "tao")
        self.top(engine, "shan")
        duel = self.give(engine, "AI1", "duel")[0]
        self.give(engine, "AI1", "tao")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"duel_kill": lambda request: option(request, value=kill),
                        "shengzhang": YES, "shengzhang:put": FIRST})
        self.acted(engine, f"play:duel:{duel}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [
            ("P1", "duel_kill"), ("P1", "shengzhang"), ("P1", "shengzhang:put"), ("AI1", "jianxiong")])
        self.assertEqual(self.pile_kinds(engine, "P1", "flower"), ["tao"])
        self.assertEqual(self.kinds(engine, "P1"), ["shan"])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 3))
        self.told(engine, mark, "摸1张牌", "称为【花】", "美丽花为决斗打出第1张【杀】", "曹操未能打出【杀】")

    def test_a_card_of_another_suit_an_equipment_card_or_a_decline_brings_nothing(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", suit="hearts")
        engine._player("P1").hp = 2
        route = Router({"shengzhang": YES})
        self.acted(engine, "play:tao", route)
        self.assertEqual((self.asked(route), self.hp(engine, "P1")), ([], 3))
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "crossbow", suit="clubs")                   # an equipment card is neither
        route = Router({"shengzhang": YES})
        self.acted(engine, "equip:", route)
        self.assertEqual((self.asked(route), self.kinds(engine, "P1", equipment=True)), ([], ["crossbow"]))
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="clubs")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"shengzhang": PASS, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("P1", "shengzhang"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual((engine.piles_of("P1"), self.kinds(engine, "P1")), ((), []))
        self.assertEqual(self.said(engine, "摸1张牌"), 0)


class MaoshengTests(SkillCase):
    """茂盛: at the start of its turn with three 【花】 or more the hero loses one of its most vigour and gains 花舞.
    It happens once a game."""

    def test_with_three_flowers_at_the_turns_start_the_hero_awakens_and_gets_huawu(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        flowers_over(engine, "tao", "shan", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "huawu")])              # the skill just gained asks at once
        self.assertEqual(engine.skills_of("P1"), ("shengzhang", "maosheng", "huawu"))
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
        self.assertTrue(engine.spent("P1", "maosheng"))
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:")], ["skill:huawu"])
        self.assertEqual(self.lines(engine, mark), [
            "美丽花发动茂盛，减1点体力上限，获得【花舞】。",
            "美丽花减1点体力上限（当前3/3）。",
            "美丽花获得【花舞】。",
        ])

    def test_it_does_not_awaken_with_two_flowers_nor_a_second_time(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        flowers_over(engine, "tao", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(engine.skills_of("P1"), ("shengzhang", "maosheng"))
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (4, 4))
        self.assertFalse(engine.spent("P1", "maosheng"))
        flowers_over(engine, "sha")
        self.fired(engine, "preparation", "P1", Router({"huawu": PASS}))
        self.assertTrue(engine.spent("P1", "maosheng"))
        engine.state.turn_number += 1
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"huawu": PASS}))
        self.assertEqual((engine._player("P1").max_hp, self.lines(engine, mark)), (3, []))


class HuawuTests(SkillCase):
    """花舞 (had after 茂盛): in a phase of the hero's own turn it may drop a 【花】 for what the phase does: draw one
    at the start or the end, replace a judgement card, draw one less and recover one, make the next 杀 deal one more,
    or cancel the discard phase with a 五谷丰登."""

    def test_in_the_play_phase_a_flower_makes_the_next_kill_of_the_turn_deal_one_more(self) -> None:
        engine = with_huawu("tao", "shan", "sha", "tao")
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "tao")
        self.equip(engine, "P1", "crossbow")
        mark = len(self.texts(engine))
        route = Router({"huawu:play": FIRST})
        self.acted(engine, "skill:huawu", route)
        self.assertEqual(self.asked(route), [("P1", "huawu:play")])
        self.assertEqual(len(self.pile(engine, "P1", "flower")), 3)
        self.assertEqual(self.lines(engine, mark), ["美丽花发动花舞，弃置一张【花】，使下一张【杀】伤害+1。",
                                                    "美丽花弃置：【桃】。"])           # the discard is public (2026-12-13)
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", Router())
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.lines(engine, mark), [
            "美丽花使用【杀】。", "【杀】已锁定曹操为实际目标。", "曹操受到美丽花造成的2点杀伤害，体力降至2。"])
        mark = len(self.texts(engine))
        self.acted(engine, "play:kill", Router())                            # the 杀 after it deals one, as ever
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.lines(engine, mark), [
            "美丽花使用【杀】。", "【杀】已锁定曹操为实际目标。", "曹操受到美丽花造成的1点杀伤害，体力降至1。"])

    def test_at_the_start_and_the_end_of_its_turn_a_flower_may_be_dropped_to_draw_one(self) -> None:
        engine = with_huawu("tao", "shan", "sha")
        self.top(engine, "tao", "duel")
        mark = len(self.texts(engine))
        route = Router({"huawu": YES, "huawu:draw": FIRST})
        self.fired(engine, "turn_ended", "P1", route)
        engine._phase_serial += 1                                   # the end phase is over: the preparation is another
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "huawu"), ("P1", "huawu:draw")] * 2)
        self.assertEqual(len(self.pile(engine, "P1", "flower")), 1)
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "duel"])
        self.assertEqual((self.said(engine, "弃置一张【花】，摸一张牌"), self.said(engine, "摸1张牌")), (2, 2))
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([], []))   # once a phase: not offered again
        engine._phase_serial += 1                                          # the end phase is another phase
        route = Router({"huawu": PASS})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([("P1", "huawu")], []))
        self.assertEqual(len(self.pile(engine, "P1", "flower")), 1)

    def test_it_is_not_offered_at_the_end_of_another_seats_turn(self) -> None:
        engine = with_huawu("tao", "shan", "sha")
        self.top(engine, "tao")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"huawu": YES, "huawu:draw": FIRST})
        self.fired(engine, "turn_ended", "AI1", route)                       # its own turn only, as the text says
        self.assertEqual((self.asked(route), self.lines(engine, mark)), ([], []))
        self.assertEqual((len(self.pile(engine, "P1", "flower")), self.kinds(engine, "P1")), (3, []))

    def test_a_judgement_may_be_replaced_by_a_flower(self) -> None:
        engine = with_huawu("tao", "shan", "sha", "tao")
        hearts = next(card for card in self.pile(engine, "P1", "flower") if self.suit_of(engine, card) == "hearts")
        self.top(engine, "shan")
        mark = len(self.texts(engine))
        route = Router({"huawu:judge": lambda request: option(request, value=hearts)})   # the flower is the question
        card = self.drive(engine, engine.judge("P1", "闪电"), route)
        self.assertEqual(self.asked(route), [("P1", "huawu:judge")])
        self.assertEqual(card, hearts)
        self.assertEqual(self.zone(engine, card), "resolving")
        self.assertEqual(len(self.pile(engine, "P1", "flower")), 3)
        self.assertEqual(self.lines(engine, mark), [
            "美丽花发动花舞，以【桃】（hearts:3）替换判定牌。",
            "美丽花进行闪电判定，翻开【桃】（hearts:3）。",
        ])
        self.drive(engine, engine.discard(card), Router())                  # as the end of a judgement does
        self.drive(engine, engine.draw("P1", 1, "test"), Router())           # nothing was drawn for the judgement
        self.assertEqual((self.zone(engine, card), self.kinds(engine, "P1")), ("discard_pile", ["shan"]))

    def test_in_the_draw_phase_a_flower_may_be_dropped_to_draw_one_less_and_recover_one(self) -> None:
        engine = with_huawu("tao", "shan", "sha")
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"huawu": YES, "huawu:draw_less": FIRST})
        said = self.fired(engine, "draw_phase", "P1", route, count=2, skip=False)
        self.assertEqual(self.asked(route), [("P1", "huawu"), ("P1", "huawu:draw_less")])
        self.assertEqual((said.count, said.skip), (1, False))               # what the engine then draws by
        self.assertEqual((self.hp(engine, "P1"), len(self.pile(engine, "P1", "flower"))), (3, 2))
        self.assertEqual(self.lines(engine, mark), [
            "美丽花发动花舞，弃置一张【花】，少摸一张牌并回复1点体力。",
            "美丽花弃置：【桃】。",                    # the discard is public (2026-12-13)
            "美丽花回复1点体力，当前3/3。",
        ])
        route = Router()
        said = self.fired(engine, "draw_phase", "P1", route, count=2, skip=False)
        self.assertEqual((self.asked(route), said.count), ([], 2))          # once a phase: not offered again
        engine._phase_serial += 1
        route = Router({"huawu": PASS})
        said = self.fired(engine, "draw_phase", "P1", route, count=2, skip=False)
        self.assertEqual((self.asked(route), said.count), ([("P1", "huawu")], 2))   # the next phase asks again

    def test_in_the_discard_phase_a_flower_cancels_the_discard_and_stands_for_a_harvest(self) -> None:
        engine = with_huawu("tao", "shan", "sha")
        self.give(engine, "P1", "tao", "tao", "tao", "tao", "tao")           # one more than its vigour
        for seat in ("AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        mark = len(self.texts(engine))
        answers = iter(["yes"])                                             # yes to the discard phase's, then no more
        route = Router({"huawu": lambda request: next(answers, None)})
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route)[:3], [("P1", "huawu"), ("P1", "huawu:discard"), ("P1", "harvest_pick")])
        self.assertEqual(sum(1 for _, kind in self.asked(route) if kind == "harvest_pick"), 5)
        self.assertEqual((self.said(engine, "弃牌阶段被取消"), self.said(engine, "五谷丰登展示"),
                          self.said(engine, "美丽花弃置：")), (1, 1, 1))   # the cancelled discard was named (2026-12-13)
        self.assertEqual(len(self.pile(engine, "P1", "flower")), 2)
        self.assertEqual(self.hand_count(engine, "P1"), 8)                   # five kept, one of the 五谷, two drawn
        self.assertEqual(engine.state.current_player_id, "P1")
        self.told(engine, mark, "弃置一张【花】，跳过弃牌并视为使用【五谷丰登】", "视为使用【五谷丰登】",
                  "美丽花的弃牌阶段被取消")

    def test_the_person_s_段_of_a_flower_dropped_throws_the_flower_away_and_names_it_as_a_card(self) -> None:
        """For the person a 【花】 dropped at a timing is one 段 (2026-12-22): what it gives back is what its one place chose,
        the 【花】 goes to the discard pile, and the lines name it as every discarded card is named.  (Until 2026-12-24 the
        place's answer was read as the cards themselves: the 【花】 stayed over the hero's card while its effect was had, and
        the line of the log carried what was not a card's id -- a page could not draw the game past that line, and the seat
        played for the person drew its card for nothing.  Found on 2026-12-24 by the tests of the desktop page, where the pack
        L00 had moved their games; what ``tmp/probe_person_fix.py`` of the round's folder printed.)"""
        engine = seated(with_huawu("tao", "shan", "sha"))
        peach, flash, kill = self.pile(engine, "P1", "flower")
        self.top(engine, "tao", "duel")
        mark = len(self.texts(engine))
        route = Router({"huawu:draw": lambda request: f"discard:{peach}"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual([(request.player_id, request.kind, [option.choice_id for option in request.options]) for request in route.asked],
                         [("P1", "huawu:draw", ["pass", f"discard:{peach}", f"discard:{flash}", f"discard:{kill}"])])
        self.assertEqual((self.pile(engine, "P1", "flower"), self.zone(engine, peach), self.kinds(engine, "P1")),
                         ((flash, kill), "discard_pile", ["tao"]))
        self.told(engine, mark, "美丽花发动花舞，弃置一张【花】，摸一张牌。", "美丽花弃置：【桃】。", "美丽花摸1张牌。")
        self.assertEqual(engine.logs[mark].cards, (peach,))
        # the two other effects read their place the same way: the healing in the draw phase, the harvest in the discard phase
        engine = seated(with_huawu("tao", "shan", "sha"))
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"huawu:draw_less": lambda request: f"discard:{flash}"})
        said = self.fired(engine, "draw_phase", "P1", route, count=2, skip=False)
        self.assertEqual((said.count, self.hp(engine, "P1"), self.pile(engine, "P1", "flower"), self.zone(engine, flash)),
                         (1, 3, (peach, kill), "discard_pile"))
        self.told(engine, mark, "美丽花发动花舞，弃置一张【花】，少摸一张牌并回复1点体力。", "美丽花弃置：【闪】。",
                  "美丽花回复1点体力，当前3/3。")
        engine = seated(with_huawu("tao", "shan", "sha"))
        self.give(engine, "P1", "tao", "tao", "tao", "tao", "tao")           # one more than its vigour
        for seat in ("AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        mark = len(self.texts(engine))
        route = Router({"huawu:discard": lambda request: f"discard:{peach}"})
        self.finish_turn(engine, route)
        self.assertEqual([(seat, kind) for seat, kind in self.asked(route)], [("P1", "huawu:discard"), ("P1", "harvest_pick"),
                                                                           ("P1", "huawu:draw"), ("P1", "huawu:draw"), ("P1", "huawu:draw_less")])
        self.assertEqual((self.pile(engine, "P1", "flower"), self.zone(engine, peach)), ((flash, kill), "discard_pile"))
        self.told(engine, mark, "美丽花发动花舞，弃置一张【花】，跳过弃牌并视为使用【五谷丰登】。", "美丽花弃置：【桃】。",
                  "美丽花发动花舞，视为使用【五谷丰登】。", "美丽花的弃牌阶段被取消。")

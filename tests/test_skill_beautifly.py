"""The skills of 狩猎凤蝶 (beautifly): 蜕皮, 蝶舞 and the 轻羽 it grants."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, drive, give, option, seated

HEROES = ("beautifly", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 狩猎凤蝶 with 曹操 next to it (the others ask nothing of their own)."""


def feathers_over(engine, *kinds: str) -> list[str]:
    """The hero has a 【羽】 for each kind laid over its card, as 蜕皮 lays them; their ids, the first laid first."""
    cards = give(engine, "P1", *kinds)
    drive(engine, engine.put(engine.skill_named("tuipi"), "P1", "feather", cards), Router())
    return cards


class TuipiTests(SkillCase):
    """蜕皮: once a turn, at the start or the end of its turn, the hero drops a card of its areas and draws one.
    An equipment or judgement card so dropped lets it lay the card drawn as a 【羽】 -- the first of the game
    draws one more --, and the holder of 【羽】 picks one of three gains."""

    def test_the_hero_may_drop_a_card_and_draw_one_at_the_start_or_the_end_of_its_turn(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router({"tuipi:card": FIRST})                         # the card is the question: no 是否发动 before it
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "tuipi:card")])
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])
        self.assertEqual(engine.piles_of("P1"), ())                            # a hand card gives no 【羽】
        self.told(engine, mark, "发动蜕皮，弃置【桃】", "摸1张牌")
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        mark = len(self.texts(engine))
        route = Router({"tuipi:card": PASS})                            # 不发动: the use of the turn is not spent
        self.fired(engine, "preparation", "P1", route)
        self.fired(engine, "turn_ended", "P1", route)                          # it is offered again at the end
        self.assertEqual(self.asked(route), [("P1", "tuipi:card"), ("P1", "tuipi:card")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.assertEqual(self.lines(engine, mark), [])
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        route = Router({"tuipi:card": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                               # nothing to drop: not asked

    def test_a_cut_card_is_not_dropped(self) -> None:
        """A card marked 切裂 (猫鼬斩's 撕裂) stays with its holder: it is not among the cards the hero may drop.  Where
        it is the only one the hero has, the hero is not asked at all and its use of the turn is not spent (until
        2026-12-16 the card was asked for, nothing was chosen, and the skill came apart on the empty answer)."""
        for cards, asked in ((1, []), (2, [("P1", "tuipi:card"), ("P1", "tuipi"), ("P1", "tuipi:effect")])):
            with self.subTest(cards=cards):
                engine = self.scene(HEROES)
                self.clear_hand(engine)
                self.top(engine, "shan")
                cut, *rest = self.equip(engine, "P1", "jueying", *(["crossbow"] * (cards - 1)))
                engine.cut("P1", cut)
                mark = len(self.texts(engine))
                route = Router({"tuipi": YES, "tuipi:card": FIRST, "tuipi:effect": "hand"})
                self.fired(engine, "preparation", "P1", route)
                self.assertEqual(self.asked(route), asked)
                if cards == 1:
                    self.assertEqual((self.lines(engine, mark), engine.times_used("P1", "tuipi", "turn"), self.cards(engine, "P1", equipment=True)),
                                     ([], 0, [cut]))
                else:
                    self.assertEqual([item.choice_id for request in route.asked if request.kind == "tuipi:card" for item in request.options],
                                     ["pass", "discard:" + rest[0]])           # 不发动, then the cards that may be dropped
                    self.told(engine, mark, "发动蜕皮，弃置【诸葛连弩】", "将【闪】（hearts:2）置于武将牌上方，称为【羽】")
                    self.assertEqual(self.cards(engine, "P1", equipment=True)[-1], cut)          # the marked one stays equipped
                    self.assertEqual(self.pile_kinds(engine, "P1", "feather"), ["shan"])
                    self.assertEqual(engine.times_used("P1", "tuipi", "turn"), 1)

    def test_an_equipped_card_dropped_lets_the_hero_lay_the_card_drawn_as_a_feather_and_draw_one_more_once_a_game(self) -> None:
        effects = (("kill", 2, 3, [1, 2, 1, 2], ("AI1", "AI3")),
                   ("hand", 1, 4, [1, 2, 1, 2], ("AI1", "AI3")),
                   ("distance", 1, 3, [1, 1, 1, 1], ("AI1", "AI2", "AI4", "AI3")))
        for effect, kills, hand, distances, targets in effects:
            with self.subTest(effect=effect):
                engine = self.scene(HEROES)
                self.clear_hand(engine)
                crossbow = self.equip(engine, "P1", "crossbow")[0]
                self.give(engine, "P1", "tao")
                self.top(engine, "shan", "draw_two")   # the extra draw of the first 【羽】 is pinned too
                mark = len(self.texts(engine))
                route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=crossbow),
                                "tuipi:effect": effect})
                self.fired(engine, "preparation", "P1", route)
                self.assertEqual(self.asked(route), [
                    ("P1", "tuipi:card"), ("P1", "tuipi"), ("P1", "tuipi:effect")])
                self.assertEqual(len(self.pile(engine, "P1", "feather")), 1)
                self.assertEqual(self.pile_kinds(engine, "P1", "feather"), ["shan"])       # the card drawn, laid
                self.assertEqual(self.kinds(engine, "P1"), ["tao", "draw_two"])            # the first 【羽】 drew one more
                self.assertEqual(engine.modify("kill_limit", 1, player="P1"), kills)       # 杀 in a play phase
                self.assertEqual(engine.modify("hand_limit", 3, player="P1"), hand)           # cards kept at 3 vigour
                self.assertEqual([engine.distance("P1", seat) for seat in ("AI1", "AI2", "AI3", "AI4")], distances)
                self.assertEqual(engine.kill_targets("P1"), targets)
                self.told(engine, mark, "发动蜕皮，弃置【诸葛连弩】", "本局首次获得【羽】，额外摸一张牌",
                          "将【闪】（hearts:2）置于武将牌上方，称为【羽】")
        # the second feather of the game draws no more
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.give(engine, "P1", "tao")
        self.top(engine, "shan")
        route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=crossbow),
                        "tuipi:effect": "kill"})
        self.fired(engine, "preparation", "P1", route)
        engine.state.turn_number += 1
        axe = self.equip(engine, "P1", "axe")[0]
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=axe),
                        "tuipi:effect": "hand"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])                    # one drawn and laid, no more drawn
        self.assertEqual(len(self.pile(engine, "P1", "feather")), 2)

    def test_a_second_feather_lets_the_holder_choose_again_and_it_happens_once_a_turn(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.give(engine, "P1", "tao")
        self.top(engine, "shan")
        route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=crossbow),
                        "tuipi:effect": "kill"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual((engine.flag("P1", "tuipi_effect"), engine.flag("P1", "tuipi_count")), ("kill", 1))
        route = Router({"tuipi": YES})
        self.fired(engine, "turn_ended", "P1", route)                           # once a turn: not offered again
        self.assertEqual(self.asked(route), [])
        engine.state.turn_number += 1                                          # the next turn
        axe = self.equip(engine, "P1", "axe")[0]
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.top(engine, "sha")
        mark = len(self.texts(engine))
        route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=axe),
                        "tuipi:effect": "hand"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([request.message for request in route.asked if request.kind == "tuipi:effect"],
                         ["你有2张【羽】；选择一项增益。"])
        self.assertEqual(len(self.pile(engine, "P1", "feather")), 2)
        self.assertEqual((engine.flag("P1", "tuipi_effect"), engine.flag("P1", "tuipi_count")), ("hand", 2))
        self.assertEqual(engine.modify("kill_limit", 1, player="P1"), 1)       # the first effect is gone
        self.assertEqual(engine.modify("hand_limit", 4, player="P1"), 5)
        self.told(engine, mark, "发动蜕皮，弃置【贯石斧】", "摸1张牌", "置于武将牌上方，称为【羽】")


    def test_after_蝶舞_the_person_s_段_names_whose_card_the_feather_is_laid_over(self) -> None:
        """After 蝶舞 the person names whose card the 【羽】 is laid over in one 段 (2026-12-22): what it gives back is what its
        one place chose, and the 【羽】 is laid over that seat's card, the first of the game drawing one more for the hero.
        (Until 2026-12-24 the place's answer was read as the seat itself: the rules came apart on what was not a seat, and a
        page was put back at the set-up.  Found on 2026-12-24 beside 花舞's, by the probes of the round's folder;
        ``tmp/probe_person_fix.py``.)"""
        engine = seated(self.scene(HEROES))
        self.clear_hand(engine)
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        peach = self.give(engine, "P1", "tao")[0]
        self.top(engine, "shan", "draw_two")
        engine.set_flag("P1", "diewu", True)
        mark = len(self.texts(engine))
        route = Router({"tuipi:card": lambda request: option(request, value=crossbow), "tuipi:give": "target:AI1"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([(request.player_id, request.kind, [option.choice_id for option in request.options]) for request in route.asked],
                         [("P1", "tuipi:card", ["pass", f"discard:{peach}", f"discard:{crossbow}"]),
                          ("P1", "tuipi:give", ["pass", "target:P1", "target:AI1", "target:AI2", "target:AI4", "target:AI3"])])
        self.assertEqual((self.pile(engine, "P1", "feather"), self.pile(engine, "AI1", "feather")),
                         ((), ("card:hearts_2_standard_1",)))                       # the card drawn, laid over 曹操's card
        self.assertEqual((self.kinds(engine, "P1"), self.zone(engine, crossbow)), (["tao", "draw_two"], "discard_pile"))
        self.assertEqual((engine.modify("kill_limit", 1, player="AI1"), engine.modify("kill_limit", 1, player="P1")),
                         (2, 1))                                                    # whose 【羽】 it is chooses what it does
        self.assertEqual((engine.times_used("P1", "tuipi", "turn"), engine.flag("P1", "tuipi_first_feather")), (1, True))
        self.told(engine, mark, "狩猎凤蝶发动蜕皮，弃置【诸葛连弩】。", "狩猎凤蝶摸1张牌。", "本局首次获得【羽】，额外摸一张牌",
                  "狩猎凤蝶发动蜕皮，将【闪】（hearts:2）置于曹操的武将牌上方，称为【羽】。")


class DiewuTests(SkillCase):
    """蝶舞: at the start of its turn with two 【羽】 or more the hero loses one of its most vigour and gains 轻羽;
    from then on a 【羽】 蜕皮 lays may be laid over any character's card.  It happens once a game."""

    def test_with_two_feathers_at_the_turns_start_the_hero_awakens_and_gets_qingyu(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        feathers_over(engine, "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"qingyu": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qingyu")])                # asked at once, after 蝶舞
        self.assertEqual(engine.skills_of("P1"), ("tuipi", "diewu", "qingyu"))
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (3, 3))
        self.assertTrue(engine.spent("P1", "diewu"))
        self.assertEqual(self.lines(engine, mark), [
            "狩猎凤蝶发动蝶舞，减1点体力上限，获得【轻羽】；此后获得【羽】时可置于任意角色处。",
            "狩猎凤蝶减1点体力上限（当前3/3）。",
            "狩猎凤蝶获得【轻羽】。",
        ])

    def test_it_does_not_awaken_with_one_feather_nor_a_second_time(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        feathers_over(engine, "tao")
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(engine.skills_of("P1"), ("tuipi", "diewu"))
        self.assertEqual((self.hp(engine, "P1"), engine._player("P1").max_hp), (4, 4))
        self.assertFalse(engine.spent("P1", "diewu"))
        self.assertEqual(self.lines(engine, mark), [])
        feathers_over(engine, "shan")
        self.fired(engine, "preparation", "P1", Router({"qingyu": PASS}))
        self.assertTrue(engine.spent("P1", "diewu"))
        engine.state.turn_number += 1
        mark = len(self.texts(engine))
        route = Router({"qingyu": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qingyu")])
        self.assertEqual(self.lines(engine, mark), [])                         # no second 蝶舞
        self.assertEqual(engine._player("P1").max_hp, 3)

    def test_after_the_awakening_a_feather_laid_by_tuipi_may_be_laid_over_any_characters_card_and_the_holder_picks(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        feathers_over(engine, "tao", "shan")
        self.fired(engine, "preparation", "P1", Router({"qingyu": PASS}))
        crossbow = self.equip(engine, "P1", "crossbow")[0]
        self.clear_hand(engine)
        self.top(engine, "tao")
        self.top(engine, "shan")
        mark = len(self.texts(engine))
        route = Router({"tuipi": YES, "tuipi:card": lambda request: option(request, value=crossbow),
                        "tuipi:give": lambda request: option(request, value="AI3"), "qingyu": PASS,
                        "ask:tuipi:effect": "hand"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([(seat, kind) for seat, kind in self.asked(route) if seat == "P1"], [
            ("P1", "tuipi:card"), ("P1", "tuipi"), ("P1", "tuipi:give"),       # the 置羽 question is the seat ask now
            ("P1", "qingyu")])
        self.assertEqual(self.asked(route)[-2], ("AI3", "ask:tuipi:effect"))   # the holder picks the gain
        self.assertEqual(len(self.pile(engine, "P1", "feather")), 2)           # the hero's own are as they were
        self.assertEqual(self.pile_kinds(engine, "AI3", "feather"), ["shan"])
        self.assertEqual((engine.flag("AI3", "tuipi_effect"), engine.flag("AI3", "tuipi_count")), ("hand", 1))
        self.assertEqual(engine.modify("hand_limit", 3, player="AI3"), 4)      # the gain is the holder's
        self.assertEqual(engine.modify("hand_limit", 3, player="P1"), 3)       # and not the hero's
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])
        self.told(engine, mark, "弃置【诸葛连弩】", "本局首次获得【羽】，额外摸一张牌", "置于关羽的武将牌上方，称为【羽】")


class QingyuTests(SkillCase):
    """轻羽 (had after 蝶舞): at the start of its turn the hero may drop a 【羽】 and has 轻身 and 轻快 until the
    turn ends; it then says again what the 【羽】 it has left do for it."""

    def test_a_feather_dropped_gives_qingshen_and_qingkuai_until_the_turn_ends(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        feathers = feathers_over(engine, "tao", "shan", "sha")
        mark = len(self.texts(engine))
        route = Router({"qingyu": YES, "tuipi:effect": "hand"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qingyu"), ("P1", "tuipi:effect")])
        self.assertEqual(engine.skills_of("P1"), ("tuipi", "diewu", "qingyu", "qingshen", "qingkuai"))
        self.assertEqual(self.pile(engine, "P1", "feather"), tuple(feathers[1:]))   # the first laid is dropped
        self.assertEqual(self.zone(engine, feathers[0]), "discard_pile")
        self.assertEqual((engine.flag("P1", "tuipi_effect"), engine.flag("P1", "tuipi_count")), ("hand", 2))
        self.told(engine, mark, "发动蝶舞", "获得【轻羽】", "获得【轻身】", "获得【轻快】")
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "qingyu")])                # at the next turn's start again
        self.assertEqual(engine.skills_of("P1"), ("tuipi", "diewu", "qingyu"))
        self.assertEqual(self.lines(engine, mark)[:2], ["狩猎凤蝶不再拥有【轻身】。", "狩猎凤蝶不再拥有【轻快】。"])

    def test_declining_leaves_the_feathers(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        feathers = feathers_over(engine, "tao", "shan", "sha")
        route = Router({"qingyu": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "qingyu")])
        self.assertEqual(engine.skills_of("P1"), ("tuipi", "diewu", "qingyu"))
        self.assertEqual(self.pile(engine, "P1", "feather"), tuple(feathers))
        self.assertEqual(self.said(engine, "轻身"), 0)

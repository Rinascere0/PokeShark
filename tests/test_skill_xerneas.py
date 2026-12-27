"""The skills of 哲尔尼亚斯 (xerneas): 地控, the locked 妖精, and the legendary 永生."""

from __future__ import annotations

from tests.skill_case import FIRST, YES, Router, SkillCase, asked, option, play

KALOS = ("xerneas", "caocao", "caocao", "caocao", "yveltal")        # 伊裴尔塔尔 sits out of reach, at AI4
LIFE = "life"
USED = "dikong_used"


class DikongTests(SkillCase):
    def set_life(self, engine, *cards: str) -> None:
        self.drive(engine, engine.to_pile("P1", LIFE, tuple(cards)))

    def test_the_turn_end_sets_life(self) -> None:
        engine = self.scene(KALOS)
        given = self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router({
            "dikong:life": lambda r: (option(r, value=given[0]), option(r, value=given[1])),
        }))
        self.told(engine, mark, "发动地控，将2张牌置为【生】")
        self.assertEqual(self.pile(engine, "P1", LIFE), tuple(given))

    def test_the_turn_end_may_set_none(self) -> None:
        engine = self.scene(KALOS)
        self.give(engine, "P1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"dikong:life": "pass"})
        self.fired(engine, "turn_ended", "P1", route)
        self.assertEqual([(seat, kind) for seat, kind in asked(route)], [("P1", "dikong:life")])
        self.assertEqual(self.pile(engine, "P1", LIFE), ())
        self.assertEqual([line for line in self.lines(engine, mark) if "地控" in line], [])

    def test_at_most_three(self) -> None:
        engine = self.scene(KALOS)
        self.give(engine, "P1", "tao", "shan", "shan", "shan")
        seen = []

        def three(request):
            seen.append((request.min_choices, request.max_choices))
            return tuple(item.choice_id for item in request.options if item.category == "put")[:3]

        self.fired(engine, "turn_ended", "P1", Router({"dikong:life": three}))
        self.assertEqual(seen, [(0, 3)])       # the way out, or one to three
        self.assertEqual(len(self.pile(engine, "P1", LIFE)), 3)

    def test_a_dying_seat_is_healed_by_a_life_and_a_peach(self) -> None:
        engine = self.scene(KALOS)
        peach = self.give(engine, "P1", "tao")[0]
        life_card = self.give(engine, "P1", "shan")[0]
        self.set_life(engine, life_card)
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.assertTrue(self.harm(engine, None, "AI1", 4, Router({"dikong": YES})))
        self.told(engine, mark, "发动地控，弃置一张【生】", "发动地控，对曹操使用一张【桃】", "脱离濒死")
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.pile(engine, "P1", LIFE), ())
        self.assertNotIn(peach, self.cards(engine, "P1"))
        self.assertEqual(engine.flag("P1", USED), (1,))

    def test_a_hit_is_one_more_for_a_life(self) -> None:
        engine = self.scene(KALOS)
        self.clear_hand(engine, "P1")            # the deal of the deck 军争 holds a 火杀: the play takes its action
        life_card = self.give(engine, "P1", "shan")[0]
        self.set_life(engine, life_card)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", Router({"dikong": YES})))
        self.told(engine, mark, "发动地控，弃置一张【生】", "曹操受到哲尔尼亚斯造成的2点杀伤害")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(engine.flag("P1", USED), (2,))

    def test_a_hand_lost_away_draws_two_for_a_life(self) -> None:
        engine = self.scene(KALOS)
        life_card = self.give(engine, "P1", "shan")[0]
        self.set_life(engine, life_card)
        before = self.hand_count(engine, "AI1")
        mark = len(self.texts(engine))
        self.fired(engine, "hand_lost", "AI1", Router({"dikong": YES}), count=2)
        self.told(engine, mark, "发动地控，弃置一张【生】", "曹操摸2张牌")
        self.assertEqual(self.hand_count(engine, "AI1"), before + 2)
        self.assertEqual(engine.flag("P1", USED), (3,))

    def test_a_choice_is_offered_once_a_round(self) -> None:
        engine = self.scene(KALOS)
        given = self.give(engine, "P1", "shan", "shan", "shan")
        self.set_life(engine, *given)
        before = self.hand_count(engine, "AI1")
        first = Router({"dikong": YES})
        self.fired(engine, "hand_lost", "AI1", first, count=1)     # the third choice
        self.assertEqual([kind for _seat, kind in asked(first)], ["dikong"])
        self.assertEqual(self.hand_count(engine, "AI1"), before + 2)
        second = Router({"dikong": YES})
        self.fired(engine, "hand_lost", "AI1", second, count=1)    # the same choice again: not offered
        self.assertEqual([kind for _seat, kind in asked(second)], [])
        self.assertEqual(self.hand_count(engine, "AI1"), before + 2)
        self.assertEqual(engine.flag("P1", USED), (3,))


class YaojingTests(SkillCase):
    def set_life(self, engine, *cards: str) -> None:
        self.drive(engine, engine.to_pile("P1", LIFE, tuple(cards)))

    def test_the_life_is_spent_for_cards_at_the_preparation(self) -> None:
        engine = self.scene(KALOS)
        life_card = self.give(engine, "P1", "shan")[0]
        self.set_life(engine, life_card)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        labels = []

        def choose(request) -> str:
            labels.extend(item.label for item in request.options)
            return "draw"

        self.fired(engine, "preparation", "P1", Router({"yaojing:choose": choose}))
        self.told(engine, mark, "发动妖精，弃置所有【生】（1张）", "哲尔尼亚斯摸1张牌")
        self.assertEqual(labels, ["摸1张牌"])                       # never the draft's ① and ② (2026-12-20)
        self.assertEqual((self.hand_count(engine, "P1"), self.pile(engine, "P1", LIFE)), (before + 1, ()))

    def test_the_wounded_are_healed_instead(self) -> None:
        engine = self.scene(KALOS)
        given = self.give(engine, "P1", "tao", "shan")
        self.set_life(engine, *given)               # two lives: two seats may be healed
        self.harm(engine, None, "AI1", 1, None)
        self.harm(engine, None, "AI2", 1, None)
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (3, 3))
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({
            "yaojing:choose": "heal",
            "yaojing:heal": lambda r: (option(r, value="AI2"), option(r, value="AI1")),
        }))
        self.told(engine, mark, "发动妖精，弃置所有【生】（2张）")
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "AI2")), (4, 4))

    def test_no_life_the_preparation_asks_nothing(self) -> None:
        engine = self.scene(KALOS)
        route = Router()
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual([kind for _seat, kind in asked(route) if "yaojing" in kind], [])


class YongshengTests(SkillCase):
    SCENE = ("yveltal", "xerneas", "caocao", "caocao", "caocao")

    def test_the_ending_kalos_seat_fills_the_life_and_heals(self) -> None:
        engine = self.scene(self.SCENE)
        engine.designate_leader("AI1")           # 哲尔尼亚斯 at AI1 holds 永生
        self.drive(engine, engine.to_pile("AI1", LIFE, tuple(self.give(engine, "AI1", "shan")[:1])))
        self.clear_hand(engine, "P1")
        placed = self.give(engine, "P1", "tao")[0]
        self.harm(engine, None, "P1", 1, None)   # wounded: 3 of 4
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router({"ask:yongsheng:place": lambda r: option(r, value=placed)}))
        self.told(engine, mark, "伊裴尔塔尔发动永生，将【桃】置为哲尔尼亚斯的【生】", "伊裴尔塔尔回复1点体力")
        self.assertEqual(self.hp(engine, "P1"), 4)
        self.assertEqual(len(self.pile(engine, "AI1", LIFE)), 2)
        self.assertEqual(engine.times_used("AI1", "yongsheng", "round"), 1)

    def test_one_life_is_not_enough_to_heal(self) -> None:
        engine = self.scene(self.SCENE)
        engine.designate_leader("AI1")
        self.clear_hand(engine, "P1")
        placed = self.give(engine, "P1", "tao")[0]
        self.harm(engine, None, "P1", 1, None)
        mark = len(self.texts(engine))
        self.fired(engine, "turn_ended", "P1", Router({"ask:yongsheng:place": lambda r: option(r, value=placed)}))
        self.told(engine, mark, "伊裴尔塔尔发动永生，将【桃】置为哲尔尼亚斯的【生】")
        self.assertEqual((self.hp(engine, "P1"), self.pile(engine, "AI1", LIFE)), (3, (placed,)))

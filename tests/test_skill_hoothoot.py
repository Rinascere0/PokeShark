"""The skills of 猫头夜鹰 (hoothoot): 不眠."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

DUEL = ("hoothoot", "caocao")


class BumianTests(SkillCase):
    def test_cards_are_turned_over_until_a_usable_one_comes_and_that_one_is_taken(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "shan", "tao")
        shan, tao, sha = self.top(engine, "shan", "tao", "sha")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:bumian", route)
        # the hand's 闪 and 桃 are of no use now: the take may be used at once, and saying no keeps it
        self.assertEqual(self.asked(route), [("P1", "bumian")])
        self.assertEqual(self.kinds(engine, "P1"), ["shan", "tao", "sha"])
        self.assertEqual([self.zone(engine, card) for card in (shan, tao, sha)],
                         ["discard_pile", "discard_pile", "P1.hand"])
        self.told(engine, mark, "猫头夜鹰展示所有手牌", "亮出【闪】（hearts:2）", "亮出【桃】（hearts:4）", "亮出【杀】（spades:7）",
                  "获得【杀】（spades:7），其余2张置入弃牌堆")
        self.assertNotIn("skill:bumian", self.action_ids(engine))      # once a play phase
        self.assertEqual(engine.times_used("P1", "bumian", "play"), 1)

    def test_a_hand_with_a_usable_card_is_shown_all_the_same_and_the_top_is_still_taken(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = 2                                   # the 桃 could be used now
        sha, shan2 = self.top(engine, "sha", "shan")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:bumian", Router())
        self.assertEqual(self.lines(engine, mark), ["猫头夜鹰展示所有手牌：【桃】（hearts:3）。",
                                                    "猫头夜鹰发动不眠，亮出【杀】（spades:7）。",
                                                    "猫头夜鹰发动不眠，获得【杀】（spades:7），其余0张置入弃牌堆。"])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha"])
        self.assertEqual(self.zone(engine, shan2), "draw_pile")         # taken at the first usable one
        self.assertNotIn("skill:bumian", self.action_ids(engine))

    def test_the_take_may_be_used_at_once_where_the_hand_had_nothing_usable(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "shan")
        self.give(engine, "AI1", "tao")
        self.top(engine, "tao")                                        # the hero is wounded: the 桃 is usable
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        route = Router({"bumian": YES})
        self.acted(engine, "skill:bumian", route)
        self.assertEqual([r.kind for r in route.asked], ["bumian"])    # a 桃 names nobody: it just heals
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "P1")), (3, ["shan"]))
        self.told(engine, mark, "猫头夜鹰发动不眠，获得【桃】", "猫头夜鹰发动不眠，使用【桃】。", "猫头夜鹰回复1点体力")

    def test_saying_no_to_the_immediate_use_keeps_the_card_in_hand(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.top(engine, "shan", "duel")
        mark = len(self.texts(engine))
        route = Router({"bumian": PASS})
        self.acted(engine, "skill:bumian", route)
        self.assertEqual([r.kind for r in route.asked], ["bumian"])
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "AI1")), (["duel"], 4))
        self.told(engine, mark, "猫头夜鹰发动不眠，亮出【闪】（hearts:2）。", "猫头夜鹰发动不眠，亮出【决斗】（spades:A）。",
                  "猫头夜鹰发动不眠，获得【决斗】（spades:A），其余1张置入弃牌堆。")
    def test_a_cut_card_in_the_hand_is_not_a_usable_one(self) -> None:
        """The hand is one card marked 切裂 (猫鼬斩's 撕裂): its holder cannot use it, so the hand has nothing usable
        and the card taken may be used at once.  Beside a card that can be used, it may not."""
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        cut = self.give(engine, "P1", "sha")[0]
        engine.set_flag("P1", "cut_card", cut)
        engine._player("P1").hp -= 1
        self.top(engine, "tao")                                        # the hero is wounded: the 桃 is usable
        mark = len(self.texts(engine))
        route = Router({"bumian": YES})
        self.acted(engine, "skill:bumian", route)
        self.assertEqual(self.asked(route), [("P1", "bumian")])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "P1")), (4, ["sha"]))
        self.assertFalse(engine.usable_now("P1", cut))
        self.assertEqual(self.lines(engine, mark), [                    # the marked card is no card to show: the hand is empty
            "猫头夜鹰发动不眠，亮出【桃】（hearts:3）。",
            "猫头夜鹰发动不眠，获得【桃】（hearts:3），其余0张置入弃牌堆。",
            "猫头夜鹰发动不眠，使用【桃】。",
            "猫头夜鹰回复1点体力，当前4/4。",
        ])
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        cut = self.give(engine, "P1", "sha")[0]
        engine.set_flag("P1", "cut_card", cut)
        self.give(engine, "P1", "duel")
        engine._player("P1").hp -= 1
        self.top(engine, "tao")
        route = Router({"bumian": YES})
        self.acted(engine, "skill:bumian", route)
        self.assertEqual(self.asked(route), [])                        # the 决斗 can be used: the take is kept
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "P1")), (3, ["sha", "duel", "tao"]))

    def test_at_most_five_cards_are_turned_over(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.clear_hand(engine, "AI1")
        cards = self.top(engine, "shan", "negate", "tao", "dismantle", "borrow_sword", "sha")
        five, sixth = cards[:5], cards[5]
        mark = len(self.texts(engine))
        self.acted(engine, "skill:bumian", Router())
        self.assertEqual([self.zone(engine, card) for card in five], ["discard_pile"] * 5)
        self.assertEqual(self.zone(engine, sixth), "draw_pile")        # the sixth is never turned over
        self.assertEqual(self.kinds(engine, "P1"), [])
        self.told(engine, mark, "猫头夜鹰发动不眠，亮出【借刀杀人】（clubs:Q）。",
                  "猫头夜鹰发动不眠，没有当前可以使用的牌，亮出的牌都置入弃牌堆")


class BorrowSwordTests(SkillCase):
    """A flipped 借刀杀人 is used at once with its two questions: whose weapon to borrow, then whom its 杀 is for."""

    def test_the_immediate_use_of_a_borrow_sword_names_the_wielder_and_then_whom_its_sha_is_for(self) -> None:
        engine = self.scene(("hoothoot", "caocao", "simayi", "guanyu", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = engine._player("P1").max_hp       # the 桃 cannot be used: nothing usable in hand
        self.equip(engine, "AI1", "crossbow")
        self.clear_hand(engine, "AI2")
        self.top(engine, "borrow_sword")
        mark = len(self.texts(engine))
        route = Router({"bumian": YES, "bumian:use": FIRST, "bumian:use:aim": FIRST})
        self.acted(engine, "skill:bumian", route)
        self.assertEqual(self.asked(route), [("P1", "bumian"), ("P1", "bumian:use"), ("P1", "bumian:use:aim")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "crossbow"])   # 曹操's weapon taken, the trick gone
        self.told(engine, mark, "亮出【借刀杀人】", "获得【借刀杀人】", "使用【借刀杀人】", "因借刀杀人取得曹操的武器")


"""The skills of 索尔迦雷欧 (solgaleo): the locked 金属 and 闪冲."""

from __future__ import annotations

from tests.skill_case import FIRST, Router, SkillCase, option, play

ALOLA = ("solgaleo", "caocao", "caocao", "caocao", "lunala")        # 露奈雅拉 sits out of reach, at AI4
PIERCE = {"shanchong:pierce": "pierce_hit", "shanchong:strip": FIRST}


class JinshuTests(SkillCase):
    def test_armourless_it_gains_one_at_the_preparation(self) -> None:
        engine = self.scene(ALOLA)
        self.assertEqual(engine.armour_points("P1"), 0)
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({}))
        self.told(engine, mark, "发动金属，护甲为0，获得1点护甲")
        self.assertEqual(engine.armour_points("P1"), 1)

    def test_armoured_already_the_preparation_adds_none(self) -> None:
        engine = self.scene(ALOLA)
        engine.gain_armour("P1", 1)
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({}))
        self.assertEqual([line for line in self.lines(engine, mark) if "金属" in line], [])
        self.assertEqual(engine.armour_points("P1"), 1)

    def test_armour_a_blow_takes_off_draws_one(self) -> None:
        engine = self.scene(ALOLA)
        engine.gain_armour("P1", 2)
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, None)
        self.told(engine, mark, "发动金属，失去1点护甲，摸一张牌", "摸1张牌", "护甲抵挡1点")
        self.assertEqual((self.hp(engine, "P1"), engine.armour_points("P1")), (3, 1))   # 3 is 索尔迦雷欧's most
        self.assertEqual(self.hand_count(engine, "P1"), before + 1)


class ShanchongTests(SkillCase):
    def test_without_it_the_black_kill_dies_on_the_shield(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "P1")            # the deal of the deck 军争 holds a 火杀: the play takes its action
        self.equip(engine, "AI1", "renwang_shield")
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha", suit="spades")
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", Router({"shanchong:pierce": "pass"})))
        self.told(engine, mark, "仁王盾使黑色【杀】对曹操无效")
        self.assertEqual(self.hp(engine, "AI1"), 4)

    def test_pierced_the_shield_is_ignored(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "P1")
        self.equip(engine, "AI1", "renwang_shield")
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha", suit="spades")
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", Router(PIERCE)))
        self.told(engine, mark, "发动闪冲，此【杀】无视曹操的防具", "曹操受到索尔迦雷欧造成的1点杀伤害")
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_pierced_for_a_card_the_hit_seat_loses_one_after_the_damage(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        theirs = self.give(engine, "AI1", "tao")[0]
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        route = Router({**PIERCE, "shanchong:strip": lambda r: option(r, value=theirs)})
        self.assertTrue(play(engine, "play:kill", route))
        self.told(engine, mark, "受到索尔迦雷欧造成的1点杀伤害", "弃置曹操的【桃】")
        self.assertNotIn(theirs, self.cards(engine, "AI1"))
        self.assertEqual(engine.times_used("P1", "shanchong", "turn"), 1)

    def test_a_point_of_armour_buys_one_more_damage(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "P1")            # the deal of the deck 军争 holds a 火杀: the play takes its action
        engine.gain_armour("P1", 1)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        before = self.hand_count(engine, "P1")
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", Router({"shanchong:pierce": "pierce_bonus"})))
        self.told(engine, mark, "无视曹操的防具", "消耗1点护甲，此【杀】伤害+1", "发动金属，失去1点护甲，摸一张牌",
                  "曹操受到索尔迦雷欧造成的2点杀伤害")
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(engine.armour_points("P1"), 0)
        self.assertEqual(self.hand_count(engine, "P1"), before)   # the 杀 spent; 金属 drew one for the armour

    def test_with_no_armour_the_second_choice_is_not_offered(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        seen = []

        def choose(request) -> str:
            seen.append(tuple(item.choice_id for item in request.options))
            return "pass"

        self.assertTrue(play(engine, "play:kill", Router({"shanchong:pierce": choose})))
        self.assertEqual(seen, [("pierce_hit", "pass")])

    def test_the_buttons_say_the_choice_alone(self) -> None:
        # 2026-12-26, the user's word: the message says the 杀 ignores the armour -- the buttons said it again;
        # a button never carries the draft's ① and ② either (2026-12-20)
        seen = []
        for armour in (1, 0):
            engine = self.scene(ALOLA)
            self.clear_hand(engine, "AI1")
            self.give(engine, "P1", "sha")
            if armour:
                engine.gain_armour("P1", 1)

            def choose(request) -> str:
                seen.append([(item.label, item.category == "pass") for item in request.options])
                return "pass"

            self.assertTrue(play(engine, "play:kill", Router({"shanchong:pierce": choose})))
        for buttons in seen:
            for label, way_out in buttons:
                self.assertNotRegex(label, "[①②③④]")
                self.assertNotIn("无视防具", label)
        self.assertEqual([label for label, _ in seen[0]],
                         ["造成伤害后，弃置其一张牌", "消耗1点护甲，伤害+1", "不发动"])
        self.assertEqual([label for label, _ in seen[1]], ["造成伤害后，弃置其一张牌", "不发动"])

    def test_once_a_turn(self) -> None:
        engine = self.scene(ALOLA)
        self.equip(engine, "P1", "crossbow")          # as many 杀 as the hand holds
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha", "sha")
        route = Router(PIERCE)
        self.assertTrue(play(engine, "play:kill", route))
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", route))
        self.assertEqual([line for line in self.lines(engine, mark) if "闪冲" in line], [])
        self.assertEqual(self.hp(engine, "AI1"), 2)

    def test_declined_nothing_is_done_and_the_turn_s_use_is_kept(self) -> None:
        engine = self.scene(ALOLA)
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha")
        mark = len(self.texts(engine))
        self.assertTrue(play(engine, "play:kill", Router({"shanchong:pierce": "pass"})))
        self.assertEqual([line for line in self.lines(engine, mark) if "闪冲" in line], [])
        self.assertEqual((self.hp(engine, "AI1"), engine.armour_points("P1")), (3, 0))
        self.assertEqual(engine.times_used("P1", "shanchong", "turn"), 0)

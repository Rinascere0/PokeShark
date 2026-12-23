"""The skills of 坚盾剑怪 (aegislash): 战姿, 影球, and the stances and the skill they give: 剑姿, 盾姿, 影袭."""

from __future__ import annotations

from pokeshark.engine.kinds import DamageKind

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase

HEROES = ("aegislash", "caocao", "simayi", "guanyu", "lvbu")
"""The table of the scenes: 坚盾剑怪 with 曹操 next to it (the others ask nothing of their own)."""

SWORD = {"zhanzi:stance": "jianzi"}
"""What the hero answers at the start of its turn to take the stance 剑姿."""


class ZhanziTests(SkillCase):
    """战姿: the game begins with 盾姿; at the start of its turn the hero may choose 剑姿 or 盾姿, giving up the
    other."""

    def test_the_game_begins_with_the_shield_stance_and_the_hero_may_keep_it(self) -> None:
        engine = self.scene(HEROES)
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi"))
        self.assertEqual(self.texts(engine), ["正式对局已建立，使用108张标准牌组。", "坚盾剑怪获得【盾姿】。"])
        mark = len(self.texts(engine))
        route = Router({"zhanzi:stance": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "zhanzi:stance")])
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi"))       # nothing changes
        self.assertEqual(self.lines(engine, mark), [])

    def test_at_the_turns_start_the_hero_may_take_the_sword_stance_and_change_back(self) -> None:
        engine = self.scene(HEROES)
        mark = len(self.texts(engine))
        route = Router({"zhanzi:stance": "jianzi"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "zhanzi:stance")])
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "jianzi"))      # the shield is given up
        self.told(engine, mark, "坚盾剑怪失去【盾姿】", "坚盾剑怪获得【剑姿】")
        mark = len(self.texts(engine))
        self.fired(engine, "preparation", "P1", Router({"zhanzi:stance": "dunzi"}))
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi"))
        self.told(engine, mark, "坚盾剑怪失去【剑姿】", "坚盾剑怪获得【盾姿】")


class DunziTests(SkillCase):
    """盾姿: when the hero is hit by a 杀, the user drops a hand card or the damage is one less (to nothing)."""

    def test_hit_by_a_kill_the_user_pays_a_hand_card_or_the_damage_is_brought_to_nothing(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"ask:dunzi:pay": PASS})
        self.harm(engine, "AI1", "P1", 1, route, kind=DamageKind.KILL)
        self.assertEqual(self.asked(route), [("AI1", "ask:dunzi:pay")])                # the user is asked, not the hero
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.kinds(engine, "AI1"), ["tao", "tao"])
        self.assertEqual(self.lines(engine, mark), ["对坚盾剑怪的伤害被抵消。"])
        mark = len(self.texts(engine))
        route = Router({"ask:dunzi:pay": FIRST})
        self.harm(engine, "AI1", "P1", 1, route, kind=DamageKind.KILL)
        self.assertEqual(self.asked(route), [("AI1", "ask:dunzi:pay")])
        self.assertEqual(self.hp(engine, "P1"), 2)                                    # paid: the whole damage
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪发动盾姿，曹操弃置【桃】（hearts:3）。",
                                                    "曹操弃置：【桃】。",           # the discard is public (2026-12-13)
                                                    "坚盾剑怪受到曹操造成的1点杀伤害，体力降至2。"])

    def test_a_user_with_no_card_is_not_asked_and_a_damage_that_is_no_kills_is_left_alone(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 2, route, kind=DamageKind.KILL)                # two, less one
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到曹操造成的1点杀伤害，体力降至2。"])
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.hp(engine, "P1"), 1)
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到曹操造成的1点技能伤害，体力降至1。"])

    def test_the_fog_keeps_the_user_from_paying_and_keeps_the_damage_whole(self) -> None:
        """黑雾 over the hero (the pack 万象天境): 盾姿's own lowering of what it takes is gone -- the user is not
        asked and the damage lands whole (the draft's 7.8)."""
        engine = self.scene(HEROES, environments=True)
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao")
        self.assertTrue(engine.set_environment("haze", "P1", "P1"))
        mark = len(self.texts(engine))
        route = Router()
        self.harm(engine, "AI1", "P1", 2, route, kind=DamageKind.KILL)
        self.assertEqual(self.asked(route), [])                       # not asked: the fog is its own
        self.assertEqual(self.hp(engine, "P1"), 1)                    # the whole two
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到曹操造成的2点杀伤害，体力降至1。"])


class JianziTests(SkillCase):
    """剑姿: the damage the hero deals by a skill and the damage it takes from another hand are one more; what it
    deals with a 杀 is as it was."""

    def test_the_damage_the_hero_takes_from_another_hand_is_one_more(self) -> None:
        engine = self.scene(HEROES)
        self.fired(engine, "preparation", "P1", Router(SWORD))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.hp(engine, "P1"), 1)                                    # three less two
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到曹操造成的2点技能伤害，体力降至1。"])

    def test_the_damage_the_hero_deals_by_a_skill_is_one_more_and_by_a_kill_is_not(self) -> None:
        engine = self.scene(HEROES)
        self.fired(engine, "preparation", "P1", Router(SWORD))
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router(), skill=engine.skill_named("yingxi"))
        self.assertEqual(self.hp(engine, "AI1"), 2)
        self.assertEqual(self.lines(engine, mark), ["曹操受到坚盾剑怪造成的2点技能伤害，体力降至2。"])
        mark = len(self.texts(engine))
        self.harm(engine, "P1", "AI1", 1, Router(), kind=DamageKind.KILL)
        self.assertEqual(self.hp(engine, "AI1"), 1)
        self.assertEqual(self.lines(engine, mark), ["曹操受到坚盾剑怪造成的1点杀伤害，体力降至1。"])
        engine = self.scene(HEROES)                                                   # with 盾姿: as the engine deals it
        self.clear_hand(engine)
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual(self.hp(engine, "P1"), 2)
        self.assertEqual(self.lines(engine, mark), ["坚盾剑怪受到曹操造成的1点技能伤害，体力降至2。"])


class YingqiuTests(SkillCase):
    """影球: after a damage card the hero used is resolved, it may drop a black card for a 杀 at one of the card's
    targets; when that 杀 hurts, the hero has 影袭 until the turn ends."""

    def test_after_a_damage_card_is_resolved_the_hero_may_drop_a_black_card_for_a_kill_at_its_target(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"yingqiu:cost": FIRST, "yingqiu:target": FIRST, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [
            ("AI1", "flash"), ("AI1", "jianxiong"), ("P1", "yingqiu:cost"),
            ("P1", "yingqiu:target"), ("AI1", "flash")])              # the deemed 杀 is answered too
        self.assertEqual(self.hp(engine, "AI1"), 2)                                   # the 杀, then the 杀 of 影球
        self.assertEqual(self.kinds(engine, "P1"), [])
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi", "yingxi"))
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:")],
                         ["skill:yingxi:AI1", "skill:yingxi:AI3"])
        self.told(engine, mark, "坚盾剑怪使用【杀】", "体力降至3", "发动影球，弃置【杀】",
                  "发动影球，视为使用【杀】对曹操", "体力降至2", "获得【影袭】")

    def test_declining_or_having_no_black_card_brings_nothing(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"yingqiu:cost": PASS, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong"), ("P1", "yingqiu:cost")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi"))
        engine = self.scene(HEROES)                                                   # nothing black to drop: not asked
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", suit="hearts")
        self.give(engine, "P1", "tao", suit="diamonds")
        self.give(engine, "AI1", "tao", "shan")
        route = Router({"yingqiu:cost": FIRST, "AI1:flash": PASS})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])

    def test_yingxi_is_the_heros_until_the_turn_ends(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "AI1", "tao")
        self.acted(engine, "play:kill", Router({"yingqiu:cost": FIRST, "yingqiu:target": FIRST}))
        self.assertIn("yingxi", engine.skills_of("P1"))
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(self.asked(route), [("P1", "zhanzi:stance")])                       # the next turn: 战姿 again
        self.assertNotIn("yingxi", engine.skills_of("P1"))
        self.assertEqual(self.lines(engine, mark)[0], "坚盾剑怪不再拥有【影袭】。")
        self.assertEqual(engine.state.current_player_id, "P1")                        # its next play phase
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:")], [])


class YingxiTests(SkillCase):
    """影袭: in the play phase the hero hurts another player in its attack range by one, and that player hurts it
    back by one where it lived."""

    def test_the_target_is_hurt_by_one_and_hurts_the_hero_back_by_one(self) -> None:
        engine = self.scene(HEROES)
        self.clear_hand(engine)
        engine.gain("P1", "yingxi")
        self.assertEqual([item for item in self.action_ids(engine) if item.startswith("skill:")],
                         ["skill:yingxi:AI1", "skill:yingxi:AI3"])                    # the seats at distance 1
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:yingxi:AI1", route)
        self.assertEqual(self.asked(route), [])                                       # nothing is asked on the way
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 3))
        self.assertEqual(self.lines(engine, mark), [
            "坚盾剑怪发动影袭，对曹操造成1点伤害。",
            "曹操受到坚盾剑怪造成的1点技能伤害，体力降至3。",
            "坚盾剑怪受到曹操造成的1点技能伤害，体力降至2。",
        ])

    def test_a_target_that_dies_of_it_does_not_hurt_the_hero_back(self) -> None:
        engine = self.scene(HEROES, seed=20261208)
        self.clear_hand(engine)
        engine.gain("P1", "yingxi")
        engine._player("AI3").hp = 1
        mark = len(self.texts(engine))
        self.acted(engine, "skill:yingxi:AI3", Router())
        self.assertFalse(engine._player("AI3").alive)
        self.assertEqual(self.hp(engine, "P1"), 3)
        self.assertEqual(self.lines(engine, mark), [
            "坚盾剑怪发动影袭，对关羽造成1点伤害。",
            "关羽受到坚盾剑怪造成的1点技能伤害，体力降至0。",
            "关羽阵亡，身份公开。",
        ])


class TheDraftCapsTests(SkillCase):
    """The draft's caps the rewrite added: 影球 once a turn and its 杀 counted by nothing, 影袭 once a play phase."""

    def test_yingqiu_is_once_a_turn_and_its_sha_is_counted_by_nothing(self) -> None:
        engine = self.scene(("aegislash", "caocao"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "sha", suit="diamonds")
        self.give(engine, "P1", "sha", suit="diamonds")
        self.give(engine, "P1", "dismantle", suit="clubs")            # the only black card: the cost of 影球
        self.clear_hand(engine, "AI1")
        route = Router({"yingqiu:cost": FIRST, "yingqiu:target": FIRST})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind.startswith("yingqiu")], ["yingqiu:cost", "yingqiu:target"])
        # the deemed 杀 was counted by nothing: the hero's own 杀 of the phase is still there
        self.assertTrue(any(action.startswith("play:kill") for action in self.action_ids(engine)))
        route = Router({"yingqiu:cost": FIRST})
        self.acted(engine, "play:kill", route)
        self.assertEqual([kind for _, kind in self.asked(route) if kind.startswith("yingqiu")],
                         [])                                           # once a turn: not asked of the second 杀
        route = Router({"yingqiu:cost": FIRST, "yingqiu:target": FIRST})
        engine.state.turn_number += 1
        engine._player("AI1").hp = 4                                  # the table is not to end here
        self.give(engine, "P1", "sha", suit="diamonds")
        self.give(engine, "P1", "dismantle", suit="clubs")
        self.acted(engine, "play:kill", route)                        # the next turn asks again
        self.assertEqual([kind for _, kind in self.asked(route) if kind.startswith("yingqiu")], ["yingqiu:cost", "yingqiu:target"])

    def test_yingxi_is_once_a_play_phase(self) -> None:
        engine = self.scene(("aegislash", "caocao"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        engine.gain("P1", "yingxi")
        mark = len(self.texts(engine))
        self.acted(engine, "skill:yingxi", Router({"skill:yingxi": FIRST}))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (3, 2))
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:yingxi")], [])
        engine.state.turn_number += 1                                 # a new play phase: it is offered again
        self.acted(engine, "skill:yingxi", Router({"skill:yingxi": FIRST}))
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (2, 1))

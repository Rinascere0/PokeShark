"""PENDING 125 (2026-12-24): the 杀 of the 军争 deck in the skills of the wild kingdom, and its tricks among their lists.

A use of a card is committed and resolved under the card's OWN kind -- ``sha_fire``, ``sha_thunder`` -- and nine skills
read the kind there (剑刃, 神剑, 机巧, 点燃, 全力, 引火, 无防, 欺诈, 影球): a 火杀 or a 雷杀 was no 杀 to them.  Six looked
for the plain 杀 in a hand (疾风, 猛攻, 英勇, 发光, 佯攻, 技师).  火攻 is a damage card (全力, 影球, 无防, 狙击 and 精神场地),
节拍 counts the new cards and may settle a 火攻 or a 火杀 once more, 恶作 may be 火攻 or 铁索连环, and 魔装 turns a 兵粮寸断
or a 火攻 as it turns the old tricks.  铁索连环's second seat in 恶作 is ``tests/test_segments.py``'s and the model tests'.

Every expected value is what a probe printed (``tmp/probe_a1.py`` and ``tmp/probe_b.py`` of the round's folder), never
what was reasoned.  A ruling by its text: one test per skill."""

from __future__ import annotations

from pokeshark.engine.skills.kit import IMMEDIATE_TRICKS
from pokeshark.engine.state import GamePhase
from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, asked, option, play

KARTANA = ("kartana", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The tables of five: 关羽 next to the hero, so its 杀 reaches it."""
FIVE = ("conkeldurr", "caocao", "simayi", "guanyu", "lvbu")
TABLE = ("ditto", "aipom", "mudsdale", "guanyu", "lvbu")


def kill_at(engine, card, route=None) -> bool:
    """The hero uses ``card`` (a 杀 of any kind) at its neighbour 关羽."""
    return play(engine, f"play:kill:{card}:AI1", route)


class WhatIsAKillTests(SkillCase):
    def test_a_damage_card_is_a_kill_of_any_kind_or_one_of_the_old_damage_cards_and_the_fire_attack(self) -> None:
        from pokeshark.engine.skills import is_damage_card
        from pokeshark.engine.skills.heroes.meloetta import is_resolvable
        self.assertEqual([kind for kind in ("sha", "sha_fire", "sha_thunder", "duel", "barbarians", "arrows", "fire_attack",
                                            "jiu", "shan", "iron_chain", "bingliang", "tao") if is_damage_card(kind)],
                         ["sha", "sha_fire", "sha_thunder", "duel", "barbarians", "arrows", "fire_attack"])
        self.assertEqual([kind for kind in ("sha", "sha_fire", "sha_thunder", "duel", "fire_attack", "tao", "iron_chain",
                                            "bingliang", "borrow_sword", "jiu") if is_resolvable(kind)],
                         ["sha", "sha_fire", "sha_thunder", "duel", "fire_attack", "tao", "iron_chain"])   # 发动, 2026-12-24
        # 兵粮寸断 is delayed: 恶作 may not be it
        self.assertEqual((IMMEDIATE_TRICKS[-2:], "bingliang" in IMMEDIATE_TRICKS), (("fire_attack", "iron_chain"), False))


class TheHooksThatReadAUseTests(SkillCase):
    """Where a use is committed or resolved the card's own kind is what a skill reads."""

    def test_jianren_boosts_a_fire_kill_and_its_backwater_follows_a_thunder_one(self) -> None:
        engine = self.scene(KARTANA)
        self.clear_hand(engine, "P1")
        fire, _ = self.give(engine, "P1", "sha_fire", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren:cost": lambda request: option(request, words="桃"), "jianren:what": "boost",
                        "jianren:target": "target:AI1"})
        self.assertTrue(kill_at(engine, fire, route))
        self.assertEqual(self.asked(route), [("P1", "jianren:cost"), ("P1", "jianren:what"), ("P1", "jianren:target")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.kinds(engine, "P1"),
                         engine.times_used("P1", "jianren:uses", "turn")), (2, 3, [], 1))
        self.assertEqual(self.lines(engine, mark), [
            "纸御剑使用【火杀】。", "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀对关羽伤害+1。",
            "【杀】已锁定关羽为实际目标。", "关羽受到纸御剑造成的2点火属性杀伤害，体力降至2。"])
        # 背水: after the 雷杀 is settled, its living target is asked to use a 杀 at the hero, and does
        engine = self.scene(KARTANA)
        self.clear_hand(engine, "P1")
        thunder, _ = self.give(engine, "P1", "sha_thunder", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"jianren:cost": lambda request: option(request, words="桃"), "jianren:what": "both",
                        "jianren:target": "target:AI1", "AI1:ask:jianren": YES})
        self.assertTrue(kill_at(engine, thunder, route))
        self.assertEqual(self.asked(route), [("P1", "jianren:cost"), ("P1", "jianren:what"), ("P1", "jianren:target"),
                                             ("AI1", "ask:jianren")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.hand_count(engine, "P1"),
                          self.kinds(engine, "AI1"), engine.flag("P1", "jianren_back")),
                         (2, 2, 1, ["sha"], None))          # 1 of the 雷杀; the 杀 back: 1, and 纸御's card
        self.told(engine, mark, "纸御剑使用【雷杀】。", "纸御剑发动剑刃，背水：此杀结算后，其存活目标可依次视为对其使用【杀】。")

    def test_shenjian_marks_the_targets_of_a_fire_kill_and_the_draw_follows_its_damage(self) -> None:
        engine = self.scene(("keldeo", "caocao"))
        self.clear_hand(engine)
        fire = self.give(engine, "P1", "sha_fire")[0]
        self.give(engine, "AI1", "sha")
        mark = len(self.texts(engine))
        route = Router({"shenjian:target": "first", "AI1:duel_kill": "first"})
        self.assertTrue(kill_at(engine, fire, route))
        self.assertEqual(self.asked(route), [("P1", "shenjian:target"), ("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (4, 4))
        self.assertEqual(self.lines(engine, mark), [
            "凯鲁迪欧使用【火杀】。", "凯鲁迪欧发动神剑，神剑：曹操改以【杀】响应。", "【杀】已锁定曹操为实际目标。",
            "神剑令曹操改以【杀】响应此【杀】。", "曹操为神剑打出【杀】。"])
        engine = self.scene(("keldeo", "caocao"))
        self.clear_hand(engine)
        fire = self.give(engine, "P1", "sha_fire")[0]
        mark = len(self.texts(engine))
        route = Router({"shenjian:target": "first", "shenjian": YES})
        self.assertTrue(kill_at(engine, fire, route))
        self.assertEqual(self.asked(route), [("P1", "shenjian:target"), ("P1", "shenjian"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.hand_count(engine, "P1")), (3, 1))     # hurt by the fire, then a card
        self.assertEqual(self.lines(engine, mark)[-2:], ["曹操受到凯鲁迪欧造成的1点火属性杀伤害，体力降至3。", "凯鲁迪欧摸1张牌。"])

    def test_jiqiao_draws_for_a_thunder_kill(self) -> None:
        engine = self.scene(("magearna", "caocao"))
        self.clear_hand(engine)
        thunder = self.give(engine, "P1", "sha_thunder")[0]
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"jiqiao": "yes"})
        self.assertTrue(kill_at(engine, thunder, route))
        self.assertEqual(self.asked(route), [("P1", "jiqiao"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual(engine.times_used("P1", "jiqiao_draw", "turn"), 1)
        self.assertEqual(self.lines(engine, mark), [
            "玛机雅娜使用【雷杀】。", "玛机雅娜发动机巧，机巧摸一张牌。", "玛机雅娜摸1张牌。", "【杀】已锁定曹操为实际目标。",
            "曹操受到玛机雅娜造成的1点雷属性杀伤害，体力降至3。"])

    def test_dianran_burns_with_a_thunder_kill_is_spent_by_a_fire_kill_and_the_kill_after_it_is_plain(self) -> None:
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        thunder, peach = self.give(engine, "P1", "sha_thunder", "tao")
        self.clear_hand(engine, "AI1")
        self.play(engine, "skill:dianran", Router({"dianran:cost": lambda request: option(request, value=peach)}))
        mark = len(self.texts(engine))
        route = Router({"flash": PASS})
        self.assertTrue(kill_at(engine, thunder, route))
        self.assertEqual(self.asked(route), [])                           # nothing is asked: 关羽 holds no 闪
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "dianran"), engine.flag("P1", "dianran_live")),
                         (3, None, True))
        self.assertEqual(self.lines(engine, mark), [
            "烈焰猴使用【雷杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈焰猴造成的1点火属性杀伤害，体力降至3。"])
        # the next 杀 is a 火杀: 点燃 is spent by it (it is the next 杀), and the 杀 after it is what it is
        engine = self.scene(("infernape", "guanyu"))
        self.clear_hand(engine)
        fire, plain = self.give(engine, "P1", "sha_fire", "sha")
        peach = self.give(engine, "P1", "tao", suit="hearts")[0]
        self.equip(engine, "P1", "crossbow")
        self.clear_hand(engine, "AI1")
        self.play(engine, "skill:dianran", Router({"dianran:cost": lambda request: option(request, value=peach)}))
        mark = len(self.texts(engine))
        route = Router({"flash": PASS})
        self.assertTrue(kill_at(engine, fire, route))
        self.assertTrue(kill_at(engine, plain, route))
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "dianran")), (2, None))
        self.assertEqual(self.lines(engine, mark), [
            "烈焰猴使用【火杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈焰猴造成的1点火属性杀伤害，体力降至3。",
            "烈焰猴使用【杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈焰猴造成的1点杀伤害，体力降至2。"])

    def test_quanli_raises_a_red_fire_kill_and_a_fire_attack_of_the_hand_is_a_kill(self) -> None:
        engine = self.scene(("conkeldurr", "caocao"))
        self.clear_hand(engine)
        fire = self.give(engine, "P1", "sha_fire", suit="hearts")[0]
        self.clear_hand(engine, "AI1")
        mark = len(self.texts(engine))
        self.assertTrue(kill_at(engine, fire))
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "quanli_red")), (2, fire))
        self.assertEqual(self.lines(engine, mark), [
            "修缮老头使用【火杀】。", "【杀】已锁定曹操为实际目标。", "曹操受到修缮老头造成的2点火属性杀伤害，体力降至2。"])
        engine = self.scene(FIVE)
        self.clear_hand(engine)
        attack = self.give(engine, "P1", "fire_attack", suit="hearts")[0]
        ids = self.action_ids(engine)
        self.assertEqual(engine.card_is("P1", attack), "sha")            # a damage trick of the hand is a 杀
        self.assertEqual(sorted(item for item in ids if item.startswith(("play:kill", "play:fire_attack"))),
                         [f"play:kill:{attack}:AI1", f"play:kill:{attack}:AI3"])

    def test_yinhuo_makes_a_fire_kill_of_the_next_one_come_in_two_and_is_spent_by_it(self) -> None:
        engine = self.scene(("chandelure", "caocao", "simayi", "guanyu", "lvbu"))
        for seat in ("P1", "AI1", "AI2", "AI3", "AI4"):
            self.clear_hand(engine, seat)
        fire = self.give(engine, "P1", "sha_fire")[0]
        self.harm(engine, "AI1", "P1", 1, Router(), nature="fire")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router({"yinhuo": YES}), nature="fire")
        route = Router({"chuantou:seat": PASS})
        self.assertTrue(kill_at(engine, fire, route))
        # the pool of ``all`` grew the pack L00 and the scene's drawn identities moved with it (2026-12-24): 曹操 is no
        # more the lord, 护驾's window is not opened, and no 闪 is asked of him
        self.assertEqual(self.asked(route), [("P1", "chuantou:seat"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "yinhuo_armed"), engine.flag("P1", "yinhuo_spent")),
                         (2, None, True))
        self.assertEqual(self.lines(engine, mark), [
            "水晶灯火灵发动引火，防止之，令下一张【杀】改为火【杀】且伤害+1。", "水晶灯火灵使用【火杀】。", "【杀】已锁定曹操为实际目标。",
            "曹操受到水晶灯火灵造成的2点火属性杀伤害，体力降至2。"])

    def test_wufang_keeps_the_first_thunder_kill_and_a_fire_attack_of_the_phase_from_being_answered(self) -> None:
        heroes = ("machamp", "guanyu", "zhangfei", "zhaoyun", "lvbu")
        engine = self.scene(heroes)
        self.clear_hand(engine, "P1")
        thunder = self.give(engine, "P1", "sha_thunder")[0]
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router()
        self.assertTrue(kill_at(engine, thunder, route))
        self.assertEqual(self.asked(route), [("P1", "baolie")])          # 关羽's 闪 is not even asked, and stays
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (3, ["shan"]))
        self.assertEqual(self.lines(engine, mark), [
            "怪力使用【雷杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到怪力造成的1点雷属性杀伤害，体力降至3。"])
        self.assertEqual((engine.flag("P1", "wufang_first_id"), engine.flag("P1", "wufang_armed")), (thunder, None))
        engine = self.scene(heroes)
        self.clear_hand(engine, "P1")
        attack = self.give(engine, "P1", "fire_attack", suit="hearts")[0]
        self.give(engine, "P1", "shan", suit="hearts")     # the card of the suit shown that pays for the fire damage
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"fire_attack_discard": lambda request: option(request, category="discard")})
        self.assertTrue(self.play(engine, f"play:fire_attack:{attack}:AI1", route))
        self.assertEqual(self.asked(route), [("AI1", "fire_attack_show"), ("P1", "fire_attack_discard")])
        self.assertEqual((self.hp(engine, "AI1"), engine.flag("P1", "wufang_first_id")), (3, attack))
        self.told(engine, mark, "怪力使用【火攻】。", "关羽展示【闪】。", "怪力弃置【闪】",
                  "关羽受到怪力造成的1点火属性火攻伤害，体力降至3。")

    def test_qizha_gives_the_axe_lent_for_a_fire_kill_back_when_the_kill_is_done(self) -> None:
        engine = self.scene(("umbreon", "caocao", "simayi", "guanyu", "lvbu"))
        self.clear_hand(engine)
        fire, _, _ = self.give(engine, "P1", "sha_fire", "tao", "tao")
        shan = self.give(engine, "AI1", "shan")[0]
        self.equip(engine, "AI1", "axe")
        route = Router({"qizha": "lend", "flash": lambda request: option(request, value=shan),
                        "axe_payment": lambda request: tuple(item.choice_id for item in request.options
                                                             if item.category == "discard")[:2]})
        self.assertTrue(kill_at(engine, fire, route))
        self.assertEqual(self.asked(route), [("P1", "qizha"), ("AI1", "flash"), ("P1", "axe_payment"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), dict(engine._lent)), (3, [], {}))

    def test_yingqiu_follows_a_fire_attack(self) -> None:
        engine = self.scene(("aegislash", "caocao", "simayi", "guanyu", "lvbu"))
        self.clear_hand(engine)
        attack, _ = self.give(engine, "P1", "fire_attack", "sha")
        self.give(engine, "P1", "sha", suit="spades")
        self.give(engine, "P1", "shan", suit="hearts")     # pays for the fire damage the shown card costs
        self.give(engine, "AI1", "tao", "shan", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"yingqiu:cost": FIRST, "yingqiu:target": FIRST, "AI1:flash": PASS, "fire_attack_show": FIRST,
                        "fire_attack_discard": lambda request: option(request, category="discard")})
        self.assertTrue(self.play(engine, f"play:fire_attack:{attack}:AI1", route))
        self.assertEqual(self.asked(route), [
            ("AI1", "fire_attack_show"), ("P1", "fire_attack_discard"), ("AI1", "jianxiong"),
            ("P1", "yingqiu:cost"), ("P1", "yingqiu:target"), ("AI1", "flash")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (2, ["sha"]))      # the fire, then the 杀 of 影球
        self.assertIn("yingxi", engine.skills_of("P1"))

    def test_juji_s_mark_is_spent_by_a_fire_attack_that_names_its_seat(self) -> None:
        engine = self.scene(("kingdra", "guanyu"))
        self.clear_hand(engine)
        attack = self.give(engine, "P1", "fire_attack", suit="hearts")[0]
        self.give(engine, "P1", "sha", "sha")
        self.give(engine, "P1", "shan", suit="hearts")     # the card of the suit shown that pays for the fire damage
        self.give(engine, "AI1", "shan", suit="hearts")
        self.give(engine, "AI1", "tao", suit="hearts")
        self.play(engine, "play:kill", Router({"flash": lambda request: option(request, words="闪"), "juji": YES}))
        self.assertTrue(engine.in_state("AI1", "juji"))
        mark = len(self.texts(engine))
        route = Router({"fire_attack_show": FIRST,
                        "fire_attack_discard": lambda request: option(request, category="discard")})
        self.assertTrue(self.play(engine, f"play:fire_attack:{attack}:AI1", route))
        self.assertEqual(self.asked(route), [("AI1", "fire_attack_show"), ("P1", "fire_attack_discard")])
        self.assertEqual((engine.in_state("AI1", "juji"), engine.flag("P1", "juji_given"), self.hp(engine, "AI1")), (False, None, 3))
        self.told(engine, mark, "刺龙王使用【火攻】。", "刺龙王发动狙击，此牌不可被关羽响应。", "火攻伤害")

    def test_the_psychic_terrain_prevents_what_a_fire_kill_a_fire_attack_and_a_kill_deal_out_of_the_turn(self) -> None:
        # 2026-12-26, the user's word: 当一名角色于其回合外造成伤害时，防止之 -- the ban on the use gave way to
        # this: the card is used and settles, and what it deals is prevented at the damage
        engine = self.scene(("lucario", "caocao"), environments=True)
        self.play(engine, f"play:psychic_terrain:{self.give(engine, 'P1', 'psychic_terrain')[0]}")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao", suit="hearts")            # the fire attack has a card to bring out
        fire, attack, plain = self.give(engine, "P1", "sha_fire", "fire_attack", "sha")
        self.give(engine, "P1", "shan", suit="hearts")            # the shown 桃 is red: this pays, and the blow comes
        engine.state.current_player_id = "AI1"
        for card, name in ((fire, "火杀"), (plain, "杀"), (attack, "火攻")):
            with self.subTest(card=name):
                route = Router({"fire_attack_show": FIRST,
                                "fire_attack_discard": lambda request: option(request, category="discard")})
                mark = len(self.texts(engine))
                self.drive(engine, engine.use_card("P1", card, ("AI1",)), route)
                self.assertEqual((self.zone(engine, card), self.hp(engine, "AI1")), ("discard_pile", 4))
                self.assertIn(f"路卡利欧使用【{name}】。", self.lines(engine, mark))
                self.assertIn("精神场地：路卡利欧于自己的回合外造成的伤害被防止。", self.lines(engine, mark))
                self.assertNotIn("受到路卡利欧造成的", "；".join(self.lines(engine, mark)))


class TheHandChecksTests(SkillCase):
    """Where a skill looks in a hand for a 杀, a 火杀 and a 雷杀 are one."""

    def test_jifeng_uses_a_fire_kill_at_another_player_s_turn(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        fire, _ = self.give(engine, "P1", "sha_fire", "tao")
        self.clear_hand(engine, "AI1")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"jifeng:card": lambda request: option(request, value=fire)})
        self.fired(engine, "turn_started", "AI1", route)
        self.assertEqual(self.asked(route), [("P1", "jifeng:card")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, ["tao"]))
        self.assertEqual(self.lines(engine, mark), [
            "烈箭隼使用【火杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈箭隼造成的1点火属性杀伤害，体力降至3。"])

    def test_menggong_is_no_button_over_a_fire_kill_and_uses_or_plays_a_kill_of_any_kind_from_the_pile(self) -> None:
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha_fire")                       # a 杀 in hand, of the new kind: there is no button
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:")], [])
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.equip(engine, "P1", "crossbow")
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.top(engine, "sha_thunder")
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:menggong", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual((self.kinds(engine, "P1"), self.hp(engine, "AI1"), engine.times_used("P1", "menggong", "round")),
                         (["tao", "shan"], 3, 1))
        self.assertEqual(self.lines(engine, mark)[-3:], [
            "烈箭隼使用【雷杀】。", "【杀】已锁定关羽为实际目标。", "关羽受到烈箭隼造成的1点雷属性杀伤害，体力降至3。"])
        engine = self.scene(("talonflame", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "duel", "sha")
        self.top(engine, "sha_fire")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"P1:duel_kill": lambda request: option(request, value="menggong")})
        self.acted(engine, "play:duel", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "duel_kill"), ("AI1", "duel_kill")])
        self.assertEqual(self.hp(engine, "AI1"), 3)                      # 关羽 gave no 杀: the duel came back on it
        self.told(engine, mark, "亮出牌堆顶1张牌：【火杀】", "烈箭隼发动【猛攻】，以此牌当【杀】打出。")

    def test_yingyong_makes_a_duel_of_a_fire_kill(self) -> None:
        engine = self.scene(("terrakion", "guanyu", "zhangfei", "zhaoyun", "lvbu"))
        self.clear_hand(engine)
        fire, _ = self.give(engine, "P1", "sha_fire", "tao")
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:yingyong")],
                         ["skill:yingyong:AI1", "skill:yingyong:AI2", "skill:yingyong:AI4", "skill:yingyong:AI3"])
        mark = len(self.texts(engine))
        route = Router({"yingyong:card": lambda request: option(request, value=fire)})
        self.assertTrue(self.play(engine, "skill:yingyong:AI1", route))
        self.assertEqual(self.asked(route), [("P1", "yingyong:card")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), engine.times_played_kill("P1")), (3, ["tao"], 0))
        self.told(engine, mark, "代拉基翁发动英勇，使用【决斗】。", "关羽受到代拉基翁造成的1点决斗伤害，体力降至3。")

    def test_faguang_offers_the_kill_of_a_seat_that_holds_a_fire_kill_alone(self) -> None:
        engine = self.scene(("starmie", "caocao"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan")
        self.give(engine, "AI1", "sha_fire")
        engine.state.phase = GamePhase.PREPARATION
        mark = len(self.texts(engine))
        def every_seat(request):
            return tuple(item.choice_id for item in request.options if item.category != "pass")
        route = Router({"faguang:who": every_seat, "ask:faguang:choose": "sha"})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "faguang:who"), ("AI1", "ask:faguang:choose"),
                                             ("AI1", "ask:faguang:sha"), ("P1", "flash")])
        self.assertEqual((self.hp(engine, "P1"), self.kinds(engine, "AI1")), (2, []))
        self.told(engine, mark, "曹操使用【火杀】。", "宝石海星受到曹操造成的1点火属性杀伤害，体力降至2。")

    def test_yanggong_takes_a_fire_kill_for_a_true_one(self) -> None:
        heroes = ("weavile", "caocao", "simayi", "guanyu", "lvbu")
        engine = self.scene(heroes)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        fire = self.give(engine, "P1", "sha_fire")[0]
        self.give(engine, "P1", "sha")
        shan = self.give(engine, "AI1", "shan")[0]
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=fire),
                        "flash": lambda request: option(request, value=shan)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "AI1")), (4, []))
        self.assertEqual(self.lines(engine, mark), [
            "玛狃拉发动佯攻，将一张牌背面朝上声明为【杀】对曹操使用。", "曹操打出或视为打出【闪】。",
            "玛狃拉展示【火杀】（hearts:4）。", "玛狃拉发动佯攻，此【杀】为真：已被【闪】抵消，计入使用次数。"])
        engine = self.scene(heroes)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        fire = self.give(engine, "P1", "sha_fire")[0]
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        mark = len(self.texts(engine))
        route = Router({"yanggong:card": lambda request: option(request, value=fire)})
        self.acted(engine, "skill:yanggong:AI1", route)
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, ["tao", "sha"]))
        self.assertEqual(self.lines(engine, mark), [
            "玛狃拉发动佯攻，将一张牌背面朝上声明为【杀】对曹操使用。", "玛狃拉展示【火杀】（hearts:4）。", "玛狃拉发动佯攻，使用【火杀】。",
            "【杀】已锁定曹操为实际目标。", "曹操受到玛狃拉造成的1点火属性杀伤害，体力降至3。"])

    def test_jishi_makes_a_duel_of_a_fire_kill_and_the_pair_is_spent(self) -> None:
        engine = self.scene(("scizor", "guanyu"))
        self.clear_hand(engine)
        fire = self.give(engine, "P1", "sha_fire")[0]
        self.give(engine, "P1", "tao")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha", "shan")
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:jishi")],
                         [f"skill:jishi:duel:{fire}:AI1", "skill:jishi:peach_garden:card:hearts_3_standard_1"])
        mark = len(self.texts(engine))
        route = Router()
        self.acted(engine, "skill:jishi:duel", route)
        self.assertEqual(self.asked(route), [("AI1", "duel_kill")])
        self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), engine.times_used("P1", "jishi:0", "turn")),
                         (3, ["tao"], 1))
        self.assertEqual([action for action in self.action_ids(engine) if action.startswith("skill:jishi")],
                         ["skill:jishi:peach_garden:card:hearts_3_standard_1"])
        self.told(engine, mark, "巨钳螳螂发动技师，使用【决斗】。", "关羽受到巨钳螳螂造成的1点决斗伤害，体力降至3。")


class TheTricksAmongTheListsTests(SkillCase):
    """节拍, 恶作 and 魔装 with the tricks that came with the 军争 deck."""

    def test_jiepai_settles_a_thunder_kill_and_a_fire_attack_once_more_and_counts_the_chain_without_settling_it(self) -> None:
        engine = self.scene(("meloetta", "caocao"))
        self.clear_hand(engine, "P1", "AI1")
        plain, thunder = self.give(engine, "P1", "sha", "sha_thunder")
        self.give(engine, "AI1", "shan")
        mark = len(self.texts(engine))
        route = Router({"jiepai:target": FIRST})
        self.assertTrue(kill_at(engine, plain, route))
        self.drive(engine, engine.use_card("P1", thunder, ("AI1",)), route)
        self.assertEqual(self.asked(route), [("AI1", "flash"), ("AI1", "jianxiong"), ("AI1", "flash"), ("AI1", "jianxiong"),
                                             ("P1", "jiepai:target"), ("AI1", "flash"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), engine.times_used("P1", "jiepai:basic", "turn")), (1, 2))
        self.assertEqual(self.lines(engine, mark)[-5:], [
            "曹操受到美洛耶塔造成的1点雷属性杀伤害，体力降至2。", "美洛耶塔发动节拍，节拍：对曹操额外结算一次。",
            "【雷杀】对曹操额外结算一次。", "【杀】已锁定曹操为实际目标。", "曹操受到美洛耶塔造成的1点雷属性杀伤害，体力降至1。"])
        engine = self.scene(("meloetta", "caocao"))
        self.clear_hand(engine, "P1", "AI1")
        trick, attack = self.give(engine, "P1", "dismantle", "fire_attack", "shan", "shan", suit="hearts")[:2]
        self.give(engine, "AI1", "tao", "shan", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"dismantle_area": "hand", "jiepai:target": FIRST, "fire_attack_show": FIRST,
                        "fire_attack_discard": lambda request: option(request, category="discard")})
        self.assertTrue(self.play(engine, f"play:dismantle:{trick}:AI1", route))
        self.assertTrue(self.play(engine, f"play:fire_attack:{attack}:AI1", route))
        self.assertEqual(self.asked(route), [
            ("P1", "dismantle_area"), ("AI1", "fire_attack_show"), ("P1", "fire_attack_discard"), ("AI1", "jianxiong"),
            ("P1", "jiepai:target"), ("AI1", "fire_attack_show"), ("P1", "fire_attack_discard"), ("AI1", "jianxiong")])
        self.assertEqual((self.hp(engine, "AI1"), engine.times_used("P1", "jiepai:trick", "turn")), (2, 2))
        self.told(engine, mark, "美洛耶塔发动节拍，节拍：对曹操额外结算一次。", "【火攻】对曹操额外结算一次。")
        # 铁索连环 is counted and settled a second time since 2026-12-24 (the user's word: 发动): the extra
        # settlement unties the one -- what settling the card once more is (test_skill_meloetta pins both ways)
        engine = self.scene(("meloetta", "caocao"))
        self.clear_hand(engine, "P1", "AI1")
        trick, chain = self.give(engine, "P1", "dismantle", "iron_chain")
        self.give(engine, "AI1", "tao")
        route = Router({"dismantle_area": "hand", "jiepai:target": FIRST})
        self.assertTrue(self.play(engine, f"play:dismantle:{trick}:AI1", route))
        mark = len(self.texts(engine))
        self.assertTrue(self.play(engine, f"play:iron_chain:{chain}:AI1", route))
        self.assertEqual(self.asked(route), [("P1", "dismantle_area"), ("P1", "jiepai:target")])
        self.assertEqual((engine.in_state("AI1", "chained"), engine.times_used("P1", "jiepai:trick", "turn")),
                         (False, 2))
        self.assertEqual(self.lines(engine, mark), [
            "美洛耶塔使用【铁索连环】。", "曹操横置武将牌，进入连环状态。", "美洛耶塔发动节拍，节拍：对曹操额外结算一次。",
            "【铁索连环】对曹操额外结算一次。", "曹操重置武将牌，脱离连环状态。"])

    def test_ezuo_may_be_a_fire_attack_and_the_one_it_hurts_uses_a_kill_back(self) -> None:
        engine = self.scene(("sableye", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan", suit="hearts")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "sha", "shan", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"ezuo:card": FIRST, "ezuo:kind": "fire_attack",
                        "ezuo:target": lambda request: option(request, value="AI1"), "fire_attack_show": FIRST, "ask:ezuo": YES,
                        "fire_attack_discard": lambda request: option(request, category="discard")})
        self.acted(engine, "skill:ezuo", route)
        self.assertEqual(self.asked(route), [("P1", "ezuo:card"), ("P1", "ezuo:kind"), ("P1", "ezuo:target"),
                                             ("AI1", "fire_attack_show"), ("P1", "fire_attack_discard"), ("AI1", "ask:ezuo")])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.kinds(engine, "P1")), (3, 2, []))
        self.assertEqual(self.lines(engine, mark), [
            "勾魂眼发动恶作，使用【火攻】。", "无懈响应链结束，当前目标的锦囊效果生效。", "关羽展示【杀】。",
            "勾魂眼弃置【闪】，关羽受到1点火焰伤害。", "关羽受到勾魂眼造成的1点火属性火攻伤害，体力降至3。",
            "关羽视为使用【杀】对勾魂眼。", "【杀】已锁定勾魂眼为实际目标。", "勾魂眼受到关羽造成的1点杀伤害，体力降至2。"])

    def test_mozhuang_turns_a_supply_cut_and_a_fire_attack(self) -> None:
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        cut, _ = self.give(engine, "P1", "bingliang", "tao")
        red = engine._definition(cut).suit.value in ("hearts", "diamonds")
        self.give(engine, "AI1", "duel", suit="hearts" if red else "spades")
        mark = len(self.texts(engine))
        route = Router({"mozhuang:cost": FIRST})
        self.assertTrue(self.play(engine, f"play:bingliang:{cut}:AI1", route))
        self.assertEqual(self.asked(route), [("AI1", "mozhuang:cost")])
        self.assertEqual((self.zone(engine, cut), engine.times_used("AI1", "mozhuang", "turn")),
                         (engine._player("P1").judgment_zone_id, 1))
        self.assertEqual(self.lines(engine, mark), [
            "关羽使用【兵粮寸断】。", "勾魂眼发动魔装，弃置【决斗】。", "勾魂眼发动魔装，将目标转移为关羽。"])
        engine = self.scene(("guanyu", "sableye"))
        self.clear_hand(engine)
        attack, _ = self.give(engine, "P1", "fire_attack", "tao", suit="hearts")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "shan", suit="hearts")
        mark = len(self.texts(engine))
        route = Router({"mozhuang:cost": FIRST, "fire_attack_show": FIRST,
                        "fire_attack_discard": lambda request: option(request, category="discard")})
        self.assertTrue(self.play(engine, f"play:fire_attack:{attack}:AI1", route))
        self.assertEqual(self.asked(route), [("AI1", "mozhuang:cost"), ("P1", "fire_attack_show"),
                                             ("P1", "fire_attack_discard")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1"), self.kinds(engine, "P1")), (3, 3, []))
        self.told(engine, mark, "关羽使用【火攻】。", "勾魂眼发动魔装，将目标转移为关羽。", "关羽受到关羽造成的1点火属性火攻伤害，体力降至3。")

    def test_tidai_hears_a_supply_cut_and_a_fire_attack_as_it_hears_the_old_tricks(self) -> None:
        """No code changed here: 替代 asks of every card that names its target, and the two name it since #65.  Pinned
        because ``docs/SKILLS.md`` says of the skill which cards it works for."""
        for kind, asked_for, lines in (
                ("bingliang", [("P1", "tidai:skill")],
                 ["长尾怪手使用【兵粮寸断】。", "百变怪获得【珍藏】。", "百变怪不再拥有【珍藏】。"]),
                ("fire_attack", [("P1", "tidai:skill"), ("P1", "fire_attack_show")],
                 ["长尾怪手使用【火攻】。", "百变怪获得【珍藏】。"])):
            with self.subTest(kind=kind):
                engine = self.scene(TABLE)
                self.clear_hand(engine)
                self.give(engine, "P1", "tao", suit="hearts")
                card = self.give(engine, "AI1", kind)[0]
                self.it_is_the_turn_of(engine, "AI1")
                mark = len(self.texts(engine))
                route = Router({"tidai:skill": FIRST, "fire_attack_show": FIRST})
                self.assertTrue(self.play(engine, f"play:{kind}:{card}:P1", route, seat="AI1"))
                self.assertEqual(self.asked(route), asked_for)
                self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))    # and is gone again once the card is done
                self.assertEqual(self.lines(engine, mark)[:len(lines)], lines)

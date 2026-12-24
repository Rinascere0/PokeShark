"""The skills of 百变怪 (ditto): 变身 and 替代."""

from __future__ import annotations

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option

TABLE = ("ditto", "aipom", "mudsdale", "guanyu", "lvbu")
"""The table of the scenes: 百变怪 with two other heroes of the wild kingdom, whose skills are the rules' to give."""


class BianshenTests(SkillCase):
    def test_a_skill_of_another_wild_hero_is_had_as_its_own_button_included(self) -> None:
        engine = self.scene(("ditto", "aipom", "weavile", "guanyu", "lvbu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({"bianshen:hero": lambda request: option(request, value="AI2"),
                        "bianshen:skill": lambda request: option(request, value="yanggong")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai", "yanggong"))
        self.assertEqual(engine.flag("P1", "bianshen"), "yanggong")
        self.assertEqual(self.asked(route), [("P1", "bianshen:hero"), ("P1", "bianshen:skill")])
        self.told(engine, mark, "百变怪获得【佯攻】。")
        self.assertEqual(sorted(self.action_ids(engine)), ["skill:yanggong:AI1", "skill:yanggong:AI3"])

    def test_taking_another_skill_the_one_taken_before_goes(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.fired(engine, "preparation", "P1",
                   Router({"bianshen:hero": FIRST, "bianshen:skill": FIRST}))
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai", "zhencang"))
        mark = len(self.texts(engine))
        route = Router({"bianshen:hero": FIRST, "bianshen:skill": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai", "naili"))    # 耐力 of 重泥挽马, the other hero left
        self.assertEqual(engine.flag("P1", "bianshen"), "naili")
        self.assertEqual(self.asked(route), [("P1", "bianshen:hero"), ("P1", "bianshen:skill")])
        self.told(engine, mark, "百变怪失去【珍藏】。", "百变怪获得【耐力】。")

    def test_saying_no_changes_nothing_and_nobody_is_asked_where_no_skill_is_to_take(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        route = Router({"bianshen:hero": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "bianshen:hero")])
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))
        self.assertEqual(self.said(engine, "获得【"), 0)
        engine = self.scene(("ditto", "guanyu"))                 # the standard heroes' skills are the engine's own
        route = Router({"bianshen:hero": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))


class TidaiTests(SkillCase):
    def test_the_skill_is_had_until_the_card_is_done_and_hears_of_what_the_card_does(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        _, sha = self.give(engine, "P1", "tao", "sha")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"tidai:skill": FIRST, "dismantle_area": "hand", "zhencang": YES,
                        "zhencang:discard": lambda request: option(request, value=sha)})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "tidai:skill"), ("AI1", "dismantle_area"),
                                             ("P1", "zhencang"), ("P1", "zhencang:discard")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])                # 珍藏 brought the 桃 back; the 杀 went for it
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))    # and is gone again once the card is done
        self.told(engine, mark, "长尾怪手使用【过河拆桥】。", "百变怪获得【珍藏】。", "百变怪发动珍藏，获得【桃】（hearts:3）",
                  "百变怪发动珍藏，弃置【杀】。", "过河拆桥弃置百变怪的【桃】。", "百变怪不再拥有【珍藏】。")

    def test_a_chain_that_names_the_hero_is_heard(self) -> None:
        """铁索连环 names its seats since 2026-12-24 (the user's word: 铁索应该有目标), so 替代 hears it as it hears
        the cards that named the hero before: a skill of the source's is had until the card is done."""
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", suit="hearts")
        chain = self.give(engine, "AI1", "iron_chain")[0]
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"tidai:skill": FIRST})
        self.acted(engine, f"play:iron_chain:{chain}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "tidai:skill")])
        self.assertEqual((engine.skills_of("P1"), engine.in_state("P1", "chained")), (("bianshen", "tidai"), True))
        self.assertEqual(self.lines(engine, mark), [
            "长尾怪手使用【铁索连环】。", "百变怪获得【珍藏】。", "百变怪横置武将牌，进入连环状态。", "百变怪不再拥有【珍藏】。"])

    def test_saying_no_keeps_the_card_lost_and_nothing_is_asked_where_the_source_has_no_skill_to_take(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"tidai:skill": PASS, "dismantle_area": "hand"})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "tidai:skill"), ("AI1", "dismantle_area")])
        self.assertEqual(self.kinds(engine, "P1"), ["sha"])
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))
        self.assertEqual(self.said(engine, "获得【"), 0)
        engine = self.scene(("ditto", "guanyu"))                 # 关羽's skills are the engine's own: none to take
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "sha")
        self.give(engine, "AI1", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"dismantle_area": "hand"})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(self.asked(route), [("AI1", "dismantle_area")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])


class TheWhitelistTests(SkillCase):
    """The copyable whitelist (the draft's 注册白名单): what may be taken and what may not."""

    def test_a_hero_whose_skills_are_all_out_of_the_whitelist_is_not_asked_of(self) -> None:
        engine = self.scene(("ditto", "donphan", "guanyu", "lvbu", "machao"))
        self.clear_hand(engine)
        route = Router({"bianshen:hero": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                     # 地震 and 坚硬 are limited: nothing to copy
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))
        engine = self.scene(("ditto", "zoroark", "guanyu", "lvbu", "machao"))
        route = Router({"bianshen:hero": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [])                     # 幻影 copies, 大喊 is limited

    def test_a_locked_skill_of_the_whitelist_is_copyable_all_the_same(self) -> None:
        engine = self.scene(("ditto", "espeon", "guanyu", "lvbu", "machao"))
        self.clear_hand(engine)
        route = Router({"bianshen:hero": FIRST,
                        "bianshen:skill": lambda request: option(request, value="yuanshi")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai", "yuanshi"))   # 远视: locked, copyable

    def test_the_copy_lasts_until_this_turn_is_over(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        route = Router({"bianshen:hero": FIRST, "bianshen:skill": FIRST})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai", "zhencang"))
        mark = len(self.texts(engine))
        route = Router()
        self.finish_turn(engine, route)
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))    # 至下个回合开始
        self.told(engine, mark, "百变怪不再拥有【珍藏】。")


class TidaiCapTests(SkillCase):
    def test_it_is_once_a_turn(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "tao")
        self.give(engine, "AI1", "dismantle", "dismantle")
        self.it_is_the_turn_of(engine, "AI1")
        route = Router({"tidai:skill": FIRST, "dismantle_area": "hand"})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual(len([kind for _, kind in self.asked(route) if kind == "tidai:skill"]), 1)
        route = Router({"tidai:skill": FIRST, "dismantle_area": "hand"})
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual([kind for _, kind in self.asked(route) if kind == "tidai:skill"], [])   # twice a turn is once too many
        self.assertEqual(engine.skills_of("P1"), ("bianshen", "tidai"))    # the first copy went with the card

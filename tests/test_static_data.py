from __future__ import annotations

import unittest
from collections import Counter

from pokeshark.engine.kinds import DamageKind, KillReason
from pokeshark.data.cards import (
    CARD_DEFINITIONS, CARD_KINDS, CARD_KIND_BY_ID, CARD_KIND_BY_NAME, CardCategory, Edition, Suit,
)
from pokeshark.data.heroes import Faction, Gender, HEROES, SKILLS, STANDARD_HEROES
from pokeshark.data.modes import DIFFICULTIES, MODE_BY_ID, MODES, Difficulty, HeroSelectionMethod, Identity
from pokeshark.data.words import DAMAGE_KIND_LABELS, KILL_REASON_LABELS, damage_kind_label, kill_reason_label


EXPECTED_CARD_SHEET = {
    Suit.SPADES: {
        "A": ("闪电", "决斗", None), "2": ("八卦阵", "雌雄双股剑", "寒冰剑"),
        "3": ("过河拆桥", "顺手牵羊", None), "4": ("过河拆桥", "顺手牵羊", None),
        "5": ("青龙偃月刀", "绝影", None), "6": ("乐不思蜀", "青釭剑", None),
        "7": ("南蛮入侵", "杀", None), "8": ("杀", "杀", None), "9": ("杀", "杀", None),
        "10": ("杀", "杀", None), "J": ("无懈可击", "顺手牵羊", None),
        "Q": ("丈八蛇矛", "过河拆桥", None), "K": ("大宛", "南蛮入侵", None),
    },
    Suit.CLUBS: {
        "A": ("诸葛连弩", "决斗", None), "2": ("八卦阵", "杀", "仁王盾"),
        "3": ("过河拆桥", "杀", None), "4": ("过河拆桥", "杀", None),
        "5": ("的卢", "杀", None), "6": ("乐不思蜀", "杀", None),
        "7": ("南蛮入侵", "杀", None), "8": ("杀", "杀", None), "9": ("杀", "杀", None),
        "10": ("杀", "杀", None), "J": ("杀", "杀", None),
        "Q": ("借刀杀人", "无懈可击", None), "K": ("借刀杀人", "无懈可击", None),
    },
    Suit.HEARTS: {
        "A": ("桃园结义", "万箭齐发", None), "2": ("闪", "闪", None),
        "3": ("桃", "五谷丰登", None), "4": ("桃", "五谷丰登", None),
        "5": ("麒麟弓", "赤兔", None), "6": ("桃", "乐不思蜀", None),
        "7": ("桃", "无中生有", None), "8": ("桃", "无中生有", None),
        "9": ("桃", "无中生有", None), "10": ("杀", "杀", None),
        "J": ("杀", "无中生有", None), "Q": ("桃", "过河拆桥", "闪电"),
        "K": ("爪黄飞电", "闪", None),
    },
    Suit.DIAMONDS: {
        "A": ("诸葛连弩", "决斗", None), "2": ("闪", "闪", None),
        "3": ("闪", "顺手牵羊", None), "4": ("闪", "顺手牵羊", None),
        "5": ("闪", "贯石斧", None), "6": ("闪", "杀", None),
        "7": ("闪", "杀", None), "8": ("闪", "杀", None), "9": ("闪", "杀", None),
        "10": ("闪", "杀", None), "J": ("闪", "闪", None),
        "Q": ("桃", "方天画戟", "无懈可击"), "K": ("杀", "紫骍", None),
    },
}


EXPECTED_HEROES = {
    "曹操": (Faction.WEI, Gender.MALE, 4), "司马懿": (Faction.WEI, Gender.MALE, 3),
    "夏侯惇": (Faction.WEI, Gender.MALE, 4), "张辽": (Faction.WEI, Gender.MALE, 4),
    "许褚": (Faction.WEI, Gender.MALE, 4), "郭嘉": (Faction.WEI, Gender.MALE, 3),
    "甄姬": (Faction.WEI, Gender.FEMALE, 3), "刘备": (Faction.SHU, Gender.MALE, 4),
    "关羽": (Faction.SHU, Gender.MALE, 4), "张飞": (Faction.SHU, Gender.MALE, 4),
    "诸葛亮": (Faction.SHU, Gender.MALE, 3), "赵云": (Faction.SHU, Gender.MALE, 4),
    "马超": (Faction.SHU, Gender.MALE, 4), "黄月英": (Faction.SHU, Gender.FEMALE, 3),
    "孙权": (Faction.WU, Gender.MALE, 4), "甘宁": (Faction.WU, Gender.MALE, 4),
    "吕蒙": (Faction.WU, Gender.MALE, 4), "黄盖": (Faction.WU, Gender.MALE, 4),
    "周瑜": (Faction.WU, Gender.MALE, 3), "大乔": (Faction.WU, Gender.FEMALE, 3),
    "陆逊": (Faction.WU, Gender.MALE, 3), "孙尚香": (Faction.WU, Gender.FEMALE, 3),
    "华佗": (Faction.QUN, Gender.MALE, 3), "吕布": (Faction.QUN, Gender.MALE, 4),
    "貂蝉": (Faction.QUN, Gender.FEMALE, 3),
}


EXPECTED_SKILLS_BY_HERO = {
    "曹操": {"奸雄", "护驾"}, "司马懿": {"反馈", "鬼才"}, "夏侯惇": {"刚烈"},
    "张辽": {"突袭"}, "许褚": {"裸衣"}, "郭嘉": {"天妒", "遗计"},
    "甄姬": {"倾国", "洛神"}, "刘备": {"仁德", "激将"}, "关羽": {"武圣"},
    "张飞": {"咆哮"}, "诸葛亮": {"观星", "空城"}, "赵云": {"龙胆"},
    "马超": {"马术", "铁骑"}, "黄月英": {"集智", "奇才"},
    "孙权": {"制衡", "救援"}, "甘宁": {"奇袭"}, "吕蒙": {"克己"},
    "黄盖": {"苦肉"}, "周瑜": {"英姿", "反间"}, "大乔": {"国色", "流离"},
    "陆逊": {"谦逊", "连营"}, "孙尚香": {"结姻", "枭姬"},
    "华佗": {"急救", "青囊"}, "吕布": {"无双"}, "貂蝉": {"离间", "闭月"},
}


class CardCatalogTests(unittest.TestCase):
    def test_deck_counts_and_every_suit_rank_print_match_rules_appendix(self) -> None:
        # 2026-12-23: the 军争 deck's 52 cards joined (docs/RULES_CORE.md section 5, item 16)
        self.assertEqual(len(CARD_DEFINITIONS), 160)
        self.assertEqual(len({card.definition_id for card in CARD_DEFINITIONS}), 160)
        self.assertEqual(Counter(card.edition for card in CARD_DEFINITIONS),
                         {Edition.STANDARD: 104, Edition.EX: 4, Edition.CONTENTION: 52})
        self.assertEqual(Counter(card.category for card in CARD_DEFINITIONS), {
            CardCategory.BASIC: 85, CardCategory.TRICK: 50, CardCategory.EQUIPMENT: 25,
        })
        self.assertEqual(Counter(card.suit for card in CARD_DEFINITIONS), {suit: 40 for suit in Suit})

        for suit, rows in EXPECTED_CARD_SHEET.items():
            for rank, expected in rows.items():
                cards = [card for card in CARD_DEFINITIONS if card.suit is suit and card.rank == rank]
                standard = sorted(
                    (card for card in cards if card.edition is Edition.STANDARD),
                    key=lambda card: card.copy_number,
                )
                ex = [card.name for card in cards if card.edition is Edition.EX]
                self.assertEqual(tuple(card.name for card in standard), expected[:2], f"{suit.value} {rank}")
                self.assertEqual(ex, [expected[2]] if expected[2] else [], f"{suit.value} {rank} EX")
                self.assertEqual({card.point for card in cards}, {standard[0].point})

        # the 32 kinds of the rules as they were taken over, the 军争 deck's 11 (2026-12-23) and the 23 of the pack 万象天境
        # (16 environments and the two tricks that clear them, 2026-12-23; since 2027-01-03 19 environments -- the four auras
        # 顺风, 水流环, 光墙 and 反射壁 came, 治愈铃声 became a trick -- and four tricks): the prints of the pack are in no deck
        # that names no pack (``tests/test_environment_data.py``)
        self.assertEqual(len(CARD_KINDS), 66)


class HeroCatalogTests(unittest.TestCase):
    def test_the_25_standard_heroes_and_skill_references_match_rules_appendix(self) -> None:
        self.assertEqual(len(STANDARD_HEROES), 25)
        self.assertEqual(len({hero.hero_id for hero in STANDARD_HEROES}), 25)
        self.assertEqual({hero.name for hero in STANDARD_HEROES}, set(EXPECTED_HEROES))
        for hero in STANDARD_HEROES:
            self.assertEqual((hero.faction, hero.gender, hero.base_hp), EXPECTED_HEROES[hero.name])
            self.assertGreaterEqual(hero.base_hp, 1)

            self.assertTrue(hero.skill_ids)
            self.assertEqual(
                {next(skill.name for skill in SKILLS if skill.skill_id == skill_id) for skill_id in hero.skill_ids},
                EXPECTED_SKILLS_BY_HERO[hero.name],
            )
            for skill_id in hero.skill_ids:
                self.assertEqual(next(skill for skill in SKILLS if skill.skill_id == skill_id).hero_id, hero.hero_id)

    def test_the_69_heroes_of_the_wild_kingdom_are_one_kingdom_and_genderless(self) -> None:
        """The heroes of the wild kingdom (2026-12-11, stage S): all of one kingdom and of no gender (the 雌雄双股剑 and
        anything that asks of a gender do nothing to them)."""
        wild = [hero for hero in HEROES if hero not in STANDARD_HEROES]
        self.assertEqual(len(HEROES), 110)        # the twenty-five standard heroes and the wild kingdom's eighty-five
        self.assertEqual(len(wild), 85)           # (the pack L00's thirteen legends joined on 2026-12-23)
        self.assertEqual(len({hero.hero_id for hero in wild}), 85)
        self.assertEqual({hero.name for hero in wild} & {hero.name for hero in STANDARD_HEROES}, set())
        for hero in wild:
            with self.subTest(hero=hero.hero_id):
                self.assertIs(hero.faction, Faction.WILD)
                self.assertIs(hero.gender, Gender.NONE)
                self.assertIn(hero.base_hp, (3, 4))
                self.assertTrue(hero.skill_ids)
                for skill_id in hero.skill_ids:
                    self.assertEqual(next(skill for skill in SKILLS if skill.skill_id == skill_id).hero_id, hero.hero_id)
        # the ten a skill of theirs grants (气魄, 忍气, 冰魄, 轻羽, 花舞, 剑姿, 盾姿, 影袭, 灼炎, 受惊): written with the hero that grants them
        on_a_hero = {skill_id for hero in HEROES for skill_id in hero.skill_ids}
        granted = [skill for skill in SKILLS if skill.skill_id not in on_a_hero]
        self.assertEqual(len(granted), 12)            # 气魄, 忍气, 冰魄, 轻羽, 花舞, 剑姿, 盾姿, 影袭, 灼炎, 受惊,
        # 飞扬, 跋扈 -- and the last two are the modes': they live under the landlord namespace, no hero's own
        self.assertTrue(all(skill.hero_id in {hero.hero_id for hero in wild} | {"landlord"} for skill in granted))
        self.assertEqual({skill.hero_id for skill in granted} - {hero.hero_id for hero in wild}, {"landlord"})

    def test_every_skill_of_the_data_is_named_once_and_the_lord_skills_are_three(self) -> None:
        self.assertEqual(len(SKILLS), 219)           # the 40 of the twenty-five standard heroes, the 177 of the wild
        # kingdom (the pack L00's 37 among them), and the 2 the modes grant (飞扬 and 跋扈, the 斗地主 landlord's)
        self.assertEqual(len({skill.skill_id for skill in SKILLS}), len(SKILLS))
        self.assertEqual({skill.name for skill in SKILLS if skill.is_lord_skill}, {"护驾", "激将", "救援"})
        self.assertTrue(all(skill.description and skill.text_key for skill in SKILLS))


class SetupDataTests(unittest.TestCase):
    def test_six_modes_and_shared_setup_options_are_declared(self) -> None:
        self.assertEqual(len(MODES), 6)
        duel = MODE_BY_ID["duel"]
        self.assertEqual((duel.player_count, duel.ai_count, duel.starting_hand_sizes), (2, 1, (4, 4)))
        self.assertEqual(duel.opening_actor, "random")
        self.assertEqual(duel.first_turn_draw_count, 1)
        self.assertEqual(duel.initial_seat_distance, 1)
        self.assertFalse(duel.lord_skills_enabled)

        two_heroes = MODE_BY_ID["two_heroes"]
        self.assertEqual(two_heroes.name, "斗地主（1地主2农民）")
        self.assertEqual((two_heroes.player_count, two_heroes.ai_count), (3, 2))
        self.assertEqual(two_heroes.starting_hand_sizes, (4, 4, 4))
        self.assertEqual((two_heroes.player_current_hp_delta, two_heroes.player_max_hp_delta), (0, 0))
        self.assertEqual(two_heroes.opening_actor, "landlord")
        self.assertEqual(two_heroes.initial_seat_distance, 1)
        self.assertTrue(two_heroes.public_identity)

        happy_pair = MODE_BY_ID["happy_pair"]
        self.assertEqual(happy_pair.name, "欢乐成双（2v2）")
        self.assertEqual((happy_pair.player_count, happy_pair.ai_count), (4, 3))
        self.assertEqual(happy_pair.starting_hand_sizes, (4, 4, 4, 5))   # the fourth seat begins with five cards
        self.assertEqual(happy_pair.seat_sides, ("player_side", "ai_side", "ai_side", "player_side"))
        self.assertEqual(happy_pair.opening_actor, "player")
        self.assertEqual(happy_pair.first_turn_draw_count, 1)            # the first turn is the first seat's
        self.assertTrue(happy_pair.public_identity)
        self.assertFalse(happy_pair.identity_counts)

        identity_mode = MODE_BY_ID["five_player_identity"]
        self.assertEqual((identity_mode.player_count, identity_mode.ai_count), (5, 4))
        self.assertEqual(sum(count for _, count in identity_mode.identity_counts), 5)
        self.assertTrue(identity_mode.random_seating)
        self.assertEqual(identity_mode.opening_actor, "lord")
        self.assertEqual(identity_mode.starting_hand_sizes, (4, 4, 4, 4, 4))
        self.assertEqual(dict(identity_mode.identity_counts), {
            Identity.LORD: 1, Identity.LOYALIST: 1, Identity.REBEL: 2, Identity.TURNCOAT: 1,
        })
        self.assertEqual((identity_mode.lord_current_hp_delta, identity_mode.lord_max_hp_delta), (1, 1))

        eight = MODE_BY_ID["eight_player_identity"]
        self.assertEqual((eight.player_count, eight.ai_count), (8, 7))
        self.assertEqual(sum(count for _, count in eight.identity_counts), 8)
        self.assertTrue(eight.random_seating)
        self.assertEqual(eight.opening_actor, "lord")
        self.assertEqual(eight.starting_hand_sizes, (4,) * 8)
        self.assertEqual(dict(eight.identity_counts), {
            Identity.LORD: 1, Identity.LOYALIST: 2, Identity.REBEL: 4, Identity.TURNCOAT: 1,
        })
        self.assertEqual((eight.lord_current_hp_delta, eight.lord_max_hp_delta), (1, 1))

        doudizhu = MODE_BY_ID["two_heroes"]
        # the landlord of 斗地主 starts one vigour above its hero (2026-12-17, the user's word); the peasants do not
        self.assertEqual((doudizhu.lord_current_hp_delta, doudizhu.lord_max_hp_delta), (0, 1))

        arena = MODE_BY_ID["arena"]
        # 擂台 (2026-12-30): the draft's lord opens, and its first turn draws one card instead of two
        self.assertEqual(arena.name, "擂台（1v1）")
        self.assertEqual((arena.player_count, arena.ai_count), (2, 1))
        self.assertEqual(arena.starting_hand_sizes, (4, 4))
        self.assertEqual((arena.first_turn_draw_count, arena.initial_seat_distance), (1, 1))
        self.assertFalse(arena.lord_skills_enabled)
        self.assertFalse(arena.public_identity)
        self.assertFalse(arena.identity_counts)
        self.assertFalse(arena.seat_sides)

        self.assertEqual({item.difficulty for item in DIFFICULTIES}, set(Difficulty))
        self.assertEqual(len(HeroSelectionMethod), 3)


class IdentifierTests(unittest.TestCase):
    def test_a_card_kind_is_found_by_id_and_by_name_and_a_card_is_its_kind(self) -> None:
        # the rules read a kind by its identifier and print the kind's name: both lookups are one table
        self.assertEqual(set(CARD_KIND_BY_ID), {kind.kind_id for kind in CARD_KINDS})
        self.assertEqual(set(CARD_KIND_BY_NAME), {kind.name for kind in CARD_KINDS})
        for kind in CARD_KINDS:
            self.assertIs(CARD_KIND_BY_ID[kind.kind_id], kind)
            self.assertIs(CARD_KIND_BY_NAME[kind.name], kind)
        for card in CARD_DEFINITIONS:
            self.assertIs(CARD_KIND_BY_ID[card.kind_id], CARD_KIND_BY_NAME[card.name])
            self.assertEqual(card.name, CARD_KIND_BY_ID[card.kind_id].name)

    def test_every_kind_of_damage_and_kill_reason_has_a_word(self) -> None:
        self.assertEqual(set(DAMAGE_KIND_LABELS), {kind.value for kind in DamageKind})
        self.assertEqual(set(KILL_REASON_LABELS), {reason.value for reason in KillReason})
        self.assertEqual(damage_kind_label(DamageKind.KILL), "杀")
        self.assertEqual(kill_reason_label(KillReason.BORROW_SWORD), "借刀杀人")
        # one the tables do not know stands for itself
        self.assertEqual(damage_kind_label("test"), "test")
        self.assertEqual(kill_reason_label("test"), "test")


if __name__ == "__main__":
    unittest.main()
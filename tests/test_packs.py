"""The packs of the wild kingdom (2026-12-15, the draft's section 6): a base pack and five expansions, every hero in one
of them; a game is laid out from the heroes of the packs that are on (a pool written ``wild+B00+E01``), and nothing else
of the game changes -- a set-up that names no pack gets the pool as before.  Since 2026-12-23 one pack is of cards
(万象天境): it turns no hero on and is ``tests/test_environment_data.py``'s."""

from __future__ import annotations

import unittest

from pokeshark.data import packs as pack_data
from pokeshark.data.heroes import HEROES, STANDARD_HEROES
from pokeshark.data.modes import ALL_POOLS, STANDARD_POOL, WILD_POOL, heroes_of_pool, pool_of, split_pool
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.table import PLAY, HUMAN, Table, TableSetup


def union(*packs: str) -> set[str]:
    return set().union(*(pack_data.pack_heroes(pack_id) for pack_id in packs))


class PackDataTests(unittest.TestCase):
    def test_a_base_pack_of_twenty_seven_and_five_expansions_of_nine_hold_every_hero_once(self) -> None:
        wild = [hero.hero_id for hero in HEROES if hero not in STANDARD_HEROES]
        # ... and beside them the pack of the thirteen legends (七域传说, 2026-12-23) and one pack of cards, which
        # holds no hero (万象天境, 2026-12-23: tests/test_environment_data.py)
        self.assertEqual([pack.pack_id for pack in pack_data.PACKS], ["B00", "E01", "E02", "E03", "E04", "E05", "L00", "C01"])
        self.assertEqual([pack.name for pack in pack_data.PACKS],
                         ["初始伙伴", "探索之旅", "崭露锋芒", "蜕变之路", "玄机百变", "奇想无界", "七域传说", "万象天境"])
        self.assertEqual([len(pack.heroes) for pack in pack_data.PACKS], [27, 9, 9, 9, 9, 9, 13, 0])
        self.assertEqual(pack_data.BASE_PACK, "B00")
        # each hero of the wild kingdom in one pack only, and the heroes the draft names (its tables of section 6)
        seated = [hero_id for pack in pack_data.PACKS for hero_id in pack.heroes]
        self.assertEqual((len(seated), len(set(seated)), sorted(seated)), (85, 85, sorted(wild)))
        self.assertEqual(pack_data.PACKS[6].heroes,
                         ("mewtwo", "hooh", "lugia", "groudon", "kyogre", "dialga", "palkia",
                          "reshiram", "zekrom", "xerneas", "yveltal", "solgaleo", "lunala"))
        self.assertEqual(pack_data.PACKS[0].heroes[:5], ("xatu", "hoothoot", "hawlucha", "scizor", "aipom"))
        self.assertEqual(pack_data.PACKS[1].heroes, ("excadrill", "kingdra", "rotom", "chansey", "greninja", "mamoswine", "klinklang", "exeggutor", "landorus"))
        self.assertEqual(pack_data.PACKS[5].heroes, ("porygonz", "beautifly", "bellossom", "bisharp", "aegislash", "zoroark", "ditto", "mew", "shaymin"))
        # a pack's heroes as the pool lists them, whatever order the pack names them in
        self.assertEqual(pack_data.pack_heroes("E05"), ("porygonz", "beautifly", "bellossom", "bisharp", "aegislash", "zoroark", "ditto", "mew", "shaymin"))
        self.assertEqual(pack_data.PACK_OF_HERO["shaymin"], "E05")
        self.assertEqual(pack_data.PACK_OF_HERO["mudsdale"], "E03")

    def test_a_pool_of_packs_is_the_heroes_of_the_packs_that_are_on_in_the_order_of_the_pool(self) -> None:
        wild = heroes_of_pool(WILD_POOL)
        self.assertEqual(len(wild), 85)
        self.assertEqual((split_pool("wild+B00+E01"), split_pool("wild"), split_pool("standard")), (("wild", ("B00", "E01")), ("wild", ()), ("standard", ())))
        self.assertEqual((pool_of("wild", ("E01", "B00")), pool_of("wild"), pool_of("standard")), ("wild+B00+E01", "wild", "standard"))
        self.assertEqual(len(heroes_of_pool("wild+B00")), 27)
        self.assertEqual(heroes_of_pool("wild+B00+E01"), tuple(hero_id for hero_id in wild if hero_id in union("B00", "E01")))
        self.assertEqual(heroes_of_pool("wild+E01+B00"), heroes_of_pool("wild+B00+E01"))          # the order the packs are written in is nothing
        self.assertEqual((len(heroes_of_pool("wild+E05")), len(heroes_of_pool("wild+B00+E01+E02+E03+E04+E05"))), (9, 72))
        self.assertEqual(len(heroes_of_pool("wild+B00+E01+E02+E03+E04+E05+L00")), 85)
        # what is not a pool: an unknown pack, a pack beside another pool, a pack twice, a mark with nothing after it
        for bad in ("wild+B09", "standard+B00", "all+B00", "wild+B00+B00", "wild+", "wild+B00+", "bogus", None, 12):
            with self.subTest(pool=bad), self.assertRaises(ValueError):
                heroes_of_pool(bad)
        # the three pools of before are what they were
        self.assertEqual((len(heroes_of_pool(STANDARD_POOL)), len(heroes_of_pool(ALL_POOLS))), (25, 110))


class PackGameTests(unittest.TestCase):
    def test_a_game_is_laid_out_from_the_packs_that_are_on_and_its_disguise_is_of_them_too(self) -> None:
        roster = resolve_roster(mode_id="five_player_identity", player_hero_id="zoroark", seed=20261207, hero_pool="wild+B00+E05")
        inside = union("B00", "E05")
        self.assertEqual((roster.hero_pool, len(roster.hero_ids)), ("wild+B00+E05", 5))
        self.assertLessEqual(set(roster.hero_ids), inside)
        self.assertIn(roster.disguise_hero_id, inside)            # the hero dealt to 索罗亚克 to hide behind
        again = resolve_roster(mode_id="five_player_identity", player_hero_id="zoroark", seed=20261207, hero_pool="wild+E05+B00")
        self.assertEqual((again.hero_ids, again.disguise_hero_id, again.identities),
                         (roster.hero_ids, roster.disguise_hero_id, roster.identities))   # one pool, however its packs are written
        # a hero of a pack that is off, a pool that is not one
        with self.assertRaises(ValueError):
            resolve_roster(mode_id="duel", player_hero_id="mudsdale", seed=1, hero_pool="wild+B00")
        with self.assertRaises(ValueError):
            resolve_roster(mode_id="duel", player_hero_id="caocao", seed=1, hero_pool="wild+B00")
        with self.assertRaises(ValueError):
            resolve_roster(mode_id="duel", player_hero_id="xatu", seed=1, hero_pool="wild+B09")

    def test_a_skill_is_registered_whatever_packs_are_on_so_a_hero_can_be_given_what_a_pack_that_is_off_holds(self) -> None:
        """The draft's section 6: skills and common rules are registered whatever packs are on -- 袋龙 grants 轻身, 狩猎凤蝶
        轻身 and 轻快, 雪米 is given 天恩, though 摔角鹰人 and 波克基斯 (the base pack) are not at the table."""
        roster = resolve_roster(mode_id="five_player_identity", player_hero_id="kangaskhan", seed=20261207, hero_pool="wild+E04+E05")
        self.assertEqual(roster.hero_ids, ("kangaskhan", "zoroark", "absol", "bisharp", "gallade"))
        self.assertEqual([pack_data.PACK_OF_HERO[hero_id] for hero_id in ("hawlucha", "togekiss", "kangaskhan", "beautifly", "shaymin")],
                         ["B00", "B00", "E04", "E05", "E05"])
        table = Table(TableSetup(mode="five_player_identity", hero="kangaskhan", seed=20261207, hero_pool="wild+E04+E05"), presentation=True,
                      pace=lambda kind: 1)
        table.start()
        engine = table._engine
        self.assertEqual(engine.skills_of("P1"), ("xuqi",))
        for skill_id in ("qingshen", "qingkuai", "tianen"):
            engine.gain("P1", skill_id)
        self.assertEqual(engine.skills_of("P1"), ("xuqi", "qingshen", "qingkuai", "tianen"))

    def test_the_table_keeps_the_pool_as_written_plays_its_record_again_and_refuses_what_is_not_one(self) -> None:
        table = Table(TableSetup(mode="five_player_identity", hero="zoroark", seed=20261207, hero_pool="wild+B00+E05"), presentation=True,
                      pace=lambda kind: 1)
        self.assertEqual(table.setup.hero_pool, "wild+B00+E05")
        self.assertEqual(table.record["setup"]["pool"], "wild+B00+E05")
        table.start()
        names = [table._engine.name(seat) for seat in table.seats]
        again = Table.replay(table.record)
        again.start()
        self.assertEqual((again.seats, [again._engine.name(seat) for seat in again.seats]), (table.seats, names))
        for bad in ("wild+B09", "wild+B00+B00", "wild+", None):
            with self.subTest(pool=bad), self.assertRaises(ValueError):
                Table(TableSetup(hero_pool=bad))
        with self.assertRaises(ValueError):
            Table(TableSetup(mode="duel", hero="mudsdale", hero_pool="wild+B00"))
        drawn = Table(TableSetup(mode="duel", seed=20261207, hero_pool="wild+B00"))
        self.assertEqual((drawn.setup.hero, drawn.setup.hero in union("B00")), ("staraptor", True))
        # a set-up that names no pack is the pool as before: every hero of the wild kingdom
        self.assertEqual(len(heroes_of_pool(Table(TableSetup(mode="duel", hero="mudsdale", hero_pool="wild")).setup.hero_pool)), 85)


if __name__ == "__main__":
    unittest.main()

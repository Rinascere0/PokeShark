"""The data of the pack 万象天境 (C01, the draft's sections 1.8 and 7; 2026-12-23): its twenty-eight cards and their
kinds, the pack beside any pool of heroes, the deck of a game laid out with it, the words the theme has for it, and
what the codex says of it.  How the cards play is ``tests/test_environment.py``; what a page shows of them is
``tests/test_environment_pages.py``.

The numbers here are what the tree printed: the deck of the rules is the 160 of ``docs/RULES_CORE.md`` (section 5,
item 16, the 军争篇), and a game with the pack is dealt from 188 -- 182 until 2027-01-03, when the user gave the pack
new texts: 求雨 is 雨天, 清除浓雾 is 除雾, 治愈铃声 is a trick and not an aura, and the pack grew by the auras 顺风,
水流环, 光墙 and 反射壁 and the trick 替身 (six prints: fourteen red and fourteen black).  The three older kinds of
card count 45 kinds where they counted 32; the pack's own cards, its kinds and its words are as the data gives them."""

from __future__ import annotations

import unittest

from pokeshark import presenter
from pokeshark.data import cards as card_data
from pokeshark.data import packs as pack_data
from pokeshark.data.modes import ALL_POOLS, STANDARD_POOL, WILD_POOL, heroes_of_pool, pool_of, split_pool
from pokeshark.engine import environment as environment_module
from pokeshark.engine.match import create_match, deck_definitions, deck_of, resolve_roster
from pokeshark.table import HUMAN, Table, TableSetup

PRINTS = (
    ("hearts", "7", "sunny_day"), ("clubs", "8", "rain_dance"), ("diamonds", "9", "sandstorm"), ("spades", "10", "snowscape"),
    ("diamonds", "6", "electric_terrain"), ("clubs", "7", "grassy_terrain"), ("hearts", "8", "psychic_terrain"),
    ("spades", "7", "misty_terrain"),
    ("spades", "6", "spikes"), ("hearts", "6", "spikes"), ("diamonds", "8", "stealth_rock"), ("clubs", "9", "stealth_rock"),
    ("spades", "8", "toxic_spikes"), ("spades", "9", "sticky_web"),
    ("spades", "J", "haze"), ("hearts", "Q", "mist"), ("diamonds", "J", "safeguard"),
    ("spades", "Q", "tailwind"), ("hearts", "10", "aqua_ring"), ("diamonds", "10", "light_screen"), ("clubs", "10", "reflect"),
    ("hearts", "9", "heal_bell"),
    ("diamonds", "7", "rapid_spin"), ("clubs", "J", "rapid_spin"), ("clubs", "Q", "defog"), ("hearts", "J", "defog"),
    ("diamonds", "Q", "substitute"), ("clubs", "K", "substitute"),
)
"""The twenty-eight prints by their suit, their rank and their kind, in the order the data lists them (the draft's 7.7: the
weather, the terrain, the hazards, the auras -- the seven of 2027-01-03 after the three of the draft --, then the tricks of
the pack)."""

ENVIRONMENT_KINDS = (
    ("sunny_day", "大晴天", "weather"), ("rain_dance", "雨天", "weather"), ("sandstorm", "沙暴", "weather"),
    ("snowscape", "雪景", "weather"),
    ("electric_terrain", "电气场地", "terrain"), ("grassy_terrain", "青草场地", "terrain"), ("psychic_terrain", "精神场地", "terrain"),
    ("misty_terrain", "薄雾场地", "terrain"),
    ("spikes", "撒菱", "hazard"), ("stealth_rock", "隐形岩", "hazard"), ("toxic_spikes", "毒菱", "hazard"),
    ("sticky_web", "黏黏网", "hazard"),
    ("haze", "黑雾", "aura"), ("mist", "白雾", "aura"), ("safeguard", "神秘守护", "aura"), ("tailwind", "顺风", "aura"),
    ("aqua_ring", "水流环", "aura"), ("light_screen", "光墙", "aura"), ("reflect", "反射壁", "aura"),
)
TRICKS = (("heal_bell", "治愈铃声"), ("rapid_spin", "高速旋转"), ("defog", "除雾"), ("substitute", "替身"))
"""The tricks of the pack, in the order the data lists them: 治愈铃声 was the fourth aura until 2027-01-03."""
NEW_KINDS = ("tailwind", "aqua_ring", "light_screen", "reflect", "substitute")
"""The kinds of 2027-01-03: the user has given no face for them yet, so a page draws them as paper cards."""
NOTE = "环境牌包，28 张：21 张环境牌（天气、场地、钉子、光环），另有治愈铃声、除雾、高速旋转、替身四种锦囊共 7 张"
TAGS = {"weather": "天气", "terrain": "场地", "hazard": "钉子", "aura": "光环"}
"""What a card's small word says of its subtype: also what a slot of that subtype is called."""


def environment_kinds() -> list[card_data.CardKindDefinition]:
    return [kind for kind in card_data.CARD_KINDS if kind.category is card_data.CardCategory.ENVIRONMENT]


class CardDataTests(unittest.TestCase):
    def test_the_pack_holds_twenty_eight_prints_each_of_its_own_kind_in_the_order_of_its_table(self) -> None:
        cards = card_data.C01_DEFINITIONS
        self.assertEqual([(card.suit.value, card.rank, card.kind_id) for card in cards], list(PRINTS))
        self.assertEqual([card.name for card in cards], [card_data.CARD_KIND_BY_ID[kind].name for _, _, kind in PRINTS])
        self.assertEqual([card.definition_id for card in cards], [f"{suit}_{rank}_C01_1" for suit, rank, _ in PRINTS])
        self.assertEqual([(card.edition, card.copy_number) for card in cards], [(card_data.Edition.C01, 1)] * 28)
        self.assertEqual([card.point for card in cards], [card_data.RANK_POINTS[card.rank] for card in cards])
        self.assertEqual([card_data.CARD_BY_ID[card.definition_id] for card in cards], list(cards))

    def test_the_suits_are_fourteen_red_and_fourteen_black_over_the_ranks_six_to_the_king(self) -> None:
        """The draft leaves the suits and the ranks to the project (7.7): ten and ten of twenty, eleven and eleven since
        2026-12-27 (the user's word made the two tricks two each), fourteen and fourteen since 2027-01-03 (the user's new
        texts added six prints: the suits and the ranks were the project's choice again)."""
        cards = card_data.C01_DEFINITIONS
        red = [card for card in cards if card.suit in (card_data.Suit.HEARTS, card_data.Suit.DIAMONDS)]
        self.assertEqual((len(red), len(cards) - len(red)), (14, 14))
        self.assertEqual(sorted({card.rank for card in cards}), sorted({"6", "7", "8", "9", "10", "J", "Q", "K"}))
        # no two prints alike in suit and rank
        self.assertEqual(len({(card.suit, card.rank) for card in cards}), 28)
        # the counts: the draft's -- the weather, the terrain, 黑雾, 白雾, 神秘守护 and 治愈铃声 one each, 撒菱 and
        # 隐形岩 two --, the two tricks two each since 2026-12-27 (the user's word), and since 2027-01-03 the four
        # new auras one each and 替身 two (the suits and the ranks balanced again)
        counts: dict[str, int] = {}
        for card in cards:
            counts[card.kind_id] = counts.get(card.kind_id, 0) + 1
        self.assertEqual(counts, {kind: (2 if kind in ("spikes", "stealth_rock", "rapid_spin", "defog", "substitute") else 1)
                                  for _, _, kind in PRINTS})
        self.assertEqual({kind: counts[kind] for kind in NEW_KINDS},
                         {"tailwind": 1, "aqua_ring": 1, "light_screen": 1, "reflect": 1, "substitute": 2})

    def test_nineteen_kinds_in_four_subtypes_and_four_tricks_are_the_pack(self) -> None:
        kinds = environment_kinds()
        self.assertEqual([(kind.kind_id, kind.name, kind.subtype) for kind in kinds], list(ENVIRONMENT_KINDS))
        self.assertEqual([(kind.kind_id, kind.name, kind.category.value, kind.subtype) for kind in card_data.CARD_KINDS
                          if kind.kind_id in {kind_id for kind_id, _ in TRICKS}],
                         [(kind_id, name, "trick", "immediate") for kind_id, name in TRICKS])
        self.assertEqual((len(card_data.CARD_KINDS), len(kinds)), (66, 19))     # (61, 16) until 2027-01-03
        # the three kinds of before count 45 kinds (32 until the 军争篇 came in), and the fourth is the pack's own: a
        # game without the pack still counts three (the draft's 1.8)
        by_category: dict[str, int] = {}
        for kind in card_data.CARD_KINDS:
            by_category[kind.category.value] = by_category.get(kind.category.value, 0) + 1
        self.assertEqual(by_category, {"basic": 6, "trick": 19, "equipment": 22, "environment": 19})
        # the kinds of the pack come last, its tricks after the environments
        self.assertEqual([kind.kind_id for kind in card_data.CARD_KINDS][-23:],
                         [kind for kind, _, _ in ENVIRONMENT_KINDS] + [kind for kind, _ in TRICKS])
        # the slots of the engine are the subtypes: the weather and the terrain over the whole table, a hazard and an
        # aura over a seat
        self.assertEqual(tuple(environment_module.GLOBAL), ("weather", "terrain"))
        self.assertEqual(tuple(sorted(environment_module.LOCAL_KINDS)),
                         tuple(sorted(kind for kind, _, _ in ENVIRONMENT_KINDS[8:])))
        self.assertEqual(tuple(sorted(kind.subtype for kind in kinds)),
                         ("aura",) * 7 + ("hazard",) * 4 + ("terrain",) * 4 + ("weather",) * 4)

    def test_every_card_says_what_it_does_and_no_card_of_the_pack_is_in_the_deck_of_the_rules(self) -> None:
        for kind in card_data.CARD_KINDS:
            self.assertTrue(kind.name and kind.description and kind.display_summary, kind.kind_id)
        pack_kinds = {kind for kind, _, _ in PRINTS}
        self.assertEqual([card.definition_id for card in card_data.CARD_DEFINITIONS if card.kind_id in pack_kinds], [])
        self.assertEqual({card.edition for card in card_data.CARD_DEFINITIONS},
                         {card_data.Edition.STANDARD, card_data.Edition.EX, card_data.Edition.CONTENTION})


class DeckDataTests(unittest.TestCase):
    def test_the_rules_deck_is_whole_and_the_pack_comes_after_it(self) -> None:
        self.assertEqual(len(card_data.CARD_DEFINITIONS), 160)          # the 108 as they were taken over and the 军争 52
        self.assertEqual(len(card_data.ALL_CARD_DEFINITIONS), 188)
        self.assertEqual((len(card_data.CARD_BY_ID), card_data.CARD_BY_ID["hearts_7_C01_1"].name), (188, "大晴天"))
        self.assertIs(deck_definitions(), card_data.CARD_DEFINITIONS)
        self.assertEqual(deck_definitions(("C01",)), card_data.CARD_DEFINITIONS + card_data.C01_DEFINITIONS)
        self.assertEqual([card.edition.value for card in deck_definitions(("C01",))].count("C01"), 28)


class PackDataTests(unittest.TestCase):
    def test_the_pack_of_cards_stands_after_the_packs_of_heroes_and_turns_no_hero_on(self) -> None:
        # (2026-12-23: the pack of the legends, L00, stands after the six and before the pack of cards)
        self.assertEqual([pack.pack_id for pack in pack_data.PACKS], ["B00", "E01", "E02", "E03", "E04", "E05", "L00", "C01"])
        self.assertEqual([len(pack.heroes) for pack in pack_data.PACKS], [27, 9, 9, 9, 9, 9, 13, 0])
        self.assertEqual((pack_data.PACK_BY_ID["C01"].name, pack_data.PACK_BY_ID["C01"].note),
                         ("万象天境", NOTE))
        self.assertEqual(pack_data.CARD_PACKS, ("C01",))
        self.assertEqual(pack_data.HERO_PACKS, ("B00", "E01", "E02", "E03", "E04", "E05", "L00"))
        self.assertEqual(len(pack_data.wild_heroes()), 85)

    def test_the_pack_is_written_in_the_pool_beside_any_pool_and_is_read_back_from_it(self) -> None:
        self.assertEqual([split_pool(pool) for pool in ("wild+B00+C01", "standard+C01", "all+C01", "wild", "standard", "wild+C01")],
                         [("wild", ("B00", "C01")), ("standard", ("C01",)), ("all", ("C01",)), ("wild", ()), ("standard", ()),
                          ("wild", ("C01",))])
        self.assertEqual([pool_of("wild", ("C01", "B00")), pool_of("wild", ("C01",)), pool_of("standard", ("C01",)),
                          pool_of("standard"), pool_of("all", ("C01",)), pool_of("all")],
                         ["wild+B00+C01", "wild+C01", "standard+C01", "standard", "all+C01", "all"])
        # a pack of heroes is not written beside another pool than the wild kingdom's: it would name no pool
        self.assertEqual((pool_of("standard", ("C01", "B00")), pool_of("standard", ("B00",))), ("standard+C01", "standard"))

    def test_a_pack_of_cards_changes_no_hero_of_the_pool(self) -> None:
        wild, standard = heroes_of_pool(WILD_POOL), heroes_of_pool(STANDARD_POOL)
        self.assertEqual((len(wild), len(standard), len(heroes_of_pool(ALL_POOLS))), (85, 25, 110))
        self.assertEqual(heroes_of_pool("standard+C01"), standard)
        self.assertEqual(heroes_of_pool("all+C01"), heroes_of_pool("all"))
        self.assertEqual(heroes_of_pool("wild+B00+C01"), heroes_of_pool("wild+B00"))
        # naming the pack of cards alone names no pack of heroes: every hero of the wild kingdom, as ``wild`` alone
        self.assertEqual(heroes_of_pool("wild+C01"), wild)
        for bad in ("standard+B00", "all+B00", "wild+C09", "wild+C01+C01", "standard+C01+B00", "wild+", "standard+C01+",
                    "bogus+C01"):
            with self.subTest(pool=bad), self.assertRaises(ValueError):
                heroes_of_pool(bad)

    def test_the_deck_has_the_pack_where_the_pool_names_it_and_only_the_packs_of_cards(self) -> None:
        self.assertEqual([deck_of(pool) for pool in ("wild+B00+C01", "standard+C01", "all+C01", "wild", "standard", "wild+B00+E01")],
                         [("C01",), ("C01",), ("C01",), (), (), ()])


class MatchTests(unittest.TestCase):
    """A game laid out with the pack: its deck is the 188 (the rules' 160 and the pack's 28), its state names the pack,
    and a game without it is the rules' deck alone."""

    def test_a_game_with_the_pack_is_dealt_from_the_188_and_names_the_pack(self) -> None:
        roster = resolve_roster(mode_id="duel", player_hero_id="guanyu", seed=20261207, hero_pool="standard+C01")
        state = create_match(roster, human_player_ids=frozenset({HUMAN}))
        self.assertEqual((roster.hero_pool, state.card_packs, len(state.cards)), ("standard+C01", ("C01",), 188))
        editions = [card_data.CARD_BY_ID[card.definition_id].edition.value for card in state.cards.values()]
        self.assertEqual((editions.count("standard"), editions.count("EX"), editions.count("contention"), editions.count("C01")),
                         (104, 4, 52, 28))
        deck = state.zones["draw_pile"].card_ids
        self.assertEqual(len(deck), 180)             # the 188 less the eight dealt (four each)
        self.assertEqual(sum(1 for card_id in deck if card_data.CARD_BY_ID[card_id[5:]].edition is card_data.Edition.C01), 28)

    def test_a_game_without_the_pack_is_the_rules_deck_and_none_of_the_pack(self) -> None:
        state = create_match(resolve_roster(mode_id="duel", player_hero_id="guanyu", seed=20261207, hero_pool="standard"),
                             human_player_ids=frozenset({HUMAN}))
        self.assertEqual((state.card_packs, len(state.cards)), ((), 160))

    def test_the_table_keeps_the_pool_plays_its_record_again_and_names_the_pack_to_a_page(self) -> None:
        table = Table(TableSetup(mode="duel", hero="guanyu", seed=20261207, hero_pool="standard+C01"), presentation=True,
                      pace=lambda kind: 1)
        self.assertEqual(table.setup.hero_pool, "standard+C01")
        table.start()
        view = table.view(HUMAN)
        self.assertEqual((view["card_packs"], view["environment"]), (["C01"], []))
        again = Table.replay(table.record)
        again.start()
        self.assertEqual((again._engine.state.card_packs, [again._engine.name(seat) for seat in again.seats]),
                         (("C01",), [table._engine.name(seat) for seat in table.seats]))
        # the wild kingdom with the pack of cards alone: every hero of the pool, and the deck of the pack
        drawn = Table(TableSetup(mode="duel", seed=20261207, hero_pool="wild+C01"), presentation=True, pace=lambda kind: 1)
        drawn.start()
        self.assertEqual((drawn.setup.hero_pool, drawn._engine.state.card_packs, len(heroes_of_pool(drawn.setup.hero_pool))),
                         ("wild+C01", ("C01",), 85))
        self.assertEqual(len(drawn._engine.state.cards), 188)
        # a game that names no pack of cards: no environment area, the rules' deck alone -- whatever the course of the game
        plain = Table(TableSetup(mode="duel", hero="guanyu", seed=20261207), presentation=True, pace=lambda kind: 1)
        plain.start()
        self.assertEqual((plain.view(HUMAN)["card_packs"], plain._engine.state.card_packs, len(plain._engine.state.cards)),
                         ([], (), 160))


class ThemeTests(unittest.TestCase):
    """The words the theme has for the pack: made from the data by ``tools/make_theme.py`` (its ``--check`` holds the file
    to what it makes), so what is read here is what a page writes."""

    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()

    def test_the_theme_names_the_fourth_kind_and_the_pack_and_says_of_each_card_what_it_does(self) -> None:
        theme = self.theme
        self.assertEqual(theme.data["card_categories"],
                         {"basic": "基本牌", "trick": "锦囊牌", "equipment": "装备牌", "environment": "环境牌"})
        self.assertEqual(theme.data["packs"]["C01"],
                         {"name": "万象天境", "note": NOTE})
        self.assertEqual(list(theme.data["packs"]), ["B00", "E01", "E02", "E03", "E04", "E05", "L00", "C01"])
        words = theme.data["cards"]
        for kind_id, name, subtype in ENVIRONMENT_KINDS:
            with self.subTest(kind=kind_id):
                self.assertEqual((words[kind_id]["name"], words[kind_id]["tag"], words[kind_id]["category"]),
                                 (name, TAGS[subtype], "environment"))
                # what the card says on its face is its kind's short text
                self.assertEqual(words[kind_id]["text"], card_data.CARD_KIND_BY_ID[kind_id].display_summary)
        for kind_id, name in TRICKS:
            with self.subTest(kind=kind_id):
                self.assertEqual((words[kind_id]["name"], words[kind_id]["tag"], words[kind_id]["category"]),
                                 (name, "锦囊", "trick"))
        # what a slot is called is the small word of a card of its subtype, and the field is the weather and the terrain
        self.assertEqual([presenter.slot_word(word, self.theme) for word in ("weather", "terrain", "hazard", "aura")],
                         ["天气", "场地", "钉子", "光环"])
        self.assertEqual(presenter.FIELD_SLOTS, ("weather", "terrain"))
        self.assertEqual(presenter.FIELD_SLOTS, tuple(environment_module.GLOBAL))

    def test_a_card_of_the_pack_carries_the_face_the_user_gave(self) -> None:
        theme = self.theme
        card = presenter.card_view("hearts_7_C01_1", theme)
        self.assertEqual((card["kind"], card["name"], card["category"], card["subtype"]), ("sunny_day", "大晴天", "environment", "weather"))
        self.assertEqual((card["id"], card["suit"], card["rank"], card["point"], card["red"], card["suit_name"]),
                         ("hearts_7_C01_1", "hearts", "7", 7, True, "红桃"))
        self.assertEqual((card["tag"], card["text"]), ("天气", theme.data["cards"]["sunny_day"]["text"]))
        self.assertEqual(card["colour"], "#b8862b")
        self.assertEqual(card["art"], "art/card/sunny_day.png")          # the face the user gave (2026-12-25)
        self.assertEqual(card["face"], theme.art["faces"]["sunny_day"])
        self.assertEqual(card["seal"], "")
        trick = presenter.card_view("diamonds_7_C01_1", theme)
        self.assertEqual((trick["name"], trick["category"], trick["tag"], trick["colour"]),
                         ("高速旋转", "trick", "锦囊", "#4c8a5c"))
        self.assertEqual(trick["text"], theme.data["cards"]["rapid_spin"]["text"])
        self.assertEqual((trick["art"], trick["face"], trick["seal"]),
                         ("art/card/rapid_spin.png", theme.art["faces"]["rapid_spin"], ""))   # the user gave it (2026-12-27)
        # every kind of the pack had its face since 2026-12-27 (the sixteen environments since 2026-12-25; the 军争篇's
        # kinds since 2026-12-23) -- the faces the user gave print the names of that day: 求雨, 清除浓雾 and 治愈铃声 as an
        # aura.  The five kinds of 2027-01-03 have no face yet and are paper cards (``docs/PENDING_ISSUES.md``).
        pack_kinds = {kind for kind, _, _ in PRINTS}
        self.assertEqual([kind_id for kind_id in theme.art["card"] if kind_id in pack_kinds], [])
        pack_kind_ids = {entry[2] for entry in PRINTS}
        self.assertEqual(sorted(kind_id for kind_id in theme.art["card"] if kind_id in pack_kind_ids),
                         sorted(pack_kind_ids - set(NEW_KINDS)))
        self.assertEqual([kind_id for kind_id, _, _ in ENVIRONMENT_KINDS if kind_id not in theme.art["faces"]], list(NEW_KINDS[:4]))
        self.assertNotIn("substitute", theme.art["faces"])
        self.assertEqual((len(theme.art["card"]), sum(1 for kind in card_data.CARD_KINDS if kind.kind_id in theme.art["card"])), (61, 61))


class CodexOfThePackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()
        cls.codex = presenter.codex_view(cls.theme)

    def test_the_tab_of_the_cards_has_a_fourth_group_for_the_pack_and_an_entry_for_each_of_its_kinds(self) -> None:
        groups = self.codex["tabs"][1]["groups"]
        self.assertEqual([(group["id"], group["name"], len(group["entries"])) for group in groups],
                         [("basic", "基本牌", 6), ("trick", "锦囊牌", 19), ("equipment", "装备牌", 22), ("environment", "环境牌", 19)])
        entries = groups[3]["entries"]
        first_print = {}
        for suit, rank, kind in PRINTS:
            first_print.setdefault(kind, f"{suit}_{rank}_C01_1")
        tag = {kind: TAGS[subtype] for kind, _, subtype in ENVIRONMENT_KINDS}
        self.assertEqual([(entry["id"], entry["name"], entry["card"]["id"], entry["card"]["tag"], [fact["text"] for fact in entry["facts"]])
                          for entry in entries],
                         [(kind_id, name, first_print[kind_id], tag[kind_id], [tag[kind_id]]) for kind_id, name, _ in ENVIRONMENT_KINDS])
        for entry in entries:
            with self.subTest(entry=entry["id"]):
                self.assertEqual([line["name"] for line in entry["lines"]], [None])
                self.assertEqual(entry["lines"][0]["text"], entry["card"]["text"])
                self.assertEqual((entry["card"]["category"], entry.get("art")), ("environment", None))
        # the tab of the heroes has no group for it: a pack of cards has no heroes
        self.assertEqual([group["id"] for group in self.codex["tabs"][0]["groups"]],
                         list(pack_data.HERO_PACKS) + [STANDARD_POOL])

    def test_the_tricks_of_the_pack_are_the_last_entries_of_the_tricks(self) -> None:
        tricks = next(group for group in self.codex["tabs"][1]["groups"] if group["id"] == "trick")["entries"]
        self.assertEqual([(entry["id"], entry["name"], entry["card"]["id"], entry["card"]["tag"]) for entry in tricks[-4:]],
                         [("heal_bell", "治愈铃声", "hearts_9_C01_1", "锦囊"), ("rapid_spin", "高速旋转", "diamonds_7_C01_1", "锦囊"),
                          ("defog", "除雾", "clubs_Q_C01_1", "锦囊"), ("substitute", "替身", "diamonds_Q_C01_1", "锦囊")])

    def test_how_the_game_is_played_says_how_environments_work_and_that_the_pack_is_its_own(self) -> None:
        entries = self.codex["tabs"][2]["groups"][0]["entries"]
        self.assertEqual([entry["id"] for entry in entries],
                         ["basics", "wins", "turn", "controls", "terms", "environment", "route", "heroes", "first"])
        environment = next(entry for entry in entries if entry["id"] == "environment")
        self.assertEqual(environment["name"], "环境牌：天气、场地、钉子、光环")
        self.assertEqual([(line["name"], line["inline"]) for line in environment["lines"]],
                         [("环境", True), ("天气和场地", True), ("钉子和光环", True), ("持续时间", True), ("怎么清除", True)])
        self.assertTrue(all(line["text"] for line in environment["lines"]))
        # the words of 2027-01-03 (the user's texts): the four tricks by their names, and no name of the day before
        said = "".join(line["text"] for line in environment["lines"])
        for word in ("【除雾】", "【治愈铃声】", "【替身】", "【高速旋转】", "28 张"):
            self.assertIn(word, said)
        for word in ("【清除浓雾】", "【求雨】", "20 张"):
            self.assertNotIn(word, said)
        first = next(entry for entry in entries if entry["id"] == "first")
        self.assertEqual([line["name"] for line in first["lines"]], ["难度", "武将池", "扩展包", "环境牌包"])
        self.assertIn("「万象天境」是牌的扩展包", first["lines"][-1]["text"])


class PoolOfThePageTests(unittest.TestCase):
    """What the set-up page reads and writes (``pool_chosen``, ``pool_written``): the pack of cards is a key beside any pool."""

    def test_a_kept_pool_turns_the_pack_on_where_it_names_it(self) -> None:
        self.assertEqual([presenter.pool_chosen(kept) for kept in ("", "wild", "standard", "standard+C01", "wild+B00+C01",
                                                                   "wild+C01", "wild+", "bogus+C01", "standard+C09", "all+C01")],
                         [("wild", ("B00",)), ("wild", ("B00", "E01", "E02", "E03", "E04", "E05", "L00")), ("standard", ()),
                          ("standard", ("C01",)), ("wild", ("B00", "C01")), ("wild", ("B00", "C01")), ("wild", ("B00",)),
                          ("wild", ("B00", "C01")), ("standard", ()), ("wild", ("B00", "C01"))])

    def test_what_a_page_chose_is_written_with_the_pack_beside_any_pool(self) -> None:
        self.assertEqual([presenter.pool_written(pool, packs) for pool, packs in (
            ("wild", ("B00", "C01")), ("wild", ("C01",)), ("wild", ("C01", "B00")), ("standard", ("C01",)), ("standard", ()),
            ("standard", ("C01", "B00")), ("wild", ("B00",)), ("standard", ("B00",)), ("wild", ()))],
                         ["wild+B00+C01", "wild+C01", "wild+B00+C01", "standard+C01", "standard", "standard+C01", "wild+B00",
                          "standard", "wild"])


if __name__ == "__main__":
    unittest.main()

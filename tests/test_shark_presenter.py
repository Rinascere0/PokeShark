"""The theme, the pacing and the presenter: the model a page draws, made from the table."""

from __future__ import annotations

import collections
import copy
import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import Path

from pokeshark import pacing, presenter
from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.data import modes as mode_data
from pokeshark.data import packs as pack_data
from pokeshark.engine import ai_beliefs
from pokeshark.engine.state import GamePhase
from pokeshark.presenter import Theme, card_view, game_view, hero_view, option_words, setup_form, skill_view
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Table, TableSetup, fingerprint

from tests import frozen_ai, sample_views
from tests.skill_case import clear_hand, give

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
JIANREN_SEED = 20261200             # 剑刃's three prompts in one game of the frozen computer (2026-12-20;
                                    # rescanned 2026-12-23: the pool of ``all`` grew the pack 七域传说)

GAME = dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED)


def setUpModule():
    """The games these tests read are played by the computer of the starting point of the plan of the AI
    (``tests/frozen_ai.py``): what is pinned here is the model, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)
MODEL_KEYS = {"view", "me", "mode", "mode_name", "difficulty", "difficulty_name", "seed", "identities", "turn", "phase",
              "phase_name", "current", "current_name", "seats", "hand", "table", "stage", "request", "log",
              "sounds", "result", "seq", "art",          # art (stage L1): what the theme has for the page itself;
              "phases"}                                  # phases (2026-12-11): the phases of a turn, for the page's indicator
LINE_KEYS = {"seq", "turn", "text", "private", "parts", "kind", "level", "owner"}
"""Of a line of the log: what the rules said and in what pieces a page draws it, and -- since the user's UI review of
2026-12-11 asked for a log with levels, grouped by turns and with signs -- of what kind it is, at what level it is shown and
whose turn it opens."""
STAGE_KEYS = {"kind", "text", "actor", "cards", "targets", "damage", "name", "line", "lines", "about"}
"""Of the stage: the last action shown, and ``line``, what the rules said before it (2026-12-11: a page writes it on the card
of the seat that lost vigour); ``lines`` (2026-12-13), on a damage only: the same without the seat's own name, by the seat;
``about`` (2027-01-01, PENDING 159/176): the seats the action is ABOUT -- the seat a 无懈可击's battle is about, and the two
seats of a 决斗 being resolved -- what a page that came in the middle of it cannot know but from this."""
SEAT_KEYS = {"id", "index", "order", "me", "control", "hero", "hp", "max_hp", "alive", "role", "role_name",
             "role_colour", "hand", "equips", "slots", "judge", "marks", "distance", "current",
             "piles", "states", "turned", "cut", "chips"}          # what the skills of the wild kingdom leave (stage S)
SKILL_KEYS = {"id", "name", "text", "lord", "locked", "kind"}      # of a skill as the set-up form says of it
SKILL_KEYS_OF_A_SEAT = SKILL_KEYS | {"gained", "spent", "tag"}     # of a skill as a seat that has it now says of it
DUEL_SEED = 20261210


def make_theme_module():
    """``tools/make_theme.py`` as a module (the ``tools`` folder is not a package)."""
    spec = importlib.util.spec_from_file_location("make_theme", ROOT / "tools" / "make_theme.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def walk(table: Table, theme: Theme, seat: str = HUMAN):
    """Play ``table`` out with the computer answering.

    Yields ``(model, request, view)`` at every stop -- the model read as a page reads it (after the one before)
    and ``table.view(seat)`` of that moment -- and, at the end, ``(model, None, view)``.
    """
    transition = table.start()
    after = 0
    while transition.request is not None:
        model = game_view(table, theme, seat=seat, after=after)
        after = model["seq"]
        yield model, transition.request, table.view(seat)
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    yield game_view(table, theme, seat=seat, after=after), None, table.view(seat)


def five_player(pace=pacing.Pacer(1), shown: bool = True) -> Table:
    """A five-player game of medium difficulty from ``BASE_SEED``, shown (the pauses on) unless told otherwise."""
    return Table(TableSetup(**GAME), presentation=shown, pace=pace if shown else None)


def me(model: dict) -> dict:
    return next(seat for seat in model["seats"] if seat["me"])


def own_cards(view: dict, seat: str = HUMAN) -> set:
    return set(next(player for player in view["seats"] if player["id"] == seat)["cards"] or [])


def said_before(events: list, seq: int) -> str:
    """What the rules said last before the last cue there is among ``events`` told up to ``seq``: the nearest line of the log
    before that cue -- and nothing where the cue before it stands between, for then the line was said of that one.  This is
    what ``stage["line"]`` says (``game_view``), worked out here the other way round: from the events, not kept from the walk."""
    told = [event for event in events if event["seq"] <= seq]
    last = max(index for index, event in enumerate(told) if event["kind"] == "present")
    for event in reversed(told[:last]):
        if event["kind"] == "log":
            return event["text"]
        if event["kind"] == "present":
            break
    return ""


def first_stop(setup: dict, kind: str, prompt: str | None = None, where=None) -> dict:
    """The model of the first stop of ``kind`` (of the prompt ``prompt``, one that ``where`` accepts) of a game from
    ``setup``, the computer answering every request on the way there."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    transition, after, theme = table.start(), 0, Theme.load()
    while transition.request is not None:
        model = game_view(table, theme, after=after)
        after = model["seq"]
        if transition.request.kind == kind and (prompt is None or transition.request.prompt == prompt) and (
                where is None or where(model)):
            return model
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    raise AssertionError(f"the game has no stop {prompt or kind}")


PAGE_FIVE = dict(mode="five_player_identity", difficulty="medium", hero="ganning", identity="rebel", pool="standard", seed=BASE_SEED)
"""The five-player game the tests of the pages play (``FIVE`` of ``tests/test_shark_ui.py``): P1 甘宁, a rebel; AI1 孙权 the
lord, AI2 周瑜 his loyalist, AI3 大乔 a rebel and AI4 张飞 the turncoat.  The marks of identity are read on it (``MarkTests``)."""
MARKED_SEAT_KEYS = {"markable", "mark", "beliefs"}
"""Of a seat, where the page marks the hidden identities (a ``RoleMarks`` given to ``game_view``): whether it can be marked, its
mark, and -- by the automatic way alone -- what is believed of it."""


def page_five_table(difficulty: str = "medium") -> Table:
    """``PAGE_FIVE`` at ``difficulty``, shown (the pauses on, each one step: no game of this seed and this difficulty is like
    another's)."""
    return Table(TableSetup(mode=PAGE_FIVE["mode"], difficulty=difficulty, hero=PAGE_FIVE["hero"], identity=PAGE_FIVE["identity"],
                            hero_pool=PAGE_FIVE["pool"], seed=PAGE_FIVE["seed"]), presentation=True, pace=lambda kind: 1)


def marks_walk(table: Table, theme: Theme, *ways):
    """Like ``walk``, reading TWO models at every stop: the model without marks (what a sample is made of) and, for each way
    of ``ways`` (a ``presenter.RoleMarks``), the model with those marks.  Yields ``(plain, marked, request)`` -- ``marked`` a
    list, one model a way -- and ``(plain, marked, None)`` at the end."""
    transition = table.start()
    after = 0
    while transition.request is not None:
        plain = game_view(table, theme, after=after)
        marked = [game_view(table, theme, after=after, marks=way) for way in ways]
        after = plain["seq"]
        yield plain, marked, transition.request
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    yield game_view(table, theme, after=after), [game_view(table, theme, after=after, marks=way) for way in ways], None


def seat_named(model: dict, seat_id: str) -> dict:
    """The seat ``seat_id`` of a model."""
    return next(seat for seat in model["seats"] if seat["id"] == seat_id)


class ThemeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

    def test_the_default_theme_is_the_one_the_data_gives(self):
        self.assertEqual(make_theme_module().build(), self.theme.data)
        self.assertEqual((self.theme.id, self.theme.name), ("sanguosha", "标准：三国杀"))

    def test_its_words_are_the_words_of_the_data(self):
        data = self.theme.data
        for kind in card_data.CARD_KINDS:
            word = data["cards"][kind.kind_id]
            self.assertEqual((word["name"], word["text"], word["category"], word["subtype"]),
                             (kind.name, kind.display_summary, kind.category.value, kind.subtype), kind.kind_id)
        for hero in hero_data.HEROES:
            word = data["heroes"][hero.hero_id]
            self.assertEqual(word["name"], hero.name, hero.hero_id)
            self.assertEqual(data["kingdoms"][word["kingdom"]]["name"], hero.faction.value, hero.hero_id)
            self.assertEqual(word["skills"], [skill.rsplit(".", 1)[-1] for skill in hero.skill_ids], hero.hero_id)
        for skill in hero_data.SKILLS:
            word = data["skills"][skill.skill_id.rsplit(".", 1)[-1]]
            self.assertEqual((word["name"], word["text"], word["lord"], word["hero"]),
                             (skill.name, skill.description, skill.is_lord_skill, skill.hero_id), skill.skill_id)
        for mode in mode_data.MODES:
            self.assertEqual(data["modes"][mode.mode_id]["name"], mode.name, mode.mode_id)
        for item in mode_data.DIFFICULTIES:
            self.assertEqual(data["difficulties"][item.difficulty.value]["name"], item.label)

    def test_a_theme_without_a_word_for_a_card_a_hero_or_a_skill_is_refused(self):
        for group, key, named in (("cards", "sha", "card sha"), ("heroes", "ganning", "hero ganning"),
                                  ("skills", "qixi", "skill ganning.qixi")):
            data = copy.deepcopy(self.theme.data)
            del data[group][key]
            with self.assertRaises(ValueError) as caught:
                Theme(data).check()
            self.assertIn(named, str(caught.exception))
        self.assertIsNone(Theme(self.theme.data).check())

    def test_there_is_no_such_theme(self):
        with self.assertRaises(ValueError):
            Theme.load("no_such_theme")

    def test_every_way_a_game_can_end_has_a_word(self):
        source = (ROOT / "pokeshark" / "engine" / "gameplay.py").read_text(encoding="utf-8")
        finished = set(re.findall(r'_finish\("([a-z_]+)"', source))
        reasons = set(re.findall(r'_finish\((?:"[a-z_]+"|[A-Za-z_]\w*), "([A-Za-z0-9_-]+)"', source))
        sides = set(re.findall(r'"([a-z_]+_side_win)"', source))
        self.assertEqual(finished, {"player_side_loss", "unfinished", "draw"})
        self.assertEqual(reasons, {"normal", "exit_to_menu", "ai_simulation_turn_limit", "no_survivors",
                                   "C-04_insufficient_cards"})
        self.assertEqual(sides, {"player_side_win", "opposing_side_win", "ai_side_win", "lord_side_win",
                                 "rebel_side_win", "turncoat_side_win", "landlord_side_win", "peasant_side_win"})
        for result in finished | sides:
            self.assertIn(result, self.theme.data["results"], result)
        for reason in reasons | {"resigned"}:
            self.assertIn(reason, self.theme.data["end_reasons"], reason)
        for outcome in ("win", "loss", "draw", "unfinished"):
            self.assertIn(outcome, self.theme.data["headlines"], outcome)
            self.assertIn(outcome, self.theme.data["outcomes"], outcome)

    def test_a_word_that_is_not_there_is_the_default_and_no_error(self):
        self.assertEqual(self.theme.word("roles", "lord"), "主公")
        self.assertEqual(self.theme.word("phases", "play"), "出牌阶段")
        self.assertEqual(self.theme.word("roles", "nobody", "somebody"), "somebody")
        self.assertIsNone(self.theme.word("roles", None, None))
        self.assertEqual(self.theme.colour("kingdoms", "wei"), self.theme.data["kingdoms"]["wei"]["colour"])
        self.assertEqual(self.theme.colour("kingdoms", "nowhere"), "#9a9a9a")

    def test_the_theme_carries_the_words_that_say_of_what_kind_a_line_of_the_log_is(self):
        """``log_kinds`` (2026-12-11): the rules write their lines of the log as sentences and say nowhere what they are about,
        so a page tells the kind of a line by its words -- the first kind of this table that fits wins, and the kinds are
        looked at in this order (a damage that came of a judgement is a damage, a skill that discards is a skill).  The table
        is written into the theme from ``presenter.DEFAULT_LOG_KINDS``, that a theme in another language carries its own."""
        words = {kind: list(said) for kind, said in presenter.DEFAULT_LOG_KINDS.items()}
        self.assertEqual(self.theme.data["log_kinds"], words)
        self.assertEqual(list(words), ["turn", "result", "damage", "heal", "skill", "use", "response", "equip", "judgement",
                                       "draw", "discard", "gain", "target", "chain"])
        self.assertEqual(make_theme_module().build()["log_kinds"], words)
        self.assertEqual(words["turn"], ["的回合开始。", "的回合结束。"])
        self.assertEqual(words["damage"], ["伤害", "濒死", "阵亡", "体力降至"])
        # what stands before a line on a page, by its kind (``LOG_ICONS``): every kind of the battle has a sign of its own, the
        # kinds that only tell -- whose turn it is, what was locked on, the end of a chain -- have the mark
        self.assertEqual(presenter.LOG_ICONS, {"use": "→", "response": "◇", "damage": "▼", "heal": "▲", "equip": "◆",
                                              "skill": "★", "judgement": "□", "draw": "△", "discard": "▽", "gain": "※",
                                              "result": "■"})
        self.assertEqual(presenter.LOG_MARK, "·")
        self.assertEqual([kind for kind in presenter.BATTLE_KINDS if kind not in presenter.LOG_ICONS], [])
        self.assertEqual([kind for kind in words if kind not in presenter.LOG_ICONS], ["turn", "target", "chain"])
        self.assertEqual([kind for kind in presenter.LOG_ICONS if kind not in words], [])
        signs = list(presenter.LOG_ICONS.values()) + [presenter.LOG_MARK]
        self.assertEqual(len(set(signs)), len(signs))                       # no two kinds share a sign
        self.assertEqual(presenter.BATTLE_KINDS, ("use", "response", "damage", "heal", "equip", "skill", "result"))


class PacingTests(unittest.TestCase):

    def test_a_hold_is_shorter_at_a_higher_speed(self):
        self.assertEqual(pacing.SPEEDS, (1, 2, 4))
        self.assertEqual([pacing.hold_ms("play", speed) for speed in pacing.SPEEDS], [950, 475, 237])
        self.assertEqual(pacing.hold_ms(None), 160)
        for kind in pacing.HOLD_MS:
            self.assertLessEqual(pacing.hold_ms(kind, 4), pacing.hold_ms(kind, 2))

    def test_a_cue_of_a_kind_nobody_knows_is_held_too(self):
        self.assertEqual(pacing.hold_ms("something new"), pacing.UNKNOWN_HOLD_MS)
        self.assertNotIn("something new", pacing.HOLD_MS)

    def test_an_unknown_speed_is_refused(self):
        for speed in (0, 3, "2", None):
            with self.assertRaises(ValueError):
                pacing.hold_ms("play", speed)

    def test_the_speed_may_change_while_the_game_goes_on(self):
        pacer = pacing.Pacer()
        self.assertEqual((pacer("play"), pacer(None)), (950, 160))
        pacer.speed = 4
        self.assertEqual((pacer("play"), pacer(None)), (237, 40))

    def test_the_holds_change_nothing_in_the_game(self):
        theme = Theme.load()
        played = []
        for table in (five_player(pacing.Pacer(1)), five_player(pacing.Pacer(4)), five_player(shown=False)):
            list(walk(table, theme))
            played.append((fingerprint(table), table.record))
        self.assertEqual(played[0], played[1])
        self.assertEqual(played[0][0], played[2][0])
        self.assertEqual(played[0][1]["steps"], played[2][1]["steps"])
        self.assertEqual(len(played[0][1]["steps"]), 49)   # the 军争 deck

    def test_a_shown_game_stops_to_be_seen_and_one_that_is_not_does_not(self):
        theme = Theme.load()
        shown = [request.kind for _, request, _ in walk(five_player(), theme) if request is not None]
        plain = [request.kind for _, request, _ in walk(five_player(shown=False), theme) if request is not None]
        self.assertEqual((len(shown), shown.count(PRESENT), shown.count(PLAY), shown.count(PROMPT)), (301, 252, 32, 17))   # the 军争 deck
        self.assertEqual((len(plain), plain.count(PLAY), plain.count(PROMPT)), (49, 32, 17))   # the 军争 deck


class CardAndHeroTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

    def test_a_card_is_drawn_with_its_name_its_suit_its_rank_and_what_it_does(self):
        card = card_view("card:clubs_3_standard_2", self.theme)
        self.assertEqual((card["id"], card["kind"], card["name"], card["category"], card["subtype"], card["suit"],
                          card["rank"], card["point"], card["red"]),
                         ("card:clubs_3_standard_2", "sha", "杀", "basic", None, "clubs", "3", 3, False))
        self.assertEqual(card["text"], card_data.CARD_KIND_BY_ID["sha"].display_summary)
        self.assertEqual(card["colour"], self.theme.data["cards"]["sha"]["colour"])
        self.assertEqual([card_view(card_id, self.theme)["red"] for card_id in
                          ("card:hearts_Q_standard_1", "card:diamonds_A_standard_1", "card:spades_K_standard_1")],
                         [True, True, False])
        self.assertEqual(card_view("card:spades_5_standard_1", self.theme)["subtype"], "weapon")

    def test_no_card_is_none(self):
        self.assertIsNone(card_view(None, self.theme))
        self.assertIsNone(card_view("", self.theme))

    def test_a_card_the_data_does_not_have_keeps_its_id(self):
        card = card_view("card:nowhere", self.theme)
        self.assertEqual((card["id"], card["name"], card["kind"], card["category"], card["text"]),
                         ("card:nowhere", "card:nowhere", "card:nowhere", None, ""))
        self.assertEqual(json.loads(json.dumps(card)), card)

    def test_a_hero_has_a_kingdom_its_colour_and_its_skills(self):
        hero = hero_view("caocao", self.theme)
        self.assertEqual((hero["id"], hero["name"], hero["kingdom"], hero["kingdom_name"], hero["hp"], hero["gender"]),
                         ("caocao", "曹操", "wei", "魏", 4, "male"))
        self.assertEqual(hero["colour"], self.theme.data["kingdoms"]["wei"]["colour"])
        self.assertEqual([skill["id"] for skill in hero["skills"]], ["jianxiong", "hujia"])
        self.assertEqual([skill["lord"] for skill in hero["skills"]], [False, True])
        self.assertEqual(hero["skills"][1]["text"], hero_data.SKILL_BY_ID["caocao.hujia"].description)

    def test_a_skill_is_found_by_its_short_name_and_by_its_full_one(self):
        self.assertEqual(skill_view("ganning.qixi", self.theme), skill_view("qixi", self.theme))
        self.assertEqual(skill_view("qixi", self.theme)["name"], "奇袭")

    def test_a_card_s_suit_and_rank_are_written_as_a_sign_and_a_number(self):
        """A page writes the suit of a card as its sign and never as its word (the user asked for signs,
        2026-12-11): in a sentence they are ``♣3``, and what a card says when the mouse rests on it begins with its
        name and them."""
        self.assertEqual([presenter.suit_sign(suit) for suit in ("spades", "hearts", "clubs", "diamonds", None, "")],
                         ["♠", "♥", "♣", "♦", "", ""])
        self.assertEqual((presenter.card_point(card_view("card:clubs_3_standard_2", self.theme)),
                          presenter.card_point(card_view("card:hearts_Q_standard_1", self.theme)),
                          presenter.card_point(card_view("card:diamonds_A_standard_1", self.theme)), presenter.card_point(None)),
                         ("♣3", "♥Q", "♦A", ""))
        self.assertEqual(presenter.card_tip(card_view("card:hearts_Q_standard_1", self.theme)),
                         "桃\u3000♥Q\n受伤时可对自己使用并回复1点体力；有人濒死时也可用来救援。")
        self.assertEqual(presenter.card_tip(card_view("card:nowhere", self.theme)), "card:nowhere")   # no suit, nothing to say of it
        self.assertEqual(presenter.card_tip(None), "")


class SetupFormTests(unittest.TestCase):

    def test_the_set_up_offers_the_modes_the_difficulties_the_heroes_and_the_roles(self):
        theme = Theme.load()
        form = setup_form(theme)
        self.assertEqual(form["view"], presenter.VIEW_VERSION)
        # art: stage L1; pools: stage S; packs: 2026-12-15; fx: the kit of the battle's show, 2026-12-29
        self.assertEqual(set(form), {"view", "modes", "difficulties", "heroes", "pools", "packs", "roles", "art", "fx"})
        # no keys of the marks of identity (two stood there from the morning of 2026-12-29: the way is the game's settings' since the
        # user's second word of that day, and the model of an identity game says it: ``MarkTests``)
        self.assertNotIn("marks", form)
        self.assertEqual([(mode["id"], mode["players"], mode["identities"]) for mode in form["modes"]],
                         [("duel", 2, False), ("two_heroes", 3, False), ("happy_pair", 4, False),
                          ("arena", 2, False),
                          ("five_player_identity", 5, True), ("eight_player_identity", 8, True)])
        self.assertEqual([mode["name"] for mode in form["modes"]], [mode.name for mode in mode_data.MODES])
        self.assertTrue(all(mode["note"] for mode in form["modes"]))
        self.assertEqual(form["difficulties"], [{"id": "simple", "name": "简单"}, {"id": "medium", "name": "中等"},
                                                {"id": "hard", "name": "困难"}])
        self.assertEqual(len(form["heroes"]), 110)
        self.assertEqual([hero["id"] for hero in form["heroes"]], [hero.hero_id for hero in hero_data.HEROES])
        self.assertEqual({key for hero in form["heroes"] for skill in hero["skills"] for key in skill}, SKILL_KEYS)
        self.assertEqual(form["heroes"][0]["skills"][1]["name"], "护驾")
        self.assertEqual([role["id"] for role in form["roles"]], ["lord", "loyalist", "rebel", "turncoat"])
        self.assertEqual([role["name"] for role in form["roles"]], ["主公", "忠臣", "反贼", "内奸"])
        self.assertEqual([role["colour"] for role in form["roles"]],
                         [theme.data["roles"][role]["colour"] for role in ("lord", "loyalist", "rebel", "turncoat")])
        self.assertEqual(json.loads(json.dumps(form)), form)

    def test_the_set_up_offers_the_packs_and_says_what_a_page_shows_of_the_pool_it_kept(self):
        """The packs of the wild kingdom (2026-12-15, the draft's section 6): a key for each, the base pack marked; and
        the three rules both pages go by -- what a page shows as chosen from the pool it kept, how a set-up writes what was
        chosen, and which heroes are offered.  Beside them, since 2026-12-23, the pack of cards 万象天境: a key beside any
        pool, no hero of its own (``tests/test_environment_data.py`` has the pool rules whole)."""
        theme = Theme.load()
        form = setup_form(theme)
        self.assertEqual([(pack["id"], pack["name"], pack["base"], len(pack["heroes"])) for pack in form["packs"]],
                         [("B00", "初始伙伴", True, 27), ("E01", "探索之旅", False, 9), ("E02", "崭露锋芒", False, 9),
                          ("E03", "蜕变之路", False, 9), ("E04", "玄机百变", False, 9), ("E05", "奇想无界", False, 9),
                          ("L00", "七域传说", False, 13), ("C01", "万象天境", False, 0)])
        self.assertEqual([pack["note"] for pack in form["packs"]], [pack.note for pack in pack_data.PACKS])   # the theme says what the data does
        # every hero of the pool is in one pack of the form, and a pack's heroes are the pool's, in its order
        pool = form["pools"][0]["heroes"]
        self.assertEqual(sorted(hero_id for pack in form["packs"] for hero_id in pack["heroes"]), sorted(pool))
        for pack in form["packs"]:
            self.assertEqual(pack["heroes"], [hero_id for hero_id in pool if hero_id in set(pack["heroes"])])
        # what a page shows as chosen: nothing kept is the first pool with the base pack alone; the pool kept from before
        # there were packs has every pack on; a pool written with its packs shows those; another pool has none -- its pack
        # of cards, where it names one
        self.assertEqual([presenter.pool_chosen(kept) for kept in ("", "wild", "wild+B00", "wild+B00+E01", "wild+E01+B00", "standard", "bogus", "wild+B09", "wild+", "standard+C01", "bogus+C01")],
                         [("wild", ("B00",)), ("wild", ("B00", "E01", "E02", "E03", "E04", "E05", "L00")), ("wild", ("B00",)), ("wild", ("B00", "E01")),
                          ("wild", ("B00", "E01")), ("standard", ()), ("wild", ("B00",)), ("wild", ("B00",)), ("wild", ("B00",)),
                          ("standard", ("C01",)), ("wild", ("B00", "C01"))])
        self.assertEqual([presenter.pool_written(*chosen) for chosen in (("wild", ("E01", "B00")), ("wild", ()), ("standard", ("B00",)),
                                                                         ("standard", ("C01",)), ("wild", ("B00", "C01")))],
                         ["wild+B00+E01", "wild", "standard", "standard+C01", "wild+B00+C01"])
        self.assertEqual([len(presenter.heroes_offered(form, *chosen)) for chosen in (("wild", ()), ("wild", ("B00",)), ("wild", ("B00", "E05")), ("standard", ()), ("standard", ("C01",)))],
                         [85, 27, 36, 25, 25])           # 85 since the pack L00 (2026-12-24): 72 + its thirteen
        self.assertEqual(presenter.heroes_offered(form, "wild", ("E05",)), tuple(hero_id for hero_id in pool if hero_id in set(form["packs"][5]["heroes"])))


class GameViewTests(unittest.TestCase):
    """One five-player game from a fixed seed, read at every stop the way a page reads it."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.table = five_player()
        cls.stops = list(walk(cls.table, cls.theme))

    def models(self):
        return [model for model, _, _ in self.stops]

    def test_every_stop_gives_a_model_that_is_data_a_json_file_can_carry(self):
        models = self.models()
        self.assertEqual(len(models), 302)      # the cues of draw, discard (2026-12-18), the harvest's show (2026-12-19) and the card a trick acted on (2026-12-19) are stops of their own; the 军争 deck runs the game shorter
        for model in models:
            self.assertEqual(set(model), MODEL_KEYS)
            self.assertEqual(json.loads(presenter.dump(model)), model)
            self.assertEqual(model["view"], presenter.VIEW_VERSION)
        self.assertEqual(models[-1]["seq"], self.table.events(HUMAN)[-1]["seq"])

    def test_every_line_is_told_once_and_in_order(self):
        lines = [line for model in self.models() for line in model["log"]]
        events = [event for event in self.table.events(HUMAN) if event["kind"] == "log"]
        self.assertEqual(len(lines), 287)          # 346 before the 军争 deck: the game runs shorter now (2026-12-23)
        self.assertEqual([(line["seq"], line["turn"], line["text"], line["private"]) for line in lines],
                         [(event["seq"], event["turn"], event["text"], event["private"]) for event in events])
        self.assertEqual(presenter.game_view(self.table, self.theme, after=0)["log"], lines)

    def test_no_line_of_the_log_shows_the_word_of_a_suit(self):
        """The rules write the suit of a card in words (``翻开【杀】（clubs:4）``, ``五谷丰登展示：杀 clubs:5``); a page
        draws the sign of the suit in its colour and the rank after it.  So every line comes in pieces -- its words,
        and the suit and rank of a card wherever the rules wrote them -- and no piece that is words holds such a note
        afterwards; the line as the rules wrote it stays beside them."""
        lines = [line for model in self.models() for line in model["log"]]
        noted = [line for line in lines if len(line["parts"]) > 1]
        self.assertGreaterEqual(len(noted), 5)
        self.assertTrue(any("五谷丰登" in line["text"] for line in noted) and any("判定" in line["text"] for line in noted))
        events = [event for event in self.table.events(HUMAN) if event["kind"] == "log"]
        for line, event in zip(lines, events):
            self.assertEqual(set(line), LINE_KEYS)
            self.assertEqual(line["parts"], presenter.log_parts(line["text"], event["cards"], self.theme))
            for part in line["parts"]:
                if isinstance(part, str):
                    self.assertIsNone(presenter.NOTED.search(part), line["text"])
                else:
                    self.assertEqual(set(part), {"suit", "rank"}, line["text"])
                    self.assertIn(part["suit"], presenter.SUIT_SIGNS)

    def test_a_line_is_cut_where_the_rules_wrote_a_card_s_suit_and_rank(self):
        """The three ways the rules write them: in brackets after the card (with the rank, or without it), and as a
        label made of the card's name and the two.  The brackets stay; a line with no such note is one piece."""
        self.assertEqual(presenter.log_parts("甘宁进行乐不思蜀判定，翻开【杀】（clubs:4）。"),
                         ["甘宁进行乐不思蜀判定，翻开【杀】（", {"suit": "clubs", "rank": "4"}, "）。"])
        self.assertEqual(presenter.log_parts("五谷丰登展示：杀 spades:3、丈八蛇矛 spades:K。"),
                         ["五谷丰登展示：杀 ", {"suit": "spades", "rank": "3"}, "、丈八蛇矛 ", {"suit": "spades", "rank": "K"}, "。"])
        self.assertEqual(presenter.log_parts("周瑜反间展示【闪】（diamonds）。"), ["周瑜反间展示【闪】（", {"suit": "diamonds", "rank": ""}, "）。"])
        self.assertEqual(presenter.log_parts("张飞使用【杀】"), ["张飞使用【杀】"])
        self.assertEqual(presenter.log_parts(""), [""])

    def test_a_line_names_the_cards_it_speaks_of_and_the_model_writes_their_suit_and_rank(self):
        """A card used, played, shown or equipped is named in brackets in a line of the log, and the line carries that card
        (``cards`` of the event); the model writes the suit and rank of it after the name -- the user asked for the cards
        of the log to show them (2026-12-11).  A card taken from a hidden hand is never named in a line told to
        everyone: no line carries more cards than it names, and every card it carries is written."""
        theme = self.theme
        lines = presenter.game_view(self.table, theme, after=0)["log"]
        events = [event for event in self.table.events(HUMAN) if event["kind"] == "log"]
        self.assertEqual(len(lines), len(events))
        self.assertTrue(all(set(event) >= {"seq", "kind", "turn", "text", "private", "cards"} for event in events))
        used = [(line, event) for line, event in zip(lines, events) if "使用【" in line["text"]]
        self.assertGreaterEqual(len(used), 10)
        for line, event in zip(lines, events):
            self.assertEqual(line["text"], event["text"])
            self.assertLessEqual(len(event["cards"]), event["text"].count("【"), event["text"])
            written = [(part["suit"], part["rank"]) for part in line["parts"] if isinstance(part, dict)]
            for card_id in event["cards"]:
                card = card_view(card_id, theme)
                self.assertIn((card["suit"], str(card["rank"])), written, (event["text"], line["parts"]))
        for line, event in used:
            self.assertEqual(len(event["cards"]), 1, event["text"])
            head, rest = re.search(r"使用【(.+?)】", line["text"]).span()
            card = card_view(event["cards"][0], theme)
            self.assertEqual(line["parts"], [line["text"][:head] + line["text"][head:rest], "（",
                                            {"suit": card["suit"], "rank": card["rank"]}, "）", line["text"][rest:]])
        # the card of a line told only to me is written too; one taken from a hidden hand is not named to everyone
        for line, event in zip(lines, events):
            if "随机取得" in event["text"] or "取得" in event["text"]:
                self.assertEqual(event["cards"], (), event["text"])

    def test_an_option_s_label_comes_to_a_page_in_signs(self):
        """The label of an answer, as a page writes it where it cannot draw a sign in colour: a suit is its sign and never
        its word.  The model carries it beside the label the rules wrote."""
        suits = re.compile(r"spades|hearts|clubs|diamonds")
        self.assertEqual(presenter.in_signs("打出【闪】（hearts:K）"), "打出【闪】（♥K）")
        self.assertEqual(presenter.in_signs("下一张牌堆顶：杀 clubs:3"), "下一张牌堆顶：杀 ♣3")
        self.assertEqual(presenter.in_signs("将剩余牌按原顺序置于牌堆底"), "将剩余牌按原顺序置于牌堆底")
        seen = 0
        for model, _, _ in self.stops:
            for option in (model["request"] or {}).get("options", ()):
                self.assertEqual(set(option), {"id", "label", "category", "card", "words"}
                                 | {key for key in ("seat", "slot", "tip") if key in option}, option)
                self.assertEqual(option["words"], presenter.in_signs(option["label"]))
                self.assertIsNone(suits.search(option["words"]), option)
                seen += bool(suits.search(option["label"]))
        self.assertGreater(seen, 10)                    # 16 in this game

    def test_a_line_is_cut_after_each_card_it_names(self):
        """``cards`` are the cards the line names in brackets, in that order: the suit and rank of each comes after its
        name in brackets of the line's own, except where the rules wrote them right after it."""
        theme = self.theme
        kill, trick = "card:clubs_3_standard_2", "card:clubs_6_standard_1"
        club3 = {"suit": "clubs", "rank": "3"}
        self.assertEqual(card_view(kill, theme)["name"], "杀")
        self.assertEqual(presenter.log_parts("张飞使用【杀】。", (kill,), theme),
                         ["张飞使用【杀】", "（", club3, "）", "。"])
        self.assertEqual(presenter.log_parts("张飞使用【杀】。"), ["张飞使用【杀】。"])               # no cards given: the line as it is
        self.assertEqual(presenter.log_parts("张飞使用【杀】。", (kill,)), ["张飞使用【杀】。"])      # no theme to read the card
        self.assertEqual(presenter.log_parts("张飞使用【杀】。", ("card:nowhere",), theme), ["张飞使用【杀】。"])
        self.assertEqual(presenter.log_parts("仁王盾使黑色【杀】对甘宁无效。", (kill,), theme),
                         ["仁王盾使黑色【杀】", "（", club3, "）", "对甘宁无效。"])
        # a name that the rules wrote a note after keeps that one alone
        self.assertEqual(presenter.log_parts("甘宁进行乐不思蜀判定，翻开【杀】（clubs:4）。", (kill,), theme),
                         ["甘宁进行乐不思蜀判定，翻开【杀】（", {"suit": "clubs", "rank": "4"}, "）。"])
        # the label the rules wrote with a name and its two
        self.assertEqual(presenter.log_parts("五谷丰登展示：杀 spades:3、丈八蛇矛 spades:K。", (kill,), theme),
                         ["五谷丰登展示：杀 ", {"suit": "spades", "rank": "3"}, "、丈八蛇矛 ", {"suit": "spades", "rank": "K"}, "。"])

    def test_the_phases_of_a_turn_are_in_the_engine_s_order_and_named_by_the_theme(self):
        """``phases`` (2026-12-11): the phases of a turn in the order the engine goes through them, each named as the theme
        names it -- for the indicator of a page (准备 → 判定 → 摸牌 → 出牌 → 弃牌 → 结束).  The same list in every model, and
        ``phase`` of a model is one of them, ``phase_name`` its name."""
        phases = [("preparation", "准备阶段"), ("judgment", "判定阶段"), ("draw", "摸牌阶段"), ("play", "出牌阶段"),
                  ("discard", "弃牌阶段"), ("end", "结束阶段")]
        models = self.models()
        self.assertEqual([phase["id"] for phase in models[0]["phases"]], [phase.value for phase in GamePhase])
        self.assertEqual([(phase["id"], phase["name"]) for phase in models[0]["phases"]], phases)
        self.assertEqual(dict(phases), self.theme.data["phases"])
        for model in models:
            self.assertEqual([(phase["id"], phase["name"]) for phase in model["phases"]], phases)
            self.assertIn(model["phase"], [phase_id for phase_id, _ in phases])
            self.assertEqual(model["phase_name"], dict(phases)[model["phase"]])
        self.assertEqual(sorted({(model["phase"], model["phase_name"]) for model in models}),
                         [("discard", "弃牌阶段"), ("draw", "摸牌阶段"), ("end", "结束阶段"), ("judgment", "判定阶段"),
                          ("play", "出牌阶段")])        # a stop sits in the draw phase since its cue (2026-12-18)

    def test_a_line_of_the_log_is_of_a_kind_by_its_words(self):
        """``log_kind`` (2026-12-11): the kind of a line and the level a page shows it at -- 0 the battle, 1 everything --,
        told by its words: the first kind of the theme's table that fits.  Without a theme, and with a theme that carries
        no table, the words are the presenter's own (``DEFAULT_LOG_KINDS``); a theme in other words carries its own."""
        theme = self.theme
        said = [
            ("周瑜使用【杀】。", "use", 0),
            ("周瑜使用【赤兔】。", "use", 0),                       # a card of the equipment is used before it is put on
            ("甘宁为南蛮入侵打出【杀】", "response", 0),
            ("关羽打出或视为打出【闪】。", "response", 0),
            ("孙权受到周瑜造成的1点杀伤害，体力降至3。", "damage", 0),
            ("张辽阵亡，身份公开。", "damage", 0),
            ("闪电判定：黑桃9，张角受到3点伤害。", "damage", 0),   # a damage that came of a judgement is a damage
            ("孙权回复1点体力，当前3/4。", "heal", 0),
            ("周瑜装备【赤兔】。", "equip", 0),
            ("周瑜发动英姿。", "skill", 0),
            ("孙权发动制衡，弃置1张牌并摸牌。", "skill", 0),        # a skill that discards and draws is a skill
            ("对局结束：主公与忠臣胜利。", "result", 0),
            ("张飞进行乐不思蜀判定，翻开【方天画戟】（diamonds:Q）。", "judgement", 1),
            ("甘宁摸了2张牌。", "draw", 1),
            ("夏侯惇弃置1张牌。", "discard", 1),
            ("顺手牵羊取得周瑜的一张隐藏手牌。", "gain", 1),
            ("【杀】已锁定孙权为实际目标。", "target", 1),
            ("无懈响应链结束，当前目标的锦囊效果生效。", "chain", 1),
            ("周瑜的回合开始。", "turn", 1),
            ("正式对局已建立，使用108张标准牌组。", "other", 1),     # 使用 on its own is not a card used (使用【)
            ("仁王盾使黑色【杀】对张飞无效。", "other", 1),
            ("", "other", 1),
        ]
        for text, kind, level in said:
            with self.subTest(line=text):
                self.assertEqual(presenter.log_kind(text, theme), (kind, level))
                self.assertEqual(presenter.log_kind(text), (kind, level))
                self.assertEqual(presenter.log_kind(text, Theme(copy.deepcopy(theme.data))), (kind, level))
        other = Theme(dict(copy.deepcopy(theme.data), log_kinds={"use": ["plays"], "hurt": ["loses"]}))
        self.assertEqual([presenter.log_kind(text, other) for text in ("X plays Y", "X loses 1", "周瑜使用【杀】。")],
                         [("use", 0), ("hurt", 1), ("other", 1)])     # a kind of its own is of the level of all unless it is of the battle
        for table in ({}, None):
            self.assertEqual(presenter.log_kind("周瑜使用【杀】。", Theme(dict(copy.deepcopy(theme.data), log_kinds=table))), ("use", 0))

    def test_a_line_of_the_log_comes_to_a_page_with_its_kind_its_level_and_whose_turn_it_opens(self):
        """``_log_line``: one line as a page gets it.  ``owner`` is the seat whose turn the line opens -- the words before
        the first word of the kind ``turn`` --, and None on every other line."""
        theme = self.theme
        event = {"seq": 5, "turn": 2, "text": "周瑜使用【杀】", "private": False, "cards": ["card:hearts_10_standard_1"], "kind": "log"}
        self.assertEqual(presenter._log_line(event, theme),
                         {"seq": 5, "turn": 2, "text": "周瑜使用【杀】", "private": False,
                          "parts": ["周瑜使用【杀】", "（", {"suit": "hearts", "rank": "10"}, "）", ""],
                          "kind": "use", "level": 0, "owner": None})
        opening = presenter._log_line(dict(event, seq=1, turn=1, text="周瑜的回合开始。", cards=()), theme)
        self.assertEqual((opening["kind"], opening["level"], opening["owner"], opening["parts"]), ("turn", 1, "周瑜", ["周瑜的回合开始。"]))
        self.assertIsNone(presenter._log_line(dict(event, text="周瑜的回合结束。", cards=()), theme)["owner"])
        self.assertIsNone(presenter._log_line(dict(event, text="周瑜使用【杀】", cards=None), theme)["owner"])
        self.assertTrue(presenter._log_line(dict(event, text="甘宁摸了2张牌。", private=True), theme)["private"])

    def test_every_line_of_the_log_says_of_what_kind_it_is_and_at_what_level_a_page_shows_it(self):
        """Over the whole game: the kind and the level of every line are ``log_kind``'s, and level 0 -- the battle -- is
        exactly the kinds of ``BATTLE_KINDS``: cards played and answered, damage, healing, equipment, skills and the end of the
        game.  Everything else is of the level of all: whose turn it is, what was drawn, discarded or taken, judgements, what
        was locked on a target, the end of a chain of 无懈可击, and what fits no kind."""
        lines = presenter.game_view(self.table, self.theme, after=0)["log"]
        for line in lines:
            self.assertEqual((line["kind"], line["level"]), presenter.log_kind(line["text"], self.theme))
            self.assertEqual(line["level"] == 0, line["kind"] in presenter.BATTLE_KINDS)
        # what this game says, by kind and level, and how much of it is the battle
        self.assertEqual(sorted(collections.Counter((line["kind"], line["level"]) for line in lines).items()),
                         [(("chain", 1), 29), (("damage", 0), 29), (("discard", 1), 13), (("draw", 1), 13), (("equip", 0), 8),
                          (("gain", 1), 1), (("heal", 0), 6), (("judgement", 1), 4), (("other", 1), 4), (("response", 0), 16),
                          (("result", 0), 1), (("skill", 0), 20), (("target", 1), 27), (("turn", 1), 55), (("use", 0), 61)])   # the 军争 deck: the game says less now (2026-12-23)
        self.assertEqual(sum(line["level"] == 0 for line in lines), 141)
        self.assertEqual(sorted({line["kind"] for line in lines if line["level"] == 0}),
                         ["damage", "equip", "heal", "response", "result", "skill", "use"])
        self.assertEqual([(line["kind"], line["level"], line["text"]) for line in lines[:6]],
                         [("other", 1, "正式对局已建立，使用160张牌组。"), ("turn", 1, "周瑜的回合开始。"), ("skill", 0, "周瑜发动英姿。"),
                          ("use", 0, "周瑜使用【雷杀】。"), ("target", 1, "【杀】已锁定孙权为实际目标。"),
                          ("response", 0, "孙权打出或视为打出【闪】。")])   # the 军争 deck: the first 杀 is a 雷杀, and 孙权 answers
        # whose turn a line opens: once a turn, and never a line that closes one
        openings = [line for line in lines if line["owner"] is not None]
        self.assertEqual(len(openings), 28)   # the 军争 deck: 28 turns (2026-12-23)
        self.assertEqual(len([line for line in lines if line["text"].endswith("的回合结束。")]), 27)
        self.assertTrue(all(line["kind"] == "turn" and line["owner"] + "的回合开始。" == line["text"] for line in openings))
        self.assertTrue(all("的回合开始。" not in line["text"] for line in lines if line["owner"] is None))

    def test_my_hand_is_whole_and_the_others_are_counts(self):
        for model, _, view in self.stops:
            mine = me(model)
            self.assertEqual((model["me"], mine["id"]), (HUMAN, HUMAN))
            self.assertEqual({card["id"] for card in model["hand"]}, own_cards(view))
            self.assertEqual(len(model["hand"]), mine["hand"])
            for seat in model["seats"]:
                self.assertEqual(set(seat), SEAT_KEYS)
                self.assertEqual(seat["hand"], next(p["hand"] for p in view["seats"] if p["id"] == seat["id"]))
                self.assertEqual(seat["marks"], [])
                # the same equipment: the model shows it in the order of the slots, the table as it was put on
                self.assertEqual({card["id"] for card in seat["equips"]},
                                 set(next(p["equips"] for p in view["seats"] if p["id"] == seat["id"])))
                self.assertEqual([card["id"] for card in seat["judge"]],
                                 next(p["judge"] for p in view["seats"] if p["id"] == seat["id"]))

    def test_the_hand_is_sorted_by_suit_and_rank(self):
        for model in self.models():
            order = [(presenter.SUIT_ORDER[card["suit"]], card["point"], card["kind"], card["id"]) for card in model["hand"]]
            self.assertEqual(order, sorted(order))

    def test_the_equipment_is_in_the_order_of_the_slots(self):
        for model in self.models():
            for seat in model["seats"]:
                slots = [presenter.EQUIP_SLOTS.index(card["subtype"]) for card in seat["equips"]]
                self.assertEqual(slots, sorted(slots))
                self.assertEqual(len(set(slots)), len(slots))

    def test_the_slots_of_a_seat_are_its_equipment_in_the_order_of_the_slots(self):
        seen = 0
        for model in self.models():
            for seat in model["seats"]:
                self.assertEqual([slot["id"] for slot in seat["slots"]], list(presenter.EQUIP_SLOTS))
                self.assertEqual([slot["name"] for slot in seat["slots"]], ["武器", "防具", "+1 马", "-1 马"])
                self.assertEqual([slot["card"]["id"] for slot in seat["slots"] if slot["card"]],
                                 [card["id"] for card in seat["equips"]])
                seen += len(seat["equips"])
        self.assertGreater(seen, 0)

    def test_the_seats_are_in_seat_order_and_counted_from_me(self):
        for model in self.models():
            self.assertEqual([seat["index"] for seat in model["seats"]], list(range(5)))
            self.assertEqual(sorted(seat["order"] for seat in model["seats"]), list(range(5)))
            self.assertEqual([seat["order"] for seat in model["seats"] if seat["me"]], [0])
            self.assertEqual([seat["id"] for seat in model["seats"] if seat["me"]], [seat["id"] for seat in model["seats"] if seat["id"] == model["me"]])
            alive = {seat["id"] for seat in model["seats"] if seat["alive"]}
            current = [seat["id"] for seat in model["seats"] if seat["current"]]
            self.assertEqual(current, [model["current"]] if model["current"] in alive else [])

    def test_the_play_phase_counts_what_each_card_of_the_hand_can_do(self):
        plays = 0
        for model, request, _ in self.stops:
            if request is None or request.kind != PLAY:
                for card in model["hand"]:
                    self.assertEqual((card["usable"], card["n_actions"]), (False, 0))
                continue
            plays += 1
            counted = {}
            for action in request.actions:
                for card_id in ([action["card"]] if action["card"] else []) + list(action["cost"]):
                    counted[card_id] = counted.get(card_id, 0) + 1
            self.assertEqual({card["id"]: card["n_actions"] for card in model["hand"] if card["n_actions"]}, counted)
            for card in model["hand"]:
                self.assertEqual(card["usable"], card["n_actions"] > 0)
                self.assertIsNone(card["option"])
            self.assertEqual([action["id"] for action in model["request"]["actions"]],
                             [action["id"] for action in request.actions])
            for action, raw in zip(model["request"]["actions"], request.actions):
                self.assertEqual((action["label"], action["skill"], action["targets"], action["choice"]),
                                 (raw["label"], raw["skill"], raw["targets"], raw["choice"]))
                self.assertEqual([card["id"] for card in action["cost"]], raw["cost"])
                self.assertEqual((action["card"] or {}).get("id"), raw["card"])
                self.assertEqual(len(action["target_names"]), len(raw["targets"]))
        self.assertEqual(plays, 32)   # the 军争 deck: probed again (2026-12-23)

    def test_a_prompt_points_at_the_cards_that_answer_it(self):
        asked_for_a_flash = 0
        prompts = 0
        for model, request, _ in self.stops:
            if request is None or request.kind != PROMPT:
                continue
            prompts += 1
            pointing = {card["id"]: card["option"] for card in model["hand"] if card["option"]}
            offered = {option["card"]: option["id"] for option in request.options if option["card"]}
            self.assertEqual(pointing, {card_id: option for card_id, option in offered.items()
                                        if card_id in {card["id"] for card in model["hand"]}})
            for card in model["hand"]:
                self.assertEqual(card["option"] is None, card["id"] not in offered)
                self.assertEqual((card["usable"], card["n_actions"]), (False, 0))
            self.assertEqual([(option["id"], option["label"], option["category"], (option["card"] or {}).get("id"))
                              for option in model["request"]["options"]],
                             [(option["id"], option["label"], option["category"], option["card"]) for option in request.options])
            asked_for_a_flash += request.prompt == "flash" and bool(pointing)
        self.assertEqual((prompts, asked_for_a_flash), (17, 7))   # the 军争 deck: probed again (2026-12-23)

    def test_the_stage_holds_the_last_action_that_was_shown(self):
        pauses = shown = 0
        events = self.table.events(HUMAN)
        last = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False, "name": None, "line": ""}
        for model, request, _ in self.stops:
            if request is None:
                break
            if request.kind != PRESENT:
                self.assertFalse(presenter.is_pause(model))
            else:
                pauses += 1
                self.assertTrue(presenter.is_pause(model))
                self.assertEqual(model["request"]["ms"], request.ms)
                cue = request.present
                if cue is not None:                      # a pause that shows nothing in particular leaves the stage as it is
                    shown += 1
                    stage = model["stage"]
                    self.assertEqual(set(stage), STAGE_KEYS if stage["damage"] else STAGE_KEYS - {"lines"})
                    # the cue's words as a page writes a suit: its sign (``in_signs``) -- a cue at times says a line of the log
                    self.assertEqual((stage["kind"], stage["text"], stage["actor"], stage["name"]),
                                     (cue["event"], presenter.in_signs(cue["label"] or ""), cue["actor"], cue["name"]))
                    # what the stage carries is the presenter's pair (2026-12-19, at most two: the card the exchange
                    # began with, and the one that answered it or took effect by it, covering the one before; the draw
                    # shows none of its own and keeps what stood): the model has to say what the rule on the events says
                    expected = presenter.stage_cards(events, dict(cue, seq=model["seq"]))
                    self.assertEqual([card["id"] for card in stage["cards"]], expected)
                    self.assertEqual(stage["targets"], cue["targets"])
                    self.assertEqual(stage["damage"], cue["event"] == "damage")
                    # what the rules said before the cue, since the cue before it (``said_before``), a suit as its sign
                    self.assertEqual(stage["line"], presenter.in_signs(said_before(events, model["seq"])))
                    last = stage
            self.assertEqual(model["stage"], last)
        self.assertEqual((pauses, shown), (252, 211))   # the 军争 deck

    def test_the_stage_says_what_the_rules_said_before_the_action(self):
        """``stage["line"]`` (2026-12-11): what the rules said last before the action shown, since the action before it -- the
        rules write a damage as a sentence and the cue of it says only how much was lost (``-1``), and a page writes the
        sentence on the card of the seat that lost.  Nothing is taken from before the cue before: where two cues follow one
        another with nothing said between, the line is empty, though the cue's own word is a sentence that was said of the
        one before; where the rules said a line and the cue says it again, the line is the cue's word.  A suit in it is its
        sign, as everywhere else (the game of 预知 below shows one).  The stops are told by ``seq``; what they show was
        printed by a probe."""
        at = {model["seq"]: model for model, request, _ in self.stops
              if request is not None and request.kind == PRESENT and request.present is not None}

        def shown_at(seq: int) -> tuple:
            stage = at[seq]["stage"]
            return stage["kind"], stage["text"], stage["line"]

        self.assertEqual(len(at), 211)   # the 军争 deck
        # 周瑜's 南蛮入侵 on 孙权: the cue of the damage says ``-1``; the sentence of it is its line
        self.assertEqual(shown_at(30), ("damage", "−1", "孙权受到周瑜造成的1点南蛮入侵伤害，体力降至3。"))   # the 军争 deck: the seqs probed again (2026-12-23)
        # the pause after the damage says that sentence again: nothing was said since the cue of the damage
        self.assertEqual(shown_at(31), ("result", "孙权受到周瑜造成的1点南蛮入侵伤害，体力降至3。", ""))
        # a card put on is one stop (2026-12-13, the user's seventh list): the cue of the slot says the whole of it --
        # its own word, and the sentence of its use as the line (there is no stop of the using itself for an equipment)
        self.assertEqual(shown_at(33), ("equip", "周瑜装备【青釭剑】", "周瑜使用【青釭剑】。"))
        # ... and the pause after it says what the rules said of it: the line and the cue's word are one
        self.assertEqual(shown_at(35), ("result", "周瑜装备【青釭剑】。", "周瑜装备【青釭剑】。"))
        # every cue of a damage in the game carries the sentence of it -- its own, and of the kind ``damage``
        damages = [model["stage"] for model in at.values() if model["stage"]["kind"] == "damage"]
        self.assertEqual((len(damages), sum(bool(stage["line"]) for stage in damages), len({stage["line"] for stage in damages})),
                         (21, 21, 21))   # the 军争 deck
        self.assertEqual({presenter.log_kind(stage["line"])[0] for stage in damages}, {"damage"})
        # a suit in a line is its sign, never its word
        self.assertEqual([model["stage"]["line"] for model in self.models() if presenter.NOTED.search(model["stage"]["line"])], [])

    def test_the_words_of_the_model(self):
        for model in self.models():
            self.assertEqual((model["mode_name"], model["difficulty_name"], model["identities"]),
                             ("尔虞我诈（五人身份）", "中等", True))
            self.assertIn(model["phase_name"], ("准备阶段", "判定阶段", "摸牌阶段", "出牌阶段", "弃牌阶段", "结束阶段"))
            self.assertIsInstance(model["table"]["deck"], int)
            self.assertEqual(model["table"]["discard_count"] >= 1, model["table"]["discard_top"] is not None)
            self.assertEqual(me(model)["role_name"], "反贼")
            self.assertEqual({seat["role_name"] for seat in model["seats"] if seat["role"] == "lord"}, {"主公"})
            for seat in model["seats"]:
                self.assertEqual(seat["role_name"] is None, seat["role"] is None)

    def test_what_waits_for_the_person_and_what_does_not(self):
        seen = set()
        for model, request, _ in self.stops:
            self.assertFalse(presenter.spectating(model))
            if request is None:
                self.assertTrue(presenter.is_over(model))
                self.assertFalse(presenter.waits_for_person(model))
                self.assertFalse(presenter.is_pause(model))
                continue
            seen.add(request.kind)
            self.assertFalse(presenter.is_over(model))
            self.assertEqual(presenter.waits_for_person(model), request.kind in (PLAY, PROMPT))
            self.assertEqual(presenter.is_pause(model), request.kind == PRESENT)
        self.assertEqual(seen, {PLAY, PROMPT, PRESENT})

    def test_the_end_is_said_in_words(self):
        last = self.models()[-1]
        self.assertIsNone(last["request"])
        self.assertEqual(last["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal",
                                          "turns": 28, "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})   # the 军争 deck
        self.assertFalse(me(last)["alive"])

    def test_spectating_is_told_apart(self):
        spectate = sample_views.build(self.theme)["spectate"]
        self.assertTrue(presenter.spectating(spectate))
        self.assertFalse(presenter.waits_for_person(spectate))
        self.assertFalse(presenter.is_pause(spectate))
        self.assertFalse(presenter.is_over(spectate))


BY_HAND = presenter.RoleMarks(presenter.MANUAL, {"AI2": "rebel", "AI1": "turncoat", "P1": "turncoat", "AI9": "rebel",
                                                  "AI3": "bogus", "AI4": "lord"})
"""Marks set by hand on ``PAGE_FIVE``: one that is shown (AI2, a hidden seat, marked a rebel) and five that are not -- on the
lord, on the player's own seat, on a seat that is not at the table, and with two words that are no role a seat is marked with."""
NEITHER = presenter.RoleMarks("neither", {"AI2": "rebel"})
"""A way that is neither word, with a mark set: read as the automatic way, and the mark is nobody's."""
MARK_ROLES = [{"role": "loyalist", "name": "忠臣", "colour": "#5b9bd8"}, {"role": "rebel", "name": "反贼", "colour": "#dd6b66"},
              {"role": "turncoat", "name": "内奸", "colour": "#ad91e9"}]
"""The roles a seat is marked with, as the model carries them: the roles the five-player game hides, each as the form words it."""
MARK_SETTINGS = {"title": "标记身份", "none": "???"}   # and the notes of the ways are 47 and 53 letters long
"""What the model says of the setting the way is chosen by (the user's word of 2026-12-29: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换): what
it is called, the word of the option that clears a mark, and how long the note of each way is -- what ``probe_desk_marks2.py`` and
``probe_web_marks2.py`` of the round's folder printed."""


def marks_of(model: dict) -> dict:
    """Of a model with marks: the seats that can be marked, each with ``(the id of the role of its mark, how sure)`` -- None
    where there is no mark (and nothing of how sure, by hand)."""
    return {seat["id"]: (seat["mark"]["role"], seat["mark"].get("sure")) if seat["mark"] else None
            for seat in model["seats"] if seat["markable"]}


def beliefs_of(model: dict) -> dict:
    """Of a model with marks: what is believed of each seat, ``[(the name of the role, how sure), ...]``, the likeliest first."""
    return {seat["id"]: [(held["name"], held["sure"]) for held in seat["beliefs"]] for seat in model["seats"]}


class MarkTests(unittest.TestCase):
    """The marks of identity (2026-12-29, the user's word: 新增机制：标记身份（可选自动 或 手动）。如果选自动，那么就按照默认的身份
    判别方式，来自动标记（会随着行为刷新）；如果选手动，则身份标签变为可点击下拉框，玩家可以对任意非明置身份的角色，选择一种身份来标记):
    what the model says of them at every stop of ``PAGE_FIVE``, by the automatic way and by hand, and what it says of the setting
    the way is chosen by among the settings of a game (the user's second word of that day).  The values are what
    ``probe_expect_manual.py``, ``probe_expect_changes.py``, ``probe_expect_why.py`` and ``probe_expect_more.py`` of the round's
    folder printed."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.table = page_five_table()
        cls.stops = list(marks_walk(cls.table, cls.theme, presenter.RoleMarks(), BY_HAND, NEITHER))
        cls.auto = [marked[0] for _, marked, _ in cls.stops]

    def test_the_model_offers_the_two_ways_and_a_model_given_no_marks_is_what_it_was(self):
        """The way is chosen among the settings of a game (the user's word of 2026-12-29: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在
        主界面切换): the set-up has no key of it, and the model of an identity game says what the setting is called, the two ways
        with their notes and the word that clears a mark."""
        theme = self.theme
        self.assertEqual(presenter.MARKS, ("auto", "manual"))
        self.assertNotIn("marks", setup_form(theme))
        self.assertEqual((presenter.TITLE, presenter.NONE), tuple(MARK_SETTINGS[key] for key in ("title", "none")))
        ways = [{"id": way, "name": theme.word("role_marks", way), "note": theme.data["role_marks"][way]["note"]} for way in presenter.MARKS]
        self.assertEqual([(way["id"], way["name"], len(way["note"])) for way in ways],
                         [("auto", "自动", 47), ("manual", "手动", 53)])
        self.assertEqual(theme.word("role_marks", "title"), MARK_SETTINGS["title"])
        self.assertEqual((presenter.RoleMarks().mode, dict(presenter.RoleMarks().roles)), ("auto", {}))
        self.assertEqual((presenter.RoleMarks(presenter.MANUAL).mode, presenter.RoleMarks(presenter.MANUAL, {"AI2": "rebel"}).roles),
                         ("manual", {"AI2": "rebel"}))
        self.assertEqual(len(self.stops), 212)
        for plain, marked, _ in self.stops:
            self.assertNotIn("marks", plain)
            self.assertEqual({key for seat in plain["seats"] for key in seat}, SEAT_KEYS)
            # a way that is neither word is read as the automatic one, and marks set by it are nobody's
            self.assertEqual(marked[2], marked[0])
            # with marks: the model says the way, the roles and the setting, and of every seat the same keys -- and nothing else differs
            for model, beliefs in zip(marked[:2], (True, False)):
                self.assertEqual(set(model), MODEL_KEYS | {"marks"})
                self.assertEqual(model["marks"], {**{key: MARK_SETTINGS[key] for key in ("title", "none")}, "mode": model["marks"]["mode"],
                                                  "roles": MARK_ROLES, "ways": ways})
                self.assertEqual(json.loads(presenter.dump(model)), model)
                self.assertEqual({key for seat in model["seats"] for key in seat}, SEAT_KEYS | MARKED_SEAT_KEYS - (set() if beliefs else {"beliefs"}))
                bare = dict(model, seats=[{key: value for key, value in seat.items() if key not in MARKED_SEAT_KEYS} for seat in model["seats"]])
                self.assertEqual(dict(bare, marks=None), dict(plain, marks=None))

    def test_at_the_opening_no_seat_is_marked_and_every_hidden_seat_is_believed_alike(self):
        """Nothing marks a seat while nothing was done: the likeliest role of a hidden seat is its bare share of the roles that
        are left -- a third each, to a rebel who knows of one rebel, himself --, and that is no reading of any seat (all three would
        be marked the same).  The lord's identity lies open and the player knows his own: neither can be marked."""
        plain, (auto, hand, neither), request = self.stops[0]
        self.assertEqual((plain["turn"], request.kind, plain["identities"]), (1, PRESENT, True))
        self.assertEqual((auto["marks"]["mode"], auto["marks"]["roles"], hand["marks"]["mode"], hand["marks"]["roles"]),
                         ("auto", MARK_ROLES, "manual", MARK_ROLES))
        self.assertEqual((marks_of(auto), marks_of(hand)), ({"AI4": None, "AI3": None, "AI2": None}, {"AI4": None, "AI3": None, "AI2": ("rebel", None)}))
        alike = [("忠臣", 0.333), ("反贼", 0.333), ("内奸", 0.333)]
        self.assertEqual(beliefs_of(auto), {"P1": [], "AI4": alike, "AI3": alike, "AI1": [], "AI2": alike})
        self.assertEqual([(seat_named(auto, name)["role"], seat_named(auto, name)["markable"]) for name in ("P1", "AI1")], [("rebel", False), ("lord", False)])
        self.assertEqual(seat_named(auto, "AI2")["beliefs"][0], dict(MARK_ROLES[0], sure=0.333))
        self.assertEqual((presenter.SHOWN_BY, presenter.SHOWN_SURE), (0.1, 0.9))

    def test_the_automatic_mark_names_the_likeliest_role_once_the_table_said_something_and_follows_what_the_seats_do(self):
        """会随着行为刷新: every stop at which a mark moved, and what had been done in public before it.  The truth of the table is
        周瑜 (AI2) the lord's loyalist, 大乔 (AI3) a rebel and 张飞 (AI4) the turncoat: the marks follow what is believed, and a seat
        that struck a rebel is believed the lord's man be he the turncoat."""
        auto = self.auto
        marks_at = lambda index: marks_of(auto[index])
        self.assertEqual([seat_named(auto[0], name)["hero"]["name"] for name in ("P1", "AI4", "AI3", "AI1", "AI2")], ["甘宁", "张飞", "大乔", "孙权", "周瑜"])
        # the first mark: turn 2 -- 周瑜 struck P1, a rebel as P1 knows, and is read the likelier the lord's loyalist; the 决斗 he
        # played at P1 right after tells the same again, by half
        self.assertEqual([index for index, model in enumerate(auto) if any(mark for mark in marks_of(model).values())][0], 5)
        self.assertEqual((auto[5]["turn"], marks_at(5), beliefs_of(auto[5])["AI2"]), (2, {"AI4": None, "AI3": None, "AI2": ("loyalist", 0.722)},
                                                                                    [("忠臣", 0.722), ("内奸", 0.247), ("反贼", 0.031)]))
        self.assertEqual(marks_at(9), {"AI4": None, "AI3": None, "AI2": ("loyalist", 0.827)})
        # turn 4: 张飞 struck P1 three times
        self.assertEqual((auto[57]["turn"], marks_at(57), marks_at(67)), (4, {"AI4": ("loyalist", 0.722), "AI3": None, "AI2": ("loyalist", 0.827)},
                                                                          {"AI4": ("loyalist", 0.893), "AI3": None, "AI2": ("loyalist", 0.827)}))
        # turn 5: 大乔 struck the lord -- a rebel, more than eight times in ten
        self.assertEqual((auto[72]["turn"], marks_at(72)), (5, {"AI4": ("loyalist", 0.893), "AI3": ("rebel", 0.843), "AI2": ("loyalist", 0.827)}))
        # what a page draws at P1's own stop of that turn (the prompt of his 决斗): the marks and all that is believed
        stop = next(model for model in auto if presenter.waits_for_person(model) and model["request"]["prompt"] == "duel_kill")
        self.assertEqual((stop["turn"], marks_of(stop), beliefs_of(stop)),
                         (5, {"AI4": ("loyalist", 0.893), "AI3": ("rebel", 0.843), "AI2": ("loyalist", 0.827)},
                          {"P1": [], "AI1": [],
                           "AI4": [("忠臣", 0.893), ("内奸", 0.105), ("反贼", 0.002)],
                           "AI3": [("反贼", 0.843), ("内奸", 0.151), ("忠臣", 0.006)],
                           "AI2": [("忠臣", 0.827), ("内奸", 0.166), ("反贼", 0.007)]}))
        self.assertEqual(seat_named(stop, "AI3")["mark"], dict(MARK_ROLES[1], how="auto", sure=0.843))
        self.assertEqual(set(seat_named(stop, "AI3")["beliefs"][0]), {"role", "name", "colour", "sure"})
        # turn 7: 周瑜 took a card off 张飞 -- a seat believed the lord's loyalist -- and is the less a loyalist; likelier than its bare
        # share by ``SHOWN_BY`` all the same (0.546 against 0.333 + 0.10), so the mark stays
        self.assertEqual((auto[100]["turn"], marks_at(100)["AI2"], beliefs_of(auto[100])["AI2"]), (7, ("loyalist", 0.546), [("忠臣", 0.546), ("内奸", 0.421), ("反贼", 0.033)]))
        self.assertGreaterEqual(0.546, 1 / 3 + presenter.SHOWN_BY)
        # turn 12: 周瑜 had let a turn of his own pass (按兵不动), and is marked the turncoat
        self.assertEqual((auto[152]["turn"], marks_at(152)), (12, {"AI4": ("loyalist", 0.965), "AI3": ("rebel", 0.969), "AI2": ("turncoat", 0.851)}))
        # turn 19: 张飞 struck the lord, and the mark that said loyalist nineteen stops long turns
        self.assertEqual((auto[188]["turn"], marks_at(188), auto[208]["turn"], marks_at(208)),
                         (17, {"AI4": ("loyalist", 0.729), "AI2": ("turncoat", 0.952)}, 19, {"AI4": ("turncoat", 0.763), "AI2": ("turncoat", 0.952)}))

    def test_what_was_not_done_is_read_for_a_rebel_at_the_table_too(self):
        """The rebel COMPUTER reads nothing in a seat that let its turn pass -- it goes for the lord whatever a seat that sat still may
        be --, and a rebel AT THE TABLE is shown it (``shown_identities``).  周瑜 let his third turn pass without doing anything to
        another seat: from the stop that ends it (the model already says turn 12) the page marks him the turncoat where the rebel
        computer still believes him the loyalist, and so to the end of the game."""
        table, theme, apart = page_five_table(), self.theme, []
        transition, after = table.start(), 0
        while transition.request is not None:
            plain = game_view(table, theme, after=after)
            marked = game_view(table, theme, after=after, marks=presenter.RoleMarks())
            after = plain["seq"]
            observation = table.observation(HUMAN)
            shown, computer = ai_beliefs.shown_identities(observation), ai_beliefs.infer_public_identities(observation)
            apart.append((plain["turn"], shown != computer, beliefs_of(marked)["AI2"], computer["AI2"]))
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        differing = [index for index, (_, differs, _, _) in enumerate(apart) if differs]
        self.assertEqual((len(apart), differing[0], differing[-1], len(differing)), (211, 152, 210, 59))
        self.assertEqual([(apart[index][0], apart[index][2]) for index in (151, 152)],
                         [(12, [("忠臣", 0.546), ("内奸", 0.421), ("反贼", 0.033)]), (12, [("内奸", 0.851), ("忠臣", 0.127), ("反贼", 0.021)])])
        self.assertEqual({role: round(value, 3) for role, value in apart[152][3].items()}, {"loyalist": 0.546, "rebel": 0.033, "turncoat": 0.421})

    def test_a_seat_whose_identity_the_player_comes_to_know_is_no_longer_marked(self):
        """大乔 fell in turn 15 and showed what she was; 张飞 fell at the end.  The one hidden seat that lives is all but one role
        then (``SHOWN_SURE``)."""
        auto = self.auto
        fallen = next(model for model in auto if seat_named(model, "AI3")["role"] is not None)
        self.assertEqual((fallen["turn"], seat_named(fallen, "AI3")["role"], seat_named(fallen, "AI3")["markable"],
                          seat_named(fallen, "AI3")["mark"], seat_named(fallen, "AI3")["beliefs"]),
                         (15, "rebel", False, None, []))
        self.assertEqual(marks_of(fallen), {"AI4": ("loyalist", 0.886), "AI2": ("turncoat", 0.872)})
        last = auto[-1]
        self.assertEqual([(name, seat_named(last, name)["role"], seat_named(last, name)["markable"]) for name in ("P1", "AI4", "AI3", "AI1", "AI2")],
                         [("P1", "rebel", False), ("AI4", "turncoat", False), ("AI3", "rebel", False), ("AI1", "lord", False), ("AI2", None, True)])
        self.assertEqual((marks_of(last), beliefs_of(last)["AI2"]), ({"AI2": ("loyalist", 1.0)}, [("忠臣", 1.0)]))
        self.assertEqual(seat_named(last, "AI2")["mark"], dict(MARK_ROLES[0], how="auto", sure=1.0))

    def test_by_hand_a_mark_is_the_player_s_own_and_nothing_of_the_inference_is_in_the_model(self):
        """任意非明置身份的角色: a seat whose identity is hidden and is not the player's own.  A mark set on any other seat, or with a
        word that is no role, is not shown; nothing is believed by hand (no ``beliefs``), and the mark has no ``sure``."""
        for _, (_, hand, neither), _ in self.stops:
            self.assertEqual((hand["marks"]["mode"], hand["marks"]["roles"]), ("manual", MARK_ROLES))
            # the seats that can be marked: the others' whose identity is hidden -- 大乔 from the stop she fell, 张飞 at the end
            hidden = [name for name in ("AI4", "AI3", "AI2") if seat_named(hand, name)["role"] is None]
            self.assertEqual([seat["id"] for seat in hand["seats"] if seat["markable"]],
                             [name for name in ("P1", "AI4", "AI3", "AI1", "AI2") if name in hidden])
            self.assertEqual(([seat["id"] for seat in hand["seats"] if seat["mark"]], marks_of(hand)), (["AI2"], {name: (("rebel", None) if name == "AI2" else None) for name in hidden}))
        self.assertEqual(seat_named(self.stops[0][1][1], "AI2")["mark"], dict(MARK_ROLES[1], how="manual"))
        # nothing of it is the game's: the table plays the same whatever is marked, and the record carries none of it
        self.assertEqual([plain["seq"] for plain, _, _ in self.stops], [marked[0]["seq"] for _, marked, _ in self.stops])
        self.assertEqual((sorted(self.table.record), self.table.record["setup"]),
                         (["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version"],
                          {key: PAGE_FIVE[key] for key in ("mode", "difficulty", "hero", "identity", "pool")}))
        view = self.table.view(HUMAN)
        self.assertEqual([presenter.marks_view(self.table, self.theme, HUMAN, view["seats"], way)["mode"] for way in (BY_HAND, presenter.RoleMarks())],
                         ["manual", "auto"])

    def test_the_marks_set_by_hand_are_kept_whatever_the_way_and_shown_by_the_manual_way_alone(self):
        """The way may change while a game is on: a mark set by hand is not dropped where the way goes to 自动 -- nothing of it is shown
        there, the seat wears the automatic mark like any other --, and stands again where the way comes back to 手动."""
        table = page_five_table()
        kept = {"AI2": "rebel"}
        stops = list(marks_walk(table, self.theme, presenter.RoleMarks(presenter.AUTO, kept), presenter.RoleMarks(presenter.MANUAL, kept)))
        self.assertEqual(len(stops), len(self.stops))
        for (_, (auto, hand), _), (_, (ever, by_hand, _neither), _) in zip(stops, self.stops):
            # by the automatic way: what the automatic way ever said, mark or none, beliefs alike; by hand: the mark kept
            self.assertEqual((auto["marks"], marks_of(auto), beliefs_of(auto)), (ever["marks"], marks_of(ever), beliefs_of(ever)))
            self.assertEqual((hand["marks"]["mode"], marks_of(hand), "beliefs" in seat_named(hand, "AI2")),
                             ("manual", marks_of(by_hand), False))
        self.assertEqual(marks_of(stops[0][1][1]), {"AI4": None, "AI3": None, "AI2": ("rebel", None)})
        self.assertEqual(marks_of(stops[0][1][0]), {"AI4": None, "AI3": None, "AI2": None})

    def test_a_game_without_hidden_identities_has_no_marks_at_all(self):
        duel = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", hero_pool="standard", seed=BASE_SEED + 3),
                     presentation=True, pace=lambda kind: 1)
        stops = list(marks_walk(duel, self.theme, presenter.RoleMarks(), presenter.RoleMarks(presenter.MANUAL, {"AI1": "rebel"})))
        self.assertEqual(len(stops), 425)
        for plain, marked, _ in stops:
            self.assertFalse(plain["identities"])
            self.assertEqual(marked, [plain, plain])

    def test_the_beliefs_are_the_computer_s_whole_inference_at_every_difficulty(self):
        """The simple computer believes who struck the lord and no more (``simple_beliefs``); what a page marks is the whole inference
        (``shown_identities``) at every difficulty -- at the simple one too, where 周瑜's blow at P1 is read and the simple computer's
        own would have seen nothing in it."""
        seen = {}
        for difficulty, stops in (("simple", 152), ("medium", 211), ("hard", 291)):
            table = page_five_table(difficulty)
            walked, simple_differs, marked, fifth = 0, 0, 0, None
            for index, (_, (model,), request) in enumerate(marks_walk(table, self.theme, presenter.RoleMarks())):   # read DURING the walk
                walked += 1
                observation = table.observation(HUMAN)
                whole, simple = ai_beliefs.shown_identities(observation), ai_beliefs.simple_beliefs(observation)
                markable = [seat["id"] for seat in model["seats"] if seat["markable"]]
                self.assertEqual({name: beliefs_of(model)[name] for name in markable},
                                 {name: [(presenter.role_view(role, self.theme)["name"], round(value, 3)) for role, value in sorted(dist.items(), key=lambda item: (-item[1], item[0])) if value > 0]
                                  for name, dist in whole.items() if name in markable})
                marked += any(mark for mark in marks_of(model).values())       # the end of the game counted too
                if request is not None:                      # ``probe_expect_simple.py`` counts the stops that wait, alone
                    fifth = beliefs_of(model)["AI2"] if index == 5 else fifth
                    simple_differs += any(whole[name] != simple[name] for name in whole)
            self.assertEqual(walked, stops + 1)
            seen[difficulty] = (fifth, marked, simple_differs)
        # ``seen``: what is believed of 周瑜 at the fifth stop (his blow at P1 in turn 2; nothing had been done yet in the hard game's),
        # the stops with a mark on some seat, and those where the whole inference says more than the simple computer does
        self.assertEqual(seen, {"simple": ([("忠臣", 0.722), ("内奸", 0.247), ("反贼", 0.031)], 148, 147),
                                "medium": ([("忠臣", 0.722), ("内奸", 0.247), ("反贼", 0.031)], 207, 206),
                                "hard": ([("忠臣", 0.333), ("反贼", 0.333), ("内奸", 0.333)], 277, 103)})      # ``probe_expect_simple.py``
class DamageBubbleTests(unittest.TestCase):
    """What a page writes for a moment on the card of a seat that lost vigour says no name of its own (2026-12-13,
    the user's seventh list): the sentence each target's card is told (``stage["lines"]``) is the one the rules said
    (``stage["line"]``) without the seat's own name -- the card is its own."""

    def test_the_bubble_of_a_seat_says_what_happened_to_it_without_its_name(self):
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=BASE_SEED),
                      presentation=True, pace=lambda kind: 1)
        theme, transition, after, model = Theme.load(), table.start(), 0, None
        for _ in range(400):
            model = game_view(table, theme, after=after)
            after = model["seq"]
            if model["stage"]["damage"] and model["stage"]["line"]:
                break
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        stage = model["stage"]
        self.assertEqual(stage["line"], "孙权受到甘宁造成的1点雷属性杀伤害，体力降至3。")   # the 军争 deck: the first blow is a 雷杀 (2026-12-23)
        self.assertEqual(stage["lines"], {"P1": "受到甘宁造成的1点雷属性杀伤害，体力降至3。"})


class DrawDiscardCueTests(unittest.TestCase):
    """The draw and the discard phase are shown to the pages (2026-12-18, the user's word: 摸牌/弃牌阶段加一个动画).
    The cue of the draw carries no cards -- the drawn ones are private, so the pages fly their backs and read the
    growth off the hands -- and says how many were drawn; the cue of the discard carries the discarded cards, which
    lie public in the pile once they are there."""

    def test_the_draw_cue_carries_no_cards_and_says_how_many_were_drawn(self):
        model = self._cue("draw")
        stage = model["stage"]
        self.assertEqual(stage["kind"], "draw")
        self.assertEqual(stage["cards"], [])
        self.assertEqual(stage["text"], "摸了1张牌")           # the duel's first turn draws one
        self.assertEqual(stage["actor"], "AI1")
        self.assertEqual(model["phase"], "draw")
        self.assertEqual(model["phase_name"], "摸牌阶段")

    def test_the_discard_cue_carries_the_discarded_cards(self):
        model = self._cue("discard")
        stage = model["stage"]
        self.assertEqual(stage["kind"], "discard")
        self.assertEqual(stage["text"], "弃置3张牌")   # the 军争 deck: three to discard, the cue carries the last two (2026-12-23)
        self.assertEqual([card["id"] for card in stage["cards"]],
                         ["card:diamonds_4_contention_1", "card:spades_2_EX_1"])
        self.assertEqual(stage["actor"], model["me"])
        self.assertEqual(model["phase"], "discard")
        self.assertEqual(model["phase_name"], "弃牌阶段")

    @staticmethod
    def _cue(kind: str) -> dict:
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=1723),   # the 军争 deck: probed again
                      presentation=True, pace=lambda kind: 1)
        theme, transition, after = Theme.load(), table.start(), 0
        for _ in range(600):
            model = game_view(table, theme, after=after)
            after = model["seq"]
            if model["stage"]["kind"] == kind:
                return model
            request = transition.request
            if request is None:
                break
            transition = table.step(request.id, table.computer_answer(request))
        raise AssertionError(f"the game has no {kind} cue")


class HarvestCueTests(unittest.TestCase):
    """五谷丰登 shows its cards before anybody is asked (2026-12-19, the user's word: the window stood before no eyes
    when the question of 无懈可击 came).  The reveal is a ``harvest`` cue of its own, and the stage keeps the pair --
    the trick and a card it revealed -- through the windows and the picks that follow, the whole pool standing in the
    tray (2026-12-11); the stage itself carries at most two of everything (the user's word of the same day).  A
    无懈可击 played takes the stage with its own ``negate`` cue: the interruption."""

    FIVE = dict(mode="five_player_identity", difficulty="medium", seed=20261203, identity="rebel")   # the 军争 deck: probed again (2026-12-23)
    DUEL = dict(mode="duel", difficulty="medium", seed=20261200)
    REVEALED = ["card:clubs_Q_contention_1", "card:hearts_2_standard_2", "card:hearts_8_standard_2",
                "card:diamonds_A_contention_1", "card:hearts_6_standard_2"]          # 铁索连环, 闪, 无中生有, 朱雀羽扇, 乐不思蜀

    def test_the_harvest_shows_its_cards_before_it_asks_anybody(self):
        model = self._walk(self.FIVE, lambda model, request: request.kind == "present"
                           and model["stage"]["kind"] == "harvest")
        stage = model["stage"]
        self.assertEqual(stage["kind"], "harvest")
        # the trick on the left, the first card it revealed beside it: at most two on the stage (the user's word)
        self.assertEqual([card["id"] for card in stage["cards"]],
                         ["card:hearts_3_standard_2", "card:clubs_Q_contention_1"])
        self.assertEqual(stage["text"], "五谷丰登")
        self.assertEqual(stage["actor"], "AI1")           # the seat that played the harvest (the 军争 deck)

    def test_the_stage_keeps_the_pair_while_the_seats_pick_and_while_the_window_asks(self):
        # the person's pick: not the first seat to pick, and the stage still shows the trick and the reveal
        pick = self._walk(self.FIVE, lambda model, request: request.kind == "prompt"
                          and request.prompt == "harvest_pick")
        self.assertEqual((pick["stage"]["kind"], pick["stage"]["text"]), ("harvest", "五谷丰登"))
        self.assertEqual([card["id"] for card in pick["stage"]["cards"]],
                         ["card:hearts_3_standard_2", "card:clubs_Q_contention_1"])   # the 军争 deck
        self.assertEqual(pick["request"]["prompt"], "harvest_pick")
        # a duel where the harvest's own window of 无懈可击 asks: the pair is still on the stage there
        duel = self._walk(self.DUEL, lambda model, request: request.kind == "prompt"   # the 军争 deck: this game's
                          and request.prompt == "nullification"                       # first window is another trick's
                          and model["stage"]["kind"] == "harvest")
        self.assertEqual((duel["stage"]["kind"], duel["stage"]["text"]), ("harvest", "五谷丰登"))
        self.assertEqual([card["id"] for card in duel["stage"]["cards"]],
                         ["card:hearts_4_standard_2", "card:clubs_9_standard_2"])   # the 军争 deck
        self.assertEqual(duel["request"]["prompt"], "nullification")

    @staticmethod
    def _walk(setup: dict, want) -> dict:
        """The model at the first stop ``want`` accepts (a game of the frozen computer, as the tests' games are)."""
        table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
        theme, transition, after = Theme.load(), table.start(), 0
        for _ in range(3000):
            model = game_view(table, theme, after=after)
            after = model["seq"]
            if want(model, transition.request):
                return model
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        raise AssertionError("the walk found no stop the test wanted")


class StagePairTests(unittest.TestCase):
    """The stage carries at most two cards (2026-12-19, the user's word: 每次只要显示最多两张): the card the exchange
    began with on the left, the one that answered it or took effect by it on the right -- several answers cover one
    another (决斗拼杀一直覆盖上一张).  The pairs here were printed by a walk of the games named; ``stage_cards`` is
    what ``game_view`` puts on the model, so what a page draws follows."""

    def test_the_exchange_is_the_card_used_and_the_card_that_answered_it(self):
        # a 杀 answered by a 闪: the walk is ChoiceTests' duel of 孙权, walked to the first response after a play of 杀
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=1717),
                      presentation=True, pace=lambda kind: 1)
        theme, transition, after = Theme.load(), table.start(), 0
        got = None
        for _ in range(600):
            model = game_view(table, theme, after=after)
            after = model["seq"]
            request = transition.request
            stage = model["stage"]
            if (stage["kind"] == "response" and request.kind == "present"
                    and stage["cards"] and stage["cards"][0]["name"] == "杀"):
                got = [card["id"] for card in stage["cards"]]
                break
            transition = table.step(request.id, table.computer_answer(request))
        self.assertEqual(len(got), 2)
        # the origin (a 杀) on the left, the 闪 that answered it on the right
        self.assertEqual([card_view(card_id, theme)["name"] for card_id in got], ["杀", "闪"])

    def test_an_answer_with_two_cards_of_its_own_covers_the_stage_whole(self):
        # 丈八蛇矛 answers with two materials: they are the stage, the origin making way (at most two, the user's word)
        self.assertEqual(presenter.stage_cards(
            [{"kind": "present", "seq": 1, "event": "play", "cards": ["a"]},
             {"kind": "present", "seq": 2, "event": "response", "cards": ["b", "c"]}],
            {"kind": "present", "seq": 2, "event": "response", "cards": ["b", "c"]}), ["b", "c"])

    def test_the_card_a_trick_took_effect_on_stands_beside_it(self):
        # 过河拆桥 and the card it dismantled; 顺手牵羊 and the card it took (a public one; one out of a hidden hand
        # is not shown, the visibility of it being gone)
        model = first_stop(FIVE, PRESENT, None, lambda m: m["stage"]["kind"] == "effect" and len(m["stage"]["cards"]) == 2)
        self.assertEqual([card["name"] for card in model["stage"]["cards"]][0], "过河拆桥")
        steal = first_stop(FIVE, PRESENT, None, lambda m: m["stage"]["kind"] == "effect"
                           and any(card["name"] == "顺手牵羊" for card in m["stage"]["cards"]))
        self.assertEqual([card["name"] for card in steal["stage"]["cards"]], ["顺手牵羊"])

    def test_an_answer_covers_the_answer_before_it_and_the_outcome_keeps_the_pair(self):
        # the rule on made-up events: each answer overwrites the right slot, a result keeps what stands
        events = [{"kind": "present", "seq": 1, "event": "play", "cards": ["duel"]},
                  {"kind": "present", "seq": 2, "event": "response", "cards": ["kill_1"]},
                  {"kind": "present", "seq": 3, "event": "response", "cards": ["kill_2"]},
                  {"kind": "present", "seq": 4, "event": "result", "cards": []}]
        def at(seq):
            return presenter.stage_cards(events, next(e for e in events if e["seq"] == seq))
        self.assertEqual(at(1), ["duel"])
        self.assertEqual(at(2), ["duel", "kill_1"])
        self.assertEqual(at(3), ["duel", "kill_2"])       # 决斗拼杀: the newest covers the one before
        self.assertEqual(at(4), ["duel", "kill_2"])       # the outcome keeps the pair
        # a use of its own begins an exchange again, the right slot cleared
        events.append({"kind": "present", "seq": 5, "event": "equip", "cards": ["blade"]})
        self.assertEqual(at(5), ["blade"])
        # the draw keeps what stood, the discard its own last two
        events += [{"kind": "present", "seq": 6, "event": "draw", "cards": []},
                   {"kind": "present", "seq": 7, "event": "discard", "cards": ["d1", "d2", "d3"]}]
        self.assertEqual(at(6), ["blade"])
        self.assertEqual(at(7), ["d2", "d3"])
        # the harvest: the trick first, then what it revealed, never past two
        events += [{"kind": "present", "seq": 8, "event": "play", "cards": ["wugu"]},
                   {"kind": "present", "seq": 9, "event": "harvest", "cards": ["r1", "r2", "r3"]}]
        self.assertEqual(at(9), ["wugu", "r1"])


class ResultViewTests(unittest.TestCase):

    def test_how_the_game_ended_is_said_in_words(self):
        theme = Theme.load()
        for outcome, headline, tally in (("win", "你赢了", "胜"), ("loss", "你输了", "负"), ("draw", "平局", "平"),
                                         ("unfinished", "这一局没有打完", "未分胜负")):
            result = presenter.result_view({"outcome": outcome, "result": "lord_side_win", "end_reason": "normal",
                                            "turns": 7}, theme)
            self.assertEqual(result, {"outcome": outcome, "result": "lord_side_win", "end_reason": "normal", "turns": 7,
                                      "outcome_name": tally, "title": headline, "text": "主公和忠臣赢了"})
        resigned = presenter.result_view({"outcome": "loss", "result": "player_side_loss", "end_reason": "resigned",
                                          "turns": 3}, theme)
        self.assertEqual((resigned["title"], resigned["text"]), ("你输了", "你认输了。"))
        left = presenter.result_view({"outcome": "unfinished", "result": "unfinished", "end_reason": "exit_to_menu",
                                      "turns": 3}, theme)
        self.assertEqual((left["title"], left["text"]), ("这一局没有打完", "你中途离开了这一局。"))
        duel = presenter.result_view({"outcome": "win", "result": "player_side_win", "end_reason": "normal",
                                      "turns": 9}, theme)
        self.assertEqual((duel["title"], duel["text"]), ("你赢了", ""))
        self.assertEqual(json.loads(json.dumps(resigned)), resigned)


class SampleTests(unittest.TestCase):
    """The files of ``tests/shark_views/`` are what the code gives now."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.made = sample_views.build(cls.theme)

    def test_the_samples_are_the_ones_the_code_gives(self):
        files = sample_views.stored()
        self.assertEqual(sorted(files), sorted(sample_views.NAMES))
        for name in sample_views.NAMES:
            self.assertEqual(files[name], self.made[name],
                             f"{name}.json is not what the code gives; python -m tests.sample_views --write writes it again")
        self.assertEqual(sorted(path.stem for path in sample_views.VIEWS.glob("*.json")), sorted(sample_views.NAMES))

    def test_the_samples_show_what_their_names_say(self):
        made = self.made
        self.assertEqual(made["setup"], setup_form(self.theme))
        opening = made["opening"]
        # the first stop of a game is the cue of its first turn's draw phase (2026-12-18)
        self.assertEqual((opening["request"]["kind"], opening["turn"], opening["stage"]["kind"]), (PRESENT, 1, "draw"))
        self.assertEqual((opening["stage"]["text"], opening["stage"]["cards"]), ("摸了3张牌", []))
        self.assertEqual(len(opening["log"]), 3)
        play = made["play"]
        self.assertEqual((play["request"]["kind"], play["phase"], play["current"]), (PLAY, "play", HUMAN))
        self.assertTrue(play["stage"]["cards"])
        self.assertGreaterEqual(sum(len(seat["equips"]) for seat in play["seats"]), 3)
        self.assertTrue(play["hand"] and any(card["usable"] for card in play["hand"]))
        prompt = made["prompt"]
        self.assertEqual((prompt["request"]["kind"], prompt["request"]["prompt"], prompt["stage"]["kind"]),
                         (PROMPT, "flash", "play"))
        self.assertGreaterEqual(len(prompt["hand"]), 1)
        # the 军争 deck deals a card that cannot answer too (a 火攻 here): the ones that can, answer (2026-12-23)
        self.assertTrue(any(card["option"] for card in prompt["hand"]))
        discard = made["discard"]
        self.assertEqual((discard["request"]["prompt"], discard["current"], discard["phase"]), ("discard", HUMAN, "discard"))
        self.assertEqual(len(discard["request"]["options"]), 6)   # the 军争 deck
        self.assertTrue(all(card["option"] for card in discard["hand"]))
        spectate = made["spectate"]
        self.assertEqual((spectate["request"]["kind"], me(spectate)["alive"], spectate["result"]), (SPECTATE, False, None))
        result = made["result"]
        self.assertIsNone(result["request"])
        self.assertEqual((result["result"]["outcome"], result["result"]["title"], result["result"]["turns"]),
                         ("win", "你赢了", 64))   # the 军争 deck
        self.assertTrue(result["log"])
        # what the rules said before the stage of each (``stage["line"]``): the sentence of the play shown -- which the
        # pause after a card was put on says again --, and nothing where the cue before was said of already
        self.assertEqual([(name, made[name]["stage"]["text"], made[name]["stage"]["line"]) for name in ("opening", "prompt", "discard", "wild")],
                         [("opening", "摸了3张牌", "周瑜发动英姿。"), ("prompt", "周瑜使用【杀】", "周瑜使用【杀】。"),
                          ("discard", "吕布装备【诸葛连弩】。", "吕布装备【诸葛连弩】。"),
                          # the 军争 deck, the two pull requests merged after it and the pool of 110 moved the wild
                          # kingdom's game; the round anchored at the game's opening turn (2026-12-26) moved it again,
                          # and the sample's seed with it: the first stop of the sample's kind is now where 重泥挽马
                          # answers 伊裴尔塔尔's 杀 for the duel (it was 凯鲁迪欧's 闪 at the 万箭齐发)
                          ("wild", "伊裴尔塔尔打出【杀】", "重泥挽马为决斗打出第1张【杀】。")])   # the pool of 110 (2026-12-24)

        # every sample of a game carries the phases of a turn, the same list (the set-up is a form and has none)
        phases = [("preparation", "准备阶段"), ("judgment", "判定阶段"), ("draw", "摸牌阶段"), ("play", "出牌阶段"),
                  ("discard", "弃牌阶段"), ("end", "结束阶段")]
        for name in ("opening", "play", "prompt", "discard", "spectate", "result", "wild"):
            self.assertEqual([(phase["id"], phase["name"]) for phase in made[name]["phases"]], phases, name)
        self.assertNotIn("phases", made["setup"])

    def test_every_sample_is_a_model_a_json_file_can_carry(self):
        for name in sample_views.NAMES:
            model = self.made[name]
            self.assertEqual(json.loads(presenter.dump(model)), model, name)
        for name in ("opening", "play", "prompt", "discard", "spectate", "result"):
            self.assertEqual(set(self.made[name]), MODEL_KEYS, name)
        for name in ("play", "prompt", "discard"):
            self.assertTrue(presenter.waits_for_person(self.made[name]), name)


def region_of(model: dict) -> list:
    """The region of skills of a plan as (id, kind, on, active, option, hint)."""
    return [(entry["id"], entry["kind"], entry["on"], entry["active"], entry["option"], entry["hint"])
            for entry in presenter.plan(model, presenter.Choice())["skills"]]


def card(model: dict, name: str, suit: str | None = None, rank=None) -> dict:
    """The card of the hand named ``name`` (of the suit ``suit``, of the rank ``rank``)."""
    found = [item for item in model["hand"] if item["name"] == name and (suit is None or item["suit"] == suit)
             and (rank is None or item["rank"] == rank)]
    assert found, f"no {name} {suit} {rank} in the hand"
    return found[0]


def label(item: dict) -> str:
    """A card of the hand as the tests name it: its name, the sign of its suit and its rank (决斗♣A); one of mine on loan in the
    row of the hand (``presenter.loans_of``) with where it lies after it (青釭剑♠6@装备)."""
    sign = {"spades": "♠", "hearts": "♥", "clubs": "♣", "diamonds": "♦"}.get(item["suit"], "")
    return f"{item['name']}{sign}{item['rank']}" + (f"@{item['from']}" if item.get("from") else "")


def only_by_skill(model: dict) -> list:
    """The cards of the hand that nothing can be done with but by a skill that uses the card alone."""
    return [item for item in model["hand"]
            if (own := [action for action in model["request"]["actions"] if item["id"] in presenter.cards_of(action)
                        and len(presenter.cards_of(action)) == 1]) and all(action["skill"] for action in own)]


def said(model: dict, choice) -> tuple:
    """What the plan says, as the tests compare it: the sentence; the skills whose button is lit; what is chosen (the
    cards down by name -- those of the hand, and those of mine on loan in its row with where they lie --, the skill and
    whether by its button, the seats, the answers of a prompt that are down and the one the page put down itself); the
    cards that can be clicked and those that are dim; the seats that can be clicked and those that are chosen; what 使用
    answers; the buttons on the line (id, text, whether it carries a picture)."""
    plan = presenter.plan(model, choice)
    names = {item["id"]: label(item) for item in model["hand"] + presenter.loans_of(model)}
    return (plan["context"], tuple(entry["id"] for entry in plan["skills"] if entry["active"]),
            (tuple(names[card_id] for card_id in choice.cards), choice.skill, choice.by_skill, tuple(choice.targets),
             tuple(choice.chosen), choice.default),
            tuple(names[card_id] for card_id in plan["clickable"]), tuple(names[card_id] for card_id in plan["dim"]),
            tuple(plan["targetable"]), tuple(plan["targeted"]), plan["answer"],
            tuple((button["id"], button["text"], bool(button["card"])) for button in plan["buttons"]))


SAME = "same"
"""In a walk: the step changed nothing, the plan says what it said before."""


def hinted(model: dict, choice) -> tuple:
    """The two short lines the plan says by the keys (the user's UI review of 2026-12-11): the hint -- what to do next, by
    the state of the game --, and under it what is chosen, or what the prompt says.  The whole sentence stays ``context``, the
    tool tip of the hint."""
    plan = presenter.plan(model, choice)
    return plan["hint"], plan["detail"]


def S(context: str, active=(), cards=(), skill=None, by=False, targets=(), options=(), default=None, clickable=(), dim=(),
      targetable=(), targeted=(), answer=None, buttons=()) -> tuple:
    """What ``said`` comes to, written in words: ``active`` the skill whose button is lit; ``cards`` those down, and
    ``skill`` with ``by`` (chosen by its button); ``targets`` the seats chosen; ``options`` and ``default`` for a
    prompt; ``answer`` what the key that confirms answers now."""
    return (context, (active,) if isinstance(active, str) else tuple(active),
            (tuple(cards), skill, by, tuple(targets), tuple(options), default), tuple(clickable), tuple(dim),
            tuple(targetable), tuple(targeted), answer, tuple(buttons))


def A(action_id: str) -> dict:
    """What 使用 answers in the play phase."""
    return {"type": "action", "id": action_id}


def K(ids) -> dict:
    """What a key answers in a prompt: the answers chosen, or the one that declines it."""
    return {"type": "choice", "ids": list(ids)}


def shown(plan: dict) -> list:
    """The buttons on the line of a plan as (id, text, checked)."""
    return [(entry["id"], entry["text"], entry["checked"]) for entry in plan["buttons"]]



def said_tray(tray: Mapping[str, Any] | None) -> tuple | None:
    """The tray of a plan as the tests compare it: None while there is none; else its layout, its name, what it says
    and how many answers it takes; each zone by its id and its name, and each of its items by the answer it stands
    for, what it shows -- a card as ``label`` writes it, ``×`` how many cards a hand seen from outside holds, ``[…]
    `` the name of a slot that holds nothing -- and its flags: ``n`` chosen, ``f`` not to be chosen, ``m`` marked,
    ``l`` locked."""
    if tray is None:
        return None

    def item(entry: dict) -> tuple:
        if entry["card"]:
            thing = label(entry["card"])
        elif entry["count"]:
            thing = f"×{entry['count']}"
        else:
            thing = f"[{entry['label']}]"
        return entry["option"], thing, "".join(letter for letter, flag in (("n", "on"), ("f", "off"), ("m", "mark"), ("l", "locked")) if entry[flag])

    return (tray["layout"], tray["title"], tray["message"], tray["min"], tray["max"],
            tuple((zone["id"], zone["label"], tuple(item(entry) for entry in zone["items"])) for zone in tray["zones"]))


def lent(model: dict) -> list:
    """The cards of mine a prompt offers that are not in the hand (``presenter.loans_of``) -- what stands in the row of the hand
    on loan --, in their order, each as ``label`` names it and the answer it stands for."""
    return [(label(card), card["option"]) for card in presenter.loans_of(model)]


def borrow_offered(setup: dict) -> dict:
    """The model of the first stop of the person's play phase at which they hold a 借刀杀人 that can be used: the game
    from ``setup`` is played by the computer until then (2026-12-11: the card names both its seats when it is used, so
    this is where the second is chosen -- until that day the rules asked for it after the card was played)."""
    return first_stop(setup, PLAY, where=lambda model: any(action["id"].startswith("play:borrow_sword:")
                                                          for action in model["request"]["actions"]))


def stopped(setup: dict, kind: str, prompt: str | None = None) -> tuple[Table, dict]:
    """A table of a game from ``setup`` brought by the computer's answers to its first stop of ``kind`` and of the
    prompt ``prompt``, and the model of that stop; the request is waited with there."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    transition, after, theme = table.start(), 0, Theme.load()
    while transition.request is not None and not (transition.request.kind == kind and transition.request.prompt == prompt):
        after = game_view(table, theme, after=after)["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    assert transition.request is not None, f"the game has no stop {prompt}"
    return table, game_view(table, theme, after=after)


def answered_as_a_page(table: Table, model: dict, plan: dict, theme: Theme) -> list[dict]:
    """Answer the request waited with as a page does for one arrangement of the tray (``ui/page.py``, ``Client.use``
    of the page's script): the answer of the plan by the key that confirms, then each of its ``queue`` as the request
    it is for comes, read from the model as a page reads it (``presenter.followed``).  The answers sent."""
    queue, after, sent = list(plan["queue"]), model["seq"], [plan["answer"]]
    table.step(table.pending.id, plan["answer"])
    while queue:
        model = game_view(table, theme, after=after)
        after = model["seq"]
        answer = presenter.followed(model, queue)
        assert answer == queue[0]["answer"], (answer, queue)
        queue.pop(0)
        table.step(table.pending.id, answer)
        sent.append(answer)
    assert presenter.followed(game_view(table, theme, after=after), queue) is None
    return sent


DUEL = dict(mode="duel", difficulty="medium", seed=DUEL_SEED)
FIVE = dict(mode="five_player_identity", difficulty="medium", seed=DUEL_SEED)
SEGMENT_GAMES = {
    "yingyong": dict(mode="five_player_identity", difficulty="medium", seed=20261211, hero="terrakion", hero_pool="all"),   # the 军争 deck: probed again (2026-12-23; again after master was merged in)
    "yanggong": dict(mode="five_player_identity", difficulty="medium", seed=20261218, hero="weavile", hero_pool="all"),   # the 军争 deck: probed again (2026-12-23)
    "zashua": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED + 5, hero="hawlucha", hero_pool="all"),
    "shengquan": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED + 22, hero="blaziken", hero_pool="all"),
    "feipan": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED, hero="klinklang", hero_pool="all"),
    "zhadan": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED, hero="exeggutor", hero_pool="all"),
    "reyan": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED + 1, hero="victini", hero_pool="all"),   # the 军争 deck and the pool of 110 (2026-12-24)
    "xifa": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED + 4, hero="rotom", hero_pool="all"),   # the pool of 110: AI3 wears a card for the swap (+4, 2026-12-24)
    "ezuo": dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED + 1, hero="sableye", hero_pool="all"),
}
"""Games of five, the frozen computer's, at the person's play stop where the button of each skill that opens by a 段 is on
with the cards the hero was dealt (the seeds are what ``tmp/seg1/probe_scenes.py`` and ``tmp/seg2/probe_walks2.py`` of the
round's folder printed, and since 2026-12-24 ``tmp/scan_segment_want.py`` of the same folder): 英勇 -- one 杀 (two 乐不思蜀 and a
无懈可击 beside it); 佯攻 -- five cards, two seats, and the hand of its two walks put on the model (``with_a_hand``: two
杀, a 八卦阵 and a 南蛮入侵); 杂耍 -- four cards, one to two seats, in turn 2; 升拳 -- five cards among them a 决斗 and a 闪,
four seats, in turn 3.  The second day's (2026-12-21, the walks of the 段 whose places are not a card and seats): 飞盘 --
four cards, the 移除几枚 answered by the buttons on the line; 炸蛋 -- five cards, 【杀】 or 【决斗】; 热焰 -- three cards, the
place of the card on one of the three ways only; 戏法 -- three cards, the slot in the tray on the way of the swap; 恶作 --
five cards, two of them red basic, 借刀杀人 with the wielder and whom its 【杀】 is for.

2026-12-24: the pool of the wild kingdom grew by the pack L00 (97 -> 110 heroes), and a game laid out from a seed is
another game -- other seats, another hand.  杂耍's and 升拳's seeds were chosen again, for the one to deal its two seats and
the other the 决斗 and the 闪 its walks name; the others kept theirs, and their walks say what ``tmp/rewrite_walks.py`` of the
same folder printed.  Where a walk was written on cards no game at hand is dealt (佯攻's 八卦阵 and 南蛮入侵), the hand is put
on the model (``with_a_hand``), as the loans always were (``with_a_loan``)."""



def opened(setup: dict, skill: str) -> tuple[Table, dict, dict]:
    """A table of a game from ``setup`` brought by the computer's answers to the person's play stop at which the button of
    ``skill`` -- one that opens by a 段 -- is on; the button is pressed as a page presses it, and the model of the 段 it
    opened is returned with the table (the 段 is waited with there) and the model of the play phase it was pressed in."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    transition, after, theme = table.start(), 0, Theme.load()
    while transition.request is not None and not (transition.request.kind == PLAY and f"skill:{skill}" in {
            action["id"] for action in transition.request.actions}):
        after = game_view(table, theme, after=after)["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    assert transition.request is not None, f"the game has no play stop where {skill} is on"
    play = game_view(table, theme, after=after)
    choice = presenter.Choice()
    choice.sync(play)
    table.step(table.pending.id, presenter.click_skill(play, choice, skill))
    request = table.pending
    assert request.kind == PROMPT and request.context.get("segment"), request
    return table, play, game_view(table, theme, after=play["seq"])


def with_a_loan(model: dict, theme: Theme) -> tuple[dict, dict]:
    """``model`` -- the 段 of a skill that takes any card of the person's areas (升拳) -- with a 青釭剑 the person wears, offered by
    the place of the card: it stands in the row of the hand on loan.  No game at hand has the hero wearing anything where the
    button of such a skill is on; the card is put on the model as the tests of the loans make a pile up.  The model, and the
    option the loan stands for."""
    model = copy.deepcopy(model)
    sword = dict(card_view("card:spades_6_standard_2", theme))                    # 青釭剑♠6
    next(seat for seat in model["seats"] if seat["me"])["slots"][0]["card"] = sword
    first = next(option for option in model["request"]["options"] if option["category"] == "use")
    lent = dict(first, id="use:" + sword["id"], label=sword["name"], words=f"{sword['name']} ♠{sword['rank']}", card=copy.deepcopy(sword))
    model["request"]["options"].insert(2, lent)
    presenter.segment_of(model["request"])[0]["after"] = {"*": [lent["id"], *presenter.segment_of(model["request"])[0]["after"]["*"]]}
    return model, lent


def with_a_hand(model: dict, *card_ids: str) -> dict:
    """``model`` -- the 段 of a skill whose place takes a card of the person's own -- with the hand these cards make (their
    ids, with or without ``card:``): the hand, what the place of the card offers, and what every place after it offers on
    the way of each of them, as ``game_view`` would have written them (the hand in the page's order, each card told the
    option it answers with).  No game at hand is dealt the cards a walk was written on (the pool of the wild kingdom grew on
    2026-12-24, and the deals moved); a walk of the page is the page's own, so the cards are put on the model as the loans
    always were (``with_a_loan``).  The model."""
    model = copy.deepcopy(model)
    theme = Theme.load()
    request = model["request"]
    of_hand = {card["id"] for card in model["hand"]}
    options = request["options"]
    at = {id(option): k for k, option in enumerate(options)}
    offered = [option for option in options if option["card"] and option["card"]["id"] in of_hand]
    assert offered, "the 段 offers no card of the hand"
    first = offered[0]
    before, mark, _ = first["id"].partition("card:" + first["card"]["id"].removeprefix("card:"))
    assert mark, first["id"]

    def page_order(card_id: str) -> tuple:                  # ``hand_order`` of ``game_view``
        card = card_view("card:" + card_id, theme)
        return (presenter.SUIT_ORDER.get(card["suit"], 9), card["point"] or 0, card["kind"], card["id"])

    made = []
    for card_id in sorted((card_id.removeprefix("card:") for card_id in card_ids), key=page_order):
        card = card_view("card:" + card_id, theme)
        name = f"{card['name']} {card['suit']}:{card['rank']}"
        made.append(dict(first, id=before + "card:" + card["id"].removeprefix("card:"), label=name,
                         words=presenter.in_signs(name),
                         card=copy.deepcopy(card)))
    model["hand"] = [dict(option["card"], usable=False, n_actions=0, option=option["id"]) for option in made]
    options = [option for option in options if at[id(option)] < at[id(first)]] + made + [
        option for option in options if at[id(option)] > at[id(first)] and option not in offered]
    request["options"] = options
    old = {option["id"] for option in offered}
    for place in presenter.segment_of(request) or ():
        after = {}
        for key, value in place["after"].items():
            ways = [option["id"] for option in made] if key in old else [key]           # the way: the card chosen before
            here = [option["id"] for option in made] if value and set(value) >= old else value
            for way in ways:
                after[way] = here
        place["after"] = after
    return model


class ManySeatTests(unittest.TestCase):
    """A use that names several seats takes them from the first click (2026-12-17, the user's word): what is
    offered says ``most``; the seats clicked gather, the key that confirms answers with the whole ordered list,
    and a seat more than ``most`` is not clickable."""

    def model(self, seats=("P1", "AI1", "AI2", "AI3"), me="P1"):
        hand = [{"id": "card:x", "name": "杀", "suit": "♠", "rank": "7"}]
        names = {"P1": "我", "AI1": "甲", "AI2": "乙", "AI3": "丙"}
        return {
            "me": me, "turn": 1, "phase": "play", "current": me, "mode": "duel",
            "log": [], "sounds": [], "seq": 0, "deck": 60, "discard": [],
            "hand": hand,
            "seats": [{"id": seat, "me": seat == me, "hero": {"id": "x", "name": names[seat], "skills": []},
                       "hp": 3, "max_hp": 3, "alive": True, "equips": [], "judge": [],
                       "hand_count": 2, "marks": [], "chips": [], "states": [], "piles": []} for seat in seats],
            "request": {"kind": PLAY, "id": 1, "seat": me, "min": 1, "max": 1, "actions": [
                {"id": f"play:kill:card:x:{seat}", "label": "使用【杀】", "card": hand[0], "skill": None,
                 "target_names": [names[seat]], "targets": [seat], "cost": [], "choice": None, "most": 3}
                for seat in seats if seat != me]},
        }

    def test_three_seats_gather_and_the_answer_carries_them(self) -> None:
        model = self.model()
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_card(model, choice, "card:x")
        view = presenter.plan(model, choice)
        self.assertEqual(view["targetable"], ["AI1", "AI2", "AI3"])
        for seat in ("AI1", "AI2", "AI3"):
            presenter.click_seat(model, choice, seat)
        view = presenter.plan(model, choice)
        self.assertEqual(view["targetable"], ["AI1", "AI2", "AI3"])     # full: only the chosen are clickable
        self.assertEqual(view["targeted"], ["AI1", "AI2", "AI3"])
        self.assertEqual(view["answer"], {"type": "action", "id": "play:kill:card:x:AI1",
                                          "targets": ["AI1", "AI2", "AI3"]})
        # a fourth seat is not clickable (a duel of four has one more: not in the model here; the click of a
        # seat that is not targetable changes nothing)
        presenter.click_seat(model, choice, "AI1")
        self.assertEqual(view["targeted"], ["AI1", "AI2", "AI3"])

    def test_one_seat_names_itself_alone_and_the_most_stays(self) -> None:
        model = self.model()
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_card(model, choice, "card:x")
        presenter.click_seat(model, choice, "AI2")
        view = presenter.plan(model, choice)
        self.assertEqual(view["targetable"], ["AI1", "AI2", "AI3"])
        self.assertEqual(view["answer"], {"type": "action", "id": "play:kill:card:x:AI2",
                                          "targets": ["AI2"]})       # the seats went with the click: no ask again

    def test_a_use_of_one_seat_is_as_it_always_was(self) -> None:
        model = self.model()
        for action in model["request"]["actions"]:
            action["most"] = 1
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_card(model, choice, "card:x")
        presenter.click_seat(model, choice, "AI2")
        view = presenter.plan(model, choice)
        self.assertEqual(view["targetable"], ["AI1", "AI2", "AI3"])   # the choice is whole: every seat again
        self.assertEqual(view["answer"], {"type": "action", "id": "play:kill:card:x:AI2"})
        presenter.click_seat(model, choice, "AI1")                   # another one clicked begins the choice again
        view = presenter.plan(model, choice)
        self.assertEqual(view["targeted"], ["AI1"])


class ChoiceTests(unittest.TestCase):
    """What comes of what the player clicks: a card of the hand, a seat, a skill's button, a button on the line, and
    the keys that confirm and cancel (``presenter.Choice`` and ``presenter.plan``).  Every model is a real stop of a
    game from a fixed seed, except where one is made up to have a shape the games at hand do not come to.  A walk is a
    list of steps -- what was clicked (``m`` is the model, ``c`` the choice), what it returned and what the plan said
    then (``S``; ``SAME`` when the step before said it) -- written from what the presenter gave when the test was made.

    The stops of the five-player games that are the lord's name that seat by choice (``identity="lord"``); the others
    leave the seat to the seed.
    """

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.made = sample_views.build(cls.theme)
        cls.guanyu = first_stop(dict(DUEL, hero="guanyu"), PLAY)
        cls.ganning = first_stop(dict(DUEL, hero="ganning"), PLAY)
        cls.liubei = first_stop(dict(DUEL, hero="liubei"), PLAY)
        cls.sunquan = first_stop(dict(DUEL, hero="sunquan"), PLAY)
        cls.guanxing = first_stop(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing")
        cls.tuxi_targets = first_stop(dict(DUEL, hero="zhangliao"), PROMPT, "tuxi_targets")
        # the 军争 deck shuffles differently: seed 20261211 deals 关羽 the 丈八蛇矛 (20261210 dealt it to nobody)
        cls.guanyu_spear = first_stop(dict(DUEL, hero="guanyu", seed=20261211), PLAY, where=lambda model: any(
            action["skill"] == "serpent_spear" for action in model["request"]["actions"]))
        cls.ganning_only = first_stop(dict(DUEL, hero="ganning"), PLAY, where=only_by_skill)
        cls.guanyu_only = first_stop(dict(DUEL, hero="guanyu"), PLAY, where=only_by_skill)
        cls.diaochan = first_stop(dict(FIVE, hero="diaochan", identity="lord"), PLAY)
        cls.caocao_flash = first_stop(dict(FIVE, hero="caocao", identity="lord"), PROMPT, "flash", lambda model: any(
            option["id"] == "hujia" for option in model["request"]["options"]))
        cls.zhenji_flash = first_stop(dict(FIVE, hero="zhenji", identity="lord"), PROMPT, "flash", lambda model: any(
            option["id"].startswith("qingguo:") for option in model["request"]["options"]))
        cls.zhangfei = first_stop(dict(FIVE, hero="zhangfei", identity="lord"), PLAY)
        cls.liubei_lord = first_stop(dict(FIVE, hero="liubei", identity="lord"), PLAY)
        cls.liubei_rebel = first_stop(dict(FIVE, hero="liubei", identity="rebel"), PLAY)
        cls.sunquan_lord = first_stop(dict(FIVE, hero="sunquan", identity="lord"), PLAY)
        cls.zhugeliang_play = first_stop(dict(DUEL, hero="zhugeliang"), PLAY)
        cls.guanxing_order = first_stop(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing_order")
        cls.jianxiong = first_stop(dict(FIVE, hero="caocao", identity="lord"), PROMPT, "jianxiong")
        cls.zhiheng_cards = first_stop(dict(DUEL, hero="sunquan"), PROMPT, "zhiheng_cards")
        # the tray (2026-12-11): 五谷丰登; 过河拆桥 -- 2026-12-22 its settlement is one 段: the area, then the card
        # where the area has several to take.  The first on a seat with a hand alone, the second on one with an armour
        # and a horse (the seeds of the frozen computer's games where each shape comes, probed)
        cls.harvest = first_stop(FIVE, PROMPT, "harvest_pick")
        # the 军争 deck shuffles differently: the seeds probed again (2026-12-23), the shapes the same
        cls.area_hand = first_stop(dict(FIVE, seed=20261209), PROMPT, "dismantle_area")
        cls.area_full = first_stop(dict(FIVE, seed=20261207), PROMPT, "dismantle_area")   # the 军争 deck: probed again (2026-12-23)
        # answered in the hand (2026-12-12, the user's sixth list): my equipment and a pile of mine on loan in its row, a window of
        # 无懈可击 in which one card of the hand answers, and a prompt whose answers are seats, the person's own among them
        cls.yaowen_give = first_stop(dict(FIVE, hero="daqiao", identity="lord", seed=20261494, hero_pool="all"), PROMPT, "ask:yaowen:give",   # probed again (2026-12-23; the pool of 110, 2026-12-24: +23)
                                     where=lambda model: presenter.loans_of(model) and any(item.get("option") for item in model["hand"]))
        cls.huawu_draw = first_stop(dict(DUEL, hero="bellossom", seed=20261201, hero_pool="all"), PROMPT, "huawu:draw")   # probed again (the pool of 110: +1, 2026-12-24)
        cls.wuxie = first_stop(dict(DUEL, hero="zoroark", seed=20261202, hero_pool="all"), PROMPT, None, lambda model: (  # the pool of 110: +2, 2026-12-24

            model["request"]["prompt"] == "nullification" and len([card for card in model["hand"] if card.get("option")]) == 1
            and len(model["hand"]) >= 3))
        cls.qiyuan = first_stop(dict(DUEL, hero="chansey", seed=20261201, hero_pool="all"), PROMPT, "qiyuan:cost",   # the 军争 deck: probed again
                        where=lambda model: len([o for o in model["request"]["options"] if o.get("seat")]) >= 2
                        and any(o.get("seat") == "P1" for o in model["request"]["options"]))
        # 剑刃 (2026-12-20): the cost is its question, then buttons that answer as they are clicked, then the target --
        # 2026-12-22 the three are one 段 (the user's decision: 剑刃一次确定), its places the cost, the branch and the
        # target.  The game (the computer playing mine too) is one where 纸御剑 comes to it and FIVE cards stand for
        # the cost, a 桃 among them.  The seed was found by a probe under the frozen computer
        # (`tmp/probe_page_models2.py` of the round's folder): the game at BASE_SEED offers one card and no 桃, and the
        # same seed played by the computer of the tree is another game
        jianren = dict(FIVE, seed=JIANREN_SEED, hero="kartana", hero_pool="all")
        cls.jianren = first_stop(jianren, PROMPT, "jianren:cost")
        # the second batch of that day (26 skills more whose cost is their whole question, the user's word: 检查并优化所有
        # 游戏里类似的操作机制): 祈愿 and 妖吻 (a red card thrown away), 双刃 (the card of a contest, or 不拼点) -- each
        # at the first stop of the frozen computer's game where three cards answer -- and 突袭, exactly two of the cards
        # shown, in the tray.  The seeds are what tmp/probe_page_models5.py of the round's folder printed
        def three(model: dict) -> bool:
            return presenter.waits_for_person(model) and len([card for card in model["hand"] if card.get("option")]) >= 3

        cls.qiyuan_cost = first_stop(dict(DUEL, seed=BASE_SEED + 4, hero="chansey", hero_pool="all"), PROMPT, "qiyuan:cost", three)
        cls.shuangren_pindian = first_stop(dict(DUEL, seed=BASE_SEED + 22, hero="emboar", hero_pool="all"), PROMPT, "shuangren:pindian", three)
        # (+ 5 since 2026-12-24: the pool of the wild kingdom grew by the pack L00's thirteen, the deck 军争 came in, and
        # the duels of + 3 and + 1 ask 妖吻's cost with fewer cards of the hand; tmp/scan_presenter_scenes.py found + 5)
        cls.yaowen_cost = first_stop(dict(DUEL, seed=BASE_SEED + 5, hero="comfey", hero_pool="all"), PROMPT, "yaowen:cost", three)   # the pool of 110: +2 more, 2026-12-24
        cls.mixuan_cards = first_stop(dict(DUEL, seed=BASE_SEED + 2, hero="bisharp", hero_pool="all"), PROMPT, "mixuan:cards", presenter.waits_for_person)
        # the third batch of that day (the user's word: 所有游戏里类似的操作机制): 战姿's stance is the whole question --
        # two buttons and the way out LAST, which no page draws (取消 is the way to decline).  The frozen computer's
        # game at BASE_SEED asks it of the person (tmp/probe_page_models6.py of the round's folder)
        cls.zhanzi_stance = first_stop(dict(DUEL, seed=BASE_SEED, hero="aegislash", hero_pool="all"), PROMPT, "zhanzi:stance",
                                       presenter.waits_for_person)

    def walk(self, model: dict, steps, as_said=said) -> presenter.Choice:
        """Do each step on a choice in step with ``model``, and hold the plan to what it said when the test was
        made.  ``as_said`` says what of the plan is held to ``steps``: ``said``, or ``hinted`` -- the two short
        lines a page writes by its keys."""
        choice = presenter.Choice()
        choice.sync(model)
        before = None
        for do, returned, plan in steps:
            with self.subTest(step=do):
                self.assertEqual(do(model, choice), returned)
                if plan is not SAME:
                    self.assertEqual(as_said(model, choice), plan)
                    before = plan
                else:
                    self.assertEqual(as_said(model, choice), before)
        return choice

    def test_in_the_play_phase_a_card_is_clicked_then_its_seat_then_使用(self):
        """A card of the hand is clicked, then the seat it is for, then 使用: the play phase of the sample."""
        self.made_play = self.made["play"]   # the 军争 deck: its 杀 is for AI4 alone, the 桃 needs no seat (2026-12-23)
        self.walk(self.made_play, [
            # nothing chosen yet (the two 闪 stand dim: alone nothing can be done with them)
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。",
               clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"], dim=["闪♦4", "闪♦8"])),
            # a card that is for a seat
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♣J"], clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"],
               dim=["闪♦4", "闪♦8"], targetable=["AI4"])),
            # a seat it cannot be for
            (lambda m, c: presenter.click_seat(m, c, "nobody"),
             None,
             SAME),
            # a card that is not in the hand: nothing
            (lambda m, c: presenter.click_card(m, c, "card:nowhere"),
             None,
             SAME),
            # the seat it can be for
            (lambda m, c: presenter.click_seat(m, c, "AI4"),
             None,
             S("已选【杀】→ 张飞", cards=["杀♣J"], targets=["AI4"],
               clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"], dim=["闪♦4", "闪♦8"],
               targetable=["AI4"], targeted=["AI4"],
               answer=A("play:kill:card:clubs_J_standard_2:AI4"))),
            # the seat clicked again: let go
            (lambda m, c: presenter.click_seat(m, c, "AI4"),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♣J"], clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"],
               dim=["闪♦4", "闪♦8"], targetable=["AI4"])),
            # the card clicked again: it comes up
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。",
               clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"], dim=["闪♦4", "闪♦8"])),
            # a card that needs no seat
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("已选【桃】：点「使用」", cards=["桃♥Q"],
               clickable=["火攻♥2", "桃♥Q", "杀♣J", "借刀杀人♣Q"], dim=["闪♦4", "闪♦8"],
               answer=A("play:tao:card:hearts_Q_standard_1"))),
        ])

    def test_a_skill_that_takes_a_card_is_chosen_by_its_button_then_a_card_then_a_seat(self):
        """A skill that takes a card (甘宁: 奇袭) is chosen by its button; then a card of the hand, then the
            seat, then 使用."""
        self.walk(self.ganning, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # the button of 奇袭: its cards can be clicked, the others are dim
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["兵粮寸断♠10"],
               dim=["五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # a dim card: nothing
            (lambda m, c: presenter.click_card(m, c, card(m, "火攻")["id"]),
             None,
             SAME),
            # a black card
            (lambda m, c: presenter.click_card(m, c, card(m, "兵粮寸断")["id"]),
             None,
             S("【奇袭】已选【兵粮寸断】：点要指定的角色", active="qixi", cards=["兵粮寸断♠10"], skill="qixi", by=True,
               clickable=["兵粮寸断♠10"], dim=["五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"], targetable=["AI1"])),
            # my own seat is not one it can be for
            (lambda m, c: presenter.click_seat(m, c, "P1"),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【奇袭】已选【兵粮寸断】→ 黄盖", active="qixi", cards=["兵粮寸断♠10"], skill="qixi", by=True, targets=["AI1"],
               clickable=["兵粮寸断♠10"], dim=["五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"], targetable=["AI1"],
               targeted=["AI1"], answer=A("skill:qixi:card:spades_10_contention_1:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:qixi:card:spades_10_contention_1:AI1"),
             SAME),
            # the card clicked again: it comes up, the skill stays (it was chosen by its button)
            (lambda m, c: presenter.click_card(m, c, card(m, "兵粮寸断")["id"]),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["兵粮寸断♠10"],
               dim=["五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # the button clicked again: the skill comes up
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
        ])

    def test_a_card_is_what_it_is_and_the_skill_button_takes_over_from_it(self):
        """With no skill chosen a card is what it is by itself (a 杀 is a 杀, not 奇袭); the skill's button
            takes over from what was chosen, and 取消 puts everything back."""
        self.walk(self.ganning, [
            # a card in the plain way: its own use, not the skill's
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♥J"], clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"],
               targetable=["AI1"])),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("已选【杀】→ 黄盖", cards=["杀♥J"], targets=["AI1"],
               clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"], targetable=["AI1"], targeted=["AI1"],
               answer=A("play:kill:card:hearts_J_standard_1:AI1"))),   # the 军争 deck: the 杀 of that hand
            # the skill's button takes over from what the card chose
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["兵粮寸断♠10"],
               dim=["五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # 取消 puts everything back
            (lambda m, c: presenter.cancel(m, c),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
        ])

    def test_a_card_that_only_a_skill_can_use_leads_into_that_skill(self):
        """A card nothing can be done with but by one skill leads into that skill when it is clicked: the
            skill's button is lit and the sentence names the skill, and the hand stays as it was."""
        self.walk(self.ganning_only, [
            # only the 杀 can be clicked: 奇袭 alone can use it
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["雷杀♣7", "火攻♦Q"],
               dim=["杀♥10", "闪♥K", "杀♦7"])),
            # it is clicked: 奇袭 is what it is used by, its button is lit, the hand is as it was
            (lambda m, c: presenter.click_card(m, c, card(m, "雷杀")["id"]),
             None,
             S("【奇袭】已选【雷杀】：点要指定的角色", active="qixi", cards=["雷杀♣7"], skill="qixi", clickable=["雷杀♣7", "火攻♦Q"],
               dim=["杀♥10", "闪♥K", "杀♦7"], targetable=["AI1"])),
            # clicked again: it comes up and the skill is left
            (lambda m, c: presenter.click_card(m, c, card(m, "雷杀")["id"]),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["雷杀♣7", "火攻♦Q"],
               dim=["杀♥10", "闪♥K", "杀♦7"])),   # the 军争 deck: probed again (2026-12-23)
        ])

    def test_another_card_clicked_leaves_the_skill_a_card_led_into(self):
        """While a skill a card led into stands, another card that is something by itself is what it is:
            the skill is left."""
        self.walk(self.guanyu_only, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["绝影♠5", "兵粮寸断♠10", "火杀♥4", "闪♥K", "杀♦7", "火攻♦Q"])),
            # a red 闪: only 武圣 can use it (the 军争 deck deals this hand, 2026-12-23)
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]),
             None,
             S("【武圣】已选【闪】：点要指定的角色", active="wusheng", cards=["闪♥K"], skill="wusheng",
               clickable=["绝影♠5", "兵粮寸断♠10", "火杀♥4", "闪♥K", "杀♦7", "火攻♦Q"], targetable=["AI1"])),
            # 使用 before a seat: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【武圣】已选【闪】→ 黄盖", active="wusheng", cards=["闪♥K"], skill="wusheng", targets=["AI1"],
               clickable=["绝影♠5", "兵粮寸断♠10", "火杀♥4", "闪♥K", "杀♦7", "火攻♦Q"], targetable=["AI1"], targeted=["AI1"],
               answer=A("skill:wusheng:card:hearts_K_standard_2:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:wusheng:card:hearts_K_standard_2:AI1"),
             SAME),
            # another card, one that is something by itself: the skill is left
            (lambda m, c: presenter.click_card(m, c, card(m, "杀", "diamonds")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♦7"], clickable=["绝影♠5", "兵粮寸断♠10", "火杀♥4", "闪♥K", "杀♦7", "火攻♦Q"],
               targetable=["AI1"])),
        ])

    def test_a_skill_with_nothing_left_to_choose_is_played_at_once_and_leaves_nothing_chosen(self):
        """制衡 needs nothing more to be chosen: its button plays it at once and nothing stays chosen; a tag
            has no button to press."""
        self.walk(self.sunquan, [
            # nothing chosen yet: 制衡 is on
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # 制衡 has nothing left to choose: it is played at once
            (lambda m, c: presenter.click_skill(m, c, "zhiheng"),
             A("skill:zhiheng:choose"),
             SAME),
            # 救援 is a tag: there is no button to press
            (lambda m, c: presenter.click_skill(m, c, "jiuyuan"),
             None,
             SAME),
            # no such skill
            (lambda m, c: presenter.click_skill(m, c, "nowhere"),
             None,
             SAME),
        ])

    def test_a_skill_that_takes_no_card_asks_for_its_seat(self):
        """仁德 takes no card: its button makes the seats it can be for clickable, and nothing else until
            取消."""
        self.walk(self.liubei, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
            # 仁德 takes a seat and no card: no card can be clicked
            (lambda m, c: presenter.click_skill(m, c, "rende"),
             None,
             S("【仁德】点要指定的角色", active="rende", skill="rende", by=True, targetable=["AI1"])),
            # a card: nothing
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【仁德】→ 黄盖", active="rende", skill="rende", by=True, targets=["AI1"], targetable=["AI1"],
               targeted=["AI1"], answer=A("skill:rende:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:rende:AI1"),
             SAME),
            # the button clicked again: it comes up
            (lambda m, c: presenter.click_skill(m, c, "rende"),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["兵粮寸断♠10", "五谷丰登♥4", "火杀♥4", "乐不思蜀♥6", "杀♥J", "火攻♦Q"])),
        ])

    def test_离间_takes_a_card_and_two_seats(self):
        """离间 takes a card and two seats: the seats can be clicked once the card is down, and 使用 waits for
            both."""
        self.walk(self.diaochan, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"])),
            # the button of 离间
            (lambda m, c: presenter.click_skill(m, c, "lijian"),
             None,
             S("【离间】点一张手牌，再点两名角色", active="lijian", skill="lijian", by=True,
               clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"])),
            # a card
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]),
             None,
             S("【离间】已选【闪】：点两名角色", active="lijian", cards=["闪♥2"], skill="lijian", by=True,
               clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"],
               targetable=["AI1", "AI3", "AI2", "AI4"])),
            # 使用 before two seats: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the first seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【离间】已选【闪】→ 吕蒙：再点一名角色", active="lijian", cards=["闪♥2"], skill="lijian", by=True, targets=["AI1"],
               clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI1"])),
            # the second seat
            (lambda m, c: presenter.click_seat(m, c, "AI3"),
             None,
             S("【离间】已选【闪】→ 吕蒙、甘宁", active="lijian", cards=["闪♥2"], skill="lijian", by=True,
               targets=["AI1", "AI3"], clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI1", "AI3"],
               answer=A("skill:lijian:card:hearts_2_standard_1:AI1:AI3"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:lijian:card:hearts_2_standard_1:AI1:AI3"),
             SAME),
            # the first seat clicked again: let go
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【离间】已选【闪】→ 甘宁：再点一名角色", active="lijian", cards=["闪♥2"], skill="lijian", by=True, targets=["AI3"],
               clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI3"])),
            # another seat in its place
            (lambda m, c: presenter.click_seat(m, c, "AI2"),
             None,
             S("【离间】已选【闪】→ 甘宁、张飞", active="lijian", cards=["闪♥2"], skill="lijian", by=True,
               targets=["AI3", "AI2"], clickable=["闪♥2", "赤兔♥5", "桃♥Q", "八卦阵♣2", "雷杀♣5", "桃♦Q"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI3", "AI2"],
               answer=A("skill:lijian:card:hearts_2_standard_1:AI3:AI2"))),
            # what 使用 answers then
            (lambda m, c: presenter.use(m, c),
             A("skill:lijian:card:hearts_2_standard_1:AI3:AI2"),
             SAME),
        ])

    def test_the_skill_of_a_weapon_takes_two_cards_as_one(self):
        """丈八蛇矛 takes two cards of the hand as one 杀: both are clicked before the seat."""
        self.walk(self.guanyu_spear, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"])),
            # the button of the weapon's skill
            (lambda m, c: presenter.click_skill(m, c, "serpent_spear"),
             None,
             S("【丈八蛇矛】点两张手牌，再点要指定的角色", active="serpent_spear", skill="serpent_spear", by=True,
               clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"])),
            # one card
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("【丈八蛇矛】已选【桃】：再点一张手牌和它一起用", active="serpent_spear", cards=["桃♦Q"], skill="serpent_spear", by=True,
               clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"])),
            # a seat before the second card: nothing
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             SAME),
            # the second card joins the first
            (lambda m, c: presenter.click_card(m, c, card(m, "杀", "clubs", "10")["id"]),
             None,
             S("【丈八蛇矛】已选【桃】【杀】：点要指定的角色", active="serpent_spear", cards=["桃♦Q", "杀♣10"],
               skill="serpent_spear", by=True, clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"], targetable=["AI1"])),
            # 使用 before the seat: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【丈八蛇矛】已选【桃】【杀】→ 张飞", active="serpent_spear", cards=["桃♦Q", "杀♣10"], skill="serpent_spear",
               by=True, targets=["AI1"], clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"], targetable=["AI1"],
               targeted=["AI1"],
               answer=A("skill:serpent_spear:card:clubs_10_standard_1:card:diamonds_Q_standard_1:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:serpent_spear:card:clubs_10_standard_1:card:diamonds_Q_standard_1:AI1"),
             SAME),
            # one of the two cards clicked again: it comes up, the weapon's skill stays
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("【丈八蛇矛】已选【杀】：再点一张手牌和它一起用", active="serpent_spear", cards=["杀♣10"], skill="serpent_spear",
               by=True, clickable=["杀♣3", "杀♣10", "杀♦9", "桃♦Q", "杀♦K"])),   # the 军争 deck: probed again (2026-12-23)
        ])

    def test_a_prompt_that_asks_whether_to_use_a_skill_is_answered_by_the_skill_button(self):
        """观星 asks whether it is used: the yes starts down, 使用 answers it and 取消 declines -- and the skill's own
        button says yes the moment it is clicked, for a prompt that takes one answer is answered by the click
        (2026-12-20, the user's word: 技能选项点击即生效，不应该有额外的点确定流程; until then the button took the yes
        up and put it down, and the key sent it)."""
        self.walk(self.guanxing, [
            # nothing chosen on purpose: the yes is down, and no button stands on the line
            (lambda m, c: None,
             None,
             S("观星　可查看牌堆顶至多五张牌，并选择牌堆顶顺序。", active="guanxing", options=["yes"], default="yes", answer=K(["yes"]))),
            # the button of 观星: yes, answered at once
            (lambda m, c: presenter.click_skill(m, c, "guanxing"),
             K(["yes"]),
             SAME),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             K(["yes"]),
             SAME),
            # 取消 declines
            (lambda m, c: presenter.cancel(m, c),
             K(["pass"]),
             SAME),
            # the button again: yes at once, the page's own choice still
            (lambda m, c: presenter.click_skill(m, c, "guanxing"),
             K(["yes"]),
             SAME),
        ])
        # a chip that is not on does nothing
        self.assertIsNone(presenter.click_skill(self.guanxing, presenter.Choice(), "kongcheng"))

    def test_an_answer_of_a_prompt_that_is_a_skill_is_chosen_by_the_skill_button(self):
        """曹操 is asked for 闪: 发动护驾 is an answer of the prompt, the skill's button is the way to choose it, and
        the click is the answer (2026-12-20: a prompt that takes one answer)."""
        self.walk(self.caocao_flash, [
            # asked for 闪: 护驾 is on and lit, and its answer is no button on the line
            (lambda m, c: None,
             None,
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", clickable=["闪♥2"], dim=["桃♥Q", "桃♦Q"])),
            # the button of 护驾: its answer, at once (no button on the line stands for it)
            (lambda m, c: presenter.click_skill(m, c, "hujia"),
             K(["hujia"]),
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", options=["hujia"], clickable=["闪♥2"], dim=["桃♥Q", "桃♦Q"],
               answer=K(["hujia"]))),
            # 取消 puts the answer back first: nothing is chosen and nothing is sent
            (lambda m, c: presenter.cancel(m, c),
             None,
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", clickable=["闪♥2"], dim=["桃♥Q", "桃♦Q"])),
            # 奸雄 is off: its button does nothing
            (lambda m, c: presenter.click_skill(m, c, "jianxiong"),
             None,
             SAME),
        ])

    def test_when_a_skills_answers_are_cards_of_the_hand_they_are_clicked_in_the_hand(self):
        """甄姬 is asked for 闪 with a black card in her hand: 倾国 is lit, and its cards are clicked in the
            hand."""
        self.walk(self.zhenji_flash, [
            # 倾国 is lit: its answers are cards of the hand
            (lambda m, c: None,
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", clickable=["铁索连环♠J", "雷杀♠8"], dim=["桃♥6"])),
            # its button does nothing: the cards are clicked in the hand
            (lambda m, c: presenter.click_skill(m, c, "qingguo"),
             None,
             SAME),
            # a black card, as a 闪 by 倾国
            (lambda m, c: presenter.click_card(m, c, card(m, "雷杀")["id"]),
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", options=["qingguo:card:spades_8_contention_1"],
               clickable=["铁索连环♠J", "雷杀♠8"], dim=["桃♥6"], answer=K(["qingguo:card:spades_8_contention_1"]))),
            # the other black card, in place of it
            (lambda m, c: presenter.click_card(m, c, card(m, "铁索连环")["id"]),
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", options=["qingguo:card:spades_J_contention_1"],
               clickable=["铁索连环♠J", "雷杀♠8"], dim=["桃♥6"], answer=K(["qingguo:card:spades_J_contention_1"]))),   # the 军争 deck: probed again (2026-12-23)
        ])

    def test_a_locked_skill_is_a_tag_and_a_lord_skill_is_one_while_I_am_not_the_lord(self):
        """The region has one entry for each skill of my hero, in the hero's order.  A skill that is always in effect
        is a tag; so is a lord skill while I am not the lord; any other is a button, on when it can be used now.
        Which skills are locked is the data's: of the standard game the six whose text says so, and 咆哮, in which
        nothing is ever chosen; of the wild kingdom (2026-12-11) every skill the data says is of the kind ``locked``."""
        locked = [skill for skill in hero_data.SKILLS if skill.locked]
        self.assertEqual([skill.name for skill in locked][:7], ["咆哮", "空城", "马术", "奇才", "救援", "谦逊", "无双"])
        self.assertEqual(len(locked), 38)                        # the seven of the standard game, twenty-six of the
        # wild kingdom's six packs, the four locked of the pack L00's thirteen (深鳞, 金属, 影盾, 妖精), and 跋扈 -- the
        # 斗地主 landlord's, locked like 咆哮 (收获 stopped being locked 2026-12-17)
        standard = [skill for skill in locked if skill.hero_id in {hero.hero_id for hero in hero_data.STANDARD_HEROES}]
        self.assertEqual([skill.skill_id for skill in standard if "锁定效果" not in skill.description],
                         ["zhangfei.paoxiao"])   # nothing in it is ever chosen
        self.assertTrue(all(skill.kind == "locked" for skill in locked if skill not in standard))
        self.assertTrue(all(skill_view(skill.skill_id, self.theme)["locked"] for skill in locked))
        self.assertFalse(any(skill_view(skill.skill_id, self.theme)["locked"] for skill in hero_data.SKILLS if not skill.locked))
        self.assertEqual([skill["locked"] for skill in hero_view("zhangfei", self.theme)["skills"]], [True])
        entry = presenter.plan(self.zhangfei, presenter.Choice())["skills"][0]
        self.assertEqual(entry,
                         {
                             "id": "paoxiao",
                             "name": "咆哮",
                             "text": "出牌阶段使用杀没有次数限制；距离、目标和其他限制不变。",
                             "lord": False,
                             "locked": True,
                             "kind": "tag",
                             "on": False,
                             "active": False,
                             "option": None,
                             "hint": "",
                             "tip": "【咆哮】出牌阶段使用杀没有次数限制；距离、目标和其他限制不变。",
                             "spent": False,
                             "tag": "锁定技",                   # the word the page writes after the name (2026-12-11)
                             "sk_kind": "common",               # what the data says it is: a border colour says it (2026-12-18)
                             "gained": False,
                         })
        # 张飞: 咆哮 is always in effect, so a tag
        self.assertEqual(region_of(self.zhangfei), [("paoxiao", "tag", False, False, None, "")])
        # 刘备 as the lord: both are buttons and both are on
        self.assertEqual(region_of(self.liubei_lord),
                         [("rende", "button", True, False, None, "点要指定的角色"), ("jijiang", "button", True, False, None, "点要指定的角色")])
        # 刘备 as a rebel: 激将 is a tag there
        self.assertEqual(region_of(self.liubei_rebel),
                         [("rende", "button", True, False, None, "点要指定的角色"), ("jijiang", "tag", False, False, None, "")])
        # 孙权 as the lord: 救援 is locked, a tag even for the lord
        self.assertEqual(region_of(self.sunquan_lord),
                         [("zhiheng", "button", True, False, None, "制衡：选择要弃置的牌"), ("jiuyuan", "tag", False, False, None, "")])
        # 诸葛亮 in the play phase: 观星 is a button that is off (nothing to do with it there)
        self.assertEqual(region_of(self.zhugeliang_play),
                         [("guanxing", "button", False, False, None, ""), ("kongcheng", "tag", False, False, None, "")])
        # what 观星 goes on to ask: the button is lit and cannot be clicked
        self.assertEqual(region_of(self.guanxing_order),
                         [("guanxing", "button", False, True, None, ""), ("kongcheng", "tag", False, False, None, "")])
        # 奸雄's own prompt is answered by the card it takes: the button is lit and off
        self.assertEqual(region_of(self.jianxiong), [("jianxiong", "button", False, True, None, ""), ("hujia", "button", False, False, None, "")])
        # 制衡's own prompt: lit and off
        self.assertEqual(region_of(self.zhiheng_cards), [("zhiheng", "button", False, True, None, ""), ("jiuyuan", "tag", False, False, None, "")])

    def test_the_region_stands_while_nothing_is_asked_and_holds_the_skill_of_my_weapon(self):
        """While another seat plays, while the page watches and after the game the region is still there, every button
        off; the skill of a weapon I have equipped is in it after the hero's own, named as the card is."""
        self.assertEqual([region_of(self.made[name]) for name in ("opening", "spectate", "result")],
                         [
                             [("qixi", "button", False, False, None, "")],
                             [("guanxing", "button", False, False, None, ""), ("kongcheng", "tag", False, False, None, "")],
                             [("guanxing", "button", False, False, None, ""), ("kongcheng", "tag", False, False, None, "")]
                         ])   # the 军争 deck: the made games seat different heroes now (2026-12-23)
        region = presenter.plan(self.guanyu_spear, presenter.Choice())["skills"]
        weapon, held = region[1], me(self.guanyu_spear)["slots"][0]["card"]      # 丈八蛇矛, in the slot of the weapon
        self.assertEqual([entry["id"] for entry in region], ["wusheng", "serpent_spear"])
        self.assertEqual((held["name"], weapon["name"], weapon["text"] == held["text"], weapon["lord"], weapon["locked"], weapon["kind"]),
                         ("丈八蛇矛", "丈八蛇矛", True, False, False, "button"))
        self.assertEqual(weapon["tip"], "【丈八蛇矛】范围3；需要使用或打出【杀】时，可用两张手牌当一张【杀】。\n点两张手牌，再点要指定的角色")

    def test_what_is_written_beside_the_picture_of_a_card(self):
        """What is written beside the picture of a card among a prompt's answers: what is done with the card, without
        the card's own name where the label only repeats it; another card's name stays (武圣当【杀】)."""
        for label, name, words in [
               ("打出【闪】（diamonds:5）", "闪", "打出"),
               ("杀 clubs:10", "杀", ""),
               ("下一张牌堆顶：杀 clubs:3", "杀", "下一张牌堆顶"),
               ("武圣当【杀】（hearts:K）", "赤兔", "武圣当【杀】"),
               ("发动护驾", None, "发动护驾"),
               ("桃（hearts:3）", "桃", ""),
               ("弃置【八卦阵】", "八卦阵", "弃置"),
               ("使用【过河拆桥】（clubs:3）", "过河拆桥", "使用"),
               ("杀 clubs:10", None, ""),
               ("弃置手牌（杀 clubs:10）", "桃", "弃置手牌"),
               ("提供手牌【杀】（clubs:10）", "借刀杀人", "提供手牌【杀】"),
        ]:
            with self.subTest(label=label, card=name):
                self.assertEqual(option_words(label, {"name": name} if name else None), words)
        order = self.guanxing_order
        self.assertEqual([option["label"] for option in order["request"]["options"]], ["将剩余牌按原顺序置于牌堆底", "下一张牌堆顶：五谷丰登 hearts:4", "下一张牌堆顶：乐不思蜀 hearts:6"])   # the 军争 deck
        # the answers that are cards are chosen in the tray and are no longer buttons with pictures on the line (2026-12-11)
        self.assertEqual([(button["id"], button["text"], bool(button["card"])) for button in presenter.plan(order, presenter.Choice())["buttons"]],
                         [("done", "将剩余牌按原顺序置于牌堆底", False)])

    def test_two_cards_that_are_used_as_one_are_found_in_either_order(self):
        """``offers`` and ``cards_after`` on a request made up to have the shape -- 丈八蛇矛 using two cards as one --
        since the games at hand never come to one with a card to spare; and what the plan makes of it."""
        theme = self.theme
        flash, kill, peach = (card_view(f"card:{which}", theme) for which in
                              ("diamonds_2_standard_1", "clubs_3_standard_1", "hearts_4_standard_1"))
        spear = {"id": "skill:serpent_spear:card:c1:card:c2:AI1", "label": "丈八蛇矛：两张手牌当杀", "card": None,
                 "skill": "serpent_spear", "skill_name": "丈八蛇矛", "skill_text": "", "targets": ["AI1"],
                 "target_names": ["黄盖"], "cost": [dict(flash, id="card:c1"), dict(kill, id="card:c2")], "choice": None}
        model = {"me": "P1", "result": None, "identities": False,
                 "seats": [{"id": "P1", "me": True, "role": None, "hero": {"name": "我", "skills": []}, "slots": []},
                           {"id": "AI1", "me": False, "role": None, "hero": {"name": "黄盖", "skills": []}, "slots": []}],
                 "hand": [dict(item, id=card_id, usable=True) for card_id, item in
                          (("card:c1", flash), ("card:c2", kill), ("card:c3", peach))],
                 "request": {"id": 7, "kind": PLAY, "seat": "P1", "prompt": "", "title": "", "message": "", "min": 1,
                             "max": 1, "options": [], "actions": [spear]}}
        request = model["request"]
        self.assertEqual([presenter.offers(request, cards) for cards in (["card:c1", "card:c2"], ["card:c1"], ["card:c2", "card:c1"])],
                         [[spear], [], [spear]])               # the two in either order, never one alone
        self.assertEqual([presenter.cards_after(request, cards, "card:c3") for cards in ([], ["card:c1"], ["card:c1", "card:c2"])],
                         [["card:c3"], ["card:c3"], ["card:c3"]])   # a third card takes the place of the pair
        self.walk(model, [
            # nothing can be clicked by way of the skill: a card is nothing without the other, so all three are dim
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", dim=["闪♦2", "过河拆桥♣3", "桃♥4"])),
        ])
    def test_a_prompt_is_answered_by_the_cards_of_its_hand_and_declined_by_取消(self):
        model, choice = self.made["prompt"], presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["context"], plan["word"], shown(plan), plan["useOn"], plan["decline"], plan["cancelOn"], plan["cancelTip"]),
                         ("闪响应　甘宁需要为【杀】打出第1张【闪】。", "使用", [], False, {"type": "choice", "ids": ["pass"]}, True, "放弃响应"))
        first, second = [card for card in model["hand"] if card["option"]][:2]
        self.assertIsNone(presenter.click_card(model, choice, first["id"]))
        self.assertEqual((choice.chosen, presenter.cards_down(model, choice), presenter.plan(model, choice)["answer"]),
                         ([first["option"]], [first["id"]], {"type": "choice", "ids": [first["option"]]}))
        presenter.click_card(model, choice, second["id"])                       # one answer: in place of the first
        self.assertEqual(choice.chosen, [second["option"]])
        self.assertIsNone(presenter.cancel(model, choice))                      # something was chosen: it is put back first
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["useOn"]), ([], False))
        self.assertEqual(presenter.cancel(model, choice), {"type": "choice", "ids": ["pass"]})
        # a prompt that takes several answers keeps what is down, in the order it went down
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=DUEL_SEED), presentation=True, pace=lambda kind: 1)
        transition, after = table.start(), 0
        while transition.request.kind != PLAY:
            after = game_view(table, self.theme, after=after)["seq"]
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        after = game_view(table, self.theme, after=after)["seq"]
        table.step(transition.request.id, {"type": "action", "id": "skill:zhiheng:choose"})
        model = game_view(table, self.theme, after=after)
        choice = presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((model["request"]["prompt"], model["request"]["min"], model["request"]["max"], plan["word"], shown(plan)),
                         ("zhiheng_cards", 1, 6, "弃置", []))                 # every answer is a card of the hand (the 军争 deck: 6 dealt)
        self.assertTrue(plan["context"].endswith("（可以多选：选好以后点「弃置」）"))
        self.assertEqual((plan["cancelOn"], plan["decline"]), (False, None))    # no way to decline the discard
        cards = [card for card in model["hand"] if card["option"]][:3]
        for card in cards:
            presenter.click_card(model, choice, card["id"])
        self.assertEqual((choice.chosen, presenter.use(model, choice)), ([card["option"] for card in cards], {"type": "choice", "ids": [card["option"] for card in cards]}))
        presenter.click_card(model, choice, cards[1]["id"])
        self.assertEqual(choice.chosen, [cards[0]["option"], cards[2]["option"]])
        self.assertIsNone(presenter.cancel(model, choice))
        self.assertEqual((choice.chosen, presenter.cancel(model, choice)), ([], None))
        self.assertEqual(presenter.cards_down(model, choice), [])
        discard = self.made["discard"]
        self.assertEqual((presenter.plan(discard, presenter.Choice())["word"], presenter.confirm_word(discard["request"])), ("弃置", "弃置"))

    def test_a_prompt_whose_answers_are_seats_is_answered_by_clicking_the_seats(self):
        """A prompt whose answers are seats is answered on the plates -- and where it takes one answer, by the click
        itself (2026-12-20, the user's word): the click is sent at once and nothing is confirmed after it.  One that
        takes several keeps what is down until its key: crafted here on the same prompt with a second seat."""
        model, choice = self.tuxi_targets, presenter.Choice()
        choice.sync(model)
        self.assertEqual([(option["id"], option["label"], option.get("seat")) for option in model["request"]["options"]],
                         [("target:AI1", "黄盖", "AI1")])
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["context"], plan["word"], shown(plan), plan["targetable"], plan["useOn"], plan["cancelOn"]),
                         ("突袭　先选择一至两名目标，再依次随机取得其手牌。", "确定", [], ["AI1"], False, False))
        self.assertEqual(presenter.click_seat(model, choice, "AI1"), K(["target:AI1"]))     # the click is the answer
        self.assertEqual(said(model, choice), S("突袭　先选择一至两名目标，再依次随机取得其手牌。", active="tuxi", options=["target:AI1"],
                                                 targetable=["AI1"], targeted=["AI1"], answer=K(["target:AI1"])))
        # the same prompt taking two (crafted): a click puts a seat down, the next one more, the first again lets it go
        several = dict(model, request=dict(model["request"], max=2, options=[
            model["request"]["options"][0], dict(model["request"]["options"][0], id="target:P1", label="诸葛亮", words="诸葛亮", seat="P1")]))
        choice = presenter.Choice()
        choice.sync(several)
        self.assertEqual((presenter.click_seat(several, choice, "AI1"), choice.chosen, presenter.plan(several, choice)["useOn"]),
                         (None, ["target:AI1"], True))
        self.assertEqual((presenter.click_seat(several, choice, "P1"), choice.chosen, presenter.plan(several, choice)["answer"]),
                         (None, ["target:AI1", "target:P1"], K(["target:AI1", "target:P1"])))
        self.assertEqual((presenter.click_seat(several, choice, "AI1"), presenter.plan(several, choice)["answer"]), (None, K(["target:P1"])))
        self.assertEqual(presenter.cancel(several, choice), None)                # nothing to put back and no way to decline: cleared
        self.assertEqual((choice.chosen, presenter.plan(several, choice)["answer"]), ([], None))
        # a prompt whose answers are words has a button on the line; one whose answers are cards has them in the tray
        # and none on the line (2026-12-11)
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="zhugeliang", seed=DUEL_SEED), presentation=True, pace=lambda kind: 1)
        transition, after = table.start(), 0
        while transition.request.prompt != "guanxing":
            after = game_view(table, self.theme, after=after)["seq"]
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        table.step(transition.request.id, {"type": "choice", "ids": ["yes"]})
        model = game_view(table, self.theme, after=after)
        choice = presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((model["request"]["prompt"], plan["word"], plan["cancelOn"], choice.chosen), ("guanxing_order", "确定", False, []))
        self.assertEqual([(bool(entry["card"]), entry["checked"]) for entry in plan["buttons"]], [(False, False)])
        done = model["request"]["options"][0]
        self.assertEqual(shown(plan), [(done["id"], done["label"], False)])
        self.assertEqual([plan["tray"]["layout"], said_tray(plan["tray"])[5][0][2]],
                         ["order", ((None, "五谷丰登♥4", ""), (None, "乐不思蜀♥6", ""))])   # the 军争 deck
        # an answer goes down by its id wherever the page shows it (``click_button``) and the key that confirms answers it
        take = self.harvest["request"]["options"][0]["id"]
        self.assertEqual(presenter.click_button(self.harvest, choice, take), K([take]))      # one card is all it asks: the click is the answer
        self.assertEqual((choice.chosen, presenter.use(self.harvest, choice), choice.default), ([take], K([take]), None))
        # more answers than the prompt takes: the one down longest gives way
        request = dict(self.made["discard"]["request"], max=2,
                       options=[dict(option, id=f"{index}") for index, option in enumerate(self.made["discard"]["request"]["options"][:3])])
        model = dict(self.made["discard"], request=request)
        choice = presenter.Choice()
        choice.sync(model)
        self.assertEqual((choice.chosen, choice.asked), ([], model["request"]["id"]))   # nothing is put down: not a question
        for index in range(3):
            self.assertIsNone(presenter.click_button(model, choice, str(index)))
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["answer"]), (["1", "2"], K(["1", "2"])))

    def test_what_the_key_that_confirms_says(self):
        play, flash, guanxing, tuxi = (self.guanyu["request"], self.made["prompt"]["request"], self.guanxing["request"], self.tuxi_targets["request"])
        self.assertEqual([presenter.confirm_word(request) for request in (play, flash, self.made["discard"]["request"], guanxing, tuxi)],
                         ["使用", "使用", "弃置", "确定", "确定"])
        yes = {"id": "yes", "label": "发动洛神", "category": "yes", "card": None}
        stop = {"id": "pass", "label": "停止", "category": "pass", "card": None}
        self.assertEqual(presenter.confirm_word(dict(flash, options=[stop, yes])), "确定")
        peach = {"id": "peach:card:x", "label": "桃", "category": "peach", "card": {"id": "card:x"}}
        self.assertEqual(presenter.confirm_word(dict(flash, options=[stop, peach])), "使用")
        self.assertEqual(presenter.decline_of(dict(flash, options=[stop, dict(stop, id="pass:again")])), None)   # two ways to decline: neither is 取消

    def test_nothing_is_asked_of_the_player(self):
        made = self.made
        opening, spectate, result = (presenter.plan(made[name], presenter.Choice()) for name in ("opening", "spectate", "result"))
        self.assertEqual([(plan["asked"], plan["use"], plan["cancel"], plan["end"], plan["skip"], plan["answer"], plan["buttons"]) for plan in (opening, spectate, result)],
                         [(False, False, False, False, False, None, []), (False, False, False, False, True, None, []),
                          (False, False, False, False, False, None, [])])
        self.assertEqual([plan["context"] for plan in (opening, spectate, result)],
                         ["周瑜　摸牌阶段：摸了3张牌", presenter.WATCHING, presenter.OVER])   # the opening is the draw cue (2026-12-18)
        self.assertEqual(presenter.plan({"request": None, "result": None}, presenter.Choice())["context"], presenter.WAITING)
        opening, choice = made["opening"], presenter.Choice()
        self.assertEqual((presenter.click_card(opening, choice, "card:x"), presenter.use(opening, choice),
                          presenter.cancel(opening, choice), presenter.click_seat(opening, choice, "AI1"),
                          presenter.click_skill(opening, choice, "qixi")), (None,) * 5)

    def test_what_is_chosen_belongs_to_the_request_it_was_chosen_for(self):
        model, choice = self.guanyu, presenter.Choice()
        choice.sync(model)
        kill = card(model, "杀")   # the 军争 deck: the 杀 of that hand is the hearts J
        presenter.click_card(model, choice, kill["id"])
        self.assertEqual(choice.asked, 11)     # the cue of the draw phase is the game's first request; the 军争 deck adds
                                       # the discard cue of that turn too (probed again 2026-12-23)
        choice.sync(dict(model))                                                   # the same request again: it stands
        self.assertEqual(choice.cards, [kill["id"]])
        choice.sync(self.made["opening"])                                          # a pause: nothing is kept
        self.assertEqual(choice.data(), dict(asked=None, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None,
                                             as_kind=None))   # the 王牌 kind menu of the 军争 round
        gone = dict(model, hand=[card for card in model["hand"] if card["id"] != kill["id"]])
        presenter.click_card(model, choice, kill["id"])
        self.assertEqual(presenter.plan(gone, choice)["context"], presenter.PLAYING)   # the model no longer has the card
        self.assertEqual((presenter.click_card(gone, choice, kill["id"]), choice.cards), (None, []))

    # -- the hint over the hand: what to do next, and under it what is chosen ---------------------------------------------

    def test_the_hint_over_the_hand_says_what_to_do_next_in_the_play_phase(self):
        """``hint`` and ``detail`` of a plan (the user's UI review of 2026-12-11: a short line by the state of the game, that
        one need not read the whole sentence to know what to do next; the sentence stays ``context``, the tool tip of the
        hint).  In the play phase: choose a card or a skill; a card that is for a seat asks for its target -- by its
        name as the rules bracket it, once (``HINT_CARD_SEATS``) --; with the seat chosen, what is chosen is the hint
        and the detail says to press 使用, or to change the seat while others could be chosen; a card that needs no
        seat asks for 使用 at once.  借刀杀人 names two seats: two are asked for, then one more, then 使用."""
        made_play = self.made["play"]   # its 决斗 can be for ['AI4', 'AI1', 'AI2']
        self.walk(made_play, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             ("请选择要使用的手牌或技能", "")),
            # a card that is for a seat
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             ("请选择【杀】的目标", "点要指定的角色")),
            # a seat it cannot be for: nothing
            (lambda m, c: presenter.click_seat(m, c, "nobody"),
             None,
             SAME),
            # the seat it can be for
            (lambda m, c: presenter.click_seat(m, c, "AI4"),
             None,
             ("已选【杀】→ 张飞", "点「使用」，或换一名角色")),
            # the seat clicked again: let go
            (lambda m, c: presenter.click_seat(m, c, "AI4"),
             None,
             ("请选择【杀】的目标", "点要指定的角色")),
            # the card clicked again: it comes up
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             ("请选择要使用的手牌或技能", "")),
            # a card that needs no seat
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             ("已选【桃】", "点「使用」")),
        ], as_said=hinted)   # the 军争 deck: probed again (2026-12-23)
        self.walk(borrow_offered(dict(FIVE, seed=20261205, identity="lord")), [   # the 军争 deck: the game of the walk above
            # the card: two seats are to be chosen
            (lambda m, c: presenter.click_card(m, c, "card:clubs_Q_standard_1"),
             None,
             ("请选择【借刀杀人】的目标", "点两名角色")),
            # who holds the weapon
            (lambda m, c: presenter.click_seat(m, c, "AI3"),
             None,
             ("已选【借刀杀人】→ 司马懿", "再点一名角色")),
            # and whom its 杀 is aimed at
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             ("已选【借刀杀人】→ 司马懿、黄盖", "点「使用」，或换一名角色")),
        ], as_said=hinted)

    def test_the_hint_of_a_skill_says_how_many_cards_and_seats_are_left_to_click(self):
        """A skill chosen by its button: the hint still asks for a card or a skill, and under it stands what is left to click
        for the skill (the ``hint`` of its entry in the region of skills); with a card down, the target of that card, by
        its name alone.  A skill that takes no card asks for its own target (``HINT_SKILL_SEATS``), and under it, once
        chosen, whom.  Of two cards used as one and of two seats: what is left after each."""
        self.walk(self.ganning, [
            # the button of 奇袭: its cards can be clicked, the others are dim
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             ("请选择要使用的手牌或技能", "【奇袭】点一张手牌，再点要指定的角色")),
            # a dim card: nothing
            (lambda m, c: presenter.click_card(m, c, card(m, "火攻")["id"]),
             None,
             SAME),
            # a black card
            (lambda m, c: presenter.click_card(m, c, card(m, "兵粮寸断")["id"]),
             None,
             ("请选择【兵粮寸断】的目标", "点要指定的角色")),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             ("已选【兵粮寸断】→ 黄盖", "点「使用」，或换一名角色")),
        # 仁德 takes a seat and no card (the 军争 deck: probed again 2026-12-23)
        ], as_said=hinted)
        # 仁德 takes a seat and no card
        self.walk(self.liubei, [
            (lambda m, c: presenter.click_skill(m, c, "rende"),
             None,
             ("请选择【仁德】的目标", "")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             ("请选择【仁德】的目标", "已选 黄盖")),
        ], as_said=hinted)
        # 离间 takes a card and two seats
        self.walk(self.diaochan, [
            (lambda m, c: presenter.click_skill(m, c, "lijian"),
             None,
             ("请选择要使用的手牌或技能", "【离间】点一张手牌，再点两名角色")),
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]),
             None,
             ("请选择【闪】的目标", "点两名角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             ("已选【闪】→ 吕蒙", "再点一名角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI3"),
             None,
             ("已选【闪】→ 吕蒙、甘宁", "点「使用」，或换一名角色")),
        ], as_said=hinted)
        # 丈八蛇矛 takes two cards as one
        self.walk(self.guanyu_spear, [
            (lambda m, c: presenter.click_skill(m, c, "serpent_spear"),
             None,
             ("请选择要使用的手牌或技能", "【丈八蛇矛】点两张手牌，再点要指定的角色")),
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             ("已选【桃】：再点一张手牌和它一起用", "")),
            (lambda m, c: presenter.click_card(m, c, card(m, "杀", "clubs", "10")["id"]),
             None,
             ("请选择【桃】【杀】的目标", "点要指定的角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             ("已选【桃】【杀】→ 张飞", "点「使用」，或换一名角色")),
        ], as_said=hinted)   # the 军争 deck: probed again (2026-12-23)

    def test_the_menu_of_kinds_stands_only_where_the_skill_itself_offers_several(self):
        """The menu of kinds (王牌, 2026-12-23) is the skill's question: where the skill turns the cards chosen into
        several kinds it stands, the card's own use among them; where the skill has the one conversion only, none
        stands -- the card is chosen for the conversion and the seats answer (2026-12-26, the user's word: 舞步选酒
        不问当作哪种牌；牌自身的用法不作选项，不用技能点它就是普通用法).  The models are a real stop of a game of
        美洛耶塔, its hand and its actions made to have the shapes."""
        model = first_stop(dict(DUEL, hero="meloetta", hero_pool="all"), PLAY)
        foes = [seat["id"] for seat in model["seats"] if not seat["me"] and seat["alive"]]
        jiu = dict(model["hand"][0], id="card:probe_jiu", kind="jiu", name="酒", category="basic",
                   suit="spades", rank="3", red=False)

        def an_action(id_, label, skill, choice, targets):
            return {"id": id_, "label": label, "card": dict(jiu), "skill": skill,
                    "skill_name": "舞步" if skill else None, "skill_text": "",
                    "targets": targets, "target_names": [], "cost": [], "choice": choice, "most": 1, "whole": False}

        def shaped(actions):
            return dict(model, hand=[jiu], request=dict(model["request"], actions=actions))

        duel = shaped([an_action("play:jiu:card:probe_jiu", "使用【酒】", None, None, []),
                       an_action("skill:wubu:duel:card:probe_jiu", "使用【决斗】", "wubu", "duel", foes)])
        choice = presenter.Choice()
        choice.sync(duel)
        presenter.click_skill(duel, choice, "wubu")
        self.assertIsNone(presenter.click_card(duel, choice, "card:probe_jiu"))
        view = presenter.plan(duel, choice)
        self.assertEqual([entry["id"] for entry in view["buttons"] if entry["id"].startswith("as_kind:")], [])
        self.assertEqual(view["targetable"], foes)
        presenter.click_seat(duel, choice, foes[0])
        self.assertEqual(presenter.use(duel, choice), {"type": "action", "id": "skill:wubu:duel:card:probe_jiu"})
        two = shaped([an_action("play:jiu:card:probe_jiu", "使用【酒】", None, None, []),
                      an_action("skill:wubu:duel:card:probe_jiu", "使用【决斗】", "wubu", "duel", foes),
                      an_action("skill:wubu:sha:card:probe_jiu", "使用【杀】", "wubu", "sha", foes)])
        choice = presenter.Choice()
        choice.sync(two)
        presenter.click_skill(two, choice, "wubu")
        self.assertIsNone(presenter.click_card(two, choice, "card:probe_jiu"))
        view = presenter.plan(two, choice)
        self.assertEqual([entry["id"] for entry in view["buttons"]],
                         ["as_kind:sha", "as_kind:jiu", "as_kind:duel"])   # the card's own use among them
        self.assertEqual((view["useOn"], view["targetable"], view["answer"]), (False, [], None))

    def test_the_ways_no_seat_tells_apart_have_their_menu(self):
        """A weather's or a terrain's use and its 重铸 (2026-12-27, the user's word: 所有环境牌均可重铸) are two plain
        actions and neither names a seat: the menu of them stands, 点哪个算哪个, and the click that picks a whole one
        sends it (the 桃 and the 酒 of the as_kind branch).  Where a seat tells the ways apart -- a hazard's or an
        aura's recast, the 铁索连环's -- no menu stands: 使用 with nothing chosen is the recast."""
        model = first_stop(dict(DUEL, hero="meloetta", hero_pool="all"), PLAY)
        card = dict(model["hand"][0], id="card:probe_terrain", kind="psychic_terrain", name="精神场地",
                    category="environment", suit="hearts", rank="8", red=True)

        def an_action(id_, label, choice, targets=()):
            return {"id": id_, "label": label, "card": dict(card), "skill": None, "skill_name": None,
                    "skill_text": "", "targets": list(targets), "target_names": [], "cost": [], "choice": choice,
                    "most": 1, "whole": False}

        terrain = dict(model, hand=[card], request=dict(model["request"], actions=[
            an_action("play:psychic_terrain:card:probe_terrain", "使用【精神场地】", None),
            an_action("recast:card:probe_terrain", "重铸【精神场地】", "recast")]))
        choice = presenter.Choice()
        choice.sync(terrain)
        self.assertIsNone(presenter.click_card(terrain, choice, "card:probe_terrain"))
        view = presenter.plan(terrain, choice)
        self.assertEqual([entry["id"] for entry in view["buttons"]], ["as_kind:psychic_terrain", "as_kind:recast"])
        self.assertEqual((view["useOn"], view["answer"], view["targetable"]), (False, None, []))
        self.assertEqual(presenter.click_button(terrain, choice, "as_kind:recast"),
                         {"type": "action", "id": "recast:card:probe_terrain"})          # the recast is whole: the click sends it
        choice = presenter.Choice()
        choice.sync(terrain)
        presenter.click_card(terrain, choice, "card:probe_terrain")
        self.assertEqual(presenter.click_button(terrain, choice, "as_kind:psychic_terrain"),
                         {"type": "action", "id": "play:psychic_terrain:card:probe_terrain"})
        rock = dict(model, hand=[card], request=dict(model["request"], actions=[
            an_action("play:stealth_rock:card:probe_terrain:P2", "使用【隐形岩】", None, targets=["P2"]),
            an_action("recast:card:probe_terrain", "重铸【隐形岩】", "recast")]))
        choice = presenter.Choice()
        choice.sync(rock)
        presenter.click_card(rock, choice, "card:probe_terrain")
        view = presenter.plan(rock, choice)
        self.assertEqual([entry["id"] for entry in view["buttons"] if entry["id"].startswith("as_kind:")], [])
        self.assertEqual(presenter.use(rock, choice), {"type": "action", "id": "recast:card:probe_terrain"})

    def test_the_hint_of_a_prompt_is_what_it_asks_and_under_it_what_it_says_of_it(self):
        """A prompt: the hint is its title and under it its message -- the rules' own words --, with how many answers it
        takes where it takes several; the whole sentence is the two of them.  Where nothing is asked of the player: whose
        pause it is and in which phase, and under it the word of the stage; watching and the end say so; before anything and
        after everything, 等待中…"""
        made = self.made

        def hinted_of(model: dict) -> tuple:
            return hinted(model, presenter.Choice())

        asked = [made["prompt"], made["discard"], self.guanxing, self.guanxing_order, self.tuxi_targets, self.zhiheng_cards,
                 self.harvest, made["wild"], self.jianxiong]
        self.assertEqual([hinted_of(model) for model in asked], [
            ("闪响应", "甘宁需要为【杀】打出第1张【闪】。"),
            ("弃牌阶段", "手牌上限5张；当前6张，还需弃置1张。"),   # the 军争 deck
            ("观星", "可查看牌堆顶至多五张牌，并选择牌堆顶顺序。"),
            ("观星排序", "逐张选择要置于牌堆顶的顺序；完成后剩余牌按原顺序置底。"),
            ("突袭", "先选择一至两名目标，再依次随机取得其手牌。"),
            ("制衡", "选择一张或多张手牌与／或装备弃置。（可以多选：选好以后点「弃置」）"),
            ("五谷丰登", "请选择一张展示牌；此效果不能主动放弃。"),
            ("耐力", "将受到1点伤害，可以弃置1张【泥】防止之。"),
            ("奸雄", "牌造成伤害且曹操存活，可取得仍在结算中的伤害牌。")])
        for model in asked:
            plan = presenter.plan(model, presenter.Choice())
            self.assertEqual(plan["context"], plan["hint"] + "　" + plan["detail"], model["request"]["prompt"])
        # a prompt with a title and nothing said of it; one with a message only, that takes several answers
        title_only = dict(made["prompt"], request=dict(made["prompt"]["request"], message=""))
        message_only = dict(self.zhiheng_cards, request=dict(self.zhiheng_cards["request"], title=""))
        self.assertEqual([hinted_of(model) for model in (title_only, message_only)],
                         [("闪响应", ""), ("选择一张或多张手牌与／或装备弃置。", "（可以多选：选好以后点「弃置」）")])
        self.assertEqual([presenter.plan(model, presenter.Choice())["context"] for model in (title_only, message_only)],
                         ["闪响应", "选择一张或多张手牌与／或装备弃置。（可以多选：选好以后点「弃置」）"])
        # where nothing is asked of the player
        plans = [presenter.plan(model, presenter.Choice()) for model in (made["opening"], made["spectate"], made["result"], {"request": None, "result": None})]
        self.assertEqual([(plan["hint"], plan["detail"]) for plan in plans],
                         [("周瑜的摸牌阶段", "摸了3张牌"), (presenter.WATCHING, ""), (presenter.OVER, ""), (presenter.WAITING, "")])
        self.assertEqual([plan["context"] for plan in plans],
                         ["周瑜　摸牌阶段：摸了3张牌", presenter.WATCHING, presenter.OVER, presenter.WAITING])

    # -- the tray: a prompt about cards is answered in a box over the table ------------------------------------------------

    def tray_shown(self, model: dict, choice=None) -> tuple | None:
        """The tray of the plan for ``model`` as ``said_tray`` writes it (``choice`` is put in step with the model)."""
        choice = choice if choice is not None else presenter.Choice()
        choice.sync(model)
        return said_tray(presenter.plan(model, choice)["tray"])

    def test_a_prompt_that_is_about_cards_that_are_not_all_my_own_is_answered_in_a_tray_and_its_cards_are_not_buttons_on_the_line(self):
        """``tray_of``: a prompt about cards opens a tray where it offers, or showed whole, a card that is not the person's own
        (2026-12-12, the user's sixth list, item 2: until then every prompt about cards opened one, and it showed the hand a
        second time -- where every card is the person's own there is none, ``test_a_prompt_whose_cards_are_all_my_own_…``).
        五谷丰登 is answered among cards to pick (``pick``): every card it revealed, one taken already dimmed.  观星 is arranged
        in two rows (``order``); 过河拆桥 and 顺手牵羊 pick among the slots of a seat (``areas``) -- 手牌, 武器, 防具, the two
        horses and 判定区 -- with what each holds, a slot that holds nothing not to be chosen.  A prompt answered with seats,
        with a skill's button or with yes has no tray, nor have the play phase, a pause and the end.  The cards a tray shows
        are chosen there and are no longer buttons on the line under the hand (2026-12-11)."""
        self.assertEqual([self.tray_shown(model) for model in (self.harvest,)], [
            ("pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", 1, 1,
             (("shown", "展示牌", ((None, "顺手牵羊♠4", "f"), ("take:card:clubs_K_standard_2", "无懈可击♣K", ""),
                                   ("take:card:diamonds_4_standard_2", "顺手牵羊♦4", ""), ("take:card:hearts_8_standard_1", "桃♥8", ""),
                                   ("take:card:clubs_8_standard_2", "杀♣8", ""))),))])   # the 军争 deck: probed again (2026-12-23)
        # 过河拆桥's settlement is one 段 (2026-12-22): its area place is answered in the slots of the seat, and
        # where the area has several to take the card place follows in the pick.  The 段's max counts both places.
        self.assertEqual([self.tray_shown(model) for model in (self.guanxing_order, self.area_hand, self.area_full)], [
            ("order", "观星排序", "逐张选择要置于牌堆顶的顺序；完成后剩余牌按原顺序置底。", 1, 1,
             (("top", "牌堆顶", ((None, "五谷丰登♥4", ""), (None, "乐不思蜀♥6", ""))), ("bottom", "牌堆底", ()))),
            ("areas", "过河拆桥", "选择夏侯惇的一个有牌区域。", 1, 1,
             (("areas", "", (("hand", "×3", ""), (None, "[武器]", "f"), (None, "[防具]", "f"), (None, "[+1 马]", "f"),
                             (None, "[-1 马]", "f"), (None, "[判定区]", "f"))),)),
            ("areas", "过河拆桥", "选择周瑜的一个有牌区域。", 1, 2,
             (("areas", "", (("hand", "×2", ""), ("equipment", "青釭剑♠6", ""), ("equipment", "[防具]", "f"),
                             ("equipment", "骅骝♦K", ""), ("equipment", "[-1 马]", "f"), (None, "[判定区]", "f"))),))])   # an empty slot of an area that has cards: not to be chosen (the 军争 deck, 2026-12-23)
        # every card of these is the person's own: no tray, the hand answers
        self.assertEqual([self.tray_shown(model) for model in (self.made["prompt"], self.made["discard"], self.zhiheng_cards, self.caocao_flash)],
                         [None] * 4)
        self.assertEqual([presenter.tray_of(model, presenter.Choice()) for model in (self.guanyu, self.tuxi_targets, self.guanxing)], [None, None, None])
        self.assertEqual([presenter.plan(model, presenter.Choice())["tray"] for model in (self.made["opening"], self.made["spectate"], self.made["result"], {"request": None, "result": None})],
                         [None, None, None, None])
        # what the tray shows is chosen there: nothing of it is a button on the line; the other answers still are
        self.assertEqual([[button["id"] for button in presenter.plan(model, presenter.Choice())["buttons"]]
                          for model in (self.harvest, self.area_full)], [[], []])
        self.assertEqual([(button["id"], button["text"], button["card"]) for button in presenter.plan(self.guanxing_order, presenter.Choice())["buttons"]],
                         [("done", "将剩余牌按原顺序置于牌堆底", None)])
        self.assertEqual([(button["id"], bool(button["card"])) for button in presenter.plan(self.caocao_flash, presenter.Choice())["buttons"]], [])
        # the model says what the rules sent with the request: the cards 观星 looked at, as cards, and what is on top already
        table, first = stopped(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing_order")
        kill, flash = [card["id"] for card in first["request"]["pool"]]
        self.assertEqual((first["request"]["pool"], first["request"]["context"]), ([card_view(kill, self.theme), card_view(flash, self.theme)],
                                                                                   {"pool": [kill, flash], "top": []}))
        for answer in ("top:" + kill, "done"):
            table.step(table.pending.id, K([answer]))
        bottom = game_view(table, self.theme, after=first["seq"])
        # at the order of the bottom the pool is still everything that was looked at, and the top says what is on it already
        self.assertEqual((bottom["request"]["prompt"], bottom["request"]["pool"], bottom["request"]["context"]),
                         ("guanxing_bottom_order", [card_view(kill, self.theme), card_view(flash, self.theme)], {"pool": [kill, flash], "top": [kill]}))
        self.assertEqual(self.area_full["request"]["context"]["target_id"], "AI2")     # the seat the tray reads

    def test_a_prompt_whose_cards_are_all_my_own_is_answered_in_the_hand_and_opens_no_tray(self):
        """The user's sixth list (2026-12-12), item 2: “当仅需要使用/打出/弃置自己的牌而选择时，无须显示操作panel，可直接操作自己的手牌即可”.
        A prompt whose every card is the person's own has no tray: a response (闪), 弃牌, a cost (制衡) and a window of 无懈可击 are
        answered in the hand -- the cards that answer can be clicked and those that cannot are dimmed (until that day a tray opened
        for each of them, with the hand in it a second time, and nothing in the hand was dimmed) -- and their answers are no
        buttons on the line.  A card of mine that is not in the hand is not dimmed with the rest: it stands in the row of the hand
        on loan (the test after the next one)."""
        made, flash, discard = self.made, self.made["prompt"], self.made["discard"]
        for model in (flash, discard, self.zhiheng_cards, self.caocao_flash, self.wuxie):
            plan = presenter.plan(model, presenter.Choice())
            self.assertEqual((plan["tray"], plan["buttons"]), (None, []), model["request"]["prompt"])
        self.assertEqual([said(model, presenter.Choice())[3:5] for model in (flash, discard, self.zhiheng_cards, self.caocao_flash, self.wuxie)], [
            (("闪♦8", "闪♦4"), ("火攻♥2",)),                             # the 军争 deck: probed again (2026-12-23)
            (("借刀杀人♣K", "闪♦4", "闪♥Q", "桃♥3", "闪♥2", "闪♥2"), ()),   # in the order the prompt offers them
            (("闪♥K", "闪♦10", "杀♠8", "绝影♠5@装备"), ()),               # the hand answers, and my 绝影 on loan with it
            (("闪♥2",), ("桃♥Q", "桃♦Q")),                              # the cards that cannot answer are dimmed
            (("无懈可击♣Q",), ("乐不思蜀♣6", "闪♦J"))])                   # a window of 无懈可击: 无懈可击 alone answers (the pool of 110)
        self.assertEqual((self.wuxie["request"]["prompt"], self.wuxie["request"]["title"], said(self.wuxie, presenter.Choice())[0],
                          presenter.plan(self.wuxie, presenter.Choice())["cancelTip"]),
                         ("nullification", "无懈窗口", "无懈窗口　【五谷丰登】对索罗亚克的效果。", "不使用无懈"))   # the pool of 110 (2026-12-24)


    def test_in_the_tray_that_picks_a_click_answers_where_one_card_is_asked_and_leaves_a_dim_card_alone(self):
        """``click_tray`` in the tray that picks: where one card is all the rules ask for, the click is the confirm itself
        (2026-12-13, the user's seventh list) -- it answers, and what it answers is what the key that confirms would send.
        A card that cannot answer is dimmed and a click on it comes to nothing, as has a zone the tray does not hold or a
        place beyond its last thing.  取消 puts back what the tray chose; where nothing is asked of the player a click
        comes to nothing.  (Until 2026-12-12 the hand was picked in the tray too: a prompt whose cards are all the
        person's own is answered in the hand, ``test_in_the_hand_that_answers_a_click_…``.)"""
        choice = presenter.Choice()
        choice.sync(self.harvest)
        # where nothing is to be clicked: a zone the tray does not hold, a place beyond its last thing
        self.assertEqual([presenter.click_tray(self.harvest, choice, zone, index) for zone, index in (("hand", 0), ("shown", 7), ("shown", -1))],
                         [None] * 3)
        self.assertEqual(choice.chosen, [])
        take = self.harvest["request"]["options"][0]["id"]
        self.assertEqual(presenter.click_tray(self.harvest, choice, "shown", 1),      # the one that answers: the click is the confirm
                         {"type": "choice", "ids": [take]})   # (the 军争 deck: the taken card stands first, dim)
        self.assertEqual((choice.chosen, presenter.use(self.harvest, choice), self.tray_shown(self.harvest, choice)[5][0][2]),
                         ([take], {"type": "choice", "ids": [take]},
                          ((None, "顺手牵羊♠4", "f"), (take, "无懈可击♣K", "n"), ("take:card:diamonds_4_standard_2", "顺手牵羊♦4", ""),
                           ("take:card:hearts_8_standard_1", "桃♥8", ""), ("take:card:clubs_8_standard_2", "杀♣8", ""))))   # the 军争 deck
        self.assertIsNone(presenter.cancel(self.harvest, choice))      # 取消 puts back what the tray chose
        self.assertEqual((choice.chosen, presenter.use(self.harvest, choice)), ([], None))
        # nothing is asked of the player: a click in a tray comes to nothing
        self.assertEqual([presenter.click_tray(self.made["opening"], choice, zone, index) for zone, index in (("hand", 0), ("top", 0))],
                         [None, None])

    def test_the_settlement_of_dismantle_is_sent_by_the_last_pick(self) -> None:
        """The settlement of a 过河拆桥 (or a 顺手牵羊) is one 段 whose every place is the trick's own pick, and what
        its last pick completes is sent at once (2026-12-22, the user's word: 在选择目标的牌后不需要点确定，直接生效;
        取消 would mean nothing, the trick being already on the table).  A hidden hand is drawn by lot where the area
        is picked: the area alone is the whole asking.  The card clicked in an area of several goes down in the card
        place with the area (2026-12-26, the user's word: 选择拆对方装备卡时直接拆掉，不弹第二个窗再选一次同一张牌):
        one click is the whole settlement."""
        model, choice = self.area_hand, presenter.Choice()
        choice.sync(model)
        self.assertEqual((model["request"]["min"], model["request"]["max"]), (1, 1))
        self.assertEqual(presenter.click_tray(model, choice, "areas", 0),
                         {"type": "choice", "ids": ["hand"]})             # the hidden hand: the area alone is the asking
        model, choice = self.area_full, presenter.Choice()
        choice.sync(model)
        self.assertEqual((model["request"]["min"], model["request"]["max"]), (1, 2))
        tray = presenter.tray_of(model, choice)
        zone = tray["zones"][0]
        weapon = next(item for item in zone["items"]
                      if (item.get("card") or {}).get("id") == "card:spades_6_standard_2")
        self.assertEqual(presenter.click_tray(model, choice, zone["id"], zone["items"].index(weapon)),
                         {"type": "choice", "ids": ["equipment", "card:card:spades_6_standard_2"]})
        self.assertEqual(presenter.plan(model, choice)["queue"], [])      # no follow step: the card went down with the area

    def test_a_trick_that_names_every_seat_its_for_is_chosen_by_the_click_and_sent_by_使用(self) -> None:
        """万箭齐发, 南蛮入侵, 桃园结义 and 五谷丰登 name every seat they are for by rule: no target is chosen for them (2026-12-22,
        the user's word: 默认全目标的锦囊不要求选择目标).  Until 2026-12-25 the click played them at once; the user's word of that
        day (当前aoe锦囊，点击牌后，直接就使用了，缺少了点确定的流程): the card clicked is down and 「使用」 sends it, as for any other
        card, and the model no longer says ``whole`` of an action -- one written before that day, which still does, is read the
        same way."""
        theme = self.theme
        model = copy.deepcopy(self.made["play"])
        card_id = model["hand"][0]["id"]
        name = model["hand"][0]["name"]
        model["request"] = dict(model["request"], actions=[{
            "id": f"play:arrows:{card_id}", "label": "使用【万箭齐发】", "card": presenter.card_view(card_id, theme),
            "skill": None, "skill_name": None, "skill_text": "", "targets": [], "target_names": [], "cost": [],
            "choice": None, "most": 1}])
        answer = A(f"play:arrows:{card_id}")
        choice = presenter.Choice()
        choice.sync(model)
        self.assertIsNone(presenter.plan(model, choice)["answer"])
        self.assertIsNone(presenter.click_card(model, choice, card_id))     # nothing is played at the click: the card is down
        self.assertEqual((choice.cards, choice.targets), ([card_id], []))
        view = presenter.plan(model, choice)
        self.assertEqual((view["useOn"], view["use"], view["word"], view["answer"], view["targetable"], view["useTip"]),
                         (True, True, "使用", answer, [], "使用【万箭齐发】"))
        self.assertEqual((view["context"], view["hint"], view["detail"]), (f"已选【{name}】：点「使用」", f"已选【{name}】", "点「使用」"))
        self.assertEqual(presenter.use(model, choice), answer)              # the key that confirms sends it
        self.assertIsNone(presenter.click_card(model, choice, card_id))     # clicked again before it: it comes up
        self.assertIsNone(presenter.use(model, choice))
        # a model written before that day says ``whole`` of the action: nothing is played at the click either
        model["request"]["actions"][0]["whole"] = True
        choice = presenter.Choice()
        choice.sync(model)
        self.assertIsNone(presenter.click_card(model, choice, card_id))
        self.assertEqual(presenter.use(model, choice), answer)

    def test_in_the_hand_that_answers_a_click_puts_an_answer_down_or_takes_it_up_and_leaves_a_dim_card_alone(self):
        """``click_card`` where a prompt is answered in the hand (2026-12-12, the user's sixth list, item 2): the answer of the
        card clicked goes down or comes up, and the key that confirms answers what is down -- as a click in the tray that picks
        does.  A card of the hand that cannot answer the prompt is dimmed and a click on it comes to nothing, as has a click on
        a card that is neither in the hand nor on loan.  An answer that is not a card of the hand -- my equipment -- is clicked
        where it stands in the row of the hand, on loan; where nothing is asked of the player a click comes to nothing."""
        flash, choice = self.made["prompt"], presenter.Choice()
        choice.sync(flash)
        # the 军争 deck: the first flash stop deals three cards, two of them answer (2026-12-23)
        first, second = [card["option"] for card in flash["hand"] if card["option"]]
        first_id, second_id = [card["id"] for card in flash["hand"] if card["option"]]
        self.assertIsNone(presenter.click_card(flash, choice, first_id))
        self.assertEqual((choice.chosen, presenter.cards_down(flash, choice), presenter.use(flash, choice)),
                         ([first], [first_id], {"type": "choice", "ids": [first]}))
        presenter.click_card(flash, choice, second_id)                # one answer: in place of the first
        self.assertEqual((choice.chosen, presenter.cards_down(flash, choice), presenter.use(flash, choice)),
                         ([second], [second_id], {"type": "choice", "ids": [second]}))
        presenter.click_card(flash, choice, second_id)                # clicked again: it comes up
        self.assertEqual((choice.chosen, presenter.cards_down(flash, choice), presenter.use(flash, choice)), ([], [], None))
        # a card that cannot answer the prompt is dimmed, and a click on it comes to nothing
        cao = self.caocao_flash
        choice.sync(cao)
        self.assertIsNone(presenter.click_card(cao, choice, card(cao, "桃")["id"]))   # the 军争 deck: no 桃园结义 dealt, a 桃 cannot answer
        self.assertEqual((choice.chosen, presenter.use(cao, choice)), ([], None))
        # a card that is neither in the hand nor on loan, and the id of an answer that is a skill
        self.assertEqual([presenter.click_card(cao, choice, card_id) for card_id in ("card:nowhere", "hujia")], [None, None])
        self.assertEqual(choice.chosen, [])
        # an answer that is not a card of the hand: my equipment (制衡 with nothing in the hand), clicked where it stands on loan
        choice.sync(self.zhiheng_cards)
        lent = presenter.loans_of(self.zhiheng_cards)
        option = lent[0]["option"]   # the loan's own answer (the 军争 deck deals the hand cards first)
        self.assertIsNone(presenter.click_card(self.zhiheng_cards, choice, lent[0]["id"]))
        self.assertEqual((choice.chosen, presenter.cards_down(self.zhiheng_cards, choice), presenter.use(self.zhiheng_cards, choice)),
                         ([option], [lent[0]["id"]], {"type": "choice", "ids": [option]}))
        # nothing is asked of the player: a click on a card of the hand comes to nothing
        opening = self.made["opening"]
        self.assertIsNone(presenter.click_card(opening, choice, opening["hand"][0]["id"]))

    def test_the_cards_of_mine_a_prompt_offers_that_are_not_in_the_hand_stand_in_its_row_on_loan(self):
        """The user's sixth list (2026-12-12), item 2: “如果操作范围包含非手牌，则将它们临时加入显示在手牌区，但是标注每张牌是哪个位置的（装备，判定）”.
        ``loans_of``: at a prompt whose cards are all the person's own, the cards it offers that are not in the hand -- what
        they have equipped, what lies in their judgement area and what their piles hold, in that order --, each as the seat's
        card is with the answer it stands for (the first where it answers in two ways) and ``from``, the word that says where
        it lies; the plan carries them (``loans``), they can be clicked like the cards of the hand that answer, and a click on
        one puts its answer down.  At real stops: 妖吻 asks 大乔 to give a card (the 青龙偃月刀 and the 紫骍 equipped), 花舞
        asks for a 花 to discard (a pile of three).  Nothing is on loan where the tray is shown, nor where no prompt is waited with."""
        made, give, flower = self.made, self.yaowen_give, self.huawu_draw
        mine = me(give)
        # one card: one is what each of the two prompts asks for (until 2026-12-20 a prompt for one card took every card offered)
        # 花舞's spend is one 段 (2026-12-22): which 【花】 is the place, 取消 the effect not used
        self.assertEqual([(model["request"]["prompt"], model["request"]["min"], model["request"]["max"]) for model in (give, flower)],
                         [("ask:yaowen:give", 1, 1), ("huawu:draw", 0, 1)])
        self.assertEqual([label(item) for item in give["hand"]], ["火攻♥3", "桃♥6", "闪♦10"])   # the pool of 110 (2026-12-24)
        self.assertEqual([(slot["id"], slot["card"]["id"] if slot["card"] else None) for slot in mine["slots"]],
                         [("weapon", "card:diamonds_A_standard_1"), ("armor", "card:spades_2_standard_1"),
                          ("horse_plus_one", "card:spades_5_standard_2"), ("horse_minus_one", None)])   # the pool of 110 (2026-12-24)
        self.assertEqual(lent(give), [("诸葛连弩♦A@装备", "give:card:diamonds_A_standard_1"), ("八卦阵♠2@装备", "give:card:spades_2_standard_1"),
                                       ("绝影♠5@装备", "give:card:spades_5_standard_2")])
        loan = presenter.loans_of(give)[0]
        # the card as the seat has it, with where it lies and the answer it stands for
        self.assertEqual({key: value for key, value in loan.items() if key not in ("from", "option")}, card_view("card:diamonds_A_standard_1", self.theme))
        self.assertEqual((set(loan) - set(card_view("card:diamonds_A_standard_1", self.theme)), loan["from"], loan["option"]),
                         ({"from", "option"}, "装备", "give:card:diamonds_A_standard_1"))
        self.assertEqual((presenter.LOAN_LABELS, presenter.plan(give, presenter.Choice())["loans"], presenter.plan(flower, presenter.Choice())["loans"]),
                         ({"equip": "装备", "judge": "判定"}, presenter.loans_of(give), presenter.loans_of(flower)))
        self.assertEqual(said(give, presenter.Choice()),
                         S("妖吻　交给花疗环环一张牌。",
                           clickable=["桃♥6", "火攻♥3", "闪♦10", "八卦阵♠2@装备", "绝影♠5@装备", "诸葛连弩♦A@装备"]))   # the pool of 110 (2026-12-24)

        choice = presenter.Choice()
        choice.sync(give)
        self.assertIsNone(presenter.click_card(give, choice, loan["id"]))
        plan = presenter.plan(give, choice)
        self.assertEqual((choice.chosen, presenter.cards_down(give, choice), plan["useOn"], plan["useTip"], presenter.use(give, choice)),
                         (["give:card:diamonds_A_standard_1"], ["card:diamonds_A_standard_1"], True, "诸葛连弩 ♦A", K(["give:card:diamonds_A_standard_1"])))
        presenter.click_card(give, choice, loan["id"])                 # clicked again: it comes up
        self.assertEqual((choice.chosen, presenter.cards_down(give, choice), presenter.use(give, choice)), ([], [], None))
        # the prompt takes one card: a card of the hand clicked after the loan takes its place, and the loan takes the card's
        hand = next(item for item in give["hand"] if item["id"] == "card:diamonds_10_standard_1")
        for first, second, down in ((loan["id"], hand["id"], (["give:card:diamonds_10_standard_1"], ["card:diamonds_10_standard_1"], "闪 ♦10")),
                                    (hand["id"], loan["id"], (["give:card:diamonds_A_standard_1"], ["card:diamonds_A_standard_1"], "诸葛连弩 ♦A"))):   # the pool of 110 (2026-12-24)

            presenter.click_card(give, choice, first)
            presenter.click_card(give, choice, second)
            self.assertEqual((choice.chosen, presenter.cards_down(give, choice), presenter.plan(give, choice)["useTip"]), down)
        # a card of the hand goes down WITH one on loan where the prompt takes several: the same request made up to take three
        several = dict(give, request=dict(give["request"], max=3))
        self.assertEqual(said(several, presenter.Choice()),
                         S("妖吻　交给花疗环环一张牌。（可以多选：选好以后点「确定」）",
                           clickable=["桃♥6", "火攻♥3", "闪♦10", "八卦阵♠2@装备", "绝影♠5@装备", "诸葛连弩♦A@装备"]))

        choice = presenter.Choice()                                # another choice: the request keeps its number, so sync would keep what is down
        choice.sync(several)
        presenter.click_card(several, choice, hand["id"])
        presenter.click_card(several, choice, loan["id"])
        self.assertEqual((choice.chosen, presenter.cards_down(several, choice), presenter.plan(several, choice)["useTip"]),
                         (["give:card:diamonds_10_standard_1", "give:card:diamonds_A_standard_1"], ["card:diamonds_10_standard_1", "card:diamonds_A_standard_1"],
                          "闪 ♦10；诸葛连弩 ♦A"))   # the pool of 110 (2026-12-24)
        # a pile of mine: every card of it that answers, named with the pile's word
        pile = next(pile for pile in me(flower)["piles"] if pile["id"] == "flower")
        self.assertEqual((pile["name"], pile["hidden"], [card["id"] for card in pile["cards"]]),
                         ("花", 0, ["card:clubs_3_standard_1", "card:clubs_10_standard_1", "card:clubs_2_contention_1"]))   # the pool of 110 (2026-12-24)
        self.assertEqual(lent(flower), [("过河拆桥♣3@花", "discard:card:clubs_3_standard_1"), ("杀♣10@花", "discard:card:clubs_10_standard_1"),
                                         ("藤甲♣2@花", "discard:card:clubs_2_contention_1")])   # the pool of 110 (2026-12-24)
        self.assertEqual(said(flower, presenter.Choice()),
                         S("花舞　弃置一张【花】：摸一张牌。", active="huawu",
                           clickable=["过河拆桥♣3@花", "杀♣10@花", "藤甲♣2@花"],
                           dim=["闪♥9"]))   # the pool of 110 (2026-12-24)

        # one of the three: the first clicked goes down, the next takes its place
        choice.sync(flower)
        lent_flower = presenter.loans_of(flower)
        presenter.click_card(flower, choice, lent_flower[0]["id"])
        self.assertEqual((choice.chosen, presenter.use(flower, choice)), (["discard:card:clubs_3_standard_1"], K(["discard:card:clubs_3_standard_1"])))   # the pool of 110 (2026-12-24)
        presenter.click_card(flower, choice, lent_flower[1]["id"])
        self.assertEqual((choice.chosen, presenter.cards_down(flower, choice), presenter.plan(flower, choice)["useTip"]),
                         (["discard:card:clubs_10_standard_1"], ["card:clubs_10_standard_1"], "杀 ♣10"))   # the pool of 110 (2026-12-24)

        # where the prompt takes several (the same request made up to take three): all three go down, in the order they were clicked
        plenty = dict(flower, request=dict(flower["request"], max=3,
                                           context=dict(flower["request"]["context"],
                                                        segment=[dict(place, most=3) for place in flower["request"]["context"]["segment"]])))
        choice = presenter.Choice()
        choice.sync(plenty)
        for card in presenter.loans_of(plenty):
            presenter.click_card(plenty, choice, card["id"])
        self.assertEqual((choice.chosen, presenter.cards_down(plenty, choice), presenter.plan(plenty, choice)["useTip"], presenter.use(plenty, choice)),
                         (["discard:card:clubs_3_standard_1", "discard:card:clubs_10_standard_1", "discard:card:clubs_2_contention_1"],
                          ["card:clubs_3_standard_1", "card:clubs_10_standard_1", "card:clubs_2_contention_1"],
                          "过河拆桥 ♣3；杀 ♣10；藤甲 ♣2",
                          K(["discard:card:clubs_3_standard_1", "discard:card:clubs_10_standard_1", "discard:card:clubs_2_contention_1"])))   # the pool of 110 (2026-12-24)

        # a request made up to have every kind at once, for a real stop with a card of my judgement area offered is rare: a card of
        # the hand, my weapon, a card in my judgement area and one of a pile of mine
        flash, kill, peach = (card_view(f"card:{which}", self.theme) for which in
                              ("diamonds_2_standard_1", "clubs_3_standard_1", "hearts_4_standard_1"))

        def option(card: dict, words: str, name: str) -> dict:
            return {"id": "discard:card:" + name, "label": words, "words": presenter.in_signs(words), "category": "discard", "card": dict(card, id="card:" + name)}

        model = dict(made["discard"], request=dict(made["discard"]["request"], min=1, max=4, options=[
            option(flash, "弃置", "c1"), option(kill, "弃置装备", "e1"), option(peach, "弃置判定牌", "j1"), option(flash, "弃置泥", "p1")]),
            hand=[dict(flash, id="card:c1", option="discard:card:c1", usable=True), dict(kill, id="card:c2", option=None, usable=False)])
        mine = me(model)
        model["seats"] = [dict(mine, judge=[dict(peach, id="card:j1")], piles=[{"id": "mud", "name": "泥", "hidden": 0, "cards": [dict(flash, id="card:p1")]}],
                               slots=[dict(slot, card=dict(kill, id="card:e1")) if slot["id"] == "weapon" else slot for slot in mine["slots"]])
                          if seat["me"] else seat for seat in model["seats"]]
        self.assertEqual((presenter.tray_of(model, presenter.Choice()), lent(model)),
                         (None, [("过河拆桥♣3@装备", "discard:card:e1"), ("桃♥4@判定", "discard:card:j1"), ("闪♦2@泥", "discard:card:p1")]))
        self.assertEqual(said(model, presenter.Choice()),
                         S("弃牌阶段　手牌上限5张；当前6张，还需弃置1张。（可以多选：选好以后点「弃置」）",
                           clickable=["闪♦2", "过河拆桥♣3@装备", "桃♥4@判定", "闪♦2@泥"], dim=["过河拆桥♣3"]))   # the 军争 deck
        choice.sync(model)
        for card_id in ("card:e1", "card:j1", "card:p1"):
            presenter.click_card(model, choice, card_id)
        self.assertEqual((choice.chosen, presenter.cards_down(model, choice), presenter.plan(model, choice)["useTip"], presenter.use(model, choice)),
                         (["discard:card:e1", "discard:card:j1", "discard:card:p1"], ["card:e1", "card:j1", "card:p1"], "弃置装备；弃置判定牌；弃置泥",
                          K(["discard:card:e1", "discard:card:j1", "discard:card:p1"])))
        # nothing is on loan where the tray is shown, nor where no prompt is waited with
        self.assertEqual([(presenter.loans_of(model), presenter.plan(model, presenter.Choice())["loans"]) for model in (
            self.harvest, self.area_full, self.guanxing_order, self.guanyu, made["opening"], made["spectate"], made["result"], {"request": None, "result": None})],
            [([], [])] * 8)

    def test_a_prompt_whose_answer_is_the_person_s_own_seat_is_clicked_on_their_own_plate(self):
        """The user's sixth list (2026-12-12), item 5: “选择角色统一用角色卡选，不需要出现按钮”.  In a prompt whose answers are
        seats every seat is clicked on its plate, the person's own included -- until that day it alone was a button on the line
        under the hand.  祈愿's 段 (2026-12-22: the cost, then whom) asks for a seat, and in a duel the person's own is one of
        the two: it is clicked on the plate like any other, after the card its place comes, and 确定 sends the two."""
        model, choice = self.qiyuan_cost, presenter.Choice()
        choice.sync(model)
        self.assertEqual([(option["id"], option.get("seat")) for option in model["request"]["options"] if option.get("seat")],
                         [("target:P1", "P1"), ("target:AI1", "AI1")])
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["targetable"], plan["useOn"], plan["cancelOn"], plan["decline"], plan["tray"]),
                         ([], False, True, K(["pass"]), None))
        self.assertIsNone(presenter.click_seat(model, choice, "AI1"))          # the card's place is asked first: not open yet
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["useOn"]), ([], False))
        peach = next(card for card in model["hand"] if card["name"] == "桃")
        presenter.click_card(model, choice, peach["id"])
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["targetable"], plan["useOn"], plan["word"]), (["P1", "AI1"], False, "弃置"))
        self.assertIsNone(presenter.click_seat(model, choice, "AI1"))          # nothing answers at once in a 段
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["targeted"], plan["answer"], plan["useTip"], plan["useOn"], plan["cancelOn"], plan["context"]),
                         (["AI1"], K(["discard:card:hearts_3_standard_1", "target:AI1"]), "桃 ♥3；美丽花", True, True,
                          "【祈愿】已选【桃】→ 美丽花"))   # the pool of 110 (2026-12-24)
        self.assertEqual(presenter.use(model, choice), K(["discard:card:hearts_3_standard_1", "target:AI1"]))   # the pool of 110 (2026-12-24)

        own = presenter.Choice()
        own.sync(model)
        presenter.click_card(model, own, peach["id"])
        self.assertIsNone(presenter.click_seat(model, own, "P1"))              # the person's own plate: the answer's place
        plan = presenter.plan(model, own)
        self.assertEqual((plan["targeted"], plan["useTip"], plan["answer"]),
                         (["P1"], "桃 ♥3；吉利蛋", K(["discard:card:hearts_3_standard_1", "target:P1"])))   # the pool of 110 (2026-12-24)
        self.assertEqual(presenter.cancel(model, own), K(["pass"]))            # 取消 is the whole 段 not used, picks and all
        self.assertEqual((own.chosen, presenter.plan(model, own)["answer"]),
                         (["discard:card:hearts_3_standard_1", "target:P1"],
                          K(["discard:card:hearts_3_standard_1", "target:P1"])))


    def test_the_cost_of_a_skill_is_its_question_and_its_buttons_answer_as_they_are_clicked(self):
        """剑刃 (2026-12-20, the user's words: 不需要发动技能和弃置牌的两次确定，而是直接可以选择弃置的牌然后点一次确定…
        技能选项里不要出现"①""②"… 第三个背水选项按钮名字叫背水; 2026-12-22 the user's decision ②: the cost, the branch
        and the target are ONE 段 with ONE 确定).  The card to throw away, the branch among three buttons -- 背水 the
        third, saying at length what it will cost where the mouse rests -- and, on two of the branches, the target of
        the boost on its plate: 确定 sends what is down, 取消 the whole 段 not used.  The branch is chosen in its place
        (nothing answers at once any more), and a branch chosen after the target's place was filled leaves the seat
        with nowhere."""
        model, choice = self.jianren, presenter.Choice()
        choice.sync(model)
        self.assertEqual((model["request"]["prompt"], model["request"]["min"], model["request"]["max"]),
                         ("jianren:cost", 0, 3))
        self.assertEqual([place["kind"] for place in model["request"]["context"]["segment"]],
                         ["jianren:cost", "jianren:what", "jianren:target"])
        self.assertEqual([(option["id"], option["category"], bool(option.get("tip"))) for option in model["request"]["options"]],
                         [("pass", "pass", False), ("discard:card:clubs_10_standard_1", "discard", False),
                          ("discard:card:clubs_2_contention_1", "discard", False), ("discard:card:hearts_K_contention_1", "discard", False),
                          ("discard:card:clubs_A_standard_1", "discard", False), ("discard:card:clubs_K_standard_2", "discard", False),

                          ("boost", "branch", False), ("uncounted", "branch", False), ("both", "branch", True),
                          ("target:AI2", "target", False)])   # the pool of 110 (2026-12-24)
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["word"], plan["use"], plan["useOn"], plan["cancelOn"], plan["cancelTip"], plan["decline"],
                          plan["targetable"], plan["tray"]),
                         ("弃置", False, False, True, "取消", K(["pass"]), [], None))
        self.assertIsNone(presenter.use(model, choice))                 # nothing chosen: the key sends no empty choice
        self.assertEqual(said(model, choice),
                         S("剑刃　弃置一张其他牌，然后选择一项：此杀对其中一名目标伤害+1，或此杀不计次数（次数用尽亦可）。",
                           active="jianren", clickable=["杀♣10", "藤甲♣2", "无懈可击♥K", "诸葛连弩♣A", "无懈可击♣K"]))   # the pool of 110 (2026-12-24)
        # a card of the hand goes down and the key says 弃置; the cost takes ONE card (most=1: a second click takes the
        # first's place); clicked again it comes up; 取消 puts it back before it declines
        peach = next(card for card in model["hand"] if card["name"] == "杀")     # the pool of 110: this hand's cost card (2026-12-24)
        bow = next(card for card in model["hand"] if card["name"] == "藤甲")
        self.assertIsNone(presenter.click_card(model, choice, peach["id"]))
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["useOn"], presenter.use(model, choice)),
                         (["discard:card:clubs_10_standard_1"], False, None))       # the branch and whom are still to come
        presenter.click_card(model, choice, bow["id"])
        self.assertEqual(choice.chosen, ["discard:card:clubs_2_contention_1"])       # one card: the second takes the first's place
        presenter.click_card(model, choice, bow["id"])                              # clicked again it comes up
        self.assertEqual(presenter.use(model, choice), None)
        presenter.click_card(model, choice, peach["id"])
        self.assertEqual(presenter.cancel(model, choice), K(["pass"]))   # the 段's 取消 is the whole 段 not used
        self.assertEqual(choice.chosen, ["discard:card:clubs_10_standard_1"])       # what was down stays down

        # the branch: chosen in its place; the target's place opens on two of the branches and the seat is clicked on
        # its plate; 确定 sends the three
        plan = presenter.plan(model, choice)
        self.assertEqual([button["id"] for button in plan["buttons"]], ["boost", "uncounted", "both"])
        self.assertEqual([button["tip"] for button in plan["buttons"]],
                         ["", "", "两项都执行。背水（每回合限一次）：此杀结算后，其存活目标可依次视为对你使用无距离限制且不计次数的【杀】。"])
        self.assertIsNone(presenter.click_seat(model, choice, "AI2"))     # the branch's place is asked first: not open yet
        self.assertEqual(presenter.click_button(model, choice, "nope"), None)
        self.assertIsNone(presenter.click_button(model, choice, "both"))
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["targetable"], plan["detail"]), (["AI2"], "伤害+1的目标。"))   # the pool of 110 (2026-12-24)
        self.assertIsNone(presenter.click_seat(model, choice, "AI2"))
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["useOn"], plan["answer"], plan["useTip"], plan["context"]),
                         (True, K(["discard:card:clubs_10_standard_1", "both", "target:AI2"]),
                          "杀 ♣10；背水；甄姬", "【剑刃】已选【杀】→ 背水→ 甄姬"))   # the pool of 110: AI2 is 甄姬 (2026-12-24)
        self.assertEqual(presenter.use(model, choice), K(["discard:card:clubs_10_standard_1", "both", "target:AI2"]))

        # a branch chosen after the target's place was filled: the seat is left with nowhere (and comes down no more)
        own = presenter.Choice()
        own.sync(model)
        presenter.click_card(model, own, peach["id"])
        presenter.click_button(model, own, "boost")
        presenter.click_seat(model, own, "AI2")
        presenter.click_button(model, own, "uncounted")
        plan = presenter.plan(model, own)
        self.assertEqual((own.chosen, plan["useOn"], plan["answer"]),
                         (["discard:card:clubs_10_standard_1", "uncounted"], True,
                          K(["discard:card:clubs_10_standard_1", "uncounted"])))   # the 军争 deck


    def test_the_costs_of_the_second_batch_are_the_question_of_their_skill_and_a_cost_of_two_is_two_or_nothing(self):
        """The second batch of the same day (the user's word: 检查并优化当前案例里提到的，所有游戏里类似的操作机制): 26 skills
        ask their cost as the skill's whole question, as 剑刃 does.  2026-12-22 the third step of the 段: 祈愿 and 妖吻 keep
        the cost as their first place and ask whom in the second, both sent by 确定; 双刃 stays the question of its own (the
        card of a contest, or 不拼点).  A card of the hand goes down and the key says 弃置; 取消 puts the card back first and
        says 不发动 with nothing down.  妖吻 offers what is equipped on loan in the row of the hand, and it is clicked there.
        A cost of EXACTLY TWO keeps its least (the key stays dark for one card): 突袭 takes two of the cards shown, in the
        tray, and the secret pick of one of them is the second place, the same card clicked again.  冰魄 two of the hand --
        no game of forty seeds offered the person 冰魄 (a probe: tmp/probe_page_models3.py), so its prompt is crafted on
        祈愿's model.  取消 sends the pass alone, which the table and the engine take whatever the least is
        (tests/test_table.py, the engine's own).  Values from the frozen computer's games (the third step of the 段)."""
        qiyuan, shuangren, yaowen, mixuan = self.qiyuan_cost, self.shuangren_pindian, self.yaowen_cost, self.mixuan_cards
        self.assertEqual([(model["request"]["prompt"], model["request"]["min"], model["request"]["max"]) for model in (qiyuan, shuangren, yaowen, mixuan)],
                         [("qiyuan:cost", 0, 2), ("shuangren:pindian", 0, 1), ("yaowen:cost", 0, 2), ("mixuan:cards", 0, 4)])
        self.assertEqual([next(option["label"] for option in model["request"]["options"] if option["category"] == "pass")
                          for model in (qiyuan, shuangren, yaowen, mixuan)], ["取消", "不拼点", "取消", "取消"])
        # the 段s: the cost is the first place, whom the second -- both sent by the key that confirms
        for model, first_id, seat in ((qiyuan, "card:hearts_3_standard_1", "P1"), (yaowen, "card:hearts_6_contention_1", "AI1")):  # probed again (the pool of 110 deals the 军争 桃, 2026-12-24)

            with self.subTest(prompt=model["request"]["prompt"]):
                answer_of = {card["id"]: card["option"] for card in model["hand"] if card.get("option")}
                first = answer_of[first_id]
                choice = presenter.Choice()
                choice.sync(model)
                plan = presenter.plan(model, choice)
                self.assertEqual((plan["word"], plan["use"], plan["useOn"], plan["cancelOn"], plan["cancelTip"], plan["decline"],
                                  shown(plan), plan["tray"]), ("弃置", False, False, True, "取消", K(["pass"]), [], None))
                self.assertIsNone(presenter.use(model, choice))                  # nothing chosen: no empty choice is sent
                self.assertIsNone(presenter.click_card(model, choice, first_id))
                self.assertEqual((choice.chosen, presenter.plan(model, choice)["useOn"], presenter.use(model, choice)),
                                 ([first], False, None))                         # whom is still to be chosen
                answer_of = {card["id"]: card["option"] for card in model["hand"] if card.get("option")}
                second = next(option for option in answer_of.values() if option != first)
                second_id = next(card_id for card_id, option in answer_of.items() if option == second)
                self.assertIsNone(presenter.click_card(model, choice, second_id))   # ONE card is asked for: the second takes the first's place
                self.assertEqual((choice.chosen, presenter.use(model, choice)), ([second], None))
                self.assertIsNone(presenter.click_card(model, choice, second_id))   # clicked again it comes up
                self.assertEqual((choice.chosen, presenter.use(model, choice)), ([], None))
                presenter.click_card(model, choice, first_id)
                self.assertEqual(presenter.cancel(model, choice), K(["pass"]))   # the 段's 取消 is the whole 段 not used
                self.assertEqual(choice.chosen, [first])                         # what was down stays down
                self.assertIsNone(presenter.click_seat(model, choice, seat))
                plan = presenter.plan(model, choice)
                self.assertEqual((plan["useOn"], plan["answer"], presenter.use(model, choice)),
                                 (True, K([first, f"target:{seat}"]), K([first, f"target:{seat}"])))
        self.assertEqual([(option["id"], option["category"]) for option in qiyuan["request"]["options"]],
                         [("pass", "pass"), ("discard:card:hearts_3_standard_1", "discard"), ("discard:card:diamonds_7_standard_1", "discard"),
                          ("discard:card:diamonds_2_standard_1", "discard"), ("target:P1", "target"), ("target:AI1", "target")])   # the rebase's #67/#69 moved the deal (2026-12-24)
        self.assertEqual(said(qiyuan, presenter.Choice()),
                         S("祈愿　结束阶段，可以弃置一张红色牌，令一名角色获得【愿】：其下个准备阶段移除之，期间累计减少至少2点体力，则回复1点体力并摸一张牌；"
                           "否则摸两张牌。", active="qiyuan", clickable=["桃♥3", "闪♦7", "闪♦2"], dim=("闪电♠A",)))   # the rebase's #67/#69 moved the deal (2026-12-24)
        self.assertEqual(said(shuangren, presenter.Choice()),
                         S("双刃　可以与马超拼点，点数较小者因此【决斗】受到的伤害+1。", active="shuangren",
                           clickable=["桃♥8", "闪♦5", "桃♥5"]))   # the pool of 110 (2026-12-24)
        # 妖吻: whom comes after the cost; the 军争 deck (2026-12-23) deals the cost from the hand and the
        # equipped 方天画戟 and 赤兔 stand on loan (the loans of a 段 are pinned at the 妖吻's give above too)
        self.assertEqual([(entry["id"], entry["option"], entry.get("from")) for entry in presenter.loans_of(yaowen)],
                         [("card:diamonds_Q_standard_2", "discard:card:diamonds_Q_standard_2", "装备")])   # the pool of 110 (2026-12-24: the 赤兔 is gone)
        self.assertEqual(said(yaowen, presenter.Choice()),
                         S("妖吻　本回合没有造成过伤害；可以弃置一张红色牌，令一名其他角色回复1点体力。", active="yaowen",
                           clickable=["闪♦8", "桃♥6", "杀♥10", "方天画戟♦Q@装备"], dim=["酒♣3"]))   # the pool of 110 (2026-12-24)
        choice = presenter.Choice()
        self.assertIsNone(presenter.click_card(yaowen, choice, "card:hearts_6_contention_1"))
        self.assertIsNone(presenter.click_seat(yaowen, choice, "AI1"))
        self.assertEqual((choice.chosen, presenter.use(yaowen, choice)),
                         (["discard:card:hearts_6_contention_1", "target:AI1"],
                          K(["discard:card:hearts_6_contention_1", "target:AI1"])))

        # 突袭: exactly two of the cards shown, in the tray -- the key is dark for one and lit for two; then the secret
        # pick of one of them is the second place, the same card clicked again
        choice = presenter.Choice()
        choice.sync(mixuan)
        plan = presenter.plan(mixuan, choice)
        self.assertEqual((plan["word"], plan["useOn"], plan["cancelOn"], plan["cancelTip"], plan["decline"], shown(plan)),
                         ("确定", False, True, "取消", K(["pass"]), []))
        self.assertEqual((plan["tray"]["layout"], plan["tray"]["min"], plan["tray"]["max"]), ("pick", 0, 4))
        self.assertEqual(plan["context"], "突袭　可以使用突袭：选择艾路雷朵的两张牌，双方各秘密选择其中至少一张。（要选2张，选好以后点「确定」）")
        self.assertEqual([(zone["id"], [item["option"] for item in zone["items"]]) for zone in plan["tray"]["zones"]],
                         [("shown", ["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2",
                                     "name:card:hearts_7_standard_1", "name:card:clubs_J_standard_1"])])   # the pool of 110: four shown (2026-12-24)
        self.assertIsNone(presenter.click_tray(mixuan, choice, "shown", 0))
        self.assertEqual((choice.chosen, presenter.plan(mixuan, choice)["useOn"], presenter.use(mixuan, choice)),
                         (["name:card:diamonds_6_contention_1"], False, None))
        self.assertIsNone(presenter.click_tray(mixuan, choice, "shown", 1))
        self.assertEqual((choice.chosen, presenter.use(mixuan, choice)),                         # whom I pick is still to come
                         (["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2"], None))
        plan = presenter.plan(mixuan, choice)
        self.assertEqual([(zone["id"], [item["option"] for item in zone["items"]]) for zone in plan["tray"]["zones"]],
                         [("shown", ["pick:card:diamonds_6_contention_1", "pick:card:clubs_8_standard_2"])])   # the cards stand once, for the pick now
        self.assertIsNone(presenter.click_tray(mixuan, choice, "shown", 0))
        self.assertEqual((choice.chosen, presenter.plan(mixuan, choice)["useOn"], presenter.use(mixuan, choice)),
                         (["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2", "pick:card:diamonds_6_contention_1"], True,
                          K(["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2", "pick:card:diamonds_6_contention_1"])))
        self.assertIsNone(presenter.click_tray(mixuan, choice, "shown", 1))   # the pick takes both of the named
        self.assertEqual((choice.chosen, presenter.use(mixuan, choice), presenter.plan(mixuan, choice)["useTip"]),
                         (["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2", "pick:card:diamonds_6_contention_1", "pick:card:clubs_8_standard_2"],
                          K(["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2", "pick:card:diamonds_6_contention_1", "pick:card:clubs_8_standard_2"]),
                          "闪 ♦6；杀 ♣8；闪 ♦6；杀 ♣8"))   # the pool of 110 (2026-12-24)
        c2 = presenter.Choice()
        c2.sync(mixuan)
        self.assertIsNone(presenter.click_tray(mixuan, c2, "shown", 0))   # one of two: dark
        self.assertEqual((c2.chosen, presenter.plan(mixuan, c2)["useOn"]), (["name:card:diamonds_6_contention_1"], False))

        self.assertIsNone(presenter.click_tray(mixuan, c2, "shown", 0))   # clicked again it comes up
        self.assertEqual(c2.chosen, [])
        presenter.click_tray(mixuan, c2, "shown", 0)
        presenter.click_tray(mixuan, c2, "shown", 1)
        self.assertEqual(c2.chosen, ["name:card:diamonds_6_contention_1", "name:card:clubs_8_standard_2"])

        self.assertEqual(presenter.cancel(mixuan, c2), K(["pass"]))       # the 段's 取消 is the whole 段 not used
        # 冰魄: two cards of the hand, or 不发动
        bingpo = dict(qiyuan, request=dict(qiyuan["request"], prompt="bingpo:pay", min=2, max=2, title="冰魄",
                                           message="你可以弃置两张手牌，防止此伤害。",
                                           options=[dict(option, label="不发动", words=presenter.in_signs("不发动"))
                                                    if option["category"] == "pass" else option
                                                    for option in qiyuan["request"]["options"]
                                                    if option["category"] in ("pass", "discard")],
                                           context={key: value for key, value in qiyuan["request"]["context"].items()
                                                    if key != "segment"}))          # not a 段: a prompt of its own shape
        choice = presenter.Choice()
        choice.sync(bingpo)
        plan = presenter.plan(bingpo, choice)
        self.assertEqual((plan["context"], plan["word"], plan["useOn"], plan["cancelOn"], plan["cancelTip"], plan["decline"], plan["tray"]),
                         ("冰魄　你可以弃置两张手牌，防止此伤害。（要选2张，选好以后点「弃置」）", "弃置", False, True, "不发动", K(["pass"]), None))
        self.assertEqual(said(bingpo, choice), S("冰魄　你可以弃置两张手牌，防止此伤害。（要选2张，选好以后点「弃置」）", clickable=["桃♥3", "闪♦7", "闪♦2"], dim=("闪电♠A",)))   # 祈愿's hand moved with the deal (2026-12-24)
        self.assertIsNone(presenter.click_card(bingpo, choice, "card:hearts_3_standard_1"))
        self.assertEqual((choice.chosen, presenter.use(bingpo, choice)), (["discard:card:hearts_3_standard_1"], None))     # one of two: dark
        self.assertIsNone(presenter.click_card(bingpo, choice, "card:diamonds_7_standard_1"))
        self.assertEqual((choice.chosen, presenter.use(bingpo, choice), presenter.plan(bingpo, choice)["useTip"]),
                         (["discard:card:hearts_3_standard_1", "discard:card:diamonds_7_standard_1"],
                          K(["discard:card:hearts_3_standard_1", "discard:card:diamonds_7_standard_1"]), "桃 ♥3；闪 ♦7"))   # 祈愿's hand moved with the deal (2026-12-24)
        self.assertIsNone(presenter.click_card(bingpo, choice, "card:diamonds_2_standard_1"))       # a third takes the first's place

        self.assertEqual((choice.chosen, presenter.use(bingpo, choice)),
                         (["discard:card:diamonds_7_standard_1", "discard:card:diamonds_2_standard_1"], K(["discard:card:diamonds_7_standard_1", "discard:card:diamonds_2_standard_1"])))

        self.assertIsNone(presenter.cancel(bingpo, choice))
        self.assertEqual((choice.chosen, presenter.use(bingpo, choice)), ([], None))
        self.assertEqual(presenter.cancel(bingpo, choice), K(["pass"]))

    def test_the_question_of_the_third_batch_answers_by_its_click_and_declines_by_取消(self):
        """战姿 (2026-12-20, the third batch of the cost being the question): the stance is the skill's whole question --
        two buttons, each answered by its click with no 确定 after it, and the way out LAST, which no page draws:
        取消 says 不发动 and sends it.  The key that confirms stays dark: a stance not chosen is the skill not used.
        Values from tmp/probe_page_models6.py."""
        stance = self.zhanzi_stance
        self.assertEqual((stance["request"]["prompt"], stance["request"]["min"], stance["request"]["max"]),
                         ("zhanzi:stance", 0, 1))
        self.assertEqual([(option["id"], option["label"], option["category"]) for option in stance["request"]["options"]],
                         [("jianzi", "获得【剑姿】", "jianzi"), ("dunzi", "获得【盾姿】", "dunzi"), ("pass", "不发动", "pass")])
        choice = presenter.Choice()
        choice.sync(stance)
        plan = presenter.plan(stance, choice)
        self.assertEqual((plan["word"], plan["use"], plan["useOn"], plan["cancelOn"], plan["cancelTip"], plan["decline"],
                          shown(plan), plan["tray"]),
                         ("确定", False, False, True, "不发动", K(["pass"]),
                          [("jianzi", "获得【剑姿】", False), ("dunzi", "获得【盾姿】", False)], None))
        self.assertEqual(said(stance, choice),
                         S("战姿　准备阶段，可选择剑姿或盾姿。", active="zhanzi",
                           buttons=[("jianzi", "获得【剑姿】", False), ("dunzi", "获得【盾姿】", False)]))
        self.assertIsNone(presenter.use(stance, choice))                # nothing chosen: no empty choice is sent
        self.assertEqual(presenter.click_button(stance, presenter.Choice(), "jianzi"), K(["jianzi"]))
        self.assertEqual(presenter.click_button(stance, presenter.Choice(), "dunzi"), K(["dunzi"]))
        self.assertEqual(presenter.click_button(stance, presenter.Choice(), "pass"), K(["pass"]))   # offered, never drawn
        self.assertEqual(presenter.cancel(stance, presenter.Choice()), K(["pass"]))

    def test_a_borrowed_sword_is_played_with_both_its_seats_and_the_key_that_confirms_waits_for_the_second(self):
        """借刀杀人 (2026-12-11, the user: “期望是选完第一个目标后，‘确定’不应可以使能，必须继续选择第二个合法目标后才行；现在我测试效果是选择第一个目标后，可以直接点击确定”).
        The card names two seats when it is used: the one that holds the weapon, and whom its 杀 is aimed at -- the
        person's own seat among them.  The play offers one action for each pair; the key that confirms comes on only
        once a whole pair is chosen; after one seat is chosen only the seats that complete an action with it can be
        clicked; either seat may be clicked first (the answer names them as the card does)."""
        card_id = "card:clubs_Q_standard_1"   # the 军争 deck: the 借刀杀人 of that game

        def said(model: dict, choice: presenter.Choice) -> tuple:
            plan = presenter.plan(model, choice)
            return S(plan["context"], targetable=plan["targetable"], targeted=plan["targeted"], answer=plan["answer"])

        five = borrow_offered(dict(FIVE, seed=20261205, identity="lord"))   # the 军争 deck: probed again (2026-12-23)
        actions = [action for action in five["request"]["actions"] if action["id"].startswith("play:borrow_sword:")]
        self.assertEqual([(action["targets"], action["target_names"]) for action in actions],
                         [(["AI3", "AI1"], ["司马懿", "黄盖"]), (["AI3", "AI2"], ["司马懿", "黄月英"]),
                          (["AI3", "P1"], ["司马懿", "诸葛亮"]), (["AI2", "AI3"], ["黄月英", "司马懿"]),
                          (["AI2", "P1"], ["黄月英", "诸葛亮"])])   # the 军争 deck: five pairs (2026-12-23)
        self.assertEqual((actions[0]["card"]["name"], actions[0]["card"]["id"], presenter.seats_needed(actions)), ("借刀杀人", card_id, 2))
        choice = presenter.Choice()
        choice.sync(five)
        self.assertIsNone(presenter.click_card(five, choice, card_id))
        self.assertEqual(said(five, choice), S("已选【借刀杀人】：点两名角色", targetable=["AI3", "AI1", "AI2", "P1"]))
        self.assertIsNone(presenter.use(five, choice))                 # no seat yet: nothing to confirm
        self.assertIsNone(presenter.click_seat(five, choice, "AI3"))    # who holds the weapon
        self.assertEqual(said(five, choice), S("已选【借刀杀人】→ 司马懿：再点一名角色", targetable=["AI3", "AI1", "AI2", "P1"], targeted=["AI3"]))
        self.assertIsNone(presenter.use(five, choice))                 # one seat is not the card: the key that confirms stays off
        self.assertIsNone(presenter.click_seat(five, choice, "AI4"))    # a seat the card cannot name
        self.assertEqual(choice.targets, ["AI3"])
        self.assertIsNone(presenter.click_seat(five, choice, "AI1"))
        self.assertEqual(said(five, choice), S("已选【借刀杀人】→ 司马懿、黄盖", targetable=["AI3", "AI1", "AI2", "P1"], targeted=["AI3", "AI1"],
                                              answer=A(f"play:borrow_sword:{card_id}:AI3:AI1")))
        self.assertEqual(presenter.use(five, choice), A(f"play:borrow_sword:{card_id}:AI3:AI1"))
        self.assertIsNone(presenter.click_seat(five, choice, "AI1"))    # the second seat clicked again: let go
        self.assertEqual(said(five, choice), S("已选【借刀杀人】→ 司马懿：再点一名角色", targetable=["AI3", "AI1", "AI2", "P1"], targeted=["AI3"]))
        self.assertIsNone(presenter.click_seat(five, choice, "P1"))     # the person's own seat is among those in reach
        self.assertEqual((said(five, choice), presenter.plan(five, choice)["useTip"]),
                         (S("已选【借刀杀人】→ 司马懿、诸葛亮", targetable=["AI3", "AI1", "AI2", "P1"], targeted=["AI3", "P1"],
                            answer=A(f"play:borrow_sword:{card_id}:AI3:P1")), "使用【借刀杀人】　→ 司马懿、诸葛亮"))
        self.assertIsNone(presenter.cancel(five, choice))
        self.assertEqual(said(five, choice), S(presenter.PLAYING, targetable=[]))
        # the other way round: the one the 杀 is aimed at first; the answer names the seats as the card does
        presenter.click_card(five, choice, card_id)
        presenter.click_seat(five, choice, "P1")
        self.assertEqual(said(five, choice), S("已选【借刀杀人】→ 诸葛亮：再点一名角色", targetable=["AI3", "P1", "AI2"], targeted=["P1"]))   # the 军争 deck: probed again
        self.assertIsNone(presenter.use(five, choice))
        presenter.click_seat(five, choice, "AI2")
        self.assertEqual(said(five, choice), S("已选【借刀杀人】→ 诸葛亮、黄月英", targetable=["AI3", "AI1", "AI2", "P1"], targeted=["P1", "AI2"],
                                              answer=A(f"play:borrow_sword:{card_id}:AI2:P1")))   # the 军争 deck
        # two wielders, the second reaching one seat only (made up: a shape the games at hand do not come to): once a seat
        # is chosen, only the seats that complete an action with it can be clicked
        shaped = borrow_offered(dict(FIVE, seed=20261205, identity="lord"))   # the 军争 deck: the game of the walk above
        extra = dict(actions[0], id=f"play:borrow_sword:{card_id}:AI3:AI4", targets=["AI3", "AI4"], target_names=["大乔", "张飞"])
        shaped["request"]["actions"] = [*shaped["request"]["actions"], extra]
        choice = presenter.Choice()
        choice.sync(shaped)
        presenter.click_card(shaped, choice, card_id)
        self.assertEqual(said(shaped, choice), S("已选【借刀杀人】：点两名角色", targetable=["AI3", "AI1", "AI2", "P1", "AI4"]))
        presenter.click_seat(shaped, choice, "AI4")
        self.assertEqual(said(shaped, choice), S("已选【借刀杀人】→ 大乔：再点一名角色", targetable=["AI3", "AI4"], targeted=["AI4"]))   # the 军争 deck: AI4 is 大乔 at that seed
        self.assertIsNone(presenter.click_seat(shaped, choice, "P1"))    # in the reach of the other wielder only: not now
        self.assertEqual(choice.targets, ["AI4"])
        presenter.click_seat(shaped, choice, "AI3")
        self.assertEqual(said(shaped, choice), S("已选【借刀杀人】→ 大乔、司马懿", targetable=["AI3", "AI1", "AI2", "P1", "AI4"], targeted=["AI4", "AI3"],
                                                answer=A(f"play:borrow_sword:{card_id}:AI3:AI4")))
        # a duel: the wielder's reach holds the person alone, and that seat is chosen like any other
        duel = borrow_offered(dict(DUEL, seed=20261208))
        actions = [action for action in duel["request"]["actions"] if action["id"].startswith("play:borrow_sword:")]
        self.assertEqual([(action["targets"], action["target_names"]) for action in actions], [(["AI1", "P1"], ["貂蝉", "吕布"])])
        duel_id = actions[0]["card"]["id"]   # the 军争 deck: the duel's own 借刀杀人 (clubs_K here, clubs_Q in the game of five)
        choice.sync(duel)
        presenter.click_card(duel, choice, duel_id)
        self.assertEqual(said(duel, choice), S("已选【借刀杀人】：点两名角色", targetable=["AI1", "P1"]))
        presenter.click_seat(duel, choice, "AI1")
        self.assertEqual(said(duel, choice), S("已选【借刀杀人】→ 貂蝉：再点一名角色", targetable=["AI1", "P1"], targeted=["AI1"]))
        self.assertIsNone(presenter.use(duel, choice))
        presenter.click_seat(duel, choice, "P1")
        self.assertEqual(said(duel, choice), S("已选【借刀杀人】→ 貂蝉、吕布", targetable=["AI1", "P1"], targeted=["AI1", "P1"],
                                              answer=A(f"play:borrow_sword:{duel_id}:AI1:P1")))

    def test_the_tray_of_the_harvest_holds_every_card_that_was_revealed_and_a_card_taken_already_is_dimmed(self):
        """五谷丰登 (2026-12-11, the user asked: “五谷丰登的响应栏里，应该一直出现全部初始牌（已被选择的虚化，不可选择）”).  The rules say
        with every pick everything that was revealed (``context["pool"]``, in the order of the reveal), and the model has
        it as cards (``request["pool"]``).  The tray's zone of cards shown holds all of them in that order: a card taken
        already by another seat has no answer, is dimmed, and a click on it comes to nothing; those left answer as
        before.  Until that day the tray held the cards left only."""
        late = first_stop(dict(FIVE, seed=20261208, identity="rebel"), PROMPT, "harvest_pick",
                          where=lambda model: len(model["request"]["options"]) < len(model["request"]["pool"]))
        shown = ["card:clubs_A_contention_1", "card:spades_3_contention_1", "card:diamonds_A_standard_1",
                 "card:hearts_5_standard_1"]            # 白银狮子, 酒, 诸葛连弩, 麒麟弓 (the 军争 deck, 2026-12-23)
        self.assertEqual((late["request"]["context"], [option["id"] for option in late["request"]["options"]]),
                         ({"pool": shown}, ["take:card:diamonds_A_standard_1", "take:card:hearts_5_standard_1"]))
        self.assertEqual(late["request"]["pool"], [card_view(card_id, self.theme) for card_id in shown])
        self.assertEqual(self.tray_shown(late), ("pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", 1, 1, (
            ("shown", "展示牌", ((None, "白银狮子♣A", "f"), (None, "酒♠3", "f"), ("take:card:diamonds_A_standard_1", "诸葛连弩♦A", ""),
                              ("take:card:hearts_5_standard_1", "麒麟弓♥5", ""))),)))
        choice = presenter.Choice()
        choice.sync(late)
        # the cards taken already: a click comes to nothing; one of those left goes down
        self.assertIsNone(presenter.click_tray(late, choice, "shown", 0))
        self.assertIsNone(presenter.click_tray(late, choice, "shown", 1))
        self.assertEqual((choice.chosen, presenter.use(late, choice)), ([], None))
        presenter.click_tray(late, choice, "shown", 3)
        self.assertEqual((choice.chosen, presenter.use(late, choice)),
                         (["take:card:hearts_5_standard_1"], {"type": "choice", "ids": ["take:card:hearts_5_standard_1"]}))
        # a duel, where the other seat takes the first card and one is left
        duel = first_stop(dict(DUEL, seed=20261201, hero="caocao"), PROMPT, "harvest_pick",   # the 军争 deck: probed again
                          where=lambda model: len(model["request"]["options"]) < len(model["request"]["pool"]))
        self.assertEqual((duel["request"]["context"], [option["id"] for option in duel["request"]["options"]]),
                         ({"pool": ["card:spades_J_standard_2", "card:clubs_3_contention_1"]}, ["take:card:clubs_3_contention_1"]))
        self.assertEqual(self.tray_shown(duel), ("pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", 1, 1, (
            ("shown", "展示牌", ((None, "顺手牵羊♠J", "f"), ("take:card:clubs_3_contention_1", "酒♣3", ""))),)))

    def test_the_tray_shows_the_whole_hand_and_a_card_that_answers_in_two_ways_with_its_first_answer(self):
        """A request made up to have a shape the games at hand do not come to: among the answers a card of the hand
        that answers in two ways, my equipment, cards shown, a card of the hand that cannot answer and a plain button.
        The hand is shown whole in its zone -- a card that answers in two ways with its first answer --, the equipment
        and the cards shown in zones of their own, and the plain answer stays a button on the line.  A prompt that
        takes two answers keeps what is down in the order it went down, the one down longest giving way to the next."""
        flash, kill, peach = (card_view(f"card:{which}", self.theme) for which in
                              ("diamonds_2_standard_1", "clubs_3_standard_1", "hearts_4_standard_1"))

        def option(identifier, words, category, card):
            return {"id": identifier, "label": words, "words": presenter.in_signs(words), "category": category, "card": card}

        model = dict(self.made["discard"], request=dict(self.made["discard"]["request"], min=1, max=2, options=[
            option("o:flash", "打出", "flash", dict(flash, id="card:c1")),         # the card itself
            option("o:again", "再打出", "flash", dict(flash, id="card:c1")),       # and what a skill makes of it
            option("o:equip", "弃置装备", "discard", dict(flash, id="card:e1")),
            option("o:s1", "拿走", "take", dict(kill, id="card:s1")),
            option("o:s2", "拿走", "take", dict(peach, id="card:s2")),
            option("pass", "放弃", "pass", None)]),
            hand=[dict(flash, id="card:c1", option="o:flash", usable=True), dict(kill, id="card:c2", option=None, usable=False)])
        mine = next(seat for seat in model["seats"] if seat["me"])
        model = dict(model, seats=[dict(seat, slots=[dict(slot, card=dict(flash, id="card:e1") if slot["id"] == "weapon" else slot["card"])
                                               for slot in seat["slots"]]) if seat["me"] else seat for seat in model["seats"]])
        choice = presenter.Choice()
        choice.sync(model)
        self.assertEqual(self.tray_shown(model, choice),
                         ("pick", "弃牌阶段", "手牌上限5张；当前6张，还需弃置1张。", 1, 2,   # the 军争 deck
                          (("hand", "手牌", (("o:flash", "闪♦2", ""), (None, "过河拆桥♣3", "f"))), ("equip", "装备", (("o:equip", "闪♦2", ""),)),
                           ("shown", "展示牌", (("o:s1", "过河拆桥♣3", ""), ("o:s2", "桃♥4", ""))))))
        self.assertEqual((presenter.plan(model, choice)["buttons"], presenter.decline_of(model["request"])["id"]),
                         ([], "pass"))                               # 放弃 is what 取消 says: no button of its own
        down = [("hand", 0), ("hand", 1), ("equip", 0), ("shown", 0), ("shown", 1), ("shown", 1), ("hand", 0)]
        said = []
        for zone, index in down:
            presenter.click_tray(model, choice, zone, index)
            said.append((list(choice.chosen), [entry[2] for zone_said in self.tray_shown(model, choice)[5] for entry in zone_said[2]]))
        self.assertEqual(said, [
            (["o:flash"], ["n", "f", "", "", ""]),                 # the card that cannot answer: nothing
            (["o:flash"], ["n", "f", "", "", ""]), (["o:flash", "o:equip"], ["n", "f", "n", "", ""]),
            (["o:equip", "o:s1"], ["", "f", "n", "n", ""]),         # two are down: the one down longest gives way
            (["o:s1", "o:s2"], ["", "f", "", "n", "n"]), (["o:s1"], ["", "f", "", "n", ""]),
            (["o:s1", "o:flash"], ["n", "f", "", "n", ""])])
        self.assertEqual(presenter.use(model, choice), {"type": "choice", "ids": ["o:s1", "o:flash"]})
        self.assertIsNone(presenter.cancel(model, choice))
        self.assertEqual((choice.chosen, presenter.use(model, choice)), ([], None))

    def test_观星_is_arranged_in_the_tray_and_one_arrangement_is_answered_in_turn(self):
        """The tray that arranges: the cards as they came, all of them on top.  A click marks a card, a click on the
        marked one lets it go, a click on another swaps the two, and a click on the clear part of a row sends the
        marked card to the end of that row; with nothing marked a row is clicked for nothing.  No click answers: the
        key that confirms sends the first answer of the arrangement and the plan says the rest (``queue``), each with
        the prompt it is the answer to -- the top card by card, then that the rest is left, then what is left, card
        by card, for the bottom (with everything on top the rules go on by themselves and nothing is left to send).
        ``followed`` gives the page the next of them for the request waited with, and no other.  What is on top
        already (the order of the bottom) stands locked in the top row.  取消 starts the arrangement over."""
        model, choice = self.guanxing_order, presenter.Choice()
        choice.sync(model)
        kill, flash = [card["id"] for card in model["request"]["pool"]]
        plan = presenter.plan(model, choice)                                      # the arrangement is made as the tray is first asked of
        self.assertEqual((choice.order, choice.split, choice.mark), ([kill, flash], 2, None))
        self.assertEqual((plan["answer"], plan["queue"], plan["useOn"], plan["useTip"]),
                         ({"type": "choice", "ids": ["top:" + kill]},
                          [{"prompt": "guanxing_order", "answer": {"type": "choice", "ids": ["top:" + flash]}}], True, ""))   # all on top: the rules go on by themselves
        presenter.click_tray(model, choice, "top", 0)                               # marked
        self.assertEqual((choice.mark, self.tray_shown(model, choice)[5][0][2]), (0, ((None, "五谷丰登♥4", "m"), (None, "乐不思蜀♥6", ""))))   # the 军争 deck
        presenter.click_tray(model, choice, "top", 0)                               # clicked again: let go
        self.assertEqual((choice.mark, choice.order), (None, [kill, flash]))
        presenter.click_tray(model, choice, "top", 0)
        presenter.click_tray(model, choice, "top", 1)                               # swapped
        self.assertEqual((choice.mark, choice.order, choice.split), (None, [flash, kill], 2))
        self.assertEqual(self.tray_shown(model, choice)[5][0][2], ((None, "乐不思蜀♥6", ""), (None, "五谷丰登♥4", "")))
        presenter.click_tray_row(model, choice, "bottom")                           # nothing is marked: nothing comes of it
        self.assertEqual(choice.order, [flash, kill])
        presenter.click_tray(model, choice, "top", 0)                               # marked, then sent to the end of the bottom row
        self.assertIsNone(presenter.click_tray_row(model, choice, "bottom"))
        self.assertEqual((choice.mark, choice.order, choice.split), (None, [kill, flash], 1))
        self.assertEqual(self.tray_shown(model, choice)[5], (("top", "牌堆顶", ((None, "五谷丰登♥4", ""),)), ("bottom", "牌堆底", ((None, "乐不思蜀♥6", ""),))))   # the 军争 deck
        plan = presenter.plan(model, choice)
        self.assertEqual(([plan["answer"]] + [step["answer"] for step in plan["queue"]], [step["prompt"] for step in plan["queue"]]),
                         ([{"type": "choice", "ids": ["top:" + kill]}, {"type": "choice", "ids": ["done"]}, {"type": "choice", "ids": ["bottom:" + flash]}],
                          ["guanxing_order", "guanxing_bottom_order"]))
        presenter.click_tray(model, choice, "bottom", 0)                            # marked in the bottom row, sent back to the top
        presenter.click_tray_row(model, choice, "top")
        self.assertEqual((choice.order, choice.split), ([kill, flash], 2))
        # the page's next answer out of the queue: for the request waited with now, and for no other
        queue = [{"prompt": "guanxing_order", "answer": K(["done"])}, {"prompt": "guanxing_bottom_order", "answer": K(["bottom:x"])}]
        self.assertEqual(presenter.followed(model, queue), K(["done"]))
        self.assertEqual(presenter.followed(dict(model, request=dict(model["request"], prompt="guanxing_bottom_order")), queue), None)
        self.assertEqual(presenter.followed(self.made["play"], queue[:1]), None)     # a play phase is not asked with a prompt
        self.assertEqual([presenter.followed(have, left) for have, left in ((model, []), (self.made["play"], queue), (self.made["opening"], queue),
                                                                            ({"request": None, "result": None}, queue))], [None] * 4)
        # 取消: the arrangement starts over; asked of again, the cards are as they came
        presenter.cancel(model, choice)
        self.assertEqual((choice.order, choice.mark), (None, None))
        self.assertEqual(self.tray_shown(model, choice)[5][0][2], ((None, "五谷丰登♥4", ""), (None, "乐不思蜀♥6", "")))   # the 军争 deck
        # what is on top already is locked: at the order of the bottom it stands in the top row and is not moved
        table, model = stopped(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing_order")
        after = model["seq"]
        for answer in ("top:" + kill, "done"):
            table.step(table.pending.id, K([answer]))
        bottom = game_view(table, self.theme, after=after)
        self.assertEqual((bottom["request"]["prompt"], [card["id"] for card in bottom["request"]["pool"]], bottom["request"]["context"]["top"],
                          [option["id"] for option in bottom["request"]["options"]]),
                         ("guanxing_bottom_order", [kill, flash], [kill], ["bottom:" + flash]))
        choice.sync(bottom)
        self.assertEqual(self.tray_shown(bottom, choice),
                         ("order", "观星排序", "选择剩余牌依次置于牌堆底的顺序。", 1, 1,
                          (("top", "牌堆顶", ((None, "五谷丰登♥4", "l"),)), ("bottom", "牌堆底", ((None, "乐不思蜀♥6", ""),)))))   # the 军争 deck
        self.assertIsNone(presenter.click_tray(bottom, choice, "top", 0))
        self.assertEqual((choice.mark, choice.order, choice.split), (None, [kill, flash], 1))
        plan = presenter.plan(bottom, choice)
        self.assertEqual((plan["answer"], plan["queue"], [button["id"] for button in plan["buttons"]]), (K(["bottom:" + flash]), [], []))

    def test_the_tray_of_a_seat_s_slots_shows_what_each_holds_and_the_card_clicked_is_the_one_taken(self):
        """过河拆桥: the six slots of the seat -- 手牌 as the back of the cards with how many there are, 武器, 防具,
        +1 马, −1 马 and 判定区 with the card each holds, or its name where it holds nothing.  A slot that holds
        nothing is dimmed and not to be chosen, though other slots of its area have cards.  In the 段 the settlement is
        (2026-12-22) and the card clicked goes down in the card place with the area (2026-12-26): one click on a card
        of an area is the whole settlement, whatever cards the area holds."""
        model, choice = copy.deepcopy(self.area_full), presenter.Choice()
        choice.sync(model)
        target = next(seat for seat in model["seats"] if seat["id"] == "AI2")
        weapon, horse = target["slots"][0]["card"]["id"], target["slots"][2]["card"]["id"]
        # the 军争 deck (2026-12-23): the target keeps two hand cards, so the hand answers too
        self.assertEqual([entry[2] for entry in said_tray(presenter.plan(model, choice)["tray"])[5][0][2]], ["", "", "f", "", "f", "f"])
        presenter.click_tray(model, choice, "areas", 4)                             # −1 马 holds nothing: not to be chosen
        self.assertEqual((choice.chosen, choice.note), ([], None))
        presenter.click_tray(model, choice, "areas", 1)                             # the weapon clicked: the whole settlement
        self.assertEqual((choice.chosen, choice.note), (["equipment", f"card:{weapon}"], weapon))
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["answer"], plan["queue"], plan["tray"]["layout"]),
                         (K(["equipment", f"card:{weapon}"]), [], "pick"))   # the pick holds what went down: both places
        own = presenter.Choice()                                                    # the horse's card: the same in one click
        own.sync(model)
        presenter.click_tray(model, own, "areas", 3)
        self.assertEqual((own.chosen, presenter.plan(model, own)["useOn"], presenter.plan(model, own)["targetable"]),
                         (["equipment", f"card:{horse}"], True, []))
        # a target with a hand and nothing else: only the hand may be chosen
        choice.sync(self.area_hand)
        self.assertEqual([presenter.click_tray(self.area_hand, choice, "areas", index) for index in (1, 5)], [None, None])
        self.assertEqual((choice.chosen, [entry[2] for entry in said_tray(presenter.tray_of(self.area_hand, choice))[5][0][2]]), ([], ["", "f", "f", "f", "f", "f"]))

    def test_an_arrangement_of_the_tray_plays_out_through_the_table_as_it_was_arranged(self):
        """Through real tables.  观星 arranged in the tray -- the two cards swapped, the first of them sent to the
        bottom -- is answered by the key that confirm and then answer by answer as a page sends what the plan queued
        (``followed``): the card put on top is the first drawn, the one put at the bottom is at the end of the deck.
        过河拆桥 with the weapon clicked is answered twice -- the area, then that card -- and the card leaves the seat
        for the discard pile."""
        table, model = stopped(dict(DUEL, hero="zhugeliang", seed=DUEL_SEED + 3), PROMPT, "guanxing_order")
        kill, flash = [card["id"] for card in model["request"]["pool"]]
        choice = presenter.Choice()
        choice.sync(model)
        for zone, index in (("top", 0), ("top", 1), ("top", 0)):
            presenter.click_tray(model, choice, zone, index)
        presenter.click_tray_row(model, choice, "bottom")
        self.assertEqual((choice.order, choice.split), ([kill, flash], 1))
        mine = table._engine._player("P1").hand_zone_id
        held = len(list(table._engine._zone(mine).card_ids))
        self.assertEqual(answered_as_a_page(table, model, presenter.plan(model, choice), self.theme), [K(["top:" + kill]), K(["done"]), K(["bottom:" + flash])])
        self.assertEqual([step["answer"] for step in table.record["steps"][-3:]], [K(["top:" + kill]), K(["done"]), K(["bottom:" + flash])])
        while len(list(table._engine._zone(mine).card_ids)) == held and table.pending is not None:   # on to the draw
            table.step(table.pending.id, {"type": "presented"} if table.pending.kind == PRESENT else table.computer_answer(table.pending))
        drawn = list(table._engine._zone(mine).card_ids)[held:]
        self.assertEqual((drawn[:1], list(table._engine._zone("draw_pile").card_ids)[-1:]), ([kill], [flash]))
        # 过河拆桥's settlement is one 段 (2026-12-22) and the card clicked goes down with the area (2026-12-26): one
        # answer sends the two, and the card leaves the seat for the discard pile
        table, model = stopped(dict(FIVE, seed=20261208, hero="sunquan"), PROMPT, "dismantle_area")
        choice.sync(model)
        target = model["request"]["context"]["target_id"]
        weapon = next(seat for seat in model["seats"] if seat["id"] == target)["slots"][0]["card"]["id"]
        plan = presenter.plan(model, choice)
        taken = next(i for zone in plan["tray"]["zones"] for i, item in enumerate(zone["items"]) if item["card"] and item["card"]["id"] == weapon)
        presenter.click_tray(model, choice, "areas", taken)                         # the weapon clicked: the whole settlement
        plan = presenter.plan(model, choice)
        self.assertEqual(plan["answer"], K(["equipment", f"card:{weapon}"]))
        table.step(table.pending.id, plan["answer"])
        while table.pending is not None and table.pending.kind == PRESENT:                          # past the pause that shows it
            table.step(table.pending.id, {"type": "presented"})
        after = game_view(table, self.theme, after=0)
        self.assertEqual(next(seat for seat in after["seats"] if seat["id"] == target)["slots"][0]["card"], None)

    def test_the_寒冰剑_s_discard_段s_settle_at_one_click_beside_the_tricks(self):
        # 2026-12-27, the user's word: 第一张、第二张各自点击即弃置 -- the sword's card_choice places join the
        # settlement prompts (the tray sends the whole 段 at the last pick, as the two tricks' do)
        def segment(*kinds):
            return {"kind": PROMPT, "context": {"segment": [{"kind": kind} for kind in kinds]}}
        self.assertTrue(presenter.settling_segment(segment("card_choice_area")))
        self.assertTrue(presenter.settling_segment(segment("card_choice_visible_card")))
        self.assertTrue(presenter.settling_segment(segment("card_choice_area", "card_choice_visible_card")))
        self.assertFalse(presenter.settling_segment(segment("yingyong:card", "yingyong:seat")))    # a skill's 段 keeps its 确定
        self.assertFalse(presenter.settling_segment(segment("card_choice_area", "yingyong:seat"))) # one foreign place spoils it

    # -- a 段 (2026-12-21) ------------------------------------------------------------------------------------------
    #
    # The user's rule of the 分水岭: what a person chooses between two effects of a skill is ONE question -- the choices in
    # the order the skill's text puts them, ONE 确定, and 取消 for the whole (``engine/segments.py``).  The button of such a
    # skill only opens it; the places of the 段 light one at a time; nothing is sent before the key that confirms, and a
    # click never answers by itself.  The games are ``SEGMENT_GAMES``, the walks written from what ``tmp/seg1/probe_scenes.py``
    # printed.

    def test_a_段_is_opened_by_the_skill_s_button_and_asks_the_card_then_the_seat_and_使用_sends_the_whole(self):
        """英勇 (将一张【杀】当【决斗】使用): the button is the skill alone -- no seat is named with it in the play phase -- and
        its click opens the 段: the 杀 is chosen, then the seat; 使用 sends both in one answer and the skill does what it does."""
        # the 军争 deck: seed 20261211; since 2026-12-24 a 火杀 and a 雷杀 are 【杀】 to 英勇, and the game's first stop where its
        # button is on is the one where the hand holds those two and the plain 杀 (what tmp/probe_page_yingyong.py printed;
        # 2026-12-28 the frozen 捷克罗姆 no longer plays 雷击 twice in its first turn, so the plain 杀 is here to stay)
        table, play, model = opened(SEGMENT_GAMES["yingyong"], "yingyong")
        self.assertEqual([action["id"] for action in play["request"]["actions"] if action["id"].startswith("skill:yingyong")],
                         ["skill:yingyong"])
        choice = presenter.Choice()
        choice.sync(play)
        self.assertEqual(presenter.click_skill(play, choice, "yingyong"), A("skill:yingyong"))    # the button answers at once: the skill is opened
        kill = "use:card:hearts_10_contention_1"   # the pool of 110: the 火杀 of that game (♥10, 2026-12-24; the rebase's #67/#69 moved the deal again)

        request = model["request"]
        self.assertEqual((request["kind"], request["prompt"], request["title"], request["min"], request["max"]),
                         (PROMPT, "yingyong:card", "英勇", 0, 2))
        self.assertEqual([(place["kind"], place["least"], place["most"]) for place in presenter.segment_of(request)],
                         [("yingyong:card", 1, 1), ("yingyong:seat", 1, 1)])
        self.assertEqual([(option["id"], option.get("slot")) for option in request["options"]],
                         [("pass", None), (kill, 0), ("use:card:spades_6_contention_1", 0),
                          ("use:card:clubs_5_standard_2", 0),
                          ("target:AI1", 1), ("target:AI2", 1), ("target:AI4", 1), ("target:AI3", 1)])
        # 2026-12-28: the game holds one card more -- the frozen 捷克罗姆 no longer plays 雷击 twice in its first
        # turn (the text says 出牌阶段限一次 and the engine now keeps it), so the hand at this stop holds the
        # plain 杀 too; the 段's shape is what it was

        # the two keys stand on the page at every step of a 段 (2026-12-21: the pictures of the first draft showed none --
        # the branch of the 段 came back before the line that puts them there, and no reading was compared with a page);
        # since 2026-12-31 the key that confirms stands only where it answers (the user's word: 在非法操作状态下，直接将
        # 使用键不显示): the 段 whole and only then
        choice = presenter.Choice()
        choice.sync(model)
        for step, whole in ((None, False), ("card", False), ("seat", True)):
            if step == "card":
                presenter.click_card(model, choice, card(model, "火杀")["id"])
            elif step == "seat":
                presenter.click_seat(model, choice, "AI4")
            with self.subTest(after=step):
                plan = presenter.plan(model, choice)
                self.assertEqual((plan["use"], plan["word"], plan["cancel"]), (whole, "使用", True))
        self.walk(model, [
            (lambda m, c: None, None,
             S("英勇　将一张【杀】当【决斗】使用。", "yingyong", clickable=["火杀♥10", "雷杀♠6", "杀♣5"],
               dim=["万箭齐发♥A", "藤甲♣2", "无懈可击♣K"])),
            (lambda m, c: presenter.click_seat(m, c, "AI2"), None, SAME),                    # a seat first: its place is not open yet
            (lambda m, c: presenter.click_card(m, c, card(m, "藤甲")["id"]), None, SAME),    # a card the place does not take
            (lambda m, c: presenter.click_card(m, c, card(m, "火杀")["id"]), None,
             S("【英勇】已选【火杀】：选择此【决斗】的目标。", "yingyong", options=["use:card:hearts_10_contention_1"],
             clickable=["火杀♥10", "雷杀♠6", "杀♣5"], dim=["万箭齐发♥A", "藤甲♣2", "无懈可击♣K"],
             targetable=["AI1", "AI2", "AI4", "AI3"])),
            (lambda m, c: presenter.use(m, c), None, SAME),                                # 使用 before the seat: nothing is sent
            (lambda m, c: presenter.click_seat(m, c, "AI2"), None,
             S("【英勇】已选【火杀】→ 捷克罗姆", "yingyong", options=["use:card:hearts_10_contention_1", "target:AI2"],
             clickable=["火杀♥10", "雷杀♠6", "杀♣5"], dim=["万箭齐发♥A", "藤甲♣2", "无懈可击♣K"],
             targetable=["AI1", "AI2", "AI4", "AI3"], targeted=["AI2"],
             answer=K(["use:card:hearts_10_contention_1", "target:AI2"]))),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, S("【英勇】已选【火杀】→ 月精灵", "yingyong",
              options=["use:card:hearts_10_contention_1", "target:AI3"], clickable=["火杀♥10", "雷杀♠6", "杀♣5"],
              dim=["万箭齐发♥A", "藤甲♣2", "无懈可击♣K"], targetable=["AI1", "AI2", "AI4", "AI3"], targeted=["AI3"],
              answer=K(["use:card:hearts_10_contention_1", "target:AI3"]))),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, S("【英勇】已选【火杀】：选择此【决斗】的目标。", "yingyong",
              options=["use:card:hearts_10_contention_1"], clickable=["火杀♥10", "雷杀♠6", "杀♣5"],
              dim=["万箭齐发♥A", "藤甲♣2", "无懈可击♣K"], targetable=["AI1", "AI2", "AI4", "AI3"])),
        ])   # the 军争 deck: the walk re-pinned (2026-12-23; again 2026-12-28 -- 雷击's limit moved the frozen game)

        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_card(model, choice, card(model, "火杀")["id"])
        presenter.click_seat(model, choice, "AI3")
        self.assertEqual(presenter.use(model, choice), K([kill, "target:AI3"]))
        transition = table.step(table.pending.id, K([kill, "target:AI3"]))   # the 军争 deck: AI3 = 郭嘉
        self.assertIn("代拉基翁发动英勇，使用【决斗】。", [event["text"] for event in transition.events if event["kind"] == "log"])

    def test_取消_leaves_a_段_whole_at_any_step_and_the_skill_is_not_used(self):
        """取消 is the whole 段 not used, at any step: it is sent at once, picks and all -- not what was chosen put back
        first and the 段 declined by a second 取消, as a prompt that is no 段 is.  The play phase is back with the button on,
        and nothing moved: no public action, no line, no use spent, the hand as it was."""
        table, play, model = opened(SEGMENT_GAMES["yingyong"], "yingyong")   # the stop of the 火杀 and the 雷杀 (2026-12-24)
        engine = table._engine

        def standing(where: dict) -> tuple:
            return (len(engine.public_action_history), len(engine.logs), sorted(engine._player("P1").flags.get("uses", {})),
                    [item["id"] for item in where["hand"]])

        before = standing(play)
        for steps in ((), ("card",), ("card", "seat")):
            choice = presenter.Choice()
            choice.sync(model)
            if "card" in steps:
                presenter.click_card(model, choice, card(model, "火杀")["id"])
            if "seat" in steps:
                presenter.click_seat(model, choice, "AI4")
            with self.subTest(after=steps):
                self.assertEqual(presenter.cancel(model, choice), K(["pass"]))
        table.step(table.pending.id, K(["pass"]))
        again = game_view(table, self.theme, after=model["seq"])
        self.assertEqual((again["request"]["kind"], again["request"]["seat"]), (PLAY, HUMAN))
        self.assertIn("skill:yingyong", [action["id"] for action in again["request"]["actions"]])    # it may be opened again
        self.assertEqual(standing(again), before)

    def test_in_a_段_another_card_takes_the_place_of_the_first_and_another_seat_the_seat_s(self):
        """佯攻 (将一张牌背面朝上声明为【杀】使用): any card of the hand may be the 杀.  A second card takes the first one's
        place, a second seat the first seat's; 使用 sends what is down, in the order it went down (the table reads an answer
        of a 段 by its places, whatever the order)."""
        cards = ["顺手牵羊♠J", "杀♣2", "闪♦7", "雷杀♣8", "过河拆桥♣3", "闪♦6"]   # the pool of 110 dealt these (2026-12-24)
        first, second = "use:card:clubs_2_standard_2", "use:card:clubs_8_contention_1"   # 杀♣2 and 雷杀♣8
        self.walk(opened(SEGMENT_GAMES["yanggong"], "yanggong")[2], [
            (lambda m, c: None, None, S("佯攻　将一张牌背面朝上声明为【杀】使用。", "yanggong", clickable=cards)),
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]), None,
             S("【佯攻】已选【杀】：选择此【杀】的目标。", "yanggong", options=["use:card:clubs_2_standard_2"], clickable=cards,
             targetable=["AI1", "AI2"])),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None,
             S("【佯攻】已选【杀】→ 玛机雅娜", "yanggong", options=["use:card:clubs_2_standard_2", "target:AI1"], clickable=cards,
             targetable=["AI1", "AI2"], targeted=["AI1"], answer=K(["use:card:clubs_2_standard_2", "target:AI1"]))),
            (lambda m, c: presenter.click_card(m, c, card(m, "雷杀")["id"]), None,
             S("【佯攻】已选【雷杀】→ 玛机雅娜", "yanggong", options=["target:AI1", "use:card:clubs_8_contention_1"], clickable=cards,
             targetable=["AI1", "AI2"], targeted=["AI1"], answer=K(["target:AI1", "use:card:clubs_8_contention_1"]))),
            (lambda m, c: presenter.click_seat(m, c, "AI2"), None,
             S("【佯攻】已选【雷杀】→ 修缮老头", "yanggong", options=["use:card:clubs_8_contention_1", "target:AI2"], clickable=cards,
             targetable=["AI1", "AI2"], targeted=["AI2"], answer=K(["use:card:clubs_8_contention_1", "target:AI2"]))),
            (lambda m, c: presenter.click_card(m, c, card(m, "顺手牵羊")["id"]), None, S("【佯攻】已选【顺手牵羊】→ 修缮老头", "yanggong",
              options=["target:AI2", "use:card:spades_J_standard_2"], clickable=cards, targetable=["AI1", "AI2"],
              targeted=["AI2"], answer=K(["target:AI2", "use:card:spades_J_standard_2"]))),

        ])

    def test_another_card_after_a_seat_keeps_it_where_that_card_reaches_it_and_lets_it_go_where_it_does_not(self):
        """What the seat place offers may depend on the card chosen before it (the reach of a 杀 is its wielder's weapon's,
        and the weapon itself may be the card).  A card chosen after a seat keeps the seat where it reaches it, and where it
        does not the seat comes up and the 段 asks for one again.  The model is made up for the shape -- 佯攻's 段 where the
        two 杀 and the 南蛮入侵 reach what the game dealt, 摔角鹰人 and 陆逊, and the 八卦阵 陆逊 alone -- for no game at hand
        comes to it (``tmp/seg1/probe_crafted.py`` of the round's folder printed the walks)."""
        model = copy.deepcopy(opened(SEGMENT_GAMES["yanggong"], "yanggong")[2])
        seats = ["target:AI1", "target:AI2"]
        spear, reach = "use:card:clubs_2_standard_2", "use:card:clubs_8_contention_1"   # 杀♣2 broad, 雷杀♣8 narrow (the pool of 110, 2026-12-24)
        formation, horde = "use:card:clubs_3_standard_1", "use:card:spades_J_standard_2"   # 过河拆桥♣3 narrow, 顺手牵羊♠J broad
        told = presenter.segment_of(model["request"])
        told[1]["after"] = {spear: seats, horde: seats, reach: ["target:AI2"], formation: ["target:AI2"]}
        cards = ["顺手牵羊♠J", "杀♣2", "闪♦7", "雷杀♣8", "过河拆桥♣3", "闪♦6"]
        self.walk(model, [
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]), None,
             S("【佯攻】已选【杀】：选择此【杀】的目标。", "yanggong", options=["use:card:clubs_2_standard_2"], clickable=cards,
             targetable=["AI1", "AI2"])),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None,
             S("【佯攻】已选【杀】→ 玛机雅娜", "yanggong", options=["use:card:clubs_2_standard_2", "target:AI1"], clickable=cards,
             targetable=["AI1", "AI2"], targeted=["AI1"], answer=K(["use:card:clubs_2_standard_2", "target:AI1"]))),
            # the other 杀 reaches 貂蝉 alone: 长尾怪手 is let go, and a seat is asked for again
            (lambda m, c: presenter.click_card(m, c, card(m, "雷杀")["id"]), None,
             S("【佯攻】已选【雷杀】：选择此【杀】的目标。", "yanggong", options=["use:card:clubs_8_contention_1"], clickable=cards,
             targetable=["AI2"])),
            (lambda m, c: presenter.click_seat(m, c, "AI2"), None,
             S("【佯攻】已选【雷杀】→ 修缮老头", "yanggong", options=["use:card:clubs_8_contention_1", "target:AI2"], clickable=cards,
             targetable=["AI2"], targeted=["AI2"], answer=K(["use:card:clubs_8_contention_1", "target:AI2"]))),
            # the 过河拆桥 reaches 貂蝉 too: the seat chosen stands
            (lambda m, c: presenter.click_card(m, c, card(m, "过河拆桥")["id"]), None,
             S("【佯攻】已选【过河拆桥】→ 修缮老头", "yanggong", options=["target:AI2", "use:card:clubs_3_standard_1"], clickable=cards,
             targetable=["AI2"], targeted=["AI2"], answer=K(["target:AI2", "use:card:clubs_3_standard_1"]))),
            # … and so does the 顺手牵羊, which reaches 长尾怪手 as well: the seat may be changed again
            (lambda m, c: presenter.click_card(m, c, card(m, "顺手牵羊")["id"]), None,
             S("【佯攻】已选【顺手牵羊】→ 修缮老头", "yanggong", options=["target:AI2", "use:card:spades_J_standard_2"],
             clickable=cards, targetable=["AI1", "AI2"], targeted=["AI2"],
             answer=K(["target:AI2", "use:card:spades_J_standard_2"]))),
        ])   # the 军争 deck: re-pinned (2026-12-23)


    def test_a_place_that_takes_one_to_two_seats_keeps_them_until_it_is_full(self):
        """杂耍 (将一张牌当【杀】使用，可增加至多两个目标): the seat place takes one to two.  The first seat clicked does not
        answer -- the key says 使用 or one more seat --; the second fills the place; a seat clicked again comes up; the cards
        of the hand stay clickable to the end, for the card may be changed (``hinted``: the two lines a page writes by its keys)."""
        cards = ["杀♠10", "青釭剑♠6", "寒冰剑♠2", "杀♣9", "闪♦2"]   # the 军争 deck: the game dealt these (2026-12-23)

        model = opened(SEGMENT_GAMES["zashua"], "zashua")[2]
        kill = "use:card:spades_10_standard_2"
        self.assertEqual([(option["id"], option.get("slot")) for option in model["request"]["options"] if option["category"] == "target"],
                         [("target:AI3", 1), ("target:AI1", 1)])
        self.walk(model, [
            (lambda m, c: None, None, ("杂耍", "将一张牌当【杀】使用。")),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, SAME),
            (lambda m, c: presenter.click_card(m, c, card(m, "杀", "spades")["id"]), None,
             ("已选【杀】", "选择此【杀】的目标，可再点至多两名角色。（可以多选：选好以后点「使用」）")),
            (lambda m, c: presenter.use(m, c), None, SAME),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, ("已选【杀】→ 猫头夜鹰", "点「使用」，或再点一名角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None, ("已选【杀】→ 猫头夜鹰、椰蛋树", "点「使用」")),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, ("已选【杀】→ 椰蛋树", "点「使用」，或再点一名角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None,
             ("已选【杀】", "选择此【杀】的目标，可再点至多两名角色。（可以多选：选好以后点「使用」）")),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, ("已选【杀】→ 猫头夜鹰", "点「使用」，或再点一名角色")),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None, ("已选【杀】→ 猫头夜鹰、椰蛋树", "点「使用」")),
        ], as_said=hinted)
        self.walk(opened(SEGMENT_GAMES["zashua"], "zashua")[2], [
            (lambda m, c: None, None, S("杂耍　将一张牌当【杀】使用。", "zashua", clickable=cards)),
            (lambda m, c: presenter.click_card(m, c, card(m, "杀", "spades")["id"]), None,
             S("【杂耍】已选【杀】：选择此【杀】的目标，可再点至多两名角色。（可以多选：选好以后点「使用」）", "zashua", options=[kill], clickable=cards,
             targetable=["AI3", "AI1"])),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None,
             S("【杂耍】已选【杀】→ 猫头夜鹰", "zashua", options=[kill, "target:AI3"], clickable=cards, targetable=["AI3", "AI1"],
             targeted=["AI3"], answer=K([kill, "target:AI3"]))),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None,
             S("【杂耍】已选【杀】→ 猫头夜鹰、椰蛋树", "zashua", options=[kill, "target:AI3", "target:AI1"], clickable=cards,
             targetable=["AI3", "AI1"], targeted=["AI3", "AI1"], answer=K([kill, "target:AI3", "target:AI1"]))),
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]), None, S("【杂耍】已选猫头夜鹰、椰蛋树：将一张牌当【杀】使用。",
              "zashua", options=["target:AI3", "target:AI1"], clickable=cards)),   # the pool of 110 (2026-12-24)

        ])

    def test_the_cards_a_段_offers_are_all_that_may_be_chosen_there_and_a_card_changed_keeps_the_seat(self):
        """升拳 (可将一张牌当不计入次数的【杀】使用): any card of the hand is the 杀.  A card changed after the seat keeps the seat."""
        cards = ["乐不思蜀♠6", "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"]   # the pool of 110 dealt these (2026-12-24)
        first, second = "use:card:hearts_8_standard_2", "use:card:diamonds_J_standard_1"
        self.walk(opened(SEGMENT_GAMES["shengquan"], "shengquan")[2], [
            (lambda m, c: None, None, S("升拳　将一张牌当不计入次数的【杀】使用。", "shengquan", clickable=cards)),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, SAME),
            (lambda m, c: presenter.click_card(m, c, card(m, "无中生有")["id"]), None,
             S("【升拳】已选【无中生有】：指定1名体力不小于你的角色。", "shengquan", options=[first], clickable=cards,
             targetable=["AI2", "AI4", "AI1", "AI3"])),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None,
             S("【升拳】已选【无中生有】→ 猫鼬斩", "shengquan", options=[first, "target:AI3"], clickable=cards,
             targetable=["AI2", "AI4", "AI1", "AI3"], targeted=["AI3"], answer=K([first, "target:AI3"]))),

            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]), None,
             S("【升拳】已选【闪】→ 猫鼬斩", "shengquan", options=["target:AI3", second], clickable=cards,
             targetable=["AI2", "AI4", "AI1", "AI3"], targeted=["AI3"], answer=K(["target:AI3", second]))),
        ])

    def test_what_a_段_offers_of_mine_beyond_the_hand_stands_in_the_row_of_the_hand_on_loan_and_is_chosen_there(self):
        """升拳 takes any card of the person's areas: what is equipped stands in the row of the hand on loan, marked with where it
        lies, and is chosen there as a card of the hand is -- its name in the brackets of the sentence, the key's words in the
        order the choices went down.  (The model: ``with_a_loan``; what ``tmp/seg1/probe_loan_crafted.py`` of the round's folder
        printed.)"""
        model, lent = with_a_loan(opened(SEGMENT_GAMES["shengquan"], "shengquan")[2], self.theme)
        sword = "青釭剑♠6@装备"
        self.assertEqual([(lent_of["name"], lent_of["from"]) for lent_of in presenter.loans_of(model)], [("青釭剑", "装备")])
        cards = ["乐不思蜀♠6", "过河拆桥♠Q", "无中生有♥8", "杀♣J", "闪♦J", "无懈可击♦Q"]   # the pool of 110 (2026-12-24)
        flash = "use:card:diamonds_J_standard_1"
        self.walk(model, [
            (lambda m, c: None, None, S("升拳　将一张牌当不计入次数的【杀】使用。", "shengquan",
              clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"])),
            (lambda m, c: presenter.click_card(m, c, lent["card"]["id"]), None,
             S("【升拳】已选【青釭剑】：指定1名体力不小于你的角色。", "shengquan", options=["use:card:spades_6_standard_2"],
             clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"],
             targetable=["AI2", "AI4", "AI1", "AI3"])),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None,
             S("【升拳】已选【青釭剑】→ 猫鼬斩", "shengquan", options=["use:card:spades_6_standard_2", "target:AI3"],
             clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"],
             targetable=["AI2", "AI4", "AI1", "AI3"], targeted=["AI3"],
             answer=K(["use:card:spades_6_standard_2", "target:AI3"]))),
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]), None, S("【升拳】已选【闪】→ 猫鼬斩", "shengquan",
              options=["target:AI3", flash], clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"],
              targetable=["AI2", "AI4", "AI1", "AI3"], targeted=["AI3"], answer=K(["target:AI3", flash]))),
            (lambda m, c: presenter.click_card(m, c, lent["card"]["id"]), None, S("【升拳】已选【青釭剑】→ 猫鼬斩", "shengquan",
              options=["target:AI3", "use:card:spades_6_standard_2"],
              clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"],
              targetable=["AI2", "AI4", "AI1", "AI3"], targeted=["AI3"],
              answer=K(["target:AI3", "use:card:spades_6_standard_2"]))),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None, S("【升拳】已选【青釭剑】：指定1名体力不小于你的角色。", "shengquan",
              options=["use:card:spades_6_standard_2"],
              clickable=["乐不思蜀♠6", sword, "无中生有♥8", "杀♣J", "无懈可击♦Q", "过河拆桥♠Q", "闪♦J"],
              targetable=["AI2", "AI4", "AI1", "AI3"])),
        ])   # the 军争 deck: re-pinned (2026-12-23)


    def test_a_place_of_a_段_that_takes_an_option_of_its_own_is_answered_by_the_buttons_on_the_line(self):
        """飞盘 (移除至多两枚【齿】，对一名其他角色造成等量伤害): the places are 移除几枚 and whom.  The first is answered
        by the buttons on the line -- ONE of a 段; the 段 offers no card, so nothing of the hand is clickable and the key that
        confirms says 确定.  A button clicked again comes up; another button takes the first one's place; a seat before a
        button is down is not taken."""
        cards = ["桃♥8", "无中生有♥J", "决斗♦A"]   # the 军争 deck: the hand of that game (2026-12-23)

        self.walk(opened(SEGMENT_GAMES["feipan"], "feipan")[2], [
            (lambda m, c: None, None,
             S("飞盘　移除几枚【齿】？", "feipan", dim=["桃♥8", "无中生有♥J", "决斗♦A"],
             buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None, SAME),                # a seat first: its place is not open yet
            (lambda m, c: presenter.click_button(m, c, "1"), None,
             S("【飞盘】已选1枚【齿】：选择此伤害的目标。", "feipan", options=["1"], dim=["桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)])),
            (lambda m, c: presenter.click_button(m, c, "1"), None, S("飞盘　移除几枚【齿】？", "feipan",
              dim=["桃♥8", "无中生有♥J", "决斗♦A"], buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)])),
            (lambda m, c: presenter.click_button(m, c, "2"), None,
             S("【飞盘】已选2枚【齿】：选择此伤害的目标。", "feipan", options=["2"], dim=["桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)])),
            (lambda m, c: presenter.click_button(m, c, "1"), None, S("【飞盘】已选1枚【齿】：选择此伤害的目标。", "feipan", options=["1"],
              dim=["桃♥8", "无中生有♥J", "决斗♦A"], targetable=["AI4", "AI3", "AI1", "AI2"],
              buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【飞盘】已选1枚【齿】→ 劈斩司令", "feipan", options=["1", "target:AI4"], dim=["桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], targeted=["AI4"],
             buttons=[('1', '1枚【齿】', False), ('2', '2枚【齿】', False)], answer=K(["1", "target:AI4"]))),
        ])
        model = opened(SEGMENT_GAMES["feipan"], "feipan")[2]
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_button(model, choice, "2")
        presenter.click_seat(model, choice, "AI3")
        self.assertEqual(presenter.use(model, choice), K(["2", "target:AI3"]))
        # the walks are said again by the two short lines: the option's own words, and 点「确定」，或换一名角色 at the end
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_button(model, choice, "1")
        self.assertEqual(hinted(model, choice), ("已选1枚【齿】", "选择此伤害的目标。"))
        presenter.click_seat(model, choice, "AI3")
        self.assertEqual(hinted(model, choice), ("已选1枚【齿】→ 郭嘉", "点「确定」，或换一名角色"))

    def test_what_a_place_of_a_段_says_names_what_was_chosen_before_it(self):
        """炸蛋 (视为使用无距离限制的【杀】或【决斗】): the message of the place of the seat names what was chosen before
        it -- 选择此【杀】的目标。 on the way of the 杀, 选择此【决斗】的目标。 on the way of the 决斗 -- and what each way
        offers of the seats is what the engine lays for that way (``says`` and ``after`` of a place, per way)."""
        cards = ["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"]   # the 军争 deck: the hand of that game (2026-12-23)

        self.walk(opened(SEGMENT_GAMES["zhadan"], "zhadan")[2], [
            (lambda m, c: None, None,
             S("炸蛋　视为使用哪一张？", "zhadan", dim=["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"],
             buttons=[('sha', '【杀】', False), ('duel', '【决斗】', False)])),
            (lambda m, c: presenter.click_button(m, c, "sha"), None,
             S("【炸蛋】已选【杀】：选择此【杀】的目标。", "zhadan", options=["sha"], dim=["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], buttons=[('sha', '【杀】', False), ('duel', '【决斗】', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【炸蛋】已选【杀】→ 劈斩司令", "zhadan", options=["sha", "target:AI4"], dim=["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], targeted=["AI4"],
             buttons=[('sha', '【杀】', False), ('duel', '【决斗】', False)], answer=K(["sha", "target:AI4"]))),
        ])
        self.walk(opened(SEGMENT_GAMES["zhadan"], "zhadan")[2], [
            (lambda m, c: presenter.click_button(m, c, "duel"), None,
             S("【炸蛋】已选【决斗】：选择此【决斗】的目标。", "zhadan", options=["duel"], dim=["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], buttons=[('sha', '【杀】', False), ('duel', '【决斗】', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【炸蛋】已选【决斗】→ 劈斩司令", "zhadan", options=["duel", "target:AI4"], dim=["闪♥2", "桃♥8", "无中生有♥J", "决斗♦A"],
             targetable=["AI4", "AI3", "AI1", "AI2"], targeted=["AI4"],
             buttons=[('sha', '【杀】', False), ('duel', '【决斗】', False)], answer=K(["duel", "target:AI4"]))),
        ])

    def test_a_place_that_asks_for_a_card_on_one_way_only_is_skipped_on_the_others_and_the_places_after_it_still_asked(self):
        """热焰 (选择一项代价，然后对一名其他角色造成1点火焰伤害): the place of the cost is on the way of 弃置一张牌 alone.
        On the ways of 失去1点体力 and 翻面 it is skipped and the 段 asks for the seat; on the way of the discard the card is
        chosen in the hand.  What the key that confirms says follows the way: 弃置 where a card is thrown away, 确定 on the
        ways that take no card (until 2026-12-21 it said 弃置 on every way of the 段, read from the cards one of them takes)."""
        cards = ["顺手牵羊♦3", "赤兔♥5", "铁索连环♣K", "火杀♦4"]   # the hand's order, as dim says it (军争, 2026-12-23)
        taken = ["桃♥8", "无中生有♥J", "无中生有♥9", "闪♦4", "无中生有♥7"]   # the place of the cost offers them in its order

        model = opened(SEGMENT_GAMES["reyan"], "reyan")[2]
        self.assertEqual([(option["id"], option.get("slot")) for option in model["request"]["options"] if not option["card"]
                          and not option.get("seat") and option["category"] != "pass"],
                         [("discard", 0), ("vigour", 0), ("turn", 0)])
        self.walk(model, [
            (lambda m, c: None, None,
             S("热焰　选择本局未选择过的一项。", "reyan", dim=["赤兔♥5", "铁索连环♣K", "顺手牵羊♦3", "火杀♦4"],
             buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)])),
            (lambda m, c: presenter.click_button(m, c, "turn"), None, S("【热焰】已选翻面：选择此火焰伤害的目标。", "reyan",
              options=["turn"], dim=["赤兔♥5", "铁索连环♣K", "顺手牵羊♦3", "火杀♦4"], targetable=["AI3", "AI1", "AI2", "AI4"],
              buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【热焰】已选翻面→ 勾魂眼", "reyan", options=["turn", "target:AI4"], dim=["赤兔♥5", "铁索连环♣K", "顺手牵羊♦3", "火杀♦4"],
             targetable=["AI3", "AI1", "AI2", "AI4"], targeted=["AI4"],
             buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)],
             answer=K(["turn", "target:AI4"]))),
        ])
        fresh = presenter.Choice()                                            # nothing chosen: the cards some way takes
        fresh.sync(model)
        self.assertEqual(presenter.plan(model, fresh)["word"], "弃置")
        for way, word in (("turn", "确定"), ("vigour", "确定"), ("discard", "弃置")):
            fresh = presenter.Choice()
            fresh.sync(model)
            presenter.click_button(model, fresh, way)
            with self.subTest(way=way):
                self.assertEqual(presenter.plan(model, fresh)["word"], word)
                presenter.click_seat(model, fresh, "AI4")
                self.assertEqual(presenter.plan(model, fresh)["word"], word)
        self.walk(opened(SEGMENT_GAMES["reyan"], "reyan")[2], [
            (lambda m, c: presenter.click_button(m, c, "discard"), None,
             S("【热焰】已选弃置一张牌：弃置一张牌。", "reyan", options=["discard"], clickable=cards,
             buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)])),
            (lambda m, c: presenter.click_card(m, c, card(m, "顺手牵羊")["id"]), None, S("【热焰】已选弃置一张牌→ 【顺手牵羊】：选择此火焰伤害的目标。",
              "reyan", options=["discard", "discard:card:diamonds_3_standard_2"], clickable=cards,
              targetable=["AI3", "AI1", "AI2", "AI4"],
              buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【热焰】已选弃置一张牌→ 【顺手牵羊】→ 勾魂眼", "reyan",
             options=["discard", "discard:card:diamonds_3_standard_2", "target:AI4"], clickable=cards,
             targetable=["AI3", "AI1", "AI2", "AI4"], targeted=["AI4"],
             buttons=[('discard', '弃置一张牌', False), ('vigour', '失去1点体力', False), ('turn', '翻面', False)],
             answer=K(["discard", "discard:card:diamonds_3_standard_2", "target:AI4"]))),

        ])   # the 军争 deck: re-pinned (2026-12-23)

    def test_the_place_of_a_段_that_takes_a_card_of_another_s_is_answered_in_the_tray_once_its_way_is_taken(self):
        """戏法 (指定一名其他角色，然后交换其装备区里相同位置的牌，或获得其一张手牌，然后交给其一张手牌): the place of the
        slot is answered in the tray, and only on the way of the swap -- until then no tray stands (the cards it would hold
        belong to a place the 段 is not asking in yet), and what it holds is what the seat chosen wears, not what the others
        do.  On the way of the trade the 段 has two places and no tray; its message is what the place it is asking in asks."""
        cards = ["顺手牵羊♠J", "万箭齐发♥A", "藤甲♣2", "兵粮寸断♣4", "决斗♦A"]   # the 军争 deck: the hand of that game (2026-12-23)

        model = opened(SEGMENT_GAMES["xifa"], "xifa")[2]
        fresh = presenter.Choice()
        fresh.sync(model)
        self.assertEqual(said_tray(presenter.plan(model, fresh)["tray"]), None)
        self.walk(model, [
            (lambda m, c: None, None,
             S("戏法　指定一名其他角色。", "xifa", dim=["顺手牵羊♠J", "万箭齐发♥A", "藤甲♣2", "兵粮寸断♣4", "决斗♦A"],
             targetable=["AI1", "AI2", "AI4", "AI3"])),
            (lambda m, c: presenter.click_seat(m, c, "AI1"), None,
             S("【戏法】已选宝石海星：选择一项。", "xifa", options=["target:AI1"], dim=["顺手牵羊♠J", "万箭齐发♥A", "藤甲♣2", "兵粮寸断♣4", "决斗♦A"],
             targetable=["AI1", "AI2", "AI4", "AI3"], targeted=["AI1"], buttons=[('trade', '获得其一张手牌，然后交给其一张手牌', False)])),   # the 军争 deck: 预言鸟 wears nothing, so no swap here
            (lambda m, c: presenter.click_button(m, c, "trade"), None, S("【戏法】已选宝石海星→ 获得其一张手牌，然后交给其一张手牌", "xifa",
              options=["target:AI1", "trade"], dim=["顺手牵羊♠J", "万箭齐发♥A", "藤甲♣2", "兵粮寸断♣4", "决斗♦A"],
              targetable=["AI1", "AI2", "AI4", "AI3"], targeted=["AI1"],
              buttons=[('trade', '获得其一张手牌，然后交给其一张手牌', False)], answer=K(["target:AI1", "trade"]))),

        ])
        table, play, model = opened(SEGMENT_GAMES["xifa"], "xifa")
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_seat(model, choice, "AI3")
        self.assertEqual(said_tray(presenter.plan(model, choice)["tray"]), None)          # the slot is not asked in yet
        presenter.click_button(model, choice, "swap")
        tray = said_tray(presenter.plan(model, choice)["tray"])
        self.assertEqual((tray[0], tray[1], tray[2]),
                         ("pick", "戏法", "交换相同位置的牌：选择其装备区的一张牌。"))
        self.assertEqual(tray[5], (("shown", "展示牌", (("take:card:diamonds_K_standard_2", "紫骍♦K", ""),)),))   # the pool of 110 (2026-12-24)
        presenter.click_tray(model, choice, "shown", 0)
        self.assertEqual(hinted(model, choice), ("已选袋龙→ 交换与其装备区里相同位置的牌→ 【紫骍】", "点「确定」"))
        self.assertEqual(presenter.use(model, choice), K(["target:AI3", "swap", "take:card:diamonds_K_standard_2"]))


    def test_借刀杀人_s_wielder_and_the_aim_of_its_杀_may_name_the_same_seat_and_the_plate_is_the_place_asked_in(self):
        """恶作 (勾魂眼) as 借刀杀人: the wielder and whom its 【杀】 is for can be the same seat -- the ids of the two places
        are kept apart (``aim:`` before the aim's; the same id in two places is offered in two places, and the 段 would not be
        laid).  A click on a plate both places can take is the place the 段 is asking in now: the aim's, not the wielder's."""
        model = opened(SEGMENT_GAMES["ezuo"], "ezuo")[2]
        told = presenter.segment_of(model["request"])
        self.assertEqual([place["kind"] for place in told],
                         ["ezuo:card", "ezuo:kind", "ezuo:target", "ezuo:target:aim", "ezuo:target:more"])
        self.assertEqual(sorted(option["id"] for option in model["request"]["options"] if option.get("seat")
                                and option["id"].startswith("aim:")),
                         ["aim:AI1", "aim:AI2", "aim:AI3", "aim:AI4", "aim:P1"])   # the pool of 110 (2026-12-24)
        self.walk(model, [
            (lambda m, c: None, None,
             S("恶作　将一张红色基本牌当非延时锦囊使用。", "ezuo", clickable=["火杀♦4", "闪♦10"], dim=["赤兔♥5", "顺手牵羊♦3"])),
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]), None,
             S("【恶作】已选【闪】：当哪种锦囊牌使用？", "ezuo", options=["use:card:diamonds_10_contention_1"], clickable=["火杀♦4", "闪♦10"],
             dim=["赤兔♥5", "顺手牵羊♦3"],
             buttons=[('duel', '当【决斗】使用', False), ('dismantle', '当【过河拆桥】使用', False), ('steal', '当【顺手牵羊】使用', False), ('draw_two', '当【无中生有】使用', False), ('borrow_sword', '当【借刀杀人】使用', False), ('barbarians', '当【南蛮入侵】使用', False), ('arrows', '当【万箭齐发】使用', False), ('peach_garden', '当【桃园结义】使用', False), ('harvest', '当【五谷丰登】使用', False), ('fire_attack', '当【火攻】使用', False), ('iron_chain', '当【铁索连环】使用', False)])),
            (lambda m, c: presenter.click_button(m, c, "borrow_sword"), None,
             S("【恶作】已选【闪】→ 当【借刀杀人】使用：将【闪】（♦10）当【借刀杀人】用于…", "ezuo",
             options=["use:card:diamonds_10_contention_1", "borrow_sword"], clickable=["火杀♦4", "闪♦10"],
             dim=["赤兔♥5", "顺手牵羊♦3"], targetable=["AI2", "AI4"],
             buttons=[('duel', '当【决斗】使用', False), ('dismantle', '当【过河拆桥】使用', False), ('steal', '当【顺手牵羊】使用', False), ('draw_two', '当【无中生有】使用', False), ('borrow_sword', '当【借刀杀人】使用', False), ('barbarians', '当【南蛮入侵】使用', False), ('arrows', '当【万箭齐发】使用', False), ('peach_garden', '当【桃园结义】使用', False), ('harvest', '当【五谷丰登】使用', False), ('fire_attack', '当【火攻】使用', False), ('iron_chain', '当【铁索连环】使用', False)])),
            (lambda m, c: presenter.click_seat(m, c, "AI3"), None,
             S("【恶作】已选【闪】→ 当【借刀杀人】使用：将【闪】（♦10）当【借刀杀人】用于…", "ezuo",
             options=["use:card:diamonds_10_contention_1", "borrow_sword"], clickable=["火杀♦4", "闪♦10"],
             dim=["赤兔♥5", "顺手牵羊♦3"], targetable=["AI2", "AI4"],
             buttons=[('duel', '当【决斗】使用', False), ('dismantle', '当【过河拆桥】使用', False), ('steal', '当【顺手牵羊】使用', False), ('draw_two', '当【无中生有】使用', False), ('borrow_sword', '当【借刀杀人】使用', False), ('barbarians', '当【南蛮入侵】使用', False), ('arrows', '当【万箭齐发】使用', False), ('peach_garden', '当【桃园结义】使用', False), ('harvest', '当【五谷丰登】使用', False), ('fire_attack', '当【火攻】使用', False), ('iron_chain', '当【铁索连环】使用', False)])),
            # the aim's place offers 摔角鹰人 and 预言鸟; the plate of 摔角鹰人 is the aim's, not the wielder's
            (lambda m, c: presenter.click_seat(m, c, "AI4"), None,
             S("【恶作】已选【闪】→ 当【借刀杀人】使用→ 洛托姆：其【杀】用于…", "ezuo",
             options=["use:card:diamonds_10_contention_1", "borrow_sword", "target:AI4"], clickable=["火杀♦4", "闪♦10"],
             dim=["赤兔♥5", "顺手牵羊♦3"], targetable=["AI2", "AI4", "AI3", "AI1", "P1", "AI2"], targeted=["AI4"],
             buttons=[('duel', '当【决斗】使用', False), ('dismantle', '当【过河拆桥】使用', False), ('steal', '当【顺手牵羊】使用', False), ('draw_two', '当【无中生有】使用', False), ('borrow_sword', '当【借刀杀人】使用', False), ('barbarians', '当【南蛮入侵】使用', False), ('arrows', '当【万箭齐发】使用', False), ('peach_garden', '当【桃园结义】使用', False), ('harvest', '当【五谷丰登】使用', False), ('fire_attack', '当【火攻】使用', False), ('iron_chain', '当【铁索连环】使用', False)])),

        ])
        table, play, model = opened(SEGMENT_GAMES["ezuo"], "ezuo")
        choice = presenter.Choice()
        choice.sync(model)
        presenter.click_card(model, choice, card(model, "闪")["id"])

        presenter.click_button(model, choice, "borrow_sword")
        presenter.click_seat(model, choice, "AI2")
        presenter.click_seat(model, choice, "AI4")
        self.assertEqual(presenter.use(model, choice),
                         K(["use:card:diamonds_10_contention_1", "borrow_sword", "target:AI2", "aim:AI4"]))   # the pool of 110 (2026-12-24)

        transition = table.step(table.pending.id, presenter.use(model, choice))
        self.assertIn("勾魂眼发动恶作，使用【借刀杀人】。",
                      [event["text"] for event in transition.events if event["kind"] == "log"])
        # … and the game goes on past that cue: the trick is settled for both seats (马超, asked for a 【杀】 at 洛托姆,
        # gives its weapon up) and the person's play phase is waited for again.  Until 2026-12-22 the aim was left out

        # of the seats the card was used at, and the engine came apart at the cue after the answer -- the server put the
        # page back at the set-up (seen in a real game on the page: there this test stopped at the cue before it).
        # What a probe printed (``tmp/seg2/probe_borrow_table.py`` of the round's folder).
        stops = []
        while transition.request is not None and not (transition.request.seat == HUMAN and transition.request.kind == PLAY):
            stops.append((transition.request.kind, transition.request.seat))
            transition = table.step(transition.request.id, {"type": "presented"} if transition.request.kind == PRESENT
                                    else table.computer_answer(transition.request))
        self.assertEqual(stops, [("present", None)] * 3)
        after = game_view(table, self.theme, after=play["seq"])
        self.assertEqual(([item["name"] for item in after["hand"]], after["request"]["kind"], after["request"]["seat"]),
                         (["雌雄双股剑", "赤兔", "顺手牵羊", "火杀"], "play", "P1"))   # the pool of 110 (2026-12-24)
        self.assertEqual([line["text"] for line in after["log"][-3:]],
                         ["勾魂眼发动恶作，使用【借刀杀人】。", "无懈响应链结束，当前目标的锦囊效果生效。",
                          "勾魂眼因借刀杀人取得马超的武器；武器收入手牌。"])


    def test_what_the_places_of_a_段_say_come_to_the_page_with_a_suit_as_its_sign(self):
        """A place of a 段 says what it asks in the rules' own words, and at times names the card chosen before it in the
        engine's way of naming a card -- 恶作 as 借刀杀人: 将【杀】（hearts:10）当【借刀杀人】用于… -- and a page reads a place's
        words straight into its lines.  A page writes a suit as its sign and never as its word (the user's word,
        2026-12-11), as it does for the words of a prompt and for the log: the model carries each place's words in signs
        already (``asked_context``), so both pages say （♥10）.  Until 2026-12-22 the 段 said the word where the prompt it
        replaced had said the sign (seen in a real game on the page: 将【闪】（diamonds:J）当【决斗】用于…).  What a probe
        printed (``tmp/seg2/probe_signs.py`` of the round's folder)."""
        table, play, model = opened(SEGMENT_GAMES["ezuo"], "ezuo")
        raw = table.pending.context["segment"]
        told = model["request"]["context"]["segment"]
        # the rules' words name the card the engine's way; the model's are the same words with the sign
        self.assertEqual([place["message"] for place in raw],
                         ["将一张红色基本牌当非延时锦囊使用。", "当哪种锦囊牌使用？", "将【火杀】（diamonds:4）当【决斗】用于…", "其【杀】用于…",
                          "再指名一名角色（可不选）。"])   # the rebase's 借刀杀人 asks its extra seat in the same 段 (2026-12-24)
        self.assertEqual([place["message"] for place in told],
                         ["将一张红色基本牌当非延时锦囊使用。", "当哪种锦囊牌使用？", "将【火杀】（♦4）当【决斗】用于…", "其【杀】用于…",
                          "再指名一名角色（可不选）。"])
        self.assertEqual(told[2]["says"], {   # the pool of 110: both red basic cards of the hand, six ways each (2026-12-24)
            "duel use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【决斗】用于…",
            "dismantle use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【过河拆桥】用于…",
            "steal use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【顺手牵羊】用于…",
            "borrow_sword use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【借刀杀人】用于…",
            "fire_attack use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【火攻】用于…",
            "iron_chain use:card:diamonds_4_contention_1": "将【火杀】（♦4）当【铁索连环】用于…",
            "duel use:card:diamonds_10_contention_1": "将【闪】（♦10）当【决斗】用于…",
            "dismantle use:card:diamonds_10_contention_1": "将【闪】（♦10）当【过河拆桥】用于…",
            "steal use:card:diamonds_10_contention_1": "将【闪】（♦10）当【顺手牵羊】用于…",
            "borrow_sword use:card:diamonds_10_contention_1": "将【闪】（♦10）当【借刀杀人】用于…",
            "fire_attack use:card:diamonds_10_contention_1": "将【闪】（♦10）当【火攻】用于…",
            "iron_chain use:card:diamonds_10_contention_1": "将【闪】（♦10）当【铁索连环】用于…"})

        for before, after in zip(raw, told):
            self.assertEqual(after["message"], presenter.in_signs(before["message"]))
            self.assertEqual(after.get("says", {}), {way: presenter.in_signs(said) for way, said in before.get("says", {}).items()})
        # what is read off them, by a page's own reading (the two short lines by the keys): the way of 借刀杀人
        choice = self.walk(model, [
            (lambda m, c: None, None, ("恶作", "将一张红色基本牌当非延时锦囊使用。")),
            (lambda m, c: presenter.click_card(m, c, card(m, "火杀")["id"]), None, ("已选【火杀】", "当哪种锦囊牌使用？")),
            (lambda m, c: presenter.click_button(m, c, "borrow_sword"), None,
             ("已选【火杀】→ 当【借刀杀人】使用", "将【火杀】（♦4）当【借刀杀人】用于…")),
        ], as_said=hinted)
        self.assertEqual(presenter.plan(model, choice)["context"],
                         "【恶作】已选【火杀】→ 当【借刀杀人】使用：将【火杀】（♦4）当【借刀杀人】用于…")   # the 军争 deck
        # the other ways of the trick's place, the card down alone again before each
        for trick, words in (("duel", "决斗"), ("dismantle", "过河拆桥"), ("borrow_sword", "借刀杀人")):
            presenter.click_card(model, choice, card(model, "火杀")["id"])          # up
            presenter.click_card(model, choice, card(model, "火杀")["id"])          # and down again
            presenter.click_button(model, choice, trick)
            with self.subTest(trick=trick):
                self.assertEqual(hinted(model, choice), (f"已选【火杀】→ 当【{words}】使用", f"将【火杀】（♦4）当【{words}】用于…"))
                self.assertEqual(presenter.plan(model, choice)["context"],
                                 f"【恶作】已选【火杀】→ 当【{words}】使用：将【火杀】（♦4）当【{words}】用于…")
        presenter.click_card(model, choice, card(model, "火杀")["id"])
        presenter.click_card(model, choice, card(model, "火杀")["id"])
        presenter.click_button(model, choice, "draw_two")                          # a trick for nobody
        self.assertEqual(hinted(model, choice), ("已选【火杀】→ 当【无中生有】使用", "点「使用」，或换一项"))

        # and nowhere in what the model carries of the 段 is a suit written as its word
        for model_ in (model, game_view(table, self.theme, after=play["seq"])):
            said = json.dumps(model_["request"]["context"]["segment"], ensure_ascii=False)
            self.assertIsNone(presenter.NOTED.search(said), said)
        self.assertEqual(presenter.asked_context({"pool": [1, 2]}), {"pool": [1, 2]})   # no 段: the context as it is


WINDOWED = ("arrows", "barbarians", "borrow_sword", "dismantle", "draw_two", "duel", "harvest", "indulgence", "lightning",
            "negate", "peach_garden", "shan", "steal", "tao")
"""The kinds of card whose picture the theme had until 2026-12-19: the picture in the middle of a card, in a window of the page's
own card (taken from pixel-sanguosha by ``tools/make_art.py``).  A model written by that theme says ``art`` for them and None for
the rest; the page draws such a model as it did then, for a picture that is not described in ``faces.json`` is never a face."""
NOT_YET: tuple[str, ...] = ()
"""Empty since 2026-12-23: the 军争 kinds arrived and every face of the pack is a face of a kind of the rules (the
seven the pack had under other names were renamed to the kind's own id)."""
OF_THE_PACK = tuple(sorted({card.kind_id for card in card_data.C01_DEFINITIONS}))
"""The kinds of the pack 万象天境 (2026-12-23): eighteen until 2027-01-03, twenty-three since -- the four auras 顺风, 水流环, 光墙 and
反射壁 and the trick 替身 came with the user's new texts of the pack."""
FACED_OF_THE_PACK = ("sunny_day", "rain_dance", "sandstorm", "snowscape", "electric_terrain", "grassy_terrain",
                     "psychic_terrain", "misty_terrain", "spikes", "stealth_rock", "toxic_spikes", "sticky_web",
                     "haze", "mist", "safeguard", "heal_bell", "defog", "rapid_spin")
"""The eighteen kinds of the pack the user's faces name (2026-12-25: the sixteen environments, 治愈铃声 an aura then; 2026-12-27:
清除浓雾 and 高速旋转).  The faces print the names of that day -- 求雨, 清除浓雾, 治愈铃声 as an aura --, and the five kinds of
2027-01-03 have none yet (``PAPER_OF_THE_PACK``; ``docs/PENDING_ISSUES.md``)."""
PAPER_OF_THE_PACK = tuple(sorted(kind for kind in OF_THE_PACK if kind not in FACED_OF_THE_PACK))
"""Empty from 2026-12-27 to 2027-01-03; since then the five kinds the user has given no face for yet: paper cards."""
SEALED = {"crossbow": 1, "double_swords": 2, "qinggang_sword": 2, "frost_sword": 2, "qinglong_blade": 3, "serpent_spear": 3,
          "axe": 3, "halberd": 4, "kirin_bow": 5, "guzhu_dao": 2, "zhuque_fan": 4}
"""What the seal of a weapon's face says: how far it reaches."""


def before_faces(view: dict) -> dict:
    """A card as a model written before there were faces (2026-12-19) carries it: no ``face``, and a picture only where the
    theme had one then -- the page draws it as it drew that day, the picture in a window."""
    view = {key: value for key, value in view.items() if key != "face"}
    view["art"] = view["art"] if view["kind"] in WINDOWED else None
    return view


class DragTests(unittest.TestCase):
    """A card of the hand dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用): ``presenter.drag_of`` says
    what letting it go comes to by where, ``presenter.drop_card`` what came of it.  The stops are real ones, played by the frozen
    computer; the seeds are what ``tmp/probe_drag_seeds.py`` of the round's folder printed and the values what
    ``tmp/probe_drag_expect.py`` did."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

        def holds(kind: str):
            return lambda model: any(piece["kind"] == kind for piece in model["hand"])

        # 刘备: 雷杀, 万箭齐发, 闪, 藤甲
        cls.arrows = first_stop(dict(FIVE, seed=20261211), PLAY, where=holds("arrows"))
        # 甘宁, wounded (the 桃 can be used): 火攻, 桃, 无中生有, 无中生有, 决斗
        cls.wounded = first_stop(dict(FIVE, seed=BASE_SEED), PLAY, where=holds("draw_two"))
        # 太阳精灵: 借刀杀人, 铁索连环, 火杀 (the pool of all the heroes)
        cls.chain = first_stop(dict(FIVE, seed=20261208, hero_pool="all"), PLAY, where=holds("iron_chain"))
        # a window of 无懈可击: a card of the hand answers it
        cls.prompt = first_stop(dict(FIVE, seed=BASE_SEED), PROMPT, None, lambda model: any(
            piece.get("option") for piece in model["hand"]))
        # a 杀 answered by a 闪 of the hand (刘备 is asked), and a 决斗 answered by 武圣 (关羽 is asked):
        # response prompts, 2026-12-26, are where a drag of the hand answers too
        cls.flash_ask = first_stop(dict(FIVE, seed=20261211, identity="loyalist"), PROMPT, None, lambda model: any(
            (piece.get("option") or "").startswith("flash:") for piece in model["hand"]))
        cls.kill_ask = first_stop(dict(mode="duel", difficulty="medium", seed=20261212), PROMPT, None, lambda model: any(
            (piece.get("option") or "").startswith("kill:") for piece in model["hand"]))
        cls.peach_ask = first_stop(dict(FIVE, seed=20261208, identity="rebel"), PROMPT, None, lambda model: any(
            (piece.get("option") or "").startswith("peach:") for piece in model["hand"]))
        # the discard (a prompt of cost): answered by the click, never by a drag
        cls.discard = first_stop(dict(mode="duel", difficulty="medium", seed=20261211), PROMPT, None, lambda model: any(
            (piece.get("option") or "").startswith("discard:") for piece in model["hand"]))

    @staticmethod
    def fresh(model: dict) -> presenter.Choice:
        choice = presenter.Choice()
        choice.sync(model)
        return choice

    def test_a_whole_target_trick_is_used_the_moment_its_card_is_clicked(self) -> None:
        """万箭齐发 names every seat it is for by rule: the click uses it (2026-12-31, the user's word: 它默认就是
        全体目标，不应该需要手动选择) -- until 2026-12-25 the click chose it and 「使用」 sent it."""
        model = self.arrows
        self.assertTrue(all("whole" not in action for action in model["request"]["actions"]))
        whole = card(model, "万箭齐发")["id"]
        self.walk(model, [
            (lambda m, c: None, None,
             S(presenter.PLAYING, clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"])),
            (lambda m, c: presenter.click_card(m, c, whole), A("play:arrows:card:hearts_A_standard_2"),
             S("已选【万箭齐发】：点「使用」", cards=["万箭齐发♥A"], clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"],
               answer=A("play:arrows:card:hearts_A_standard_2"))),
            (lambda m, c: presenter.use(m, c), A("play:arrows:card:hearts_A_standard_2"), SAME),
        ])

    def walk(self, model: dict, steps) -> presenter.Choice:
        """Do each step on a choice in step with ``model``, and hold the plan to what the probe said (``ChoiceTests.walk``)."""
        choice = self.fresh(model)
        before = None
        for do, returned, plan in steps:
            with self.subTest(step=do):
                self.assertEqual(do(model, choice), returned)
                if plan is not SAME:
                    self.assertEqual(said(model, choice), plan)
                    before = plan
                else:
                    self.assertEqual(said(model, choice), before)
        return choice

    def test_a_card_that_names_no_seat_is_let_go_on_the_table_and_nowhere_else(self) -> None:
        """万箭齐发, 桃, 无中生有 and a card put on name no seat to choose: the middle of the table takes them, and the answer is
        what the click on the card and 「使用」 would give; any seat refuses them; let go where it is not wanted nothing is
        chosen that was not."""
        labels = {action["id"]: action["label"] for action in self.arrows["request"]["actions"]}
        whole = card(self.arrows, "万箭齐发")["id"]
        choice = self.fresh(self.arrows)
        drag = presenter.drag_of(self.arrows, choice, whole)
        self.assertEqual(drag, {"card": whole, "table": A("play:arrows:card:hearts_A_standard_2"), "seats": []})
        self.assertEqual(labels[drag["table"]["id"]], "使用【万箭齐发】")
        self.assertEqual(choice.data(), self.fresh(self.arrows).data())            # asking does not touch the choice
        self.assertIsNone(presenter.drop_card(self.arrows, choice, whole, "AI1"))  # a seat: given up
        self.assertEqual(said(self.arrows, choice), S(presenter.PLAYING, clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"]))
        self.assertEqual(presenter.drop_card(self.arrows, choice, whole, "P1"), None)   # the person's own seat likewise
        self.assertEqual(presenter.drop_card(self.arrows, choice, whole, presenter.TABLE), A("play:arrows:card:hearts_A_standard_2"))
        self.assertEqual(said(self.arrows, choice), S("已选【万箭齐发】：点「使用」", cards=["万箭齐发♥A"],
                                                      clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"],
                                                      answer=A("play:arrows:card:hearts_A_standard_2")))
        # 桃 (used on the person's own seat), 无中生有 and an equipment card of the wounded 甘宁
        model = self.wounded
        for name, suit, rank, kind, answer in (("桃", None, None, "tao", "play:tao:card:hearts_8_standard_1"),
                                               ("无中生有", "hearts", "9", "draw_two", "play:draw_two:card:hearts_9_standard_2"),
                                               ("无中生有", "hearts", "J", "draw_two", "play:draw_two:card:hearts_J_standard_2")):
            with self.subTest(card=name):
                piece = card(model, name, suit, rank)
                self.assertEqual(presenter.drag_of(model, self.fresh(model), piece["id"]),
                                 {"card": piece["id"], "table": A(answer), "seats": []})
                self.assertEqual(presenter.drop_card(model, self.fresh(model), piece["id"], presenter.TABLE), A(answer))
                self.assertIsNone(presenter.drop_card(model, self.fresh(model), piece["id"], "AI4"))
        armour = next(piece for piece in self.arrows["hand"] if piece["kind"] == "tengjia")
        self.assertEqual(presenter.drag_of(self.arrows, self.fresh(self.arrows), armour["id"]),
                         {"card": armour["id"], "table": A(f"equip:tengjia:{armour['id']}"), "seats": []})

    def test_a_card_that_is_for_a_seat_is_let_go_on_a_legal_seat_and_given_up_elsewhere(self) -> None:
        """雷杀 names two seats: each takes it and the answer is what the click on the card, the click on the seat and 「使用」
        give; the table and the person's own seat refuse it; a card that is for every other seat names them in the order the
        actions do (决斗, 火攻)."""
        model = self.arrows
        who = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
        kill = card(model, "雷杀")["id"]
        choice = self.fresh(model)
        drag = presenter.drag_of(model, choice, kill)
        self.assertEqual(drag, {"card": kill, "table": None, "seats": [["AI1", A("play:kill:card:spades_5_contention_1:AI1")],
                                                                        ["AI3", A("play:kill:card:spades_5_contention_1:AI3")]]})
        self.assertEqual([who[seat] for seat, _ in drag["seats"]], ["张飞", "曹操"])
        self.assertEqual(choice.data(), self.fresh(model).data())
        self.assertIsNone(presenter.drop_card(model, choice, kill, presenter.TABLE))     # the table: given up
        self.assertIsNone(presenter.drop_card(model, choice, kill, "P1"))                # not a legal seat: given up
        self.assertIsNone(presenter.drop_card(model, choice, kill, "AI2"))
        self.assertEqual(said(model, choice), S(presenter.PLAYING, clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"]))
        self.assertEqual(presenter.drop_card(model, choice, kill, "AI3"), A("play:kill:card:spades_5_contention_1:AI3"))
        self.assertEqual(said(model, choice), S("已选【雷杀】→ 曹操", cards=["雷杀♠5"], targets=["AI3"],
                                                clickable=["雷杀♠5", "万箭齐发♥A", "藤甲♣2"], dim=["闪♥2"],
                                                targetable=["AI1", "AI3"], targeted=["AI3"],
                                                answer=A("play:kill:card:spades_5_contention_1:AI3")))
        clicked = self.fresh(model)                      # the click way comes to the same choice
        presenter.click_card(model, clicked, kill)
        presenter.click_seat(model, clicked, "AI3")
        self.assertEqual((said(model, clicked), presenter.use(model, clicked)),
                         (said(model, choice), A("play:kill:card:spades_5_contention_1:AI3")))
        wounded = self.wounded
        for name in ("决斗", "火攻"):
            piece = card(wounded, name)
            self.assertEqual([seat for seat, _ in presenter.drag_of(wounded, self.fresh(wounded), piece["id"])["seats"]],
                             ["AI4", "AI3", "AI1", "AI2"])
            self.assertIsNone(presenter.drag_of(wounded, self.fresh(wounded), piece["id"])["table"])

    def test_a_drop_names_borrow_swords_second_seat_as_the_click_does(self) -> None:
        """PENDING 136 (2027-01-01, the user's word: 拖到第一人时，和点击第一人应该逻辑效果一样): the 借刀杀人 let go on
        the first of its two seats stands as a click's would, and let go on another then, the answer is the one the
        two clicks give -- a drop names the second, it does not put the card down again.  Before, a drop built the
        choice afresh and the seat that stood was lost."""
        model = first_stop(dict(FIVE, seed=20261208, hero_pool="all"), PLAY,
                           where=lambda m: any(piece["name"] == "借刀杀人" for piece in m["hand"]))
        borrow = card(model, "借刀杀人")["id"]
        clicked1 = self.fresh(model)
        presenter.click_card(model, clicked1, borrow)
        presenter.click_seat(model, clicked1, "AI2")
        dropped = self.fresh(model)
        presenter.click_card(model, dropped, borrow)
        presenter.drop_card(model, dropped, borrow, "AI2")
        self.assertEqual((dropped.cards, dropped.targets, presenter.plan(model, dropped)["hint"]),
                         (clicked1.cards, clicked1.targets, presenter.plan(model, clicked1)["hint"]))
        clicked = clicked1
        answer = presenter.drop_card(model, dropped, borrow, "AI3")
        self.assertEqual(answer, A("play:borrow_sword:card:clubs_K_standard_1:AI2:AI3"))
        self.assertEqual((dropped.targets, presenter.plan(model, dropped)["hint"]),
                         (["AI2", "AI3"], "已选【借刀杀人】→ 马超、百变怪"))

    def test_what_was_chosen_before_stands_through_a_drag_that_is_given_up_and_gives_way_to_one_that_is_not(self) -> None:
        """决斗 is down with 张飞 chosen; the 桃 dragged and let go on a seat changes nothing; let go on the table it is the 桃 that is
        down now.  The card that is down, dragged to another legal seat, is for that seat; dragged to the table, where it is not
        wanted, it stays as it was."""
        model = self.wounded
        tao, duel = card(model, "桃")["id"], card(model, "决斗")["id"]
        choice = self.fresh(model)
        presenter.click_card(model, choice, duel)
        presenter.click_seat(model, choice, "AI4")
        everything = ["火攻♥2", "桃♥8", "无中生有♥9", "无中生有♥J", "决斗♣A"]
        before = said(model, choice)
        self.assertEqual(before, S("已选【决斗】→ 张飞", cards=["决斗♣A"], targets=["AI4"], clickable=everything,
                                   targetable=["AI4", "AI3", "AI1", "AI2"], targeted=["AI4"],
                                   answer=A("play:duel:card:clubs_A_standard_2:AI4")))
        self.assertIsNone(presenter.drop_card(model, choice, tao, "AI4"))
        self.assertEqual(said(model, choice), before)
        self.assertEqual(presenter.drop_card(model, choice, tao, presenter.TABLE), A("play:tao:card:hearts_8_standard_1"))
        self.assertEqual(said(model, choice), S("已选【桃】：点「使用」", cards=["桃♥8"], clickable=everything,
                                                answer=A("play:tao:card:hearts_8_standard_1")))
        choice = self.fresh(model)
        presenter.click_card(model, choice, duel)
        presenter.click_seat(model, choice, "AI4")
        self.assertIsNone(presenter.drop_card(model, choice, duel, presenter.TABLE))
        self.assertEqual(said(model, choice), before)
        self.assertEqual(presenter.drop_card(model, choice, duel, "AI3"), A("play:duel:card:clubs_A_standard_2:AI3"))
        self.assertEqual(said(model, choice), S("已选【决斗】→ 大乔", cards=["决斗♣A"], targets=["AI3"], clickable=everything,
                                                targetable=["AI4", "AI3", "AI1", "AI2"], targeted=["AI3"],
                                                answer=A("play:duel:card:clubs_A_standard_2:AI3")))

    def test_铁索连环_is_recast_on_the_table_and_let_go_on_the_person_s_own_seat_or_another(self) -> None:
        """铁索连环 is used at a seat -- the person's own among them -- or recast, which names no seat: the middle of the table is the
        recast (what 「使用」 sends with the card alone, as before); the person's own seat takes it like any other."""
        model = self.chain
        who = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
        chain = card(model, "铁索连环")["id"]
        use = f"play:iron_chain:{chain}"
        drag = presenter.drag_of(model, self.fresh(model), chain)
        self.assertEqual(drag, {"card": chain, "table": A(f"recast:{chain}"),
                                "seats": [[seat, A(f"{use}:{seat}")] for seat in ("AI3", "AI1", "AI2", "AI4", "P1")]})
        self.assertEqual([who[seat] for seat, _ in drag["seats"]], ["百变怪", "哲尔尼亚斯", "马超", "勾魂眼", "太阳精灵"])
        choice = self.fresh(model)
        self.assertEqual(presenter.drop_card(model, choice, chain, presenter.TABLE), A(f"recast:{chain}"))
        self.assertEqual((said(model, choice), hinted(model, choice)), (
            S("已选【铁索连环】：点「使用」，或先点一个角色", cards=["铁索连环♣K"],
              clickable=["借刀杀人♣K", "铁索连环♣K", "火杀♦4"], targetable=["AI3", "AI1", "AI2", "AI4", "P1"],
              answer=A(f"recast:{chain}")), ("已选【铁索连环】", "点「使用」，或先点一个角色")))
        choice = self.fresh(model)
        self.assertEqual(presenter.drop_card(model, choice, chain, "P1"), A(f"{use}:P1"))
        self.assertEqual(said(model, choice), S("已选【铁索连环】→ 太阳精灵", cards=["铁索连环♣K"], targets=["P1"],
                                                clickable=["借刀杀人♣K", "铁索连环♣K", "火杀♦4"],
                                                targetable=["AI3", "AI1", "AI2", "AI4", "P1"], targeted=["P1"], answer=A(f"{use}:P1")))
        choice = self.fresh(model)
        self.assertEqual(presenter.drop_card(model, choice, chain, "AI3"), A(f"{use}:AI3"))
        self.assertEqual(choice.targets, ["AI3"])

    def test_借刀杀人_let_go_on_its_first_seat_stays_chosen_for_the_second(self) -> None:
        """借刀杀人 names two seats: let go on one it is the first of them -- nothing is answered, the card and the seat stay chosen and
        the line says one more is to be clicked; that click and 「使用」 finish it as they do after a click."""
        model = self.chain
        borrow = card(model, "借刀杀人")["id"]
        drag = presenter.drag_of(model, self.fresh(model), borrow)
        self.assertEqual(drag, {"card": borrow, "table": None,
                                "seats": [[seat, None] for seat in ("AI2", "AI3", "AI1", "AI4", "P1")]})
        choice = self.fresh(model)
        self.assertIsNone(presenter.drop_card(model, choice, borrow, "AI2"))
        self.assertEqual(said(model, choice), S("已选【借刀杀人】→ 马超：再点一名角色", cards=["借刀杀人♣K"], targets=["AI2"],
                                                clickable=["借刀杀人♣K", "铁索连环♣K", "火杀♦4"],
                                                targetable=["AI2", "AI3", "AI1", "AI4", "P1"], targeted=["AI2"]))
        self.assertEqual(hinted(model, choice), ("已选【借刀杀人】→ 马超", "再点一名角色"))
        self.assertIsNone(presenter.click_seat(model, choice, "AI3"))
        self.assertEqual(presenter.use(model, choice), A(f"play:borrow_sword:{borrow}:AI2:AI3"))

    def test_a_response_is_played_by_a_drag_to_the_table_and_nothing_else(self) -> None:
        """2026-12-26, the user's word: 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能。拖到牌桌松开即为打出.
        The stop is 刘备 asked for a 闪 (a window of kind ``flash``): the drag of the 闪 answers on the middle of the table
        what the click way answers, and there are no seats; a card of the hand that does not answer is not dragged.  A 决斗
        answered by 武圣: the card's way is the skill's (what its click answers), and the drag answers that one."""
        model, flash = self.flash_ask, card(self.flash_ask, "闪", rank="J")
        self.assertEqual(flash["option"], "flash:" + flash["id"])
        choice = self.fresh(model)
        self.assertEqual(presenter.drag_of(model, choice, flash["id"]),
                         {"card": flash["id"], "table": {"type": "choice", "ids": ["flash:" + flash["id"]]}, "seats": []})
        for other in (card(model, "火杀"), card(model, "藤甲")):
            self.assertIsNone(presenter.drag_of(model, choice, other["id"]))
        self.assertEqual(presenter.drop_card(model, choice, flash["id"], presenter.TABLE),
                         {"type": "choice", "ids": ["flash:" + flash["id"]]})
        self.assertEqual(choice.data()["chosen"], ["flash:" + flash["id"]])
        # the click way answers the same, and the key that confirms would send it
        clicked = self.fresh(model)
        presenter.click_card(model, clicked, flash["id"])
        view = presenter.plan(model, clicked)
        self.assertEqual((view["useOn"], view["answer"]), (True, {"type": "choice", "ids": ["flash:" + flash["id"]]}))
        # at a seat, nowhere: given up, nothing chosen
        for place in ("AI1", "nowhere"):
            given = self.fresh(model)
            self.assertIsNone(presenter.drop_card(model, given, flash["id"], place))
            self.assertEqual(given.data()["chosen"], [])
        # a 决斗 answered by a 杀 of the hand: the card's way is what its click answers, and the drag answers that one
        duel, kill_card = self.kill_ask, card(self.kill_ask, "杀", rank="J")
        self.assertEqual(kill_card["option"], "kill:" + kill_card["id"])
        choice = self.fresh(duel)
        self.assertEqual(presenter.drag_of(duel, choice, kill_card["id"]),
                         {"card": kill_card["id"], "table": {"type": "choice", "ids": ["kill:" + kill_card["id"]]}, "seats": []})
        self.assertIsNone(presenter.drag_of(duel, choice, card(duel, "闪电")["id"]))
        self.assertIsNone(presenter.drop_card(duel, choice, kill_card["id"], "AI1"))
        self.assertEqual(choice.data()["chosen"], [])
        self.assertEqual(presenter.drop_card(duel, choice, kill_card["id"], presenter.TABLE),
                         {"type": "choice", "ids": ["kill:" + kill_card["id"]]})
        # a 濒死救援 answered by a 桃 of the hand
        rescue, tao = self.peach_ask, card(self.peach_ask, "桃")
        self.assertEqual(tao["option"], "peach:" + tao["id"])
        self.assertEqual(presenter.drag_of(rescue, self.fresh(rescue), tao["id"]),
                         {"card": tao["id"], "table": {"type": "choice", "ids": ["peach:" + tao["id"]]}, "seats": []})

    def test_a_prompt_of_cost_is_answered_by_the_click_and_never_by_a_drag(self) -> None:
        """The discard (a prompt of cost), 仁德's give, the window of 无懈可击 under a skill chosen by its button: the hand answers
        by the click and the key that confirms, as it did before the drags (2026-12-25)."""
        for model in (self.discard,):
            choice = self.fresh(model)
            answering = [piece for piece in model["hand"] if piece.get("option")]
            self.assertTrue(answering)
            for piece in model["hand"]:
                self.assertIsNone(presenter.drag_of(model, choice, piece["id"]))
                self.assertIsNone(presenter.drop_card(model, choice, piece["id"], presenter.TABLE))
                self.assertIsNone(presenter.drop_card(model, choice, piece["id"], "AI1"))
            self.assertEqual(choice.data()["chosen"], [])          # and nothing of it was touched
            presenter.click_card(model, choice, answering[0]["id"])
            self.assertEqual(presenter.plan(model, choice)["useOn"], True)     # the click way answers the prompt
        # a window of 无懈可击: the card of the hand that answers IS dragged now (a response, above); what is not is a card
        # that cannot be clicked now, one not in the hand, and no request waited with
        model = self.prompt
        answering = next(piece["id"] for piece in model["hand"] if piece.get("option"))
        idle = self.fresh(model)
        for gone in ("card:nope", presenter.TABLE):
            self.assertIsNone(presenter.drag_of(model, idle, gone))
            self.assertIsNone(presenter.drop_card(model, idle, gone, presenter.TABLE))
        self.assertEqual(presenter.drag_of(dict(model, request=None), self.fresh(dict(model, request=None)),
                                           answering), None)
        # a skill chosen by its button stands: its cards are chosen within it
        spear = first_stop(dict(DUEL, hero="guanyu", seed=20261211), PLAY, where=lambda model_: any(
            action["skill"] == "serpent_spear" for action in model_["request"]["actions"]))
        choice = self.fresh(spear)
        presenter.click_skill(spear, choice, "serpent_spear")
        self.assertTrue(choice.by_skill)
        piece = spear["hand"][0]
        self.assertIsNone(presenter.drag_of(spear, choice, piece["id"]))
        self.assertIsNone(presenter.drop_card(spear, choice, piece["id"], presenter.TABLE))
        self.assertEqual((choice.cards, choice.skill, choice.by_skill), ([], "serpent_spear", True))

    def test_a_copy_of_a_choice_is_another_choice_with_lists_of_its_own(self) -> None:
        model = self.wounded
        choice = self.fresh(model)
        presenter.click_card(model, choice, card(model, "决斗")["id"])
        presenter.click_seat(model, choice, "AI4")
        copy_ = choice.copy()
        self.assertIsInstance(copy_, presenter.Choice)
        self.assertEqual(copy_.data(), choice.data())
        self.assertEqual(copy_.__dict__.keys(), choice.__dict__.keys())
        copy_.cards.append("card:x")
        copy_.targets.remove("AI4")
        self.assertEqual(choice.data(), {"asked": choice.asked, "cards": [card(model, "决斗")["id"]], "skill": None, "by_skill": False,
                                         "targets": ["AI4"], "chosen": [], "default": None, "as_kind": None})


class ArtTests(unittest.TestCase):
    """The art of a theme (stage L1, and the faces of the cards since 2026-12-20): what stands in its ``art`` directory,
    carried in the model as addresses and, for a face, as the places of its blanks."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

    @staticmethod
    def card_of(kind) -> dict:
        """A card of the kind ``kind``, as ``card_view`` gives one."""
        card_id = next(card_id for card_id, definition in card_data.CARD_BY_ID.items() if definition.kind_id == kind.kind_id)
        return card_view(card_id, Theme.load())

    def test_what_the_theme_has_is_what_stands_in_its_art_directory(self):
        art, root = self.theme.art, self.theme.directory / "art"
        self.assertEqual(art, presenter.find_art(self.theme.directory))
        self.assertEqual(art["card"], {path.stem: f"art/card/{path.name}" for path in sorted((root / "card").iterdir())})
        self.assertEqual(art["hero"], {path.stem: f"art/hero/{path.name}" for path in sorted((root / "hero").iterdir())})
        # the table and the back of a card are the UI kit's since 2026-12-20 (``art/table.png``); the frames of the keys are gone
        # with it: the kit draws its keys by the stylesheet, and a theme that has none says so (None)
        self.assertEqual((art["table"], art["card_back"], art["key"], art["key_gold"], art["font"]),
                         ("art/table.png", "art/card_back.png", None, None, "art/display.ttf"))
        self.assertEqual(art["faces"], presenter._faces(json.loads((root / presenter.FACES).read_text(encoding="utf-8"))))
        self.assertEqual(root / presenter.FACES, self.theme.directory / "art" / presenter.FACES)

    def test_every_card_has_its_face_and_the_model_says_where_the_page_may_write_on_it(self):
        """Since 2026-12-20 the theme has a face for every card of the rules -- the whole front of the card as one picture, out of
        the pack the user gave -- and no longer a picture for some only (until 2026-12-19 fourteen kinds had one, in a window of the
        page's own card, and 杀 and the equipment had none: NOTICE.md).  ``card_view`` says of each where the picture leaves room
        for the page (``face``: the pill of the index, the seal, the corner of the card, in parts of the picture) and what the seal
        is to say (``seal``: how far a weapon reaches, a mount's +1 or -1; nothing for any other card).  The eleven faces of cards
        the rules do not have yet are the theme's too, and no model carries them.  Every kind of the pack 万象天境 has its
        face since 2026-12-27 (the sixteen environments since 2026-12-25); no kind waits any more."""
        faces = self.theme.art["faces"]
        kinds = [kind.kind_id for kind in card_data.CARD_KINDS]
        self.assertEqual((len(OF_THE_PACK), len(PAPER_OF_THE_PACK), len(kinds), len(faces), len(self.theme.art["card"])),
                         (23, 5, 66, 61, 61))          # (18, 0, 61, 61, 61) until 2027-01-03
        self.assertEqual(sorted(set(faces) - set(kinds)), [])
        self.assertEqual(sorted(set(kinds) - set(faces)), list(PAPER_OF_THE_PACK))
        self.assertEqual(sorted(set(self.theme.art["card"]) - set(faces)), [])
        for kind in card_data.CARD_KINDS:
            with self.subTest(card=kind.kind_id):
                card = self.card_of(kind)
                if kind.kind_id in PAPER_OF_THE_PACK:
                    # the five the user has given no face for yet (2027-01-03): paper cards, as every kind was before 2026-12-20
                    self.assertEqual((card["art"], card["face"], card["name"]), (None, None, kind.name))
                    continue
                self.assertEqual(card["art"], f"art/card/{kind.kind_id}.png")
                self.assertEqual(card["face"], faces[kind.kind_id])
                self.assertEqual(sorted(card["face"]), ["corner", "round", "seal"])
                self.assertEqual(card["seal"], str(kind.reach) if kind.reach is not None else
                                 {"horse_plus_one": "+1", "horse_minus_one": "-1"}.get(kind.subtype or "", ""))
                self.assertEqual(self.theme.data["cards"][kind.kind_id]["seal"], card["seal"])
        # the numbers are those of the pictures (tools/make_faces.py measures them): as the model carries the first print of 杀
        self.assertEqual(self.card_of(next(kind for kind in card_data.CARD_KINDS if kind.kind_id == "sha"))["face"],
                         {"corner": [0.0496, 0.0369, 0.4147, 0.1264], "seal": None, "round": 0.0754})
        self.assertEqual([faces[kind]["seal"] for kind in ("halberd", "chitu", "tao")],
                         [[0.8452, 0.8523, 0.0972], [0.8581, 0.8878, 0.0833], None])
        self.assertEqual([self.card_of(kind)["face"]["seal"] is not None for kind in card_data.CARD_KINDS
                          if kind.subtype in ("weapon", "horse_plus_one", "horse_minus_one", "armor")],
                         [True] * 11 + [False] * 4 + [True] * 7)   # the 军争: two weapons more, two armours more, one horse more
        # a card of a kind is told the same wherever the model carries it: in a hand, worn, in a judgement area, in a slot
        model = game_view(five_player(), self.theme)
        carried = [card for seat in model["seats"] for card in [*seat["equips"], *seat["judge"], *(slot["card"] for slot in seat["slots"] if slot["card"])]] + model["hand"]
        self.assertGreaterEqual(len(carried), 4)
        self.assertTrue(all(card["face"] == faces[card["kind"]] and card["art"] == f"art/card/{card['kind']}.png"
                            and card["seal"] == self.card_of(card_data.CARD_KIND_BY_ID[card["kind"]])["seal"] for card in carried),
                        [(card["kind"], card["seal"]) for card in carried])

    def test_the_faces_file_names_every_picture_of_the_cards_and_the_bytes_of_each(self):
        """``faces.json`` (made by ``tools/make_faces.py``, which checks it with ``--check``) names every picture in ``card/`` and no
        other file, with the SHA-256 of its bytes: a face is the picture of the pack as it was given, changed by nobody since.  The
        places it measures lie where a page can write: the pill at the top left of the picture, the seal at the bottom right, and the
        radius of the card's own corner a small part of its width."""
        root = self.theme.directory / "art"
        data = json.loads((root / presenter.FACES).read_text(encoding="utf-8"))
        self.assertEqual((data["size"], data["round"]), ([504, 704], 38))
        self.assertEqual(sorted(path.name for path in (root / "card").iterdir()),
                         sorted(face["file"].split("/")[-1] for face in data["faces"].values()))
        width, height = data["size"]
        for kind_id, face in data["faces"].items():
            with self.subTest(face=kind_id):
                self.assertEqual(face["file"], f"card/{kind_id}.png")
                self.assertEqual(hashlib.sha256((root / face["file"]).read_bytes()).hexdigest(), face["sha256"])
                left, top, right, bottom = face["corner"]
                self.assertTrue(0 < left < right < width / 2 and 0 < top < bottom < height / 4, face["corner"])
                self.assertGreater(right - left, width / 4)
                self.assertTrue(0 < data["round"] < width / 10)
                if face["seal"] is not None:
                    cx, cy, radius = face["seal"]
                    self.assertTrue(width / 2 < cx - radius and cx + radius < width and height / 2 < cy - radius and cy + radius < height, face["seal"])

    def test_what_the_seal_of_a_weapon_says_is_how_far_the_rules_let_its_wearer_reach(self):
        """``reach`` is in the data for the page alone; the rules keep two tables of their own (``engine/gameplay.py``
        ``attack_range`` and ``engine/ai_cards.py`` ``_WEAPON_RANGE``), and the three say the same of every weapon."""
        from pokeshark.data.modes import Identity
        from pokeshark.engine import ai_cards
        from tests.test_stage2_rules import make_engine, put_equipment
        self.assertEqual({kind.kind_id: kind.reach for kind in card_data.CARD_KINDS if kind.reach is not None}, SEALED)
        self.assertTrue(all(kind.reach is None for kind in card_data.CARD_KINDS if kind.subtype != "weapon"))
        self.assertEqual(ai_cards._WEAPON_RANGE, SEALED)
        engine = make_engine("five_player_identity", identity=Identity.LORD)
        for kind_id, reach in SEALED.items():
            with self.subTest(weapon=kind_id):
                card = put_equipment(engine, "P1", kind_id)
                self.assertEqual(engine.attack_range("P1"), reach)
                engine._discard_card(card)
        self.assertEqual(engine.attack_range("P1"), 1)

    def test_every_hero_of_the_standard_game_has_its_portrait(self):
        """The fifty heroes of the wild kingdom (2026-12-11) have none yet (PENDING_ISSUES.md, 54): a hero the theme has
        no portrait of is drawn without one, its address is None."""
        for hero in hero_data.STANDARD_HEROES:
            with self.subTest(hero=hero.hero_id):
                self.assertEqual(hero_view(hero.hero_id, self.theme)["art"], f"art/hero/{hero.hero_id}.png")
        for hero in hero_data.WILD_HEROES:
            with self.subTest(hero=hero.hero_id):
                self.assertIsNone(hero_view(hero.hero_id, self.theme)["art"])

    def test_the_form_and_the_model_carry_what_the_theme_has_for_the_page_itself(self):
        art = {"table": "art/table.png", "card_back": "art/card_back.png", "key": None,
               "key_gold": None, "font": "art/display.ttf"}          # no frames of the keys since 2026-12-20 (the UI kit)
        self.assertEqual(presenter.art_view(self.theme), art)
        self.assertEqual(setup_form(self.theme)["art"], art)
        self.assertEqual([hero["art"] for hero in setup_form(self.theme)["heroes"]],
                         [hero_view(hero.hero_id, self.theme)["art"] for hero in hero_data.HEROES])
        model = game_view(five_player(), self.theme)
        self.assertEqual(model["art"], art)
        self.assertEqual([seat["hero"]["art"] for seat in model["seats"]],
                         [f"art/hero/{seat['hero']['id']}.png" for seat in model["seats"]])
        # the kit of the battle's show (2026-12-29) goes with the set-up's form alone, once -- never with every model, as the
        # pictures of the page itself are (``tests/test_shark_show.py`` says what it holds)
        self.assertEqual(setup_form(self.theme)["fx"], presenter.fx_view(self.theme))
        self.assertIsNot(setup_form(self.theme)["fx"], self.theme.art["fx"])
        self.assertNotIn("fx", model)

    def test_an_address_names_a_picture_the_theme_has_and_no_other_file(self):
        # the 25 heroes that have a portrait, 61 faces, 2 pictures, the font -- and, since 2026-12-29, the kit of the battle's
        # show: 29 atlases, 8 textures and 12 sounds; and its second pack of the same day: 15 atlases, 7 textures and 7 sounds
        self.assertEqual(len(self.theme.addresses()), 89 + 49 + 29)
        for address in self.theme.addresses():
            with self.subTest(address=address):
                self.assertEqual(self.theme.art_path(address), self.theme.directory / address)
                self.assertTrue(self.theme.art_path(address).is_file())
        for address in (None, "", "art", "art/", "art/nope.png", "art/../serve.py", "art/../../serve.py", "../serve.py",
                        "serve.py", "pokeshark/presenter.py", "themes/sanguosha.json", "art/display.txt", ["art/table.jpg"],
                        "art/fx/manifest.json", "art/fx", "art/fx/atlases", "art/fx/nope.png", "art/fx/atlases/nope.wav",
                        "art/fx/r2/catalog.json", "art/fx/r2/manifest.json", "art/fx/r2", "art/fx/r2/atlases/nope.png"):
            with self.subTest(address=address):
                self.assertIsNone(self.theme.art_path(address))

    def test_a_theme_of_words_alone_has_no_art_and_the_model_says_so(self):
        bare = Theme(copy.deepcopy(self.theme.data))
        none = {"table": None, "card_back": None, "key": None, "key_gold": None, "font": None}
        self.assertEqual(bare.art, {"hero": {}, "card": {}, "faces": {}, "fx": None, **none})
        self.assertIsNone(bare.art_path("art/table.jpg"))
        self.assertIsNone(setup_form(bare)["fx"])
        self.assertEqual(presenter.art_view(bare), none)
        self.assertEqual(setup_form(bare)["art"], none)
        model = game_view(five_player(), bare)
        self.assertEqual(model["art"], none)
        self.assertTrue(all(seat["hero"]["art"] is None for seat in model["seats"]))
        self.assertTrue(all(card["art"] is None and card["face"] is None for card in model["hand"]))

    def test_a_theme_whose_pictures_say_not_where_their_blanks_are_has_them_in_a_window(self):
        """A picture that ``faces.json`` does not describe is not a face: the model gives its address and ``face`` None, and a page
        draws it as every picture was drawn until 2026-12-20, in a window of its own card.  So a theme may have pictures without a
        ``faces.json``, and a model written before that day is drawn as it was (``before_faces``)."""
        windowed = Theme.load()
        windowed.art = dict(windowed.art, faces={kind: face for kind, face in windowed.art["faces"].items() if kind in ("tao", "sha")})
        self.assertEqual(sorted(windowed.art["faces"]), ["sha", "tao"])
        for kind in card_data.CARD_KINDS:
            if kind.kind_id in OF_THE_PACK:
                continue                      # no picture in any theme: the test after this one
            with self.subTest(card=kind.kind_id):
                card = self.card_of(kind)
                old = before_faces(card)
                self.assertEqual((old["art"], "face" in old), (f"art/card/{kind.kind_id}.png" if kind.kind_id in WINDOWED else None, False))
                view = card_view(next(card_id for card_id, definition in card_data.CARD_BY_ID.items() if definition.kind_id == kind.kind_id), windowed)
                self.assertEqual((view["art"], view["face"] is not None), (f"art/card/{kind.kind_id}.png", kind.kind_id in ("sha", "tao")))

    def test_the_kinds_of_the_pack_are_faced_as_every_other_kind_is(self):
        """Every kind of the pack 万象天境 had its face since 2026-12-27 -- the user's pack of faces named them all (the sixteen
        environments of 2026-12-25, and 清除浓雾 and 高速旋转 since then) -- until the user's new texts of 2027-01-03 added five kinds
        no face was given for: those are paper cards.  The eighteen are faced as every other kind is: the file named as the kind,
        its pill measured."""
        self.assertEqual((len(OF_THE_PACK), len(PAPER_OF_THE_PACK)), (23, 5))
        self.assertEqual(PAPER_OF_THE_PACK, ("aqua_ring", "light_screen", "reflect", "substitute", "tailwind"))
        for kind in PAPER_OF_THE_PACK:
            with self.subTest(paper=kind):
                self.assertEqual((self.card_of(card_data.CARD_KIND_BY_ID[kind])["art"], kind in self.theme.art["faces"]), (None, False))
        for kind in card_data.CARD_KINDS:
            if kind.kind_id not in FACED_OF_THE_PACK:
                continue
            with self.subTest(card=kind.kind_id):
                card = self.card_of(kind)
                self.assertEqual(card["art"], f"art/card/{kind.kind_id}.png")
                self.assertEqual(card["face"], self.theme.art["faces"][kind.kind_id])
                self.assertEqual(sorted(card["face"]), ["corner", "round", "seal"])
        # a theme whose faces.json names the kind no more carries the picture alone (as every picture was drawn before
        # faces were measured), and a model written before faces says no art for the kind
        windowed = Theme.load()
        windowed.art = dict(windowed.art, faces={})
        view = card_view("hearts_7_C01_1", windowed)
        self.assertEqual((view["art"], view["face"], view["name"]), ("art/card/sunny_day.png", None, "大晴天"))
        self.assertEqual(before_faces(self.card_of(card_data.CARD_KIND_BY_ID["sunny_day"]))["art"], None)

    def test_a_card_the_data_does_not_have_has_no_picture_either(self):
        self.assertIsNone(card_view("card:nowhere", self.theme)["art"])
        self.assertIsNone(card_view("tao", self.theme)["art"])            # a kind is not a card: nothing is found for it
        self.assertIsNone(card_view("card:nowhere", self.theme)["face"])
        self.assertEqual(card_view("card:nowhere", self.theme)["seal"], "")

    def test_the_words_the_page_writes_in_the_font_of_the_theme(self):
        """``display_words``: the names of the cards, the names of the heroes and every word a key says -- and over whole
        games the key that confirms says one of ``KEY_WORDS``."""
        words = presenter.display_words(self.theme)
        self.assertEqual(words, [self.theme.data["cards"][kind.kind_id]["name"] for kind in card_data.CARD_KINDS]
                         + [self.theme.data["heroes"][hero.hero_id]["name"] for hero in hero_data.HEROES]
                         + list(presenter.KEY_WORDS) + list(presenter.DRAFT_WORDS) + list(presenter.ARENA_WORDS))
        self.assertEqual(presenter.KEY_WORDS, ("结束回合", "取消", "直接看结局", "使用", "弃置", "确定"))
        said = set()
        for setup in (GAME, dict(mode="duel", difficulty="medium", seed=BASE_SEED), dict(mode="two_heroes", difficulty="hard", seed=5)):
            for model, request, _ in walk(Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1), self.theme):
                if request is None:
                    continue
                said.add(presenter.confirm_word(model["request"]))    # what the key would say where it stands
                # the key stands only where it answers now (2026-12-31, the user's word: 在非法操作状态下，直接将使用键不显示)
                plan = presenter.plan(model, presenter.Choice())
                self.assertFalse(plan["use"] and not plan["useOn"])
        self.assertEqual(said, {"使用", "弃置", "确定"})


class WildKingdomTests(unittest.TestCase):
    """What the model says of the heroes of the wild kingdom and of what their skills leave on the table (2026-12-11,
    stage S): the pools of heroes in the set-up, the skills a seat has now, the chips on its plate, a pile of mine -- on
    loan in the row of the hand, or a zone of the tray where a card that is not mine is offered with it --, what a seat may
    see of a pile laid face down, and a seat that hides behind another hero."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.wild = json.loads((sample_views.VIEWS / "wild.json").read_text(encoding="utf-8"))

    def standing(self, skill_id: str, gained: bool, used: bool) -> tuple:
        skill = presenter.skill_standing(skill_view(skill_id, self.theme), self.theme, gained, used)
        return skill["kind"], skill["locked"], skill["gained"], skill["spent"], skill["tag"]

    def test_the_set_up_names_the_pools_of_heroes(self):
        form = setup_form(self.theme)
        self.assertEqual([(pool["id"], pool["name"], len(pool["heroes"])) for pool in form["pools"]],
                         [("wild", "宝可梦", 85), ("standard", "三国", 25)])      # what the page offers, in its order (2026-12-11;
        self.assertEqual([pool["id"] for pool in form["pools"]], list(mode_data.PAGE_POOLS))
        self.assertTrue(all(pool["note"] for pool in form["pools"]))
        self.assertEqual(form["pools"][1]["heroes"], [hero.hero_id for hero in hero_data.STANDARD_HEROES])
        # every hero of the form is in one of the two, and each is the engine's pool, in its order
        self.assertEqual(sorted(form["pools"][0]["heroes"] + form["pools"][1]["heroes"]), sorted(hero["id"] for hero in form["heroes"]))
        self.assertEqual([pool["heroes"] for pool in form["pools"]],
                         [list(mode_data.heroes_of_pool("wild")), list(mode_data.heroes_of_pool("standard"))])
        self.assertEqual([pool["name"] for pool in form["pools"]], [mode_data.POOL_BY_ID[pool_id].name for pool_id in mode_data.PAGE_POOLS])
        self.assertEqual([pool["note"] for pool in form["pools"]],
                         [mode_data.POOL_BY_ID[pool_id].note for pool_id in mode_data.PAGE_POOLS])          # the theme says what the data does
        self.assertEqual(mode_data.heroes_of_pool("wild")[:3], ("excadrill", "xatu", "hoothoot"))

    def test_a_skill_of_the_form_says_what_sort_it_is(self):
        form = setup_form(self.theme)
        self.assertEqual({key for hero in form["heroes"] for skill in hero["skills"] for key in skill}, SKILL_KEYS)
        self.assertEqual(skill_view("mali", self.theme),
                         {"id": "mali", "name": "马力", "lord": False, "locked": False, "kind": "limited",
                          "text": "限定技，准备阶段，你可弃置全部【泥】（至少一张），对至多等量的其他角色各造成1点伤害。"})
        self.assertEqual({(skill_view(skill.skill_id, self.theme)["kind"], skill_view(skill.skill_id, self.theme)["locked"])
                          for skill in hero_data.SKILLS},
                         {("common", False), ("common", True), ("locked", True), ("limited", False), ("awaken", False), ("mission", False),
                          ("legendary", False)})

    def test_a_skill_says_whether_it_was_gained_and_whether_it_is_spent(self):
        self.assertEqual(self.standing("naili", False, False), ("common", False, False, False, ""))
        self.assertEqual(self.standing("mali", False, False), ("limited", False, False, False, "限定技"))
        self.assertEqual(self.standing("mali", False, True), ("limited", False, False, True, "已用"))
        self.assertEqual(self.standing("poge", True, False), ("locked", True, True, False, "锁定技"))
        self.assertEqual(self.standing("qingshen", True, False), ("common", False, True, False, "获得"))
        self.assertEqual(self.standing("diewu", False, False), ("awaken", False, False, False, "觉醒技"))
        self.assertEqual(self.standing("diewu", False, True), ("awaken", False, False, True, "已用"))
        self.assertEqual(self.standing("poge", False, False), ("locked", True, False, False, "锁定技"))
        self.assertEqual(self.standing("shoujing", False, False), ("locked", True, False, False, "锁定技"))
        self.assertEqual(self.standing("shoujing", True, False), ("locked", True, True, False, "锁定技"))
        self.assertEqual(self.standing("ganen", False, False), ("mission", False, False, False, "使命技"))
        self.assertEqual(self.standing("ganen", False, True), ("mission", False, False, True, "已用"))
        self.assertEqual(self.standing("shilv", False, False), ("legendary", False, False, False, "传说技"))
        self.assertEqual(self.theme.data["skill_kinds"],
                         {"locked": "锁定技", "limited": "限定技", "awaken": "觉醒技", "mission": "使命技", "legendary": "传说技", "spent": "已用",
                          "gained": "获得"})

    def test_the_seats_say_the_skills_they_have_now(self):
        mine = me(self.wild)
        self.assertEqual([(skill["id"], skill["kind"], skill["gained"], skill["spent"], skill["tag"]) for skill in mine["hero"]["skills"]],
                         [("naili", "common", False, False, ""), ("mali", "limited", False, True, "已用")])   # 马力 was used before this stop
        self.assertEqual({key for seat in self.wild["seats"] for skill in seat["hero"]["skills"] for key in skill}, SKILL_KEYS_OF_A_SEAT)
        # a seat that gained and lost nothing has its hero's own, as the set-up says of that hero
        for seat in self.wild["seats"]:
            if not any(skill["gained"] for skill in seat["hero"]["skills"]):
                # the game may take a skill off a seat: this sample's 天蝎王 has transferred its 中毒 to 伊裴尔塔尔
                # (the skill moves, skills/heroes/gliscor.py), so its own list is the hero's without it
                dropped = {"zhongdu"} if seat["hero"]["id"] == "gliscor" else set()
                self.assertEqual([skill["id"] for skill in seat["hero"]["skills"]],
                                 [skill["id"] for skill in hero_view(seat["hero"]["id"], self.theme)["skills"] if skill["id"] not in dropped])
                # a limited or awaken skill the game has used is marked spent (沙狱 here); the rest spent nothing
                self.assertTrue(all(not skill["spent"] or skill["kind"] in ("limited", "awaken") for skill in seat["hero"]["skills"]))
                self.assertEqual([skill["tag"] for skill in seat["hero"]["skills"]],
                                 ["已用" if skill["spent"] else {"locked": "锁定技", "limited": "限定技", "awaken": "觉醒技",
                                                                 "legendary": "传说技"}.get(skill["kind"], "")
                                  for skill in seat["hero"]["skills"]])
        self.assertEqual(sum(len(seat["piles"]) for seat in self.wild["seats"]), 1)

    def test_the_seats_say_what_the_skills_left_on_them(self):
        mine = me(self.wild)
        self.assertEqual(mine["piles"], [{"id": "mud", "name": "泥", "cards": [card_view("card:clubs_8_standard_2", self.theme)], "hidden": 0}])   # the sample's game (2026-12-26): the pile holds a 杀
        self.assertEqual(mine["chips"], [{"id": "pile:mud", "kind": "pile", "name": "泥", "tip": "【杀】（♣8）"}])
        self.assertEqual((mine["states"], mine["turned"], mine["cut"], mine["marks"]), ([], False, None, []))
        marked = next(seat for seat in self.wild["seats"] if seat["hero"]["name"] == "伊裴尔塔尔")   # the sample's game (2026-12-26): it holds the transferred 中毒 and wears its 毒
        self.assertEqual(marked["states"], [{"id": "du", "name": "毒"}])
        self.assertEqual(marked["chips"], [{"id": "state:du", "kind": "state", "name": "毒", "tip": "毒"}])
        self.assertEqual(sum(bool(seat["chips"]) for seat in self.wild["seats"]), 2)   # my 泥 and the 伊裴尔塔尔's 毒

        # of every seat: what it says of what was left on it is a chip for the turn-over, the cut card, each state and each pile
        for seat in self.wild["seats"]:
            self.assertEqual([(chip["kind"], chip["id"]) for chip in seat["chips"]],
                             ([("turned", "turned")] if seat["turned"] else []) + ([("cut", "cut")] if seat["cut"] else [])
                             + [("state", f"state:{state['id']}") for state in seat["states"]]
                             + [("pile", f"pile:{pile['id']}") for pile in seat["piles"]])
            for chip, pile in zip([chip for chip in seat["chips"] if chip["kind"] == "pile"], seat["piles"], strict=True):
                self.assertEqual(chip["name"], pile["name"] + (str(len(pile["cards"])) if len(pile["cards"]) >= 2 else ""))

    def test_the_chips_of_a_seat(self):
        seat = {"turned": True, "cut": card_view("card:spades_7_standard_1", self.theme),
                "states": [{"id": "sand_hide", "name": "沙隐"}],
                "piles": [{"id": "flower", "name": "花", "cards": [card_view("card:hearts_3_standard_1", self.theme)], "hidden": 0},
                          {"id": "doom", "name": "厄", "cards": [], "hidden": 3}]}
        self.assertEqual(presenter.seat_marks(seat, self.theme), [
            {"id": "turned", "kind": "turned", "name": "翻面", "tip": "武将牌背面朝上：跳过下一个回合，然后翻回正面。"},
            {"id": "cut", "kind": "cut", "name": "切裂", "tip": "【南蛮入侵】（♠7）被标记为【切裂】：不能使用，装备着的失效。"},
            {"id": "state:sand_hide", "kind": "state", "name": "沙隐", "tip": "沙隐"},
            {"id": "pile:flower", "kind": "pile", "name": "花", "tip": "【桃】（♥3）"},
            {"id": "pile:doom", "kind": "pile", "name": "厄3", "tip": "3 张背面朝上，你看不到"}])
        self.assertEqual(presenter.seat_marks({"turned": False, "cut": None, "states": [], "piles": []}, self.theme), [])

    def test_the_region_of_my_skills_says_what_each_skill_is(self):
        plan = presenter.plan(self.wild, presenter.Choice())
        self.assertEqual([(entry["id"], entry["kind"], entry["on"], entry["active"], entry["tag"], entry["spent"], entry["option"])
                          for entry in plan["skills"]],
                         [("naili", "button", True, True, "", False, "yes"), ("mali", "tag", False, False, "已用", True, None)])   # the pool of 110 spent it (2026-12-24)

        self.assertEqual(plan["word"], "确定")
        self.assertEqual([presenter.option_words(option["label"], option["card"]) for option in self.wild["request"]["options"]], ["发动耐力", "不发动"])

    def test_a_spent_skill_is_a_tag_and_never_a_button_again(self):
        model = copy.deepcopy(self.wild)
        for skill in me(model)["hero"]["skills"]:
            if skill["id"] == "mali":
                skill.update(spent=True, tag="已用")
        plan = presenter.plan(model, presenter.Choice())
        mali = next(entry for entry in plan["skills"] if entry["id"] == "mali")
        self.assertEqual((mali["kind"], mali["on"], mali["active"], mali["option"], mali["spent"], mali["tag"]),
                         ("tag", False, False, None, True, "已用"))

    def test_a_card_of_a_pile_of_mine_is_on_loan_in_the_hand_and_the_pile_is_a_zone_of_the_tray_beside_a_card_that_is_not_mine(self):
        """A pile of mine (2026-12-12, the user's sixth list, item 2).  A prompt that asks for a card of it alone has no tray:
        the card stands in the row of the hand on loan, named with the pile's word, and is clicked there.  A prompt that
        offers a card of the pile and a card that is not mine is answered in the tray, where the pile is a zone of its own --
        ``pile:<the pile's id>``, named by the pile's word as a character under a character (the plan says 【花】) -- and the
        cards shown are a zone of their own; nothing is on loan then.  (Until that day the pile was a zone of the tray in
        both cases.)"""
        model = copy.deepcopy(self.wild)
        mine = me(model)
        mine["piles"] = [{"id": "flower", "name": "花", "hidden": 0, "cards": [card_view("card:diamonds_5_standard_2", self.theme), card_view("card:hearts_4_standard_1", self.theme)]},
                         {"id": "sand", "name": "沙", "hidden": 1, "cards": [card_view("card:clubs_9_standard_1", self.theme)]}]
        mine["chips"] = presenter.seat_marks(mine, self.theme)
        self.assertEqual([(chip["id"], chip["name"], chip["tip"]) for chip in mine["chips"][-2:]],
                         [("pile:flower", "花2", "【贯石斧】（♦5）、【桃】（♥4）"), ("pile:sand", "沙2", "【杀】（♣9）；1 张背面朝上，你看不到")])
        shown, second = card_view("card:diamonds_5_standard_2", self.theme), card_view("card:hearts_4_standard_1", self.theme)

        def option(category: str, card: dict, words: str) -> dict:
            return {"id": category + ":" + card["id"], "label": words, "category": category, "card": card, "seat": None, "words": words}

        model["request"] = dict(model["request"], prompt="huawu:judge", title="花舞", message="以哪张【花】作为判定牌？", min=1, max=1,
                                context={}, actions=[], options=[option("judge", shown, "贯石斧 ♦5")])
        choice = presenter.Choice()
        choice.sync(model)
        self.assertEqual((presenter.tray_of(model, choice), lent(model), said(model, choice)),
                         (None, [("贯石斧♦5@花", "judge:" + shown["id"])],
                          # nothing of the hand can answer it: the loan alone is clickable, the hand dimmed
                          S("花舞　以哪张【花】作为判定牌？", clickable=["贯石斧♦5@花"],
                            dim=())))   # the pool of 110: the hand is another one (2026-12-24)

        self.assertIsNone(presenter.click_card(model, choice, shown["id"]))
        self.assertEqual((choice.chosen, presenter.use(model, choice)), (["judge:" + shown["id"]], K(["judge:" + shown["id"]])))
        # ... and with a card that is not mine among the answers: the tray, with a zone of the pile and one of the cards shown
        model["request"]["options"].append(option("take", card_view("card:spades_7_standard_1", self.theme), "杀 ♠7"))
        choice = presenter.Choice()
        choice.sync(model)
        self.assertEqual((presenter.plan(model, choice)["tray"]["layout"], presenter.tray_structure(presenter.plan(model, choice)["tray"])),
                         ("pick", ("pick", "花舞", "以哪张【花】作为判定牌？", 1, 1, (
                             ("pile:flower", "【花】", (("judge:" + shown["id"], shown["id"], None, None, None),)),
                             ("shown", "展示牌", (("take:card:spades_7_standard_1", "card:spades_7_standard_1", None, None, None),))))))
        self.assertEqual((lent(model), said(model, choice)), ([], S("花舞　以哪张【花】作为判定牌？")))
        # both cards of the pile offered, each in the zone of the pile
        model["request"]["options"].insert(1, option("judge", second, "桃 ♥4"))
        choice.sync(model)
        self.assertEqual(presenter.tray_structure(presenter.plan(model, choice)["tray"])[5], (
            ("pile:flower", "【花】", (("judge:" + shown["id"], shown["id"], None, None, None), ("judge:" + second["id"], second["id"], None, None, None))),
            ("shown", "展示牌", (("take:card:spades_7_standard_1", "card:spades_7_standard_1", None, None, None),))))
        self.assertEqual(presenter.click_tray(model, choice, "pile:flower", 1),     # one card is all it asks: the click answers
                         K(["judge:" + second["id"]]))
        self.assertEqual((choice.chosen, presenter.use(model, choice)), (["judge:" + second["id"]], K(["judge:" + second["id"]])))
        self.assertEqual(presenter.PILE_LABELS, {"pile:mud": "泥", "pile:qi": "气", "pile:fog": "雾", "pile:star": "星", "pile:feather": "羽",
                                                 "pile:flower": "花", "pile:sand": "沙", "pile:doom": "厄", "pile:analysis": "析", "pile:snow": "雪",
                                                 "pile:life": "生"})

    def test_the_key_says_what_is_done_with_the_card_chosen(self):
        def word(*categories: str) -> str:
            return presenter.confirm_word({"kind": PROMPT, "options": [{"category": category} for category in categories]})

        self.assertEqual((word("pass", "use"), word("use")), ("使用", "使用"))
        self.assertEqual([word(*categories) for categories in (("pass", "put"), ("pass", "show"), ("pass", "take_public", "take_hidden"),
                                                              ("pindian",), ("pass", "yes"), ("pass", "target"))], ["确定"] * 6)
        self.assertEqual((word("pass", "discard"), word("pass", "kill")), ("弃置", "使用"))

    def test_what_a_seat_may_see_of_a_pile_laid_face_down(self):
        table = Table(TableSetup(mode="five_player_identity", difficulty="simple", hero="porygonz", identity="rebel", seed=11,
                                 hero_pool="wild"), presentation=True, pace=lambda kind: 1)
        engine = table._engine
        clear_hand(engine)
        card = give(engine, "P1", "shan")[0]
        list(engine.to_pile("AI2", "analysis", card, face_down=True, seen_by="P1"))
        self.assertEqual(engine.card_kind(card), "shan")
        seen = next(seat for seat in table.view("P1")["seats"] if seat["id"] == "AI2")
        self.assertEqual((seen["piles"], seen["gained"]), ([["analysis", [card], 0]], []))
        self.assertEqual(next(seat for seat in table.view("AI1")["seats"] if seat["id"] == "AI2")["piles"], [["analysis", [], 1]])
        mine = next(seat for seat in presenter.game_view(table, self.theme, seat="P1")["seats"] if seat["id"] == "AI2")
        self.assertEqual(mine["chips"], [{"id": "pile:analysis", "kind": "pile", "name": "析", "tip": "【闪】（♥2）"}])
        theirs = next(seat for seat in presenter.game_view(table, self.theme, seat="AI1")["seats"] if seat["id"] == "AI2")
        self.assertEqual(theirs["chips"], [{"id": "pile:analysis", "kind": "pile", "name": "析", "tip": "1 张背面朝上，你看不到"}])
        self.assertNotIn(card, json.dumps(presenter.game_view(table, self.theme, seat="AI1")))

    def test_a_seat_that_hides_behind_another_hero_is_that_hero_to_the_others(self):
        table = Table(TableSetup(mode="duel", difficulty="simple", hero="zoroark", seed=20261207, hero_pool="wild"),
                      presentation=True, pace=lambda kind: 1)
        self.assertEqual(table._engine.flag("P1", "disguise"), "keldeo")        # until 2026-12-24 (the pack L00) 胡地, alakazam
        mine = next(seat for seat in table.view(HUMAN)["seats"] if seat["id"] == "P1")
        self.assertEqual((mine["hero"], mine["skills"], mine["gained"]),
                         ("zoroark", ["huanying", "dahan"], []))       # the copy comes at the first preparation
        theirs = next(seat for seat in table.view("AI1")["seats"] if seat["id"] == "P1")
        self.assertEqual((theirs["hero"], theirs["skills"], theirs["gained"]), ("keldeo", ["shenjian"], []))
        for seat, name, gained in ((HUMAN, "索罗亚克", [False, False]), ("AI1", "凯鲁迪欧", [False])):
            hero = next(seat_ for seat_ in presenter.game_view(table, self.theme, seat=seat)["seats"] if seat_["id"] == "P1")["hero"]
            self.assertEqual((hero["name"], [skill["gained"] for skill in hero["skills"]]), (name, gained))

    def test_the_words_of_a_prompt_and_of_the_stage_write_a_suit_as_its_sign(self):
        """A skill's prompt speaks of the card it showed (预知: 获得了【杀】（clubs:4）；可以立即使用之), and the stage at
        times shows the last line of the rules (预言鸟发动预知，将【雌雄双股剑】（spades:2）置于牌堆顶。): both come to a
        page as a page writes a suit -- its sign, never its word, as the log and the answers of a prompt do.  The user
        saw the word on the stage (亮出牌堆顶1张牌：【桃】（hearts:8）, 2026-12-11).  ``stage["line"]`` -- what the rules
        said before the action, here the line 预知 ended by, which the cue says again -- comes the same way."""
        setup = dict(GAME, hero="xatu", identity="rebel", hero_pool="wild", seed=20261211)
        table = Table(TableSetup(**setup), presentation=True, pace=pacing.Pacer(1))
        noted = {"message": 0, "cue": 0}
        first = {}
        for model, request, _ in walk(table, self.theme):
            if request is None:
                break
            if request.kind == PROMPT:
                self.assertEqual((model["request"]["title"], model["request"]["message"]),
                                 (presenter.in_signs(request.title), presenter.in_signs(request.message)))
                if presenter.NOTED.search(request.message):
                    noted["message"] += 1
                    first.setdefault("message", (request.message, model["request"]["message"]))
            cue = request.present if request.kind == PRESENT else None
            if cue is not None and cue["label"]:
                self.assertEqual(model["stage"]["text"], presenter.in_signs(cue["label"]))
                if presenter.NOTED.search(cue["label"]):
                    noted["cue"] += 1
                    first.setdefault("cue", (cue["label"], model["stage"]["text"]))
                    # what the rules said before the action comes through the same turning (the cue's own line where
                    # the cue says it again, the previous line where it does not)
                    first.setdefault("line", (cue["label"], model["stage"]["line"]))
            for words in (model["stage"]["text"], model["stage"]["line"], model["request"]["message"] if model["request"] else ""):
                self.assertIsNone(presenter.NOTED.search(words), words)
        self.assertEqual(noted, {"message": 8, "cue": 4})          # what a probe printed for this game (42 and 19 before:
        # the round anchored at the opening turn moved this game's course, 2026-12-26)
        self.assertEqual(first["message"], ("获得了【闪】（diamonds:2）；可以立即使用之。", "获得了【闪】（♦2）；可以立即使用之。"))   # the pool of 110 (2026-12-24)
        self.assertEqual(first["cue"], ("预言鸟发动预知，将【兵粮寸断】（clubs:4）置于牌堆顶。",
                                        "预言鸟发动预知，将【兵粮寸断】（♣4）置于牌堆顶。"))   # the pool of 110 (2026-12-24)
        self.assertEqual(first["line"], ("预言鸟发动预知，将【兵粮寸断】（clubs:4）置于牌堆顶。",
                                         "预言鸟发动预知，将【兵粮寸断】（♣4）置于牌堆顶。"))   # the pool of 110 (2026-12-24)

        self.assertEqual(presenter.in_signs("亮出牌堆顶1张牌：【桃】（hearts:8）。"), "亮出牌堆顶1张牌：【桃】（♥8）。")

    def test_the_lines_of_the_wild_kingdom_are_of_a_kind_and_a_level_too(self):
        """The kind of a line is told by its words, which the skills of the wild kingdom write as the standard game does
        (``log_kind``): what the sample holds -- the line of a 杀 locked on its target; and the stage, the play of a card
        and the skill that went with it (until 2026-12-24, the pack L00, the sample held a line of damage by 飞盘 and the
        stage an equipment)."""
        self.assertEqual([(line["kind"], line["level"], line["owner"], line["text"]) for line in self.wild["log"]],
                         [("response", 0, None, "伊裴尔塔尔为决斗打出第1张【杀】。"),
                          ("damage", 0, None, "重泥挽马未能打出【杀】，受到伊裴尔塔尔造成的1点伤害。")])   # the sample's game (2026-12-26: the round anchored at the opening turn moved the fixed games, --write rebuilt it)
        self.assertEqual([(phase["id"], phase["name"]) for phase in self.wild["phases"]][:2], [("preparation", "准备阶段"), ("judgment", "判定阶段")])
        self.assertEqual((self.wild["stage"]["kind"], self.wild["stage"]["text"], self.wild["stage"]["line"]),
                         ("response", "伊裴尔塔尔打出【杀】", "重泥挽马为决斗打出第1张【杀】。"))   # the sample's game (2026-12-26)



class CodexTests(unittest.TestCase):
    """The codex (图鉴, 2026-12-17): what ``codex_view`` makes of the theme, and that the words of it that are not the
    data's are the theme's own (``tools/make_theme.py``) and agree with it."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.codex = presenter.codex_view(cls.theme)

    def test_the_theme_carries_the_codex_and_the_file_is_what_the_data_gives(self):
        self.assertEqual(make_theme_module().build()["codex"], self.theme.data["codex"])
        self.assertEqual(self.codex["title"], "图鉴")
        self.assertEqual([tab["id"] for tab in self.codex["tabs"]], list(presenter.CODEX_TABS))
        self.assertEqual([tab["name"] for tab in self.codex["tabs"]], ["武将", "牌", "玩法"])

    def test_the_tab_of_the_heroes_has_a_group_for_each_pack_and_one_for_the_standard_heroes(self):
        heroes = self.codex["tabs"][0]["groups"]
        # ... and none for the pack of cards (万象天境 has no heroes: its cards are the second tab's fourth group)
        self.assertEqual([group["id"] for group in heroes],
                         [pack.pack_id for pack in pack_data.PACKS if pack.heroes] + [mode_data.STANDARD_POOL])
        self.assertEqual([len(group["entries"]) for group in heroes],
                         [len(pack.heroes) for pack in pack_data.PACKS if pack.heroes]
                         + [len(mode_data.heroes_of_pool("standard"))])
        named = [entry["id"] for group in heroes for entry in group["entries"]]
        self.assertEqual(len(named), len(hero_data.HEROES), "a hero twice, or one missing")
        self.assertEqual(set(named), {hero.hero_id for hero in hero_data.HEROES})

    def test_an_entry_of_a_hero_says_its_skills(self):
        words = self.theme.data["codex"]
        group = next(group for group in self.codex["tabs"][0]["groups"] if group["id"] == "standard")
        entry = next(item for item in group["entries"] if item["id"] == "caocao")
        self.assertEqual((entry["name"], entry["colour"], entry["art"]), ("曹操", "#5b9bd8", "art/hero/caocao.png"))
        self.assertEqual([fact["text"] for fact in entry["facts"]], ["魏", "4 点体力"])
        self.assertEqual([(line["name"], line["tag"]) for line in entry["lines"]],
                         [("奸雄", ""), ("护驾", words["lord_skill"])])
        self.assertEqual([line["text"] for line in entry["lines"]],
                         [self.theme.data["skills"][skill]["text"] for skill in ("jianxiong", "hujia")])

    def test_a_skill_the_hero_comes_to_in_play_is_said_to_be_gained(self):
        words = self.theme.data["codex"]
        group = next(group for group in self.codex["tabs"][0]["groups"] if group["id"] == "E05")
        entry = next(item for item in group["entries"] if item["id"] == "aegislash")
        # 坚盾剑怪 starts with the two stances it wears (战姿, 影球) and comes to the other three in play
        self.assertEqual([(line["name"], line["tag"]) for line in entry["lines"]],
                         [("战姿", ""), ("影球", ""), ("剑姿", words["gained"]), ("盾姿", words["gained"]),
                          ("影袭", words["gained"])])
        # what the skill is stands beside its name only where its text does not begin with that word
        locked = [line for line in entry["lines"] if line["name"] in ("剑姿", "盾姿")]
        self.assertEqual([line["tag"] for line in locked], [words["gained"], words["gained"]])

    def test_a_hero_the_theme_has_no_portrait_of_has_no_art_and_the_page_looks_for_a_sprite(self):
        for group in self.codex["tabs"][0]["groups"]:
            for entry in group["entries"]:
                if group["id"] == mode_data.STANDARD_POOL:
                    self.assertTrue(entry["art"], group["id"])
                else:
                    self.assertIsNone(entry["art"], entry["id"])

    def test_the_tab_of_the_cards_has_a_group_for_each_kind_and_an_entry_for_each_card(self):
        cards = self.codex["tabs"][1]["groups"]
        self.assertEqual([group["id"] for group in cards], ["basic", "trick", "equipment", "environment"])
        self.assertEqual([group["name"] for group in cards],
                         [self.theme.data["card_categories"][kind] for kind in ("basic", "trick", "equipment", "environment")])
        named = [entry["id"] for group in cards for entry in group["entries"]]
        self.assertEqual(sorted(named), sorted(kind.kind_id for kind in card_data.CARD_KINDS), "a card twice, or one missing")
        # each group holds its kind's cards in the order of the data (the environment group is the pack 万象天境's:
        # tests/test_environment_data.py)
        for group in cards:
            self.assertEqual([entry["id"] for entry in group["entries"]],
                             [kind.kind_id for kind in card_data.CARD_KINDS if kind.category.value == group["id"]], group["id"])
        sha = next(entry for group in cards for entry in group["entries"] if entry["id"] == "sha")
        self.assertEqual(sha["card"]["id"], next(item.definition_id for item in card_data.CARD_DEFINITIONS if item.kind_id == "sha"))
        self.assertEqual(sha["lines"][0]["text"], self.theme.data["cards"]["sha"]["text"])
        crossbow = next(entry for group in cards for entry in group["entries"] if entry["id"] == "crossbow")
        self.assertEqual([fact["text"] for fact in crossbow["facts"]], ["武器"])

    def test_how_the_game_is_played_is_one_group_of_whole_entries(self):
        how = self.codex["tabs"][2]["groups"]
        self.assertEqual([group["id"] for group in how], ["how"])
        entries = how[0]["entries"]
        self.assertEqual([entry["id"] for entry in entries],
                         ["basics", "wins", "turn", "controls", "terms", "environment", "route", "heroes", "first"])
        wins = next(entry for entry in entries if entry["id"] == "wins")
        # each mode is a line with how many sit at its table, and under it one with how it is dealt (the note of the set-up);
        # under the landlord's mode, its two skills; at the foot, what a kill is worth in an identity game
        modes = [line for line in wins["lines"] if line["tag"].endswith(" 人")]
        self.assertEqual(modes, [{"name": mode.name, "tag": f"{mode.player_count} 人",
                                  "text": self.theme.data["mode_wins"][mode.mode_id]} for mode in mode_data.MODES])
        at = wins["lines"].index(modes[1]) + 1
        self.assertEqual(wins["lines"][at]["text"], self.theme.data["modes"]["two_heroes"]["note"])
        self.assertEqual([(line["name"], line["tag"]) for line in wins["lines"][at + 1:at + 3]],
                         [("飞扬", self.theme.data["codex"]["mode_skill"]), ("跋扈", self.theme.data["codex"]["mode_skill"])])
        self.assertEqual(wins["lines"][-1]["name"], None)
        turn = next(entry for entry in entries if entry["id"] == "turn")
        self.assertEqual([line["name"] for line in turn["lines"][1:]], [phase.value and self.theme.word("phases", phase.value) for phase in GamePhase])
        self.assertEqual([line["text"] for line in turn["lines"][1:]],
                         [self.theme.data["phase_notes"][phase.value] for phase in GamePhase])

    def test_the_recommended_heroes_are_ways_to_their_entries(self):
        entries = next(entry for entry in self.codex["tabs"][2]["groups"][0]["entries"] if entry["id"] == "heroes")
        ways = [line["to"] for line in entries["lines"] if line.get("to")]
        self.assertEqual(len(ways), 9)                        # four of the wild kingdom, five of the standard heroes
        for way in ways:
            tab = next(item for item in self.codex["tabs"] if item["id"] == way["tab"])
            group = next(item for item in tab["groups"] if item["id"] == way["group"])
            self.assertIn(way["entry"], [item["id"] for item in group["entries"]])

    def test_a_line_that_goes_nowhere_is_a_paragraph(self):
        basics = next(entry for entry in self.codex["tabs"][2]["groups"][0]["entries"] if entry["id"] == "basics")
        self.assertEqual([line["name"] for line in basics["lines"]], [None, None, None])
        self.assertTrue(all(line["text"] for line in basics["lines"]))


if __name__ == "__main__":
    unittest.main()

"""The arena says what the computer's play is worth, so its numbers have to mean what they say.

``tools/ai_arena.py`` plays the difficulties against each other on paired games (``league``), writes down what the
computer was offered, took and asked (``report``) and times its decisions (``bench``).  The corpora say whether a game
changed; the arena says whether the computer plays better, and a number of it that did not mean what it says would be
worse than none.  The games here are few: what is checked is how the arena counts, never how the computer plays --
nothing here says what it should choose.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

from pokeshark.engine.actions import ActionIntent, GameAction

ROOT = Path(__file__).resolve().parents[1]
WHERE = r"IndexError at tests/test_ai_arena\.py:\d+: tuple index out of range"
"""What a game the engine came apart on says of where: the kind, the file from the tree's root and the line of the
raise (the engine of these tests is written in this module, so its line moves with an edit above), and the message."""


def arena():
    """``tools/ai_arena.py``, which runs against any tree and is therefore not a package of its own."""
    spec = importlib.util.spec_from_file_location("ai_arena_tool", ROOT / "tools" / "ai_arena.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def action(action_id: str, card: str | None = None, skill: str | None = None) -> GameAction:
    return GameAction(action_id, action_id, ActionIntent("P1", card_id=card, skill_id=skill))


class PairedGamesTests(unittest.TestCase):
    """What the share of a row is worth: the two games of a scenario are the same game with the policies' seats
    exchanged, and it counts for the policy that was at the first seat in the first of them."""

    def test_the_share_of_two_paired_games(self):
        for first, other, share in (
            ("win", "loss", 1.0), ("loss", "win", 0.0),
            ("win", "win", 0.5), ("loss", "loss", 0.5), ("draw", "draw", 0.5),
            ("win", "draw", 0.75), ("draw", "loss", 0.75),
            ("loss", "draw", 0.25), ("win", "unfinished", 0.75), ("unfinished", "win", 0.25),
            ("crashed", "win", 0.25), ("win", "crashed", 0.75), ("crashed", "loss", 0.75), ("crashed", "crashed", 0.5),
        ):
            with self.subTest(first=first, other=other):
                self.assertEqual(arena().share(first, other), share)

    def test_the_mean_of_a_row_and_its_interval(self):
        tool = arena()
        self.assertEqual(tool._mean([0.5] * 10), (0.5, 0.0))
        self.assertEqual(tool._mean([0.25]), (0.25, 0.0))
        self.assertAlmostEqual(tool._mean([0, 1] * 10)[0], 0.5)
        self.assertAlmostEqual(tool._mean([0, 1] * 10)[1], 0.2248, places=4)

    def test_how_long_decisions_took(self):
        self.assertEqual(arena()._spread([0.001, 0.002, 0.003, 1.0]),
                         {"count": 4, "mean_ms": 251.5, "p95_ms": 1000.0, "max_ms": 1000.0})
        self.assertEqual(arena()._spread([]), {"count": 0, "mean_ms": 0, "p95_ms": 0, "max_ms": 0})
        self.assertEqual(arena()._spread([0.001 * (index + 1) for index in range(20)]),
                         {"count": 20, "mean_ms": 10.5, "p95_ms": 20.0, "max_ms": 20.0})
        self.assertEqual(arena()._spread([0.001] * 19 + [1.0])["p95_ms"], 1000.0)


class ScenarioTests(unittest.TestCase):
    """A game of the arena is laid out from its number alone, so that two runs play the same games."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tree = arena().Tree(str(ROOT), "pokeshark.engine", "pokeshark.data")

    def test_the_seed_goes_up_with_the_number_and_the_side_changes_every_eleven_games(self):
        games = [self.tree.scenario("five_player_identity", index, 500, "all") for index in (0, 1, 10, 11, 22)]
        self.assertEqual([game["seed"] for game in games], [500, 501, 510, 511, 522])
        self.assertEqual([game["identity"] for game in games], [None, None, None, "lord", "loyalist"])
        self.assertEqual({game["mode"] for game in games}, {"five_player_identity"})
        self.assertEqual({game["pool"] for game in games}, {"all"})

    def test_the_first_seat_s_hero_goes_round_the_pool(self):
        pool = set(self.tree.heroes_of_pool("all"))
        heroes = [self.tree.scenario("duel", index, 500, "all")["hero"] for index in range(75)]
        self.assertEqual(len(set(heroes)), 75)
        self.assertTrue(set(heroes) <= pool)
        self.assertEqual({self.tree.scenario("duel", 0, 500, "all")["identity"]}, {None})

    def test_the_modes_and_the_difficulties(self):
        self.assertEqual(self.tree.mode_ids, ("duel", "two_heroes", "five_player_identity", "arena"))
        self.assertEqual([str(self.tree.Difficulty(name)) for name in ("simple", "medium", "hard")], ["simple", "medium", "hard"])


class GameTests(unittest.TestCase):
    """One game the arena plays, and the notebook it keeps of it."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = arena()
        cls.tree = cls.tool.Tree(str(ROOT), "pokeshark.engine", "pokeshark.data")
        cls.scenario = cls.tree.scenario("five_player_identity", 0, 1, "all")
        cls.plain = cls.tree.play(cls.scenario, ("hard", "medium"))
        cls.watched = cls.tree.play(cls.scenario, ("hard", "medium"), watch=True)

    def test_a_game_comes_out_the_same_when_it_is_played_again(self):
        again = self.tree.play(self.scenario, ("hard", "medium"))
        self.assertEqual(again, self.plain)
        self.assertEqual(sorted(self.plain), ["end_reason", "identity", "issues", "outcome", "turns"])
        self.assertIn(self.plain["outcome"], ("win", "loss", "draw", "unfinished"))
        self.assertEqual(self.plain["issues"], 0)

    def test_the_notebook_changes_nothing_in_the_game(self):
        self.assertEqual({key: self.watched[key] for key in self.plain}, self.plain)

    def test_a_game_that_does_not_end_is_cut_off_and_said_to_be_stuck(self):
        class Endless:
            """An engine whose game never starts: it is asked for ever and is never over."""

            ai_issues = ()

            def __init__(self, state, **flags):
                self.finished = self.spectator_waiting = False

            def start(self):
                while True:
                    time.sleep(0.01)

            def continue_spectator(self, **flags):
                pass

        before = self.tool.LIMIT
        self.tool.LIMIT = 0.3
        try:
            self.tree.GameEngine = Endless
            started = time.perf_counter()
            game = self.tree.play(self.tree.scenario("duel", 0, 1, "standard"), ("hard", "hard"))
        finally:
            self.tool.LIMIT = before
            del self.tree.GameEngine
        self.assertLess(time.perf_counter() - started, 5)
        self.assertEqual(game["outcome"], "stuck")
        self.assertEqual(game["end_reason"], "cut off")
        self.assertEqual(game["asked"], 0)
        self.assertEqual(self.tool.share("stuck", "win"), 0.25)

    def test_a_game_the_engine_comes_apart_on_is_said_to_be_crashed(self):
        """An exception out of the ENGINE (a crash of the rules, not of the computer) ends that game alone: it is
        ``crashed``, worth a drawn game to the first seat, and says where it was raised.  Until 2026-12-29 it ended the
        whole run (PENDING 143).  The values are what ``tmp/probe/arena_crash_expect.py`` of the round's folder printed."""
        made = []

        class ComesApart:
            """An engine whose game comes apart as soon as it starts."""

            ai_issues = ()

            def __init__(self, state, **flags):
                self.state = state
                made.append(self)

            def start(self):
                self.state.turn_number = 23
                self.line = sys._getframe().f_lineno
                raise IndexError("tuple index out of range")

        self.tree.GameEngine = ComesApart
        try:
            game = self.tree.play(self.tree.scenario("duel", 0, 1, "standard"), ("hard", "hard"))
        finally:
            del self.tree.GameEngine
        self.assertEqual(game, {
            "outcome": "crashed", "turns": 23, "issues": 0, "identity": None, "seed": 1, "asked": 0,
            "end_reason": f"IndexError at tests/test_ai_arena.py:{made[0].line + 1}: tuple index out of range"})
        self.assertRegex(game["end_reason"], WHERE)

    def test_the_notebook_counts_what_was_offered_taken_and_asked(self):
        notebook = self.watched["notebook"]
        self.assertEqual(sorted(notebook), [
            "action_ms", "answered", "asked", "ended", "nothing", "offered", "option_ms", "taken", "why"])
        decisions = len(notebook["action_ms"])
        self.assertGreater(decisions, 0)
        self.assertGreater(sum(notebook["taken"].values()), 0)
        self.assertGreater(sum(notebook["offered"].values()), sum(notebook["taken"].values()))
        self.assertGreater(len(notebook["option_ms"]), 0)
        self.assertEqual(sum(notebook["taken"].values()) + notebook["ended"] + notebook["nothing"], decisions)
        self.assertEqual(sum(notebook["why"].values()), decisions)
        self.assertEqual(sum(notebook["asked"].values()), len(notebook["option_ms"]))
        self.assertEqual(sum(notebook["answered"].values()), len(notebook["option_ms"]))
        self.assertTrue(all(moment >= 0 for moment in notebook["action_ms"] + notebook["option_ms"]))
        for kind, taken in notebook["taken"].items():
            with self.subTest(kind=kind):
                self.assertGreaterEqual(notebook["offered"][kind], taken)
        for kind in notebook["offered"]:
            self.assertRegex(kind, r"^(skill:\w+|\w+)$")
        # a kind of request may carry a colon of its own (``bumian:use``): the reason is what follows the last one
        self.assertEqual(set(notebook["asked"]), {name.rsplit(":", 1)[0] for name in notebook["answered"]})


class AnotherTreeTests(unittest.TestCase):
    """The computer of another tree plays at every seat but the first, on the engine of this tree -- and in the second
    game of a pair it is at the first seat and this tree's computer at the others."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = arena()
        cls.tree = cls.tool.Tree(str(ROOT), "pokeshark.engine", "pokeshark.data")
        cls.other = cls.tool.load_other(str(ROOT))

    def test_it_is_read_under_another_name(self):
        self.assertIsNot(self.other.ai, self.tree.ai)
        self.assertIsNot(self.other.Difficulty, self.tree.Difficulty)
        self.assertEqual(self.tool.OTHER + ".engine.ai", self.other.ai.__name__)

    def test_the_same_play_read_from_two_trees_is_the_same_game(self):
        scenario = self.tree.scenario("five_player_identity", 1, 1, "all")
        here = self.tree.play(scenario, ("hard", "hard"))
        self.assertEqual(self.tree.play(scenario, ("hard", "hard"), other=self.other), here)

    def test_every_seat_but_the_first_plays_by_the_other_tree(self):
        here, there = [], []
        play_here, play_there = self.tree.ai.StrategicAI, self.other.ai.StrategicAI

        class Here(play_here):
            def __init__(self, **flags):
                super().__init__(**flags)
                here.append(1)

        class There(play_there):
            def __init__(self, **flags):
                super().__init__(**flags)
                there.append(1)

        self.tree.ai.StrategicAI, self.other.ai.StrategicAI = Here, There
        try:
            scenario = self.tree.scenario("five_player_identity", 2, 1, "all")
            self.tree.play(scenario, ("hard", "medium"), other=self.other)
            seats = (len(here), len(there))
            here.clear(), there.clear()
            self.tree.play(scenario, ("hard", "medium"), other=self.other, swapped=True)
        finally:
            self.tree.ai.StrategicAI, self.other.ai.StrategicAI = play_here, play_there
        self.assertEqual(seats, (1, 4))
        self.assertEqual((len(here), len(there)), (4, 1))

    def test_a_row_plays_each_scenario_twice_with_the_seats_exchanged(self):
        scenarios = [{"seed": 1}, {"seed": 2}, {"seed": 3}]
        self.assertEqual([(job[0]["seed"], job[1], job[2]) for job in arena()._paired(scenarios, "hard", "medium")], [
            (1, ("hard", "medium"), False), (2, ("hard", "medium"), False), (3, ("hard", "medium"), False),
            (1, ("medium", "hard"), False), (2, ("medium", "hard"), False), (3, ("medium", "hard"), False)])
        # against another tree the difficulties stay where they are -- this tree's is the first -- and the second game
        # says that that tree is at the first seat
        self.assertEqual(arena()._paired(scenarios, "hard", "medium", against=True), [
            ({"seed": 1}, ("hard", "medium"), False, False), ({"seed": 2}, ("hard", "medium"), False, False),
            ({"seed": 3}, ("hard", "medium"), False, False),
            ({"seed": 1}, ("hard", "medium"), False, True), ({"seed": 2}, ("hard", "medium"), False, True),
            ({"seed": 3}, ("hard", "medium"), False, True)])

    def test_a_tree_played_against_itself_is_one_half_exactly(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.tool.main(["league", "--tree", str(ROOT), "--against", str(ROOT), "--mode", "five_player_identity",
                                   "--games", "3", "--jobs", "1"])
        self.assertEqual(code, 0)
        rows = [line.split() for line in out.getvalue().splitlines() if line.startswith("   hard ")]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][:8], ["hard", "hard", "0.500", "0.000", "3", "3", "0", "0"])

    def test_a_row_against_another_tree_is_worth_what_the_two_computers_are_worth(self):
        """The same tree under another name gives one half whatever is done; so the other tree here is one whose computer
        plays no card at all, and this tree's has to win every game of the pair -- at the first seat and at the others.
        (Until 2026-12-16 the second game had this tree at the first seat as well: the row came out 0.500.)"""
        class PlaysNothing:
            def __init__(self, *, difficulty, personality):
                self.difficulty = difficulty

            def choose_action(self, view, actions):
                return None

            def choose_option(self, view, request):
                return next((option.choice_id for option in request.options if option.category == "pass"),
                            request.options[0].choice_id if request.options else ())

        play_there = self.other.ai.StrategicAI
        self.other.ai.StrategicAI = PlaysNothing
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = self.tool.main(["league", "--tree", str(ROOT), "--against", str(ROOT), "--versus", "hard",
                                       "--mode", "duel", "--games", "3", "--jobs", "1"])
        finally:
            self.other.ai.StrategicAI = play_there
        self.assertEqual(code, 0)
        rows = [line.split() for line in out.getvalue().splitlines() if line.startswith("   hard ")]
        self.assertEqual(rows[0][:7], ["hard", "hard", "1.000", "0.000", "6", "0", "0"])


    def test_the_league_goes_on_where_the_engine_comes_apart_on_a_game(self):
        """A game the ENGINE comes apart on is one crashed game of its row -- worth a drawn game, written down with its
        seed, its turn and where it was raised -- and the other games of the row and the rows after it are played.
        (Until 2026-12-29 one such game ended the whole league: PENDING 143.)  The engine here is a scripted one, so
        that nothing depends on how the computer plays: a game ends at once, the first seat winning where its policy is
        the hard one -- save in the game of the second scenario, where the engine comes apart at its 23rd turn.  The
        values are what ``tmp/probe/arena_crash_expect.py`` of the round's folder printed."""
        hero = self.tool.Tree(str(ROOT), "pokeshark.engine", "pokeshark.data").scenario("duel", 1, 500, "all")["hero"]
        gameplay = importlib.import_module("pokeshark.engine.gameplay")
        real = gameplay.GameEngine
        lines = []

        class Scripted:
            ai_issues = ()

            def __init__(self, state, ai_by_player, **flags):
                self.state = state
                self.first_is_hard = str(ai_by_player["P1"].inner.difficulty) == "hard"

            def start(self):
                if self.state.players[0].hero_id == hero:
                    self.state.turn_number = 23
                    lines.append(sys._getframe().f_lineno + 1)          # the line of the raise below
                    raise IndexError("tuple index out of range")
                self.finished, self.spectator_waiting = True, False
                self.player_outcome = "win" if self.first_is_hard else "loss"

        gameplay.GameEngine = Scripted
        with tempfile.TemporaryDirectory() as folder:
            written = str(Path(folder) / "league.json")
            out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out):
                    code = self.tool.main(["league", "--tree", str(ROOT), "--mode", "duel", "--seed", "500", "--games", "3",
                                           "--jobs", "1", "--json", written])
            finally:
                gameplay.GameEngine = real
            found = json.loads(Path(written).read_text(encoding="utf-8"))
        self.assertEqual((code, hero, sorted(set(lines)), len(lines)), (0, "liubei", [lines[0]], 6))
        said = f"IndexError at tests/test_ai_arena.py:{lines[0]}: tuple index out of range"
        self.assertRegex(said, WHERE)
        self.assertEqual(found["modes"]["duel"], {
            "simple/medium": {"share": 0.5, "interval": 0.0, "won": 2, "lost": 2, "drawn": 0, "cut_off": 0, "stuck": 0,
                              "crashed": 2, "crashed_games": [[501, 23, said], [501, 23, said]], "mean_turns": 7.7,
                              "by_side": {"drawn": [0.5, 3]}},
            "simple/hard": {"share": 0.1667, "interval": 0.3267, "won": 0, "lost": 4, "drawn": 0, "cut_off": 0, "stuck": 0,
                            "crashed": 2, "crashed_games": [[501, 23, said], [501, 23, said]], "mean_turns": 7.7,
                            "by_side": {"drawn": [0.1667, 3]}},
            "medium/hard": {"share": 0.1667, "interval": 0.3267, "won": 0, "lost": 4, "drawn": 0, "cut_off": 0, "stuck": 0,
                            "crashed": 2, "crashed_games": [[501, 23, said], [501, 23, said]], "mean_turns": 7.7,
                            "by_side": {"drawn": [0.1667, 3]}},
        })
        printed = out.getvalue().splitlines()
        rows = [line for line in printed if line.split()[:1] and line.split()[0] in ("simple", "medium", "hard")]
        self.assertEqual([[line.split()[index] for index in (0, 1, 2, 4, 5, 6, 7, 8, 9)] for line in rows], [
            ["simple", "medium", "0.500", "2", "2", "0", "0", "0", "2"],
            ["simple", "hard", "0.167", "0", "4", "0", "0", "0", "2"],
            ["medium", "hard", "0.167", "0", "4", "0", "0", "0", "2"]])
        where = [line for line in printed if "came apart on the game of seed" in line]
        self.assertEqual(where, [f'{"":11}the engine came apart on the game of seed 501 at turn 23: {said}'] * 6)


class KindTests(unittest.TestCase):
    """How the arena names the kinds of actions it counts."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tree = arena().Tree(str(ROOT), "pokeshark.engine", "pokeshark.data")

    def test_a_card_by_what_the_computer_calls_it_and_a_skill_by_its_name(self):
        feature = self.tree.feature
        self.assertEqual(feature(action("play:kill:card:spades_7_standard_2:AI1", "card:spades_7_standard_2")), "kill")
        self.assertEqual(feature(action("play:tao:card:diamonds_Q_standard_1", "card:diamonds_Q_standard_1")), "peach")
        self.assertEqual(feature(action("equip:bagua_formation:card:spades_2_standard_1", "card:spades_2_standard_1")), "equip_armor")
        self.assertEqual(feature(action("equip:jueying:card:spades_5_standard_2", "card:spades_5_standard_2")), "equip_mount")
        self.assertEqual(feature(action("equip:qinggang_sword:card:spades_6_standard_1", "card:spades_6_standard_1")), "equip_weapon")

    def test_a_card_the_computer_has_no_name_for_by_its_kind(self):
        feature = self.tree.feature
        self.assertEqual(feature(action("play:lightning:card:spades_A_standard_1", "card:spades_A_standard_1")), "lightning")
        self.assertEqual(feature(action("play:borrow_sword:card:clubs_Q_standard_1:AI1:AI4", "card:clubs_Q_standard_1")), "borrow_sword")

    def test_a_skill_by_its_name_whatever_tree_of_names_it_is_in(self):
        feature = self.tree.feature
        self.assertEqual(feature(action("skill:bumian", skill="bumian")), "skill:bumian")
        self.assertEqual(feature(action("skill:yingzi", skill="zhouyu.yingzi")), "skill:yingzi")
        self.assertEqual(feature(action("skill:rende:AI2", skill="rende")), "skill:rende")


class CommandTests(unittest.TestCase):
    def test_a_report_of_games_that_went_on_for_forever_is_written(self):
        tool = arena()
        stuck = {"outcome": "stuck", "turns": 16, "end_reason": "cut off", "issues": 0, "identity": None, "asked": 20887}
        played = {"outcome": "loss", "turns": 20, "end_reason": "normal", "issues": 0, "identity": None, "notebook": {
            "offered": {"kill": 5}, "taken": {"kill": 2}, "asked": {"flash": 3}, "answered": {"flash:prefer_flash": 3},
            "why": {"baseline": 2, "no_positive_policy_score": 1}, "ended": 1, "nothing": 2, "action_ms": [0.001], "option_ms": [0.002]}}
        record = tool._summarise([stuck, played])
        self.assertEqual(record['games'], 2)
        self.assertEqual(record['outcomes'], {'stuck': 1, 'loss': 1})
        self.assertEqual((record['turns'], record['mean_turns']), (20, 20.0))
        self.assertEqual((record['offered'], record['taken'], record['asked'], record['why']), (
            {'kill': 5}, {'kill': 2}, {'flash': 3}, {'baseline': 2, 'no_positive_policy_score': 1}))
        self.assertEqual((record['ended'], record['nothing'], record['action_ms'], record['option_ms']), (1, 2, [0.001], [0.002]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool._print_report('duel', 'hard', record)
            tool._print_report('duel', 'hard', tool._summarise([stuck, dict(stuck)]))
        self.assertIn("2 games, 20.0 turns a game; outcomes {'stuck': 1, 'loss': 1}", out.getvalue())
        self.assertIn("; 1 of them went on for ever and were cut off", out.getvalue())
        self.assertIn("2 games, 0 turns a game; outcomes {'stuck': 2}", out.getvalue())
        self.assertIn("; 2 of them went on for ever and were cut off", out.getvalue())

    def test_a_report_of_games_the_engine_came_apart_on_is_written(self):
        """A crashed game is counted among the outcomes and nowhere else, and the report says where each one came
        apart.  The values are what ``tmp/probe/arena_crash_expect.py`` of the round's folder printed."""
        tool = arena()
        stuck = {"outcome": "stuck", "turns": 16, "end_reason": "cut off", "issues": 0, "identity": None, "asked": 20887}
        crashed = {"outcome": "crashed", "turns": 23, "issues": 0, "identity": None, "asked": 61, "seed": 20271434,
                   "end_reason": "IndexError at pokeshark/engine/gameplay.py:4321: tuple index out of range"}
        played = {"outcome": "loss", "turns": 20, "end_reason": "normal", "issues": 0, "identity": None, "notebook": {
            "offered": {"kill": 5}, "taken": {"kill": 2}, "asked": {"flash": 3}, "answered": {"flash:prefer_flash": 3},
            "why": {"baseline": 2, "no_positive_policy_score": 1}, "ended": 1, "nothing": 2, "action_ms": [0.001], "option_ms": [0.002]}}
        record = tool._summarise([stuck, crashed, played])
        self.assertEqual((record['games'], record['outcomes'], record['turns'], record['mean_turns'], record['issues']), (
            3, {'stuck': 1, 'crashed': 1, 'loss': 1}, 20, 20.0, 0))
        self.assertEqual(record['crashed'], [[20271434, 23, "IndexError at pokeshark/engine/gameplay.py:4321: tuple index out of range"]])
        self.assertEqual((record['offered'], record['taken'], record['ended'], record['nothing']), ({'kill': 5}, {'kill': 2}, 1, 2))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool._print_report('duel', 'hard', record)
        self.assertEqual(out.getvalue().splitlines()[1:3], [
            "duel, every seat hard: 3 games, 20.0 turns a game; outcomes {'stuck': 1, 'crashed': 1, 'loss': 1}; "
            "the engine refused what the computer chose 0 times; 1 of them went on for ever and were cut off; "
            "1 of them the engine came apart on",
            "   the engine came apart on the game of seed 20271434 at turn 23: "
            "IndexError at pokeshark/engine/gameplay.py:4321: tuple index out of range"])

    def test_the_report_and_the_bench_run(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.tool_main(["report", "--tree", str(ROOT), "--mode", "duel", "--difficulty", "simple", "--games", "2", "--jobs", "1"])
            self.assertEqual(self.tool_main(["bench", "--tree", str(ROOT), "--games", "1", "--jobs", "1"]), 0)
        self.assertEqual(code, 0)
        self.assertIn("duel, every seat simple: 2 games", out.getvalue())
        self.assertIn("kind of action", out.getvalue())

    @staticmethod
    def tool_main(argv):
        return arena().main(argv)


if __name__ == "__main__":
    unittest.main()

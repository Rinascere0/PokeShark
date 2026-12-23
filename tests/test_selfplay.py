"""The command line plays a game out in every mode and hands out records that play again."""
from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from pokeshark import selfplay
from pokeshark.table import Table

MODES = ("duel", "two_heroes", "five_player_identity")
SEED = 20261208


def run(*arguments: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = selfplay.main(list(arguments))
    return code, out.getvalue()


class SelfplayTests(unittest.TestCase):
    def test_a_game_is_played_out_in_every_mode_with_every_player(self) -> None:
        for mode in MODES:
            for player in selfplay.PLAYERS:
                with self.subTest(mode=mode, player=player):
                    code, out = run("--mode", mode, "--player", player, "--seed", str(SEED), "--quiet")
                    self.assertEqual(code, 0)
                    self.assertRegex(out, rf"^{mode}, \w+, seed {SEED}: (win|loss|draw|unfinished) \([\w_]+, \w+\) after \d+ turns; \d+ answers\.\n$")

    def test_the_game_is_told_as_it_goes(self) -> None:
        _code, out = run("--mode", "two_heroes", "--player", "active", "--seed", str(SEED))
        self.assertRegex(out.splitlines()[0], r"^two_heroes, medium, your hero \w+( as \w+)?, seed \d+; seats: P1, AI1, AI2$")
        # the deal seats the landlord anywhere: the person's seat may be asked before it plays its first phase
        self.assertRegex(out, r"-> request \d+ \(play\) to P1: the play phase, ")
        self.assertIn('answer: {"type": ', out)
        self.assertRegex(out, r"\(only you\) ")
        self.assertEqual(len(re.findall(r"^-> request ", out, flags=re.M)), len(re.findall(r"^   answer: ", out, flags=re.M)))

    def test_the_json_output_is_a_record_that_plays_again(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            written = Path(folder) / "game.json"
            code, out = run("--seed", str(SEED), "--hero", "guanyu", "--json", "--record", str(written))
            self.assertEqual(code, 0)
            record = json.loads(out)
            self.assertEqual(json.loads(written.read_text(encoding="utf-8")), record)
        self.assertEqual(record["seed"], SEED)
        self.assertEqual(record["setup"]["hero"], "guanyu")
        again = Table.replay(record)
        self.assertIsNotNone(again.result)
        self.assertEqual(again.record, record)

    def test_a_seed_left_out_is_drawn_and_told(self) -> None:
        _code, first = run("--quiet")
        _code, second = run("--quiet")
        seeds = [re.search(r"seed (\d+)", out).group(1) for out in (first, second)]
        self.assertNotEqual(seeds[0], seeds[1], "a seed left out is drawn anew")
        # and the seed a game tells is the one its record carries
        with tempfile.TemporaryDirectory() as folder:
            written = Path(folder) / "game.json"
            _code, out = run("--quiet", "--record", str(written))
            record = json.loads(written.read_text(encoding="utf-8"))
            self.assertEqual(str(record["seed"]), re.search(r"seed (\d+)", out).group(1))
            self.assertEqual(Table.replay(record).setup.seed, record["seed"])


if __name__ == "__main__":
    unittest.main()

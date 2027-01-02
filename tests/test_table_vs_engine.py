"""The table is a faithful driver of the engine: with the computer in the person's seat it plays the game
the engine plays when it takes every seat itself.

The corpus (``tests/test_corpus.py``) pins the engine's own games.  This pins the way the table leads a
game: request for request, through plays, prompts, the player's death and watching on, the lines are the
same as when nobody is seated at the table.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from pokeshark.table import Table, TableSetup
from tests.test_corpus import corpus_tool


class TableAgainstEngineTests(unittest.TestCase):
    def test_with_the_computer_in_the_persons_seat_the_table_plays_the_engines_game(self) -> None:
        corpus = corpus_tool()
        engine = corpus.Engine(str(Path(__file__).resolve().parents[1]), "pokeshark.engine", "pokeshark.data")
        compared = 0
        for scenario in corpus.scenarios(engine, corpus.MODES, corpus.DIFFICULTIES, seeds=3,
                                         base_seed=corpus.BASE_SEED, shard="0/1"):
            table = Table(TableSetup(mode=scenario["mode"], difficulty=scenario["difficulty"], hero=scenario["hero"],
                                     identity=scenario["identity"], seed=scenario["seed"]))
            transition = table.start()
            while transition.request is not None:
                transition = table.step(transition.request.id, table.computer_answer())
            # every line of the game, the private ones too: each seat's own view of the log, merged
            lines = {}
            for seat in table.seats:
                for event in table.events(seat):
                    if event["kind"] == "log":
                        lines[event["seq"]] = [event["turn"], event["text"]]
            mine = [lines[seq] for seq in sorted(lines)]
            record = engine.play(scenario)
            its_own = [[line.turn_number, line.text] for line in record["logs"]]
            draft = [[0, line["text"]] for line in record.get("draft", ())]
            with self.subTest(key=corpus.key_of(scenario)):
                self.assertEqual(table.result.outcome, record["outcome"])
                self.assertEqual(table.result.turns, record["turns"])
                self.assertEqual(mine[:len(draft)], draft)      # the draft's lines stand ahead of the game's
                game = mine[len(draft):]
                if len(its_own) == 400:
                    game = game[-400:]              # the engine keeps only its last 400 lines; the table keeps all
                self.assertEqual(game, its_own)
            compared += 1
        self.assertEqual(compared, 36)


if __name__ == "__main__":
    unittest.main()

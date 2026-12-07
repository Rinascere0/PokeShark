"""The rules still play the games they were recorded playing.

``tests/corpus/baseline.jsonl`` holds, for 1,800 games the computer played against itself from fixed seeds
(three modes, three difficulties, 200 seeds each), a digest of everything the engine was told, did and
ended with.  A change in the rules that is not meant to change a game shows up here as another digest.
The suite replays a sample, three seeds per mode and difficulty.  The whole corpus takes half a minute
and is replayed when ``POKESHARK_CORPUS=all`` is in the environment, or with ``tools/corpus.py``.
"""
from __future__ import annotations

import importlib.util
import json
import os
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "tests" / "corpus" / "baseline.jsonl"
SAMPLE = (0, 97, 199)                 # which seeds of every mode and difficulty the suite replays


def corpus_tool():
    """``tools/corpus.py``, which runs against any tree and is therefore not a package of its own."""
    spec = importlib.util.spec_from_file_location("corpus_tool", ROOT / "tools" / "corpus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CorpusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.corpus = corpus_tool()
        self.engine = self.corpus.Engine(str(ROOT), "pokeshark.engine", "pokeshark.data")
        self.recorded = {}
        for line in BASELINE.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                row = json.loads(line)
                self.recorded[row["key"]] = row

    def scenarios(self, every: bool):
        for scenario in self.corpus.scenarios(self.engine, self.corpus.MODES, self.corpus.DIFFICULTIES, seeds=200,
                                              base_seed=self.corpus.BASE_SEED, shard="0/1"):
            if every or (scenario["seed"] - self.corpus.BASE_SEED) % 200 in SAMPLE:
                yield scenario

    def replay(self, every: bool) -> int:
        checked = 0
        for scenario in self.scenarios(every):
            line = self.corpus.line_of(scenario, self.engine.play(scenario))
            recorded = self.recorded.get(line["key"])
            with self.subTest(key=line["key"]):
                self.assertIsNotNone(recorded, "the game is not in the baseline")
                for name, value in recorded.items():
                    self.assertEqual(line[name], value, name)
            checked += 1
        return checked

    def test_the_baseline_is_three_modes_by_three_difficulties_by_two_hundred_seeds(self) -> None:
        counted = Counter((row["mode"], row["difficulty"]) for row in self.recorded.values())
        self.assertEqual(len(self.recorded), 1800)
        self.assertEqual(set(counted), {(mode, difficulty) for mode in self.corpus.MODES for difficulty in self.corpus.DIFFICULTIES})
        self.assertEqual(set(counted.values()), {200})

    def test_a_sample_of_the_recorded_games_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=False), 27)

    @unittest.skipUnless(os.environ.get("POKESHARK_CORPUS") == "all",
                         "set POKESHARK_CORPUS=all to replay all 1,800 games (about half a minute)")
    def test_every_recorded_game_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=True), 1800)


if __name__ == "__main__":
    unittest.main()

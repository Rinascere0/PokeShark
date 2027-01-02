"""The rules still play the games they were recorded playing.

``tests/corpus/baseline.jsonl`` holds, for 1,800 games the computer played against itself from fixed seeds
(three modes, three difficulties, 200 seeds each), a digest of everything the engine was told, did and
ended with.  A change in the rules that is not meant to change a game shows up here as another digest.
The suite replays a sample, three seeds per mode and difficulty.  The whole corpus takes half a minute
and is replayed when ``POKESHARK_CORPUS=all`` is in the environment, or with ``tools/corpus.py``.

``tests/corpus/skills.jsonl`` holds the same for games laid out from all 110 heroes (three modes,
three difficulties, ``WildCorpusTests.SEEDS`` seeds each), where the skills of the wild kingdom act: it holds
each skill's present ruling.  A game of it may change where a skill was meant to change -- that is written
down first (``docs/CHANGELOG.md``) and the file is recorded again; nothing else may change a game of either.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPORA = ROOT / "tests" / "corpus"


def corpus_tool():
    """``tools/corpus.py``, which runs against any tree and is therefore not a package of its own."""
    spec = importlib.util.spec_from_file_location("corpus_tool", ROOT / "tools" / "corpus.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RecordedCorpus(unittest.TestCase):
    """What a recorded corpus is held by: its file, the pool of its heroes and how many seeds; ``SAMPLE`` says which
    seeds of every mode and difficulty the suite replays by default."""
    FILE = ""
    POOL = "standard"
    SEEDS = 200
    SAMPLE = ()

    def setUp(self) -> None:
        self.corpus = corpus_tool()
        self.engine = self.corpus.Engine(str(ROOT), "pokeshark.engine", "pokeshark.data")
        self.recorded = {}
        for line in (CORPORA / self.FILE).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                row = json.loads(line.split("  # ")[0])        # a game of another pool says its hero after the line
                self.recorded[row["key"]] = row

    def scenarios(self, every: bool):
        for scenario in self.corpus.scenarios(self.engine, self.corpus.MODES, self.corpus.DIFFICULTIES, seeds=self.SEEDS,
                                              base_seed=self.corpus.BASE_SEED, shard="0/1", pool=self.POOL):
            if every or (scenario["seed"] - self.corpus.BASE_SEED) % self.SEEDS in self.SAMPLE:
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

    def how_many(self) -> None:
        counted = Counter((row["mode"], row["difficulty"]) for row in self.recorded.values())
        self.assertEqual(len(self.recorded), len(self.corpus.MODES) * len(self.corpus.DIFFICULTIES) * self.SEEDS)
        self.assertEqual(set(counted), {(mode, difficulty) for mode in self.corpus.MODES for difficulty in self.corpus.DIFFICULTIES})
        self.assertEqual(set(counted.values()), {self.SEEDS})
        # the baseline was recorded before there were pools of heroes: its games are the standard pool's
        self.assertEqual({row.get("pool", "standard") for row in self.recorded.values()}, {self.POOL})


class CorpusTests(RecordedCorpus):
    """The 2,400 games of the twenty-five standard heroes: the 1,800 recorded at the end of stage E (2026-12-07)
    with the arena's 600 beside them (2027-01-02, PENDING 184: the arena entered the matrix and the corpora)."""

    FILE = "baseline.jsonl"
    SEEDS = 200
    SAMPLE = (0, 97, 199)

    def test_a_field_that_says_so_is_not_in_the_digest(self) -> None:
        """``EventLog.cards`` (the cards a line names) was added on 2026-12-11, after the corpus was recorded, and every game
        names cards: it says ``digest="never"``, so every recorded game keeps its digest.  A field that says
        ``digest="default"`` -- one a later hero alone touches -- is in the digest of a game that touched it only."""
        from dataclasses import dataclass, field
        from pokeshark.engine.gameplay import EventLog

        @dataclass
        class Seat:
            hp: int
            piles: int = field(default=0, metadata={"digest": "default"})

        for log in (EventLog(3, "张飞使用【杀】。"), EventLog(3, "张飞使用【杀】。", (), ("card:spades_7_standard_1",))):
            self.assertEqual(self.corpus.canonical(log), {"turn_number": 3, "text": "张飞使用【杀】。", "private_to": []})
        self.assertEqual(self.corpus.canonical(Seat(4)), {"hp": 4})
        self.assertEqual(self.corpus.canonical(Seat(4, 2)), {"hp": 4, "piles": 2})
        self.assertEqual(self.corpus.canonical([Seat(3), "x", None]), [{"hp": 3}, "x", None])

    def test_the_baseline_is_four_modes_by_three_difficulties_by_two_hundred_seeds(self) -> None:
        self.how_many()

    def test_a_sample_of_the_recorded_games_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=False), 36)

    @unittest.skipUnless(os.environ.get("POKESHARK_CORPUS") == "all",
                         "set POKESHARK_CORPUS=all to replay all 2,400 games")
    def test_every_recorded_game_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=True), 2400)


class WildCorpusTests(RecordedCorpus):
    """Games laid out from all 110 heroes: the 540 recorded 2026-12-24 for the pack 七域传说 (L00) after #65, the
    arena's 180 beside them (2027-01-02, PENDING 184).  Every seed plays a hero of the wild kingdom as the person's
    seat."""

    FILE = "skills.jsonl"
    POOL = "all"
    SEEDS = 60
    SAMPLE = (0, 29, 59)

    def test_the_corpus_is_four_modes_by_three_difficulties_by_sixty_seeds(self) -> None:
        self.how_many()

    def test_a_sample_of_the_recorded_games_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=False), 36)

    @unittest.skipUnless(os.environ.get("POKESHARK_CORPUS") == "all",
                         "set POKESHARK_CORPUS=all to replay all 720 games")
    def test_every_recorded_game_plays_out_the_same(self) -> None:
        self.assertEqual(self.replay(every=True), 720)


class CompareTests(unittest.TestCase):
    """``compare`` reads what ``record`` writes.  A game laid out from a pool of another name ends its line with the
    hero of the person's seat, for a reader; the loader of ``compare`` handed the whole line to ``json.loads`` until
    2026-12-11, so it stopped on the first line of ``tests/corpus/skills.jsonl`` -- seen when both corpora were
    recorded again (stage D) and the second could not be compared with the tool that made it."""

    def test_compare_reads_the_line_record_writes_for_a_game_of_another_pool(self) -> None:
        corpus = corpus_tool()
        row = {"key": "duel/hard/20261207", "mode": "duel", "difficulty": "hard", "seed": 20261207, "hero": "guanyu",
               "identity": None, "pool": "all", "outcome": "win", "turns": 3, "end_reason": "normal", "logs": 1,
               "actions": 2, "decisions": 4, "issues": 0, "digest": "a" * 64}
        plain = dict(row, key="duel/hard/20261208", pool="standard")      # a line without the hero
        with tempfile.TemporaryDirectory() as room:
            before, after = (Path(room) / name for name in ("before.jsonl", "after.jsonl"))
            before.write_text("# a head, for a reader\n\n" + json.dumps(row) + "  # guanyu\n" + json.dumps(plain) + "\n",
                              encoding="utf-8")
            after.write_text(json.dumps(dict(row, digest="b" * 64)) + "  # guanyu\n" + json.dumps(plain) + "\n",
                             encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as said:
                status = corpus.main(["compare", str(before), str(after), "--details", "0"])
        self.assertEqual(status, 1)
        self.assertEqual(said.getvalue().splitlines(),
                         ["2 games before, 2 after; 1 the same, 1 different; only before: 0, only after: 0"])


if __name__ == "__main__":
    unittest.main()

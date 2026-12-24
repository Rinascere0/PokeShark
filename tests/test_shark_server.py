"""What the link between a page and the server says (``pokeshark/server.py``).

``LinkTests`` use no socket: the page is a list the messages land in.  The server of ``serve.py``, with a real
socket, is ``tests/test_shark_serve.py``'s.

The fixed games of ``LinkTests`` are played by the computer of the starting point of the plan of the AI
(``tests/frozen_ai.py``); ``LiveComputerTests`` put the computer of today at the table.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from pokeshark import presenter, records
from pokeshark import table as table_module
from pokeshark.data import packs as pack_data
from pokeshark.server import AUTO, KEYS, SEED_TOP, VERSION, WENT_WRONG, Gone, SharkLink
from pokeshark.table import PLAY, PRESENT, PROMPT, SPECTATE, Table, TableSetup, fingerprint

from tests import frozen_ai

ROOT = Path(__file__).resolve().parents[1]
FIVE = {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning", "identity": "rebel", "seed": 20261207}
OPEN = {"v": 1, "kind": "open", **FIVE}
NO_GAMES = {"games": 0, "win": 0, "loss": 0, "draw": 0, "unfinished": 0}
THE_END = {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 19,   # the 军争 deck: probed again (2026-12-23)
           "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"}


def answer_for(request: dict | None) -> dict | None:
    """What answers by itself once it was waited for: a pause, a spectator's stop.  A play or a prompt of the
    player is the computer's (托管)."""
    if request is None:
        return None
    return {PRESENT: {"type": "presented"}, SPECTATE: {"type": "next"}}.get(request["kind"], {"type": AUTO})


def played(setup: TableSetup) -> Table:
    """A table played to its end the way a page under 托管 plays it: pauses acknowledged, the spectator's stops
    answered, and the computer's answer wherever the player is asked."""
    table = Table(setup, presentation=True)
    table.start()
    while table.pending is not None:
        request = table.pending
        answer = table.computer_answer() if request.kind in (PLAY, PROMPT) else answer_for({"kind": request.kind})
        table.step(request.id, answer, seat="P1")
    return table


def setup_of(message: dict) -> TableSetup:
    return TableSetup(**{key: message[key] for key in ("mode", "difficulty", "hero", "identity", "seed")})


def setUpModule():
    """The fixed games of these tests are played by the computer of the starting point of the plan of the AI
    (``tests/frozen_ai.py``): what is pinned here is the link, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


class LinkCase(unittest.TestCase):

    def setUp(self):
        room = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, room, True)
        self.data = room / "data"
        self.sent: list[dict] = []
        self.link = SharkLink(self.sent.append, data_dir=self.data)

    def open(self, **changes) -> dict:
        """Open a game as ``OPEN`` with ``changes``; the first message that brought."""
        self.link.handle(dict(OPEN, **changes))
        return self.sent[0]

    def play_out(self) -> list[dict]:
        """Answer whatever comes as a page under 托管 does, to the end of the game; the messages that brought."""
        while self.link.table is not None and self.link.table.pending is not None:
            view = self.sent[-1]["view"]
            self.link.handle({"v": 1, "kind": "answer", "request": view["request"]["id"], "answer": answer_for(view["request"])})
        return self.sent[1:]

    def refused(self) -> list[tuple]:
        """``(request, reason, detail)`` of every message refused so far."""
        return [(message["request"], message["reason"], message["detail"]) for message in self.sent if message["kind"] == "refused"]


class LinkTests(LinkCase):

    def test_the_page_is_told_what_the_set_up_offers_and_how_many_games_are_kept(self):
        self.link.hello()
        form = self.sent[-1]
        self.assertEqual([(message["kind"], message["v"]) for message in self.sent], [("form", VERSION)])
        self.assertEqual(form["form"], json.loads((ROOT / "tests/shark_views/setup.json").read_text(encoding="utf-8")))
        self.assertEqual((form["stats"], form["name"]), (NO_GAMES, presenter.Theme.load().name))
        self.assertEqual(SharkLink(self.sent.append).data_dir, ROOT / "saves")

    def test_the_form_carries_the_codex_the_set_up_page_opens(self):
        """``codex`` beside ``form`` (2026-12-17): what ``presenter.codex_view`` makes of the theme, whole -- the page draws
        it and asks nothing more of the server while it is read."""
        self.link.hello()
        codex = self.sent[-1]["codex"]
        self.assertEqual(codex, presenter.codex_view(presenter.Theme.load()))
        self.assertEqual(list(self.sent[-1]), ["v", "kind", "form", "codex", "stats", "name"])
        # and it is there again each time the page is sent back to the set-up -- the form comes alone --: after a game,
        # with its record kept, and in the middle of one, which is not kept
        for kept in (True, False):
            self.link.handle(OPEN)
            if kept:
                self.play_out()
            sent = len(self.sent)
            self.link.handle({"v": 1, "kind": "leave"})
            self.assertEqual([(message["kind"], "codex" in message) for message in self.sent[sent:]], [("form", True)], kept)
            self.assertEqual(self.sent[-1]["codex"], codex)
        self.assertEqual(self.sent[-1]["stats"]["games"], 1)

    def test_what_is_not_a_message_is_refused_and_opens_nothing(self):
        for message in ([1, 2, 3], "open", {"v": 2, "kind": "leave"}, {"v": True, "kind": "leave"},
                        {"v": 1.0, "kind": "leave"}, {"v": 1, "kind": "nope"}, {"v": 1, "kind": ["open"]},
                        {"v": 1, "kind": "open"}, dict(OPEN, extra=1)):
            with self.subTest(message=message):
                self.link.handle(message)
        self.assertEqual(set(self.refused()), {(None, "message", "a message is an object"),
                                              (None, "message", f"a message is one of {', '.join(KEYS)} of version {VERSION}"),
                                              (None, "message", f"a message of kind open has the keys {', '.join(KEYS['open'])}")})
        self.assertEqual((len(self.sent), self.link.table), (9, None))

    def test_a_set_up_that_is_not_one_of_the_form_opens_nothing(self):
        seed_word = f"seed is a whole number from 0 to {SEED_TOP}, or nothing"
        for changes, detail in (({"mode": "zhizhu"}, "unknown mode: zhizhu"),
                                ({"difficulty": "nightmare"}, "'nightmare' is not a valid Difficulty"),
                                ({"hero": "nobody"}, "unknown hero: nobody"),
                                ({"identity": "spy"}, "'spy' is not a valid Identity"),
                                ({"mode": "duel"}, "an identity is chosen in an identity game only"),
                                ({"hero": 7}, "hero is a word of the form, or nothing"),
                                ({"identity": False}, "identity is a word of the form, or nothing"),
                                ({"seed": "12"}, seed_word), ({"seed": True}, seed_word), ({"seed": -1}, seed_word),
                                ({"seed": SEED_TOP + 1}, seed_word),
                                ({"mode": ""}, "mode is a word of the form"),
                                ({"difficulty": "x" * 65}, "difficulty is a word of the form")):
            with self.subTest(changes=changes):
                self.link.handle(dict(OPEN, **changes))
                self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["request"], self.sent[-1]["reason"], self.sent[-1]["detail"]),
                                 ("refused", None, "setup", detail))
        self.assertIsNone(self.link.table)
        # what the set-up leaves empty is drawn -- the hero, the seed -- and a duel opens without an identity
        self.link.handle(dict(OPEN, mode="duel", identity=None, hero=None, seed=7))
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["view"]["mode"], self.sent[-1]["view"]["request"] is not None),
                         ("table", "duel", True))
        self.assertIsNotNone(self.link.table.setup.hero)
        self.link.handle(dict(OPEN, mode="duel", identity=None, seed=7))
        self.assertEqual((self.sent[-1]["kind"], self.link.table.setup.seed is not None), ("table", True))

    def test_a_pool_of_packs_opens_a_game_from_the_packs_that_are_on_and_what_is_not_a_pool_is_refused(self):
        """The pool as a set-up writes it since 2026-12-15 -- ``wild+B00+E03``: the heroes of those packs of the wild
        kingdom alone.  It is one word of the form, still: the table lays the game out from it; a pool that is not one (an
        unknown pack, a pack beside another pool than the wild kingdom's, a pack named twice, a mark with no pack after
        it) and a hero of a pack that is off are refused, as any set-up the table does not take."""
        base = set(pack_data.pack_heroes("B00"))
        for pool, detail in (("wild+B09", "unknown pool of heroes: wild+B09"), ("standard+B00", "unknown pool of heroes: standard+B00"),
                             ("wild+B00+B00", "unknown pool of heroes: wild+B00+B00"), ("wild+", "unknown pool of heroes: wild+")):
            with self.subTest(pool=pool):
                self.link.handle(dict(OPEN, pool=pool, mode="duel", identity=None, hero=None, seed=7))
                self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["reason"], self.sent[-1]["detail"]), ("refused", "setup", detail))
                self.assertIsNone(self.link.table)
        self.link.handle(dict(OPEN, pool="wild+B00", mode="duel", identity=None, hero="mudsdale", seed=7))
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["reason"], self.sent[-1]["detail"]),
                         ("refused", "setup", "the hero is not in this pool of heroes: mudsdale"))
        self.assertIsNone(self.link.table)
        self.link.handle(dict(OPEN, pool="wild+B00+E03", mode="duel", identity=None, hero="mudsdale", seed=7))
        self.assertEqual((self.sent[-1]["kind"], self.link.table.setup.hero_pool, self.link.table.setup.hero), ("table", "wild+B00+E03", "mudsdale"))
        self.link.handle(dict(OPEN, pool="wild+B00", mode="duel", identity=None, hero=None, seed=7))     # the hero is drawn from the pack
        self.assertEqual((self.sent[-1]["kind"], self.link.table.setup.hero_pool, self.link.table.setup.hero in base), ("table", "wild+B00", True))

    def test_a_game_is_opened_as_asked_and_the_page_is_given_its_first_model(self):
        first = self.open()
        request = first["view"]["request"]
        self.assertEqual((first["kind"], first["v"], first["view"]["view"]), ("table", VERSION, 1))
        self.assertEqual((request["id"], request["kind"], request["seat"], request["ms"]),
                     (1, PRESENT, None, 700))   # the first stop is the cue of the draw phase (2026-12-18)
        self.assertEqual((len(first["view"]["log"]), first["view"]["seq"], len(first["view"]["seats"]), len(first["view"]["hand"])),
                         (2, 5, 5, 4))       # the game stops at the draw cue, before two later lines of the log
        self.assertEqual(self.link.table.pending.id, 1)
        self.assertEqual(setup_of(OPEN), self.link.table.setup)

    def test_what_the_table_does_not_take_is_refused_and_nothing_moves(self):
        first = self.open()
        number = first["view"]["request"]["id"]
        before = fingerprint(self.link.table)
        keys_word = f"a message of kind answer has the keys {', '.join(KEYS['answer'])}"
        takes = "a present request takes presented, resign, not "
        not_taken = [
            ({"request": number + 5, "answer": {"type": "presented"}}, (number + 5, "stale_request", "waiting for 1, not 6")),
            ({"request": "1", "answer": {"type": "presented"}}, (None, "message", "request is the number of the request answered")),
            ({"request": True, "answer": {"type": "presented"}}, (None, "message", "request is the number of the request answered")),
            ({"request": number, "answer": {"type": "next"}}, (1, "not_allowed", takes + "'next'")),
            ({"request": number, "answer": {"type": "action", "id": "nope"}}, (1, "not_allowed", takes + "'action'")),
            ({"request": number, "answer": {"type": "choice", "ids": ["nope"]}}, (1, "not_allowed", takes + "'choice'")),
            ({"request": number, "answer": {"type": "end"}}, (1, "not_allowed", takes + "'end'")),
            ({"request": number, "answer": {"type": "resign", "why": "x"}}, (1, "bad_answer", "a resign answer has the keys type")),
            ({"request": number, "answer": {"type": AUTO}}, (1, "not_allowed", "the computer answers for the player's own play, prompt or pick only")),
            ({"request": number, "answer": "presented"}, (1, "bad_answer", "an answer is an object with a type")),
            ({"request": number, "answer": {"type": "presented"}, "more": 1}, (None, "message", keys_word)),
            ({"request": number}, (None, "message", keys_word)),
        ]
        for message, expected in not_taken:
            with self.subTest(message=message):
                self.link.handle({"v": 1, "kind": "answer", **message})
                self.assertEqual(self.refused()[-1], expected)
        self.assertEqual((len(self.sent), fingerprint(self.link.table), self.link.table.pending.id), (1 + len(not_taken), before, number))

    def test_an_answer_that_is_not_offered_does_not_reach_the_game_and_the_computer_s_answer_does(self):
        """A play and a prompt of the player.  An action, an option or a number of choices that is not offered is
        refused by the table's own check and leaves the game as it was; ``auto`` is answered with the computer's
        answer, so the whole game is the one a table plays under 托管."""
        seen = set()
        for seed in range(20261207, 20261207 + 40):
            self.link.handle({"v": 1, "kind": "leave"})          # a new game drops the one that was on
            self.sent.clear()
            message = dict(OPEN, seed=seed, hero=None, identity=None)
            self.link.handle(message)
            while self.link.table.pending is not None:
                request = self.link.table.pending
                view = self.sent[-1]["view"]            # the model that asks: the refusals below move nothing
                if request.kind in (PLAY, PROMPT) and request.seat == "P1" and request.kind not in seen:
                    seen.add(request.kind)
                    before = fingerprint(self.link.table)
                    for answer in ({"type": "action", "id": "not-offered"}, {"type": "choice", "ids": ["not-offered"]},
                                   {"type": "choice", "ids": ["a", "a"]},
                                   {"type": "choice", "ids": ["x" * 5000]}, {"type": "choice", "ids": "abc"}):
                        self.link.handle({"v": 1, "kind": "answer", "request": request.id, "answer": answer})
                        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["request"]), ("refused", request.id))
                    self.assertEqual(fingerprint(self.link.table), before)
                self.link.handle({"v": 1, "kind": "answer", "request": view["request"]["id"], "answer": answer_for(view["request"])})
            self.assertEqual(fingerprint(self.link.table), fingerprint(played(setup_of(message))), seed)
            if seen == {PLAY, PROMPT}:
                break
        self.assertEqual(seen, {PLAY, PROMPT})

    def test_a_whole_game_under_the_computer_is_the_game_the_table_plays(self):
        self.open()
        messages = self.play_out()
        reference = played(setup_of(OPEN))
        kinds = Counter(message["view"]["request"]["kind"] for message in self.sent if message["view"]["request"] is not None)
        self.assertEqual((len(messages), kinds), (211, {"present": 183, "play": 12, "spectate": 10, "prompt": 6}))   # the 军争 deck: probed again (2026-12-23)
        self.assertEqual(fingerprint(self.link.table), fingerprint(reference))
        last = messages[-1]["view"]
        self.assertEqual((last["result"], last["request"]), (THE_END, None))
        # each model carries what is new since the one before
        for before, after in zip(self.sent, messages):
            self.assertTrue(all(line["seq"] > before["view"]["seq"] for line in after["view"]["log"]))

    def test_the_record_of_a_game_that_ended_is_kept_and_counted(self):
        self.open()
        self.play_out()
        kept = records.read(self.data)
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0]["where"], kept[0]["outcome"]), ("standalone", {key: THE_END[key] for key in ("outcome", "result", "end_reason", "turns")}))
        self.assertEqual(sorted(kept[0]), ["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version", "where", "written"])
        self.assertEqual(fingerprint(Table.replay(kept[0])), fingerprint(self.link.table))
        self.link.handle({"v": 1, "kind": "answer", "request": 999, "answer": {"type": "presented"}})
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["request"], self.sent[-1]["reason"]), ("refused", 999, "no_request"))
        self.link.handle({"v": 1, "kind": "leave"})
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["stats"], self.link.table),
                         ("form", {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0}, None))

    def test_a_game_that_is_left_or_replaced_is_not_kept(self):
        self.open()
        self.link.handle({"v": 1, "kind": "answer", "request": self.sent[-1]["view"]["request"]["id"], "answer": {"type": "presented"}})
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["view"]["request"]["kind"], self.sent[-1]["view"]["request"]["id"]), ("table", PRESENT, 2))
        self.link.handle(dict(OPEN, seed=7, mode="duel", identity=None))
        self.assertEqual((self.sent[-1]["kind"], self.sent[-1]["view"]["mode"], self.sent[-1]["view"]["request"]["id"], len(self.sent[-1]["view"]["log"])),
                         ("table", "duel", 1, 3))   # the 军争 deck
        self.link.handle({"v": 1, "kind": "leave"})
        self.assertEqual((self.sent[-1]["kind"], records.read(self.data), self.link.table), ("form", [], None))
        self.sent.clear()
        self.link.close()
        self.assertEqual(self.sent, [])

    def test_where_the_games_are_kept_is_given_by_the_host(self):
        link = SharkLink(self.sent.append, data_dir=self.data, where="lobby")
        link.handle(OPEN)
        while link.table.pending is not None:
            view = self.sent[-1]["view"]
            link.handle({"v": 1, "kind": "answer", "request": view["request"]["id"], "answer": answer_for(view["request"])})
        self.assertEqual((records.read(self.data)[0]["where"], link.data_dir), ("lobby", self.data))

    def test_what_breaks_in_the_game_is_said_and_the_server_goes_on(self):
        self.open()
        number = self.sent[-1]["view"]["request"]["id"]
        with patch.object(Table, "step", side_effect=RuntimeError("a rule broke")), self.assertLogs("pokeshark.server", level="ERROR"):
            self.link.handle({"v": 1, "kind": "answer", "request": number, "answer": {"type": "presented"}})
        self.assertEqual([(message["kind"], message.get("text")) for message in self.sent[1:]],
                         [("status", WENT_WRONG), ("form", None)])
        self.assertIsNone(self.link.table)
        self.sent.clear()
        self.open()
        self.assertEqual(self.sent[0]["kind"], "table")

    def test_a_page_that_is_gone_is_gone(self):
        def gone(_message):
            raise OSError("the socket is shut")
        link = SharkLink(gone, data_dir=self.data)
        with self.assertRaises(Gone):
            link.hello()
        self.assertIsNone(link.table)


class LiveComputerTests(LinkCase):
    """A game under the computer of ``engine/ai.py`` as the tree has it now.  The fixed games of ``LinkTests`` are the
    computer of the starting point's (``tests/frozen_ai.py``) and pin their course; these pin that the link follows the
    computer of today to the end of a game -- at each difficulty, in both modes -- and that the record it keeps tells the
    same game again."""

    GAMES = (("duel", "simple"), ("duel", "medium"), ("duel", "hard"),
             ("five_player_identity", "simple"), ("five_player_identity", "medium"), ("five_player_identity", "hard"))

    def test_the_fixed_games_of_this_module_are_the_computer_of_the_starting_point_s(self):
        """What the other tests stand on: at every table made here the computer is that of commit 22c8a59, and
        ``live_games()`` puts another in its place only while it runs."""
        self.assertIs(table_module.make_ai_policies, frozen_ai.make_ai_policies)
        self.open()
        self.assertEqual({type(policy) for policy in self.link.table._engine.ai_by_player.values()}, {frozen_ai.StrategicAI})
        with frozen_ai.live_games()[0]:
            self.assertIsNot(table_module.make_ai_policies, frozen_ai.make_ai_policies)
        self.assertIs(table_module.make_ai_policies, frozen_ai.make_ai_policies)

    def test_a_whole_game_is_played_out_at_each_difficulty_in_both_modes_and_the_record_tells_it_again(self):
        games, untaken = frozen_ai.live_games()
        with games:
            for mode, difficulty in self.GAMES:
                with self.subTest(mode=mode, difficulty=difficulty):
                    self.setUp()                      # a link and a directory of its own for every game
                    opened = dict(OPEN, mode=mode, difficulty=difficulty, identity=None if mode == "duel" else "rebel")
                    self.link.handle(opened)
                    self.play_out()
                    table = self.link.table
                    self.assertEqual((table.result.end_reason, table.result.turns > 0, table._engine.ai_issues, self.refused()),
                                     ("normal", True, [], []))
                    self.assertEqual(fingerprint(table), fingerprint(played(setup_of(opened))))
                    kept = records.read(self.data)
                    self.assertEqual((len(kept), kept[0]["where"], kept[0]["outcome"]), (1, "standalone", table.result.data()))
                    self.assertEqual(fingerprint(Table.replay(kept[0])), fingerprint(table))
        self.assertEqual(untaken, [])


if __name__ == "__main__":
    unittest.main()

"""The table of one game: numbered requests, answers checked as a whole, a view per seat, the record."""
from __future__ import annotations

import json
import unittest
from collections import Counter

from pokeshark.data.heroes import HEROES
from pokeshark.engine.state import snapshot_game_state
from pokeshark.data.cards import CARD_BY_ID
from pokeshark.engine.state import Visibility
from pokeshark.table import PLAY, PRESENT, PROMPT, SPECTATE, Refused, Request, Table, TableSetup, _check, fingerprint
from tests.scripted_player import ScriptedPlayer, drive

MODES = ("duel", "two_heroes", "five_player_identity")
SEED = 20261207
OUTCOMES = {"win", "loss", "draw", "unfinished"}


def fresh(mode: str = "duel", seed: int | None = None, *, presentation: bool = False, pace=None, **setup) -> Table:
    # the 军争 deck: two_heroes at SEED ends inside the first turns, before the person's play phase
    # (2026-12-23), so that mode asks for its own seed (probed: it reaches the play phase there)
    seed = {**dict.fromkeys(MODES, SEED), "two_heroes": 20261218}.get(mode) if seed is None else seed
    return Table(TableSetup(mode=mode, seed=seed, **setup), presentation=presentation, pace=pace)


def state_of(table: Table) -> tuple:
    """Everything a refused answer has to leave alone: the state with its random numbers, the engine's prompt and
    pause, the request, the events told so far, and the record."""
    engine = table._engine
    return (snapshot_game_state(engine.state), len(engine.logs), engine.pending_request, engine.display_waiting,
            engine.spectator_waiting, table.pending, table._seq, table._ids, len(table._steps), table.events())


def run_out(table: Table, player: ScriptedPlayer):
    """Play the whole game with ``player``: returns the requests met by kind and the last transition."""
    seen = Counter()
    transition = table.start()
    while transition.request is not None:
        request = transition.request
        seen[request.kind] += 1
        transition = table.step(request.id, player.decide(request, table.view(request.seat or "P1")))
    return seen, transition


def stop_at(wanted, mode: str = "duel", seeds=range(SEED, SEED + 200), **options):
    """A new table of ``mode`` stopped at its first request that ``wanted`` names (a kind) or accepts (a function);
    the active scripted player played up to there.  Returns the table and the request."""
    for seed in seeds:
        table = fresh(mode, seed, **options)
        table.start()
        request = drive(table, ScriptedPlayer(seed),
                        until=lambda item: item.kind == wanted if isinstance(wanted, str) else wanted(item))
        if request is not None:
            return table, request
    raise AssertionError(f"no {wanted} request in {len(seeds)} games of {mode}")


class TableTests(unittest.TestCase):
    def assert_refused(self, table: Table, request_id, answer, reason: str, **keywords) -> Refused:
        with self.assertRaises(Refused) as raised:
            table.step(request_id, answer, **keywords)
        self.assertEqual(raised.exception.reason, reason, msg=repr(answer))
        return raised.exception

    # -- from request to request ------------------------------------------------------------------------------

    def test_a_game_goes_from_request_to_request_until_it_is_over(self) -> None:
        for mode in MODES:
            for style in ("passive", "active"):
                with self.subTest(mode=mode, style=style):
                    table = fresh(mode)
                    player = ScriptedPlayer(style=style)
                    transition = table.start()
                    last_id, last_seq, seen = 0, 0, set()
                    while transition.request is not None:
                        request = transition.request
                        seen.add(request.kind)
                        self.assertIs(table.pending, request)
                        self.assertEqual(request.id, last_id + 1, "request numbers only grow, one per stop")
                        last_id = request.id
                        self.assertIn(request.seat, (None, "P1"))
                        # what the step told everyone is what everyone may read after the last stop
                        self.assertEqual(transition.events, table.events(after=last_seq))
                        if transition.events:
                            last_seq = transition.events[-1]["seq"]
                        self.assertFalse(any(event.get("private") for event in transition.events))
                        self.assertEqual(table.view(request.seat or "P1")["request"], request.data())
                        transition = table.step(request.id, player.decide(request, table.view(request.seat or "P1")))
                    self.assertIsNone(table.pending)
                    self.assertIs(table.result, transition.result)
                    self.assertEqual(transition.events, table.events(after=last_seq))
                    self.assertIn(table.result.outcome, OUTCOMES)
                    self.assertEqual(table.result.data(), table.record["outcome"])
                    self.assertIn(PLAY, seen)

    def test_starting_again_tells_the_same_stop(self) -> None:
        table = fresh()
        first = table.start()
        again = table.start()
        self.assertEqual((again.request, again.result, again.events), (first.request, first.result, ()))
        self.assertEqual(table.view("P1")["request"], first.request.data())

    def test_the_setup_is_checked_and_what_was_drawn_is_kept(self) -> None:
        for setup in (TableSetup(mode="blitz"), TableSetup(difficulty="normal"), TableSetup(hero="pikachu"),
                      TableSetup(mode="duel", identity="lord")):
            with self.subTest(setup=setup), self.assertRaises(ValueError):
                Table(setup)
        first, second = Table(TableSetup(mode="five_player_identity")), Table(TableSetup(mode="five_player_identity"))
        heroes = {hero.hero_id for hero in HEROES}
        for table in (first, second):
            self.assertIn(table.setup.hero, heroes)
            self.assertIsInstance(table.setup.seed, int)
            self.assertIsNone(table.setup.identity)
            self.assertEqual(table.record["setup"], {
                "mode": "five_player_identity", "difficulty": "medium", "hero": table.setup.hero, "identity": None,
                "pool": "standard"})
            self.assertEqual(Table.replay(table.record).setup, table.setup)
        self.assertNotEqual(first.setup.seed, second.setup.seed, "a seed left empty is drawn anew")
        table = Table(TableSetup(mode="five_player_identity", hero="guanyu", identity="lord", seed=1))
        self.assertEqual(table.setup, TableSetup("five_player_identity", "medium", "guanyu", "lord", 1))

    # -- refusals ---------------------------------------------------------------------------------------------

    def test_a_refused_answer_leaves_the_game_as_it_was(self) -> None:
        prompt_table, prompt = stop_at(PROMPT)
        play_table, play = stop_at(PLAY)
        shown_table, shown = stop_at(PRESENT, presentation=True, pace=lambda cue: 300)
        watch_table, watch = stop_at(SPECTATE, mode="five_player_identity")
        option = prompt.options[0]["id"]
        cases = [
            (prompt_table, prompt, [
                (None, "bad_answer"), ("pass", "bad_answer"), ({}, "not_allowed"),
                ({"type": "presented"}, "not_allowed"), ({"type": "end"}, "not_allowed"),
                ({"type": "choice"}, "bad_answer"), ({"type": "choice", "ids": "x"}, "bad_answer"),
                ({"type": "choice", "ids": [7]}, "bad_answer"),
                ({"type": "choice", "ids": ["no-such-option"]}, "not_offered"),
                ({"type": "choice", "ids": [option, option]}, "bad_count"),
                ({"type": "choice", "ids": [option], "why": "x"}, "bad_answer"),
            ]),
            (play_table, play, [
                ({"type": "choice", "ids": []}, "not_allowed"), ({"type": "action"}, "bad_answer"),
                ({"type": "action", "id": 3}, "not_offered"),
                ({"type": "action", "id": "no-such-action"}, "not_offered"),
                ({"type": "presented"}, "not_allowed"), ({"type": "end", "now": True}, "bad_answer"),
            ]),
            (shown_table, shown, [
                ({"type": "next"}, "not_allowed"), ({"type": "presented", "ms": 1}, "bad_answer"),
                ({"type": "choice", "ids": []}, "not_allowed"), ([], "bad_answer"),
            ]),
            (watch_table, watch, [
                ({"type": "presented"}, "not_allowed"), ({"type": "end"}, "not_allowed"),
                ({"type": "action", "id": "x"}, "not_allowed"), ({"type": "choice", "ids": []}, "not_allowed"),
            ]),
        ]
        for table, request, answers in cases:
            if request.kind == PROMPT and request.min_choices >= 1:
                answers = answers + [({"type": "choice", "ids": []}, "bad_count")]
            if request.kind == PROMPT and len(request.options) > request.max_choices:
                too_many = [item["id"] for item in request.options[:request.max_choices + 1]]
                answers = answers + [({"type": "choice", "ids": too_many}, "bad_count")]
            with self.subTest(kind=request.kind, prompt=request.prompt):
                before = state_of(table)
                for answer, reason in answers:
                    self.assert_refused(table, request.id, answer, reason)
                for wrong_id in (request.id - 1, request.id + 1, str(request.id), True, None, float(request.id)):
                    self.assert_refused(table, wrong_id, {"type": "resign"}, "stale_request")
                self.assert_refused(table, request.id, {"type": "resign"}, "unknown_seat", seat="nobody")
                if request.seat is not None:
                    self.assert_refused(table, request.id, {"type": "resign"}, "other_seat", seat="AI1")
                self.assertEqual(state_of(table), before, "a refused answer moved something")
                # and the right answer still goes through from where the table stood
                table.step(request.id, ScriptedPlayer().decide(request), seat=request.seat)
                self.assertNotEqual(state_of(table), before)

    def test_an_answer_to_another_request_moves_nothing(self) -> None:
        table = fresh()
        player = ScriptedPlayer()
        table.start()
        first = table.pending
        table.step(first.id, player.decide(first))
        second = table.pending
        self.assertGreater(second.id, first.id)
        before = state_of(table)
        for late in (first.id, first.id - 1, second.id + 1, str(second.id), True, None, float(second.id)):
            with self.subTest(request_id=late), self.assertRaises(Refused) as raised:
                table.step(late, player.decide(second))
            self.assertEqual(raised.exception.reason, "stale_request")
        self.assertEqual(state_of(table), before)

    def test_nothing_can_be_answered_before_the_start_or_after_the_end(self) -> None:
        table = fresh()
        self.assert_refused(table, 1, {"type": "resign"}, "no_request")
        self.assert_refused(table, "1", {"type": "resign"}, "no_request")
        run_out(table, ScriptedPlayer(style="passive"))
        self.assert_refused(table, table._ids, {"type": "resign"}, "no_request")

    def test_an_action_answer_may_name_the_seats_it_locks(self) -> None:
        # 2026-12-17, the user's word: the seats of 方天画戟 (and the like) come named with the click -- the
        # answer carries the whole ordered list.  What the table adds is the shape of that list; whether the
        # seats may be named is the engine's (tests.test_stage2_rules).  What the engine does with them is its
        # submit_action, driven there with the intent the answer builds.
        table, request = stop_at(lambda item: item.kind == PLAY and item.seat == "P1")
        action_id = request.actions[0]["id"]
        stored = _check({"type": "action", "id": action_id, "targets": ["AI1", "AI2"]}, request)
        self.assertEqual(stored, {"type": "action", "id": action_id, "targets": ["AI1", "AI2"]})
        self.assertEqual(_check({"type": "action", "id": action_id}, request),
                         {"type": "action", "id": action_id})          # the shape of before, as it always was
        for answer in ({"type": "action", "id": action_id, "targets": []},
                       {"type": "action", "id": action_id, "targets": "AI1"},
                       {"type": "action", "id": action_id, "targets": ["AI1", "AI1"]},
                       {"type": "action", "id": action_id, "targets": [7]},
                       {"type": "action", "id": action_id, "targets": ["AI1"], "why": "x"},
                       {"type": "action", "targets": ["AI1"]}):
            with self.assertRaises(Refused) as raised:
                _check(answer, request)
            self.assertEqual(raised.exception.reason, "bad_answer", msg=repr(answer))

    def test_the_engines_own_check_refuses_an_answer_the_same_way(self) -> None:
        # the Axe asks for a pass or for two different cards: one card is neither, and only the rules know that
        wanted = lambda item: item.kind == PROMPT and item.prompt == "axe_payment"   # noqa: E731
        table = request = None
        for mode in MODES:
            try:
                table, request = stop_at(wanted, mode, seeds=range(SEED, SEED + 150))
                break
            except AssertionError:
                continue
        self.assertIsNotNone(table, "no Axe payment prompt in the games searched")
        discards = [item["id"] for item in request.options if item["category"] == "discard"]
        self.assertEqual((request.min_choices, request.max_choices), (1, 2))
        self.assertGreaterEqual(len(discards), 2)
        before = state_of(table)
        self.assert_refused(table, request.id, {"type": "choice", "ids": discards[:1]}, "bad_answer")
        self.assert_refused(table, request.id, {"type": "choice", "ids": [discards[0], discards[0]]}, "bad_count")
        self.assertEqual(state_of(table), before)
        table.step(request.id, {"type": "choice", "ids": discards[:2]})

    def test_the_way_to_choose_nothing_is_a_whole_answer_however_many_are_asked_for(self) -> None:
        """An optional prompt for exactly two (突袭 of 劈斩司令 and 冰魄 of 雪妖女; 2026-12-20, the second batch of the cost
        being the question): its least is two and the pass stands beside the cards.  The pass ALONE is taken -- a page sends
        it by 取消 with nothing down -- and one card, the pass beside a card, none and three are refused; nothing of the game
        is read here.  The engine's own check says the same (tests/test_skills_core.py)."""
        request = Request(1, PROMPT, "P1", "bingpo:pay", "冰魄", "弃置两张手牌。", options=(
            {"id": "pass", "label": "不发动", "category": "pass"}, {"id": "discard:a", "label": "桃", "category": "discard", "card": None},
            {"id": "discard:b", "label": "闪", "category": "discard", "card": None}, {"id": "discard:c", "label": "杀", "category": "discard", "card": None}),
            min_choices=2, max_choices=2)
        self.assertEqual(_check({"type": "choice", "ids": ["pass"]}, request), {"type": "choice", "ids": ["pass"]})
        self.assertEqual(_check({"type": "choice", "ids": ["discard:a", "discard:c"]}, request), {"type": "choice", "ids": ["discard:a", "discard:c"]})
        for ids, detail in ((["discard:a"], "1 chosen; between 2 and 2"), ([], "0 chosen; between 2 and 2"),
                            (["discard:a", "discard:b", "discard:c"], "3 chosen; between 2 and 2"),
                            (["pass", "discard:a"], "the way to choose nothing is chosen alone")):
            with self.subTest(ids=ids), self.assertRaises(Refused) as raised:
                _check({"type": "choice", "ids": ids}, request)
            self.assertEqual((raised.exception.reason, raised.exception.detail), ("bad_count", detail))

    def test_the_seat_asked_is_the_one_that_answers(self) -> None:
        table, request = stop_at(PROMPT)
        self.assertEqual(request.seat, "P1")
        before = state_of(table)
        self.assert_refused(table, request.id, {"type": "choice", "ids": [request.options[0]["id"]]},
                            "other_seat", seat="AI1")
        self.assertEqual(state_of(table), before)
        table.step(request.id, {"type": "choice", "ids": [request.options[0]["id"]]}, seat="P1")
        # a present request is everyone's to acknowledge
        shown, cue = stop_at(PRESENT, presentation=True, pace=lambda kind: 300)
        shown.step(cue.id, {"type": "presented"}, seat="AI1")

    # -- pauses -----------------------------------------------------------------------------------------------

    def test_pauses_change_how_long_a_game_takes_to_watch_and_nothing_else(self) -> None:
        def pace(cue):
            return {"play": 900, "damage": 400}.get(cue, 250)

        for mode in MODES:
            with self.subTest(mode=mode):
                quiet, shown = fresh(mode), fresh(mode, presentation=True, pace=pace)
                kinds_off, _ = run_out(quiet, ScriptedPlayer())
                held, kinds_on, player = [], Counter(), ScriptedPlayer()
                transition = shown.start()
                while transition.request is not None:
                    request = transition.request
                    kinds_on[request.kind] += 1
                    if request.kind == PRESENT:
                        held.append((request.ms, request.present["event"] if request.present else None))
                    transition = shown.step(request.id, player.decide(request, shown.view(request.seat or "P1")))
                self.assertEqual(fingerprint(shown), fingerprint(quiet), "pauses changed the game")
                self.assertEqual(shown.record, quiet.record, "the record tells what was decided, not what was waited for")
                self.assertNotIn(PRESENT, kinds_off)
                self.assertTrue(held, "a game shown has pauses")
                for ms, event in held:
                    self.assertEqual(ms, {"play": 900, "damage": 400}.get(event, 250))

    def test_an_equipment_used_is_one_stop_not_two(self) -> None:
        """Using an equipment card used to be shown twice over: a stop for the using (``play``) and one for the card
        going into its slot (``equip``) -- 1,650 ms at speed 1 for one action (2026-12-13, the user's seventh list).
        The cue of the slot says the whole of it, so the stop of the using is not emitted for an equipment: nowhere
        is a ``play`` stop directly followed by an ``equip`` stop, and the games still show equips."""
        for mode in MODES:
            shown = fresh(mode, presentation=True)
            held, transition, player = [], shown.start(), ScriptedPlayer()
            while transition.request is not None:
                request = transition.request
                if request.kind == PRESENT:
                    held.append(request.present["event"] if request.present else None)
                transition = shown.step(request.id, player.decide(request, shown.view(request.seat or "P1")))
            with self.subTest(mode=mode):
                pairs = list(zip(held, held[1:]))
                self.assertNotIn(("play", "equip"), pairs, held)
        shown = fresh("duel", presentation=True)
        held, transition, player = [], shown.start(), ScriptedPlayer()
        while transition.request is not None:
            request = transition.request
            if request.kind == PRESENT:
                held.append(request.present["event"] if request.present else None)
            transition = shown.step(request.id, player.decide(request, shown.view(request.seat or "P1")))
        self.assertIn("equip", held, "the duel shows an equip going into a slot")

    # -- the record -------------------------------------------------------------------------------------------

    def test_the_scripted_player_answers_a_段_and_plays_whole_games_of_a_hero_that_opens_by_one(self) -> None:
        """A 段 (``engine/segments.py``, 2026-12-21): what a person chooses between two effects of a skill is ONE question,
        put to the seat the script plays here.  The script answers it place by place from what the request says of it:
        取消 now and then, else each place as many of what it offers after the places before as it takes, a place that
        offers nothing on that way skipped.  Until 2026-12-22 it chose at random among all the options of the 段 and the
        table refused nine games of 齿轮怪 in sixteen (「0 chosen for feipan:how; between 1 and 1」); no test and no
        command of the tree played the person's seat by it with a hero of the wild kingdom, so nothing saw it.  The games
        are fixed, and the script's own: how many 段 each hero's eight duels put to it is what a probe printed
        (代拉基翁 and 火焰鸡 open by a 段 since the first step, the other three since the second; 2026-12-22 the third
        step of the 段 asks the person's seat those of the timing skills and of the two cards' settlement too, and the
        counts are what the probe printed again; the fourth step makes one-seat 段 of the asked single-seat skills
        too, and 洛托姆's count is what the probe printed once more; 2026-12-23 the person's seat is asked of the 八卦阵
        alone before any 闪, the games of 代拉基翁, 火焰鸡 and 齿轮怪 go another way, and the counts are what the suite printed; the same day the 半心 opened, and the games of 勾魂眼 (its opponent
        carries one) and 洛托姆 (it does itself) go another way for it, the counts again what the suite printed; the 军争 deck joined with its rules
        corrected, and the pull requests of the evenings after it, and #63 and #64 merged in: the games go another way for those too, the
        counts again what the suite printed; 2026-12-24 the thirteen legends of the pack L00 joined the pool the opponents are drawn
        from, and the counts are what the suite printed once more; the same day the branch took master again (#67, #69 --
        the tricks and the computer that knows the deck's cards), and 代拉基翁's eight duels put one 段 more; 2026-12-25 the
        fire attack asks its user for a card of the suit the target showed, the script passes where it can, and the games of
        代拉基翁 and 洛托姆 go another way, the counts again what the suite printed; 2026-12-29 the computer plays by the
        camps (#82: in a duel -- 火攻 weighed by whom it lands on and by the suits in hand, the windows of 无懈可击 over
        兵粮寸断 and 火攻, the wild skills' rules asked before their hints), and of 洛托姆's eight duels the one from the
        seed 20261300 is lost by the script in 23 turns where it took 53 -- 18 段 put to it, 10 now --; the count is what
        the suite printed)."""
        for hero, met in (("terrakion", 21), ("blaziken", 33), ("klinklang", 14), ("sableye", 23), ("rotom", 24)):

            seen = 0
            for seed in range(20261300, 20261308):
                table = Table(TableSetup(mode="duel", difficulty="medium", hero=hero, hero_pool="all", seed=seed))
                player = ScriptedPlayer(style="active")
                transition = table.start()
                with self.subTest(hero=hero, seed=seed):
                    for _ in range(20000):
                        request = transition.request
                        if request is None:
                            break                                             # the game is over
                        seen += int(request.kind == PROMPT and (request.context or {}).get("segment") is not None)
                        transition = table.step(request.id, player.decide(request, table.view(request.seat or "P1")))
                    else:
                        self.fail("the game does not end")
            with self.subTest(hero=hero):
                self.assertEqual(seen, met)

    def test_the_record_plays_the_same_game_again(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                table = Table(TableSetup(mode=mode))        # seed, hero and identity all drawn
                run_out(table, ScriptedPlayer(style="active"))
                record = json.loads(json.dumps(table.record, ensure_ascii=False))
                self.assertEqual(set(record), {"version", "rules", "engine", "data", "seed", "setup", "steps", "outcome"})
                self.assertEqual(set(record["setup"]), {"mode", "difficulty", "hero", "identity", "pool"})
                self.assertEqual(record["seed"], table.setup.seed)
                again = Table.replay(record)
                self.assertEqual(fingerprint(again), fingerprint(table))
                self.assertEqual(again.record, table.record)
                self.assertEqual([step["kind"] for step in record["steps"]], [request.kind for request in again._asked])

    def test_a_record_of_part_of_a_game_brings_the_table_back_to_that_stop(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                table = fresh(mode)
                player = ScriptedPlayer()
                transition = table.start()
                checked = 0
                while transition.request is not None:
                    back = Table.replay(table.record)      # no outcome yet: the steps there are, and the stop they reach
                    self.assertIsNone(back.result)
                    self.assertEqual(back.view("P1"), table.view("P1"))
                    self.assertEqual(fingerprint(back), fingerprint(table))
                    checked += 1
                    transition = table.step(table.pending.id, player.decide(table.pending))
                self.assertGreater(checked, 3)

    def test_replay_refuses_what_does_not_fit(self) -> None:
        table = fresh("five_player_identity")
        run_out(table, ScriptedPlayer())
        record = table.record
        for key, value in (("version", 2), ("rules", "gen7"), ("data", 99)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                Table.replay({**record, key: value})
        steps = record["steps"]
        index = next(number for number, step in enumerate(steps) if step["kind"] == PROMPT)
        other = next(step for step in steps if step["kind"] == PLAY)
        with self.assertRaises(ValueError):                 # an answer to another kind of request
            Table.replay({**record, "steps": steps[:index] + [{"kind": PLAY, "answer": other["answer"]}] + steps[index + 1:]})
        with self.assertRaises(ValueError):                 # an answer nothing offered
            Table.replay({**record, "steps": steps[:index] + [{"kind": PROMPT, "answer": {"type": "choice", "ids": ["nope"]}}] + steps[index + 1:]})
        with self.assertRaises(ValueError):                 # an outcome the answers do not play to
            Table.replay({**record, "outcome": {**record["outcome"], "turns": record["outcome"]["turns"] + 1}})
        with self.assertRaises(ValueError):                 # a step after the end
            Table.replay({**record, "steps": steps + [steps[-1]]})
        with self.assertRaises(ValueError):                 # answers that stop short of the outcome told
            Table.replay({**record, "steps": steps[:-1]})

    # -- what a seat sees --------------------------------------------------------------------------------------

    def test_the_view_is_data_and_shows_a_seat_only_what_it_may_see(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                table = fresh(mode)
                self.assertIsNone(table.view("P1")["request"], "before the start nothing is asked")
                table.start()
                engine = table._engine
                lord = next((player.player_id for player in engine.state.players if player.identity == "lord"), None)
                for seat in table.seats:
                    view = table.view(seat)
                    json.dumps(view)
                    self.assertEqual(view["me"], seat)
                    self.assertEqual(set(view), {"me", "mode", "turn", "phase", "current", "seats", "deck", "discard",
                                                 "request", "result", "seq",
                                                 # what the environments that stand are said with (the pack 万象天境,
                                                 # 2026-12-23; a game without it carries both empty)
                                                 "environment", "card_packs"})
                    self.assertEqual([item["id"] for item in view["seats"]], list(table.seats))
                    seats = {item["id"]: item for item in view["seats"]}
                    for other, item in seats.items():
                        self.assertEqual(item["cards"] is not None, other == seat, f"{seat} sees {other}'s cards")
                        hand = engine.state.zones[engine._player(other).hand_zone_id].card_ids
                        self.assertEqual(item["hand"], len(hand))
                        shown = other == seat or mode == "two_heroes" or (mode == "five_player_identity" and other == lord)
                        self.assertEqual(item["identity"] is not None, shown, f"{seat} sees {other}'s identity")
                    self.assertEqual(len(seats[seat]["cards"]), seats[seat]["hand"])
                    request = table.pending
                    self.assertEqual(view["request"], request.data() if request.seat in (None, seat) else None)
                with self.assertRaises(ValueError):
                    table.view("nobody")

    def test_events_are_cut_per_seat_and_numbered(self) -> None:
        table = fresh("five_player_identity")
        run_out(table, ScriptedPlayer())
        everyone = table.events()
        self.assertEqual([event["seq"] for event in everyone], sorted(event["seq"] for event in everyone))
        public = {event["seq"] for event in everyone}
        for seat in table.seats:
            mine = table.events(seat)
            told = {item["seq"] for item in mine}
            self.assertTrue(public <= told, "what is everyone's is each seat's")
            self.assertTrue(all("to" not in item for item in mine))
            for event in table._events:                     # the table's own bookkeeping says who each line is for
                self.assertEqual(event["seq"] in told, not event.get("to") or seat in event["to"])
            cut = mine[len(mine) // 2]["seq"]
            self.assertEqual(table.events(seat, after=cut), tuple(item for item in mine if item["seq"] > cut))
        with self.assertRaises(ValueError):
            table.events("nobody")

    # -- resigning and leaving ---------------------------------------------------------------------------------

    def test_resigning_ends_the_game_and_is_recorded(self) -> None:
        stops = [stop_at(PLAY, mode) for mode in MODES] + [stop_at(PROMPT)]
        for table, request in stops:
            with self.subTest(mode=table.setup.mode, kind=request.kind):
                transition = table.step(request.id, {"type": "resign"})
                self.assertIsNone(table.pending)
                self.assertIs(transition.result, table.result)
                self.assertEqual((table.result.outcome, table.result.end_reason), ("loss", "resigned"))
                self.assertEqual(table.record["steps"][-1], {"kind": request.kind, "answer": {"type": "resign"}})
                self.assertEqual(fingerprint(Table.replay(table.record)), fingerprint(table))

    def test_resigning_during_a_pause_answers_the_next_request_and_plays_again(self) -> None:
        """A pause is not a place the rules know.  The pauses up to the next request pass (they touch no rule
        state) and the resign is recorded against that request, so the record plays the same game again."""
        for mode in MODES:
            with self.subTest(mode=mode):
                resumed = 0
                for seed in range(SEED, SEED + 12):
                    table, request = stop_at(PRESENT, mode, seeds=range(seed, seed + 1), presentation=True,
                                             pace=lambda cue: 300)
                    transition = table.step(request.id, {"type": "resign"})
                    self.assertIsNone(table.pending)
                    self.assertIs(transition.result, table.result)
                    self.assertNotIn({"kind": PRESENT, "answer": {"type": "resign"}}, table.record["steps"])
                    again = Table.replay(table.record)
                    self.assertEqual(fingerprint(again), fingerprint(table), f"seed {seed}")
                    self.assertEqual(again.record, table.record)
                    if table.result.end_reason == "resigned":
                        # the pause gave way to a request, and the resign is that request's answer
                        self.assertEqual(table.record["steps"][-1]["answer"], {"type": "resign"})
                        self.assertNotEqual(table.record["steps"][-1]["kind"], PRESENT)
                        resumed += 1
                    else:
                        # or the game had ended by itself once the rest was played through: nothing was left to resign
                        self.assertNotIn({"type": "resign"}, [step["answer"] for step in table.record["steps"]])
                self.assertGreater(resumed, 0, "no game where the resign came to a request")

    def test_a_dead_player_may_watch_on_leave_or_skip_to_the_end(self) -> None:
        table, request = stop_at(SPECTATE, mode="five_player_identity")
        self.assertFalse(table._engine._player("P1").alive)
        table.step(request.id, {"type": "next"})
        self.assertTrue(table.pending is None or table.pending.kind == SPECTATE, "one more turn, then the question again")
        for answer, expected in (({"type": "skip"}, None), ({"type": "leave"}, ("unfinished", "exit_to_menu"))):
            with self.subTest(answer=answer):
                table, request = stop_at(SPECTATE, mode="five_player_identity")
                table.step(request.id, answer)
                self.assertIsNone(table.pending)
                self.assertIsNotNone(table.result)
                if expected is not None:
                    self.assertEqual((table.result.outcome, table.result.end_reason), expected)
                self.assertEqual(fingerprint(Table.replay(table.record)), fingerprint(table))


if __name__ == "__main__":
    unittest.main()

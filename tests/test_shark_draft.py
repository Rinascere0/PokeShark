"""The pick of heroes (选将, 2026-12-25, ``engine/draft.py``): what each mode deals and asks, that a game of the
pick plays to its end and plays again from its record, that a game without the pick is the game it always was, and
what a page draws while the pick waits.  The arena's draft (擂台，2026-12-30, ``ArenaDraft``) is here beside the
older one: the ten cards five face up and five dark, the turns that take them, the hidden order the chosen heroes
mount in, and the battle where a fallen hero's bench mounts.

The candidates come from the seed alone: every test here says what a probe printed, and the fixed seeds pin the
order -- what the counts and the order are is what the rules say (``engine/draft.py``'s own words), not what one
seed happens to deal.
"""

from __future__ import annotations

import json
import unittest

from pokeshark import presenter
from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.data.modes import Difficulty, Identity
from pokeshark.data.packs import PACK_BY_ID
from pokeshark.engine.draft import (LANDLORD_COUNT, LORD_LEGENDARY_COUNT, PEASANT_COUNT, POOL_COUNT,
                                    TEAM_POOL_SIZE, ArenaDraft, Draft, LEGENDARIES)
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.random_stream import FixedSeedRandom
from pokeshark.server import SharkLink
from pokeshark.table import PICK, Refused, Table, TableSetup


class DraftTests(unittest.TestCase):
    """The draft itself: the candidates of each mode, the order of the picks, and what is said."""

    def deal(self, mode_id, seed, pool="wild+B00+L00", player_identity=None) -> Draft:
        return Draft(mode_id, seed, pool, player_identity=player_identity)

    def test_duel_deals_five_a_seat_and_asks_once(self):
        draft = self.deal("duel", 20261225, "standard")
        self.assertEqual(len(draft.offer), POOL_COUNT)
        self.assertIsNone(draft.lord)
        self.assertIsNone(draft.teammate)
        self.assertFalse(draft.lord_extra)
        self.assertEqual(draft.taken, ())                      # nothing is picked before the person is asked
        self.assertEqual(draft.lines, [])                      # a duel has no opening line, and no pick is said yet
        hero = draft.offer[0]
        draft.pick(hero)
        self.assertTrue(draft.complete)
        self.assertEqual(len(draft.hero_ids), 2)
        self.assertEqual(len(set(draft.hero_ids)), 2)          # the heroes on the table are one each
        self.assertEqual(draft.hero_ids[0], hero)
        # the lines: the person's own, then the other seat's
        self.assertEqual([line.split("选")[0] for line in draft.lines], ["你", "2号位"])

    def test_two_heroes_deals_five_to_the_landlord_and_three_a_peasant(self):
        for seed in range(30):
            draft = self.deal("two_heroes", seed, "standard")
            mine = draft.identity_by_player["P1"]
            wanted = LANDLORD_COUNT if mine == "landlord" else PEASANT_COUNT
            self.assertEqual(len(draft.offer), wanted, seed)
            self.assertIsNotNone(draft.lord)
            self.assertEqual(draft.identity_by_player[draft.lord], "landlord")
            draft.pick(draft.offer[0])
            self.assertTrue(draft.complete)
            self.assertEqual(len(set(draft.hero_ids)), 3)

    def test_happy_pair_shares_a_pool_of_ten_with_the_teammate(self):
        for seed in range(30):
            draft = self.deal("happy_pair", seed, "standard")
            self.assertEqual(len(draft.offer), TEAM_POOL_SIZE)
            self.assertEqual(draft.teammate, "AI3")            # the sides are fixed by seat (data/modes.py)
            mine, theirs = draft._teams()
            self.assertEqual(mine, ("P1", "AI3"))
            self.assertEqual(theirs, ("AI1", "AI2"))
            draft.pick(draft.offer[0])
            self.assertTrue(draft.complete)
            self.assertEqual(len(set(draft.hero_ids)), 4)
            # the person's team chose out of one shared pool: the team-mate's candidates name the person's pick
            self.assertIn(draft.hero_ids[0], draft._candidates["AI3"])

    def test_identity_games_deal_five_and_the_lord_three_legends_more(self):
        for mode_id, count in (("five_player_identity", 5), ("eight_player_identity", 8)):
            for seed in (40, 41, 42):
                draft = self.deal(mode_id, seed, "wild+B00")
                lord = draft.lord
                self.assertEqual(draft.identity_by_player[lord], Identity.LORD.value)
                for seat in draft.seats:
                    wanted = POOL_COUNT + (LORD_LEGENDARY_COUNT if seat == lord else 0)
                    self.assertEqual(len(draft._candidates[seat]), wanted, (mode_id, seed, seat))
                if lord == "P1":
                    self.assertTrue(draft.lord_extra)
                    self.assertEqual(len(draft.offer), POOL_COUNT + LORD_LEGENDARY_COUNT)
                    self.assertEqual(len(draft.taken), 0)      # the lord is the person: nobody chose before them
                    self.assertIn("传说宝可梦", draft.message())
                else:
                    self.assertFalse(draft.lord_extra)
                    self.assertEqual(len(draft.offer), POOL_COUNT)
                    self.assertEqual(len(draft.taken), 1)      # the lord chose first, and its hero is seen
                    self.assertEqual(draft.taken[0][0], lord)
                    self.assertIn("主公已选", draft.message())
                draft.pick(draft.offer[0])
                self.assertTrue(draft.complete)
                self.assertEqual(len(set(draft.hero_ids)), count)

    def test_the_lord_of_a_standard_pool_draws_legends_of_L00_all_the_same(self):
        draft = self.deal("five_player_identity", 44, "standard", player_identity=Identity.LORD)
        self.assertTrue(draft.lord_extra)
        legends = [hero_id for hero_id in draft.offer if hero_id in set(LEGENDARIES)]
        self.assertEqual(len(legends), LORD_LEGENDARY_COUNT)       # the pool holds none of them: all three drawn there
        for hero_id in legends:
            self.assertIn(hero_id, PACK_BY_ID["L00"].heroes)

    def test_the_lord_extras_name_no_hero_twice_on_one_list(self):
        for seed in range(50, 60):
            draft = self.deal("five_player_identity", seed, "wild+L00", player_identity=Identity.LORD)
            self.assertEqual(len(set(draft.offer)), len(draft.offer), seed)

    def test_a_seat_whose_candidates_are_all_taken_draws_fresh_ones(self):
        # 斗将: the person takes one of five, and the computer's five are the person's own five -- all taken, so it
        # draws again out of what is left (the pool is 25, so the fresh draw is never empty here)
        draft = self.deal("duel", 20261225, "standard")
        draft._candidates["AI1"] = draft.offer
        draft.pick(draft.offer[0])
        self.assertTrue(draft.complete)
        self.assertNotEqual(draft.hero_ids[0], draft.hero_ids[1])

    def test_the_player_identity_is_honoured_and_the_pool_is_checked(self):
        draft = self.deal("five_player_identity", 60, "wild+B00", player_identity=Identity.REBEL)
        self.assertEqual(draft.identity_by_player["P1"], Identity.REBEL.value)
        with self.assertRaises(ValueError):
            self.deal("duel", 60, "wild+B00", player_identity=Identity.LORD)   # no lord in a duel
        with self.assertRaises(ValueError):
            Draft("duel", 60, "wild+nope")                          # a pool that is not one
        with self.assertRaises(ValueError):
            Draft("duel", 60, "wild+B00+pack:bad")

    def test_the_draft_is_the_seeds_and_the_persons_answer_alone(self):
        a, b = self.deal("five_player_identity", 77), self.deal("five_player_identity", 77)
        a.pick(a.offer[2])
        b.pick(b.offer[2])
        self.assertEqual(a.hero_ids, b.hero_ids)
        self.assertEqual(a.lines, b.lines)
        self.assertEqual(a.identity_by_player, b.identity_by_player)

    def test_the_opening_line_says_who_holds_which_role(self):
        self.assertEqual(self.deal("duel", 1)._opening(), "")
        self.assertIn("队友", self.deal("happy_pair", 2)._opening())
        self.assertIn("地主", self.deal("two_heroes", 3)._opening())
        self.assertIn("传说宝可梦", self.deal("five_player_identity", 4)._opening())
        lord = self.deal("five_player_identity", 5, player_identity=Identity.LORD)
        self.assertIn("主公是你", lord._opening())


class PickGameTests(unittest.TestCase):
    """A game of the pick through its table: the request, the refusal, the game it plays, and its record."""

    def play_pick(self, setup: TableSetup) -> Table:
        table = Table(setup, presentation=False)
        transition = table.start()
        assert transition.request is not None and transition.request.kind == PICK
        return table

    def test_the_pick_is_asked_before_the_game_and_answered_once(self):
        table = self.play_pick(TableSetup(mode="duel", difficulty="hard", seed=7, hero_pool="standard", pick=True))
        request = table.pending
        self.assertEqual(request.kind, PICK)
        self.assertEqual(request.seat, "P1")
        self.assertEqual(len(request.options), POOL_COUNT)
        self.assertEqual(table.view("P1")["draft"]["candidates"], [option["id"] for option in request.options])
        again = table.start()                                   # started again, it tells that same stop again
        self.assertEqual(again.request.id, request.id)
        hero = request.options[0]["id"]
        transition = table.step(request.id, {"type": "pick", "hero": hero})
        self.assertNotEqual(transition.request.kind, PICK)      # the game begins
        self.assertIsNone(table._draft)
        self.assertEqual(table.setup.hero, hero)
        self.assertTrue(any("选择了武将" in event["text"] for event in table.events("P1")))

    def test_a_pick_that_is_not_offered_is_refused_and_nothing_moves(self):
        table = self.play_pick(TableSetup(mode="duel", difficulty="hard", seed=7, hero_pool="standard", pick=True))
        request = table.pending
        offered = {option["id"] for option in request.options}
        stranger = next(hero_id for hero_id in ("guanyu", "zhangfei", "mewtwo") if hero_id not in offered)
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "pick", "hero": stranger})
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "pick"})
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "pick", "hero": 5})
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "resign"})             # a game that has not begun is not resigned
        with self.assertRaises(Refused):
            table.step(request.id + 7, {"type": "pick", "hero": request.options[0]["id"]})
        self.assertEqual(table.pending.id, request.id)             # and the table waits as it did

    def test_a_game_of_the_pick_plays_to_its_end_and_again_from_its_record(self):
        for mode_id, seed, pool in (("duel", 7, "standard"), ("two_heroes", 8, "wild+B00+L00"),
                                    ("happy_pair", 9, "standard"), ("five_player_identity", 10, "wild+B00"),
                                    ("eight_player_identity", 11, "wild+B00+L00")):
            table = self.play_pick(TableSetup(mode=mode_id, difficulty="hard", seed=seed, hero_pool=pool, pick=True))
            request = table.pending
            hero = request.options[0]["id"]
            table.step(request.id, {"type": "pick", "hero": hero})
            while table.pending is not None:
                table.step(table.pending.id, table.computer_answer())
            self.assertIsNotNone(table.result, mode_id)
            record = table.record
            self.assertEqual(record["setup"].get("pick"), True)
            self.assertEqual(record["setup"]["hero"], hero)
            replay = Table.replay(record)
            self.assertEqual(replay.setup.hero, hero)
            self.assertEqual(replay.result.data(), table.result.data())
            self.assertEqual(replay.record["steps"], record["steps"])

    def test_the_computer_answers_the_pick_alone_and_the_same(self):
        setup = TableSetup(mode="five_player_identity", difficulty="hard", seed=10, hero_pool="wild+B00", pick=True)
        one, two = self.play_pick(setup), self.play_pick(setup)
        self.assertEqual(one.computer_answer(), two.computer_answer())
        answer = one.computer_answer()
        self.assertEqual(answer["type"], "pick")
        self.assertIn(answer["hero"], [option["id"] for option in one.pending.options])

    def test_the_drawn_game_is_the_game_it_always_was(self):
        """A set-up without the pick: the same seed lays out the same game as the table did before the pick was
        there (the corpus, the records)."""
        setup = TableSetup(mode="duel", difficulty="medium", hero=None, seed=20261207, hero_pool="standard")
        table = Table(setup, presentation=False)
        table.start()
        self.assertIsNone(table._draft)
        self.assertNotEqual(table.pending.kind, PICK)
        self.assertNotIn("pick", table.record["setup"])
        record = Table.replay(table.record)
        self.assertEqual(record.setup.hero, table.setup.hero)

    def test_the_pick_leaves_the_games_own_draws_where_they_were(self):
        """The heroes a game of the pick chose do not move the game's own stream: the same seed lays out the same
        deck, the same seating and the same first actor whether the heroes were drawn or chosen."""
        drawn = Table(TableSetup(mode="duel", difficulty="medium", hero="lucario", seed=99,
                                 hero_pool="wild+B00"), presentation=False)
        drawn.start()
        picked = self.play_pick(TableSetup(mode="duel", difficulty="medium", seed=99, hero_pool="wild+B00", pick=True))
        request = picked.pending
        picked.step(request.id, {"type": "pick", "hero": "lucario"})

        def deck(table: Table) -> list[str]:
            return list(table._engine.state.zones["draw_pile"].card_ids[:10])

        self.assertEqual(deck(picked), deck(drawn))
        self.assertEqual([player.player_id for player in picked._engine.state.players],
                         [player.player_id for player in drawn._engine.state.players])


class PickLinkTests(unittest.TestCase):
    """The pick over the link a page talks through (``server.SharkLink``), and the model a page draws."""

    class Page:
        def __init__(self):
            self.messages = []

        def __call__(self, message):
            self.messages.append(message)

    def link(self, **open_extra):
        page = self.Page()
        link = SharkLink(page, data_dir=None)
        link.hello()
        message = {"v": 1, "kind": "open", "mode": "five_player_identity", "difficulty": "medium", "hero": None,
                   "identity": None, "seed": 10, "pool": "wild+B00+L00"}
        message.update(open_extra)
        link.handle(message)
        return link, page

    def test_the_link_opens_a_game_of_the_pick_and_answers_it(self):
        link, page = self.link(pick=True)
        model = page.messages[-1]["view"]
        self.assertIn("draft", model)
        self.assertEqual(model["request"]["kind"], PICK)
        self.assertTrue(model["request"]["options"])
        self.assertTrue(json.dumps(model, ensure_ascii=False))    # data JSON can carry it
        pick = model["request"]["options"][0]["id"]
        link.handle({"v": 1, "kind": "answer", "request": model["request"]["id"],
                     "answer": {"type": "pick", "hero": pick}})
        after = page.messages[-1]["view"]
        self.assertNotIn("draft", after)
        self.assertNotEqual(after["request"]["kind"], PICK)

    def test_the_link_answers_the_pick_for_the_player_under_托管_and_not_where_it_may_not(self):
        link, page = self.link(pick=True)
        model = page.messages[-1]["view"]
        link.handle({"v": 1, "kind": "answer", "request": model["request"]["id"], "answer": {"type": "auto"}})
        self.assertNotIn("draft", page.messages[-1]["view"])
        link2, page2 = self.link(pick=True)
        model2 = page2.messages[-1]["view"]
        link2.handle({"v": 1, "kind": "answer", "request": model2["request"]["id"],
                      "answer": {"type": "choice", "ids": [option["id"] for option in model2["request"]["options"]]}})
        refused = next(message for message in reversed(page2.messages) if message["kind"] == "refused")
        self.assertEqual(refused["reason"], "not_allowed")

    def test_a_set_up_that_names_the_pick_badly_is_refused(self):
        link, page = self.link(pick="yes")
        self.assertEqual(page.messages[-1]["kind"], "refused")
        self.assertEqual(page.messages[-1]["reason"], "setup")
        link2, page2 = self.link()
        model = page2.messages[-1]["view"]
        self.assertNotIn("draft", model)                          # nothing said: the heroes are drawn

    def test_the_model_of_the_draft_names_the_heroes_and_the_picks(self):
        link, page = self.link(pick=True)
        model = page.messages[-1]["view"]
        draft = model["draft"]
        for hero in draft["candidates"]:
            self.assertIn("art", hero)
            self.assertIn("skills", hero)
            self.assertEqual(hero["id"], HERO_BY_ID[hero["id"]].hero_id)
        for entry in draft["taken"]:
            self.assertTrue(entry["word"])                      # the seat as a line of the log names it
        self.assertEqual(model["request"]["kind"], PICK)
        self.assertEqual(model["result"], None)


class ArenaDraftTests(unittest.TestCase):
    """The arena's draft: the ten cards, the turns that take them, and the order the heroes mount in."""

    def deal(self, seed, pool="wild+B00") -> ArenaDraft:
        return ArenaDraft("arena", seed, pool)

    def scripted(self, draft: ArenaDraft, seed: int) -> ArenaDraft:
        """Answer every ask the way the seed says, as 托管 does, to a full draft."""
        rng = FixedSeedRandom(seed)
        while not draft.complete:
            draft.pick(rng.choice(draft.offer))
        return draft

    def test_deals_ten_cards_five_face_up_and_draws_the_first_picker(self):
        draft = self.deal(20261230)                      # the probe: 内奸是对方，主公是你
        self.assertEqual(draft.first_picker, "AI1")
        self.assertEqual(draft.lord, "P1")
        view = draft.view()
        self.assertEqual(len(view["cards"]), 10)
        self.assertEqual([card["faceup"] for card in view["cards"]].count(True), 5)
        for card in view["cards"]:
            if card["faceup"]:
                self.assertIsNotNone(card["hero"])
        self.assertIn("内奸是对方，先选1张", draft.lines[1])
        self.assertIn("主公是你", draft.lines[1])
        self.assertTrue(draft.options())                 # the person is asked: its lord side picks second
        other = self.deal(7)
        self.assertEqual((other.first_picker, other.lord), ("P1", "AI1"))
        self.assertIn("内奸是你，先选1张", other.lines[1])

    def test_a_dark_card_says_nothing_of_its_hero_until_it_is_taken(self):
        view = self.deal(20261230).view()
        dark = [card for card in view["cards"] if not card["faceup"]]
        self.assertEqual(len(dark), 5)
        self.assertTrue(all(card["hero"] is None for card in dark))
        self.assertEqual([option["label"] for option in self.deal(20261230).options() if option["id"].startswith("hidden")],
                         ["暗牌", "暗牌", "暗牌", "暗牌", "暗牌"])

    def test_the_turns_take_one_then_two_alternately_and_the_leftover_is_the_first_pickers(self):
        # seed 20261230: the computer is the traitor, the person holds 4; seed 7: the person is the traitor, 6
        # the user's word of 2026-12-30 (1x-2y-2x-2y-2x-1y): the card left over is the lord's, each side holds five
        draft = self.scripted(self.deal(20261230), 20261230)
        counts = {seat: sum(1 for card in draft.view()["cards"] if card["taken_by"] == seat)
                  for seat in ("P1", "AI1")}
        self.assertEqual(counts, {"P1": 5, "AI1": 5})       # the person is the lord here: it holds the leftover
        draft = self.scripted(self.deal(7), 7)
        counts = {seat: sum(1 for card in draft.view()["cards"] if card["taken_by"] == seat)
                  for seat in ("P1", "AI1")}
        self.assertEqual(counts, {"P1": 5, "AI1": 5})       # the person is the traitor here: the computer the lord
        self.assertIn("拿到了最后一张", " ".join(line if isinstance(line, str) else line["text"] for line in draft.lines))

    def test_a_dark_pick_tells_no_name_but_its_holders(self):
        draft = self.deal(20261230)
        rng = FixedSeedRandom(20261230)
        asked = 0
        while not draft.complete and asked < 30:
            before = len(draft.lines)
            draft.pick(rng.choice(draft.offer))
            asked += 1
            for line in draft.lines[before:]:
                text = line if isinstance(line, str) else line["text"]
                if isinstance(line, dict):
                    self.assertEqual(line["to"], ("P1",))     # a private line is the person's alone
                    self.assertIn("【", text)
        # the person's own view names the dark cards it holds and nothing of the computer's
        view = draft.view()
        for card in view["cards"]:
            if card["taken_by"] == "AI1" and not card["faceup"]:
                self.assertIsNone(card["hero"])
            if card["taken_by"] == "P1":
                self.assertIsNotNone(card["hero"])

    def test_the_order_is_locked_three_a_side_and_hidden_from_the_other(self):
        draft = self.scripted(self.deal(20261230), 20261230)
        self.assertEqual(len(draft.hero_ids), 6)
        self.assertEqual(len(set(draft.hero_ids)), 6)
        mine = draft.hero_ids[:3]
        my_cards = draft.view()["my_cards"]
        self.assertEqual(len(mine), 3)
        self.assertTrue(all(hero_id in my_cards for hero_id in mine))
        self.assertEqual(draft.identity_by_player, {"P1": "opposing_side", "AI1": "opposing_side"})

    def test_the_order_message_counts_what_is_still_to_place(self):
        # seed 7's picks already leave the order made; deal afresh and place one, then read the message
        draft = self.deal(7)
        rng = FixedSeedRandom(7)
        while draft.phase != "order":
            draft.pick(rng.choice(draft.offer))
        self.assertIn("选3名", draft.message())
        draft.pick(draft.offer[0])
        self.assertIn("选2名", draft.message())
        draft.pick(draft.offer[0])
        self.assertIn("选1名", draft.message())
        draft.pick(draft.offer[0])
        self.assertTrue(draft.complete)

    def test_the_draft_is_the_seed_and_the_answers_alone(self):
        a = self.scripted(self.deal(20261230), 20261230)
        b = self.scripted(self.deal(20261230), 20261230)
        self.assertEqual(a.hero_ids, b.hero_ids)
        self.assertEqual(a.lines, b.lines)

    def test_a_pool_of_fewer_than_ten_and_an_identity_are_refused(self):
        with self.assertRaises(ValueError):
            ArenaDraft("arena", 1, "wild+E01")               # nine heroes
        with self.assertRaises(ValueError):
            ArenaDraft("arena", 1, "wild+B00", player_identity=Identity.LORD)
        with self.assertRaises(ValueError):
            ArenaDraft("duel", 1, "wild+B00")                # the arena's draft is the arena's alone


class ArenaGameTests(unittest.TestCase):
    """An arena game through its table and its engine: the draft it begins at, the bench that mounts, and the
    side that runs out."""

    def play_arena(self, seed: int, pool: str = "wild+B00") -> Table:
        """An arena table driven to its end by the computer, the draft included."""
        table = Table(TableSetup(mode="arena", difficulty="hard", seed=seed, hero_pool=pool))
        transition = table.start()
        steps = 0
        while table.result is None:
            request = table.pending
            self.assertIsNotNone(request)
            table.step(request.id, table.computer_answer())
            steps += 1
            self.assertLess(steps, 5000, "the arena game never ended")
        return table

    def test_the_arena_is_played_through_its_draft_alone(self):
        table = Table(TableSetup(mode="arena", seed=20261230, hero_pool="wild+B00"))
        request = table.start().request
        self.assertEqual(request.kind, PICK)
        self.assertEqual(request.title, "擂台选将")
        self.assertTrue(table.setup.pick)                       # forced: the record says the pick decided the heroes
        self.assertIn("pick", table.record["setup"])
        for option in request.options:                          # a dark place is asked as an option of its own
            self.assertTrue(option["id"].startswith("hidden:") or option["id"] in HERO_BY_ID, option)

    def test_an_arena_game_plays_to_its_end_and_again_from_its_record(self):
        for seed in (20261230, 7):
            table = self.play_arena(seed)
            self.assertIsNotNone(table.result)
            record = table.record
            replay = Table.replay(record)
            self.assertEqual(replay.record["steps"], record["steps"])
            self.assertEqual(replay.result.data(), table.result.data())

    def test_the_seating_is_the_sides_order_and_nobody_sits_twice(self):
        roster = resolve_roster(mode_id="arena", player_hero_id=None, seed=555, difficulty=Difficulty.MEDIUM,
                                hero_pool="wild+B00",
                                hero_ids=("talonflame", "delphox", "hawlucha", "aipom", "scizor", "xatu"),
                                identities={"P1": "opposing_side", "AI1": "opposing_side"}, opening_seat="P1")
        state = create_match(roster)
        seats = {player.player_id: player for player in state.players}
        self.assertEqual((seats["P1"].hero_id, seats["P1"].bench_hero_ids), ("talonflame", ("delphox", "hawlucha")))
        self.assertEqual((seats["AI1"].hero_id, seats["AI1"].bench_hero_ids), ("aipom", ("scizor", "xatu")))
        self.assertEqual(state.current_player_id, "P1")         # the draft's lord opens
        seated = [seats["P1"].hero_id, *seats["P1"].bench_hero_ids, seats["AI1"].hero_id, *seats["AI1"].bench_hero_ids]
        self.assertEqual(len(set(seated)), 6)
        self.assertEqual(state.disguise_by_hero, {})

    def test_the_lord_opens_and_the_first_turn_draws_one_card(self):
        from pokeshark.data.modes import MODE_BY_ID
        # the mode's data says it (the same knob 斗将 turns): the opener draws one card on turn 1, two ever after
        self.assertEqual(MODE_BY_ID["arena"].first_turn_draw_count, 1)
        lord_p1 = self.play_arena_to_first_draw(20261230)
        self.assertEqual(lord_p1[0], "P1")                      # the lord is the person's side on this seed
        self.assertIn("摸了1张牌", lord_p1[1])                   # 烈箭隼 has no say on the draw: the line is the rule's
        lord_ai = self.play_arena_to_first_draw(7)
        self.assertEqual(lord_ai[0], "AI1")                     # the computer's side is the lord here, and opens

    def play_arena_to_first_draw(self, seed: int):
        table = Table(TableSetup(mode="arena", difficulty="hard", seed=seed, hero_pool="wild+B00"))
        table.start()
        while True:
            request = table.pending
            if request is None or request.kind != PICK:
                break
            table.step(request.id, table.computer_answer())
        current = table.view("P1")["current"]                   # who opens: the draft's lord
        # walk the table until the first draw phase has been said, the computer answering throughout
        while not any("摸了" in event["text"] for event in table.events("P1")) and table.result is None:
            request = table.pending
            if request is None:
                break
            table.step(request.id, table.computer_answer())
        first = next(event["text"] for event in table.events("P1") if "摸了" in event["text"])
        return current, first

    def test_a_mount_replaces_the_fallen_hero_and_the_turn_goes_on(self):
        roster = resolve_roster(mode_id="arena", player_hero_id=None, seed=555, difficulty=Difficulty.MEDIUM,
                                hero_pool="wild+B00",
                                hero_ids=("talonflame", "delphox", "hawlucha", "aipom", "scizor", "xatu"),
                                identities={"P1": "opposing_side", "AI1": "opposing_side"}, opening_seat="P1")
        state = create_match(roster)
        engine = GameEngine(state, auto_turn_limit=100)
        engine.start()
        ai = next(player for player in state.players if player.player_id == "AI1")
        hand = list(state.zones[ai.hand_zone_id].card_ids)
        engine._kill_player("AI1", "P1")
        # the probe (seed 555's first mount, on the seating as the roster lays it out)
        self.assertEqual(ai.hero_id, "scizor")
        self.assertEqual(ai.bench_hero_ids, ("xatu",))
        self.assertTrue(ai.alive)
        self.assertEqual((ai.hp, ai.max_hp), (3, 3))            # the next hero enters at its own full vigour
        new_hand = list(state.zones[ai.hand_zone_id].card_ids)
        self.assertEqual(len(new_hand), 4)                      # the hand is dealt anew at four (2027-01-03, PENDING 180)
        self.assertFalse(any(card_id in hand for card_id in new_hand))   # the fallen one's hand went with it
        self.assertFalse(state.zones[ai.equipment_zone_id].card_ids)
        self.assertFalse(state.zones[ai.judgment_zone_id].card_ids)
        self.assertFalse(engine.finished)
        self.assertIn("长尾怪手被击败！巨钳螳螂替其上场，重摸4张手牌。", [log.text for log in engine.logs])
        engine._kill_player("AI1", "P1")
        engine._kill_player("AI1", "P1")
        self.assertFalse(ai.alive)
        self.assertTrue(engine.finished)
        self.assertEqual((state.result, state.end_reason), ("player_side_win", "normal"))
        self.assertEqual(engine.player_outcome, "win")

    def test_a_side_whose_bench_runs_out_loses(self):
        roster = resolve_roster(mode_id="arena", player_hero_id=None, seed=555, difficulty=Difficulty.MEDIUM,
                                hero_pool="wild+B00",
                                hero_ids=("talonflame", "delphox", "hawlucha", "aipom", "scizor", "xatu"),
                                identities={"P1": "opposing_side", "AI1": "opposing_side"}, opening_seat="P1")
        state = create_match(roster)
        engine = GameEngine(state, auto_turn_limit=100)
        engine.start()
        engine._kill_player("P1", "AI1")
        engine._kill_player("P1", "AI1")
        engine._kill_player("P1", "AI1")
        self.assertTrue(engine.finished)
        self.assertEqual((state.result, engine.player_outcome), ("opposing_side_win", "loss"))

    def test_a_zoroark_on_the_bench_hides_as_it_mounts(self):
        # the probe (seed 777, 索罗亚克 second on the computer's bench): its disguise is the pool's first hero
        # outside the six, decided when the roster was laid out, and the observation of the other seat sees it
        roster = resolve_roster(mode_id="arena", player_hero_id=None, seed=777, difficulty=Difficulty.MEDIUM,
                                hero_pool="wild",
                                hero_ids=("talonflame", "hawlucha", "delphox", "clefable", "zoroark", "xatu"),
                                identities={"P1": "opposing_side", "AI1": "opposing_side"}, opening_seat="P1")
        self.assertEqual(roster.disguise_hero_id, "machamp")
        state = create_match(roster)
        self.assertEqual(state.disguise_by_hero, {"zoroark": "machamp"})
        engine = GameEngine(state, auto_turn_limit=100)
        engine.start()
        ai = next(player for player in state.players if player.player_id == "AI1")
        engine._kill_player("AI1", "P1")
        self.assertEqual(ai.hero_id, "zoroark")
        self.assertEqual(ai.flags.get("disguise"), "machamp")
        seen = engine.observation_for("P1").players[1]
        self.assertEqual(seen.hero_id, "machamp")

    def test_the_bench_is_shown_to_its_holder_alone(self):
        table = Table(TableSetup(mode="arena", difficulty="hard", seed=20261230, hero_pool="wild+B00"))
        table.start()
        while True:
            request = table.pending
            if request is None or request.kind != PICK:
                break
            table.step(request.id, table.computer_answer())
        mine, theirs = table.view("P1"), table.view("AI1")
        # each side fields three: the one on the stage, and two that wait -- whatever the draft left unchosen
        # (the lord's fourth card, the traitor's other three) never seats
        self.assertEqual(len(mine.get("bench", ())), 2)
        self.assertEqual(len(theirs.get("bench", ())), 2)
        for view in (mine, theirs):
            for seat in view["seats"]:
                self.assertNotIn("bench", seat)                 # no seat's card names any bench

    def test_the_computer_answers_the_arena_picks_the_same_twice(self):
        one = Table(TableSetup(mode="arena", difficulty="hard", seed=20261230, hero_pool="wild+B00"))
        two = Table(TableSetup(mode="arena", difficulty="hard", seed=20261230, hero_pool="wild+B00"))
        one.start()
        two.start()
        self.assertEqual(one.computer_answer(), two.computer_answer())
        answer = one.computer_answer()
        self.assertEqual(answer["type"], "pick")
        self.assertIn(answer["hero"], [option["id"] for option in one.pending.options])

    def test_an_answer_that_is_not_offered_is_refused_and_nothing_moves(self):
        table = Table(TableSetup(mode="arena", seed=20261230, hero_pool="wild+B00"))
        request = table.start().request
        offered = {option["id"] for option in request.options}
        stranger = "hidden:9"
        self.assertNotIn(stranger, offered)
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "pick", "hero": stranger})
        with self.assertRaises(Refused):
            table.step(request.id, {"type": "resign"})
        with self.assertRaises(Refused):
            table.step(request.id + 3, {"type": "pick", "hero": request.options[0]["id"]})
        self.assertEqual(table.pending.id, request.id)

    def test_the_arena_model_of_the_draft_names_the_ten_cards(self):
        table = Table(TableSetup(mode="arena", seed=20261230, hero_pool="wild+B00"))
        table.start()
        from pokeshark.presenter import Theme
        theme = Theme.load()
        model = presenter.draft_model(table, table.view("P1"), theme, "P1", 0)
        draft = model["draft"]
        self.assertEqual(draft["kind"], "arena")
        self.assertEqual(len(draft["cards"]), 10)
        self.assertTrue(all(card["hero"] is None or "art" in card["hero"] for card in draft["cards"]))
        self.assertTrue(json.dumps(model, ensure_ascii=False))    # data JSON can carry it


class ArenaLinkTests(unittest.TestCase):
    """The arena over the link a page talks through (``server.SharkLink``)."""

    class Page:
        def __init__(self):
            self.messages = []

        def __call__(self, message):
            self.messages.append(message)

    def link(self, **open_extra):
        page = self.Page()
        link = SharkLink(page, data_dir=None)
        link.hello()
        message = {"v": 1, "kind": "open", "mode": "arena", "difficulty": "medium", "hero": None,
                   "identity": None, "seed": 20261230, "pool": "wild+B00"}
        message.update(open_extra)
        link.handle(message)
        return link, page

    def test_the_link_opens_the_arena_without_the_pick_being_asked_for(self):
        link, page = self.link()                                 # no pick key: the arena plays it all the same
        model = page.messages[-1]["view"]
        self.assertIn("draft", model)
        self.assertEqual(model["draft"]["kind"], "arena")
        self.assertEqual(model["request"]["kind"], PICK)
        self.assertTrue(json.dumps(model, ensure_ascii=False))
        pick = model["request"]["options"][0]["id"]
        link.handle({"v": 1, "kind": "answer", "request": model["request"]["id"],
                     "answer": {"type": "pick", "hero": pick}})
        after = page.messages[-1]["view"]
        self.assertEqual(after["draft"]["kind"], "arena")        # the draft goes on: another ask follows

    def test_the_link_answers_the_arena_for_the_player_under_托管(self):
        link, page = self.link()
        model = page.messages[-1]["view"]
        for _ in range(20):
            view = page.messages[-1]["view"]
            if "request" not in view or view["request"] is None or view["request"]["kind"] != PICK:
                break
            link.handle({"v": 1, "kind": "answer", "request": view["request"]["id"], "answer": {"type": "auto"}})
        self.assertNotIn("draft", page.messages[-1]["view"])     # the draft is done: the game began


if __name__ == "__main__":
    unittest.main()

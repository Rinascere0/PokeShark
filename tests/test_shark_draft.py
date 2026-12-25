"""The pick of heroes (选将, 2026-12-25, ``engine/draft.py``): what each mode deals and asks, that a game of the
pick plays to its end and plays again from its record, that a game without the pick is the game it always was, and
what a page draws while the pick waits.

The candidates come from the seed alone: every test here says what a probe printed, and the fixed seeds pin the
order -- what the counts and the order are is what the rules say (``engine/draft.py``'s own words), not what one
seed happens to deal.
"""

from __future__ import annotations

import json
import unittest

from pokeshark import presenter
from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.data.modes import Identity
from pokeshark.data.packs import PACK_BY_ID
from pokeshark.engine.draft import (LANDLORD_COUNT, LORD_LEGENDARY_COUNT, PEASANT_COUNT, POOL_COUNT,
                                    TEAM_POOL_SIZE, Draft, LEGENDARIES)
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


if __name__ == "__main__":
    unittest.main()

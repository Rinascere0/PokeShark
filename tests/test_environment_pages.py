"""The pages and the pack 万象天境 (2026-12-23): what the model carries of the environments that stand, and what the
desktop page draws of it -- the tiles of the zone over the whole table on the line above it, the chips on the plates,
and the 过河拆桥 that may name one.  What the web page reads of the same models is held to this by
``tests.test_shark_client_js`` (the mirror), and what its elements look like was looked at in the pictures of the round.
How the cards play is ``tests/test_environment.py``; the data of the pack is ``tests/test_environment_data.py``."""

from __future__ import annotations

import json
from pathlib import Path

from pokeshark import presenter
from pokeshark.table import PLAY, PROMPT, HUMAN, Table, TableSetup
from tests import test_shark_ui as T

APP = None


def setUpModule():
    global APP
    T.setUpModule()
    APP = T.APP


def _card_of(engine, kind: str) -> str:
    return next(card_id for card_id, card in engine.state.cards.items()
                if engine._definition(card_id).kind_id == kind)


def _to_my_play(table: Table) -> None:
    """Play on until the person's own play phase is waited for (the computer seats play themselves)."""
    request, steps = table.start().request, 0
    while request is not None and not (request.kind == PLAY and request.seat == HUMAN) and steps < 4000:
        request, steps = table.step(request.id, table.computer_answer(request)).request, steps + 1
    assert request is not None and request.kind == PLAY and request.seat == HUMAN, request


FIVE = dict(mode="five_player_identity", difficulty="medium", hero="xatu", hero_pool="wild+B00+C01")
DUEL = dict(mode="duel", difficulty="hard", hero="guanyu", hero_pool="standard+C01")
STANDING = (("snowscape", "AI2", None), ("electric_terrain", "P1", None), ("spikes", "AI3", "P1"),
            ("stealth_rock", "P1", "AI2"), ("sticky_web", "P1", "AI3"), ("haze", "P1", "AI1"),
            ("heal_bell", "AI2", "AI4"))
"""What stands in the model of five: the weather and the terrain over the whole table, a hazard over three seats
(P1's own among them) and an aura over two, one of them over a seat whose hazard there is none."""


def _model_of(setup: dict, standing=()) -> dict:
    """The model of a game with the pack on at its first play request, ``standing`` set there by hand (what a page
    has to draw, not what the computer came to).  The games that will not come to the stop are passed over: the
    computer of the page modules is the frozen one, and a seed's course is its own."""
    for seed in range(20261223, 20261223 + 24):
        table = Table(TableSetup(**setup, seed=seed), presentation=True, pace=lambda kind: 1)
        try:
            _to_my_play(table)
        except Exception:                                  # the frozen computer's answer was refused on the way
            continue
        engine = table._engine
        for kind, setter, target in standing:
            assert engine.set_environment(kind, setter, target, card_id=_card_of(engine, kind)), kind
        return presenter.game_view(table, presenter.Theme.load())
    raise AssertionError("none of the seeds came to my first play request")


class Models:
    """The three models, built once (a game each; the tests of the web module use the same)."""

    def __init__(self) -> None:
        self.five = _model_of(FIVE, STANDING)
        self.duel = _model_of(DUEL, (("grassy_terrain", "P1", None), ("mist", "AI1", "AI1"),
                                     ("toxic_spikes", "P1", "AI1")))
        self.empty = _model_of(FIVE)
        self.dismantle = None                              # built on demand: a hand with a 过河拆桥 in it


_MODELS: Models | None = None


def models() -> Models:
    global _MODELS
    if _MODELS is None:
        _MODELS = Models()
    return _MODELS


def dismantle_model() -> dict:
    """The model of the 过河拆桥 asked over a seat whose areas hold two environments (a hazard and an aura): one
    段 of two places -- the area, then the card.  The exchange is answered through the table as the pages answer it:
    the card clicked, the seat clicked, the key that confirms."""
    global _MODELS
    models()
    if _MODELS.dismantle is None:
        for seed in range(20261223, 20261223 + 48):
            table = Table(TableSetup(**FIVE, seed=seed), presentation=True, pace=lambda kind: 1)
            try:
                _to_my_play(table)
            except Exception:
                continue
            engine = table._engine
            if "dismantle" not in [engine._definition(c).kind_id for c in engine._zone(engine._player("P1").hand_zone_id).card_ids]:
                continue
            # the seat the trick is asked over: the first other live one that wears something, so that its areas
            # hold equipment among the environments (since the deck of the 军争篇 came in, no seat had equipped
            # anything at the first seed that dealt the trick)
            other = next((player.player_id for player in engine.live_players()
                          if player.player_id != "P1" and engine._zone(player.equipment_zone_id).card_ids), None)
            if other is None:
                continue
            engine.set_environment("spikes", "P1", other, card_id=_card_of(engine, "spikes"))
            engine.set_environment("haze", "P1", other, card_id=_card_of(engine, "haze"))
            played = presenter.game_view(table, presenter.Theme.load())
            choice = presenter.Choice()
            choice.sync(played)
            hand = next(card["id"] for card in played["hand"] if card["kind"] == "dismantle")
            presenter.click_card(played, choice, hand)
            presenter.click_seat(played, choice, other)
            answer = presenter.use(played, choice)
            assert answer is not None, "the play was not complete"
            request = table.step(table.pending.id, answer).request
            steps = 0
            while request is not None and request.kind == "present" and steps < 40:
                request, steps = table.step(request.id, {"type": "presented"}).request, steps + 1
            assert request is not None and request.kind == PROMPT and request.prompt == "dismantle_area", request
            _MODELS.dismantle = presenter.game_view(table, presenter.Theme.load())
            break
        assert _MODELS.dismantle is not None, "no seed dealt a 过河拆桥"
    return _MODELS.dismantle


class ModelTests(T.unittest.TestCase):
    """What the model carries of what stands (``table.field``, ``seat.environment``, ``chips``) -- only while the
    pack of cards is on, and what it says of each."""

    @classmethod
    def setUpClass(cls):
        cls.made = models()

    def test_the_zone_over_the_whole_table_is_two_tiles_in_the_order_of_the_slots(self) -> None:
        field = self.made.five["table"]["field"]
        self.assertEqual([tile["id"] for tile in field], ["weather", "terrain"])
        self.assertEqual([tile["slot_name"] for tile in field], ["天气", "场地"])
        self.assertEqual([(tile["kind"], tile["name"], tile["setter"], tile["setter_name"], tile["target"], tile["turns"])
                          for tile in field],
                         [("snowscape", "雪景", "AI2", "太阳精灵", None, 1), ("electric_terrain", "电气场地", "P1", "预言鸟", None, 1)])
        for tile in field:
            self.assertEqual((tile["card"]["kind"], tile["card"]["category"], tile["card"]["colour"]),
                             (tile["kind"], "environment", "#b8862b"))
            self.assertEqual(tile["text"], tile["card"]["text"])
            self.assertEqual(tile["tip"], f"{tile['name']}（{tile['setter_name']}放置，剩余{tile['turns']}个回合）：{tile['text']}")
        # the two tricks that clear environments are no tiles of theirs: the field is the weather and the terrain alone
        self.assertEqual(presenter.FIELD_SLOTS, ("weather", "terrain"))

    def test_an_empty_slot_is_a_tile_of_its_own_that_says_the_slot(self) -> None:
        field = self.made.empty["table"]["field"]
        self.assertEqual([(tile["id"], tile["kind"], tile["name"], tile["turns"], tile["slot_name"], tile["tip"], tile["card"])
                          for tile in field],
                         [("weather", None, None, 0, "天气", "", None), ("terrain", None, None, 0, "场地", "", None)])
        duel = self.made.duel["table"]["field"]
        self.assertEqual([(tile["id"], tile["kind"], tile["turns"]) for tile in duel],
                         [("weather", None, 0), ("terrain", "grassy_terrain", 1)])

    def test_a_game_without_the_pack_has_no_such_zone_and_no_environment_on_a_seat(self) -> None:
        table = Table(TableSetup(mode="duel", difficulty="hard", hero="guanyu", seed=20261223), presentation=True,
                      pace=lambda kind: 1)
        request, steps = table.start().request, 0
        while request is not None and request.kind != PLAY and steps < 4000:
            request, steps = table.step(request.id, table.computer_answer(request)).request, steps + 1
        model = presenter.game_view(table, presenter.Theme.load())
        self.assertNotIn("field", model["table"])
        self.assertEqual(table.view(HUMAN)["card_packs"], [])
        self.assertTrue(all("environment" not in seat for seat in model["seats"]))
        self.assertEqual(table.view(HUMAN)["environment"], [])

    def test_the_environments_of_a_seat_stand_under_their_slot_names_and_are_chips_on_its_plate(self) -> None:
        by_id = {seat["id"]: seat for seat in self.made.five["seats"]}
        local = {seat_id: seat.get("environment", ()) for seat_id, seat in by_id.items()}
        self.assertEqual(sorted(seat_id for seat_id, items in local.items() if items), ["AI1", "AI2", "AI3", "AI4", "P1"])
        p1 = local["P1"]
        self.assertEqual([(item["slot"], item["slot_name"], item["kind"], item["name"], item["setter_name"], item["target"], item["turns"])
                          for item in p1],
                         [("hazard", "钉子", "spikes", "撒菱", "修缮老头", "P1", 2)])
        self.assertEqual([(item["kind"], item["name"]) for item in local["AI1"]], [("haze", "黑雾")])
        ai4 = local["AI4"]
        self.assertEqual([(item["kind"], item["name"], item["turns"]) for item in ai4], [("heal_bell", "治愈铃声", 1)])
        # the chips of a seat, one for each environment over it, each with its id, its kind and its tip
        for seat_id, (slot, kind) in (("P1", ("hazard", "撒菱")), ("AI1", ("aura", "黑雾"))):
            seat = by_id[seat_id]
            chip = next(item for item in seat["chips"] if item["kind"] == "environment")
            self.assertEqual((chip["id"], chip["name"]), (f"environment:{slot}", kind))
            self.assertEqual(chip["tip"], seat["environment"][0]["tip"])
            self.assertTrue(chip["tip"].startswith(kind))
        # the duel's seat carries its hazard and its aura in this order, two chips
        duel = {seat["id"]: seat for seat in self.made.duel["seats"]}
        ai1 = duel["AI1"]
        self.assertEqual([(item["kind"], item["name"]) for item in ai1.get("environment", ())],
                         [("toxic_spikes", "毒菱"), ("mist", "白雾")])
        self.assertEqual([chip["kind"] for chip in ai1["chips"]], ["environment", "environment"])
        self.assertEqual([chip["id"] for chip in ai1["chips"]], ["environment:hazard", "environment:aura"])

    def test_the_model_is_data_a_json_file_can_carry(self) -> None:
        for model in (self.made.five, self.made.duel, self.made.empty):
            self.assertEqual(json.loads(json.dumps(model)), model)


class DismantleTests(T.unittest.TestCase):
    """过河拆桥 over a seat whose areas hold environments: the tray of its 段 offers the area of the environments
    among the others, named by the slot's word over its card; the second place offers the cards, and what its last
    pick completes is the whole answer (a settlement: no 确定 after it)."""

    @classmethod
    def setUpClass(cls):
        cls.model = dismantle_model()

    def tray(self):
        return presenter.tray_of(self.model, presenter.Choice())

    def test_the_areas_of_the_tray_say_the_environments_by_their_slots_and_cards(self) -> None:
        tray = self.tray()
        self.assertEqual(tray["layout"], "areas")
        items = tray["zones"][0]["items"]
        self.assertEqual([item["option"] for item in items],
                         ["hand", "equipment", "equipment", "equipment", "equipment", None, "environment", "environment"])
        environments = items[-2:]
        self.assertEqual([item["label"] for item in environments], ["钉子", "光环"])
        self.assertEqual([item["card"]["kind"] for item in environments], ["spikes", "haze"])
        self.assertTrue(all(not item["off"] and not item["locked"] for item in environments))

    def test_the_two_places_are_one_question_and_its_last_pick_answers_it_whole(self) -> None:
        choice = presenter.Choice()
        choice.sync(self.model)
        self.assertIsNone(presenter.click_tray(self.model, choice, "areas", 6))     # the area of the 钉子: down
        self.assertEqual(choice.chosen, ["environment"])
        view = presenter.plan(self.model, choice)
        self.assertEqual((view["hint"], view["detail"]), ("已选移除一项局部环境", "选择一张明置牌。"))
        self.assertIsNone(view["answer"])
        # the second place: the tray shows the cards of the seat now, under the word of what is shown
        tray = presenter.tray_of(self.model, choice)
        self.assertEqual([(zone["id"], zone["label"]) for zone in tray["zones"]], [("shown", "展示牌")])
        self.assertEqual([(item["option"], item["card"]["kind"]) for item in tray["zones"][0]["items"]],
                         [("card:" + item["card"]["id"], kind) for kind, item in
                          zip(("spikes", "haze"), tray["zones"][0]["items"])])
        answer = presenter.click_tray(self.model, choice, "shown", 0)               # the 撒菱: the whole at once
        self.assertEqual(answer, {"type": "choice", "ids": ["environment", "card:" + tray["zones"][0]["items"][0]["card"]["id"]]})
        view = presenter.plan(self.model, choice)
        self.assertEqual((view["hint"], view["useTip"], view["useOn"]),
                         ("已选移除一项局部环境→ 【撒菱】", "移除一项局部环境；撒菱 ♠6", True))

    def test_the_hand_needs_no_card_and_its_pick_answers_alone(self) -> None:
        """The hand is a hidden area: what 过河拆桥 takes from it is its own pick, and no second place opens."""
        choice = presenter.Choice()
        choice.sync(self.model)
        answer = presenter.click_tray(self.model, choice, "areas", 0)               # the hand: the whole at once
        self.assertEqual(answer, {"type": "choice", "ids": ["hand"]})


class PageTests(T.PageCase):
    """What the desktop page draws of it: the tiles on the line above the table, the chips on the plates -- and none
    of it where the pack is off."""

    @classmethod
    def setUpClass(cls):
        cls.made = models()

    def test_the_zone_stands_on_the_line_above_the_table_with_what_stands_in_it(self) -> None:
        page = self.page
        page.present(self.made.five)
        T.settle()
        field = page.top_bar.field
        self.assertFalse(field.isHidden())
        tiles = page.top_bar.field_tiles()
        model = self.made.five["table"]["field"]
        self.assertEqual([(tile["id"], tile["words"], tile["on"], tile["name"], tile["turns"], tile["slot"]) for tile in tiles],
                         [(tile["id"], f"{tile['name']} {tile['turns']}回合", True, tile["name"], tile["turns"], tile["slot_name"])
                          for tile in model])
        self.assertEqual([tile["tip"] for tile in tiles], [tile["tip"] for tile in model])
        self.assertEqual([label.objectName() for label in field._tiles], ["FieldTile", "FieldTile"])
        self.assertTrue(all(not label.isHidden() for label in field._tiles))

    def test_an_empty_slot_is_dim_and_says_the_word_of_the_slot(self) -> None:
        page = self.page
        page.present(self.made.empty)
        T.settle()
        field = page.top_bar.field
        self.assertFalse(field.isHidden())
        self.assertEqual([(tile["words"], tile["on"]) for tile in page.top_bar.field_tiles()],
                         [("天气", False), ("场地", False)])
        self.assertEqual([label.objectName() for label in field._tiles], ["FieldEmpty", "FieldEmpty"])
        duel = self.made.duel
        page.present(duel)
        T.settle()
        self.assertEqual([(tile["words"], tile["on"]) for tile in page.top_bar.field_tiles()],
                         [("天气", False), ("青草场地 1回合", True)])

    def test_a_game_without_the_pack_shows_no_such_zone(self) -> None:
        page = self.page
        plain = json.loads((T.sample_views.VIEWS / "wild.json").read_text(encoding="utf-8"))
        page.present(plain)
        T.settle()
        self.assertTrue(page.top_bar.field.isHidden())
        self.assertEqual(page.top_bar.field_tiles(), [])
        # and a model that says nothing of it (one written before that day) hides what a game with the pack had shown
        page.present(self.made.five)
        T.settle()
        self.assertFalse(page.top_bar.field.isHidden())
        without = json.loads(json.dumps(self.made.five))
        del without["table"]["field"]
        page.present(without)
        T.settle()
        self.assertTrue(page.top_bar.field.isHidden())
        self.assertEqual(page.top_bar.field_tiles(), [])

    def test_the_chips_of_a_seat_say_what_stands_over_it(self) -> None:
        from pokeshark.ui import seat as seat_ui
        page = self.page
        page.present(self.made.five)
        T.settle()
        mine = page.my_plate
        self.assertEqual([(mark[0], mark[1]) for mark in seat_ui.marks_of(mine.seat())], [("environment", "撒菱")])
        self.assertIn("撒菱（修缮老头放置，剩余2个回合）", seat_ui.tooltip_of(mine.seat()))
        other = page.table_view.plate("AI1")
        self.assertEqual([(mark[0], mark[1]) for mark in seat_ui.marks_of(other.seat())], [("environment", "黑雾")])
        # the tool tip of the plate ends with what the chips say that say more than their word
        self.assertIn("黑雾（预言鸟放置，剩余1个回合）", seat_ui.tooltip_of(other.seat()))

    def test_the_tray_of_a_dismantle_shows_the_environments_and_the_two_clicks_answer_it(self) -> None:
        page = self.page
        model = dismantle_model()
        page.present(model)
        T.settle()
        choice = page.choice
        choice.sync(model)
        view = presenter.plan(model, choice)
        self.assertIsNotNone(view["tray"])
        index = next(i for i, item in enumerate(view["tray"]["zones"][0]["items"]) if item["option"] == "environment")
        page._tray_clicked("areas", index)
        T.settle()
        self.assertEqual(choice.chosen, ["environment"])
        zones = [zone["id"] for zone in presenter.tray_of(model, choice)["zones"]]
        self.assertEqual(zones, ["shown"])
        page._tray_clicked("shown", 0)
        T.settle()
        items = presenter.tray_of(model, choice)["zones"][0]["items"]
        self.assertEqual(choice.data()["chosen"], ["environment", "card:" + items[0]["card"]["id"]])


if __name__ == "__main__":
    T.unittest.main()

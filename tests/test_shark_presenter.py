"""The theme, the pacing and the presenter: the model a page draws, made from the table."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import unittest
from pathlib import Path

from pokeshark import pacing, presenter
from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.data import modes as mode_data
from pokeshark.presenter import Theme, card_view, game_view, hero_view, option_words, setup_form, skill_view
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Table, TableSetup, fingerprint

from tests import sample_views

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
GAME = dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED)
MODEL_KEYS = {"view", "me", "mode", "mode_name", "difficulty", "difficulty_name", "seed", "identities", "turn", "phase",
              "phase_name", "current", "current_name", "seats", "hand", "table", "stage", "request", "log",
              "sounds", "result", "seq"}
SEAT_KEYS = {"id", "index", "order", "me", "control", "hero", "hp", "max_hp", "alive", "role", "role_name",
             "role_colour", "hand", "equips", "slots", "judge", "marks", "distance", "current"}
DUEL_SEED = 20261210


def make_theme_module():
    """``tools/make_theme.py`` as a module (the ``tools`` folder is not a package)."""
    spec = importlib.util.spec_from_file_location("make_theme", ROOT / "tools" / "make_theme.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def walk(table: Table, theme: Theme, seat: str = HUMAN):
    """Play ``table`` out with the computer answering.

    Yields ``(model, request, view)`` at every stop -- the model read as a page reads it (after the one before)
    and ``table.view(seat)`` of that moment -- and, at the end, ``(model, None, view)``.
    """
    transition = table.start()
    after = 0
    while transition.request is not None:
        model = game_view(table, theme, seat=seat, after=after)
        after = model["seq"]
        yield model, transition.request, table.view(seat)
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    yield game_view(table, theme, seat=seat, after=after), None, table.view(seat)


def five_player(pace=pacing.Pacer(1), shown: bool = True) -> Table:
    """A five-player game of medium difficulty from ``BASE_SEED``, shown (the pauses on) unless told otherwise."""
    return Table(TableSetup(**GAME), presentation=shown, pace=pace if shown else None)


def me(model: dict) -> dict:
    return next(seat for seat in model["seats"] if seat["me"])


def own_cards(view: dict, seat: str = HUMAN) -> set:
    return set(next(player for player in view["seats"] if player["id"] == seat)["cards"] or [])


def first_stop(setup: dict, kind: str, prompt: str | None = None, where=None) -> dict:
    """The model of the first stop of ``kind`` (of the prompt ``prompt``, one that ``where`` accepts) of a game from
    ``setup``, the computer answering every request on the way there."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    transition, after, theme = table.start(), 0, Theme.load()
    while transition.request is not None:
        model = game_view(table, theme, after=after)
        after = model["seq"]
        if transition.request.kind == kind and (prompt is None or transition.request.prompt == prompt) and (
                where is None or where(model)):
            return model
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    raise AssertionError(f"the game has no stop {prompt or kind}")


class ThemeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

    def test_the_default_theme_is_the_one_the_data_gives(self):
        self.assertEqual(make_theme_module().build(), self.theme.data)
        self.assertEqual((self.theme.id, self.theme.name), ("sanguosha", "标准：三国杀"))

    def test_its_words_are_the_words_of_the_data(self):
        data = self.theme.data
        for kind in card_data.CARD_KINDS:
            word = data["cards"][kind.kind_id]
            self.assertEqual((word["name"], word["text"], word["category"], word["subtype"]),
                             (kind.name, kind.display_summary, kind.category.value, kind.subtype), kind.kind_id)
        for hero in hero_data.HEROES:
            word = data["heroes"][hero.hero_id]
            self.assertEqual(word["name"], hero.name, hero.hero_id)
            self.assertEqual(data["kingdoms"][word["kingdom"]]["name"], hero.faction.value, hero.hero_id)
            self.assertEqual(word["skills"], [skill.rsplit(".", 1)[-1] for skill in hero.skill_ids], hero.hero_id)
        for skill in hero_data.SKILLS:
            word = data["skills"][skill.skill_id.rsplit(".", 1)[-1]]
            self.assertEqual((word["name"], word["text"], word["lord"], word["hero"]),
                             (skill.name, skill.description, skill.is_lord_skill, skill.hero_id), skill.skill_id)
        for mode in mode_data.MODES:
            self.assertEqual(data["modes"][mode.mode_id]["name"], mode.name, mode.mode_id)
        for item in mode_data.DIFFICULTIES:
            self.assertEqual(data["difficulties"][item.difficulty.value]["name"], item.label)

    def test_a_theme_without_a_word_for_a_card_a_hero_or_a_skill_is_refused(self):
        for group, key, named in (("cards", "sha", "card sha"), ("heroes", "ganning", "hero ganning"),
                                  ("skills", "qixi", "skill ganning.qixi")):
            data = copy.deepcopy(self.theme.data)
            del data[group][key]
            with self.assertRaises(ValueError) as caught:
                Theme(data).check()
            self.assertIn(named, str(caught.exception))
        self.assertIsNone(Theme(self.theme.data).check())

    def test_there_is_no_such_theme(self):
        with self.assertRaises(ValueError):
            Theme.load("no_such_theme")

    def test_every_way_a_game_can_end_has_a_word(self):
        source = (ROOT / "pokeshark" / "engine" / "gameplay.py").read_text(encoding="utf-8")
        finished = set(re.findall(r'_finish\("([a-z_]+)"', source))
        reasons = set(re.findall(r'_finish\((?:"[a-z_]+"|[A-Za-z_]\w*), "([A-Za-z0-9_-]+)"', source))
        sides = set(re.findall(r'"([a-z_]+_side_win)"', source))
        self.assertEqual(finished, {"player_side_loss", "unfinished", "draw"})
        self.assertEqual(reasons, {"normal", "exit_to_menu", "ai_simulation_turn_limit", "no_survivors",
                                   "C-04_insufficient_cards"})
        self.assertEqual(sides, {"player_side_win", "opposing_side_win", "ai_side_win", "lord_side_win",
                                 "rebel_side_win", "turncoat_side_win"})
        for result in finished | sides:
            self.assertIn(result, self.theme.data["results"], result)
        for reason in reasons | {"resigned"}:
            self.assertIn(reason, self.theme.data["end_reasons"], reason)
        for outcome in ("win", "loss", "draw", "unfinished"):
            self.assertIn(outcome, self.theme.data["headlines"], outcome)
            self.assertIn(outcome, self.theme.data["outcomes"], outcome)

    def test_a_word_that_is_not_there_is_the_default_and_no_error(self):
        self.assertEqual(self.theme.word("roles", "lord"), "主公")
        self.assertEqual(self.theme.word("phases", "play"), "出牌阶段")
        self.assertEqual(self.theme.word("roles", "nobody", "somebody"), "somebody")
        self.assertIsNone(self.theme.word("roles", None, None))
        self.assertEqual(self.theme.colour("kingdoms", "wei"), self.theme.data["kingdoms"]["wei"]["colour"])
        self.assertEqual(self.theme.colour("kingdoms", "nowhere"), "#9a9a9a")


class PacingTests(unittest.TestCase):

    def test_a_hold_is_shorter_at_a_higher_speed(self):
        self.assertEqual(pacing.SPEEDS, (1, 2, 4))
        self.assertEqual([pacing.hold_ms("play", speed) for speed in pacing.SPEEDS], [950, 475, 237])
        self.assertEqual(pacing.hold_ms(None), 160)
        for kind in pacing.HOLD_MS:
            self.assertLessEqual(pacing.hold_ms(kind, 4), pacing.hold_ms(kind, 2))

    def test_a_cue_of_a_kind_nobody_knows_is_held_too(self):
        self.assertEqual(pacing.hold_ms("something new"), pacing.UNKNOWN_HOLD_MS)
        self.assertNotIn("something new", pacing.HOLD_MS)

    def test_an_unknown_speed_is_refused(self):
        for speed in (0, 3, "2", None):
            with self.assertRaises(ValueError):
                pacing.hold_ms("play", speed)

    def test_the_speed_may_change_while_the_game_goes_on(self):
        pacer = pacing.Pacer()
        self.assertEqual((pacer("play"), pacer(None)), (950, 160))
        pacer.speed = 4
        self.assertEqual((pacer("play"), pacer(None)), (237, 40))

    def test_the_holds_change_nothing_in_the_game(self):
        theme = Theme.load()
        played = []
        for table in (five_player(pacing.Pacer(1)), five_player(pacing.Pacer(4)), five_player(shown=False)):
            list(walk(table, theme))
            played.append((fingerprint(table), table.record))
        self.assertEqual(played[0], played[1])
        self.assertEqual(played[0][0], played[2][0])
        self.assertEqual(played[0][1]["steps"], played[2][1]["steps"])
        self.assertEqual(len(played[0][1]["steps"]), 48)

    def test_a_shown_game_stops_to_be_seen_and_one_that_is_not_does_not(self):
        theme = Theme.load()
        shown = [request.kind for _, request, _ in walk(five_player(), theme) if request is not None]
        plain = [request.kind for _, request, _ in walk(five_player(shown=False), theme) if request is not None]
        self.assertEqual((len(shown), shown.count(PRESENT), shown.count(PLAY), shown.count(PROMPT)), (316, 268, 29, 19))
        self.assertEqual((len(plain), plain.count(PLAY), plain.count(PROMPT)), (48, 29, 19))


class CardAndHeroTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()

    def test_a_card_is_drawn_with_its_name_its_suit_its_rank_and_what_it_does(self):
        card = card_view("card:clubs_3_standard_2", self.theme)
        self.assertEqual((card["id"], card["kind"], card["name"], card["category"], card["subtype"], card["suit"],
                          card["rank"], card["point"], card["red"]),
                         ("card:clubs_3_standard_2", "sha", "杀", "basic", None, "clubs", "3", 3, False))
        self.assertEqual(card["text"], card_data.CARD_KIND_BY_ID["sha"].display_summary)
        self.assertEqual(card["colour"], self.theme.data["cards"]["sha"]["colour"])
        self.assertEqual([card_view(card_id, self.theme)["red"] for card_id in
                          ("card:hearts_Q_standard_1", "card:diamonds_A_standard_1", "card:spades_K_standard_1")],
                         [True, True, False])
        self.assertEqual(card_view("card:spades_5_standard_1", self.theme)["subtype"], "weapon")

    def test_no_card_is_none(self):
        self.assertIsNone(card_view(None, self.theme))
        self.assertIsNone(card_view("", self.theme))

    def test_a_card_the_data_does_not_have_keeps_its_id(self):
        card = card_view("card:nowhere", self.theme)
        self.assertEqual((card["id"], card["name"], card["kind"], card["category"], card["text"]),
                         ("card:nowhere", "card:nowhere", "card:nowhere", None, ""))
        self.assertEqual(json.loads(json.dumps(card)), card)

    def test_a_hero_has_a_kingdom_its_colour_and_its_skills(self):
        hero = hero_view("caocao", self.theme)
        self.assertEqual((hero["id"], hero["name"], hero["kingdom"], hero["kingdom_name"], hero["hp"], hero["gender"]),
                         ("caocao", "曹操", "wei", "魏", 4, "male"))
        self.assertEqual(hero["colour"], self.theme.data["kingdoms"]["wei"]["colour"])
        self.assertEqual([skill["id"] for skill in hero["skills"]], ["jianxiong", "hujia"])
        self.assertEqual([skill["lord"] for skill in hero["skills"]], [False, True])
        self.assertEqual(hero["skills"][1]["text"], hero_data.SKILL_BY_ID["caocao.hujia"].description)

    def test_a_skill_is_found_by_its_short_name_and_by_its_full_one(self):
        self.assertEqual(skill_view("ganning.qixi", self.theme), skill_view("qixi", self.theme))
        self.assertEqual(skill_view("qixi", self.theme)["name"], "奇袭")


class SetupFormTests(unittest.TestCase):

    def test_the_set_up_offers_the_modes_the_difficulties_the_heroes_and_the_roles(self):
        theme = Theme.load()
        form = setup_form(theme)
        self.assertEqual(form["view"], presenter.VIEW_VERSION)
        self.assertEqual(set(form), {"view", "modes", "difficulties", "heroes", "roles"})
        self.assertEqual([(mode["id"], mode["players"], mode["identities"]) for mode in form["modes"]],
                         [("duel", 2, False), ("two_heroes", 3, False), ("five_player_identity", 5, True)])
        self.assertEqual([mode["name"] for mode in form["modes"]], [mode.name for mode in mode_data.MODES])
        self.assertTrue(all(mode["note"] for mode in form["modes"]))
        self.assertEqual(form["difficulties"], [{"id": "simple", "name": "简单"}, {"id": "medium", "name": "中等"},
                                                {"id": "hard", "name": "困难"}])
        self.assertEqual(len(form["heroes"]), 25)
        self.assertEqual([hero["id"] for hero in form["heroes"]], [hero.hero_id for hero in hero_data.HEROES])
        self.assertEqual(form["heroes"][0]["skills"][1]["name"], "护驾")
        self.assertEqual([role["id"] for role in form["roles"]], ["lord", "loyalist", "rebel", "turncoat"])
        self.assertEqual([role["name"] for role in form["roles"]], ["主公", "忠臣", "反贼", "内奸"])
        self.assertEqual([role["colour"] for role in form["roles"]],
                         [theme.data["roles"][role]["colour"] for role in ("lord", "loyalist", "rebel", "turncoat")])
        self.assertEqual(json.loads(json.dumps(form)), form)


class GameViewTests(unittest.TestCase):
    """One five-player game from a fixed seed, read at every stop the way a page reads it."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.table = five_player()
        cls.stops = list(walk(cls.table, cls.theme))

    def models(self):
        return [model for model, _, _ in self.stops]

    def test_every_stop_gives_a_model_that_is_data_a_json_file_can_carry(self):
        models = self.models()
        self.assertEqual(len(models), 317)
        for model in models:
            self.assertEqual(set(model), MODEL_KEYS)
            self.assertEqual(json.loads(presenter.dump(model)), model)
            self.assertEqual(model["view"], presenter.VIEW_VERSION)
        self.assertEqual(models[-1]["seq"], self.table.events(HUMAN)[-1]["seq"])

    def test_every_line_is_told_once_and_in_order(self):
        lines = [line for model in self.models() for line in model["log"]]
        events = [event for event in self.table.events(HUMAN) if event["kind"] == "log"]
        self.assertEqual(len(lines), 350)
        self.assertEqual([(line["seq"], line["turn"], line["text"], line["private"]) for line in lines],
                         [(event["seq"], event["turn"], event["text"], event["private"]) for event in events])
        self.assertEqual(presenter.game_view(self.table, self.theme, after=0)["log"], lines)

    def test_my_hand_is_whole_and_the_others_are_counts(self):
        for model, _, view in self.stops:
            mine = me(model)
            self.assertEqual((model["me"], mine["id"]), (HUMAN, HUMAN))
            self.assertEqual({card["id"] for card in model["hand"]}, own_cards(view))
            self.assertEqual(len(model["hand"]), mine["hand"])
            for seat in model["seats"]:
                self.assertEqual(set(seat), SEAT_KEYS)
                self.assertEqual(seat["hand"], next(p["hand"] for p in view["seats"] if p["id"] == seat["id"]))
                self.assertEqual(seat["marks"], [])
                # the same equipment: the model shows it in the order of the slots, the table as it was put on
                self.assertEqual({card["id"] for card in seat["equips"]},
                                 set(next(p["equips"] for p in view["seats"] if p["id"] == seat["id"])))
                self.assertEqual([card["id"] for card in seat["judge"]],
                                 next(p["judge"] for p in view["seats"] if p["id"] == seat["id"]))

    def test_the_hand_is_sorted_by_suit_and_rank(self):
        for model in self.models():
            order = [(presenter.SUIT_ORDER[card["suit"]], card["point"], card["kind"], card["id"]) for card in model["hand"]]
            self.assertEqual(order, sorted(order))

    def test_the_equipment_is_in_the_order_of_the_slots(self):
        for model in self.models():
            for seat in model["seats"]:
                slots = [presenter.EQUIP_SLOTS.index(card["subtype"]) for card in seat["equips"]]
                self.assertEqual(slots, sorted(slots))
                self.assertEqual(len(set(slots)), len(slots))

    def test_the_slots_of_a_seat_are_its_equipment_in_the_order_of_the_slots(self):
        seen = 0
        for model in self.models():
            for seat in model["seats"]:
                self.assertEqual([slot["id"] for slot in seat["slots"]], list(presenter.EQUIP_SLOTS))
                self.assertEqual([slot["name"] for slot in seat["slots"]], ["武器", "防具", "+1 马", "-1 马"])
                self.assertEqual([slot["card"]["id"] for slot in seat["slots"] if slot["card"]],
                                 [card["id"] for card in seat["equips"]])
                seen += len(seat["equips"])
        self.assertGreater(seen, 0)

    def test_the_seats_are_in_seat_order_and_counted_from_me(self):
        for model in self.models():
            self.assertEqual([seat["index"] for seat in model["seats"]], list(range(5)))
            self.assertEqual(sorted(seat["order"] for seat in model["seats"]), list(range(5)))
            self.assertEqual([seat["order"] for seat in model["seats"] if seat["me"]], [0])
            self.assertEqual([seat["id"] for seat in model["seats"] if seat["me"]], [seat["id"] for seat in model["seats"] if seat["id"] == model["me"]])
            alive = {seat["id"] for seat in model["seats"] if seat["alive"]}
            current = [seat["id"] for seat in model["seats"] if seat["current"]]
            self.assertEqual(current, [model["current"]] if model["current"] in alive else [])

    def test_the_play_phase_counts_what_each_card_of_the_hand_can_do(self):
        plays = 0
        for model, request, _ in self.stops:
            if request is None or request.kind != PLAY:
                for card in model["hand"]:
                    self.assertEqual((card["usable"], card["n_actions"]), (False, 0))
                continue
            plays += 1
            counted = {}
            for action in request.actions:
                for card_id in ([action["card"]] if action["card"] else []) + list(action["cost"]):
                    counted[card_id] = counted.get(card_id, 0) + 1
            self.assertEqual({card["id"]: card["n_actions"] for card in model["hand"] if card["n_actions"]}, counted)
            for card in model["hand"]:
                self.assertEqual(card["usable"], card["n_actions"] > 0)
                self.assertIsNone(card["option"])
            self.assertEqual([action["id"] for action in model["request"]["actions"]],
                             [action["id"] for action in request.actions])
            for action, raw in zip(model["request"]["actions"], request.actions):
                self.assertEqual((action["label"], action["skill"], action["targets"], action["choice"]),
                                 (raw["label"], raw["skill"], raw["targets"], raw["choice"]))
                self.assertEqual([card["id"] for card in action["cost"]], raw["cost"])
                self.assertEqual((action["card"] or {}).get("id"), raw["card"])
                self.assertEqual(len(action["target_names"]), len(raw["targets"]))
        self.assertEqual(plays, 29)

    def test_a_prompt_points_at_the_cards_that_answer_it(self):
        asked_for_a_flash = 0
        prompts = 0
        for model, request, _ in self.stops:
            if request is None or request.kind != PROMPT:
                continue
            prompts += 1
            pointing = {card["id"]: card["option"] for card in model["hand"] if card["option"]}
            offered = {option["card"]: option["id"] for option in request.options if option["card"]}
            self.assertEqual(pointing, {card_id: option for card_id, option in offered.items()
                                        if card_id in {card["id"] for card in model["hand"]}})
            for card in model["hand"]:
                self.assertEqual(card["option"] is None, card["id"] not in offered)
                self.assertEqual((card["usable"], card["n_actions"]), (False, 0))
            self.assertEqual([(option["id"], option["label"], option["category"], (option["card"] or {}).get("id"))
                              for option in model["request"]["options"]],
                             [(option["id"], option["label"], option["category"], option["card"]) for option in request.options])
            asked_for_a_flash += request.prompt == "flash" and bool(pointing)
        self.assertEqual((prompts, asked_for_a_flash), (19, 5))

    def test_the_stage_holds_the_last_action_that_was_shown(self):
        pauses = shown = 0
        last = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False, "name": None}
        for model, request, _ in self.stops:
            if request is None:
                break
            if request.kind != PRESENT:
                self.assertFalse(presenter.is_pause(model))
            else:
                pauses += 1
                self.assertTrue(presenter.is_pause(model))
                self.assertEqual(model["request"]["ms"], request.ms)
                cue = request.present
                if cue is not None:                      # a pause that shows nothing in particular leaves the stage as it is
                    shown += 1
                    stage = model["stage"]
                    self.assertEqual(set(stage), {"kind", "text", "actor", "cards", "targets", "damage", "name"})
                    self.assertEqual((stage["kind"], stage["text"], stage["actor"], stage["name"]),
                                     (cue["event"], cue["label"] or "", cue["actor"], cue["name"]))
                    self.assertEqual([card["id"] for card in stage["cards"]], cue["cards"])
                    self.assertEqual(stage["targets"], cue["targets"])
                    self.assertEqual(stage["damage"], cue["event"] == "damage")
                    last = stage
            self.assertEqual(model["stage"], last)
        self.assertEqual((pauses, shown), (268, 208))

    def test_the_words_of_the_model(self):
        for model in self.models():
            self.assertEqual((model["mode_name"], model["difficulty_name"], model["identities"]),
                             ("尔虞我诈：五人身份局", "中等", True))
            self.assertIn(model["phase_name"], ("准备阶段", "判定阶段", "摸牌阶段", "出牌阶段", "弃牌阶段", "结束阶段"))
            self.assertIsInstance(model["table"]["deck"], int)
            self.assertEqual(model["table"]["discard_count"] >= 1, model["table"]["discard_top"] is not None)
            self.assertEqual(me(model)["role_name"], "反贼")
            self.assertEqual({seat["role_name"] for seat in model["seats"] if seat["role"] == "lord"}, {"主公"})
            for seat in model["seats"]:
                self.assertEqual(seat["role_name"] is None, seat["role"] is None)

    def test_what_waits_for_the_person_and_what_does_not(self):
        seen = set()
        for model, request, _ in self.stops:
            self.assertFalse(presenter.spectating(model))
            if request is None:
                self.assertTrue(presenter.is_over(model))
                self.assertFalse(presenter.waits_for_person(model))
                self.assertFalse(presenter.is_pause(model))
                continue
            seen.add(request.kind)
            self.assertFalse(presenter.is_over(model))
            self.assertEqual(presenter.waits_for_person(model), request.kind in (PLAY, PROMPT))
            self.assertEqual(presenter.is_pause(model), request.kind == PRESENT)
        self.assertEqual(seen, {PLAY, PROMPT, PRESENT})

    def test_the_end_is_said_in_words(self):
        last = self.models()[-1]
        self.assertIsNone(last["request"])
        self.assertEqual(last["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal",
                                          "turns": 36, "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})
        self.assertFalse(me(last)["alive"])

    def test_spectating_is_told_apart(self):
        spectate = sample_views.build(self.theme)["spectate"]
        self.assertTrue(presenter.spectating(spectate))
        self.assertFalse(presenter.waits_for_person(spectate))
        self.assertFalse(presenter.is_pause(spectate))
        self.assertFalse(presenter.is_over(spectate))


class ResultViewTests(unittest.TestCase):

    def test_how_the_game_ended_is_said_in_words(self):
        theme = Theme.load()
        for outcome, headline, tally in (("win", "你赢了", "胜"), ("loss", "你输了", "负"), ("draw", "平局", "平"),
                                         ("unfinished", "这一局没有打完", "未分胜负")):
            result = presenter.result_view({"outcome": outcome, "result": "lord_side_win", "end_reason": "normal",
                                            "turns": 7}, theme)
            self.assertEqual(result, {"outcome": outcome, "result": "lord_side_win", "end_reason": "normal", "turns": 7,
                                      "outcome_name": tally, "title": headline, "text": "主公和忠臣赢了"})
        resigned = presenter.result_view({"outcome": "loss", "result": "player_side_loss", "end_reason": "resigned",
                                          "turns": 3}, theme)
        self.assertEqual((resigned["title"], resigned["text"]), ("你输了", "你认输了。"))
        left = presenter.result_view({"outcome": "unfinished", "result": "unfinished", "end_reason": "exit_to_menu",
                                      "turns": 3}, theme)
        self.assertEqual((left["title"], left["text"]), ("这一局没有打完", "你中途离开了这一局。"))
        duel = presenter.result_view({"outcome": "win", "result": "player_side_win", "end_reason": "normal",
                                      "turns": 9}, theme)
        self.assertEqual((duel["title"], duel["text"]), ("你赢了", ""))
        self.assertEqual(json.loads(json.dumps(resigned)), resigned)


class SampleTests(unittest.TestCase):
    """The files of ``tests/shark_views/`` are what the code gives now."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.made = sample_views.build(cls.theme)

    def test_the_samples_are_the_ones_the_code_gives(self):
        files = sample_views.stored()
        self.assertEqual(sorted(files), sorted(sample_views.NAMES))
        for name in sample_views.NAMES:
            self.assertEqual(files[name], self.made[name],
                             f"{name}.json is not what the code gives; python -m tests.sample_views --write writes it again")
        self.assertEqual(sorted(path.stem for path in sample_views.VIEWS.glob("*.json")), sorted(sample_views.NAMES))

    def test_the_samples_show_what_their_names_say(self):
        made = self.made
        self.assertEqual(made["setup"], setup_form(self.theme))
        opening = made["opening"]
        self.assertEqual((opening["request"]["kind"], opening["turn"], opening["stage"]["kind"]), (PRESENT, 1, "play"))
        self.assertEqual(len(opening["log"]), 4)
        play = made["play"]
        self.assertEqual((play["request"]["kind"], play["phase"], play["current"]), (PLAY, "play", HUMAN))
        self.assertTrue(play["stage"]["cards"])
        self.assertGreaterEqual(sum(len(seat["equips"]) for seat in play["seats"]), 3)
        self.assertTrue(play["hand"] and all(card["usable"] for card in play["hand"]))
        prompt = made["prompt"]
        self.assertEqual((prompt["request"]["kind"], prompt["request"]["prompt"], prompt["stage"]["kind"]),
                         (PROMPT, "flash", "play"))
        self.assertGreaterEqual(len(prompt["hand"]), 1)
        self.assertTrue(all(card["option"] for card in prompt["hand"]))
        discard = made["discard"]
        self.assertEqual((discard["request"]["prompt"], discard["current"], discard["phase"]), ("discard", HUMAN, "discard"))
        self.assertEqual(len(discard["request"]["options"]), 6)
        self.assertTrue(all(card["option"] for card in discard["hand"]))
        spectate = made["spectate"]
        self.assertEqual((spectate["request"]["kind"], me(spectate)["alive"], spectate["result"]), (SPECTATE, False, None))
        result = made["result"]
        self.assertIsNone(result["request"])
        self.assertEqual((result["result"]["outcome"], result["result"]["title"], result["result"]["turns"]),
                         ("loss", "你输了", 51))
        self.assertTrue(result["log"])

    def test_every_sample_is_a_model_a_json_file_can_carry(self):
        for name in sample_views.NAMES:
            model = self.made[name]
            self.assertEqual(json.loads(presenter.dump(model)), model, name)
        for name in ("opening", "play", "prompt", "discard", "spectate", "result"):
            self.assertEqual(set(self.made[name]), MODEL_KEYS, name)
        for name in ("play", "prompt", "discard"):
            self.assertTrue(presenter.waits_for_person(self.made[name]), name)


def region_of(model: dict) -> list:
    """The region of skills of a plan as (id, kind, on, active, option, hint)."""
    return [(entry["id"], entry["kind"], entry["on"], entry["active"], entry["option"], entry["hint"])
            for entry in presenter.plan(model, presenter.Choice())["skills"]]


def card(model: dict, name: str, suit: str | None = None, rank=None) -> dict:
    """The card of the hand named ``name`` (of the suit ``suit``, of the rank ``rank``)."""
    found = [item for item in model["hand"] if item["name"] == name and (suit is None or item["suit"] == suit)
             and (rank is None or item["rank"] == rank)]
    assert found, f"no {name} {suit} {rank} in the hand"
    return found[0]


def label(item: dict) -> str:
    """A card of the hand as the tests name it: its name, the sign of its suit and its rank (决斗♣A)."""
    sign = {"spades": "♠", "hearts": "♥", "clubs": "♣", "diamonds": "♦"}.get(item["suit"], "")
    return f"{item['name']}{sign}{item['rank']}"


def only_by_skill(model: dict) -> list:
    """The cards of the hand that nothing can be done with but by a skill that uses the card alone."""
    return [item for item in model["hand"]
            if (own := [action for action in model["request"]["actions"] if item["id"] in presenter.cards_of(action)
                        and len(presenter.cards_of(action)) == 1]) and all(action["skill"] for action in own)]


def said(model: dict, choice) -> tuple:
    """What the plan says, as the tests compare it: the sentence; the skills whose button is lit; what is chosen (the
    cards down by name, the skill and whether by its button, the seats, the answers of a prompt that are down and the
    one the page put down itself); the cards that can be clicked and those that are dim; the seats that can be clicked
    and those that are chosen; what 使用 answers; the buttons on the line (id, text, whether it carries a picture)."""
    plan = presenter.plan(model, choice)
    names = {item["id"]: label(item) for item in model["hand"]}
    return (plan["context"], tuple(entry["id"] for entry in plan["skills"] if entry["active"]),
            (tuple(names[card_id] for card_id in choice.cards), choice.skill, choice.by_skill, tuple(choice.targets),
             tuple(choice.chosen), choice.default),
            tuple(names[card_id] for card_id in plan["clickable"]), tuple(names[card_id] for card_id in plan["dim"]),
            tuple(plan["targetable"]), tuple(plan["targeted"]), plan["answer"],
            tuple((button["id"], button["text"], bool(button["card"])) for button in plan["buttons"]))


SAME = "same"
"""In a walk: the step changed nothing, the plan says what it said before."""


def S(context: str, active=(), cards=(), skill=None, by=False, targets=(), options=(), default=None, clickable=(), dim=(),
      targetable=(), targeted=(), answer=None, buttons=()) -> tuple:
    """What ``said`` comes to, written in words: ``active`` the skill whose button is lit; ``cards`` those down, and
    ``skill`` with ``by`` (chosen by its button); ``targets`` the seats chosen; ``options`` and ``default`` for a
    prompt; ``answer`` what the key that confirms answers now."""
    return (context, (active,) if isinstance(active, str) else tuple(active),
            (tuple(cards), skill, by, tuple(targets), tuple(options), default), tuple(clickable), tuple(dim),
            tuple(targetable), tuple(targeted), answer, tuple(buttons))


def A(action_id: str) -> dict:
    """What 使用 answers in the play phase."""
    return {"type": "action", "id": action_id}


def K(ids) -> dict:
    """What a key answers in a prompt: the answers chosen, or the one that declines it."""
    return {"type": "choice", "ids": list(ids)}


def shown(plan: dict) -> list:
    """The buttons on the line of a plan as (id, text, checked)."""
    return [(entry["id"], entry["text"], entry["checked"]) for entry in plan["buttons"]]


DUEL = dict(mode="duel", difficulty="medium", seed=DUEL_SEED)
FIVE = dict(mode="five_player_identity", difficulty="medium", seed=DUEL_SEED)


class ChoiceTests(unittest.TestCase):
    """What comes of what the player clicks: a card of the hand, a seat, a skill's button, a button on the line, and
    the keys that confirm and cancel (``presenter.Choice`` and ``presenter.plan``).  Every model is a real stop of a
    game from a fixed seed, except where one is made up to have a shape the games at hand do not come to.  A walk is a
    list of steps -- what was clicked (``m`` is the model, ``c`` the choice), what it returned and what the plan said
    then (``S``; ``SAME`` when the step before said it) -- written from what the presenter gave when the test was made.

    The stops of the five-player games that are the lord's name that seat by choice (``identity="lord"``); the others
    leave the seat to the seed.
    """

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.made = sample_views.build(cls.theme)
        cls.guanyu = first_stop(dict(DUEL, hero="guanyu"), PLAY)
        cls.ganning = first_stop(dict(DUEL, hero="ganning"), PLAY)
        cls.liubei = first_stop(dict(DUEL, hero="liubei"), PLAY)
        cls.sunquan = first_stop(dict(DUEL, hero="sunquan"), PLAY)
        cls.guanxing = first_stop(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing")
        cls.tuxi_targets = first_stop(dict(DUEL, hero="zhangliao"), PROMPT, "tuxi_targets")
        cls.guanyu_spear = first_stop(dict(DUEL, hero="guanyu"), PLAY, where=lambda model: any(
            action["skill"] == "serpent_spear" for action in model["request"]["actions"]))
        cls.ganning_only = first_stop(dict(DUEL, hero="ganning"), PLAY, where=only_by_skill)
        cls.guanyu_only = first_stop(dict(DUEL, hero="guanyu"), PLAY, where=only_by_skill)
        cls.diaochan = first_stop(dict(FIVE, hero="diaochan", identity="lord"), PLAY)
        cls.caocao_flash = first_stop(dict(FIVE, hero="caocao", identity="lord"), PROMPT, "flash", lambda model: any(
            option["id"] == "hujia" for option in model["request"]["options"]))
        cls.zhenji_flash = first_stop(dict(FIVE, hero="zhenji", identity="lord"), PROMPT, "flash", lambda model: any(
            option["id"].startswith("qingguo:") for option in model["request"]["options"]))
        cls.zhangfei = first_stop(dict(FIVE, hero="zhangfei", identity="lord"), PLAY)
        cls.liubei_lord = first_stop(dict(FIVE, hero="liubei", identity="lord"), PLAY)
        cls.liubei_rebel = first_stop(dict(FIVE, hero="liubei", identity="rebel"), PLAY)
        cls.sunquan_lord = first_stop(dict(FIVE, hero="sunquan", identity="lord"), PLAY)
        cls.zhugeliang_play = first_stop(dict(DUEL, hero="zhugeliang"), PLAY)
        cls.guanxing_order = first_stop(dict(DUEL, hero="zhugeliang"), PROMPT, "guanxing_order")
        cls.jianxiong = first_stop(dict(FIVE, hero="caocao", identity="lord"), PROMPT, "jianxiong")
        cls.zhiheng_cards = first_stop(dict(DUEL, hero="sunquan"), PROMPT, "zhiheng_cards")

    def walk(self, model: dict, steps) -> presenter.Choice:
        """Do each step on a choice in step with ``model``, and hold the plan to what it said when the test was
        made."""
        choice = presenter.Choice()
        choice.sync(model)
        before = None
        for do, returned, plan in steps:
            with self.subTest(step=do):
                self.assertEqual(do(model, choice), returned)
                if plan is not SAME:
                    self.assertEqual(said(model, choice), plan)
                    before = plan
                else:
                    self.assertEqual(said(model, choice), before)
        return choice

    def test_in_the_play_phase_a_card_is_clicked_then_its_seat_then_使用(self):
        """A card of the hand is clicked, then the seat it is for, then 使用: the play phase of the sample."""
        self.made_play = self.made["play"]   # its 杀 can be for ['AI1']
        self.walk(self.made_play, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"])),
            # a card that is for a seat
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♦6"], clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"],
               targetable=["AI1"])),
            # a seat it cannot be for
            (lambda m, c: presenter.click_seat(m, c, "nobody"),
             None,
             SAME),
            # a card that is not in the hand: nothing
            (lambda m, c: presenter.click_card(m, c, "card:nowhere"),
             None,
             SAME),
            # the seat it can be for
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("已选【杀】→ 黄盖", cards=["杀♦6"], targets=["AI1"],
               clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"], targetable=["AI1"], targeted=["AI1"],
               answer=A("play:kill:card:diamonds_6_standard_2:AI1"))),
            # the seat clicked again: let go
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♦6"], clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"],
               targetable=["AI1"])),
            # the card clicked again: it comes up
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"])),
            # a card that needs no seat
            (lambda m, c: presenter.click_card(m, c, card(m, "桃园结义")["id"]),
             None,
             S("已选【桃园结义】：点「使用」", cards=["桃园结义♥A"], clickable=["闪电♠A", "乐不思蜀♠6", "桃园结义♥A", "闪电♥Q", "杀♦6"],
               answer=A("play:peach_garden:card:hearts_A_standard_1"))),
        ])

    def test_a_skill_that_takes_a_card_is_chosen_by_its_button_then_a_card_then_a_seat(self):
        """A skill that takes a card (甘宁: 奇袭) is chosen by its button; then a card of the hand, then the
            seat, then 使用."""
        self.walk(self.ganning, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
            # the button of 奇袭: its cards can be clicked, the others are dim
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["决斗♠A", "雌雄双股剑♠2", "决斗♣A"],
               dim=["爪黄飞电♥K", "杀♦6"])),
            # a dim card: nothing
            (lambda m, c: presenter.click_card(m, c, card(m, "爪黄飞电")["id"]),
             None,
             SAME),
            # a black card
            (lambda m, c: presenter.click_card(m, c, card(m, "决斗", "clubs")["id"]),
             None,
             S("【奇袭】已选【决斗】：点要指定的角色", active="qixi", cards=["决斗♣A"], skill="qixi", by=True,
               clickable=["决斗♠A", "雌雄双股剑♠2", "决斗♣A"], dim=["爪黄飞电♥K", "杀♦6"], targetable=["AI1"])),
            # my own seat is not one it can be for
            (lambda m, c: presenter.click_seat(m, c, "P1"),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【奇袭】已选【决斗】→ 黄盖", active="qixi", cards=["决斗♣A"], skill="qixi", by=True, targets=["AI1"],
               clickable=["决斗♠A", "雌雄双股剑♠2", "决斗♣A"], dim=["爪黄飞电♥K", "杀♦6"], targetable=["AI1"],
               targeted=["AI1"], answer=A("skill:qixi:card:clubs_A_standard_2:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:qixi:card:clubs_A_standard_2:AI1"),
             SAME),
            # the card clicked again: it comes up, the skill stays (it was chosen by its button)
            (lambda m, c: presenter.click_card(m, c, card(m, "决斗", "clubs")["id"]),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["决斗♠A", "雌雄双股剑♠2", "决斗♣A"],
               dim=["爪黄飞电♥K", "杀♦6"])),
            # the button clicked again: the skill comes up
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
        ])

    def test_a_card_is_what_it_is_and_the_skill_button_takes_over_from_it(self):
        """With no skill chosen a card is what it is by itself (a 杀 is a 杀, not 奇袭); the skill's button
            takes over from what was chosen, and 取消 puts everything back."""
        self.walk(self.ganning, [
            # a card in the plain way: its own use, not the skill's
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♦6"], clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"],
               targetable=["AI1"])),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("已选【杀】→ 黄盖", cards=["杀♦6"], targets=["AI1"],
               clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"], targetable=["AI1"], targeted=["AI1"],
               answer=A("play:kill:card:diamonds_6_standard_2:AI1"))),
            # the skill's button takes over from what the card chose
            (lambda m, c: presenter.click_skill(m, c, "qixi"),
             None,
             S("【奇袭】点一张手牌，再点要指定的角色", active="qixi", skill="qixi", by=True, clickable=["决斗♠A", "雌雄双股剑♠2", "决斗♣A"],
               dim=["爪黄飞电♥K", "杀♦6"])),
            # 取消 puts everything back
            (lambda m, c: presenter.cancel(m, c),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
        ])

    def test_a_card_that_only_a_skill_can_use_leads_into_that_skill(self):
        """A card nothing can be done with but by one skill leads into that skill when it is clicked: the
            skill's button is lit and the sentence names the skill, and the hand stays as it was."""
        self.walk(self.ganning_only, [
            # only the 杀 can be clicked: 奇袭 alone can use it
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["杀♣5"], dim=["桃♥3", "闪♦J"])),
            # it is clicked: 奇袭 is what it is used by, its button is lit, the hand is as it was
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("【奇袭】已选【杀】：点要指定的角色", active="qixi", cards=["杀♣5"], skill="qixi", clickable=["杀♣5"],
               dim=["桃♥3", "闪♦J"], targetable=["AI1"])),
            # clicked again: it comes up and the skill is left
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["杀♣5"], dim=["桃♥3", "闪♦J"])),
        ])

    def test_another_card_clicked_leaves_the_skill_a_card_led_into(self):
        """While a skill a card led into stands, another card that is something by itself is what it is:
            the skill is left."""
        self.walk(self.guanyu_only, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["桃♥3", "杀♥J", "闪♦J"])),
            # a red 桃 at full vigour: only 武圣 can use it
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("【武圣】已选【桃】：点要指定的角色", active="wusheng", cards=["桃♥3"], skill="wusheng",
               clickable=["桃♥3", "杀♥J", "闪♦J"], targetable=["AI1"])),
            # 使用 before a seat: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【武圣】已选【桃】→ 黄盖", active="wusheng", cards=["桃♥3"], skill="wusheng", targets=["AI1"],
               clickable=["桃♥3", "杀♥J", "闪♦J"], targetable=["AI1"], targeted=["AI1"],
               answer=A("skill:wusheng:card:hearts_3_standard_1:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:wusheng:card:hearts_3_standard_1:AI1"),
             SAME),
            # another card, one that is something by itself: the skill is left
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             S("已选【杀】：点要指定的角色", cards=["杀♥J"], clickable=["桃♥3", "杀♥J", "闪♦J"], targetable=["AI1"])),
        ])

    def test_a_skill_with_nothing_left_to_choose_is_played_at_once_and_leaves_nothing_chosen(self):
        """制衡 needs nothing more to be chosen: its button plays it at once and nothing stays chosen; a tag
            has no button to press."""
        self.walk(self.sunquan, [
            # nothing chosen yet: 制衡 is on
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
            # 制衡 has nothing left to choose: it is played at once
            (lambda m, c: presenter.click_skill(m, c, "zhiheng"),
             A("skill:zhiheng:choose"),
             SAME),
            # 救援 is a tag: there is no button to press
            (lambda m, c: presenter.click_skill(m, c, "jiuyuan"),
             None,
             SAME),
            # no such skill
            (lambda m, c: presenter.click_skill(m, c, "nowhere"),
             None,
             SAME),
        ])

    def test_a_skill_that_takes_no_card_asks_for_its_seat(self):
        """仁德 takes no card: its button makes the seats it can be for clickable, and nothing else until
            取消."""
        self.walk(self.liubei, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
            # 仁德 takes a seat and no card: no card can be clicked
            (lambda m, c: presenter.click_skill(m, c, "rende"),
             None,
             S("【仁德】点要指定的角色", active="rende", skill="rende", by=True, targetable=["AI1"])),
            # a card: nothing
            (lambda m, c: presenter.click_card(m, c, card(m, "杀")["id"]),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【仁德】→ 黄盖", active="rende", skill="rende", by=True, targets=["AI1"], targetable=["AI1"],
               targeted=["AI1"], answer=A("skill:rende:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:rende:AI1"),
             SAME),
            # the button clicked again: it comes up
            (lambda m, c: presenter.click_skill(m, c, "rende"),
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["决斗♠A", "雌雄双股剑♠2", "爪黄飞电♥K", "决斗♣A", "杀♦6"])),
        ])

    def test_离间_takes_a_card_and_two_seats(self):
        """离间 takes a card and two seats: the seats can be clicked once the card is down, and 使用 waits for
            both."""
        self.walk(self.diaochan, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"])),
            # the button of 离间
            (lambda m, c: presenter.click_skill(m, c, "lijian"),
             None,
             S("【离间】点一张手牌，再点两名角色", active="lijian", skill="lijian", by=True,
               clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"])),
            # a card
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]),
             None,
             S("【离间】已选【闪】：点两名角色", active="lijian", cards=["闪♦J"], skill="lijian", by=True,
               clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"],
               targetable=["AI1", "AI3", "AI2", "AI4"])),
            # 使用 before two seats: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the first seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【离间】已选【闪】→ 吕蒙：再点一名角色", active="lijian", cards=["闪♦J"], skill="lijian", by=True, targets=["AI1"],
               clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI1"])),
            # the second seat
            (lambda m, c: presenter.click_seat(m, c, "AI3"),
             None,
             S("【离间】已选【闪】→ 吕蒙、甘宁", active="lijian", cards=["闪♦J"], skill="lijian", by=True,
               targets=["AI1", "AI3"], clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI1", "AI3"],
               answer=A("skill:lijian:card:diamonds_J_standard_2:AI1:AI3"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:lijian:card:diamonds_J_standard_2:AI1:AI3"),
             SAME),
            # the first seat clicked again: let go
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【离间】已选【闪】→ 甘宁：再点一名角色", active="lijian", cards=["闪♦J"], skill="lijian", by=True, targets=["AI3"],
               clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI3"])),
            # another seat in its place
            (lambda m, c: presenter.click_seat(m, c, "AI2"),
             None,
             S("【离间】已选【闪】→ 甘宁、张飞", active="lijian", cards=["闪♦J"], skill="lijian", by=True,
               targets=["AI3", "AI2"], clickable=["无懈可击♠J", "顺手牵羊♠J", "南蛮入侵♠K", "过河拆桥♥Q", "顺手牵羊♦4", "闪♦J"],
               targetable=["AI1", "AI3", "AI2", "AI4"], targeted=["AI3", "AI2"],
               answer=A("skill:lijian:card:diamonds_J_standard_2:AI3:AI2"))),
            # what 使用 answers then
            (lambda m, c: presenter.use(m, c),
             A("skill:lijian:card:diamonds_J_standard_2:AI3:AI2"),
             SAME),
        ])

    def test_the_skill_of_a_weapon_takes_two_cards_as_one(self):
        """丈八蛇矛 takes two cards of the hand as one 杀: both are clicked before the seat."""
        self.walk(self.guanyu_spear, [
            # nothing chosen yet
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", clickable=["桃♥3", "无中生有♥8", "杀♣J"])),
            # the button of the weapon's skill
            (lambda m, c: presenter.click_skill(m, c, "serpent_spear"),
             None,
             S("【丈八蛇矛】点两张手牌，再点要指定的角色", active="serpent_spear", skill="serpent_spear", by=True,
               clickable=["桃♥3", "无中生有♥8", "杀♣J"])),
            # one card
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("【丈八蛇矛】已选【桃】：再点一张手牌和它一起用", active="serpent_spear", cards=["桃♥3"], skill="serpent_spear", by=True,
               clickable=["桃♥3", "无中生有♥8", "杀♣J"])),
            # a seat before the second card: nothing
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             SAME),
            # the second card joins the first
            (lambda m, c: presenter.click_card(m, c, card(m, "无中生有")["id"]),
             None,
             S("【丈八蛇矛】已选【桃】【无中生有】：点要指定的角色", active="serpent_spear", cards=["桃♥3", "无中生有♥8"],
               skill="serpent_spear", by=True, clickable=["桃♥3", "无中生有♥8", "杀♣J"], targetable=["AI1"])),
            # 使用 before the seat: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # the seat
            (lambda m, c: presenter.click_seat(m, c, "AI1"),
             None,
             S("【丈八蛇矛】已选【桃】【无中生有】→ 黄盖", active="serpent_spear", cards=["桃♥3", "无中生有♥8"], skill="serpent_spear",
               by=True, targets=["AI1"], clickable=["桃♥3", "无中生有♥8", "杀♣J"], targetable=["AI1"],
               targeted=["AI1"],
               answer=A("skill:serpent_spear:card:hearts_3_standard_1:card:hearts_8_standard_2:AI1"))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             A("skill:serpent_spear:card:hearts_3_standard_1:card:hearts_8_standard_2:AI1"),
             SAME),
            # one of the two cards clicked again: it comes up, the weapon's skill stays
            (lambda m, c: presenter.click_card(m, c, card(m, "桃")["id"]),
             None,
             S("【丈八蛇矛】已选【无中生有】：再点一张手牌和它一起用", active="serpent_spear", cards=["无中生有♥8"], skill="serpent_spear",
               by=True, clickable=["桃♥3", "无中生有♥8", "杀♣J"])),
        ])

    def test_a_prompt_that_asks_whether_to_use_a_skill_is_answered_by_the_skill_button(self):
        """观星 asks whether it is used: the yes starts down, the skill's button takes it up and puts it
            down, 使用 answers it and 取消 declines."""
        self.walk(self.guanxing, [
            # nothing chosen on purpose: the yes is down, and no button stands on the line
            (lambda m, c: None,
             None,
             S("观星　可查看牌堆顶至多五张牌，并选择牌堆顶顺序。", active="guanxing", options=["yes"], default="yes", answer=K(["yes"]))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             K(["yes"]),
             SAME),
            # the button of 观星: the yes comes up
            (lambda m, c: presenter.click_skill(m, c, "guanxing"),
             None,
             S("观星　可查看牌堆顶至多五张牌，并选择牌堆顶顺序。", active="guanxing")),
            # 使用 now: nothing
            (lambda m, c: presenter.use(m, c),
             None,
             SAME),
            # 取消 declines
            (lambda m, c: presenter.cancel(m, c),
             K(["pass"]),
             SAME),
            # the button again: the yes goes down, no longer the page's own choice
            (lambda m, c: presenter.click_skill(m, c, "guanxing"),
             None,
             S("观星　可查看牌堆顶至多五张牌，并选择牌堆顶顺序。", active="guanxing", options=["yes"], answer=K(["yes"]))),
            # 使用 answers
            (lambda m, c: presenter.use(m, c),
             K(["yes"]),
             SAME),
        ])

    def test_an_answer_of_a_prompt_that_is_a_skill_is_chosen_by_the_skill_button(self):
        """曹操 is asked for 闪: 发动护驾 is an answer of the prompt, and the skill's button is the way to choose
            it."""
        self.walk(self.caocao_flash, [
            # asked for 闪: 护驾 is on and lit, and its answer is no button on the line
            (lambda m, c: None,
             None,
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", clickable=["闪♦J"])),
            # the button of 护驾
            (lambda m, c: presenter.click_skill(m, c, "hujia"),
             None,
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", options=["hujia"], clickable=["闪♦J"],
               answer=K(["hujia"]))),
            # what 使用 answers
            (lambda m, c: presenter.use(m, c),
             K(["hujia"]),
             SAME),
            # the button again: the answer comes up
            (lambda m, c: presenter.click_skill(m, c, "hujia"),
             None,
             S("闪响应　曹操需要为【杀】打出第1张【闪】。", active="hujia", clickable=["闪♦J"])),
            # 奸雄 is off: its button does nothing
            (lambda m, c: presenter.click_skill(m, c, "jianxiong"),
             None,
             SAME),
        ])

    def test_when_a_skills_answers_are_cards_of_the_hand_they_are_clicked_in_the_hand(self):
        """甄姬 is asked for 闪 with a black card in her hand: 倾国 is lit, and its cards are clicked in the
            hand."""
        self.walk(self.zhenji_flash, [
            # 倾国 is lit: its answers are cards of the hand
            (lambda m, c: None,
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", clickable=["借刀杀人♣Q", "闪♦5"])),
            # its button does nothing: the cards are clicked in the hand
            (lambda m, c: presenter.click_skill(m, c, "qingguo"),
             None,
             SAME),
            # a black card, as a 闪 by 倾国
            (lambda m, c: presenter.click_card(m, c, card(m, "借刀杀人")["id"]),
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", options=["qingguo:card:clubs_Q_standard_1"],
               clickable=["借刀杀人♣Q", "闪♦5"], answer=K(["qingguo:card:clubs_Q_standard_1"]))),
            # the 闪 itself, in place of it
            (lambda m, c: presenter.click_card(m, c, card(m, "闪")["id"]),
             None,
             S("闪响应　甄姬需要为【杀】打出第1张【闪】。", active="qingguo", options=["flash:card:diamonds_5_standard_1"],
               clickable=["借刀杀人♣Q", "闪♦5"], answer=K(["flash:card:diamonds_5_standard_1"]))),
        ])

    def test_a_locked_skill_is_a_tag_and_a_lord_skill_is_one_while_I_am_not_the_lord(self):
        """The region has one entry for each skill of my hero, in the hero's order.  A skill that is always in effect
        is a tag; so is a lord skill while I am not the lord; any other is a button, on when it can be used now.
        Which skills are locked is the data's: the six whose text says so, and 咆哮, in which nothing is ever
        chosen."""
        locked = [skill for skill in hero_data.SKILLS if skill.locked]
        self.assertEqual([skill.name for skill in locked], ["咆哮", "空城", "马术", "奇才", "救援", "谦逊", "无双"])
        self.assertEqual([skill.skill_id for skill in locked if "锁定效果" not in skill.description],
                         ["zhangfei.paoxiao"])   # nothing in it is ever chosen
        self.assertTrue(all(skill_view(skill.skill_id, self.theme)["locked"] for skill in locked))
        self.assertFalse(any(skill_view(skill.skill_id, self.theme)["locked"] for skill in hero_data.SKILLS if not skill.locked))
        self.assertEqual([skill["locked"] for skill in hero_view("zhangfei", self.theme)["skills"]], [True])
        entry = presenter.plan(self.zhangfei, presenter.Choice())["skills"][0]
        self.assertEqual(entry,
                         {
                             "id": "paoxiao",
                             "name": "咆哮",
                             "text": "出牌阶段使用杀没有次数限制；距离、目标和其他限制不变。",
                             "lord": False,
                             "locked": True,
                             "kind": "tag",
                             "on": False,
                             "active": False,
                             "option": None,
                             "hint": "",
                             "tip": "【咆哮】出牌阶段使用杀没有次数限制；距离、目标和其他限制不变。"
                         })
        # 张飞: 咆哮 is always in effect, so a tag
        self.assertEqual(region_of(self.zhangfei), [("paoxiao", "tag", False, False, None, "")])
        # 刘备 as the lord: both are buttons and both are on
        self.assertEqual(region_of(self.liubei_lord),
                         [("rende", "button", True, False, None, "点要指定的角色"), ("jijiang", "button", True, False, None, "点要指定的角色")])
        # 刘备 as a rebel: 激将 is a tag there
        self.assertEqual(region_of(self.liubei_rebel),
                         [("rende", "button", True, False, None, "点要指定的角色"), ("jijiang", "tag", False, False, None, "")])
        # 孙权 as the lord: 救援 is locked, a tag even for the lord
        self.assertEqual(region_of(self.sunquan_lord),
                         [("zhiheng", "button", True, False, None, "制衡：选择要弃置的牌"), ("jiuyuan", "tag", False, False, None, "")])
        # 诸葛亮 in the play phase: 观星 is a button that is off (nothing to do with it there)
        self.assertEqual(region_of(self.zhugeliang_play),
                         [("guanxing", "button", False, False, None, ""), ("kongcheng", "tag", False, False, None, "")])
        # what 观星 goes on to ask: the button is lit and cannot be clicked
        self.assertEqual(region_of(self.guanxing_order),
                         [("guanxing", "button", False, True, None, ""), ("kongcheng", "tag", False, False, None, "")])
        # 奸雄's own prompt is answered by the card it takes: the button is lit and off
        self.assertEqual(region_of(self.jianxiong), [("jianxiong", "button", False, True, None, ""), ("hujia", "button", False, False, None, "")])
        # 制衡's own prompt: lit and off
        self.assertEqual(region_of(self.zhiheng_cards), [("zhiheng", "button", False, True, None, ""), ("jiuyuan", "tag", False, False, None, "")])

    def test_the_region_stands_while_nothing_is_asked_and_holds_the_skill_of_my_weapon(self):
        """While another seat plays, while the page watches and after the game the region is still there, every button
        off; the skill of a weapon I have equipped is in it after the hero's own, named as the card is."""
        self.assertEqual([region_of(self.made[name]) for name in ("opening", "spectate", "result")],
                         [
                             [("qixi", "button", False, False, None, "")],
                             [("qixi", "button", False, False, None, "")],
                             [("qixi", "button", False, False, None, "")]
                         ])
        region = presenter.plan(self.guanyu_spear, presenter.Choice())["skills"]
        weapon, held = region[1], me(self.guanyu_spear)["slots"][0]["card"]      # 丈八蛇矛, in the slot of the weapon
        self.assertEqual([entry["id"] for entry in region], ["wusheng", "serpent_spear"])
        self.assertEqual((held["name"], weapon["name"], weapon["text"] == held["text"], weapon["lord"], weapon["locked"], weapon["kind"]),
                         ("丈八蛇矛", "丈八蛇矛", True, False, False, "button"))
        self.assertEqual(weapon["tip"], "【丈八蛇矛】范围3；需要使用或打出【杀】时，可用两张手牌当一张【杀】。\n点两张手牌，再点要指定的角色")

    def test_what_is_written_beside_the_picture_of_a_card(self):
        """What is written beside the picture of a card among a prompt's answers: what is done with the card, without
        the card's own name where the label only repeats it; another card's name stays (武圣当【杀】)."""
        for label, name, words in [
               ("打出【闪】（diamonds:5）", "闪", "打出"),
               ("杀 clubs:10", "杀", ""),
               ("下一张牌堆顶：杀 clubs:3", "杀", "下一张牌堆顶"),
               ("武圣当【杀】（hearts:K）", "赤兔", "武圣当【杀】"),
               ("发动护驾", None, "发动护驾"),
               ("桃（hearts:3）", "桃", ""),
               ("弃置【八卦阵】", "八卦阵", "弃置"),
               ("使用【过河拆桥】（clubs:3）", "过河拆桥", "使用"),
               ("杀 clubs:10", None, ""),
               ("弃置手牌（杀 clubs:10）", "桃", "弃置手牌"),
               ("提供手牌【杀】（clubs:10）", "借刀杀人", "提供手牌【杀】"),
        ]:
            with self.subTest(label=label, card=name):
                self.assertEqual(option_words(label, {"name": name} if name else None), words)
        order = self.guanxing_order
        self.assertEqual([option["label"] for option in order["request"]["options"]], ["将剩余牌按原顺序置于牌堆底", "下一张牌堆顶：杀 diamonds:6", "下一张牌堆顶：闪 hearts:K"])
        self.assertEqual([(button["text"], bool(button["card"])) for button in presenter.plan(order, presenter.Choice())["buttons"]],
                         [("将剩余牌按原顺序置于牌堆底", False), ("下一张牌堆顶", True), ("下一张牌堆顶", True)])

    def test_two_cards_that_are_used_as_one_are_found_in_either_order(self):
        """``offers`` and ``cards_after`` on a request made up to have the shape -- 丈八蛇矛 using two cards as one --
        since the games at hand never come to one with a card to spare; and what the plan makes of it."""
        theme = self.theme
        flash, kill, peach = (card_view(f"card:{which}", theme) for which in
                              ("diamonds_2_standard_1", "clubs_3_standard_1", "hearts_4_standard_1"))
        spear = {"id": "skill:serpent_spear:card:c1:card:c2:AI1", "label": "丈八蛇矛：两张手牌当杀", "card": None,
                 "skill": "serpent_spear", "skill_name": "丈八蛇矛", "skill_text": "", "targets": ["AI1"],
                 "target_names": ["黄盖"], "cost": [dict(flash, id="card:c1"), dict(kill, id="card:c2")], "choice": None}
        model = {"me": "P1", "result": None, "identities": False,
                 "seats": [{"id": "P1", "me": True, "role": None, "hero": {"name": "我", "skills": []}, "slots": []},
                           {"id": "AI1", "me": False, "role": None, "hero": {"name": "黄盖", "skills": []}, "slots": []}],
                 "hand": [dict(item, id=card_id, usable=True) for card_id, item in
                          (("card:c1", flash), ("card:c2", kill), ("card:c3", peach))],
                 "request": {"id": 7, "kind": PLAY, "seat": "P1", "prompt": "", "title": "", "message": "", "min": 1,
                             "max": 1, "options": [], "actions": [spear]}}
        request = model["request"]
        self.assertEqual([presenter.offers(request, cards) for cards in (["card:c1", "card:c2"], ["card:c1"], ["card:c2", "card:c1"])],
                         [[spear], [], [spear]])               # the two in either order, never one alone
        self.assertEqual([presenter.cards_after(request, cards, "card:c3") for cards in ([], ["card:c1"], ["card:c1", "card:c2"])],
                         [["card:c3"], ["card:c3"], ["card:c3"]])   # a third card takes the place of the pair
        self.walk(model, [
            # nothing can be clicked by way of the skill: a card is nothing without the other, so all three are dim
            (lambda m, c: None,
             None,
             S("出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。", dim=["闪♦2", "过河拆桥♣3", "桃♥4"])),
        ])
    def test_a_prompt_is_answered_by_the_cards_of_its_hand_and_declined_by_取消(self):
        model, choice = self.made["prompt"], presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["context"], plan["word"], shown(plan), plan["useOn"], plan["decline"], plan["cancelOn"], plan["cancelTip"]),
                         ("闪响应　甘宁需要为【杀】打出第1张【闪】。", "使用", [], False, {"type": "choice", "ids": ["pass"]}, True, "放弃响应"))
        first, second = [card for card in model["hand"] if card["option"]][:2]
        self.assertIsNone(presenter.click_card(model, choice, first["id"]))
        self.assertEqual((choice.chosen, presenter.cards_down(model, choice), presenter.plan(model, choice)["answer"]),
                         ([first["option"]], [first["id"]], {"type": "choice", "ids": [first["option"]]}))
        presenter.click_card(model, choice, second["id"])                       # one answer: in place of the first
        self.assertEqual(choice.chosen, [second["option"]])
        self.assertIsNone(presenter.cancel(model, choice))                      # something was chosen: it is put back first
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["useOn"]), ([], False))
        self.assertEqual(presenter.cancel(model, choice), {"type": "choice", "ids": ["pass"]})
        # a prompt that takes several answers keeps what is down, in the order it went down
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=DUEL_SEED), presentation=True, pace=lambda kind: 1)
        transition, after = table.start(), 0
        while transition.request.kind != PLAY:
            after = game_view(table, self.theme, after=after)["seq"]
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        after = game_view(table, self.theme, after=after)["seq"]
        table.step(transition.request.id, {"type": "action", "id": "skill:zhiheng:choose"})
        model = game_view(table, self.theme, after=after)
        choice = presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((model["request"]["prompt"], model["request"]["min"], model["request"]["max"], plan["word"], shown(plan)),
                         ("zhiheng_cards", 1, 5, "弃置", []))                 # every answer is a card of the hand
        self.assertTrue(plan["context"].endswith("（可以多选：选好以后点「弃置」）"))
        self.assertEqual((plan["cancelOn"], plan["decline"]), (False, None))    # no way to decline the discard
        cards = [card for card in model["hand"] if card["option"]][:3]
        for card in cards:
            presenter.click_card(model, choice, card["id"])
        self.assertEqual((choice.chosen, presenter.use(model, choice)), ([card["option"] for card in cards], {"type": "choice", "ids": [card["option"] for card in cards]}))
        presenter.click_card(model, choice, cards[1]["id"])
        self.assertEqual(choice.chosen, [cards[0]["option"], cards[2]["option"]])
        self.assertIsNone(presenter.cancel(model, choice))
        self.assertEqual((choice.chosen, presenter.cancel(model, choice)), ([], None))
        self.assertEqual(presenter.cards_down(model, choice), [])
        discard = self.made["discard"]
        self.assertEqual((presenter.plan(discard, presenter.Choice())["word"], presenter.confirm_word(discard["request"])), ("弃置", "弃置"))

    def test_a_prompt_whose_answers_are_seats_is_answered_by_clicking_the_seats(self):
        model, choice = self.tuxi_targets, presenter.Choice()
        choice.sync(model)
        self.assertEqual([(option["id"], option["label"], option.get("seat")) for option in model["request"]["options"]], [("target:AI1", "黄盖", "AI1")])
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["context"], plan["word"], shown(plan), plan["targetable"], plan["useOn"], plan["cancelOn"]),
                         ("突袭　先选择一至两名目标，再依次随机取得其手牌。", "确定", [], ["AI1"], False, False))
        self.assertIsNone(presenter.click_seat(model, choice, "AI1"))
        plan = presenter.plan(model, choice)
        self.assertEqual((plan["targeted"], plan["answer"], plan["useTip"], plan["cancelOn"]), (["AI1"], {"type": "choice", "ids": ["target:AI1"]}, "黄盖", True))
        self.assertIsNone(presenter.click_seat(model, choice, "AI1"))              # clicked again: it comes up
        self.assertEqual(presenter.plan(model, choice)["answer"], None)
        self.assertIsNone(presenter.cancel(model, choice))                         # nothing to put back and no way to decline
        # a prompt whose answers are cards that are not in the hand, or words: buttons
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="zhugeliang", seed=DUEL_SEED), presentation=True, pace=lambda kind: 1)
        transition, after = table.start(), 0
        while transition.request.prompt != "guanxing":
            after = game_view(table, self.theme, after=after)["seq"]
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        table.step(transition.request.id, {"type": "choice", "ids": ["yes"]})
        model = game_view(table, self.theme, after=after)
        choice = presenter.Choice()
        choice.sync(model)
        plan = presenter.plan(model, choice)
        self.assertEqual((model["request"]["prompt"], plan["word"], plan["cancelOn"], choice.chosen), ("guanxing_order", "确定", False, []))
        self.assertEqual([(bool(entry["card"]), entry["checked"]) for entry in plan["buttons"]], [(False, False), (True, False), (True, False)])
        done = model["request"]["options"][0]
        self.assertEqual(shown(plan)[0], (done["id"], done["label"], False))
        self.assertEqual([(entry["text"], bool(entry["card"])) for entry in plan["buttons"][1:]], [("下一张牌堆顶", True)] * 2)   # what is done with the card: its own name is not written again
        presenter.click_button(model, choice, model["request"]["options"][1]["id"])
        self.assertEqual((choice.chosen, presenter.use(model, choice), choice.default),
                         ([model["request"]["options"][1]["id"]], {"type": "choice", "ids": [model["request"]["options"][1]["id"]]}, None))
        # more answers than the prompt takes: the one down longest gives way
        top = model["request"]["options"][1]["id"]
        request = dict(model["request"], options=[dict(option, id=f"{index}") for index, option in enumerate(model["request"]["options"])], max=2)
        model = dict(model, request=request)
        choice = presenter.Choice()
        choice.sync(model)
        self.assertEqual((choice.chosen, choice.asked), ([], model["request"]["id"]))   # nothing is put down: not a question
        for index in range(3):
            presenter.click_button(model, choice, str(index))
        self.assertEqual((choice.chosen, presenter.plan(model, choice)["answer"]), (["1", "2"], {"type": "choice", "ids": ["1", "2"]}))

    def test_what_the_key_that_confirms_says(self):
        play, flash, guanxing, tuxi = (self.guanyu["request"], self.made["prompt"]["request"], self.guanxing["request"], self.tuxi_targets["request"])
        self.assertEqual([presenter.confirm_word(request) for request in (play, flash, self.made["discard"]["request"], guanxing, tuxi)],
                         ["使用", "使用", "弃置", "确定", "确定"])
        yes = {"id": "yes", "label": "发动洛神", "category": "yes", "card": None}
        stop = {"id": "pass", "label": "停止", "category": "pass", "card": None}
        self.assertEqual(presenter.confirm_word(dict(flash, options=[stop, yes])), "确定")
        peach = {"id": "peach:card:x", "label": "桃", "category": "peach", "card": {"id": "card:x"}}
        self.assertEqual(presenter.confirm_word(dict(flash, options=[stop, peach])), "使用")
        self.assertEqual(presenter.decline_of(dict(flash, options=[stop, dict(stop, id="pass:again")])), None)   # two ways to decline: neither is 取消

    def test_nothing_is_asked_of_the_player(self):
        made = self.made
        opening, spectate, result = (presenter.plan(made[name], presenter.Choice()) for name in ("opening", "spectate", "result"))
        self.assertEqual([(plan["asked"], plan["use"], plan["cancel"], plan["end"], plan["skip"], plan["answer"], plan["buttons"]) for plan in (opening, spectate, result)],
                         [(False, False, False, False, False, None, []), (False, False, False, False, True, None, []),
                          (False, False, False, False, False, None, [])])
        self.assertEqual([plan["context"] for plan in (opening, spectate, result)],
                         ["周瑜　出牌阶段：周瑜使用【杀】", presenter.WATCHING, presenter.OVER])
        self.assertEqual(presenter.plan({"request": None, "result": None}, presenter.Choice())["context"], presenter.WAITING)
        opening, choice = made["opening"], presenter.Choice()
        self.assertEqual((presenter.click_card(opening, choice, "card:x"), presenter.use(opening, choice),
                          presenter.cancel(opening, choice), presenter.click_seat(opening, choice, "AI1"),
                          presenter.click_skill(opening, choice, "qixi")), (None,) * 5)

    def test_what_is_chosen_belongs_to_the_request_it_was_chosen_for(self):
        model, choice = self.guanyu, presenter.Choice()
        choice.sync(model)
        kill = card(model, "杀", "diamonds")
        presenter.click_card(model, choice, kill["id"])
        self.assertEqual(choice.asked, 1)
        choice.sync(dict(model))                                                   # the same request again: it stands
        self.assertEqual(choice.cards, [kill["id"]])
        choice.sync(self.made["opening"])                                          # a pause: nothing is kept
        self.assertEqual(choice.data(), dict(asked=None, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None))
        gone = dict(model, hand=[card for card in model["hand"] if card["id"] != kill["id"]])
        presenter.click_card(model, choice, kill["id"])
        self.assertEqual(presenter.plan(gone, choice)["context"], presenter.PLAYING)   # the model no longer has the card
        self.assertEqual((presenter.click_card(gone, choice, kill["id"]), choice.cards), (None, []))


if __name__ == "__main__":
    unittest.main()

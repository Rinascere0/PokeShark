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
from pokeshark.presenter import Theme, card_view, game_view, hero_view, setup_form, skill_view
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Table, TableSetup, fingerprint

from tests import sample_views

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
GAME = dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED)
MODEL_KEYS = {"view", "me", "mode", "mode_name", "difficulty", "difficulty_name", "seed", "identities", "turn", "phase",
              "phase_name", "current", "current_name", "seats", "hand", "table", "stage", "request", "log",
              "sounds", "result", "seq"}
SEAT_KEYS = {"id", "index", "order", "me", "control", "hero", "hp", "max_hp", "alive", "role", "role_name",
             "role_colour", "hand", "equips", "judge", "marks", "distance", "current"}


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


if __name__ == "__main__":
    unittest.main()

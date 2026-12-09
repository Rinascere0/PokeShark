"""The page's script (``pokeshark/web/shark.js``) run in node against the desktop page, against what the server
takes, and with a game of its own.

``shark.js`` is three parts.  ``PokeShark.read`` and ``PokeShark.readForm`` say what the page shows; ``Client``
decides what a click or the clock answers; the rest draws into an element and connects the WebSocket.  The first
two are run here in node:

- what the page reads is what the desktop page shows for the same models -- the seven samples of
  ``tests/shark_views/`` and a few models made as ``tests/test_shark_ui.py`` makes them -- after the same clicks:
  every word, every tool tip, and whether each thing can be clicked;
- what the client answers: a pause is held as long as the model says, the speed and the clock of a test are
  its own, 认输 and 离开 are asked for twice, a refusal is said;
- the client plays a whole game over a real ``SharkLink``, to the same end as the desktop page does.

What the third part does with the elements is looked at in a browser (``tests/test_shark_page_browser.py``).
node has to be on the PATH, and PyQt5 for the cases that compare with the desktop; what is missing is skipped.
"""
from __future__ import annotations

import html
import json
import os
import re
import contextlib
import copy
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pokeshark import pacing, presenter, records                             # noqa: E402
from pokeshark.server import VERSION, SharkLink                               # noqa: E402
from pokeshark.table import PLAY, HUMAN, Table, TableSetup, fingerprint       # noqa: E402
from tests import sample_views                                                # noqa: E402

try:
    from PyQt5.QtGui import QPainter, QPixmap
    from PyQt5.QtWidgets import QApplication, QLabel
except ImportError:                                       # pragma: no cover
    QPainter = None
from pokeshark.ui import page as page_module                                 # noqa: E402
from pokeshark.ui import seat as seat_ui                                      # noqa: E402
from pokeshark.ui import table_view as view_ui                                # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "pokeshark" / "web" / "shark.js"
PAGE = ROOT / "pokeshark" / "web" / "index.html"
BASE_SEED = 20261207
GAP = chr(0x3000)                  # the full-width space the page writes between two things
NBSP = chr(0xA0)
FIVE = {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning", "identity": "rebel", "seed": BASE_SEED}
THE_END = {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal", "turns": 65}
STATS = {"games": 3, "win": 1, "loss": 1, "draw": 1, "unfinished": 0}
PLAYING = "出牌阶段：点一张手牌，再点它要做的事。"
FLASH = "flash:card:hearts_K_standard_2"
ZHENG = "skill:zhiheng:choose"


def _node():
    return shutil.which("node")


def _run(cases, script=SCRIPT):
    """What the driver prints for ``cases``, run in node (the cases are bound to INPUT of the program)."""
    program = cases if isinstance(cases, str) else json.dumps(cases)
    result = subprocess.run([_node(), "-", str(script)], input=DRIVER + "\nvar INPUT = " + program + ";\n" + RUN,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, encoding="utf-8")
    if result.returncode != 0:
        raise AssertionError("node failed:\n" + result.stderr[-3000:])
    return json.loads(result.stdout)


# The driver: a client with a clock of the test, given the models and the steps of each case.
DRIVER = r"""
'use strict';
var fs = require('fs');
require(process.argv[2]);                 // a classic script: it puts itself on the global
var PokeShark = globalThis.PokeShark;

function clock() {
    var timers = [], now = 0, next = 1;
    return {
        set: function (fn, ms) { var id = next++; timers.push({id: id, at: now + ms, fn: fn}); return id; },
        clear: function (id) { timers = timers.filter(function (one) { return one.id !== id; }); },
        advance: function (ms) {
            var end = now + ms;
            for (;;) {
                timers.sort(function (a, b) { return a.at - b.at; });
                if (!timers.length || timers[0].at > end) break;
                var timer = timers.shift();
                now = timer.at;
                timer.fn();
            }
            now = end;
        },
        left: function () { return timers.map(function (one) { return one.at - now; }).sort(function (a, b) { return a - b; }); }
    };
}

function run(test) {
    var sent = [], waits = clock();
    var client = new PokeShark.Client(function (message) { sent.push(message); }, {
        clock: waits, embedded: !!test.embedded,
        store: test.store ? {get: function (key) { return key in test.store ? test.store[key] : null; },
                            set: function (key, value) { test.store[key] = String(value); }} : undefined
    });
    var steps = [];
    var snapshot = function (extra) {
        var step = Object.assign({}, extra);
        step.reading = client.screen === 'setup' ? PokeShark.readForm(client) : (client.model ? PokeShark.read(client) : null);
        step.sent = sent.splice(0);
        step.left = waits.left();
        step.screen = client.screen;
        step.kept = test.store ? JSON.parse(JSON.stringify(test.store)) : null;
        step.state = {note: client.note, warn: client.warn, status: client.status, armed: client.armed, selected: client.selected,
                      chosen: client.chosenIds.slice(), lines: client.lines.length, gone: client.gone, auto: client.auto,
                      speed: client.speed, last: client.lastSetup, bubbles: Object.assign({}, client.bubbles)};
        return step;
    };
    if (test.form) {
        client.take(Object.assign({v: 1, kind: 'form'}, test.form));
        steps.push(snapshot({}));
    }
    (test.models || []).forEach(function (model, index) {
        client.take({v: 1, kind: 'table', view: model});
        steps.push(snapshot(index ? {after: index} : {}));
    });
    (test.do || []).forEach(function (what) {
        var name = what.split(':')[0], id = what.slice(name.length + 1);
        if (name === 'card') client.clickCard(id);
        else if (name === 'option') client.clickOption(id);
        else if (name === 'ok') client.ok();
        else if (name === 'cancel') client.cancel();
        else if (name === 'end') client.end();
        else if (name === 'skip') client.skip();
        else if (name === 'resign') client.twoStep('resign');
        else if (name === 'leave') client.twoStep('leave');
        else if (name === 'speed') client.setSpeed(Number(id));
        else if (name === 'auto') client.setAuto(!client.auto);
        else if (name === 'mode' || name === 'difficulty' || name === 'hero' || name === 'identity') client.choose(name, id);
        else if (name === 'again') client.again();
        else if (name === 'back') client.leaveGame();
        else if (name === 'start') client.start({mode: client.mode().id, difficulty: client.difficulty().id, hero: client.chosen.hero,
                                                 identity: client.mode().identities ? client.chosen.identity : '',
                                                 seed: test.seed === undefined ? null : test.seed});
        else if (name === 'wait') waits.advance(Number(id));
        else if (name === 'take') client.take(JSON.parse(id));
        else if (name === 'lost') client.lost();
        else throw new Error('no such step: ' + what);
        steps.push(snapshot({do: what}));
    });
    return steps;
}
"""
RUN = r"""
var out = {};
INPUT.forEach(function (test) { out[test.name] = run(test); });
process.stdout.write(JSON.stringify(out));
"""


# ---- the page's files -------------------------------------------------------------------------------------------


class PageFilesTests(unittest.TestCase):
    """The page is whole: its script parses, and the page of the repository on its own loads it and nothing else."""

    def test_the_script_parses(self):
        if _node() is None:
            self.skipTest("node is not on the PATH")
        result = subprocess.run([_node(), "--check", str(SCRIPT)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))

    def test_the_page_loads_the_script_and_the_style_and_nothing_else(self):
        html_text = PAGE.read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'<script src="([^"]+)"', html_text), ["shark.js"])
        self.assertEqual(re.findall(r'<link[^>]+href="([^"]+)"', html_text), ["shark.css"])
        self.assertIn('<main id="shark"></main>', html_text)
        self.assertRegex(html_text, r'<script src="shark.js" data-ws="/ws"></script>')   # the script mounts the page on its own
        for name in ("shark.js", "shark.css"):
            self.assertTrue((SCRIPT.parent / name).is_file(), name)
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", script)                   # no word of the model is ever parsed as markup
        self.assertNotIn("eval(", script)


# ---- what the desktop page shows ---------------------------------------------------------------------------------


def _painted(widget, module):
    """The words the painter of ``widget`` writes, in their order.  A seat, the stage and the piles paint their words
    (no label there to read), so the painter is asked: its ``drawText`` is replaced, for one painting, by one that
    writes them down first."""
    said = []

    class Recorder(QPainter):
        def drawText(self, *args):
            if isinstance(args[-1], str):
                said.append(args[-1])
            return super().drawText(*args)

    picture = QPixmap(widget.size())
    picture.fill()
    with mock.patch.object(module, "QPainter", Recorder):
        widget.render(picture)
    return said


def _plain(words):
    """The rich text of a tool tip as its lines."""
    return [line for line in (html.unescape(re.sub(r"<[^>]+>", "", part)) for part in words.split("<br/>")) if line]


def _plate(widget):
    """One seat as it is drawn: the painter's words in their order, and what they say (taken from that order)."""
    seat = widget.seat()
    words = _painted(widget, seat_ui)
    rest = words[2:]                                   # after the name and the kingdom
    you = bool(seat["me"])
    if you:
        assert rest.pop(0) == "你"
    role = "" if not rest or rest[0] == str(seat["hand"]) else rest.pop(0)
    hand = int(rest.pop(0))
    right = rest[0] if rest else ""
    named = bool(seat["role_name"])
    return {"id": seat["id"], "order": seat["order"], "words": words, "dead": not seat["alive"], "current": seat["current"],
            "bubble": widget._bubble, "name": words[0], "kingdom": words[1], "colour": seat["hero"]["colour"], "you": you,
            "role": role, "roleKind": "named" if named else ("unknown" if role == "？" else "none"),
            "roleColour": seat["role_colour"] or "#9aa7b9", "hp": seat["hp"], "maxHp": seat["max_hp"], "hand": hand,
            "right": right,
            "chips": [{"name": chip.text(), "judge": chip.property("judge") == "true", "tip": chip.toolTip()}
                      for chip in widget._chips if chip.isVisible()],
            "tip": _plain(widget.toolTip())}


def _reading(page):
    """What the desktop page shows now (a game being on it)."""
    bar, top, view = page.action_bar, page.top_bar, page.table_view
    stage, piles = view._stage, view._piles
    tips = {"auto": top.btn_auto.toolTip(), "resign": top.btn_resign.toolTip(), "leave": top.btn_leave.toolTip()}
    return {
        "top": {"title": top.lbl_title.text() if top.lbl_title.isVisible() else "", "mode": top.lbl_mode.text(),
                "turn": top.lbl_turn.text(), "me": top.lbl_me.text(),
                "auto": top.btn_auto.isEnabled(), "autoOn": top.btn_auto.isChecked(), "resign": top.btn_resign.isEnabled(),
                "armed": top.armed(), "resignText": top.btn_resign.text(), "leaveText": top.btn_leave.text(), "speed": top.speed(),
                "tips": dict(tips, speed=top._speeds.buttons()[top.speed() - 1].toolTip())},
        "seats": [_plate(item) for item in view.plates()],
        "me": _plate(page.my_plate),
        "stage": {"words": _painted(stage, view_ui),
                  "cards": [{"id": face.card()["id"], "name": face.card()["name"]} for face in stage._faces if face.isVisible()],
                  "text": stage._text, "targets": stage._targets, "damage": stage._damage},
        "piles": {"words": _painted(piles, view_ui),
                  "top": {"id": piles._face.card()["id"], "name": piles._face.card()["name"]} if piles._face.card() else None,
                  "tip": piles.toolTip()},
        "hand": [{"id": card["id"], "name": page.hand.face(card["id"]).card()["name"], "clickable": page.hand.face(card["id"]).clickable(),
                  "dim": page.hand.face(card["id"])._dim, "chosen": page.hand.face(card["id"])._chosen,
                  "offered": page.hand.face(card["id"])._offered, "tip": page.hand.face(card["id"]).toolTip()}
                 for card in page.model()["hand"]],
        "bar": {"context": bar.context(), "note": bar.lbl_note.text() if bar.lbl_note.isVisible() else "",
                "options": [{"id": option_id, "text": bar.button(option_id).text(), "card": not bar.button(option_id).icon().isNull(),
                             "look": bar.button(option_id).objectName(),
                             "checked": bar.button(option_id).isCheckable() and bar.button(option_id).isChecked(),
                             "tip": bar.button(option_id).toolTip()} for option_id in bar.options()],
                "ok": bar.btn_ok.isVisible(), "okOn": bar.btn_ok.isVisible() and bar.btn_ok.isEnabled(),
                "cancel": bar.btn_cancel.isVisible(), "end": bar.btn_end.isVisible(), "skip": bar.btn_skip.isVisible()},
        "log": [line.replace(NBSP, " ") for line in page.log.text().split("\n")] if page.log.text() else [],
    }


def _form_reading(page):
    """What the desktop page shows before a game."""
    panel = page.setup_panel
    heroes, roles = panel.heroes, panel.roles
    title = panel.findChild(QLabel, "Title")
    subtitle = panel.findChild(QLabel, "Subtitle")
    warn = panel.lbl_warn.text() if panel.lbl_warn.isVisible() else ""
    return {"title": title.text() if title.isVisible() else "", "subtitle": subtitle.text(),
            "modes": [[button.property("id"), button.text(), button.isChecked()] for button in panel._mode_buttons.buttons()],
            "note": panel.lbl_note.text(),
            "difficulties": [[button.property("id"), button.text(), button.isChecked()] for button in panel._difficulty_buttons.buttons()],
            "heroes": [[heroes.itemData(index), heroes.itemText(index)] for index in range(heroes.count())], "hero": heroes.currentIndex(),
            "roles": [[roles.itemData(index), roles.itemText(index)] for index in range(roles.count())], "role": roles.currentIndex(),
            "rolesOn": roles.isEnabled(), "heroNote": _plain(panel.lbl_hero.text()), "seedTip": panel.seed.placeholderText(),
            "warn": warn, "start": panel.btn_start.text(), "lobby": panel.btn_leave.isVisible(), "stats": panel.lbl_stats.text()}


def _click(page, what):
    """Do on the desktop page what the driver's step ``what`` does on the client."""
    name, _, id_ = what.partition(":")
    if name == "card":
        page._card_clicked(id_)
    elif name == "option":
        page._option_clicked(id_)
    elif name in ("ok", "cancel", "end", "skip"):
        {"ok": page._ok_clicked, "cancel": page._cancel_clicked, "end": page._end_clicked, "skip": page._skip_clicked}[name]()
    elif name in ("resign", "leave"):
        (page.top_bar.btn_resign if name == "resign" else page.top_bar.btn_leave).click()
    elif name == "speed":
        page.top_bar._speeds.buttons()[int(id_) - 1].click()
    elif name == "auto":
        page.top_bar.btn_auto.click()
    elif name in ("mode", "difficulty"):
        group = page.setup_panel._mode_buttons if name == "mode" else page.setup_panel._difficulty_buttons
        [button for button in group.buttons() if button.property("id") == id_][0].setChecked(True)
    elif name == "hero":
        page.setup_panel.heroes.setCurrentIndex(page.setup_panel.heroes.findData(id_))
    elif name == "identity":
        page.setup_panel.roles.setCurrentIndex(page.setup_panel.roles.findData(id_))
    else:
        raise ValueError(what)


@unittest.skipUnless(QPainter is not None and _node() is not None, "needs PyQt5 and node")
class ReadingsTests(unittest.TestCase):
    """The page reads what the desktop page shows: the same models, the same clicks, every word and every tool tip."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.theme = presenter.Theme.load()
        cls.made = sample_views.build(cls.theme)
        cls.live = cls.models_made_live()
        cls.room = Path(tempfile.mkdtemp(prefix="shark_readings_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.room, ignore_errors=True)

    @classmethod
    def models_made_live(cls):
        """Models the files do not keep: the first play phase of the other two modes, the prompt of 制衡 that takes
        several answers, a stop whose stage shows nothing of its own, and one where a seat loses vigour."""
        def game(mode, seed):
            return Table(TableSetup(mode=mode, difficulty="medium", hero="sunquan", seed=seed), presentation=True,
                         pace=lambda kind: 1)
        found = {"bare": None, "hit": None}

        def look(model):
            if found["bare"] is None and not model["stage"]["cards"] and model["stage"]["kind"] is not None:
                found["bare"] = model
            if found["hit"] is None and model["stage"]["damage"] and model["stage"]["targets"]:
                found["hit"] = model

        def first_play(mode):
            table, transition, after = game(mode, BASE_SEED + 3), None, 0
            transition = table.start()
            while transition.request.kind != PLAY:
                model = presenter.game_view(table, cls.theme, after=after)
                after = model["seq"]
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
            model = presenter.game_view(table, cls.theme, after=after)
            if mode != "duel":
                return model
            transition = table.step(transition.request.id, {"type": "action", "id": ZHENG})
            found["zhiheng"] = presenter.game_view(table, cls.theme, after=after)
            return model
        found["duel"] = first_play("duel")
        found["two"] = first_play("two_heroes")
        table, transition, after = game("five_player_identity", BASE_SEED), None, 0
        transition = table.start()
        while transition.request is not None and (found["bare"] is None or found["hit"] is None):
            model = presenter.game_view(table, cls.theme, after=after)
            after = model["seq"]
            look(model)
            transition = table.step(transition.request.id, table.computer_answer(transition.request))
        assert found["bare"] is not None and found["hit"] is not None, "the game of the samples has no such stop"
        return found

    def cases(self):
        made, live = self.made, self.live
        play = made["play"]
        first = next(card["id"] for card in play["hand"] if card["usable"])
        duel, zhiheng = live["duel"], live["zhiheng"]
        options = [option["id"] for option in zhiheng["request"]["options"]]
        form = {"form": made["setup"], "stats": STATS, "name": self.theme.name}
        return [
            ("opening", {"models": [made["opening"]]}),
            ("play", {"models": [play], "do": ["card:" + first, "card:" + first]}),
            ("prompt", {"models": [made["prompt"]], "do": ["option:pass"]}),
            ("discard", {"models": [made["discard"]]}),
            ("spectate", {"models": [made["spectate"]]}),
            ("result", {"models": [made["result"]]}),
            ("duel", {"models": [duel], "do": ["card:" + duel["hand"][0]["id"], "cancel", "option:" + ZHENG]}),
            ("zhiheng", {"models": [zhiheng], "do": ["option:" + options[0], "option:" + options[1], "ok", "cancel"]}),
            ("two", {"models": [live["two"]]}),
            ("the stage keeps the cards of the action before", {"models": [made["opening"], live["bare"]]}),
            ("a seat that lost vigour", {"models": [live["hit"]]}),
            ("认输 and 离开 are asked for twice", {"models": [play], "do": ["resign", "resign", "leave"]}),
            ("the speed and 托管", {"models": [play], "do": ["speed:2", "auto"]}),
            ("on a page of the lobby", {"models": [made["opening"]], "embedded": True}),
            ("the set-up", {"form": form}),
            ("the set-up on a page of the lobby", {"form": form, "embedded": True,
                                                   "do": ["mode:five_player_identity", "hero:ganning", "identity:rebel"]}),
            ("the set-up with what was played last time",
             {"form": form, "settings": {"speed": 4, "mode": "five_player_identity", "difficulty": "hard", "hero": "caocao",
                                         "identity": "loyalist"}, "do": ["mode:duel", "difficulty:simple"]}),
        ]

    def desktop_steps(self, case):
        """The readings of a desktop page that is given the models and the steps of ``case``: one after each model,
        one after each step, and what it answered for each step."""
        page = page_module.SharkPage(settings=dict(case.get("settings", {})), data_dir=self.room / "data",
                                     embedded=bool(case.get("embedded")), pace=pacing.Pacer())   # the speed is read back
        page.resize(1136, 772)
        page.show()
        self.app.processEvents()
        answered, out = [], []

        def note(extra=None):
            out.append({"reading": _form_reading(page) if page.showing_setup() else _reading(page),
                        "answered": list(answered), **(extra or {})})
            answered.clear()

        try:
            if case.get("form"):
                page.setup_panel.set_stats(case["form"]["stats"])
                note()
            with mock.patch.object(page, "_answer", side_effect=lambda answer: answered.append(dict(answer)) or True):
                for model in case.get("models", []):
                    page.present(dict(model))
                    self.app.processEvents()
                    note()
                for what in case.get("do", []):
                    _click(page, what)
                    self.app.processEvents()
                    page._timer.stop()                       # what the clock would answer is not looked at here
                    note({"do": what})
            return out
        finally:
            page.shutdown()
            page.close()
            page.deleteLater()
            self.app.processEvents()

    def page_steps(self, case):
        """The readings of the page's client in node for the same case (the models are JSON on the way)."""
        test = copy.deepcopy(case)
        if "settings" in test:
            test["store"] = {"pokeshark.settings." + key: value for key, value in test.pop("settings").items()}
        return _run([dict(test, name="case")])["case"]

    def test_what_the_page_reads_is_what_the_desktop_shows(self):
        problems, overlays = [], {}
        for name, case in self.cases():
            desktop, page = self.desktop_steps(case), self.page_steps(case)
            expected = len(case.get("models", [])) + len(case.get("do", [])) + (1 if case.get("form") else 0)
            self.assertEqual((len(desktop), len(page)), (expected, expected), name)
            for index, (want, have) in enumerate(zip(desktop, page)):
                shown, read = dict(want["reading"]), dict(have["reading"])
                if "overlay" in read:                         # the desktop page is only shown the model: the end is not laid over it
                    if read.pop("overlay") is not None:
                        overlays[name] = have["reading"]["overlay"]
                answers = [message["answer"] for message in have["sent"] if message["kind"] == "answer"]
                self.assertEqual(answers, want["answered"], f"{name}, step {index}")
                problems += [f"{name}, step {index}: {line}" for line in differences(shown, read)]
        self.assertEqual(problems, [])
        # the end of the game is laid over the table: the words of the model, and the seed the model carries
        result = self.made["result"]
        self.assertEqual(overlays, {"result": {
            "title": result["result"]["title"], "text": result["result"]["text"],
            "facts": "打了 " + str(result["result"]["turns"]) + " 回合" + GAP + "·" + GAP + "种子 " + str(result["seed"]),
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}}})


def differences(want, have, place=""):
    """Where two readings differ."""
    if isinstance(want, dict) and isinstance(have, dict):
        out = []
        for key in sorted(set(want) | set(have)):
            if key not in want:
                out.append(f"{place}.{key}: only the page has it ({have[key]!r})")
            elif key not in have:
                out.append(f"{place}.{key}: only the desktop has it ({want[key]!r})")
            else:
                out.extend(differences(want[key], have[key], f"{place}.{key}"))
        return out
    if isinstance(want, list) and isinstance(have, list):
        if len(want) != len(have):
            return [f"{place}: the desktop has {len(want)} items, the page {len(have)}"]
        out = []
        for index, (one, two) in enumerate(zip(want, have)):
            out.extend(differences(one, two, f"{place}[{index}]"))
        return out
    return [] if want == have else [f"{place}: desktop {want!r} | page {have!r}"]


# ---- what a click or the clock answers ---------------------------------------------------------------------------

def duel_then_zhiheng(theme: presenter.Theme) -> dict:
    """The prompt of 制衡 (it takes several answers) that follows the first play phase of a game of 斗将."""
    table = Table(TableSetup(mode="duel", difficulty="medium", hero="sunquan", seed=BASE_SEED + 3), presentation=True,
                  pace=lambda kind: 1)
    transition = table.start()
    after = 0
    while transition.request.kind != PLAY:
        after = presenter.game_view(table, theme, after=after)["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    after = presenter.game_view(table, theme, after=after)["seq"]
    table.step(transition.request.id, {"type": "action", "id": ZHENG})
    return presenter.game_view(table, theme, after=after)


@unittest.skipUnless(_node() is not None, "needs node")
class ClientTests(unittest.TestCase):
    """What the client answers for a model and what it then shows.  Its clock is the test's: ``wait:n`` lets n
    milliseconds pass."""

    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()
        cls.samples = {name: json.loads((sample_views.VIEWS / f"{name}.json").read_text(encoding="utf-8"))
                       for name in sample_views.NAMES}
        cls.zhiheng = duel_then_zhiheng(cls.theme)
        cls.form = {"form": cls.samples["setup"], "stats": STATS, "name": cls.theme.name}

    def play(self, **case):
        """The steps of one case: the readings and the messages of the client in node."""
        return _run([dict(case, name="case")])["case"]

    def sent(self, step):
        return step["sent"]

    def answers(self, step):
        return [message["answer"] for message in step["sent"] if message["kind"] == "answer"]

    def answer_to(self, number, payload):
        return [{"v": VERSION, "kind": "answer", "request": number, "answer": payload}]

    def refused(self, **fields):
        return json.dumps({"v": VERSION, "kind": "refused", "request": None, "reason": "", "detail": "", **fields})

    def table(self, model):
        return json.dumps({"v": VERSION, "kind": "table", "view": model})

    # the clock

    def test_a_pause_is_held_as_long_as_the_model_says_and_acknowledged_once(self):
        opening = self.samples["opening"]
        first, almost, done, later = self.play(models=[opening], do=["wait:499", "wait:1", "wait:1000"])
        self.assertEqual((opening["request"]["ms"], first["sent"], first["left"]), (500, [], [500]))
        self.assertEqual((almost["sent"], almost["left"]), ([], [1]))
        self.assertEqual((done["sent"], done["left"]), (self.answer_to(1, {"type": "presented"}), []))
        self.assertEqual(later["sent"], [])

    def test_the_speed_shortens_what_is_waited_for_and_what_was_kept_of_it_is_read_back(self):
        opening, spectate = self.samples["opening"], self.samples["spectate"]
        speed = {"pokeshark.settings.speed": "2"}
        first, almost, done = self.play(models=[opening], store=speed, do=["wait:249", "wait:1"])
        self.assertEqual((first["left"], almost["left"], done["sent"]), ([250], [1], self.answer_to(1, {"type": "presented"})))
        first, almost, done = self.play(models=[spectate], store={"pokeshark.settings.speed": 4}, do=["wait:274", "wait:1"])
        self.assertEqual((first["left"], done["sent"]), ([275], self.answer_to(spectate["request"]["id"], {"type": "next"})))
        odd = self.play(models=[opening], store={"pokeshark.settings.speed": "3"})[0]      # not one of the speeds: 1×
        self.assertEqual((odd["state"]["speed"], odd["left"]), (1, [500]))
        # the speed chosen while a pause is held: the pause is held again, at the new speed
        _, held, changed, almost, done = self.play(models=[opening], store={}, do=["wait:200", "speed:4", "wait:124", "wait:1"])
        self.assertEqual((held["left"], changed["left"], almost["left"]), ([300], [125], [1]))
        self.assertEqual((done["sent"], done["kept"]), (self.answer_to(1, {"type": "presented"}),
                                                        {"pokeshark.settings.speed": "4"}))

    def test_a_spectator_s_page_goes_on_by_itself_and_offers_to_see_the_end(self):
        spectate = self.samples["spectate"]
        number = spectate["request"]["id"]
        first, almost, gone, card, option, end, skip = self.play(models=[spectate], do=["wait:1099", "wait:1", "card:x", "option:x", "end", "skip"])
        self.assertEqual((first["left"], almost["sent"], gone["sent"]), ([1100], [], self.answer_to(number, {"type": "next"})))
        self.assertEqual([step["sent"] for step in (card, option, end, skip)], [[], [], [], []])    # each request once
        asked = self.play(models=[spectate], do=["card:x", "end", "skip"])
        self.assertEqual([self.answers(step) for step in asked[1:]], [[], [], [{"type": "skip"}]])

    def test_托管_lets_the_computer_answer_after_a_moment_for_the_player_s_own_requests_only(self):
        play, opening, number = self.samples["play"], self.samples["opening"], self.samples["play"]["request"]["id"]
        first, on, almost, done, faster = self.play(models=[play], do=["auto", "wait:449", "wait:1", "speed:2"])
        self.assertEqual((first["sent"], first["left"]), ([], []))                       # the player is waited for, not a clock
        self.assertEqual((on["left"], on["reading"]["top"]["autoOn"], on["reading"]["top"]["tips"]["speed"]),
                         ([450], True, "速度 1×：每个动作停多久再往下走"))
        self.assertEqual((almost["left"], done["sent"]), ([1], self.answer_to(number, {"type": "auto"})))
        self.assertEqual(faster["left"], [])                                             # answered once: nothing is waited for any more
        _, on, almost, done = self.play(models=[play], store={"pokeshark.settings.speed": 2}, do=["auto", "wait:224", "wait:1"])
        self.assertEqual((on["left"], done["sent"]), ([225], self.answer_to(number, {"type": "auto"})))
        # a pause is held as long as it says, the computer does not take it
        _, on, held, almost, done = self.play(models=[opening], do=["auto", "wait:449", "wait:50", "wait:1"])
        self.assertEqual((on["left"], done["sent"]), ([500], self.answer_to(1, {"type": "presented"})))
        self.assertEqual(almost["left"], [1])
        # 托管 off again before the moment is over: nothing is answered
        _, on, held, off, later = self.play(models=[play], do=["auto", "wait:100", "auto", "wait:1000"])
        self.assertEqual((held["left"], off["left"], later["sent"]), ([350], [], []))

    # the clicks

    def test_what_is_clicked_in_the_play_phase_answers(self):
        play = self.samples["play"]
        number = play["request"]["id"]
        card = next(item for item in play["hand"] if item["usable"])
        action = next(item for item in play["request"]["actions"] if item["card"] and item["card"]["id"] == card["id"])
        first, chosen, again, played, end, end_again, skip = self.play(models=[play], do=["card:" + card["id"], "card:" + card["id"],
                                                                                        "option:" + action["id"], "end", "end", "skip"])
        self.assertEqual((first["sent"], chosen["sent"], again["sent"]), ([], [], []))
        self.assertEqual((chosen["state"]["selected"], again["state"]["selected"]), (card["id"], None))
        self.assertEqual((played["sent"], end["sent"], end_again["sent"], skip["sent"]),
                         (self.answer_to(number, {"type": "action", "id": action["id"]}), [], [], []))
        _, end, skip = self.play(models=[play], do=["end", "skip"])
        self.assertEqual((end["sent"], skip["sent"]), (self.answer_to(number, {"type": "end"}), []))

    def test_what_is_clicked_in_a_prompt_answers_and_a_prompt_of_several_keeps_the_choice_until_确定(self):
        prompt, discard, zhiheng = self.samples["prompt"], self.samples["discard"], self.zhiheng
        flash = next(item for item in prompt["hand"] if item["option"])
        first, card, again = self.play(models=[prompt], do=["card:" + flash["id"], "option:pass"])
        self.assertEqual((first["sent"], card["sent"]), ([], self.answer_to(prompt["request"]["id"], {"type": "choice", "ids": [flash["option"]]})))
        self.assertEqual(again["sent"], [])
        _, one, two = self.play(models=[prompt], do=["option:pass", "end"])
        self.assertEqual((one["sent"], two["sent"]), (self.answer_to(prompt["request"]["id"], {"type": "choice", "ids": ["pass"]}), []))
        first = self.play(models=[discard], do=["card:" + discard["hand"][0]["id"]])
        self.assertEqual(first[-1]["sent"], self.answer_to(discard["request"]["id"], {"type": "choice", "ids": [discard["hand"][0]["option"]]}))
        options = [option["id"] for option in zhiheng["request"]["options"]]
        steps = self.play(models=[zhiheng], do=["ok", "option:" + options[0], "option:" + options[1], "option:" + options[0], "ok", "cancel", "ok"])
        first, nothing, one, two, back, ok, cancel, nothing_again = steps
        self.assertEqual((nothing["sent"], one["sent"], two["sent"], back["sent"]), ([], [], [], []))
        self.assertEqual([step["state"]["chosen"] for step in steps], [[], [], [options[0]], [options[0], options[1]], [options[1]],
                                                                       [options[1]], [], []])
        self.assertEqual((ok["reading"]["bar"]["ok"], ok["reading"]["bar"]["okOn"], ok["reading"]["bar"]["cancel"]), (True, True, True))
        self.assertEqual(ok["sent"], self.answer_to(zhiheng["request"]["id"], {"type": "choice", "ids": [options[1]]}))
        self.assertEqual(cancel["reading"]["bar"]["okOn"], False)                       # nothing chosen: 确定 waits

    # what the server says

    def test_a_refused_answer_is_said_in_red_and_goes_after_a_moment_and_the_request_may_be_answered_again(self):
        play = self.samples["play"]
        number = play["request"]["id"]
        first, end, end_again, refused, again, almost, gone = self.play(
            models=[play], do=["end", "end", "take:" + self.refused(request=number, reason="not_allowed", detail="nowhere to go"),
                               "end", "wait:2599", "wait:1"])
        self.assertEqual((first["sent"], refused["reading"]["bar"]["note"], refused["left"]), ([], "这一步不行：nowhere to go", [2600]))
        self.assertEqual(end["sent"], self.answer_to(number, {"type": "end"}))
        self.assertEqual((end_again["sent"], almost["reading"]["bar"]["note"]), ([], "这一步不行：nowhere to go"))
        self.assertEqual(again["sent"], self.answer_to(number, {"type": "end"}))
        self.assertEqual(gone["reading"]["bar"]["note"], "")
        # a refusal of another request number says so, and does not give this one free again
        _, answered, other, end = self.play(models=[play], do=["end", "take:" + self.refused(request=number + 1, reason="stale_request",
                                                                                             detail="waiting for 329, not 330"), "end"])
        self.assertEqual((answered["sent"], other["reading"]["bar"]["note"], end["sent"]),
                         (self.answer_to(number, {"type": "end"}), "这一步不行：waiting for 329, not 330", []))
        bare = self.play(models=[play], do=["take:" + self.refused(request=number, reason="stale_request", detail="")])
        self.assertEqual(bare[-1]["reading"]["bar"]["note"], "这一步不行：stale_request")

    def test_a_game_that_cannot_be_started_is_said_on_the_set_up(self):
        first, hero, started, refused, again = self.play(
            form=self.form, seed=20261207,
            do=["hero:caocao", "start", "take:" + self.refused(reason="setup", detail="unknown mode: nope"), "start"])
        self.assertEqual((first["reading"]["warn"], first["reading"]["hero"], hero["reading"]["hero"]), ("", 0, 1))
        opened = {"v": VERSION, "kind": "open", "mode": "duel", "difficulty": "simple", "hero": "caocao", "identity": None, "seed": 20261207}
        self.assertEqual((started["sent"], refused["reading"]["warn"], again["sent"]),
                         ([opened], "这样开不了一局：unknown mode: nope", [opened]))
        first, started = self.play(form=self.form, seed=0, store={}, do=["start"])
        self.assertEqual(started["sent"], [dict(opened, hero=None, seed=None)])
        self.assertEqual(started["kept"], {"pokeshark.settings.mode": "duel", "pokeshark.settings.difficulty": "simple"})   # only what changed is kept

    def test_what_was_played_last_time_is_chosen_again_and_what_is_not_known_any_more_is_the_first(self):
        kept = {"pokeshark.settings.mode": "five_player_identity", "pokeshark.settings.difficulty": "hard",
                "pokeshark.settings.hero": "caocao", "pokeshark.settings.identity": "loyalist", "pokeshark.settings.speed": 4}
        reading = self.play(form=self.form, store=kept)[0]["reading"]
        self.assertEqual((reading["hero"], reading["role"], reading["rolesOn"], reading["stats"]),
                         (1, 2, True, "已记录 3 局：胜 1" + GAP + "负 1" + GAP + "平 1" + GAP + "未打完 0"))
        self.assertEqual([[item[0] for item in reading[group] if item[2]] for group in ("modes", "difficulties")],
                         [["five_player_identity"], ["hard"]])
        self.assertEqual([reading["heroes"][1], reading["roles"][2]], [["caocao", "魏" + GAP + "曹操（4）"], ["loyalist", "忠臣"]])
        odd = self.play(form=self.form, store={"pokeshark.settings.mode": "nope", "pokeshark.settings.hero": "nope"})[0]["reading"]
        self.assertEqual((odd["hero"], odd["role"], odd["rolesOn"]), (0, 0, False))
        # a mode without roles: the role is not asked for, and none is sent
        first, mode, chosen, started = self.play(form=self.form, store={}, do=["mode:two_heroes", "identity:loyalist", "start"])
        self.assertEqual((first["reading"]["rolesOn"], chosen["reading"]["rolesOn"], chosen["reading"]["role"]), (False, False, 0))
        self.assertEqual(started["sent"], [{"v": VERSION, "kind": "open", "mode": "two_heroes", "difficulty": "simple", "hero": None,
                                            "identity": None, "seed": None}])
        self.assertEqual(started["kept"]["pokeshark.settings.mode"], "two_heroes")
        self.assertNotIn("pokeshark.settings.identity", started["kept"])

    def test_the_end_is_laid_over_the_table_and_再来一局_starts_the_same_setup_with_another_seed(self):
        result = self.samples["result"]
        steps = self.play(form=self.form, seed=20261207, do=["hero:caocao", "identity:loyalist", "start", "resign", "leave",
                                                            "take:" + self.table(result), "resign", "again", "back"])
        first, hero, identity, started, resign, leave, end, resign_end, again, back = steps
        self.assertEqual((resign["sent"], leave["sent"], leave["state"]["armed"]), ([], [], ""))     # no game is on: nothing to ask for
        self.assertEqual((first["reading"]["lobby"], first["reading"]["title"]), (False, "PokeShark"))
        self.assertEqual(end["reading"]["overlay"], {
            "title": "你输了", "text": "主公和忠臣赢了", "facts": "打了 51 回合" + GAP + "·" + GAP + "种子 20261209",
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}})
        self.assertEqual((end["reading"]["top"]["resign"], end["reading"]["top"]["auto"], end["reading"]["bar"]["context"]),
                         (False, False, "对局结束。"))
        self.assertEqual((resign_end["sent"], resign_end["state"]["armed"]), ([], ""))
        self.assertEqual(again["sent"], [{"v": VERSION, "kind": "open", "mode": "duel", "difficulty": "simple", "hero": "caocao",
                                          "identity": None, "seed": None}])
        self.assertEqual((again["screen"], again["state"]["lines"], back["sent"]), ("setup", 0, [{"v": VERSION, "kind": "leave"}]))

    def test_认输_and_离开_are_asked_for_twice(self):
        play, result = self.samples["play"], self.samples["result"]
        number = play["request"]["id"]
        first, asked, still, resigned, asked_again, _ = self.play(models=[play], do=["resign", "wait:2999", "resign", "resign", "resign"])
        self.assertEqual((first["sent"], asked["sent"], asked["left"]), ([], [], [3000]))
        self.assertEqual((asked["reading"]["top"]["armed"], asked["reading"]["top"]["resignText"], asked["reading"]["top"]["leaveText"]),
                         ("确认认输", "确认认输", "离开"))
        self.assertEqual((still["reading"]["top"]["armed"], resigned["sent"], resigned["reading"]["top"]["resignText"]),
                         ("确认认输", self.answer_to(number, {"type": "resign"}), "认输"))
        self.assertEqual((asked_again["sent"], asked_again["reading"]["top"]["armed"]), ([], "确认认输"))
        first, gone, asked = self.play(models=[play], do=["resign", "wait:3000"])
        self.assertEqual((asked["reading"]["top"]["armed"], asked["left"]), ("", []))
        _, first, other, again, left = self.play(models=[play], do=["leave", "resign", "leave", "leave"])
        self.assertEqual([step["reading"]["top"]["armed"] for step in (first, other, again, left)],
                         ["确认离开", "确认认输", "确认离开", ""])
        self.assertEqual([step["sent"] for step in (first, other, again)], [[], [], []])
        self.assertEqual(left["sent"], [{"v": VERSION, "kind": "leave"}])
        # a game that is over is not resigned; the buttons are not on the set-up
        over = self.play(models=[result], do=["resign", "resign", "leave"])
        self.assertEqual([(step["sent"], step["reading"]["top"]["armed"]) for step in over[1:]], [([], ""), ([], ""), ([], "确认离开")])
        setup = self.play(form=self.form, do=["leave", "leave"])
        self.assertEqual([step["sent"] for step in setup], [[], [], []])

    def test_what_the_server_says_of_itself_is_written_where_something_went_wrong_is_written(self):
        said = json.dumps({"v": VERSION, "kind": "status", "text": "这一局的战绩没有记下来。"})
        end = self.play(models=[self.samples["result"]], do=["take:" + said])
        self.assertEqual((end[0]["reading"]["overlay"]["status"], end[1]["reading"]["overlay"]["status"],
                          end[1]["state"]["status"]), ("", "这一局的战绩没有记下来。", "这一局的战绩没有记下来。"))
        table = self.play(models=[self.samples["play"]], do=["take:" + said, "cancel"])
        self.assertEqual([step["reading"]["bar"]["note"] for step in table], ["", "这一局的战绩没有记下来。", "这一局的战绩没有记下来。"])
        went = json.dumps({"v": VERSION, "kind": "status", "text": "这一局没有走通；请重新开局。"})
        form = json.dumps(dict(self.form, v=VERSION, kind="form"))
        back = self.play(form=self.form, do=["take:" + self.table(self.samples["play"]), "take:" + went, "take:" + form, "start"])
        self.assertEqual([step["screen"] for step in back], ["setup", "game", "game", "setup", "setup"])
        said = "这一局没有走通；请重新开局。"

        def written(step):
            reading = step["reading"]
            return reading["warn"] if "warn" in reading else reading["bar"]["note"]
        self.assertEqual([written(step) for step in back], ["", "", said, said, ""])
        self.assertEqual(back[-1]["sent"][0]["kind"], "open")

    def test_when_the_server_is_gone_nothing_is_answered_and_it_is_said(self):
        play, opening = self.samples["play"], self.samples["opening"]
        first, lost, on, later, end = self.play(models=[play], do=["lost", "auto", "wait:1000", "end"])
        gone = "和服务器的连接断了；请刷新页面。"
        self.assertEqual((lost["reading"]["bar"]["note"], lost["left"]), (gone, []))
        self.assertEqual((on["left"], later["sent"], end["sent"], end["reading"]["bar"]["note"]), ([], [], [], gone))
        held, lost, later = self.play(models=[opening], do=["lost", "wait:1000"])
        self.assertEqual((held["left"], later["sent"]), ([500], []))
        setup = self.play(form=self.form, do=["lost", "start"])
        self.assertEqual((setup[1]["reading"]["warn"], setup[2]["sent"]), (gone, []))

    def test_a_message_of_another_version_is_not_drawn(self):
        opening = self.samples["opening"]
        other = "页面和服务器不是同一个版本；请刷新页面。"
        steps = self.play(models=[], do=["take:" + self.table(dict(opening, view=2)), "take:" + json.dumps({"v": 2, "kind": "form"})])
        self.assertEqual([(step["screen"], step["state"]["status"], step["sent"]) for step in steps],
                         [("setup", other, []), ("setup", other, [])])

    def test_the_log_grows_with_what_each_model_tells_and_keeps_its_last_1500_lines(self):
        opening, prompt = self.samples["opening"], self.samples["prompt"]
        first, more = self.play(models=[opening, prompt])
        self.assertEqual((len(first["reading"]["log"]), len(more["reading"]["log"])), (len(opening["log"]), len(opening["log"]) + len(prompt["log"])))
        lines = [{"seq": number, "turn": 1, "text": f"line {number}", "private": number % 2 == 0} for number in range(1501)]
        kept = self.play(models=[dict(opening, log=lines)])[0]["reading"]["log"]
        self.assertEqual((kept[:2], kept[-1], len(kept)), (["[1] line 1", "[1] line 2"], "[1] line 1500", 1500))


# ---- a whole game over the link ----------------------------------------------------------------------------------


PLAYER = r"""
'use strict';
var real = globalThis.setTimeout;
globalThis.setTimeout = function (fn) { return real(fn, 0); };   // the page holds its pauses for no time
require(process.argv[2]);
var PokeShark = globalThis.PokeShark;
var tables = 0, done = false;
var client = new PokeShark.Client(function (message) { process.stdout.write(JSON.stringify(message) + '\n'); });
client.changed = function () {
    if (!done && client.model && client.model.result !== null) {
        done = true;
        real(function () {
            process.stdout.write(JSON.stringify({done: true, tables: tables, reading: PokeShark.read(client)}) + '\n');
            process.exit(0);
        }, 0);
    }
};
process.stdin.setEncoding('utf8');
var buffer = '';
process.stdin.on('data', function (chunk) {
    buffer += chunk;
    var at;
    while ((at = buffer.indexOf('\n')) >= 0) {
        var line = buffer.slice(0, at);
        buffer = buffer.slice(at + 1);
        if (!line) continue;
        var message = JSON.parse(line);
        if (message.kind === 'table') tables += 1;
        client.take(message);
        if (message.kind === 'form' && !client.lastSetup) { client.start(START); client.setAuto(true); }
    }
});
"""


def played(setup: TableSetup) -> Table:
    """A table played to its end the way a page under 托管 plays it: pauses acknowledged, the spectator's stops
    answered, and the computer's answer wherever the player is asked."""
    table = Table(setup, presentation=True, pace=pacing.Pacer())
    table.start()
    while table.pending is not None:
        request = table.pending
        answer = table.computer_answer() if request.kind in (PLAY, "prompt") else {"type": "next" if request.kind == "spectate" else "presented"}
        table.step(request.id, answer, seat=HUMAN)
    return table


@unittest.skipUnless(_node() is not None, "needs node")
class WholeGameTests(unittest.TestCase):

    def test_the_page_plays_a_whole_game_over_the_link_under_托管_to_the_end_the_desktop_page_comes_to(self):
        room = tempfile.TemporaryDirectory(prefix="shark_whole_")
        self.addCleanup(room.cleanup)
        data = Path(room.name) / "data"
        player = Path(room.name) / "player.js"                 # the page in node: its clock holds nothing
        player.write_text(PLAYER + "\nvar START = " + json.dumps(FIVE) + ";\n", encoding="utf-8")
        process = subprocess.Popen([_node(), str(player), str(SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, encoding="utf-8")
        watchdog = threading.Timer(120, process.kill)
        watchdog.start()
        try:
            def send(message):
                process.stdin.write(json.dumps(message) + "\n")
                process.stdin.flush()
            link = SharkLink(send, data_dir=data)
            link.hello()
            done = None
            for _ in range(20000):
                line = process.stdout.readline()
                if not line:
                    break
                message = json.loads(line)
                if message.get("done"):
                    done = message
                    break
                link.handle(message)
            with contextlib.suppress(OSError, ValueError):       # the page may have gone already
                process.stdin.close()
            self.assertEqual(process.wait(timeout=30), 0, process.stderr.read()[-2000:])
        finally:
            watchdog.cancel()
            if process.poll() is None:
                process.kill()
                process.wait(timeout=30)
            for pipe in (process.stdin, process.stdout, process.stderr):
                with contextlib.suppress(OSError, ValueError):
                    pipe.close()
        self.assertIsNotNone(done, "the page did not come to the end of the game")
        kept = records.read(data)
        self.assertEqual((done["tables"], len(kept), kept[0]["where"]), (519, 1, "standalone"))
        self.assertEqual(fingerprint(link.table), fingerprint(played(TableSetup(**FIVE))))
        self.assertEqual(done["reading"]["overlay"], {
            "title": "你输了", "text": "内奸赢了", "facts": "打了 65 回合" + GAP + "·" + GAP + "种子 20261207",
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}})
        told = [event for event in link.table.events(HUMAN) if event["kind"] == "log"]
        self.assertEqual((len(done["reading"]["log"]), done["reading"]["bar"]["context"], done["reading"]["top"]["turn"],
                          done["reading"]["top"]["autoOn"]), (len(told), "对局结束。", "对局结束", True))
        self.assertEqual(done["reading"]["log"][:1], ["[0] 正式对局已建立，使用108张标准牌组。"])


if __name__ == "__main__":
    unittest.main()

"""The page's script (``pokeshark/web/shark.js``) run in node against the desktop page, against what the server
takes, and with a game of its own.

``shark.js`` is three parts.  ``PokeShark.read`` and ``PokeShark.readForm`` say what the page shows; ``Client``
decides what a click or the clock answers; the rest draws into an element and connects the WebSocket.  The first
two are run here in node:

- what the page reads is what the desktop page shows for the same models -- the seven samples of
  ``tests/shark_views/`` and models of real stops made as ``tests/test_shark_ui.py`` makes them -- after the same
  clicks: every word, every tool tip, whether each thing can be clicked, and what is chosen;
- the page's copy of the rules of a click (``plan``, ``Choice`` and the clicks of ``Client``, which are
  ``pokeshark/presenter.py``'s) is held to the presenter's on random walks of clicks over the stops of real games;
- what the client answers: a pause is held as long as the model says, the speed and the clock of a test are
  its own, 认输 and 离开 are asked for twice, a refusal is said;
- the client plays a whole game over a real ``SharkLink``, to the same end as the desktop page does.

What the third part does with the elements is looked at in a headless browser by hand; no test of this repository
drives it.  node has to be on the PATH, and PyQt5 for the cases that compare with the desktop; what is missing is
skipped.
"""
from __future__ import annotations

import html
import json
import os
import random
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
from pokeshark.table import PLAY, PROMPT, HUMAN, Table, TableSetup, fingerprint  # noqa: E402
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
ZHENG = "skill:zhiheng:choose"
DUEL_SEED = 20261210                  # the games of the region of skills are played from this seed


def _node():
    return shutil.which("node")


def _run(cases, head=None, tail=None):
    """What the driver prints for ``cases``, run in node (the cases are bound to INPUT of the program): ``head`` is the
    driver and ``tail`` what it is told to do with the cases -- those of the readings unless others are given."""
    program = cases if isinstance(cases, str) else json.dumps(cases)
    result = subprocess.run([_node(), "-", str(SCRIPT)], input=(DRIVER if head is None else head) + "\nvar INPUT = " + program + ";\n"
                            + (RUN if tail is None else tail),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, encoding="utf-8")
    if result.returncode != 0:
        raise AssertionError("node failed:\n" + result.stderr[-3000:])
    return json.loads(result.stdout)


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
        step.state = {note: client.note, warn: client.warn, status: client.status, armed: client.armed, choice: client.choice.data(),
                      lines: client.lines.length, gone: client.gone, auto: client.auto, speed: client.speed, last: client.lastSetup,
                      bubbles: Object.assign({}, client.bubbles)};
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
        else if (name === 'seat') client.clickSeat(id);
        else if (name === 'skill') client.clickSkill(id);
        else if (name === 'button') client.clickButton(id);
        else if (name === 'use') client.use();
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
    """One seat as it is drawn.  The painter's words are read in their order -- the kingdom, the role, the name, the
    points of vigour once there are more than four, the four slots, the cards in hand, the judgement area and the words
    at the right -- and each is held to what the seat says; a name too long for its room is elided by the painter, so
    there what it began as is taken."""
    seat = widget.seat()
    words = _painted(widget, seat_ui)
    rest = words[1:]                                   # after the kingdom

    def near(drawn, whole):
        return drawn == whole or (drawn.endswith("…") and whole.startswith(drawn[:-1]))

    assert words[0] == seat["hero"]["kingdom_name"], words
    role = ""
    if seat["role_name"] or (widget._identities and not seat["me"]):
        role = rest.pop(0)
        assert role == (seat["role_name"] or "？"), words
    assert near(rest.pop(0), seat["hero"]["name"]), words
    tally = []
    if seat["max_hp"] > len(seat["slots"]):            # more than four points: x/y, no dots
        tally = [rest.pop(0), rest.pop(0)]
        assert tally == [str(seat["hp"]), f"/{seat['max_hp']}"], words
    slots = []
    for slot in seat["slots"]:
        whole = slot["card"]["name"] if slot["card"] else slot["name"]
        assert near(rest.pop(0), whole), (words, slot)
        slots.append({"name": whole, "filled": slot["card"] is not None,
                      "tip": "装备：" + seat_ui.card_words(slot["card"]) if slot["card"] else slot["name"]})
    assert rest.pop(0) == str(seat["hand"]), words
    judge = []
    for index, letter in enumerate(seat_ui.judge_letters(seat)):
        assert rest.pop(0) == letter, words
        card = seat["judge"][min(index, len(seat["judge"]) - 1)]
        judge.append({"letter": letter, "tip": "判定区：" + seat_ui.card_words(card)})
    right = rest[0] if rest else ""
    assert not rest[1:], words
    bubble = widget._bubble
    role_kind = "named" if seat["role_name"] else ("unknown" if role == "？" else "none")
    return {"id": seat["id"], "order": seat["order"], "dead": not seat["alive"], "current": seat["current"], "bubble": bubble,
            "name": seat["hero"]["name"], "kingdom": seat["hero"]["kingdom_name"], "colour": seat["hero"]["colour"], "you": bool(seat["me"]),
            "dying": seat["alive"] and seat["hp"] <= 0,   # the name is written in the colour of danger then
            "role": "" if role_kind == "none" else role, "roleKind": role_kind,
            "roleColour": seat["role_colour"] or "#9aa7b9", "hp": seat["hp"], "maxHp": seat["max_hp"], "tally": tally, "slots": slots,
            "hand": seat["hand"], "judge": judge, "right": right, "danger": right == "阵亡" or bool(bubble),
            "targetable": widget.targetable(), "targeted": widget.targeted(), "tip": _plain(widget.toolTip())}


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
        "skills": [{"id": skill_id, "text": widget.text(), "kind": widget.objectName(),
                    "on": kind == "button" and widget.isEnabled(),      # a tag is never on, however enabled its label is
                    "active": kind == "button" and widget.isChecked(), "tip": widget.toolTip()}
                   for widget, skill_id, kind in page.skills._shown],
        "hand": [{"id": card["id"], "name": page.hand.face(card["id"]).card()["name"], "clickable": page.hand.face(card["id"]).clickable(),
                  "dim": page.hand.face(card["id"])._dim, "chosen": page.hand.face(card["id"])._chosen,
                  "offered": page.hand.face(card["id"])._offered, "tip": page.hand.face(card["id"]).toolTip()}
                 for card in page.model()["hand"]],
        "bar": {"context": bar.context(), "note": bar.lbl_note.text() if bar.lbl_note.isVisible() else "",
                "buttons": [{"id": option_id, "text": bar.button(option_id).text(), "card": not bar.button(option_id).icon().isNull(),
                             "look": bar.button(option_id).objectName(), "checked": bar.button(option_id).isChecked(),
                             "tip": bar.button(option_id).toolTip()} for option_id in bar.options()],
                "word": bar.btn_use.text(), "use": bar.btn_use.isVisible(), "useOn": bar.btn_use.isEnabled(), "useTip": bar.btn_use.toolTip(),
                "cancel": bar.btn_cancel.isVisible(), "cancelOn": bar.btn_cancel.isEnabled(), "cancelTip": bar.btn_cancel.toolTip(),
                "end": bar.btn_end.isVisible(), "skip": bar.btn_skip.isVisible()},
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
    elif name == "seat":
        page._seat_clicked(id_)
    elif name == "skill":
        page._skill_clicked(id_)
    elif name == "button":
        page._button_clicked(id_)
    elif name == "use":
        page._use_clicked()
    elif name in ("cancel", "end", "skip"):
        {"cancel": page._cancel_clicked, "end": page._end_clicked, "skip": page._skip_clicked}[name]()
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
        several answers, a stop whose stage shows nothing of its own, one where a seat loses vigour -- and the stops
        that show the region of skills and the line under the hand: 奇袭 chosen by its button, 仁德 and 激将 of the lord,
        观星 asked, 观星排序 (its answers carry pictures), and a prompt answered with a card outside the hand."""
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
        duel = dict(mode="duel", difficulty="medium", seed=DUEL_SEED)
        five = dict(mode="five_player_identity", difficulty="medium", seed=DUEL_SEED)

        def outside(model):                             # a prompt whose answer is a card that is not in the hand
            mine = {card["id"] for card in model["hand"]}
            return any(option["card"] and option["card"]["id"] not in mine for option in model["request"]["options"])

        found["ganning"] = _stop(dict(duel, hero="ganning"), PLAY)
        found["liubei"] = _stop(dict(five, hero="liubei", identity="lord"), PLAY)
        found["guanxing"] = _stop(dict(duel, hero="zhugeliang"), PROMPT, "guanxing")
        found["order"] = _stop(dict(mode="duel", difficulty="medium", hero="zhugeliang", seed=BASE_SEED + 3), PROMPT, "guanxing_order",
                                yes_to=("guanxing",))            # the game tests/test_shark_ui.py takes it from
        found["icons"] = _stop(dict(mode="five_player_identity", difficulty="medium", seed=BASE_SEED), PROMPT, where=outside)
        return found

    def cases(self):
        made, live = self.made, self.live
        play = made["play"]
        first = next(card["id"] for card in play["hand"] if card["usable"])
        flash = next(card["id"] for card in made["prompt"]["hand"] if card["option"])
        ganning = live["ganning"]
        club = next(card["id"] for card in ganning["hand"] if card["name"] == "决斗" and card["suit"] == "clubs")
        other = next(seat["id"] for seat in ganning["seats"] if not seat["me"])
        cards = [card["id"] for card in live["zhiheng"]["hand"] if card.get("option")]
        order, icons = live["order"]["request"]["options"], live["icons"]["request"]["options"]
        form = {"form": made["setup"], "stats": STATS, "name": self.theme.name}
        return [
            ("opening", {"models": [made["opening"]]}),
            ("play", {"models": [play], "do": ["card:" + first, "card:" + first, "cancel"]}),
            ("prompt", {"models": [made["prompt"]], "do": ["card:" + flash, "cancel", "cancel"]}),
            ("discard", {"models": [made["discard"]], "do": ["card:" + made["discard"]["hand"][0]["id"]]}),
            ("spectate", {"models": [made["spectate"]]}),
            ("result", {"models": [made["result"]]}),
            ("制衡 is played by its button", {"models": [live["duel"]], "do": ["card:" + live["duel"]["hand"][0]["id"], "cancel", "skill:zhiheng"]}),
            ("what 制衡 goes on to ask", {"models": [live["zhiheng"]], "do": ["card:" + cards[0], "card:" + cards[1], "cancel", "use"]}),
            ("奇袭 by its button, a card, and a seat", {"models": [ganning], "do": ["skill:qixi", "card:" + club, "seat:" + other, "cancel"]}),
            ("仁德 and 激将 of the lord", {"models": [live["liubei"]]}),
            ("观星 is asked: its button is the yes", {"models": [live["guanxing"]], "do": ["skill:guanxing", "skill:guanxing"]}),
            ("观星排序: answers with pictures", {"models": [live["order"]], "do": ["button:" + order[1]["id"]]}),
            ("a prompt answered with a card outside the hand", {"models": [live["icons"]], "do": ["button:" + icons[0]["id"]]}),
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
        one after each step, what it answered for each step, and what it holds as chosen."""
        page = page_module.SharkPage(settings=dict(case.get("settings", {})), data_dir=self.room / "data",
                                     embedded=bool(case.get("embedded")), pace=pacing.Pacer())   # the speed is read back
        page.resize(1136, 772)
        page.show()
        self.app.processEvents()
        answered, out = [], []

        def note(extra=None):
            item = {"reading": _form_reading(page) if page.showing_setup() else _reading(page),
                    "answered": list(answered), **(extra or {})}
            if not page.showing_setup():
                item["choice"] = page.choice.data()
            out.append(item)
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
                if "choice" in want:
                    problems += [f"{name}, step {index}: the choice differs: {line}"
                                 for line in differences(want["choice"], have["state"]["choice"])]
        self.assertEqual(problems, [])
        # the end of the game is laid over the table: the words of the model, and the seed the model carries
        result = self.made["result"]
        self.assertEqual(overlays, {"result": {
            "title": result["result"]["title"], "text": result["result"]["text"],
            "facts": "打了 " + str(result["result"]["turns"]) + " 回合" + GAP + "·" + GAP + "种子 " + str(result["seed"]),
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}}})


def _stop(setup: dict, kind: str, prompt: str | None = None, where=None, yes_to=()) -> dict:
    """The model of the first stop of ``kind`` (of the prompt ``prompt``, one that ``where`` accepts) of a game from
    ``setup``; the computer answers every request on the way there, and yes to the prompts ``yes_to``."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    theme, transition, after = presenter.Theme.load(), table.start(), 0
    while transition.request is not None:
        model = presenter.game_view(table, theme, after=after)
        after = model["seq"]
        if transition.request.kind == kind and (prompt is None or transition.request.prompt == prompt) and (
                where is None or where(model)):
            return model
        answer = {"type": "choice", "ids": ["yes"]} if transition.request.prompt in yes_to else table.computer_answer(transition.request)
        transition = table.step(transition.request.id, answer)
    raise AssertionError(f"the game has no stop {prompt or kind}")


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
        first, almost, gone, card, option, end, skip = self.play(models=[spectate], do=["wait:1099", "wait:1", "card:x", "button:x", "end", "skip"])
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

    def test_in_the_play_phase_a_card_is_chosen_and_the_key_that_confirms_plays_it(self):
        play = self.samples["play"]
        number = play["request"]["id"]
        free = next(item for item in play["request"]["actions"] if item["card"] and not item["targets"])
        aimed = next(item for item in play["request"]["actions"] if item["card"] and item["targets"])
        nothing = dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None)
        first, chosen, came_up, nothing_sent, end, end_again, skip = self.play(
            models=[play], do=["card:" + free["card"]["id"], "card:" + free["card"]["id"], "use", "end", "end", "skip"])
        self.assertEqual((first["sent"], first["state"]["choice"], first["reading"]["bar"]["useOn"]), ([], nothing, False))
        self.assertEqual((chosen["sent"], chosen["state"]["choice"]["cards"], chosen["reading"]["bar"]["useOn"], chosen["reading"]["bar"]["useTip"]),
                         ([], [free["card"]["id"]], True, "使用【闪电】"))
        self.assertEqual((came_up["state"]["choice"], came_up["reading"]["bar"]["useOn"]), (nothing, False))   # clicked again: it comes up
        self.assertEqual((nothing_sent["sent"], end["sent"], end_again["sent"], skip["sent"]),
                         ([], self.answer_to(number, {"type": "end"}), [], []))           # each request is answered once
        # a card that is for a seat: 使用 waits until one is chosen; a seat clicked again is let go
        first, chosen, too_soon, aimed_at, let_go, aimed_again, played = self.play(
            models=[play], do=["card:" + aimed["card"]["id"], "use", "seat:" + aimed["targets"][0], "seat:" + aimed["targets"][0],
                               "seat:" + aimed["targets"][0], "use"])
        self.assertEqual((first["sent"], chosen["sent"], chosen["state"]["choice"]["cards"], chosen["reading"]["bar"]["cancelOn"]),
                         ([], [], [aimed["card"]["id"]], True))
        self.assertEqual((too_soon["sent"], too_soon["reading"]["bar"]["useOn"]), ([], False))
        self.assertEqual((aimed_at["state"]["choice"]["targets"], aimed_at["reading"]["bar"]["useOn"], aimed_at["reading"]["bar"]["useTip"]),
                         (aimed["targets"], True, "使用【乐不思蜀】" + GAP + "→ 黄盖"))
        self.assertEqual((let_go["state"]["choice"]["targets"], let_go["reading"]["bar"]["useOn"]), ([], False))
        self.assertEqual((aimed_again["reading"]["bar"]["useOn"], played["sent"]), (True, self.answer_to(number, {"type": "action", "id": aimed["id"]})))

    def test_in_a_prompt_an_answer_goes_down_until_the_key_that_confirms_and_取消_declines_the_prompt(self):
        prompt, discard, zhiheng = self.samples["prompt"], self.samples["discard"], self.zhiheng
        number = prompt["request"]["id"]
        flash = next(item for item in prompt["hand"] if item["option"])
        nothing = dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None)
        down = dict(nothing, chosen=[flash["option"]])
        first, chosen, up, down_again, played, end, skip = self.play(
            models=[prompt], do=["card:" + flash["id"], "card:" + flash["id"], "card:" + flash["id"], "use", "end", "skip"])
        self.assertEqual((first["sent"], first["state"]["choice"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"],
                          first["reading"]["bar"]["cancelTip"]), ([], nothing, False, True, "放弃响应"))
        self.assertEqual((chosen["sent"], chosen["state"]["choice"], chosen["reading"]["bar"]["useOn"], chosen["reading"]["bar"]["useTip"]),
                         ([], down, True, "打出【闪】（hearts:K）"))
        self.assertEqual((up["state"]["choice"], up["reading"]["bar"]["useOn"]), (nothing, False))
        self.assertEqual((down_again["state"]["choice"], played["sent"]), (down, self.answer_to(number, {"type": "choice", "ids": [flash["option"]]})))
        self.assertEqual([step["sent"] for step in (end, skip)], [[], []])
        # 取消 first puts what was chosen back, and declines the prompt only when nothing of it was
        _, chosen, cleared, declined, again = self.play(models=[prompt], do=["card:" + flash["id"], "cancel", "cancel", "cancel"])
        self.assertEqual([step["sent"] for step in (chosen, cleared, declined, again)],
                         [[], [], self.answer_to(number, {"type": "choice", "ids": ["pass"]}), []])
        self.assertEqual((cleared["state"]["choice"], cleared["reading"]["bar"]["cancelOn"]), (nothing, True))
        # a prompt that takes one answer (the discard phase; its key says 弃置): a card takes the place of the one that was down
        cards = [item["id"] for item in discard["hand"] if item.get("option")]
        first, one, other, played = self.play(models=[discard], do=["card:" + cards[0], "card:" + cards[1], "use"])
        self.assertEqual((first["sent"], first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"]), ([], "弃置", False))
        self.assertEqual((one["state"]["choice"]["chosen"], one["reading"]["bar"]["useTip"]), (["discard:card:spades_A_standard_1"], "闪电 spades:A"))
        self.assertEqual((other["state"]["choice"]["chosen"], other["reading"]["bar"]["useTip"]), (["discard:card:hearts_A_standard_1"], "桃园结义 hearts:A"))
        self.assertEqual(played["sent"], self.answer_to(discard["request"]["id"], {"type": "choice", "ids": ["discard:card:hearts_A_standard_1"]}))
        # one that takes several keeps what is down, in the order it went down, until its key
        cards = [item["id"] for item in zhiheng["hand"] if item.get("option")]
        one, two, one_again, played, again = self.play(models=[zhiheng], do=["card:" + cards[0], "card:" + cards[1], "card:" + cards[0], "use", "use"])[1:]
        self.assertEqual([step["state"]["choice"]["chosen"] for step in (one, two, one_again)],
                         [["discard:card:spades_A_standard_2"], ["discard:card:spades_A_standard_2", "discard:card:spades_2_standard_2"],
                          ["discard:card:spades_2_standard_2"]])
        self.assertEqual((one["sent"], two["sent"], one_again["sent"]), ([], [], []))
        self.assertEqual((two["reading"]["bar"]["word"], two["reading"]["bar"]["useTip"]), ("弃置", "决斗 spades:A；雌雄双股剑 spades:2"))
        self.assertEqual((played["sent"], again["sent"]),
                         (self.answer_to(zhiheng["request"]["id"], {"type": "choice", "ids": ["discard:card:spades_2_standard_2"]}), []))
        _, one, cleared, nothing_sent = self.play(models=[zhiheng], do=["card:" + cards[0], "cancel", "use"])
        self.assertEqual((one["reading"]["bar"]["useOn"], cleared["state"]["choice"]["chosen"], cleared["reading"]["bar"]["useOn"],
                          nothing_sent["sent"]), (True, [], False, []))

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


# ---- the page's copy of the rules of a click -------------------------------------------------------------------------


WALKS = r"""
'use strict';
require(process.argv[2]);
var PokeShark = globalThis.PokeShark;
function work() {
    return INPUT.map(function (test) {
        var sent = [];
        var client = new PokeShark.Client(function (message) { sent.push(message); }, {
            clock: {set: function () { return 0; }, clear: function () {}},
            store: {get: function () { return null; }, set: function () {}}
        });
        client.take({v: 1, kind: 'table', view: test.model});
        return test.steps.map(function (what) {
            var name = what.split(':')[0], id = what.slice(name.length + 1), before = sent.length;
            if (name === 'card') client.clickCard(id);
            else if (name === 'seat') client.clickSeat(id);
            else if (name === 'skill') client.clickSkill(id);
            else if (name === 'button') client.clickButton(id);
            else if (name === 'use') client.use();
            else if (name === 'cancel') client.cancel();
            else throw new Error('no such step: ' + what);
            return {choice: client.choice.data(), plan: PokeShark.plan(client.model, client.choice),
                    answers: sent.slice(before).map(function (message) { return message.answer; })};
        });
    });
}
"""
WALK_RUN = "process.stdout.write(JSON.stringify(work()));\n"
CLICKS = {"card": presenter.click_card, "seat": presenter.click_seat, "skill": presenter.click_skill,
          "button": presenter.click_button, "use": presenter.use, "cancel": presenter.cancel}
WALK_SEED = 20261210
"""Games whose every stop waited for the person is walked on: heroes whose skills take a card, a seat, two seats or
nothing, a lord's, a pair used as one, in the three modes."""
WALK_GAMES = [
    dict(mode="duel", difficulty="medium", hero="guanyu", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="ganning", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="liubei", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="sunquan", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="zhugeliang", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="zhangliao", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="diaochan", identity="lord", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="caocao", identity="lord", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="zhangfei", identity="lord", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="liubei", identity="rebel", seed=WALK_SEED),
    dict(mode="two_heroes", difficulty="medium", hero="sunquan", seed=WALK_SEED + 1),
    dict(mode="duel", difficulty="medium", hero="zhenji", seed=WALK_SEED + 2),
    dict(mode="duel", difficulty="medium", hero="huangyueying", seed=WALK_SEED + 3),
    dict(mode="duel", difficulty="medium", hero="huanggai", seed=WALK_SEED + 4),
    dict(mode="duel", difficulty="medium", hero="xuchu", seed=WALK_SEED + 5),
    dict(mode="duel", difficulty="medium", hero="simayi", seed=WALK_SEED + 6),
]


def _stops_of(setup: dict) -> list[dict]:
    """Every stop of a game at which the person has to answer, the model without its log."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    theme = presenter.Theme.load()
    transition, after, found = table.start(), 0, []
    while transition.request is not None:
        model = presenter.game_view(table, theme, after=after)
        after = model["seq"]
        if presenter.waits_for_person(model):
            found.append(dict(model, log=[], sounds=[]))
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    return found


def _walk_click(model: dict, choice, what: str):
    name, _, id_ = what.partition(":")
    return CLICKS[name](model, choice, id_) if name in ("card", "seat", "skill", "button") else CLICKS[name](model, choice)


def _make_walk(rng: random.Random, model: dict, length: int = 10) -> list[str]:
    """Steps of clicks until one of them answers: mostly what can be clicked now, sometimes anything, sometimes a key."""
    choice = presenter.Choice()
    choice.sync(model)
    mine = next(seat for seat in model["seats"] if seat["me"])
    steps = []
    for _ in range(length):
        view = presenter.plan(model, choice)
        good, any_ = [], []
        good += ["card:" + card_id for card_id in view["clickable"]]
        good += ["seat:" + seat_id for seat_id in view["targetable"]]
        good += ["button:" + button["id"] for button in view["buttons"]]
        for entry in view["skills"]:
            (good if entry["on"] else any_).append("skill:" + entry["id"])
        any_ += ["card:" + card["id"] for card in model["hand"]]
        any_ += ["seat:" + seat["id"] for seat in model["seats"]]
        any_ += ["card:nope", "seat:nope", "skill:nope", "button:nope"]
        if model["request"]["kind"] == PROMPT:
            any_ += ["button:" + option["id"] for option in model["request"]["options"]]
            any_ += ["skill:" + skill["id"] for skill in mine["hero"]["skills"]]
        roll = rng.random()
        if roll < 0.08:
            step = "use"
        elif roll < 0.18:
            step = "cancel"
        else:
            step = rng.choice(good if good and roll < 0.9 else any_)
        steps.append(step)
        if _walk_click(model, choice, step) is not None:
            break                                   # the request is answered: the walk is over
    return steps


def _python_walk(model: dict, steps: list[str]) -> list[dict]:
    """What the presenter comes to on each step: the choice as it stands after the click, and the plan of it."""
    choice = presenter.Choice()
    choice.sync(model)
    out = []
    for what in steps:
        answer = _walk_click(model, choice, what)
        out.append({"choice": choice.data(), "plan": json.loads(json.dumps(presenter.plan(model, choice))),
                    "answers": [answer] if answer is not None else []})
    return out


@unittest.skipUnless(_node() is not None, "needs node")
class MirrorTests(unittest.TestCase):
    """The page's copy of the rules of a click is ``pokeshark/presenter.py``'s.  On every stop of the games of
    ``WALK_GAMES`` at which the person has to answer, a random walk of clicks -- a card, a seat, a skill's button, a
    button of the line, 使用 or 取消 -- is done on a ``presenter.Choice`` and on the client in node; after every step
    the choice, the whole plan and what was answered are the same.  The walks are drawn by ``WALK_SEED``, so that the
    same walks come every time."""

    def test_on_every_step_of_every_walk_the_choice_the_plan_and_the_answer_are_the_presenter_s(self):
        stops = [stop for setup in WALK_GAMES for stop in _stops_of(setup)]
        rng = random.Random(WALK_SEED)
        cases = [{"model": model, "steps": _make_walk(rng, model)} for model in stops]
        expected = [_python_walk(case["model"], case["steps"]) for case in cases]
        got = _run(cases, WALKS, WALK_RUN)
        self.assertEqual(len(got), len(cases))
        problems = []
        for index, (case, want, have) in enumerate(zip(cases, expected, got)):
            self.assertEqual(len(have), len(case["steps"]), f"stop {index}")
            lines = differences(want, have, "step")
            if lines:
                request = case["model"]["request"]
                problems.append(f"stop {index} ({request['kind']} {request['prompt']!r}), steps {case['steps']}: " + "; ".join(lines[:4]))
        self.assertEqual(problems[:10], [])
        # what was walked: stops of both kinds, thousands of steps, and walks that came to an answer
        self.assertGreaterEqual(len(cases), 500)
        self.assertEqual({case["model"]["request"]["kind"] for case in cases}, {"play", "prompt"})
        self.assertGreaterEqual(sum(len(case["steps"]) for case in cases), 3000)
        self.assertGreaterEqual(sum(1 for record in expected if record[-1]["answers"]), 100)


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

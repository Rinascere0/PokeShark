"""The page's script (``pokeshark/web/shark.js``) run in node against the desktop page, against what the server
takes, and with a game of its own.

``shark.js`` is three parts.  ``PokeShark.read`` and ``PokeShark.readForm`` say what the page shows; ``Client``
decides what a click or the clock answers; the rest draws into an element and connects the WebSocket.  The first
two are run here in node (the battle's show, ``Show``, is the third part's fourth piece: ``tests/test_shark_show.py``
runs it):

- what the page reads is what the desktop page shows for the same models -- the eight samples of
  ``tests/shark_views/`` and models of real stops made as ``tests/test_shark_ui.py`` makes them -- after the same
  clicks: every word, every tool tip, whether each thing can be clicked, and what is chosen; since the user's UI review
  of 2026-12-11 that holds too for what the review asked for: the top bar with the phases of a turn, the plates with
  their badges, the hint over the hand, the log by turns with the sign of each line, the two levels of the log, whether
  the log stands open, and the sprite of a hero the theme has no portrait of; and since the user's sixth list of 2026-12-12
  for a prompt whose cards are all the person's own, answered in the hand with no tray -- the cards of mine it offers that
  are not in the hand standing in the row of the hand on loan, with where each lies --, the word of a slot of the equipment
  that holds nothing, the person's own plate among the seats a prompt is answered with, and the host told when a game
  comes onto the page;
- the page's copy of the rules of a click (``plan``, ``Choice`` and the clicks of ``Client``, which are
  ``pokeshark/presenter.py``'s) is held to the presenter's on random walks of clicks over the stops of real games -- and since
  2026-12-25 its copy of the rules of a card dragged to where it is used (``Client.dragOf``, ``Client.dropCard``) with them: where a
  step may drag any card of the hand anywhere; what the pointer's way there looks like on an element is looked at in a browser;
- what the client answers: a pause is held as long as the model says, the speed and the clock of a test are
  its own, 认输 and 离开 are asked for twice, a refusal is said;
- the client plays a whole game over a real ``SharkLink``, to the same end as the desktop page does;
- the page's own layout -- how the seats stand by the room there is, at which size the cards of the hand are drawn --
  is the desktop page's (``LayoutTests``): what the script keeps to itself is read from a copy of it (``_inside``).

What the third part does with the elements is looked at in a headless browser by hand; no test of this repository
drives it (what the show asks the elements for is read off the show itself, in ``tests/test_shark_show.py``).  node has
to be on the PATH, and PyQt5 for the cases that compare with the desktop; what is missing is skipped.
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
from pokeshark.engine.skills import SKILLS                                    # noqa: E402
from tests.test_shark_presenter import BASE_SEED as _BASE_SEED, FIVE as _FIVE, SEGMENT_GAMES  # noqa: E402
from tests.test_shark_presenter import card as _piece, first_stop as _first_stop, marks_walk, page_five_table, with_a_loan  # noqa: E402
from pokeshark.server import VERSION, SharkLink                               # noqa: E402
from pokeshark.table import PLAY, PROMPT, HUMAN, Refused, Table, TableSetup, fingerprint  # noqa: E402
from tests import frozen_ai, sample_views                                     # noqa: E402
from tests.test_contention_cards import chain_models as _chain_models  # noqa: E402
from tests.test_environment_pages import dismantle_model as _env_dismantle, models as _env_models  # noqa: E402

try:
    from PyQt5.QtCore import QPoint
    from PyQt5.QtGui import QPainter, QPixmap
    from PyQt5.QtWidgets import QApplication, QLabel
except ImportError:                                       # pragma: no cover
    QPainter = None
from pokeshark.ui import page as page_module                                 # noqa: E402
from pokeshark.ui import seat as seat_ui                                      # noqa: E402
from pokeshark.ui import table_view as view_ui                                # noqa: E402
from pokeshark.ui import tray as tray_ui                                       # noqa: E402
from pokeshark.ui import art as art_ui                                         # noqa: E402
from pokeshark.ui import card as card_ui                                       # noqa: E402
from pokeshark.ui import fx as fx_ui                                            # noqa: E402
from pokeshark.ui import hand as hand_ui                                       # noqa: E402
from pokeshark.ui import panels as panels_ui                                   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "pokeshark" / "web" / "shark.js"
PAGE = ROOT / "pokeshark" / "web" / "index.html"
BASE_SEED = 20261207
GAP = chr(0x3000)                  # the full-width space the page writes between two things
FIVE = {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning", "identity": "rebel", "seed": BASE_SEED}
JIANREN_SEED = 20261200             # 剑刃's three prompts in one game of the frozen computer (2026-12-20;
                                    # rescanned 2026-12-23: the pool of ``all`` grew the pack 七域传说)

JIANREN = {"mode": "five_player_identity", "difficulty": "medium", "seed": JIANREN_SEED, "hero": "kartana", "hero_pool": "all"}
THE_END = {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal", "turns": 65}
STATS = {"games": 3, "win": 1, "loss": 1, "draw": 1, "unfinished": 0}
ZHENG = "skill:zhiheng:choose"
SPRITES = "/assets/pkm/"
"""Where a host keeps sprites for the heroes the theme has no portrait of, in the readings: the page's script is told so
(``sprites`` of a case) and the desktop page is given a directory of the test's with a picture for each of them."""
GIF = (b"GIF89a\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00!\xff\x0bNETSCAPE2.0"
       b"\x03\x01\x00\x00\x00!\xf9\x04\x00\x0a\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x08\x04\x00\x01"
       b"\x04\x04\x00!\xf9\x04\x01\x0a\x00\x01\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00"
       b"\x00\x00\x00\x00\x00\x00\x08\x04\x00\x01\x04\x04\x00;")
"""A picture of one pixel: what stands for a sprite in the directory of the test."""
DUEL_SEED = 20261210                  # the games of the region of skills are played from this seed


def setUpModule():
    """The games whose stops these tests compare are played by the computer of the starting point of the plan of the
    AI (``tests/frozen_ai.py``): what is compared here is what the two pages read, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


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
    var sent = [], waits = clock(), told = [];
    var client = new PokeShark.Client(function (message) { sent.push(message); }, {
        clock: waits, embedded: !!test.embedded, sprites: test.sprites,
        playing: test.playing === false ? null : function (on) { told.push(on); },   // what the host is told: a game came onto the page, or went off it
        store: test.store ? {get: function (key) { return key in test.store ? test.store[key] : null; },
                            set: function (key, value) { test.store[key] = String(value); }} : undefined
    });
    var steps = [];
    var snapshot = function (extra) {
        var step = Object.assign({}, extra);
        step.reading = client.screen === 'setup'
            ? (client.codexOn ? PokeShark.readCodex(client) : PokeShark.readForm(client))
            : (client.model ? PokeShark.read(client) : null);
        step.sent = sent.splice(0);
        step.left = waits.left();
        step.screen = client.screen;
        step.kept = test.store ? JSON.parse(JSON.stringify(test.store)) : null;
        step.told = test.playing === false ? null : told.slice();
        step.blocks = client.logShown();              // the log as the page shows it, block by block (heads and lines)
        step.state = {note: client.note, warn: client.warn, status: client.status, armed: client.armed, choice: client.choice.data(),
                      lines: client.lines.length, gone: client.gone, auto: client.auto, speed: client.speed, last: client.lastSetup,
                      bubbles: Object.assign({}, client.bubbles), queue: client.queue.slice(),
                      logLevel: client.logLevel, logOpen: client.logOpen,
                      marks: Object.assign({}, client.marks), way: client.chosen.marks};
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
        // a card of the hand dragged to where it is used (2026-12-25): drop:<card>@<where> -- the table (``PokeShark.TABLE``), a seat, or
        // nowhere; what letting it go there comes to is the client's (``Client.dropCard``), the pointer's way there the page's
        else if (name === 'drop') client.dropCard(id.slice(0, id.indexOf('@')), id.slice(id.indexOf('@') + 1));
        else if (name === 'seat') client.clickSeat(id);
        else if (name === 'skill') client.clickSkill(id);
        else if (name === 'button') client.clickButton(id);
        // the zone is everything before the last colon: a zone of a pile of mine is pile:<the pile's id>
        else if (name === 'tray') client.clickTray(id.slice(0, id.lastIndexOf(':')), Number(id.slice(id.lastIndexOf(':') + 1)));
        else if (name === 'tray-row') client.clickTrayRow(id);
        else if (name === 'use') client.use();
        else if (name === 'cancel') client.cancel();
        else if (name === 'end') client.end();
        else if (name === 'skip') client.skip();
        else if (name === 'resign') client.twoStep('resign');
        else if (name === 'leave') client.twoStep('leave');
        // the one key of the speed (2026-12-18): pressed as often as it takes to come to the speed the step names
        else if (name === 'speed') { var order = [1, 2, 4], presses = 0;
            while (client.speed !== Number(id) && presses < 3) { client.cycleSpeed(); presses += 1; } }
        else if (name === 'auto') client.setAuto(!client.auto);
        // the key 简易 (2026-12-29): simple:on, simple:off -- every card of the page drawn as paper while it is on
        else if (name === 'simple') client.setSimple(id === 'on');
        // the keys of the log (Page.clicked of shark.js): the one on the line above the table turns the log over from the state
        // shown (Client.toggleLog; ``wide`` of the case says whether the page is wide enough for the log), the strip's « opens
        // and its » shuts; the two levels say which is shown
        else if (name === 'log') client.toggleLog(!!test.wide);
        else if (name === 'open') client.setLogOpen(true);
        else if (name === 'shut') client.setLogOpen(false);
        else if (name === 'level') client.setLogLevel(Number(id));
        else if (name === 'mode' || name === 'difficulty' || name === 'pool' || name === 'pack' || name === 'hero' || name === 'identity') client.choose(name, id);
        else if (name === 'again') client.again();
        else if (name === 'back') client.leaveGame();
        // the marks of identity (2026-12-29): the way chosen among the settings of the game (marks:auto / marks:manual -- the user's
        // second word of that day; kept, and told to the server where a game of identities is on and marks by another way); the
        // player's mark on a seat (mark:<seat>@<role> -- no role, and the mark is cleared): the server is told, and the model comes
        // again (``take``)
        else if (name === 'marks') client.setMarks(id);
        else if (name === 'mark') client.mark(id.slice(0, id.indexOf('@')), id.slice(id.indexOf('@') + 1));
        // the codex (图鉴, 2026-12-17): the key of the set-up opens it, its own goes back; a tab, a group in it, an entry
        // in that, the way a name on a line names (codex-go, its ids tab/group/entry) and back to the list on a phone
        else if (name === 'codex') client.openCodex();
        else if (name === 'codex-close') client.closeCodex();
        else if (name === 'codex-tab') client.codexGo({tab: id}, false);
        else if (name === 'codex-group') client.codexGo({tab: client.codexView && client.codexView.tab, group: id}, false);
        else if (name === 'codex-entry') client.codexGo({tab: client.codexView && client.codexView.tab,
                                                        group: client.codexView && client.codexView.group, entry: id}, true);
        else if (name === 'codex-go') { var way = id.split('/'); client.codexGo({tab: way[0], group: way[1], entry: way[2]}, true); }
        else if (name === 'codex-list') client.codexGo(client.codexView, false);
        else if (name === 'start') client.start({mode: client.mode().id, difficulty: client.difficulty().id, hero: client.chosen.hero,
                                                 identity: client.mode().identities ? client.chosen.identity : '',
                                                 pool: client.poolWritten(),      // as the key 开始对局 sends it: with the packs that are on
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
        # the script mounts the page on its own; ``__SPRITES__`` is where the game's own server writes the path it gives the
        # sprites of the host from (``serve.py``), and nothing where it was told of no directory
        self.assertRegex(html_text, r'<script src="shark.js" data-ws="/ws" data-art="/art/" data-sprites="__SPRITES__"></script>')
        for name in ("shark.js", "shark.css"):
            self.assertTrue((SCRIPT.parent / name).is_file(), name)
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", script)                   # no word of the model is ever parsed as markup
        self.assertNotIn("eval(", script)
        # what the lobby of the host gives the page, to be told when a game comes onto the page, is the client's to say
        # (2026-12-12, the user's sixth list, item 4); and how the stylesheet marks a slot of the equipment that holds nothing
        # (item 6) -- the word of the slot in the colour of what is disabled on the whole card, nothing on the compact one --
        # and keeps the back of a hand seen from outside as tall as a card in the tray of a seat's slots (item 3)
        self.assertIn("sprites: options.sprites, playing: options.playing});", script)
        self.assertIn("this.playing = options.playing || null;", script)
        self.assertIn("el('span', 'sk-equip-slot', slot.slot)", script)
        style = (SCRIPT.parent / "shark.css").read_text(encoding="utf-8")
        self.assertIn(".sk-equip.is-empty { visibility: visible; justify-content: center; background: none; box-shadow: none; color: var(--sk-disabled); }", style)
        self.assertIn(".sk-plate.is-compact .sk-equip.is-empty { visibility: hidden; }", style)
        self.assertIn(".sk-tray--areas .sk-tray-item.sk-tray-hidden { margin-top: 16px; padding-top: 0; }", style)
        self.assertIn(".sk-tray--areas .sk-tray-item.sk-tray-hidden .sk-tray-caption { top: -16px; }", style)
        # mobile redesign (2026-12-13): single-screen landscape (primary) + portrait layouts, slide-over log drawer with
        # backdrop and clear 关闭 close button, compact mini trays on phones, and clearing only left/top (not cssText) so
        # opponent plates keep --kingdom, --role and --sk-portrait on phones
        self.assertIn("node.style.left = '';", script)
        self.assertIn("node.style.top = '';", script)
        self.assertIn("nodes.logScrim = el('div', 'sk-log-scrim');", script)
        self.assertIn("el('span', 'sk-shut-word', '关闭')", script)
        self.assertIn("--sk-phone-mode: tall;", style)
        self.assertIn("--sk-phone-mode: wide;", style)
        self.assertIn(".sk-own > .sk.is-playing { height: 100vh; height: 100dvh; min-height: 0; overflow: hidden; }", style)
        self.assertIn(".sk.sk-embedded.is-playing { height: 100%; min-height: 0; min-width: 0; overflow: hidden; }", style)
        # the browser's fullscreen (2026-12-13, like web/pbe.js of the host): an icon-only key between the speeds and
        # the danger keys, born hidden and shown where the browser has the fullscreen at all; the figure is painted
        # for every button with data-fs in the page's element, and a closed page is not painted any more
        self.assertIn("nodes.full = button('sk-full', 'fullscreen', '');", script)
        self.assertIn("nodes.full.hidden = true;", script)
        self.assertIn("fullscreen.watch(this.element);", script)
        self.assertIn("else if (act === 'fullscreen') fullscreen.toggle();", script)
        self.assertIn("fullscreen.forget(this.element);", script)
        self.assertIn(".sk-top .sk-full { display: inline-flex; align-items: center; justify-content: center; min-width: 30px; padding: 4px 9px; }", style)
        # the UI kit's colours since 2026-12-20 (pokeshark/ui/theme.py has the same): the bright gold is its own token
        self.assertIn('.sk-top .sk-full[aria-pressed="true"] { color: var(--sk-highlight); border-color: var(--sk-highlight); }', style)
        # the layout of the kit (2026-12-20, 角色区域使用横向信息卡片 and 结算提示做成胶囊): a broad card is one grid, its portrait square at the
        # left (as large as the table had room for: --broad, which the script says on the plate with the plate's own size) and the rows
        # beside it; a sprite of the host stands at its own size; the sentence of the stage is a pill on a desk and bare words on a
        # phone; the brand of the top bar is the kit's on a desk
        self.assertIn(".sk-plate.is-broad .sk-seat {\n    display: grid; padding: 5px 5px 13px;\n"
                     "    grid-template-columns: var(--broad) 8px 136px;", style)
        self.assertIn(".sk-plate.is-broad .sk-portrait { grid-area: 1 / 1 / 5 / 2; align-self: start; width: var(--broad); height: var(--broad); margin: 0; }",
                     style)
        self.assertIn(".sk-plate.is-broad .sk-plate-name { grid-area: 1 / 3; display: flex; align-items: center; height: auto; margin: 0; font-size: var(--b-name); line-height: 1.15; }",
                     style)
        self.assertIn(".sk-plate.is-broad .sk-plate-hand { position: static; flex: none; margin-left: auto; height: auto; font-size: max(12px, var(--b-dot)); }",
                     style)
        self.assertIn(".sk-plate.is-broad .sk-equips { grid-area: 3 / 3 / 5 / 4; margin: 0; column-gap: 4px; grid-template-rows: minmax(0, 1fr) minmax(0, 1fr); }",
                     style)
        self.assertIn(".sk-plate.is-broad .sk-equip { align-self: center; height: min(calc(100% - 2px), 30px); margin: 0; }", style)
        self.assertIn(".sk-sprite { position: absolute; left: 50%; top: 50%; width: auto; height: auto; max-width: 100%; max-height: 100%; "
                     "transform: translate(-50%, -50%); pointer-events: none; }", style)
        self.assertIn(".sk-stage:not(.is-short) .sk-stage-text {\n    justify-self: center; width: auto; max-width: 100%; padding: 5px 15px; "
                     "border: 1px solid #987c4d95; border-radius: 20px;", style)
        self.assertIn("    .sk-stage:not(.is-short) .sk-stage-text { justify-self: stretch; width: 100%; padding: 0; border: 0; border-radius: 0; "
                     "background: none; font-size: 12px; line-height: 1.25; }", style)
        self.assertIn('.sk-title { font-family: Georgia, "Times New Roman", serif; font-size: 22px; font-weight: 700; letter-spacing: -0.4px; color: #e5c27c; }',
                     style)
        self.assertIn("    .sk-title { font-family: inherit; font-size: 16px; font-weight: 600; letter-spacing: 0; color: inherit; }", style)
        self.assertIn("if (broad) plates[index].style.setProperty('--broad', kind + 'px');", script)
        self.assertIn("node.style.removeProperty('--broad');", script)

    def test_the_rim_of_what_a_face_writes_is_a_layer_under_the_words(self):
        """手机端出现另一个问题：点数全部变成亮白色了 (2026-12-20, the user's word on their phone).  What is written over the picture of a
        face -- its rank, the name under the pill -- takes a rim (ui/card.py, ``write``: a path stroked with the rim, then filled).  On
        the web the rim was ``-webkit-text-stroke`` on the word with ``paint-order: stroke fill``, which not every browser honours on
        text: one that paints the stroke OVER the fill drew the rank of every face white, its ink covered by the rim -- emulated in
        headless Chromium with ``paint-order: normal``: dark 124 / light 1974 in the box of a rank of 12 px on a phone and 676 / 7425 in
        one of 24 px on a desk, where the page as it was had 990 / 948 and 4119 / 3683.  So the size of the font was not the cause: the
        order of the painting was.  Now the rim is a layer of its own UNDER the word (``rimmed`` of shark.js: the same lines once more,
        absolutely over the whole of the word, ``.sk-rim``), and the word itself is filled above it: the same picture in either browser
        (990 / 948 and 4119 / 3683 with and without the emulation).  How it looks is seen in pictures; the tests have no layout, so what
        is pinned is that no rule of the page asks for ``paint-order`` on text again and that the three words of a face are made by
        ``rimmed``."""
        script = SCRIPT.read_text(encoding="utf-8")
        style = (SCRIPT.parent / "shark.css").read_text(encoding="utf-8")
        # no rule of the style sheet paints a stroke before a fill by ``paint-order``: on text not every browser honours it (the one
        # place the script still asks for it is the sign of the suit, an SVG shape, where every browser does)
        self.assertNotIn("paint-order", style)
        self.assertEqual(re.findall(r"paintOrder", script), ["paintOrder"])
        self.assertIn(".sk-card.has-face .sk-card-rank, .sk-card.has-face .sk-card-name { color: var(--sk-face-ink); isolation: isolate; }", style)
        self.assertIn(".sk-card.has-face .sk-card-rank { position: relative; }", style)
        self.assertIn("    position: absolute; inset: 0; z-index: -1; color: var(--sk-face-rim); pointer-events: none; user-select: none;\n"
                      "    -webkit-text-stroke: calc(1.6px * var(--u)) var(--sk-face-rim);", style)
        # the rank in the pill, the name on one line under it and the name two letters on a line: each in two layers
        self.assertEqual(script.count("rimmed('"), 3)
        for made in ("var number = rimmed('span', 'sk-card-rank', [rank]);",
                     "var whole = rimmed('div', 'sk-card-name is-at-left', [name]);",
                     "var lines = rimmed('div', 'sk-card-name is-at-left', rows);"):
            self.assertIn(made, script)
        # and nothing else makes them: the makers of the words of a PAPER card are where they were (one rank, one name; the other
        # three ``'sk-card-name'`` are in the two lists of what is taken off a card before it is drawn again and in the list of what the
        # fitting measures -- 4 is what a grep of the script counts)
        self.assertEqual(script.count("el('span', 'sk-card-rank'"), 1)
        self.assertEqual(script.count("'sk-card-name'"), 4)
        self.assertEqual(script.count("'sk-card-name is-at-left'"), 2)          # both made by ``rimmed``

    def test_what_a_face_writes_is_held_to_its_pill_and_not_to_a_box_from_the_edges(self):
        """数字还是特别小，像上标一样 (2026-12-20, the user's word on the preview, the second time that day: 牌面左上角的花色和点数字体
        加大，目前在手牌区看不清太小了 was the first).  After the hand is on the page ``Page.prototype.fitWords`` measures what each card
        writes and makes a word smaller, a pixel at a time, until it is inside the card: ``CARD_SAFE`` hundredths of the card's height
        from its edges, on paper.  A card whose picture is the whole front of it writes nothing in such a box: its rank stands IN the
        pill of the picture, about the middle of it -- 15 hundredths of the card's height under its top, where the box begins at
        8 -- and its name under the pill, from the pill's left edge (5 hundredths from the card's).  So neither was ever inside the box,
        and the rank of every such card of the HAND came down to 6 px (the sign of the suit is a picture and kept its size): on the web
        page alone, for the stage, the piles and the tray never come to that pass, and the desktop page has none.  For those cards the box
        begins where the pill does, and the rank is held across only (the pill's height ``placeInFace`` has given it); a paper card is
        held as before.  The page here is one of boxes that answer as the cards do, laid out as ``placeInFace`` and ``placeCorner``
        lay a word on the wide card; what it prints is what a browser measured by the probes of the round."""
        if _node() is None:
            self.skipTest("node is not on the PATH")
        got = _run({"line": "    root.PokeShark.inside = {fitWords: Page.prototype.fitWords};"}, "", FIT_WORDS)
        self.assertEqual(got, {
            "face_whole": ["sk-card-rank 21px", "sk-card-name 26px"],      # the rank in the pill and the name under it: as written
            "face_strip": ["sk-card-rank 21px", "sk-card-name 23px"],      # under the next card too, as wide as what is seen of it
            "face_over_pill": ["sk-card-name 6px"],                       # a name over the pill is held to stand under it
            "paper": ["sk-card-rank 21px", "sk-card-tag 6px"],            # a paper card: the box from the edges, as before
        })


INSIDE_LOAD = r"""
'use strict';
var fs = require('fs'), os = require('os'), path = require('path');
var text = fs.readFileSync(process.argv[2], 'utf8');
var mark = '    root.PokeShark.mount = mount;\n';
if (text.split(mark).length !== 2) throw new Error('shark.js does not have, once, the line after which the tests read what it keeps to itself');
var room = fs.mkdtempSync(path.join(os.tmpdir(), 'shark-inside-')), copy = path.join(room, 'shark.js');
fs.writeFileSync(copy, text.replace(mark, mark + INPUT.line));
require(copy);
fs.unlinkSync(copy);
fs.rmdirSync(room);
"""
"""The first part of ``INSIDE`` (and of ``FIT_WORDS``): the script is read again from a copy with one line more, ``INPUT.line``, that
puts on ``PokeShark.inside`` what the test reads; the copy goes as soon as it is read."""

INSIDE = INSIDE_LOAD + r"""
var inside = PokeShark.inside, out = {kept: {}, results: []};
INPUT.kept.forEach(function (name) { out.kept[name] = inside[name]; });
INPUT.calls.forEach(function (call) {
    out.results.push(inside[call.name].apply(call.page ? {flows: function () { return call.page.flows; }} : null, call.args));
});
process.stdout.write(JSON.stringify(out));
"""

FIT_WORDS = INSIDE_LOAD + r"""
var inside = PokeShark.inside, unit = 180 / 110, x = 100, y = 300, w = 128, h = 180;
var pill = [0.0496, 0.0384, 0.369, 0.1307], left = pill[0] * w, top = pill[1] * h, down = (pill[3] - pill[1]) * h;
var glyph = 0.72 * down, pad = unit, middle = y + top + down / 2;
// a word as the page lays it out.  In a row beside the suit (``row``: the rank in the pill) its box is as tall as its size, about the
// middle of the pill.  Else a block: its top and its height stand still, its right edge is the nearer of its width and its letters
function word(size, where) {
    var node = {style: {fontSize: size + 'px'}, at: where};
    node.getBoundingClientRect = function () {
        var now = parseFloat(node.style.fontSize);
        if (where.row) return {left: where.x, top: where.middle - now / 2, right: where.x + 0.55 * now, bottom: where.middle + now / 2};
        return {left: where.x, top: where.y, right: where.x + Math.min(where.w, where.letters * now), bottom: where.y + where.high};
    };
    return node;
}
function card(face, reveal, words) {
    return {offsetWidth: w, offsetHeight: h, dataset: {reveal: reveal ? String(reveal) : ''},
            classList: {contains: function (name) { return face && name === 'has-face'; }},
            skCard: {face: {corner: pill}}, words: words,
            getBoundingClientRect: function () { return {left: x, top: y, right: x + w, bottom: y + h, width: w, height: h}; },
            querySelector: function (selector) { return words[selector.slice(1)] || null; }};
}
function fitted(node) {
    inside.fitWords({querySelectorAll: function () { return [node]; }});
    return Object.keys(node.words).map(function (kind) { return kind + ' ' + node.words[kind].style.fontSize; });
}
var rank = function () { return word(21, {row: true, x: x + left + pad + glyph + unit, middle: middle}); };
var out = {
    // a card of the hand whose picture is its whole front, seen whole: the rank in the pill at 21 px, the name of one letter under
    // the pill at 26 px (as ``placeInFace`` writes them for this pill)
    face_whole: fitted(card(true, 0, {'sk-card-rank': rank(),
                                      'sk-card-name': word(26, {x: x + left, y: y + top + down + 1.8 * unit, w: w - 8 * unit - left, letters: 1, high: 17 * unit})})),
    // the same card under the next one, 68.4 px of it seen: the name of four letters two on a line at 23 px, as wide as what is seen
    face_strip: fitted(card(true, 68.4, {'sk-card-rank': rank(),
                                        'sk-card-name': word(23, {x: x + left, y: y + top + down + 2.5 * unit, w: 68.4 - 2.5 * unit - left, letters: 4, high: 30 * unit})})),
    // a name that stands over the pill, where nothing of a face is written
    face_over_pill: fitted(card(true, 0, {'sk-card-name': word(16, {x: x + left, y: y + top, w: 60, letters: 3, high: 17 * unit})})),
    // a paper card: its rank on the first line, a tag too near the foot of the card
    paper: fitted(card(false, 0, {'sk-card-rank': word(21, {x: x + 8 * unit + 11.5 * unit + 2 * unit, y: y + 8 * unit, w: 40, letters: 0.6, high: 21}),
                                  'sk-card-tag': word(10, {x: x + 8 * unit, y: y + 170, w: 60, letters: 2, high: 12})}))
};
process.stdout.write(JSON.stringify(out));
"""
"""A page of boxes that answer as the cards of the page do -- a card of the wide size whose words stand where ``placeInFace`` and
``placeCorner`` put them --, given to ``Page.prototype.fitWords``: what each word's size came to (``LayoutTests``).  The boxes of the
page are what was measured in a browser by the probes of the round; the numbers it prints are what was pinned."""

KEPT = {
    "CARD_SIZES": "CARD_SIZES", "HAND_WHOLE": "HAND_WHOLE", "LOG_ICONS": "LOG_ICONS", "LOG_MARK": "LOG_MARK",
    "HINT_CARD_SEATS": "HINT_CARD_SEATS", "HINT_SKILL_SEATS": "HINT_SKILL_SEATS", "LOG_FROM": "LOG_FROM", "TRAY_LEAST": "TRAY_LEAST",
    "SEAT": "SEAT", "PLATE": "PLATE", "SHORT": "SHORT", "TOP_ROW": "TOP_ROW", "ROW_PILES": "ROW_PILES", "HAND_SIDE": "HAND_SIDE",
    "HAND_GAP": "HAND_GAP", "HAND_HEIGHT": "HAND_HEIGHT", "HAND_RAISED": "HAND_RAISED", "HAND_BOTTOM": "HAND_BOTTOM",
    "choose": "Page.prototype.choose", "rowsOf": "rowsOf", "handSize": "Page.prototype.handSize", "loanStep": "Page.prototype.loanStep",
    "HAND_SHRUNK": "HAND_SHRUNK", "HAND_LEAST": "HAND_LEAST", "HAND_READABLE": "HAND_READABLE", "LOAN_GAP": "LOAN_GAP",
    "PHONE_CARD": "PHONE_CARD", "phoneHandLayout": "phoneHandLayout", "SEAT_CELLS": "SEAT_CELLS",
    "SETTLED": "SETTLED", "WIDE": "WIDE", "WIDE_LEAST": "WIDE_LEAST", "WIDE_HEIGHT": "WIDE_HEIGHT", "WIDE_ROW": "WIDE_ROW",
    "WIDE_READABLE": "WIDE_READABLE", "BROAD_FRAME": "BROAD_FRAME", "BROAD_ROOM": "BROAD_ROOM", "BROAD_DOWN": "BROAD_DOWN",
    "BROAD_LEAST": "BROAD_LEAST", "BROAD_MOST": "BROAD_MOST", "BROAD_STEP": "BROAD_STEP", "PILL": "PILL", "STAGE_SIDE": "STAGE_SIDE",
    "UP_SIDE": "UP_SIDE", "aroundSplit": "aroundSplit", "stageLeast": "stageLeast", "STAGE_ROOM": "STAGE_ROOM",
    "STAGE_WIDE": "STAGE_WIDE", "STAGE_HAND": "STAGE_HAND", "SPRITE_ALIASES": "SPRITE_ALIASES",
    "SETTLEMENT_PROMPTS": "SETTLEMENT_PROMPTS",
}
"""What of the script the tests read by name (``_inside``), and how each is written in the script."""


BOX_OF = INSIDE_LOAD + r"""
var inside = PokeShark.inside, out = [];
function box(four) { return {left: four[0], top: four[1], right: four[0] + four[2], bottom: four[1] + four[3], width: four[2], height: four[3]}; }
function card(one) {
    // a card of the stage as the page measures it: its box on the window now, the names it wears, and -- where it is laid in the page --
    // where the stage puts it and the box of the stage (its ``offsetParent``)
    var rect = box(one.rect), node = {offsetWidth: one.place ? one.place[2] : 0, offsetHeight: one.place ? one.place[3] : 0,
                offsetLeft: one.place ? one.place[0] : 0, offsetTop: one.place ? one.place[1] : 0,
                offsetParent: one.place ? {getBoundingClientRect: function () { return box(INPUT.stage); }} : null,
                getBoundingClientRect: function () { return rect; },
                classList: {contains: function (name) { return one.names.indexOf(name) >= 0; }}};
    var got = inside.boxOf(node);
    out.push([got.left, got.top, got.width, got.height]);
}
INPUT.cards.forEach(card);
process.stdout.write(JSON.stringify(out));
"""
"""The box a copy flies to (``boxOf`` of ``shark.js``), read in node for cards of boxes that answer as the page's do (``LayoutTests``):
the boxes are what was measured in a browser by the probe of the round."""

def _inside(names, calls=()):
    """What the script keeps to itself: ``names`` (``KEPT``), read in node, and what the functions among them say for
    ``calls`` (``{"name": ..., "args": [...], "page": {"flows": False}}``: ``page`` says, for one that asks its page
    whether the style sheet lays the table out in rows, that it does not -- a desk).  The script puts on ``PokeShark`` only
    what a page needs, and none of this: a page finds it out by its element, which node has not.  So the script is read
    again from a copy with one line more, after its last line, that puts these on ``PokeShark.inside``; the copy goes as soon
    as it is read."""
    line = "    root.PokeShark.inside = {" + ", ".join(f"{name}: {KEPT[name]}" for name in names) + "};"
    return _run({"line": line, "kept": list(names), "calls": list(calls)}, "", INSIDE)     # INPUT is bound before the tail runs


# ---- what the desktop page shows ---------------------------------------------------------------------------------


def _painted(widget, module, brush=None):
    """The words the painter of ``widget`` writes, in their order.  A seat, the stage and the piles paint their words
    (no label there to read), so the painter is asked: its ``drawText`` is replaced, for one painting, by one that
    writes them down first.  Where ``brush`` is given it takes what the painter did that no word says -- the colour each
    word is written in (``colours``, beside the words) and the colour of every line it draws (``lines``): a name struck
    out, a plate hatched."""
    said = []

    class Recorder(QPainter):
        def drawText(self, *args):
            if isinstance(args[-1], str):
                said.append(args[-1])
                if brush is not None:
                    colour = self.pen().color()
                    brush["colours"].append((colour.name(), colour.alpha()))
            return super().drawText(*args)

        def drawLine(self, *args):
            if brush is not None:
                colour = self.pen().color()
                brush["lines"].append((colour.name(), colour.alpha()))
            return super().drawLine(*args)

    picture = QPixmap(widget.size())
    picture.fill()
    with mock.patch.object(module, "QPainter", Recorder):
        widget.render(picture)
    return said


def _plain(words):
    """The rich text of a tool tip as its lines."""
    return [line for line in (html.unescape(re.sub(r"<[^>]+>", "", part)) for part in words.split("<br/>")) if line]


def _sprite(widget, base):
    """The sprite of the hero of the seat on ``widget`` as the page's script says of it (``spriteOf`` of shark.js) for a host
    that keeps its sprites at ``base``: None where the theme has a portrait of the hero, where the page was not told of a
    directory of the host's, or where the hero's id is not a name a file may have; else where that file is served from --
    the name the assets keep it under, where that is another than its id (``SPRITE_ALIASES``)."""
    seat = widget.seat()
    address = seat_ui.sprite_address(seat["hero"])
    pictures = art_ui.of(widget)
    if seat["hero"].get("art") or base is None or address is None or pictures is None or not pictures.has(address):
        return None
    return base + address[len(art_ui.SPRITE):] + ".gif"


def _plate(widget, sprites=SPRITES):
    """One seat as it is drawn (ui/seat.py).  The painter's words are read in their order -- the kingdom and the role as
    badges over the corners of the portrait (the role only where the seat has one: named, or a question mark where the mode
    hides it and the seat is not mine); the hero's name; x/y once the seat has more points of vigour than the row holds as
    dots; how many cards it holds; for each slot that holds a card the rank of the card and -- on the whole card and on the
    broad one (2026-12-20) -- its name, and for a slot that holds nothing its word in the colour of what is disabled on the
    whole card (2026-12-12) and on the broad one, nothing on the compact one; the letters of the judgement area and the chips
    of the foot of the portrait;
    and last 阵亡 once the seat has fallen, or what the seat lost for a moment -- and each is held to what the seat says; a
    name too long for its room is elided by the painter, so there what it began as is taken.
    While what the seat lost stands over the portrait nothing else of the foot is painted (2026-12-11: it stood over the
    slots, and the cards in hand were written last, in the corner of the foot).
    The chips are drawn as far as they fit and those that do not are counted: how many fit depends on the font, so what is
    held is how they stand to each other -- those drawn are the first of the seat's chips, and the count is of the rest.
    What no word says is held by its colour: the name of a card marked 切裂 in a slot is written as what is disabled and
    has a line through it, and a seat whose card lies face down has its plate hatched."""
    seat = widget.seat()
    mark = seat.get("mark")             # the mark of identity the seat wears, where the page marks (None in a model without marks)
    spec = widget.spec()                # the measures of the card as it is drawn: the whole one's, the compact one's, or a broad card's own
    brush = {"colours": [], "lines": []}
    words = _painted(widget, seat_ui, brush)
    at = 0

    def near(drawn, whole):
        # the plate cuts a name that is too long by an ellipsis; Qt paints it as「…」with the page's font and as「...」without one
        cut = drawn[:-1] if drawn.endswith("…") else (drawn[:-3] if drawn.endswith("...") else None)
        return drawn == whole or (cut is not None and whole.startswith(cut))

    assert words[at] == seat["hero"]["kingdom_name"], words        # the kingdom is a badge now, whatever the name's length
    at += 1
    # the role: named where it is known; else the mark of identity (2026-12-29), by the automatic way (a guess, with its question
    # mark) or the player's own; else a question mark where the mode hides it and the seat is not mine -- the word the plate paints
    label = widget._role_label()
    role_kind = widget.role_look() or "none"
    role = label[0] if label is not None else ""
    if label is not None:
        assert words[at] == role, words
        at += 1
    assert near(words[at], seat["hero"]["name"]), words
    at += 1
    tally = []
    if seat["max_hp"] > seat_ui.POINTS:                 # more points than the row holds as dots (five): x/y
        assert words[at] == f"{seat['hp']}/{seat['max_hp']}", words
        tally = [str(seat["hp"]), f"/{seat['max_hp']}"]
        at += 1
    assert words[at] == str(seat["hand"]), words        # how many cards the seat holds, at the right of its vigour
    at += 1
    bubble = widget._bubble
    slots, struck = [], False
    for slot in seat["slots"]:
        whole = slot["card"]["name"] if slot["card"] else slot["name"]
        cut = slot["card"] is not None and seat["cut"] is not None and seat["cut"]["id"] == slot["card"]["id"]
        if slot["card"]:
            # a slot that holds a card paints the card: the rank, then on the whole card the name (the compact card has the
            # sign and the rank alone)
            rank = str(slot["card"]["rank"] or "")
            assert words[at] == rank, (words, slot)
            at += 1
            if spec.equip_named:
                assert near(words[at], whole), (words, slot)
                # marked 切裂 (利刃): the card does nothing -- its name in the colour of what is disabled, with a line through it
                assert (brush["colours"][at] == (seat_ui.theme.TOKENS["disabled"], 255)) == cut, (words, slot)
                at += 1
            struck = struck or cut
        elif spec.equip_named:
            # a slot that holds nothing has the word of the slot where its chip would be, in the colour of what is disabled
            # (2026-12-12, the user's sixth list, item 6; from 2026-12-11 nothing was painted there); on the compact card nothing
            assert (words[at], brush["colours"][at]) == (slot["name"], (seat_ui.theme.TOKENS["disabled"], 255)), (words, slot)
            at += 1
        slots.append({"name": whole, "filled": slot["card"] is not None, "cut": cut,
                      # the card in the slot as the plate draws it: the sign of its suit, its rank, its name -- and, since
                      # 2026-12-29, what holding the chip down says (``Page.infoPress``): its id and what it does
                      "card": {"id": slot["card"]["id"], "suit": slot["card"]["suit"], "red": bool(slot["card"]["red"]),
                               "rank": str(slot["card"]["rank"] or ""), "name": slot["card"]["name"],
                               "text": slot["card"].get("text") or ""} if slot["card"] else None,
                      "slot": slot["name"],          # the word of the slot: the tool tip's where it holds a card
                      # what the mouse resting on the slot says: the word of the slot, then the card; nothing where it holds none
                      "tip": f"{slot['name']}：{seat_ui.card_words(slot['card'])}" if slot["card"] else ""})
    tokens = seat_ui.theme.TOKENS
    assert ((tokens["danger"], 255) in brush["lines"]) == struck, words       # the line through the name of a cut card
    # over the foot of the portrait: the judgement area, then the chips of the line of marks (the first of the seat's chips as
    # far as they fit, then one counting those that do not: marks_of) -- and last what the seat lost, or 阵亡
    judge, tail = [], words[at:]
    if bubble:
        # a seat that fell in the very blow that is told wears 阵亡 over its portrait too, before the line of what it lost (the end of
        # the game of ``_marked_end`` is told on such a plate)
        assert tail[1:] == [] or tail[:-1] == ["阵亡"], words
        assert near(tail[-1], bubble), words
    else:
        for index, letter in enumerate(seat_ui.judge_letters(seat)):
            assert tail[index] == letter, words
            card = seat["judge"][min(index, len(seat["judge"]) - 1)]
            # what holding the letter down says (``Page.infoPress``): the card by its id, its name and what it does
            judge.append({"letter": letter, "tip": "判定区：" + seat_ui.card_words(card),
                          "card": {"id": card["id"], "name": card["name"], "text": card.get("text") or ""}})
        tail = tail[len(judge):]
        if not seat["alive"]:                           # a seat that has fallen: 阵亡 over its portrait
            assert tail[-1:] == ["阵亡"], words
            tail = tail[:-1]
        names = [chip["name"] for chip in seat["chips"]]
        counted = [word for word in tail if word.startswith("+")]
        assert counted in ([], tail[-1:]), (words, names)
        fitted = tail[:-1] if counted else tail
        assert names[:len(fitted)] == fitted, (words, names)
        if counted:
            assert int(counted[0][1:]) == len(names) - len(fitted), (words, names)
    # a card turned over: the plate is hatched -- lines in the colour of the accent, faint
    assert any(colour == tokens["accent"] and alpha != 255 for colour, alpha in brush["lines"]) == bool(seat["turned"]), words
    return {"id": seat["id"], "order": seat["order"], "dead": not seat["alive"], "current": seat["current"], "bubble": bubble,
            "name": seat["hero"]["name"], "kingdom": seat["hero"]["kingdom_name"], "colour": seat["hero"]["colour"], "you": bool(seat["me"]),
            "art": seat["hero"].get("art"),          # the address of the portrait the theme has, or None
            "sprite": _sprite(widget, sprites),      # else the sprite the host keeps for the hero, where it said where
            "dying": seat["alive"] and seat["hp"] <= 0,   # the name is written in the colour of danger then
            "turned": bool(seat["turned"]),          # its card lies face down: the plate is hatched
            "role": role, "roleKind": role_kind,
            "roleColour": seat["role_colour"] or (mark["colour"] if mark else "#9aa7b9"), "hp": seat["hp"], "maxHp": seat["max_hp"], "tally": tally,
            # the marks of identity (2026-12-29): whether the seat can be marked, the mark shown -- by which way, and how sure the
            # automatic one is --, what that way believes of the seat, and the way the page marks by (None in a model without marks)
            "markable": bool(widget.markable()), "marks": (widget._marks or {}).get("mode"),
            "mark": {"role": mark["role"], "how": mark["how"], "sure": mark.get("sure")} if mark else None,
            "beliefs": [item["name"] + (" " + str(seat_ui._percent(item["sure"])) + "%" if "sure" in item else "") for item in seat.get("beliefs") or []],
            "armour": seat.get("armour", 0), "slots": slots,
            # what the skills of the wild kingdom left on the seat, as the model says of each chip
            "chips": [{"id": chip["id"], "kind": chip["kind"], "name": chip["name"], "tip": chip.get("tip") or ""} for chip in seat["chips"]],
            "hand": seat["hand"], "judge": judge, "fallen": not seat["alive"],
            "targetable": widget.targetable(), "targeted": widget.targeted(), "tip": _plain(widget.toolTip())}


def _reading(page, sprites=SPRITES):
    """What the desktop page shows now (a game being on it)."""
    bar, top, view = page.action_bar, page.top_bar, page.table_view
    stage, piles, model = view._stage, view._piles, page.model()
    over = presenter.is_over(model)
    tips = {"auto": top.btn_auto.toolTip(), "resign": top.btn_resign.toolTip(), "leave": top.btn_leave.toolTip()}
    turn, _, in_words = top.lbl_turn.text().partition(GAP)     # a narrow line writes the phase after the turn
    phases = model.get("phases") or []
    at = next((index for index, phase in enumerate(phases) if phase["id"] == model["phase"]), -1)
    painted = _painted(stage, view_ui)
    # each word is drawn twice, a shadow and then the word -- save the sentence of a stage that is not short: since 2026-12-20 it
    # stands in a pill and is drawn once; the targets under the cards keep their shadow
    paired = painted if stage.short() else painted[1:]
    assert paired[0::2] == paired[1::2], painted
    words = ([] if stage.short() else painted[:1]) + paired[1::2]
    log = page.log
    return {
        "top": {"title": top.lbl_title.text() if top.lbl_title.isVisible() else "", "mode": top.lbl_mode.text(),
                "turn": turn, "turnPhase": in_words or ("" if over else model["phase_name"]), "who": top.lbl_who.text(),
                # the phases of a turn as chips (ui/panels.py, ``TopBar``): the one the game is in, those before it, those after;
                # none where the game is over
                "phases": [{"id": phase["id"], "name": chip.toolTip(), "short": chip.text().lstrip(panels_ui.DONE),
                            "state": "none" if over or at < 0 else {"PhaseOn": "on", "PhaseDone": "done"}.get(chip.objectName(), "next")}
                           for phase, chip in zip(phases, top._phases) if not chip.isHidden()],
                # whether the player last had the log open or shut (nothing kept: None), and at which level it is shown
                "logOpen": page._log_choice, "logLevel": log.level(), "logTitle": log.lbl_title.text(),
                "logLevels": [log.btn_battle.text(), log.btn_all.text()],
                # the zone that stands over the whole table (the environment pack 万象天境; ``Field.tiles`` of
                # ui/panels.py and ``fieldOf`` of shark.js say the same; the tests compare them)
                "field": top.field_tiles(),
                "auto": top.btn_auto.isEnabled(), "autoOn": top.btn_auto.isChecked(), "resign": top.btn_resign.isEnabled(),
                "armed": top.armed(), "resignText": top.btn_resign.text(), "leaveText": top.btn_leave.text(), "speed": top.speed(),
                "simple": top.simple(),
                "tips": dict(tips, speed=top.btn_speed.toolTip(), simple=top.btn_simple.toolTip(), settings=top.btn_settings.toolTip())},
        "art": page.model().get("art"),               # the table, the card back, the frames of the keys, the font
        # the marks of identity: the way the page marks by, the roles a player may mark a seat with and -- since the settings of the
        # game -- what the setting is called and its two ways (None in a model without them)
        "marks": model.get("marks"),
        # the key of the settings of the game (2026-12-29, the user's word: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在
        # 主界面切换): its word, and whether it is shown -- where the game has something to set (its marks) and is not over
        "settings": {"word": top.btn_settings.text(), "shown": not top.btn_settings.isHidden()},
        "seats": [_plate(item, sprites) for item in view.plates()],
        "me": dict(_plate(page.my_plate, sprites),
                   **({"bench": [{"id": hero["id"], "name": hero["name"], "kingdom": hero["kingdom_name"], "colour": hero["colour"],
                                  "art": hero.get("art"), "hp": hero["hp"], "half_heart": bool(hero.get("half_heart"))}
                                 for hero in page.bench.heroes()]}
                      if page.bench.isVisible() else {})),
        "stage": {"words": words,
                  "cards": [{"id": face.card()["id"], "name": face.card()["name"], "art": face.card().get("art"), "face": face.card().get("face")}
                            for face in stage._faces if face.isVisible()],
                  "text": stage._text, "targets": stage._targets, "damage": stage._damage,
                "kind": stage._kind},
        "piles": {"words": _painted(piles, view_ui),
                  "top": {"id": piles._face.card()["id"], "name": piles._face.card()["name"], "art": piles._face.card().get("art"),
                          "face": piles._face.card().get("face")}
                  if piles._face.card() else None,
                  "tip": piles.toolTip()},
        "skills": [{"id": skill_id, "name": shown["name"], "text": widget.text(), "kind": widget.objectName(),
                    "sk_kind": shown["sk_kind"], "gained": shown["gained"], "spent": shown["spent"],
                    "on": kind == "button" and widget.isEnabled(),      # a tag is never on, however enabled its label is
                    "active": kind == "button" and widget.isChecked(), "tip": widget.toolTip()}
                   for widget, skill_id, kind, _tag, shown in page.skills._shown],   # what it says is the name and its tag (锁定技, ...)
        # the cards of the hand and, last, the cards of mine on loan in its row, each with where it lies (None in the hand)
        "hand": [{"id": card["id"], "name": page.hand.face(card["id"]).card()["name"], "art": page.hand.face(card["id"]).card().get("art"),
                  "face": page.hand.face(card["id"]).card().get("face"),
                  "from": card.get("from"),
                  "clickable": page.hand.face(card["id"]).clickable(),
                  "dim": page.hand.face(card["id"])._dim, "chosen": page.hand.face(card["id"])._chosen,
                  "offered": page.hand.face(card["id"])._offered, "tip": page.hand.face(card["id"]).toolTip()}
                 for card in page.hand.cards()],
        # the hint over the hand: a short line by the state of the game and under it what is chosen or what the prompt says of
        # it; the whole sentence that said where the player is (until 2026-12-11) is the tool tip of the hint (``context``)
        "bar": {"context": bar.context(), "hint": bar.hint(), "detail": bar.detail(), "note": bar.lbl_note.text() if bar.lbl_note.isVisible() else "",
                "buttons": [{"id": option_id, "text": bar.button(option_id).text(), "card": not bar.button(option_id).icon().isNull(),
                             "look": bar.button(option_id).objectName(), "checked": bar.button(option_id).isChecked(),
                             "tip": bar.button(option_id).toolTip()} for option_id in bar.options()],
                "word": page.keys.btn_use.text(), "use": page.keys.btn_use.isVisible(), "useOn": page.keys.btn_use.isEnabled(), "useTip": page.keys.btn_use.toolTip(),
                "cancel": page.keys.btn_cancel.isVisible(), "cancelOn": page.keys.btn_cancel.isEnabled(), "cancelTip": page.keys.btn_cancel.toolTip(),
                "end": page.keys.btn_end.isVisible(), "skip": page.keys.btn_skip.isVisible()},     # the keys answer beside the hand since 2026-12-11
        # the log by turns, a head over the lines of each (ui/panels.py, ``LogPanel``)
        "log": log.text().split("\n") if log.text() else [],
        "tray": _tray(page),
    }


def _tray(page):
    """What the tray of the desktop page shows now: None while it is away; else what it holds -- each thing by the
    answer it stands for, the card it shows, how many cards a hand seen from outside holds and the name of its slot --
    and whether it may be clicked and whether it is dim, chosen or marked."""
    tray = page.tray
    if not tray.isVisible():
        return None
    zones = []
    for zone_id, members in tray.zones():
        items = []
        for member in members:
            card = member.face.card() if member.face is not None else None
            items.append({"option": member.item["option"], "card": {"id": card["id"], "name": card["name"]} if card else None,
                          "count": member.item["count"], "label": member.caption or member.slot_name,
                          "clickable": member.may_click, "dim": member.dim(), "chosen": member.chosen(), "mark": member.item["mark"]})
        zones.append({"id": zone_id, "label": tray_ui.ZONE_LABELS.get(zone_id, ""), "items": items})
    return {"layout": tray.view()["layout"], "title": tray.title.text(), "message": tray.message.text(), "zones": zones}


def _form_reading(page):
    """What the desktop page shows before a game."""
    panel = page.setup_panel
    heroes, roles = panel.heroes, panel.roles
    title = panel.findChild(QLabel, "Title")
    warn = panel.lbl_warn.text() if panel.lbl_warn.isVisible() else ""
    return {"title": title.text() if title.isVisible() else "",
            "codex": panel.btn_codex.text() if panel.btn_codex.isVisible() else "",
            "art": presenter.art_view(page._theme),        # what the page draws with before a game too
            "modes": [[button.property("id"), button.text(), button.isChecked()] for button in panel._mode_buttons.buttons()],
            "note": panel.lbl_note.text(),
            "camps": panel.lbl_camps.text(),
            "difficulties": [[button.property("id"), button.text(), button.isChecked()] for button in panel._difficulty_buttons.buttons()],
        # the pools of heroes: a checkable button for each, saying the pool's name; its note is the button's tool tip
        "pools": [[button.property("id"), button.text(), button.isChecked()] for button in panel._pool_buttons.buttons()],
        "poolNotes": [button.toolTip() for button in panel._pool_buttons.buttons()],
        # the packs of the wild kingdom, and the pack of cards beside any pool (万象天境, 2026-12-23): a checkable button
        # for each, saying the pack's name; its note is the tool tip; a key of a pack of heroes is on the page while it is
        # their pool that is drawn from, one of a pack of cards beside any pool (``packShown`` per key, ``packsShown`` the line)
        "packs": [[button.property("id"), button.text(), button.isChecked()] for button in panel._pack_buttons.buttons()],
        "packNotes": [button.toolTip() for button in panel._pack_buttons.buttons()],
        "packShown": [button.isVisible() for button in panel._pack_buttons.buttons()],
        "packsShown": panel._packs_line.isVisible(),
            "heroes": [[heroes.itemData(index), heroes.itemText(index)] for index in range(heroes.count())], "hero": heroes.currentIndex(),
            "roles": [[roles.itemData(index), roles.itemText(index)] for index in range(roles.count())], "role": roles.currentIndex(),
            "rolesOn": roles.isEnabled(), "heroNote": _plain(panel.lbl_hero.text()), "seedTip": panel.seed.placeholderText(),
            # (the key of the pick of heroes read pick, pickWord and pickTip until 2026-12-29: the drawn hero asks the
            # pick now, and no key of its own stands on either set-up).  The arena (擂台) plays its draft by itself: the
            # row of the heroes -- the list with it -- is off the page, and the reading says so
            "pickForced": not panel._hero_holder.isVisible(),
            "warn": warn, "start": panel.btn_start.text(), "lobby": panel.btn_leave.isVisible(), "stats": panel.lbl_stats.text()}


def _drag(page, card_id, where):
    """Do on the desktop page what the driver's step ``drop:<card>@<where>`` does on the client: the mouse goes down on the card
    ``card_id`` of the hand, drags it (``_card_dragged``) and lets it go where the step names (``_card_dropped``; ``table`` is the
    stage, ``nowhere`` a corner of the page where nothing is) -- the drag of the page itself, without the pointer's way there."""
    face = page.hand.face(card_id)
    start = face.mapToGlobal(face.rect().center()) if face is not None else page.mapToGlobal(QPoint(1, 1))
    page._card_dragged(card_id, start + QPoint(3, 2))
    page._card_dropped(card_id, page.drag_point(presenter.TABLE if where == "table" else None if where == "nowhere" else where))


def _click(page, what):
    """Do on the desktop page what the driver's step ``what`` does on the client."""
    name, _, id_ = what.partition(":")
    if name == "card":
        page._card_clicked(id_)
    elif name == "drop":
        card_id, _, where = id_.partition("@")
        _drag(page, card_id, where)
    elif name == "seat":
        page._seat_clicked(id_)
    elif name == "skill":
        page._skill_clicked(id_)
    elif name == "button":
        page._button_clicked(id_)
    elif name == "tray":
        zone, _, index = id_.rpartition(":")           # the id of a zone of a pile of mine has a colon of its own (pile:flower)
        page._tray_clicked(zone, int(index))
    elif name == "tray-row":
        page._tray_row_clicked(id_)
    elif name == "use":
        page._use_clicked()
    elif name in ("cancel", "end", "skip"):
        {"cancel": page._cancel_clicked, "end": page._end_clicked, "skip": page._skip_clicked}[name]()
    elif name in ("resign", "leave"):
        (page.top_bar.btn_resign if name == "resign" else page.top_bar.btn_leave).click()
    elif name == "speed":
        # the one key of the speed (2026-12-18): a click goes on to the next of 1x, 2x, 4x -- pressed as often as it
        # takes to come to the speed the step names, as the web page's key is
        for _ in range(3):
            if page.speed() == int(id_):
                break
            page.top_bar.btn_speed.click()
    elif name == "auto":
        page.top_bar.btn_auto.click()
    elif name == "simple":
        # the key 简易 (2026-12-29): pressed as the step says -- simple:on, simple:off
        page.top_bar.btn_simple.setChecked(id_ == "on")
    elif name == "log":
        page.top_bar.btn_log.click()
    elif name in ("open", "shut"):
        (page.log.btn_open if name == "open" else page.log.btn_shut).click()
    elif name == "level":
        (page.log.btn_battle if id_ == "0" else page.log.btn_all).click()
    elif name in ("mode", "difficulty", "pool"):
        group = {"mode": page.setup_panel._mode_buttons, "difficulty": page.setup_panel._difficulty_buttons,
                 "pool": page.setup_panel._pool_buttons}[name]
        [button for button in group.buttons() if button.property("id") == id_][0].setChecked(True)
    elif name == "pack":                              # a key of a pack switches it on or off (the last one on stays on)
        [button for button in page.setup_panel._pack_buttons.buttons() if button.property("id") == id_][0].click()
    elif name == "hero":
        page.setup_panel.heroes.setCurrentIndex(page.setup_panel.heroes.findData(id_))
    elif name == "identity":
        page.setup_panel.roles.setCurrentIndex(page.setup_panel.roles.findData(id_))
    # the marks of identity (2026-12-29): the way chosen among the settings of the game (what a line of its menu does), and the
    # player's mark on a seat, as a box of the picker by its label sets it
    elif name == "marks":
        page._marks_chosen(id_)
    elif name == "mark":
        seat_id, _, role_id = id_.partition("@")
        page.set_mark(seat_id, role_id or None)
    # the codex (图鉴): the key of the set-up opens it, its own goes back; the keys of the tabs, of the groups and of the
    # entries, the way a name on a line names, and -- a phone's key, a no-op on the desk where both columns stand -- the
    # list.  codex-go's ids are tab/group/entry (the mirror steps carry them slash-separated)
    elif name == "codex":
        page.setup_panel.btn_codex.click()
    elif name == "codex-close":
        page.codex.btn_back.click()
    elif name == "codex-tab":
        page.codex.go_to(id_)
    elif name == "codex-group":
        page.codex.go_to(page.codex.shown()["tab"], id_)
    elif name == "codex-entry":
        shown = page.codex.shown()
        page.codex.go_to(shown["tab"], shown["group"], id_)
    elif name == "codex-go":
        page.codex.go_to(*id_.split("/"))
    elif name == "codex-list":
        pass                                  # the list stands beside the entry on a desk; nothing to bring back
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
        cls.made.update(env=cls.models_of_the_pack())
        cls.live = cls.models_made_live()
        cls.room = Path(tempfile.mkdtemp(prefix="shark_readings_"))
        # the records of the room's data directory: the page re-reads them whenever it comes back to the set-up (the key
        # of the codex goes back, 离开 does), and the mirror's stats are the server's (STATS) -- so the two read the same
        (cls.room / "data").mkdir()
        for outcome in ("win", "loss", "draw"):
            records.append(cls.room / "data", {"outcome": {"outcome": outcome}, "seed": 1})
        cls.sprites = cls.room / "sprites"
        cls.sprites.mkdir()
        for hero_id in cls.theme.data["heroes"]:
            # a picture for every hero the theme has no portrait of: the host's sprite the page draws then (the heroes named
            # after Pokemon; their pictures stay out of this repository)
            hero = presenter.hero_view(hero_id, cls.theme)
            if not hero.get("art"):
                name = seat_ui.SPRITE_ALIASES.get(hero_id, hero_id)
                (cls.sprites / f"{name}.gif").write_bytes(GIF)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.room, ignore_errors=True)

    @classmethod
    def models_of_the_pack(cls):
        """The models of games with the pack 万象天境 on (``tests/test_environment_pages.py`` builds them): what
        stands over the whole table and over a seat, and the 过河拆桥 asked over a seat whose areas hold one."""
        made = _env_models()
        return {"five": made.five, "duel": made.duel, "empty": made.empty, "dismantle": _env_dismantle()}

    @classmethod
    def models_made_live(cls):
        """Models the files do not keep: the first play phase of the other two modes, the prompt of 制衡 that takes
        several answers, a stop whose stage shows nothing of its own, one where a seat loses vigour -- and the stops
        that show the region of skills, the hint over the hand and the tray: 奇袭 chosen by its button, 仁德 and 激将 of the lord,
        观星 asked, 观星排序 (arranged in the tray), a prompt answered with a card outside the hand and 过河拆桥 on the
        slots of a seat; and, of the wild kingdom, a seat whose card lies face down, cards of a pile of mine on loan in
        the row of the hand (花舞, 雪隐; until 2026-12-12 a zone of the tray), a prompt whose answers are all to use,
        五谷丰登 after another seat took a card, and a 借刀杀人 in the person's hand, whose two seats are chosen while it
        is played; and, since the user's sixth list of 2026-12-12, what 大乔 has equipped offered by 妖吻, 曹操 asked for 闪
        with a card in his hand that cannot answer, and 祈愿 of 百变怪 asking for a seat, the person's own among them."""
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
        # 过河拆桥 on a seat with a weapon, a horse and a card in its judgement area (the tray of a seat's slots)
        found["area"] = _stop(dict(five, seed=20261604, hero="sunquan"), PROMPT, "dismantle_area")
        # 五谷丰登 after the other seat took a card: the tray shows every card that was revealed, the one taken already dimmed
        found["harvest"] = _stop(dict(duel, seed=20261212, hero="caocao"), PROMPT, "harvest_pick",   # the 军争 deck (2026-12-23)
                                 where=lambda model: len(model["request"]["options"]) < len(model["request"]["pool"]))
        # 借刀杀人 in the person's hand, which can be used (2026-12-11: both its seats are chosen when it is used) -- in
        # a game of five, where another seat can be the one the 杀 is aimed at, and in a duel, where the person alone is
        found["borrowed"] = _borrow_offered(dict(five, seed=20261221, identity="lord"))   # the 军争 deck: 吕布 holds the 青龙偃月刀 at 20261221
        found["borrowed_duel"] = _borrow_offered(dict(duel, seed=20261208))
        # games of the wild kingdom (the heroes drawn from the pool ``wild``): a seat whose card lies face down; cards of a pile
        # of mine on loan in the row of the hand (花舞: which 花; 雪隐: the pile as a 闪); a prompt whose answers are all to use
        def on_loan(model):                             # a card of mine the prompt offers that is not in the hand
            return bool(presenter.loans_of(model))

        found["flower"] = _stop_of(_wild_games(hero="bellossom"), PROMPT, "huawu:draw", where=on_loan)
        found["snow"] = _stop_of(_wild_games(hero="froslass"), PROMPT, "flash",
                                 where=lambda model: on_loan(model) and not any(card.get("option") for card in model["hand"]))
        found["use"] = _stop_of(_wild_games(hero="hawlucha"), PROMPT, "zashua:card")
        # answered in the hand (2026-12-12, the user's sixth list): what 大乔 has equipped, offered by 妖吻; 曹操 asked for 闪 with
        # 桃园结义 in his hand; 祈愿 of 百变怪 asking for a seat, the person's own among them
        found["give"] = _stop(dict(mode="five_player_identity", difficulty="medium", hero="daqiao", identity="lord", seed=20261494,

                                   hero_pool="all"), PROMPT, "ask:yaowen:give",
                              where=lambda model: presenter.loans_of(model) and any(item.get("option") for item in model["hand"])
                              and not next(seat for seat in model["seats"] if seat["me"])["judge"])
        found["off"] = _stop(dict(five, hero="caocao", identity="lord"), PROMPT, "flash",
                             where=lambda model: any(option["id"] == "hujia" for option in model["request"]["options"]))
        # a window of 闪响应 with a card of the hand that answers it (2026-12-26, the user's word: 响应出牌也拖): the drag
        # of the 闪 to the middle of the table answers what the click way answers
        found["answer"] = _stop(dict(mode="five_player_identity", difficulty="medium", seed=20261211, identity="loyalist"),
                                 PROMPT, "flash",
                                 where=lambda model: any((piece.get("option") or "").startswith("flash:")
                                                         for piece in model["hand"]))
        # 祈愿 is one 段 since 2026-12-22: the cost, then whom -- the person's own among the seats of a duel
        found["wish"] = _stop(dict(duel, hero="chansey", seed=20261201, hero_pool="all"), PROMPT, "qiyuan:cost",   # the pool of 110 (2026-12-24)
                      where=lambda model: len([o for o in model["request"]["options"] if o.get("seat")]) >= 2
                      and any(o.get("seat") == "P1" for o in model["request"]["options"]))
        # 剑刃 (2026-12-20): the cost, the branch and the target are ONE 段 since 2026-12-22 (the user's decision ②) --
        # (JIANREN_SEED: the game the frozen computer plays has it, five cards for the cost and a 桃 among them)
        found["jianren_cost"] = _stop(dict(JIANREN), PROMPT, "jianren:cost")
        # the second batch of that day (26 skills more whose cost is their whole question): 祈愿 and 妖吻 (a red card thrown
        # away, what is equipped on loan in 妖吻), 双刃 (the card of a contest, or 不拼点) -- each at the first stop where
        # three cards answer -- and 突袭, exactly two of the cards shown, in the tray (the stops of the presenter's tests)
        def three(model):                            # the person's stop where three cards answer at least
            return presenter.waits_for_person(model) and len([card for card in model["hand"] if card.get("option")]) >= 3

        found["qiyuan_cost"] = _stop(dict(duel, seed=BASE_SEED + 4, hero="chansey", hero_pool="all"), PROMPT, "qiyuan:cost", three)
        found["shuangren_pindian"] = _stop(dict(duel, seed=BASE_SEED + 22, hero="emboar", hero_pool="all"), PROMPT, "shuangren:pindian", three)
        # (+ 3 since 2026-12-24, the pack L00: the duel of + 1 asks 妖吻's cost with two cards of the hand alone; the stop of
        # the presenter's tests)
        found["yaowen_cost"] = _stop(dict(duel, seed=BASE_SEED + 5, hero="comfey", hero_pool="all"), PROMPT, "yaowen:cost", three)   # the pool of 110 (2026-12-24)
        found["mixuan_cards"] = _stop(dict(duel, seed=BASE_SEED + 2, hero="bisharp", hero_pool="all"), PROMPT, "mixuan:cards")
        # a 段 (2026-12-21): the play phase where 英勇's button is on, and the 段 it opens -- 英勇's and 杂耍's, each in a game of five
        found["yingyong_play"] = _stop(SEGMENT_GAMES["yingyong"], PLAY, None, where=lambda model: "skill:yingyong" in {
            action["id"] for action in model["request"]["actions"]})
        found["yingyong"] = _segment(SEGMENT_GAMES["yingyong"], "yingyong")
        found["zashua"] = _segment(SEGMENT_GAMES["zashua"], "zashua")
        found["shengquan"] = _segment(SEGMENT_GAMES["shengquan"], "shengquan")
        # the second day's 段 (2026-12-21): a place that takes an option of its own (飞盘), one that is on a way only (热焰),
        # one answered in the tray (戏法's slot), and 借刀杀人's wielder and the aim of its 杀 (恶作)
        found["feipan"] = _segment(SEGMENT_GAMES["feipan"], "feipan")
        found["reyan"] = _segment(SEGMENT_GAMES["reyan"], "reyan")
        found["xifa"] = _segment(SEGMENT_GAMES["xifa"], "xifa")
        found["ezuo"] = _segment(SEGMENT_GAMES["ezuo"], "ezuo")
        # 铁索连环 used at once takes one seat or two (2026-12-24): 预知's question, 动指's, and 不眠's 段 -- laid out by hand
        # around a real game (tests/test_contention_cards.py, ``chain_at_once``)
        chain = _chain_models()
        found["chain_yuzhi"], found["chain_dongzhi"], found["chain_bumian"] = chain["yuzhi"], chain["dongzhi"], chain["bumian"]
        # the marks of identity (2026-12-29, the user's word: 标记身份，可选自动 或 手动): the game the tests of the pages play, at its
        # opening and at the person's prompt of the 决斗 of the fifth turn, by the automatic way; and that stop by hand
        found["marks_opening"], found["marks_stop"], found["marks_hand"], _ = _marked_stops()
        found["marks_end"] = _marked_end()
        return found

    def cases(self):
        made, live = self.made, self.live
        play = made["play"]
        first = next(card["id"] for card in play["hand"] if card["usable"])
        # the play sample (甘宁, wounded): 火攻 for 周瑜, the 桃 for the table, 杀 for 张飞, 借刀杀人 for every seat but 大乔's
        # (tmp/probe_drag_expect_ui.py of the round's folder)
        attack, peach, kill, borrow = ("card:hearts_2_contention_1", "card:hearts_Q_standard_1", "card:clubs_J_standard_2",
                                       "card:clubs_Q_standard_1")
        flash = next(card["id"] for card in made["prompt"]["hand"] if card["option"])
        ganning = live["ganning"]
        club = next(card["id"] for card in ganning["hand"] if card["name"] == "兵粮寸断")   # the 军争 deck: qixi takes the black card
        other = next(seat["id"] for seat in ganning["seats"] if not seat["me"])
        cards = [card["id"] for card in live["zhiheng"]["hand"] if card.get("option")]
        order, icons = live["order"]["request"]["options"], live["icons"]["request"]["options"]

        def place(model, option_id):                      # where the tray shows an answer: its zone and its place there
            tray = presenter.tray_of(model, presenter.Choice())
            return next(f"tray:{zone['id']}:{index}" for zone in tray["zones"] for index, item in enumerate(zone["items"])
                        if item["option"] == option_id)

        borrow_card = next(action["card"]["id"] for action in live["borrowed"]["request"]["actions"]
                           if action["id"].startswith("play:borrow_sword:"))     # the 借刀杀人 the person holds

        lent = lambda model: presenter.loans_of(model)[0]["id"]      # noqa: E731 - a card of mine on loan in the row of the hand: the first

        # a model made from the sample of the wild kingdom where every chip a plate can draw is on the table
        chipped = _every_chip(made["wild"], self.theme)
        # ... and one in which a prompt offers two cards of a pile of mine and a card that is not mine: the tray, with the pile as a zone of
        # its own (no game of these comes to a pile of mine offered beside a card that is not mine; since 2026-12-12 a pile of mine
        # alone stands in the hand on loan)
        mixed = copy.deepcopy(made["wild"])
        mine = next(seat for seat in mixed["seats"] if seat["me"])
        pile = [presenter.card_view("card:diamonds_5_standard_2", self.theme), presenter.card_view("card:hearts_4_standard_1", self.theme)]
        mine["piles"] = [{"id": "flower", "name": "花", "hidden": 0, "cards": pile}]
        shown = presenter.card_view("card:spades_7_standard_1", self.theme)
        mixed["request"] = dict(mixed["request"], prompt="huawu:judge", title="花舞", message="以哪张【花】作为判定牌？", min=1, max=1,
                                context={}, actions=[], pool=[],
                                options=[{"id": "judge:" + card["id"], "label": card["name"], "words": card["name"], "category": "judge",
                                          "card": card, "seat": None} for card in pile]
                                + [{"id": "take:" + shown["id"], "label": shown["name"], "words": shown["name"], "category": "take", "card": shown, "seat": None}])
        mixed["hand"] = []
        # ... where a seat has more points of vigour than the row of its card holds as dots, and where a seat is a hero
        # whose sprite the assets keep under another name
        tall = _vigour_of(play, 6)
        aliased = _hero_of(made["wild"], dict(presenter.hero_view("porygonz", self.theme)), theme=self.theme)
        unnamed = _hero_of(aliased, dict(presenter.hero_view("porygonz", self.theme), id="Porygon-Z"))
        # the skill of mine whose button is the answer of the prompt the sample waits with
        asked = next(entry["id"] for entry in presenter.plan(made["wild"], presenter.Choice())["skills"] if entry["on"])
        # 剑刃 (2026-12-20): a 桃 to throw away and the seat the boost is aimed at; and the question of another's 纸御剑's
        # backwater, crafted on the question of 观星 (a computer's 纸御剑 turns its backwater only on a seat it believes
        # against it: no game of the samples comes to it)
        peach = "card:" + next(card["id"] for card in live["jianren_cost"]["hand"] if card.get("option"))   # the 军争 deck: 决斗 ♣A pays
        aimed = "seat:" + next(option["seat"] for option in live["jianren_cost"]["request"]["options"] if option.get("seat"))
        theirs = dict(live["guanxing"], request=dict(live["guanxing"]["request"], prompt="ask:jianren", title="剑刃",
                                                     message="可视为对纸御剑使用无距离限制且不计次数的【杀】。"))
        # the second batch of that day (the user's word: 检查并优化…所有游戏里类似的操作机制): one red card (祈愿) -- down,
        # 取消 puts it back, down again and 弃置 sends it; the card of a contest (双刃) and its way out; what is equipped
        # on loan (妖吻); exactly two of the cards shown (突袭), the key dark for one and lit for two; and 冰魄 -- two of the
        # hand, or 不发动 -- crafted on 祈愿's model (no game of forty seeds offered the person the skill)
        red = "card:" + next(card["id"] for card in live["qiyuan_cost"]["hand"] if card.get("option"))
        wish_red = "card:" + next(card["id"] for card in live["wish"]["hand"] if card.get("option"))
        contest = "card:" + next(card["id"] for card in live["shuangren_pindian"]["hand"] if card.get("option"))
        # a 段 (2026-12-21): the one 杀 of 英勇's and the first 杀 of 杂耍's
        # a 火杀 and a 雷杀 are 【杀】 to 英勇 since 2026-12-24: that game's first stop holds the two and no plain 杀
        yingyong_kill = "card:" + next(card["id"] for card in live["yingyong"]["hand"] if card["name"] == "火杀")
        zashua_kill = "card:" + next(card["id"] for card in live["zashua"]["hand"] if card["name"] == "杀")
        ezuo_card = "card:" + next(card["id"] for card in live["ezuo"]["hand"] if card.get("option"))    # its red basic card

        # … and one that offers what is equipped, on loan in the row of the hand (the model made up as the presenter's tests make it)
        loaned, loaned_option = with_a_loan(live["shengquan"], self.theme)
        loaned_flash = "card:" + next(card["id"] for card in loaned["hand"] if card["name"] == "闪")
        pair = ["card:" + card["id"] for card in live["qiyuan_cost"]["hand"] if card.get("option")][:2]
        bingpo = dict(live["qiyuan_cost"], request=dict(live["qiyuan_cost"]["request"], prompt="bingpo:pay", min=2, max=2, title="冰魄",
                                                        message="你可以弃置两张手牌，防止此伤害。"))
        form = {"form": made["setup"], "codex": presenter.codex_view(self.theme), "stats": STATS, "name": self.theme.name}
        return [
            ("opening", {"models": [made["opening"]]}),
            ("play", {"models": [play], "do": ["card:" + first, "card:" + first, "cancel"]}),
            # a card dragged to where it is used (2026-12-25): let go where it is not for, nothing is touched; the 桃 on the table, the 杀
            # on 张飞's card and the 火攻 on 周瑜's are used at once -- the card down, the line saying so and 使用 on (what the page
            # answers then is not looked at here: a model shown is not a game); the 借刀杀人 let go on 孙权's card stays for its
            # second seat, which is clicked, or let go on the person's own card, then chosen on 周瑜's
            # … a scene to each use: the page answers a request once (``Client.answered``)
            ("a card dragged to the table", {"models": [play], "do": [f"drop:{peach}@AI1", f"drop:{kill}@table", f"drop:{peach}@table", "cancel"]}),
            ("a card dragged onto a seat's card", {"models": [play], "do": ["card:" + attack, "cancel", f"drop:{kill}@AI4", "cancel"]}),
            ("a card dragged onto another seat's card", {"models": [play], "do": [f"drop:{attack}@AI2"]}),
            ("the 借刀杀人 dragged onto a seat's card, kept for its second", {"models": [play], "do": [f"drop:{borrow}@AI1", "seat:AI4", "use"]}),
            ("a card dragged onto the person's own seat", {"models": [play], "do": [f"drop:{borrow}@P1", "seat:AI2", "use"]}),
            ("prompt", {"models": [made["prompt"]], "do": ["card:" + flash, "cancel", "cancel"]}),
            ("discard", {"models": [made["discard"]], "do": ["card:" + made["discard"]["hand"][0]["id"]]}),
            ("spectate", {"models": [made["spectate"]]}),
            ("result", {"models": [made["result"]]}),
            # the pack 万象天境 (2026-12-23): the zone over the whole table, the chips of the environments over a seat --
            # and its absence where nothing stands yet
            ("environments over the table", {"models": [made["env"]["five"]]}),
            ("environments in a duel", {"models": [made["env"]["duel"]]}),
            ("environments nowhere yet", {"models": [made["env"]["empty"]]}),
            ("过河拆桥 may name an environment", {"models": [made["env"]["dismantle"]],
                                               "do": [place(made["env"]["dismantle"], "environment"), "tray:shown:0"]}),
            ("制衡 is played by its button", {"models": [live["duel"]], "do": ["card:" + live["duel"]["hand"][0]["id"], "cancel", "skill:zhiheng"]}),
            ("what 制衡 goes on to ask", {"models": [live["zhiheng"]], "do": ["card:" + cards[0], "card:" + cards[1], "cancel", "use"]}),
            ("奇袭 by its button, a card, and a seat", {"models": [ganning], "do": ["skill:qixi", "card:" + club, "seat:" + other, "cancel"]}),
            ("仁德 and 激将 of the lord", {"models": [live["liubei"]]}),
            # 观星 asks whether it is used: the yes starts down -- 确定 answers it, 取消 declines, and the skill's own button
            # says yes the moment it is clicked (2026-12-20: a prompt that takes one answer is answered by the click; until
            # then the button took the yes up and the key sent it, and a request was answered once all the same)
            ("观星 is asked: its button is the yes, answered by the click", {"models": [live["guanxing"]], "do": ["skill:guanxing"]}),
            ("观星 is asked: 确定 answers the yes the page put down", {"models": [live["guanxing"]], "do": ["use"]}),
            ("观星 is asked: 取消 declines", {"models": [live["guanxing"]], "do": ["cancel"]}),
            # a 段 (2026-12-21, the user's rule of the 分水岭): the button of a skill that opens by one is the skill alone and opens
            # it; the card, then the seat (one to two in 杂耍) are chosen in the order the text puts them; nothing is sent before
            # 使用, which sends the whole; a seat before the card is not taken; 取消 leaves the 段 whole at any step
            ("英勇: its button is the skill alone, and opens the 段", {"models": [live["yingyong_play"]], "do": ["skill:yingyong"]}),
            ("英勇: the card, then the seat, sent whole by 使用",
             {"models": [live["yingyong"]], "do": ["seat:AI4", yingyong_kill, "seat:AI4", "seat:AI3", "use"]}),
            ("英勇: 取消 leaves the 段 whole, picks and all", {"models": [live["yingyong"]], "do": [yingyong_kill, "seat:AI4", "cancel"]}),
            ("杂耍: a 段 whose seats take one to two",
             {"models": [live["zashua"]], "do": [zashua_kill, "seat:AI3", "seat:AI1", "seat:AI3", "cancel"]}),
            ("升拳: a 段 that offers what is equipped, on loan in the row of the hand",
             {"models": [loaned], "do": ["seat:AI3", "card:" + loaned_option["card"]["id"], "seat:AI3", loaned_flash,
                                       "card:" + loaned_option["card"]["id"], "cancel"]}),
            # the second day's 段 (2026-12-21): a place that takes an option of its own is answered by the buttons on the
            # line; the place of a cost on one of the ways only is skipped on the others; the slot is answered in the tray
            # once its way is taken; 借刀杀人's wielder and the aim of its 杀 may name the same seat, and the plate of a seat
            # both places take is the place the 段 asks in
            ("飞盘: a place that takes an option of its own, answered by the buttons on the line",
             {"models": [live["feipan"]], "do": ["button:1", "seat:AI4", "button:2", "seat:AI3", "use"]}),
            ("热焰: the place of the cost is skipped on the way of 翻面", {"models": [live["reyan"]], "do": ["button:turn", "seat:AI4", "use"]}),
            ("戏法: the tray holds the card of the seat chosen once its way is taken",
             {"models": [live["xifa"]], "do": ["seat:AI3", "button:swap", "tray:shown:0", "use"]}),
            ("恶作: the wielder, then whom its 杀 is for", {"models": [live["ezuo"]],
                                                          "do": [ezuo_card, "button:borrow_sword", "seat:AI2", "seat:AI4", "use"]}),
            # 铁索连环's second seat is a place of its own that may be left empty (2026-12-24): two seats, or the first alone
            ("恶作: 铁索连环 names one seat or two", {"models": [live["ezuo"]],
                                                   "do": [ezuo_card, "button:iron_chain", "seat:AI2", "seat:AI3", "use"]}),
            ("恶作: 铁索连环's second seat is left empty", {"models": [live["ezuo"]],
                                                        "do": [ezuo_card, "button:iron_chain", "seat:AI1", "use"]}),
            # answered in the hand, with no tray (2026-12-12; until that day the same clicks in a tray that showed the hand): a card
            # down, another in its place, the first again, and 取消 puts it back
            ("a prompt is answered in the hand", {"models": [made["prompt"]], "do": ["card:" + flash, "card:" + made["prompt"]["hand"][1]["id"], "card:" + flash, "cancel"]}),
            ("弃牌 in the hand", {"models": [made["discard"]], "do": ["card:" + made["discard"]["hand"][3]["id"], "card:" + made["discard"]["hand"][4]["id"]]}),
            ("观星排序: arranged in the tray", {"models": [live["order"]],
                                           "do": ["tray:top:0", "tray:top:1", "tray:top:0", "tray-row:bottom", "tray:bottom:0", "tray-row:top",
                                                  "tray:nope:0", "tray:top:9", "tray-row:nope", "cancel"]}),
            ("a prompt answered with a card outside the hand", {"models": [live["icons"]], "do": [place(live["icons"], icons[0]["id"])]}),
            ("过河拆桥: the slots of a seat", {"models": [live["area"]],
                                          # one completing click answers now (2026-12-13); the slots of the other zones are
                                          # only swapped for, and a bad zone or place and 取消 come to nothing
                                          "do": ["tray:areas:2", "tray:areas:1", "tray:areas:3", "tray:areas:1",
                                                 "tray:nope:0", "tray:areas:9", "cancel"]}),
            # 借刀杀人: the card is down, who holds the weapon is clicked and the key that confirms stays off, then the one
            # the 杀 is aimed at (a seat that pairs with the one chosen is not clickable before); the second seat clicked
            # again is let go, and another one is taken in its place before 使用 (the page answers a request once: the key
            # is pressed only at the end).  In a duel the person's own plate is the one aimed at: it is clicked like any other
            ("借刀杀人: who holds the weapon, then whom the 杀 is aimed at",
             {"models": [live["borrowed"]], "do": ["card:" + borrow_card, "use", "seat:AI1", "use", "seat:P1", "use"]}),   # the 军争 deck: wielder AI1, the aim P1
            ("借刀杀人 in a duel: the person's own seat is the one aimed at",
             {"models": [live["borrowed_duel"]], "do": ["card:" + borrow_card, "seat:AI1", "use", "seat:P1", "use"]}),
            # 五谷丰登 with a card taken already: it is in the tray, dim; a click on it comes to nothing, the one beside it answers
            ("五谷丰登: every card that was revealed, one taken already", {"models": [live["harvest"]],
                                                                       "do": ["tray:shown:0", "tray:shown:1", "tray:shown:0", "cancel"]}),
            # the stage keeps the cards of the action before: the play sample has them on the stage of the model (the
            # first stop of a game is the cue of the draw phase since 2026-12-18, and shows none of its own)
            ("the stage keeps the cards of the action before", {"models": [made["play"], live["bare"]]}),
            ("a seat that lost vigour", {"models": [live["hit"]]}),
            ("认输 and 离开 are asked for twice", {"models": [play], "do": ["resign", "resign", "leave"]}),
            ("the speed and 托管", {"models": [play], "do": ["speed:2", "auto"]}),
            ("on a page of the lobby", {"models": [made["opening"]], "embedded": True}),
            ("the set-up", {"form": form}),
            # the marks of identity (2026-12-29; the set-up has had no keys for them since the user's second word of that day -- the
            # way is the settings of the game's, ``ClientTests``): ... on the table: by the automatic way at the opening -- nothing
            # marked, every hidden seat believed alike -- and at the person's stop of the fifth turn, where all three hidden seats are
            # marked (the lord's and my own are never marked); by hand, 周瑜 marked a rebel by the player and the other two labels that
            # open the picker; at the end of the game the mark set by hand is still worn and the key of the settings is gone
            ("the marks of identity: by the automatic way, at the opening and once the table has spoken",
             {"models": [live["marks_opening"], live["marks_stop"]]}),
            ("the marks of identity: by hand", {"models": [live["marks_hand"]]}),
            ("the marks of identity: by hand, on the least size of the page", {"models": [live["marks_hand"]], "size": (900, 560)}),
            ("the marks of identity: at the end of the game", {"models": [live["marks_end"]]}),
            # these name heroes of the Three Kingdoms: they keep that pool, for a page with nothing kept chooses 宝可梦 (2026-12-11)
            ("the set-up on a page of the lobby", {"form": form, "embedded": True, "settings": {"pool": "standard"},
                                                   "do": ["mode:five_player_identity", "hero:ganning", "identity:rebel"]}),
            ("the set-up with what was played last time",
             {"form": form, "settings": {"speed": 4, "mode": "five_player_identity", "difficulty": "hard", "hero": "caocao",
                                         "identity": "loyalist", "pool": "standard"}, "do": ["mode:duel", "difficulty:simple"]}),
            # the wild kingdom: its sample (my own skill asks me, a pile on my plate, a state on another seat, my skills tagged);
            # every chip a plate can draw (a card turned over among them)
            ("the wild kingdom: my own skill asks me", {"models": [made["wild"]], "do": ["skill:" + asked]}),
            ("chips on the plates: a card turned over, one marked 切裂, states and piles", {"models": [chipped]}),
            # cards of a pile of mine on loan in the row of the hand, chosen there (2026-12-12; until that day a zone of the tray)
            ("花舞: a 花 of my pile stands in the hand on loan and is chosen there", {"models": [live["flower"]], "do": ["card:" + lent(live["flower"]), "cancel"]}),
            ("雪隐: the pile answers a 杀 with a card on loan in the hand", {"models": [live["snow"]], "do": ["card:" + lent(live["snow"]), "cancel"]}),
            # a pile of mine among the answers of a prompt that offers a card that is not mine too: the tray, the pile a zone of its own
            ("花舞: a 花 of my pile and a card that is not mine, in the tray", {"models": [mixed], "do": ["tray:pile:flower:1", "cancel"]}),
            # the user's sixth list (2026-12-12): a card that is equipped on loan in the row of the hand; a card of the hand that cannot
            # answer, dimmed; the person's own plate among the seats a prompt is answered with -- down, up again, and the other seat
            ("妖吻: a card that is equipped stands in the hand on loan",
             {"models": [live["give"]], "do": ["card:" + lent(live["give"]), "cancel"]}),
            ("a card of the hand that cannot answer is dimmed", {"models": [live["off"]], "do": ["card:" + live["off"]["hand"][0]["id"], "card:" + live["off"]["hand"][1]["id"], "cancel"]}),
            ("祈愿: the cost first, then the person's own seat, clicked on their own plate",
             {"models": [live["wish"]], "do": [wish_red, "seat:P1"]}),
            # 剑刃 (2026-12-20, the user's words: 不需要发动技能和弃置牌的两次确定… 技能选项点击即生效): the card to throw away is
            # the question -- a card down, 取消 puts it back, the card again and 弃置 sends it -- and 取消 with nothing chosen
            # says 不发动; then three buttons, each answered by its click (the third 背水, its sentence in the tool tip); then
            # the target, answered by the click on its plate
            ("剑刃: the card to throw away is the question", {"models": [live["jianren_cost"]], "do": [peach, "cancel", peach, "use"]}),
            ("剑刃: 取消 with nothing chosen says 不发动", {"models": [live["jianren_cost"]], "do": ["cancel"]}),
            ("剑刃: the branch chosen in its place, then the target, 确定 sending the three",
             {"models": [live["jianren_cost"]], "do": [peach, "button:both", aimed, "use"]}),
            ("剑刃: a branch chosen after the target's place was filled leaves the seat with nowhere",
             {"models": [live["jianren_cost"]], "do": [peach, "button:boost", aimed, "button:uncounted", "use"]}),
            ("祈愿: the red card is the question", {"models": [live["qiyuan_cost"]], "do": [red, "cancel", red, "use"]}),
            ("双刃: the card of the contest is sent by 确定", {"models": [live["shuangren_pindian"]], "do": [contest, "use"]}),
            ("双刃: 取消 says 不拼点", {"models": [live["shuangren_pindian"]], "do": ["cancel"]}),
            ("妖吻: what is equipped is on loan among the answers",
             {"models": [live["give"]], "do": ["card:" + lent(live["give"]), "use"]}),
            ("突袭: exactly two of the cards shown, the key dark for one and lit for two",
             {"models": [live["mixuan_cards"]], "do": ["tray:shown:0", "use", "tray:shown:1", "use"]}),
            ("突袭: 取消 is the whole 段 not used, picks and all", {"models": [live["mixuan_cards"]], "do": ["tray:shown:0", "tray:shown:1", "cancel"]}),
            ("冰魄: two of the hand, the key dark for one and lit for two", {"models": [bingpo], "do": [pair[0], "use", pair[1], "use"]}),
            ("冰魄: 取消 with nothing chosen says 不发动", {"models": [bingpo], "do": ["cancel"]}),
            ("a question of another's skill: its yes is a button on the line, answered by the click", {"models": [theirs], "do": ["button:yes"]}),
            # a prompt whose answers are all to use: the key that confirms says 使用
            ("杂耍: a card to use, and the key says 使用", {"models": [live["use"]], "do": ["card:" + live["use"]["request"]["options"][0]["card"]["id"], "cancel"]}),
            # the pools of heroes: the list is the pool's, a hero of another pool gives way to a drawn one
            # the tests keep the standard pool where they name its heroes: a page with nothing kept chooses 宝可梦 (2026-12-11).
            # For 宝可梦 the list is that of the packs that are on (2026-12-15): the base pack alone where nothing was kept;
            # a pack is switched on and off by its key, the hero chosen stays where it is among the packs on, and the last
            # pack on stays on; the packs are remembered while 三国 is drawn from
            # the codex (图鉴, 2026-12-17): the key of the set-up opens it where nothing was kept; a tab, the groups of
            # the tab and the entries of the group on their keys; the sprite of a hero of the wild kingdom; how the game
            # is played, and the way a name on a line names; opened again where it was left
            ("the codex: opened where nothing was kept", {"form": form, "do": ["codex"]}),
            ("the codex: another tab, its groups and its entries",
             {"form": form, "do": ["codex", "codex-tab:cards", "codex-group:equipment", "codex-entry:crossbow"]}),
            ("the codex: a hero of the wild kingdom, named by its pack",
             {"form": form, "do": ["codex", "codex-group:E05", "codex-entry:shaymin"]}),
            ("the codex: how the game is played, and a way from the recommendations",
             {"form": form, "do": ["codex", "codex-tab:how", "codex-entry:heroes", "codex-go:heroes/standard/zhaoyun"]}),
            ("the codex: opened again where it was left",
             {"form": form, "do": ["codex", "codex-tab:how", "codex-entry:heroes", "codex-close", "codex"]}),
            ("the set-up: another pool of heroes", {"form": form, "settings": {"pool": "standard"},
                                                "do": ["hero:caocao", "pool:wild", "pack:E03", "hero:mudsdale", "pack:B00", "pack:E03",
                                                       "pool:standard", "pool:wild"]}),
            ("the set-up with what was played last time, a hero that is not in the pool kept",
             {"form": form, "settings": {"pool": "wild", "hero": "caocao"}, "do": ["pool:standard", "hero:caocao", "pool:wild"]}),
            # what the user's UI review of 2026-12-11 asked for: the page at its least size (compact cards; the phase of the turn
            # in the words of the turn, the line above the table being too narrow for its chips), a card that writes x/y for the
            # vigour, the sprite of a hero the theme has no portrait of -- under the name the assets keep it, and none where its
            # id is no name a file may have --, the log opened and shut by its keys, at its two levels, and as it was kept
            # 铁索连环 used at once takes one seat or two (2026-12-24): one seat down and the key that confirms on, a second,
            # and a third that takes the first's place -- 预知's question, 动指's, and 不眠's 段 (with two down only they are for clicking)
            ("铁索连环 used at once: 预知 names one seat, then two, then the third for the first",
             {"models": [live["chain_yuzhi"]], "do": ["seat:AI1", "seat:AI3", "seat:AI2", "use"]}),
            ("铁索连环 used at once: 动指 names one seat", {"models": [live["chain_dongzhi"]], "do": ["seat:AI2", "seat:nope", "use"]}),
            ("铁索连环 used at once: 不眠's 段 names two", {"models": [live["chain_bumian"]], "do": ["seat:AI2", "seat:P1", "seat:AI3", "use"]}),
            ("the least size of the page: compact cards, the phase in the words of the turn", {"models": [play], "size": (900, 560)}),
            ("the least size of the page in the wild kingdom", {"models": [made["wild"]], "size": (900, 560)}),
            ("a seat with more points of vigour than its card holds as dots", {"models": [tall]}),
            ("a hero whose sprite the assets keep under another name", {"models": [aliased]}),
            ("a hero whose id is no name a file may have: no sprite", {"models": [unnamed]}),
            ("the log is opened and shut by its keys on a narrow page", {"models": [play], "size": (900, 560), "do": ["log", "log", "open"]}),
            ("the log at the level of the battle, and of everything", {"models": [made["result"]], "do": ["level:0", "level:1"]}),
            ("the log as the player last had it: open on a narrow page", {"models": [play], "settings": {"log_open": True}, "size": (900, 560)}),
            ("the log as the player last had it: shut on a wide page", {"models": [made["opening"]], "settings": {"log_open": False}}),
        ]

    def desktop_steps(self, case):
        """The readings of a desktop page that is given the models and the steps of ``case``: one after each model,
        one after each step, what it answered for each step, and what it holds as chosen."""
        page = page_module.SharkPage(settings=dict(case.get("settings", {})), data_dir=self.room / "data",
                                     embedded=bool(case.get("embedded")), pace=pacing.Pacer(),   # the speed is read back
                                     sprites=self.sprites)
        page.resize(*case.get("size", (1136, 772)))      # the room the lobby's page has under its head, unless the case says
        page.show()
        self.app.processEvents()
        answered, out = [], []

        def note(extra=None):
            reading = (page.codex.reading() if page.showing_codex()
                       else _form_reading(page) if page.showing_setup() else _reading(page))
            item = {"reading": reading, "answered": list(answered), **(extra or {})}
            if not page.showing_setup():
                item["choice"] = page.choice.data()
            out.append(item)
            answered.clear()

        try:
            if case.get("form"):
                page.setup_panel.set_stats(case["form"]["stats"])
                note()
            # the page passes ``queued=True`` from the key that confirms (the rest of an arrangement of the tray is sent as
            # the requests come): taken, and not looked at.  What the stand-in answers (nothing, False) the page draws
            # again over -- a click in the tray that answers has its choice shown, as the page's reading has it
            with mock.patch.object(page, "_answer", side_effect=lambda answer, **flags: answered.append(dict(answer))):
                for model in case.get("models", []):
                    page.present(dict(model))
                    self.app.processEvents()
                    page.fx.stop()                           # what the page shows once its motion is over (ui/fx.py)
                    self.app.processEvents()
                    note()
                for what in case.get("do", []):
                    _click(page, what)
                    self.app.processEvents()
                    page._timer.stop()                       # what the clock would answer is not looked at here
                    page.fx.stop()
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
        return _run([dict(test, name="case", sprites=SPRITES)])["case"]     # the host keeps its sprites where the desktop's were put

    def test_the_key_of_simple_mode_is_read_as_the_desktop_shows_it(self):
        """简易版 (2026-12-29, the user's word: 牌面不显示绘画，只有牌名的字): the key on the line above the table
        says whether every card of the page is drawn as paper -- the words on it, no picture of the theme.  Nothing
        kept: off.  Kept: as it was kept, on both pages, and the tool tips of the two keys are the same words.
        Pressed: on, on both pages, and kept for the games to come."""
        model = self.made["env"]["duel"]
        self.assertEqual(self.page_steps({"models": [model]})[0]["reading"]["top"]["simple"], False)
        self.assertEqual(self.desktop_steps({"models": [model]})[0]["reading"]["top"]["simple"], False)
        for steps in ({"settings": {"simple": "1"}, "models": [model]},
                      {"models": [model], "do": ["simple:on"]}):
            last = -1 if "do" in steps else 0          # after a step of the case, its reading is the last one
            reading = self.page_steps(steps)[last]["reading"]
            other = self.desktop_steps(steps)[last]["reading"]
            self.assertEqual((reading["top"]["simple"], other["top"]["simple"]), (True, True))
            self.assertEqual(reading["top"]["tips"]["simple"], other["top"]["tips"]["simple"])
        reading = self.page_steps({"settings": {"simple": "1"}, "models": [model],
                                   "do": ["simple:off"]})[-1]["reading"]
        other = self.desktop_steps({"settings": {"simple": "1"}, "models": [model],
                                    "do": ["simple:off"]})[-1]["reading"]
        self.assertEqual((reading["top"]["simple"], other["top"]["simple"]), (False, False))

    def test_the_web_reads_the_zone_over_the_whole_table_as_the_desktop_shows_it(self):
        """``fieldOf`` of shark.js: a tile for each slot of the zone (the weather, the terrain), what stands in it
        said whole -- the name, how many turns, the tip --, or the word of the slot where nothing does.  The mirror
        holds it to the desktop page; this says what it is."""
        for name in ("five", "duel", "empty"):
            model = self.made["env"][name]
            reading = self.page_steps({"models": [model]})[0]["reading"]
            self.assertEqual(reading["top"]["field"],
                             [{"id": tile["id"],
                               "words": (f"{tile['name']} {tile['turns']}回合" if tile["kind"] else tile["slot_name"]),
                               "on": tile["kind"] is not None, "name": tile["name"], "turns": tile["turns"],
                               "slot": tile["slot_name"], "tip": tile["tip"]}
                              for tile in model["table"]["field"]], name)
        # the tool tip of a seat ends with what its environment chips say that say more than their word
        model = self.made["env"]["five"]
        reading = self.page_steps({"models": [model]})[0]["reading"]
        for seat in reading["seats"] + [reading["me"]]:
            source = next(item for item in model["seats"] + ([model["me"]] if isinstance(model["me"], dict) else [])
                          if item["id"] == seat["id"])
            told = [chip["tip"] for chip in source.get("chips", ()) if chip["kind"] == "environment"]
            if told:
                self.assertTrue(all(tip in seat["tip"] for tip in told), (seat["id"], seat["tip"][-120:]))

    def test_the_stage_shows_the_pair_the_model_carries_and_never_a_third(self):
        """The stage carries at most TWO cards (2026-12-19, the user's word: 每次只要显示最多两张): the model keeps the pair
        (``presenter.stage_cards``) and the page draws what it carries, all of it and nothing else.  A model that carried a
        third would not get it on the page: the reading keeps the first two, as the desktop page's stage keeps what it has
        faces for (``Stage.set_stage``).  (Until 2026-12-20 the page's own cap stood at three -- a leftover of the day
        before the model kept the pair.)"""
        model = copy.deepcopy(self.made["play"])
        self.assertGreaterEqual(len(model["hand"]), 3)
        model["stage"]["cards"] = copy.deepcopy(model["hand"][:3])
        have = self.page_steps({"models": [model]})[0]["reading"]["stage"]["cards"]
        self.assertEqual([card["id"] for card in have], [card["id"] for card in model["hand"][:2]])
        model["stage"]["cards"] = copy.deepcopy(model["hand"][:1])
        have = self.page_steps({"models": [model]})[0]["reading"]["stage"]["cards"]
        self.assertEqual([card["id"] for card in have], [card["id"] for card in model["hand"][:1]])

    def test_a_card_dragged_to_where_it_is_used_reads_as_the_click_way_does(self):
        """A card let go on the table (2026-12-25, the user's word: 拖动到中间牌桌松开即使用): the card is down, the line says so and
        使用 is on -- and the answer is the one the click on the card and 使用 give, sent as a click's is; let go where the card is
        not for, nothing is chosen and nothing sent.  On the desktop page it is the page's own drag (``_drag`` of the driver), on the
        web the client's rules.  The sample is the play one; the values are what ``tmp/probe_js_drag_readings.py`` of the round's
        folder printed, a scene to each use (the page answers a request once, ``Client.answered``)."""
        play = self.made["play"]
        peach, kill, attack, borrow = ("card:hearts_Q_standard_1", "card:clubs_J_standard_2", "card:hearts_2_contention_1",
                                       "card:clubs_Q_standard_1")
        action = lambda answer_id: {"type": "action", "id": answer_id}      # noqa: E731
        idle = ("请选择要使用的手牌或技能", "", False, "")                  # hint, what is under it, whether 使用 is on, its tip
        asked = ("请选择【火攻】的目标", "点要指定的角色", False, "")        # the click on the 火攻: its seat is wanted
        # a scene: its steps; the line of the hint over the hand and of the key after each; the cards of the hand down after each; what
        # was answered at each; and -- where the drop came to something -- the card and the seats chosen then
        scenes = [
            ("the 桃 on the table",
             [f"drop:{kill}@table", f"drop:{peach}@AI1", f"drop:{peach}@table", "cancel"],
             [idle, idle, ("已选【桃】", "点「使用」", True, "使用【桃】"), idle],
             [[], [], ["桃"], []],
             [[], [], [action("play:tao:card:hearts_Q_standard_1")], []],
             (2, [peach], [])),
            ("the 杀 on 张飞's card",
             ["card:" + attack, "cancel", f"drop:{kill}@AI4", "cancel"],
             [asked, idle, ("已选【杀】→ 张飞", "点「使用」，或换一名角色", True, "使用【杀】　→ 张飞"), idle],
             [["火攻"], [], ["杀"], []],
             [[], [], [action("play:kill:card:clubs_J_standard_2:AI4")], []],
             (2, [kill], ["AI4"])),
            ("the 火攻 on 周瑜's card",
             [f"drop:{attack}@AI2"],
             [("已选【火攻】→ 周瑜", "点「使用」，或换一名角色", True, "使用【火攻】　→ 周瑜")],
             [["火攻"]],
             [[action("play:fire_attack:card:hearts_2_contention_1:AI2")]],
             (0, [attack], ["AI2"])),
            # the first seat of the 借刀杀人: nothing is answered, the card and the seat stay down and one more is to be clicked
            ("the 借刀杀人 on 孙权's card, kept for its second seat",
             [f"drop:{borrow}@AI1"],
             [("已选【借刀杀人】→ 孙权", "再点一名角色", False, "")],
             [["借刀杀人"]], [[]],
             (0, [borrow], ["AI1"])),
            ("the 借刀杀人 on the person's own card, then 周瑜's, and 使用",
             [f"drop:{borrow}@P1", "seat:AI2", "use"],
             [("已选【借刀杀人】→ 甘宁", "再点一名角色", False, ""),
              ("已选【借刀杀人】→ 甘宁、周瑜", "点「使用」，或换一名角色", True, "使用【借刀杀人】　→ 周瑜、甘宁"),
              ("已选【借刀杀人】→ 甘宁、周瑜", "点「使用」，或换一名角色", True, "使用【借刀杀人】　→ 周瑜、甘宁")],
             [["借刀杀人"]] * 3,
             [[], [], [action("play:borrow_sword:card:clubs_Q_standard_1:AI2:P1")]],
             (2, [borrow], ["P1", "AI2"])),
            ("the 借刀杀人 on 孙权's card, then 张飞's, and 使用",
             [f"drop:{borrow}@AI1", "seat:AI4", "use"],
             [("已选【借刀杀人】→ 孙权", "再点一名角色", False, ""),
              ("已选【借刀杀人】→ 孙权、张飞", "点「使用」，或换一名角色", True, "使用【借刀杀人】　→ 孙权、张飞"),
              ("已选【借刀杀人】→ 孙权、张飞", "点「使用」，或换一名角色", True, "使用【借刀杀人】　→ 孙权、张飞")],
             [["借刀杀人"]] * 3,
             [[], [], [action("play:borrow_sword:card:clubs_Q_standard_1:AI1:AI4")]],
             (2, [borrow], ["AI1", "AI4"])),
        ]
        line = lambda step: (step["reading"]["bar"]["hint"], step["reading"]["bar"]["detail"], step["reading"]["bar"]["useOn"],
                             step["reading"]["bar"]["useTip"])       # noqa: E731
        chosen = lambda step: [card["name"] for card in step["reading"]["hand"] if card["chosen"]]    # noqa: E731
        sent = lambda step: [message["answer"] for message in step["sent"] if message["kind"] == "answer"]  # noqa: E731
        for name, steps, lines, downs, answers, (at, cards, targets) in scenes:
            # (the first reading of each is the sample before any step: not looked at here)
            desktop, page = self.desktop_steps({"models": [play], "do": steps})[1:], self.page_steps({"models": [play], "do": steps})[1:]
            self.assertEqual([line(step) for step in page], lines, name)
            self.assertEqual([line(step) for step in desktop], lines, name)
            self.assertEqual([chosen(step) for step in page], downs, name)
            self.assertEqual([chosen(step) for step in desktop], downs, name)
            self.assertEqual([sent(step) for step in page], answers, name)
            self.assertEqual([step["answered"] for step in desktop], answers, name)
            self.assertEqual(page[at]["state"]["choice"]["cards"], cards, name)
            self.assertEqual((desktop[at]["choice"]["cards"], desktop[at]["choice"]["targets"]), (cards, targets), name)

    def test_a_response_dragged_to_the_table_reads_and_answers_as_the_click_way_does(self):
        """2026-12-26, the user's word: 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能。拖到牌桌松开即为打出.
        The model is a window of 闪响应 with a 闪 of the hand that answers it (``self.live["answer"]``): let go on the
        middle of the table, the page answers what the desktop page's click way answers, and both read alike -- the hint
        and what is under it, the key that confirms lit with what it says (the option's words: 打出【闪】), the card down."""
        model = self.live["answer"]
        flash = next(piece["id"] for piece in model["hand"] if (piece.get("option") or "").startswith("flash:"))
        steps = [f"drop:{flash}@table"]
        desktop, page = self.desktop_steps({"models": [model], "do": steps})[1:], self.page_steps({"models": [model], "do": steps})[1:]
        line = lambda step: (step["reading"]["bar"]["hint"], step["reading"]["bar"]["detail"], step["reading"]["bar"]["useOn"],
                             step["reading"]["bar"]["useTip"])       # noqa: E731
        sent = lambda step: [message["answer"] for message in step["sent"] if message["kind"] == "answer"]  # noqa: E731
        chosen = lambda step: [card["name"] for card in step["reading"]["hand"] if card["chosen"]]   # noqa: E731
        answer = {"type": "choice", "ids": ["flash:" + flash]}
        # the readings of the one step (the first of each is the model as it was given: not looked at)
        self.assertEqual([line(step) for step in page], [line(step) for step in desktop])
        self.assertEqual([sent(step) for step in page], [step["answered"] for step in desktop])
        self.assertEqual([sent(step) for step in page], [[answer]])
        # what the pages read after the drop, the card down, the key lit with what it says: what the probe printed
        self.assertEqual([line(step) for step in page],
                         [("闪响应", "刘备需要为【杀】打出第1张【闪】。", True, "打出【闪】（♥J）")])
        self.assertEqual([chosen(step) for step in page], [["闪"]])
        self.assertEqual([chosen(step) for step in desktop], [["闪"]])

    def test_what_the_page_reads_is_what_the_desktop_shows(self):
        problems, overlays = [], {}
        for name, case in self.cases():
            desktop, page = self.desktop_steps(case), self.page_steps(case)
            expected = len(case.get("models", [])) + len(case.get("do", [])) + (1 if case.get("form") else 0)
            self.assertEqual((len(desktop), len(page)), (expected, expected), name)
            for index, (want, have) in enumerate(zip(desktop, page)):
                shown, read = dict(want["reading"]), dict(have["reading"])
                read.pop("sprite", None)                      # the web page adds the sprite of the host; the desktop has Qt's own way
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
        # the end of the game is laid over the table: the words of the model, and the seed the model carries -- in every
        # scene whose model is the end of a game (the end itself, and the log of a game that is over at its two levels).
        # The desktop page is only shown the model there: its overlay is not looked at
        result = self.made["result"]
        overlay = {
            "title": result["result"]["title"], "text": result["result"]["text"],
            "facts": "打了 " + str(result["result"]["turns"]) + " 回合" + GAP + "·" + GAP + "种子 " + str(result["seed"]),
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}}
        end = self.live["marks_end"]
        by_hand = {"title": end["result"]["title"], "text": end["result"]["text"],
                   "facts": "打了 " + str(end["result"]["turns"]) + " 回合" + GAP + "·" + GAP + "种子 " + str(end["seed"]),
                   "status": "", "tips": overlay["tips"]}
        self.assertEqual(overlays, {"result": overlay, "the log at the level of the battle, and of everything": overlay,
                                    "the marks of identity: at the end of the game": by_hand})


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


def _marked_stops() -> tuple[dict, dict, dict, dict]:
    """Four models with marks of identity (2026-12-29) of the game the tests of the pages play (``PAGE_FIVE``: P1 甘宁, a rebel; the
    stops are ``MarkTests`` of the presenter's tests'): its first stop by the automatic way -- nothing marked, every hidden seat
    believed alike --; the person's prompt of the 决斗 of the fifth turn by the automatic way -- 张飞 believed the loyalist, 大乔 a
    rebel, 周瑜 the loyalist --; and that stop by hand, with nothing marked and with 周瑜 (AI2) marked a rebel by the player."""
    theme = presenter.Theme.load()
    ways = (presenter.RoleMarks(), presenter.RoleMarks(presenter.MANUAL), presenter.RoleMarks(presenter.MANUAL, {"AI2": "rebel"}))
    stops = marks_walk(page_five_table(), theme, *ways)
    opening = next(stops)[1][0]
    for _, (auto, plain, hand), _ in stops:
        if presenter.waits_for_person(auto) and auto["request"]["prompt"] == "duel_kill":
            return opening, auto, plain, hand
    raise AssertionError("the game has no stop duel_kill of the person")


def _marked_end() -> dict:
    """The end of the game of ``_marked_stops``, by hand with 周瑜 (AI2) marked a rebel by the player: he lives to the end (the
    person, 张飞 and 大乔 fall; the game is lost in the nineteenth turn), so the mark set by hand is worn there -- under the end."""
    last = None
    for _, (_, _, hand), _ in marks_walk(page_five_table(), presenter.Theme.load(), presenter.RoleMarks(),
                                         presenter.RoleMarks(presenter.MANUAL), presenter.RoleMarks(presenter.MANUAL, {"AI2": "rebel"})):
        last = hand
    return last


def _borrow_offered(setup: dict) -> dict:
    """The model of the first stop of the person's play phase at which they hold a 借刀杀人 that can be used: the game
    from ``setup`` is played by the computer until then (2026-12-11: the card names both its seats when it is used, so
    this is where the second is chosen -- until that day the rules asked for it after the card was played)."""
    return _stop(setup, PLAY, where=lambda model: any(action["id"].startswith("play:borrow_sword:")
                                                     for action in model["request"]["actions"]))


def _stop_of(games: list, kind: str, prompt: str | None = None, where=None, yes_to=()) -> dict:
    """The model of the first stop of ``kind`` in the first of the ``games`` (setups, a seed each) that has one: a game of
    the wild kingdom has such a stop at one seed and not at another, and what the computer does in it changes with the
    rules -- the first seed that has it is taken."""
    for setup in games:
        try:
            return _stop(setup, kind, prompt, where=where, yes_to=yes_to)
        except (AssertionError, Refused) as error:     # no such stop in this game, or the computer's answer was refused on the way
            last = error
    raise AssertionError(f"none of {len(games)} games has a stop {prompt or kind}: {last}")


def _wild_games(**setup) -> list:
    """Setups of games of the wild kingdom from eight seeds on: five players, medium, my role a rebel's, unless ``setup`` says
    otherwise."""
    return [dict(mode="five_player_identity", difficulty="medium", hero_pool="wild", identity="rebel", seed=DUEL_SEED + offset, **setup)
            for offset in range(24)]


def _segments_of(setup: dict, skill: str | None = None, most: int | None = None) -> list[dict]:
    """The 段 the person's button opens at the play stops of a game at which a skill that opens by one is on (``skill``:
    that skill alone; ``most``: no more than that many).  The game is played by the computer; at each such stop the button is
    pressed as a page presses it, the model of the 段 is kept (its log left out, as ``_stops_of`` keeps a stop), and the 段 is
    left by 取消 -- so the game goes on as the computer plays it."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    theme, transition, after, found = presenter.Theme.load(), table.start(), 0, []
    while transition.request is not None and not (most is not None and len(found) >= most):
        model = presenter.game_view(table, theme, after=after)
        after = model["seq"]
        request = transition.request
        opening = [action["id"][len("skill:"):] for action in request.actions
                   if action["id"].startswith("skill:") and action["id"].count(":") == 1
                   and SKILLS[action["id"][len("skill:"):]].opens and (skill is None or action["id"] == f"skill:{skill}")]
        if request.kind == PLAY and opening:
            choice = presenter.Choice()
            choice.sync(model)
            table.step(table.pending.id, presenter.click_skill(model, choice, opening[0]))
            segment = presenter.game_view(table, theme, after=after)
            found.append(dict(segment, log=[], sounds=[]))
            choice.sync(segment)
            transition = table.step(table.pending.id, presenter.cancel(segment, choice))
            continue
        transition = table.step(request.id, table.computer_answer(request))
    return found


def _segment(setup: dict, skill: str) -> dict:
    """The model of the first 段 that the button of ``skill`` opens in a game from ``setup``."""
    return _segments_of(setup, skill, most=1)[0]


def _every_chip(model: dict, theme: presenter.Theme) -> dict:
    """A copy of ``model`` in which every chip a plate can draw is on the table, laid on seats that had no chips of their own
    where there are: a seat whose card lies face down over a pile of three cards, one of them not to be seen; one with six
    states, more than a line of marks holds; and the card in the first full slot of a seat marked 切裂.  A stop of a real
    game with three chips on one seat is rare, so this one is made; what each seat is given is what the skills of the wild
    kingdom leave on it, and its chips are the presenter's of that (``seat_marks``)."""
    out = copy.deepcopy(model)
    spare = [presenter.card_view("card:" + card_id, theme)
             for card_id in ("spades_7_standard_1", "hearts_2_standard_1", "clubs_10_standard_1")]
    states = [state for state in ("fanatic", "lightning", "juji", "burn", "wish", "pouch") if state in theme.data["states"]]
    plain = [seat for seat in out["seats"] if not seat["me"] and not seat["chips"]]
    given = {}
    if plain:
        given[plain[0]["id"]] = {"turned": True, "piles": [
            {"id": "qi", "name": theme.data["piles"]["qi"], "cards": spare[:2], "hidden": 1}]}
    if len(plain) > 1:
        given[plain[1]["id"]] = {"states": [{"id": state, "name": theme.data["states"][state]} for state in states]}
    armed = next((seat for seat in out["seats"] if any(slot["card"] for slot in seat["slots"])), None)
    if armed is not None:
        given.setdefault(armed["id"], {})["cut"] = next(slot["card"] for slot in armed["slots"] if slot["card"])
    for seat in out["seats"]:
        seat.update(given.get(seat["id"], {}))
        seat["chips"] = presenter.seat_marks(seat, theme)
    return out


def _vigour_of(model: dict, points: int) -> dict:
    """A copy of ``model`` in which the first of the other seats that is still in the game has ``points`` of vigour at
    most -- more than the row of its card holds as dots, so that the card writes x/y -- and four of them."""
    out = copy.deepcopy(model)
    seat = next(seat for seat in out["seats"] if not seat["me"] and seat["alive"])
    seat["max_hp"], seat["hp"] = points, 4
    return out


def _hero_of(model: dict, hero: dict, theme=None) -> dict:
    """A copy of ``model`` in which the first of the other seats is ``hero`` (a hero as ``presenter.hero_view`` says of
    one, with the skills it has: ``skill_standing`` of the model's own seat for the hero's skills; ``theme`` says
    which, where ``hero`` names none of the model's seats)."""
    out = copy.deepcopy(model)
    seat = next(seat for seat in out["seats"] if not seat["me"])
    words = theme or presenter.Theme.load()
    hero = dict(hero)
    hero["skills"] = [presenter.skill_standing(presenter.skill_view(skill_id, words), words, False, False)
                      for skill_id in (skill["id"] for skill in hero["skills"])]
    seat["hero"] = hero
    return out


def _shown(line: dict) -> str:
    """A line of the log in plain words, as a page shows it: its pieces, with the sign of a suit where the rules wrote its
    word and the rank after it (``shownLog`` of shark.js, ``_words`` of ui/panels.py)."""
    if not line.get("parts"):
        return line["text"]
    return "".join(part if isinstance(part, str) else presenter.suit_sign(part["suit"]) + str(part.get("rank") or "")
                   for part in line["parts"])


NBSP = chr(0xA0)
"""A no-break space.  The page writes one before the name of whose turn it is (HTML folds plain spaces); the desktop page
writes a plain space there, for rich text folds a no-break one into a plain one.  To the eye they are one blank."""


def _same(want, have) -> bool:
    """Whether two readings say the same: a no-break space and a space are one blank (``NBSP``)."""
    if isinstance(want, str) and isinstance(have, str):
        return want.replace(NBSP, " ") == have.replace(NBSP, " ")
    return want == have


def differences(want, have, place=""):
    """Where two readings differ (a no-break space and a space do not set them apart: ``_same``)."""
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
    return [] if _same(want, have) else [f"{place}: desktop {want!r} | page {have!r}"]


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


def stopped(setup: dict, prompt: str) -> tuple[Table, dict]:
    """A table of a game from ``setup`` brought by the computer's answers to its first request of the prompt ``prompt``,
    and the model of that stop; the request is waited with there."""
    table = Table(TableSetup(**setup), presentation=True, pace=lambda kind: 1)
    theme, transition, after = presenter.Theme.load(), table.start(), 0
    while transition.request.prompt != prompt:
        after = presenter.game_view(table, theme, after=after)["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    return table, presenter.game_view(table, theme, after=after)


def following(table: Table, model: dict, plan: dict, theme) -> list[dict]:
    """The models the server gives for one arrangement of the tray (the ``plan`` of ``model``): the answer of the plan
    is given to the table and then each of its ``queue`` to the request it is for, as a page sends them; one model
    after each answer, read as a page reads it."""
    models, after = [], model["seq"]
    for answer in [plan["answer"]] + [step["answer"] for step in plan["queue"]]:
        table.step(table.pending.id, answer)
        after_model = presenter.game_view(table, theme, after=after)
        after = after_model["seq"]
        models.append(after_model)
    return models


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
        cls.form = {"form": cls.samples["setup"], "codex": presenter.codex_view(cls.theme), "stats": STATS,
                    "name": cls.theme.name}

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
                         ([450], True, "速度 1×：每个动作停多久再往下走；点一下换成 2×"))   # the one key says what a click goes on to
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
        nothing = dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None, as_kind=None)
        first, chosen, came_up, nothing_sent, end, end_again, skip = self.play(
            models=[play], do=["card:" + free["card"]["id"], "card:" + free["card"]["id"], "use", "end", "end", "skip"])
        self.assertEqual((first["sent"], first["state"]["choice"], first["reading"]["bar"]["useOn"]), ([], nothing, False))
        self.assertEqual((chosen["sent"], chosen["state"]["choice"]["cards"], chosen["reading"]["bar"]["useOn"], chosen["reading"]["bar"]["useTip"]),
                         ([], [free["card"]["id"]], True, free["label"]))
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
        aimed_name = next(seat["hero"]["name"] for seat in play["seats"] if seat["id"] == aimed["targets"][0])
        self.assertEqual((aimed_at["state"]["choice"]["targets"], aimed_at["reading"]["bar"]["useOn"], aimed_at["reading"]["bar"]["useTip"]),
                         (aimed["targets"], True, aimed["label"] + GAP + "→ " + aimed_name))
        self.assertEqual((let_go["state"]["choice"]["targets"], let_go["reading"]["bar"]["useOn"]), ([], False))
        self.assertEqual((aimed_again["reading"]["bar"]["useOn"], played["sent"]), (True, self.answer_to(number, {"type": "action", "id": aimed["id"]})))

    def test_in_a_prompt_an_answer_goes_down_until_the_key_that_confirms_and_取消_declines_the_prompt(self):
        prompt, discard, zhiheng = self.samples["prompt"], self.samples["discard"], self.zhiheng
        number = prompt["request"]["id"]
        flash = next(item for item in prompt["hand"] if item["option"])
        nothing = dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None, as_kind=None)
        down = dict(nothing, chosen=[flash["option"]])
        first, chosen, up, down_again, played, end, skip = self.play(
            models=[prompt], do=["card:" + flash["id"], "card:" + flash["id"], "card:" + flash["id"], "use", "end", "skip"])
        self.assertEqual((first["sent"], first["state"]["choice"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"],
                          first["reading"]["bar"]["cancelTip"]), ([], nothing, False, True, "放弃响应"))
        self.assertEqual((chosen["sent"], chosen["state"]["choice"], chosen["reading"]["bar"]["useOn"], chosen["reading"]["bar"]["useTip"]),
                         ([], down, True, "打出【闪】（♦4）"))   # the 军争 deck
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
        self.assertEqual((one["state"]["choice"]["chosen"], one["reading"]["bar"]["useTip"]), (["discard:card:hearts_2_standard_1"], "闪 ♥2"))   # the 军争 deck
        self.assertEqual((other["state"]["choice"]["chosen"], other["reading"]["bar"]["useTip"]), (["discard:card:hearts_2_standard_2"], "闪 ♥2"))
        self.assertEqual(played["sent"], self.answer_to(discard["request"]["id"], {"type": "choice", "ids": ["discard:card:hearts_2_standard_2"]}))
        # one that takes several keeps what is down, in the order it went down, until its key
        cards = [item["id"] for item in zhiheng["hand"] if item.get("option")]
        one, two, one_again, played, again = self.play(models=[zhiheng], do=["card:" + cards[0], "card:" + cards[1], "card:" + cards[0], "use", "use"])[1:]
        self.assertEqual([step["state"]["choice"]["chosen"] for step in (one, two, one_again)],
                         [["discard:card:spades_10_contention_1"], ["discard:card:spades_10_contention_1", "discard:card:hearts_4_standard_2"],
                          ["discard:card:hearts_4_standard_2"]])   # the 军争 deck
        self.assertEqual((one["sent"], two["sent"], one_again["sent"]), ([], [], []))
        self.assertEqual((two["reading"]["bar"]["word"], two["reading"]["bar"]["useTip"]), ("弃置", "兵粮寸断 ♠10；五谷丰登 ♥4"))   # the 军争 deck
        self.assertEqual((played["sent"], again["sent"]),
                         (self.answer_to(zhiheng["request"]["id"], {"type": "choice", "ids": ["discard:card:hearts_4_standard_2"]}), []))   # the 军争 deck
        _, one, cleared, nothing_sent = self.play(models=[zhiheng], do=["card:" + cards[0], "cancel", "use"])
        self.assertEqual((one["reading"]["bar"]["useOn"], cleared["state"]["choice"]["chosen"], cleared["reading"]["bar"]["useOn"],
                          nothing_sent["sent"]), (True, [], False, []))
    def test_a_prompt_is_answered_in_the_tray_and_an_arrangement_is_sent_answer_by_answer(self):
        """The tray on the side of the page.  A click in it comes to the presenter's click and answers nothing.  The key
        that confirms sends the first answer of an arrangement of 观星 and, as each following model comes, the page sends
        the next of the rest by itself -- no click, each request once -- until nothing is left; the model of the request
        after gets nothing.  取消 once the first answer went changes nothing: the arrangement was confirmed and its
        answers follow.  过河拆桥 with the weapon clicked is two answers: the area, then that card."""
        theme = self.theme
        table, order = stopped(dict(mode="duel", difficulty="medium", hero="zhugeliang", seed=BASE_SEED + 3), "guanxing_order")
        first, second = [card["id"] for card in order["request"]["pool"]]
        names = {card["id"]: card["name"] for card in order["request"]["pool"]}
        choice = presenter.Choice()
        choice.sync(order)
        for zone, index in (("top", 0), ("top", 1), ("top", 0)):        # the two swapped, the first of them sent to the bottom row
            presenter.click_tray(order, choice, zone, index)
        presenter.click_tray_row(order, choice, "bottom")
        plan = presenter.plan(order, choice)
        rest = [{"prompt": "guanxing_order", "answer": {"type": "choice", "ids": ["done"]}},
                {"prompt": "guanxing_bottom_order", "answer": {"type": "choice", "ids": ["bottom:" + second]}}]
        self.assertEqual((plan["answer"], plan["queue"]), ({"type": "choice", "ids": ["top:" + first]}, rest))
        follow = following(table, order, plan, theme)
        self.assertEqual([model["request"]["prompt"] for model in follow], ["guanxing_order", "guanxing_bottom_order", follow[-1]["request"]["prompt"]])
        takes = ["take:" + self.table(model) for model in follow]      # the models as the server gives them
        arrange = ["tray:top:0", "tray:top:1", "tray:top:0", "tray-row:bottom"]
        steps = self.play(models=[order], do=arrange + ["use"] + takes)
        clicks, (played, second_top, bottom, after) = steps[1:5], steps[5:]
        trays = [step["reading"]["tray"] for step in clicks]
        self.assertEqual([step["sent"] for step in clicks], [[], [], [], []])         # a click in the tray answers nothing
        self.assertEqual([[[item["card"]["id"] for item in zone["items"]] for zone in tray["zones"]] for tray in trays],
                         [[[first, second], []], [[second, first], []], [[second, first], []], [[first], [second]]])
        self.assertEqual([[(item["mark"], item["chosen"]) for zone in tray["zones"] for item in zone["items"]] for tray in trays],
                         [[(True, True), (False, False)], [(False, False), (False, False)], [(True, True), (False, False)], [(False, False), (False, False)]])
        self.assertEqual((trays[0]["layout"], trays[0]["title"], trays[0]["message"], [zone["label"] for zone in trays[0]["zones"]]),
                         ("order", "观星排序", "逐张选择要置于牌堆顶的顺序；完成后剩余牌按原顺序置底。", ["牌堆顶", "牌堆底"]))
        self.assertEqual(trays[0]["zones"][0]["items"][0], {"option": None, "card": {"id": first, "name": names[first]}, "count": None, "label": None,
                                                            "clickable": True, "dim": False, "chosen": True, "mark": True})
        self.assertEqual(played["state"]["queue"], rest)
        self.assertEqual([step["sent"] for step in (played, second_top, bottom, after)],
                         [self.answer_to(order["request"]["id"], plan["answer"]), self.answer_to(follow[0]["request"]["id"], rest[0]["answer"]),
                          self.answer_to(follow[1]["request"]["id"], rest[1]["answer"]), []])
        self.assertEqual([step["state"]["queue"] for step in (second_top, bottom, after)], [rest[1:], [], []])
        self.assertEqual((after["reading"]["tray"], [len(step["sent"]) for step in steps[6:]]), (None, [1, 1, 0]))   # each request answered once
        # 取消 once the first answer went: nothing was declined, and the rest of the arrangement follows all the same
        played, cancelled, followed = self.play(models=[order], do=arrange + ["use", "cancel"] + takes[:1])[5:]
        self.assertEqual((played["sent"], cancelled["sent"], followed["sent"]),
                         (self.answer_to(order["request"]["id"], plan["answer"]), [], self.answer_to(follow[0]["request"]["id"], rest[0]["answer"])))
        # 过河拆桥: the settlement is one 段 (2026-12-22) -- the weapon clicked is taken with the area, and the two
        # go in one answer at once (2026-12-26, the user's word: 选择拆对方装备卡时直接拆掉，不弹第二个窗再选一次)
        table, area = stopped(dict(mode="five_player_identity", difficulty="medium", hero="sunquan", seed=20261604), "dismantle_area")   # the 军争 deck
        target = next(seat for seat in area["seats"] if seat["id"] == area["request"]["context"]["target_id"])
        weapon = target["slots"][0]["card"]["id"]
        choice = presenter.Choice()
        choice.sync(area)
        presenter.click_tray(area, choice, "areas", 1)
        plan = presenter.plan(area, choice)
        self.assertEqual(plan["answer"], {"type": "choice", "ids": ["equipment", "card:" + weapon]})
        self.assertEqual(plan["queue"], [])                      # no follow step: the card went down with the area
        steps = self.play(models=[area], do=["tray:areas:1"])
        clicked = steps[1]
        self.assertEqual(clicked["sent"], self.answer_to(area["request"]["id"], plan["answer"]))

    # the marks of identity (2026-12-29, the user's words of that day: 标记身份（可选自动 或 手动）…; 手动/自动标记身份的按钮，可以放在
    # 游戏内的设置里切换，而不是在主界面切换).  The values are what ``tmp/probe_js_marks2.py`` of the round's folder printed.

    def again(self, model):
        return json.dumps({"v": VERSION, "kind": "table", "view": model, "again": True})

    def role_of(self, step, seat_id):
        """Of a reading of the page: what the label of the role of the seat ``seat_id`` says -- its word, its kind, whether the
        seat can be marked and its mark (the seats and my own plate are both looked at)."""
        reading = step["reading"]
        seat = next(item for item in reading["seats"] + [reading["me"]] if item["id"] == seat_id)
        return seat["role"], seat["roleKind"], seat["markable"], seat["mark"]

    def opened(self, **fields):
        return {"v": VERSION, "kind": "open", "mode": "five_player_identity", "difficulty": "simple", "hero": None, "identity": None,
                "seed": 7, "pool": "standard", "pick": True, **fields}   # no hero named: the drawn one asks the pick (2026-12-29)

    def test_the_way_is_kept_by_the_page_and_said_with_every_game_it_opens(self):
        """The set-up has no keys for the marks: the way is chosen among the settings of a game (the user's second word).  自动 is the
        way where nothing was kept; the way the page keeps -- wherever it was chosen -- is said with EVERY game it opens, and by it
        alone the page marks nothing: the model's is the way it marks by."""
        first, identity, by_hand, opened_hand, by_auto, opened_auto, again = self.play(
            form=self.form, seed=7, store={"pokeshark.settings.pool": "standard"},
            do=["mode:five_player_identity", "marks:manual", "start", "marks:auto", "start", "start"])
        kept = {"pokeshark.settings.pool": "standard"}
        self.assertEqual(([key for key in first["reading"] if "mark" in key.lower()], first["sent"], first["state"]["way"], first["kept"]),
                         ([], [], "auto", kept))
        self.assertEqual(identity["sent"], [])
        self.assertEqual((by_hand["sent"], by_hand["state"]["way"], by_hand["kept"]), ([], "manual", {**kept, "pokeshark.settings.marks": "manual"}))
        self.assertEqual(opened_hand["sent"], [self.opened(marks="manual")])
        # (a game opened, the set-up is kept with the rest -- the way with it)
        opened_kept = {**kept, "pokeshark.settings.difficulty": "simple", "pokeshark.settings.mode": "five_player_identity"}
        self.assertEqual((opened_hand["kept"], by_auto["sent"], by_auto["state"]["way"], by_auto["kept"]),
                         ({**opened_kept, "pokeshark.settings.marks": "manual"}, [], "auto", {**opened_kept, "pokeshark.settings.marks": "auto"}))
        self.assertEqual((opened_auto["sent"], again["sent"]), ([self.opened(marks="auto")], [self.opened(marks="auto")]))
        # kept from last time: 手动 is read back, and a word that is neither way is 自动
        last = lambda word: self.play(form=self.form, seed=7, store={**kept, "pokeshark.settings.marks": word},
                                      do=["mode:five_player_identity", "start"])[2]      # noqa: E731
        self.assertEqual([(step["state"]["way"], step["sent"]) for step in (last("manual"), last("auto"), last("neither"))],
                         [("manual", [self.opened(marks="manual")]), ("auto", [self.opened(marks="auto")]), ("auto", [self.opened(marks="auto")])])

    def test_a_mark_the_page_sets_by_hand_is_sent_to_the_server_and_shown_when_the_model_comes_again(self):
        """The marks are the server's to show: the page tells it all of them, and its own reading stands until the model of the same
        moment comes again (``again``) -- then the seat wears the mark; the mark cleared, the same way back."""
        _, _, plain, marked = _marked_stops()
        # the steps: the model came (``came``), the mark asked for (``asked``), the model with it (``shown``), the mark cleared
        # (``cleared``), the model without it (``unshown``)
        came, asked, shown, cleared, unshown = self.play(
            form=self.form, models=[plain],
            do=["mark:AI2@rebel", "take:" + self.again(marked), "mark:AI2@", "take:" + self.again(plain)])[1:]
        a_list = ("？", "unknown", True, None)                 # a seat that can be marked and is not: its label opens the picker
        worn = ("反贼", "manual", True, {"role": "rebel", "how": "manual", "sure": None})
        self.assertEqual((came["sent"], came["reading"]["marks"]["mode"], came["state"]["marks"], came["state"]["way"]), ([], "manual", {}, "auto"))
        self.assertEqual((asked["sent"], asked["state"]["marks"], self.role_of(asked, "AI2")),
                         ([{"v": VERSION, "kind": "marks", "mode": "manual", "roles": {"AI2": "rebel"}}], {"AI2": "rebel"}, a_list))   # the page waits for the server's model
        self.assertEqual((shown["sent"], self.role_of(shown, "AI2"), shown["state"]["lines"], shown["left"]),
                         ([], worn, came["state"]["lines"], came["left"]))
        self.assertEqual([self.role_of(shown, name)[:2] for name in ("AI4", "AI3", "AI1", "P1")],
                         [("？", "unknown"), ("？", "unknown"), ("主公", "named"), ("反贼", "named")])
        # cleared: the server is told there are none, and the seat is a question mark again when its model comes
        self.assertEqual((cleared["sent"], cleared["state"]["marks"], self.role_of(cleared, "AI2")),
                         ([{"v": VERSION, "kind": "marks", "mode": "manual", "roles": {}}], {}, worn))
        self.assertEqual((unshown["sent"], self.role_of(unshown, "AI2"), unshown["reading"]["log"]), ([], a_list, shown["reading"]["log"]))

    def test_the_way_is_switched_in_the_settings_of_the_game_and_the_marks_set_by_hand_are_kept_whatever_the_way(self):
        """A way chosen where the game on the page marks by another is told to the server at once, with every mark set by hand, and
        the model comes again by it: nothing moves (the request waited for is the same, the log gains no line, what was
        acknowledged is not answered twice).  自动 shows the computer's marks and opens no picker; the marks set by hand are kept
        all the same and stand again where the way comes back to 手动."""
        _, by_computer, plain, marked = _marked_stops()
        steps = self.play(form=self.form, models=[plain], do=[
            "marks:manual", "mark:AI2@rebel", "marks:auto", "take:" + self.again(by_computer), "marks:auto", "mark:AI2@rebel",
            "marks:manual", "take:" + self.again(marked), "mark:AI2@", "take:" + self.again(plain), "marks:bogus", "take:" + self.again(by_computer)])[1:]
        came, same, asked, switched, by_computer_came, same_auto, by_hand_under_auto, back, worn, cleared, plain_again, neither, by_computer_again = steps
        told = lambda mode, roles: {"v": VERSION, "kind": "marks", "mode": mode, "roles": roles}      # noqa: E731
        a_list = ("？", "unknown", True, None)
        self.assertEqual((same["sent"], same["state"]["way"]), ([], "manual"))                 # the model says this way already
        self.assertEqual((asked["sent"], asked["state"]["marks"]), ([told("manual", {"AI2": "rebel"})], {"AI2": "rebel"}))
        # 自动 in the settings: the server is told the way with the mark set by hand, and its model shows the computer's
        self.assertEqual((same["state"]["way"], switched["sent"], switched["state"]["marks"], switched["state"]["way"]),
                         ("manual", [told("auto", {"AI2": "rebel"})], {"AI2": "rebel"}, "auto"))
        self.assertEqual([self.role_of(by_computer_came, name)[:2] for name in ("AI4", "AI3", "AI2", "AI1", "P1")],
                         [("忠臣?", "auto"), ("反贼?", "auto"), ("忠臣?", "auto"), ("主公", "named"), ("反贼", "named")])
        self.assertEqual((by_computer_came["state"]["marks"], by_computer_came["state"]["lines"], by_computer_came["left"]),
                         ({"AI2": "rebel"}, came["state"]["lines"], came["left"]))
        self.assertEqual(same_auto["sent"], [])                                                 # the model says this way already
        self.assertEqual((by_hand_under_auto["sent"], by_hand_under_auto["state"]["marks"]), ([], {"AI2": "rebel"}))   # no picker by the automatic way
        # 手动 again: told with the mark set by hand, and the seat wears it when the model comes
        self.assertEqual((back["sent"], back["state"]["marks"], back["state"]["way"]), ([told("manual", {"AI2": "rebel"})], {"AI2": "rebel"}, "manual"))
        self.assertEqual(self.role_of(worn, "AI2"), ("反贼", "manual", True, {"role": "rebel", "how": "manual", "sure": None}))
        self.assertEqual((cleared["sent"], cleared["state"]["marks"]), ([told("manual", {})], {}))
        self.assertEqual(self.role_of(plain_again, "AI2"), a_list)
        self.assertEqual((neither["sent"], neither["state"]["way"]), ([told("auto", {})], "auto"))     # a word that is neither way: 自动
        self.assertEqual([self.role_of(by_computer_again, name)[:2] for name in ("AI4", "AI3", "AI2")], [("忠臣?", "auto"), ("反贼?", "auto"), ("忠臣?", "auto")])
        # every model that came again moved nothing
        self.assertEqual([(step["state"]["lines"], step["left"], step["reading"]["log"] == came["reading"]["log"]) for step in steps],
                         [(came["state"]["lines"], came["left"], True)] * len(steps))

    def test_a_model_that_comes_again_moves_nothing(self):
        """``again``: a pause the page acknowledged stays acknowledged -- it is not answered twice --, the log gains no line and
        the request waited for is the same; the marks of the automatic way are read as any model's are."""
        opening, _, _, _ = _marked_stops()
        pause = opening["request"]["ms"]                       # the tables of the tests hold each pause for a moment
        came, held, again, later = self.play(models=[opening], do=[f"wait:{pause}", "take:" + self.again(opening), "wait:700"])
        acknowledged = [{"v": VERSION, "kind": "answer", "request": opening["request"]["id"], "answer": {"type": "presented"}}]
        self.assertEqual((opening["request"]["kind"], came["sent"], came["left"], self.role_of(came, "AI2")),
                         ("present", [], [pause], ("？", "unknown", True, None)))
        self.assertEqual((held["sent"], held["left"]), (acknowledged, []))
        self.assertEqual((again["sent"], again["left"], again["state"]["lines"], again["reading"]["log"]),
                         ([], [], held["state"]["lines"], held["reading"]["log"]))
        self.assertEqual((later["sent"], later["left"]), ([], []))
        _, stop, _, _ = _marked_stops()                       # the person's stop of the fifth turn: two seats marked by the automatic way
        came = self.play(models=[stop])[0]
        self.assertEqual([self.role_of(came, name) for name in ("AI4", "AI3", "AI2", "AI1", "P1")],
                         [("忠臣?", "auto", True, {"role": "loyalist", "how": "auto", "sure": 0.893}),
                          ("反贼?", "auto", True, {"role": "rebel", "how": "auto", "sure": 0.843}),
                          ("忠臣?", "auto", True, {"role": "loyalist", "how": "auto", "sure": 0.827}),
                          ("主公", "named", False, None), ("反贼", "named", False, None)])
        self.assertEqual((came["reading"]["marks"], came["reading"]["marks"] == stop["marks"]), (stop["marks"], True))

    def test_nothing_is_marked_where_no_game_is_on_and_a_game_without_marks_opens_no_settings(self):
        """No game on the page: nothing is sent, whichever way is chosen.  Over a game the server marks by the automatic way the
        way switched to 手动 is told to the server and the page reads the computer's marks until its model comes -- then the label
        is a picker's and a mark by hand goes as any other."""
        _, by_computer, plain, _ = _marked_stops()
        first, by_hand, asked = self.play(form=self.form, do=["marks:manual", "mark:AI2@rebel"])
        self.assertEqual((first["sent"], by_hand["sent"], asked["sent"], asked["state"]["marks"]), ([], [], [], {}))
        came, same, told, by_hand_came, marked = self.play(
            models=[by_computer], do=["marks:auto", "marks:manual", "take:" + self.again(plain), "mark:AI2@rebel"])
        self.assertEqual((came["reading"]["marks"]["mode"], same["sent"]), ("auto", []))
        self.assertEqual((told["sent"], told["state"]["marks"], told["state"]["way"]),
                         ([{"v": VERSION, "kind": "marks", "mode": "manual", "roles": {}}], {}, "manual"))
        self.assertEqual(self.role_of(told, "AI2"), ("忠臣?", "auto", True, {"role": "loyalist", "how": "auto", "sure": 0.827}))
        self.assertEqual((by_hand_came["sent"], self.role_of(by_hand_came, "AI2")), ([], ("？", "unknown", True, None)))
        self.assertEqual((marked["sent"], marked["state"]["marks"]), ([{"v": VERSION, "kind": "marks", "mode": "manual", "roles": {"AI2": "rebel"}}], {"AI2": "rebel"}))
        # a game without hidden identities has nothing to set: no marks in its model, and the way chosen is sent nowhere
        duel, chosen = self.play(models=[self.samples["play"]], do=["marks:manual"])
        self.assertEqual((duel["reading"]["marks"], duel["reading"]["settings"], duel["reading"]["top"]["tips"]["settings"],
                          chosen["sent"], chosen["state"]["marks"]), (None, {"word": "设置", "shown": False}, "这一局的设置", [], {}))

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
            form=self.form, seed=20261207, store={"pokeshark.settings.pool": "standard"},
            do=["hero:caocao", "start", "take:" + self.refused(reason="setup", detail="unknown mode: nope"), "start"])
        self.assertEqual((first["reading"]["warn"], first["reading"]["hero"], hero["reading"]["hero"]), ("", 0, 1))
        opened = {"v": VERSION, "kind": "open", "mode": "duel", "difficulty": "simple", "hero": "caocao", "identity": None,
                  "seed": 20261207, "pool": "standard", "marks": "auto"}
        self.assertEqual((started["sent"], refused["reading"]["warn"], again["sent"]),
                         ([opened], "这样开不了一局：unknown mode: nope", [opened]))
        first, started = self.play(form=self.form, seed=0, store={}, do=["start"])
        # 宝可梦 where nothing is kept, with the base pack on alone (2026-12-15, the draft: it is on by default): the
        # pool is sent as it is written
        self.assertEqual(started["sent"], [dict(opened, hero=None, seed=None, pool="wild+B00", pick=True)])
        # only what changed is kept: the pool of heroes is kept as the mode and the difficulty are
        self.assertEqual(started["kept"], {"pokeshark.settings.mode": "duel", "pokeshark.settings.difficulty": "simple",
                                           "pokeshark.settings.pool": "wild+B00"})

    def test_what_was_played_last_time_is_chosen_again_and_what_is_not_known_any_more_is_the_first(self):
        kept = {"pokeshark.settings.mode": "five_player_identity", "pokeshark.settings.difficulty": "hard",
                "pokeshark.settings.hero": "caocao", "pokeshark.settings.identity": "loyalist", "pokeshark.settings.speed": 4,
                "pokeshark.settings.pool": "standard"}                        # 曹操 is of the Three Kingdoms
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
                                            "identity": None, "seed": None, "pool": "wild+B00", "pick": True,
                                            "marks": "auto"}])                         # 宝可梦, the base pack on, where nothing is kept; 自动
        self.assertEqual(started["kept"]["pokeshark.settings.mode"], "two_heroes")
        self.assertNotIn("pokeshark.settings.identity", started["kept"])

    def test_the_set_up_offers_the_pools_of_heroes_and_the_heroes_of_the_pool_chosen(self):
        """The pools of heroes: a button for each pool of the form (宝可梦 and 三国, what the user asked for on 2026-12-11),
        the first on by default; the list of heroes is the pool's, in the order of the form, and the line under it counts
        the pool; a hero chosen that is not in the pool chosen gives way to a drawn one; what is sent when a game starts
        says the pool, and the pool is kept with the other settings and read back -- a kept one the form no longer has
        is the first.  For 宝可梦 the list is that of the packs that are on (2026-12-15): the base pack alone where
        nothing is kept; the packs are remembered while 三国 is drawn from; a pool kept with its packs, and one kept
        from before there were packs, are read back."""
        form = self.samples["setup"]
        wild, standard = form["pools"]
        base, third = form["packs"][0]["heroes"], next(pack["heroes"] for pack in form["packs"] if pack["id"] == "E03")
        both = [hero_id for hero_id in wild["heroes"] if hero_id in set(base) | set(third)]      # the pool's order
        keys = [["B00", "初始伙伴"], ["E01", "探索之旅"], ["E02", "崭露锋芒"], ["E03", "蜕变之路"], ["E04", "玄机百变"], ["E05", "奇想无界"],
                ["L00", "七域传说"], ["C01", "万象天境"]]
        first, third_on, mudsdale, other, back, started = self.play(form=self.form, store={}, do=[
            "pack:E03", "hero:mudsdale", "pool:standard", "pool:wild", "start"])
        # the key of the pack of cards (万象天境) beside the pool of the standard heroes: on where it is clicked and
        # written in the pool a game is opened from; no hero is drawn from it (the list is the pool's still)
        card_on, started_on = self.play(form=self.form, store={}, do=["pool:standard", "pack:C01", "start"])[2:4]
        self.assertEqual((card_on["reading"]["packsShown"], len(card_on["reading"]["heroes"]),
                          [item[0] for item in card_on["reading"]["packs"] if item[2]]),
                         (True, 1 + len(standard["heroes"]), ["C01"]))
        self.assertEqual([item[0] for item in card_on["reading"]["heroes"][1:]], standard["heroes"])
        self.assertEqual(started_on["sent"][0]["pool"], "standard+C01")
        self.assertEqual((first["reading"]["pools"], first["reading"]["poolNotes"]),
                         ([["wild", "宝可梦", True], ["standard", "三国", False]], ["以宝可梦命名的八十五个武将", "三国杀的二十五个武将"]))
        # the base pack alone where nothing is kept: its heroes, in the order of the form, and the line counts them
        self.assertEqual((first["reading"]["packs"], first["reading"]["packsShown"], len(first["reading"]["heroes"]), first["reading"]["hero"],
                          first["reading"]["heroNote"]),
                         ([[*key, on] for key, on in zip(keys, [True, False, False, False, False, False, False, False])], True, 1 + len(base), 0,
                          ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"]))
        self.assertEqual([item[0] for item in first["reading"]["heroes"][1:]], base)
        # a pack switched on: its heroes join the list, in the order of the form, and the line counts them
        self.assertEqual(([item[0] for item in third_on["reading"]["packs"] if item[2]], len(third_on["reading"]["heroes"]),
                          third_on["reading"]["heroNote"]), (["B00", "E03"], 1 + len(both), ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"]))
        self.assertEqual([item[0] for item in third_on["reading"]["heroes"][1:]], both)
        self.assertEqual(mudsdale["reading"]["hero"], 1 + both.index("mudsdale"))
        # another pool: its heroes, and the hero chosen gives way where it is not among them; the keys of the packs of
        # heroes are hidden, and the key of the pack of cards (万象天境) stands beside any pool (2026-12-23).  The hidden
        # keys keep what was on, as the desktop's do
        self.assertEqual(([item[0] for item in other["reading"]["pools"] if item[2]], other["reading"]["hero"],
                          len(other["reading"]["heroes"]), other["reading"]["heroNote"], other["reading"]["packsShown"],
                          [item[0] for item in other["reading"]["packs"] if item[2]]),
                         (["standard"], 0, 1 + len(standard["heroes"]), ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"], True, ["B00", "E03"]))
        self.assertEqual([item[0] for item in other["reading"]["heroes"][1:]], standard["heroes"])
        # back to the Pokémon: the packs as they were left, and nothing is remembered of the hero that gave way
        self.assertEqual((back["reading"]["hero"], len(back["reading"]["heroes"]), back["reading"]["heroNote"],
                          [item[0] for item in back["reading"]["packs"] if item[2]]),
                         (0, 1 + len(both), ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"], ["B00", "E03"]))
        opened = {"v": VERSION, "kind": "open", "mode": "duel", "difficulty": "simple", "hero": None, "identity": None,
                  "seed": None, "pool": "wild+B00+E03", "pick": True, "marks": "auto"}
        # the pick rides on 随机武将 since 2026-12-29: no hero named, the game asks the candidates (the key 选将 was its own;
        # not so of the way of the marks, said with every game since 2026-12-29: a page that says none is taken to mark 自动)
        self.assertEqual((started["sent"], started["state"]["last"]), ([opened], {"mode": "duel", "difficulty": "simple", "hero": None,
                                                                                "identity": None, "seed": None, "pool": "wild+B00+E03",
                                                                                "pick": True}))
        self.assertEqual(started["kept"], {"pokeshark.settings.mode": "duel", "pokeshark.settings.difficulty": "simple",
                                           "pokeshark.settings.pool": "wild+B00+E03"})
        # what was played last time: the pool and a hero of it are chosen again; a hero that is not in the pool gives way
        reading = self.play(form=self.form, store={"pokeshark.settings.pool": "standard", "pokeshark.settings.hero": "caocao"})[0]["reading"]
        self.assertEqual(([item[0] for item in reading["pools"] if item[2]], reading["hero"]),
                         (["standard"], 1 + standard["heroes"].index("caocao")))
        reading = self.play(form=self.form, store={"pokeshark.settings.pool": "standard", "pokeshark.settings.hero": "mudsdale"})[0]["reading"]
        self.assertEqual(([item[0] for item in reading["pools"] if item[2]], reading["hero"]), (["standard"], 0))
        reading = self.play(form=self.form, store={"pokeshark.settings.pool": "nope"})[0]["reading"]
        self.assertEqual([item[0] for item in reading["pools"] if item[2]], ["wild"])
        # a pool kept with the packs it names: those on, as it was written; one kept from before there were packs: every
        # pack on, as that player had them
        reading = self.play(form=self.form, store={"pokeshark.settings.pool": "wild+E03", "pokeshark.settings.hero": "mudsdale"})[0]["reading"]
        self.assertEqual(([item[0] for item in reading["packs"] if item[2]], [item[0] for item in reading["heroes"][1:]], reading["hero"],
                          reading["heroNote"][0]), (["E03"], third, 1 + third.index("mudsdale"), "野　阿罗拉　重泥挽马　4 点体力"))
        reading = self.play(form=self.form, store={"pokeshark.settings.pool": "wild"})[0]["reading"]
        self.assertEqual(([item[0] for item in reading["packs"] if item[2]], len(reading["heroes"]), reading["heroNote"]),
                         (["B00", "E01", "E02", "E03", "E04", "E05", "L00"], 1 + len(wild["heroes"]), ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"]))
        # a mark with no pack after it, and a pack the data no longer has: the base pack alone
        for kept in ("wild+", "wild+B09"):
            reading = self.play(form=self.form, store={"pokeshark.settings.pool": kept})[0]["reading"]
            self.assertEqual(([item[0] for item in reading["packs"] if item[2]], [item[0] for item in reading["heroes"][1:]], reading["heroNote"]),
                             (["B00"], base, ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"]), kept)
        # 再来一局 opens the game with the pool it was begun with, its packs and its hero
        steps = self.play(form=self.form, do=["pack:E03", "pack:C01", "hero:mudsdale", "start",
                                              "take:" + self.table(self.samples["wild"]), "again"])
        self.assertEqual((steps[4]["sent"][0]["pool"], steps[4]["sent"][0]["hero"]), ("wild+B00+E03+C01", "mudsdale"))
        self.assertEqual(steps[-1]["sent"], steps[4]["sent"])
        # a form that names no pool: no button, every hero offered, no pool sent
        bare = dict(self.form, form={key: value for key, value in form.items() if key != "pools"})
        first, hero, started = self.play(form=bare, do=["hero:mudsdale", "start"])
        self.assertEqual((first["reading"]["pools"], first["reading"]["poolNotes"], len(first["reading"]["heroes"]),
                          first["reading"]["heroNote"]), ([], [], 1 + len(form["heroes"]), ["随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"]))
        self.assertEqual((started["sent"][0]["hero"], "pool" in started["sent"][0]), ("mudsdale", False))

    def test_the_wild_kingdom_is_read_chips_tags_and_all(self):
        """A game of the wild kingdom: each plate's chips as the model has them, and the plate's tool tip ending with the
        chips that say more than their word; my skills with the word that says what each is (a limited one 限定技, a locked one
        锁定技); where the model says so, a plate is hatched and the name of a card struck out."""
        wild = self.samples["wild"]
        mine = next(seat for seat in wild["seats"] if seat["me"])
        self.assertTrue(mine["chips"], "the sample has a pile on my plate")
        self.assertTrue(any(chip["tip"] and chip["tip"] != chip["name"] for chip in mine["chips"]), "and its cards are told")
        asked = next(entry["id"] for entry in presenter.plan(wild, presenter.Choice())["skills"] if entry["on"])
        first, clicked, up = self.play(models=[wild], do=["skill:" + asked, "skill:" + asked])
        seats = {seat["id"]: seat for seat in first["reading"]["seats"] + [first["reading"]["me"]]}
        for seat in wild["seats"]:
            shown = seats[seat["id"]]
            self.assertEqual(shown["chips"], [{"id": chip["id"], "kind": chip["kind"], "name": chip["name"], "tip": chip["tip"]}
                                              for chip in seat["chips"]])
            # the tool tip of the plate ends with what the chips say that are more than their word
            told = [chip["name"] + "：" + chip["tip"] for chip in seat["chips"] if chip["tip"] and chip["tip"] != chip["name"]]
            self.assertEqual(shown["tip"][-len(told):] if told else [], told)
            self.assertEqual((shown["turned"], [slot["cut"] for slot in shown["slots"]]), (False, [False] * 4))
        self.assertEqual([skill["text"] for skill in first["reading"]["skills"]],
                         [skill["name"] + (" " + skill["tag"] if skill["tag"] else "") for skill in mine["hero"]["skills"]])
        self.assertTrue({"已用"} <= {skill["tag"] for skill in mine["hero"]["skills"]}, "my skills carry the tags")
        # its button is the yes of the prompt, which the page put down itself: a click on it is the yes, answered at once
        # (2026-12-20: a prompt that takes one answer is answered by the click; until then the click took the yes up and
        # the key sent it) -- each request once; and without a click 取消 declines the question
        yes = presenter.yes_of(wild["request"])
        self.assertIsNotNone(yes, "my own skill asks me a question")
        self.assertEqual((first["state"]["choice"]["chosen"], first["sent"]), ([yes["id"]], []))     # down, not sent
        self.assertEqual((clicked["state"]["choice"]["chosen"], clicked["sent"]),
                         ([yes["id"]], self.answer_to(wild["request"]["id"], {"type": "choice", "ids": [yes["id"]]})))
        self.assertEqual(up["sent"], [])
        declined = self.play(models=[wild], do=["cancel"])[1]
        self.assertEqual(declined["sent"], self.answer_to(wild["request"]["id"], {"type": "choice", "ids": ["pass"]}))
        # what the model says of a seat: a card turned over hatches its plate, a card marked 切裂 is struck out in its slot
        chipped = _every_chip(wild, self.theme)
        reading = self.play(models=[chipped])[0]["reading"]
        model = {seat["id"]: seat for seat in chipped["seats"]}
        turned = [seat for seat in reading["seats"] + [reading["me"]] if seat["turned"]]
        self.assertTrue(turned and all(model[seat["id"]]["turned"] for seat in turned))
        self.assertEqual(reading["me"]["turned"], False)
        struck = [(seat["id"], index) for seat in reading["seats"] + [reading["me"]] for index, slot in enumerate(seat["slots"]) if slot["cut"]]
        self.assertEqual(struck, [(seat["id"], index) for seat in chipped["seats"] if seat["cut"] is not None
                                  for index, slot in enumerate(seat["slots"]) if slot["card"] and slot["card"]["id"] == seat["cut"]["id"]])
        self.assertTrue(struck, "a card of a slot is marked")
        said = next(seat for seat in reading["seats"] + [reading["me"]] if seat["id"] == struck[0][0])
        told = [chip["name"] + "：" + chip["tip"] for chip in model[said["id"]]["chips"] if chip["tip"] and chip["tip"] != chip["name"]]
        self.assertEqual(("cut" in [chip["kind"] for chip in said["chips"]], said["tip"][-len(told):]), (True, told))
        self.assertTrue(any(line.startswith("切裂：") for line in told), "the chip of the card marked says what it is")

    def test_a_card_of_a_pile_of_mine_stands_in_the_hand_on_loan_and_is_chosen_there_and_the_key_says_what_is_done_with_it(self):
        """The cards of 花舞 and of 雪隐 that answer are cards of a pile of mine: since 2026-12-12 (the user's sixth list, item 2) they
        stand in the row of the hand on loan, each with ``from``, the pile's word, and are clicked like a card of the hand; there is
        no tray (until that day the pile was a zone of the tray).  The cards of the hand that cannot answer are dimmed.  The word
        of the key that confirms: 使用 for a prompt whose answers are all to use."""

        def on_loan(model):
            return bool(presenter.loans_of(model))

        flower = _stop_of(_wild_games(hero="bellossom"), PROMPT, "huawu:draw", where=on_loan)
        loans = presenter.loans_of(flower)
        pile = next(pile for pile in next(seat for seat in flower["seats"] if seat["me"])["piles"] if pile["id"] == "flower")
        self.assertEqual(((flower["request"]["prompt"], pile["name"], pile["hidden"]), [(card["name"], card["from"]) for card in loans]),
                         (("huawu:draw", "花", 0), [(card["name"], "花") for card in pile["cards"]]))
        self.assertGreaterEqual(len(loans), 2)
        first, chosen, cleared = self.play(models=[flower], do=["card:" + loans[1]["id"], "cancel"])
        hand = [card for card in flower["hand"]]
        self.assertEqual((first["reading"]["tray"], first["reading"]["bar"]["word"], presenter.confirm_word(flower["request"]),
                          [(item["from"], item["clickable"], item["dim"], item["chosen"], item["offered"]) for item in first["reading"]["hand"]]),
                         (None, "弃置", "弃置", [(None, False, True, False, False)] * len(hand) + [("花", True, False, False, True)] * len(loans)))
        option = next(option for option in flower["request"]["options"] if option["id"] == loans[1]["option"])
        self.assertEqual((chosen["state"]["choice"]["chosen"], chosen["reading"]["hand"][len(hand) + 1]["chosen"], chosen["reading"]["bar"]["useOn"],
                          chosen["reading"]["bar"]["useTip"], chosen["sent"]),
                         ([option["id"]], True, True, option["words"], []))
        # the spend is one 段 since 2026-12-22: 取消 is the whole 段 not used, sent at once, what was down staying down
        self.assertEqual((cleared["state"]["choice"]["chosen"], cleared["sent"]),
                         ([option["id"]], self.answer_to(flower["request"]["id"], {"type": "choice", "ids": ["pass"]})))
        # the pile answers a 杀 with a card that is not in the hand: on loan too, named by the pile, and the key says 使用
        snow = _stop_of(_wild_games(hero="froslass"), PROMPT, "flash",
                        where=lambda model: on_loan(model) and not any(card.get("option") for card in model["hand"]))
        pile = next(pile for pile in next(seat for seat in snow["seats"] if seat["me"])["piles"] if pile["id"] == "snow")
        first = self.play(models=[snow])[0]["reading"]
        self.assertEqual((first["tray"], [(item["name"], item["from"]) for item in first["hand"]], first["bar"]["word"], presenter.confirm_word(snow["request"])),
                         (None, [(card["name"], pile["name"]) for card in pile["cards"]], "使用", "使用"))
        # 杂耍: every answer is a card to use -- the key says 使用, as where a card is played in answer
        use = _stop_of(_wild_games(hero="hawlucha"), PROMPT, "zashua:card")
        self.assertEqual({option["category"] for option in use["request"]["options"]}, {"use"})
        card = next(card for card in use["hand"] if card.get("option"))
        first, chosen, played = self.play(models=[use], do=["card:" + card["id"], "use"])
        self.assertEqual((first["reading"]["bar"]["word"], chosen["reading"]["bar"]["word"], played["reading"]["bar"]["word"]),
                         ("使用", "使用", "使用"))
        self.assertEqual(played["sent"], self.answer_to(use["request"]["id"], {"type": "choice", "ids": [card["option"]]}))

    def test_a_prompt_whose_cards_are_all_my_own_is_answered_in_the_hand_and_opens_no_tray(self):
        """The user's sixth list (2026-12-12), item 2: a prompt whose every card is the person's own has no tray: it is answered in the
        hand, whose cards that answer are lit and whose cards that do not are dimmed (until that day the tray showed the hand a second
        time); a card of mine that is not in the hand -- what I have equipped -- stands in the row of the hand after the cards of the
        hand, with ``from`` saying where it lies, and is clicked there: its answer goes down, and the key that confirms sends it."""
        prompt, discard = self.samples["prompt"], self.samples["discard"]
        for model, cards in ((prompt, [("火攻", None, False, True, False), ("闪", None, True, False, True), ("闪", None, True, False, True)]),   # the 军争 deck
                             (discard, [(card["name"], None, True, False, True) for card in discard["hand"]])):
            first = self.play(models=[model])[0]["reading"]
            self.assertEqual((first["tray"], first["bar"]["buttons"], [(item["name"], item["from"], item["clickable"], item["dim"], item["offered"]) for item in first["hand"]]),
                             (None, [], cards))
        # 曹操 is asked for 闪 with two 桃 in his hand: those are dimmed and a click on them comes to nothing (the 军争 deck)
        off = _stop(dict(mode="five_player_identity", difficulty="medium", seed=DUEL_SEED, hero="caocao", identity="lord"), PROMPT, "flash",
                        where=lambda model: any(option["id"] == "hujia" for option in model["request"]["options"]))
        lit = next(card["id"] for card in off["hand"] if card.get("option"))
        dim = next(card["id"] for card in off["hand"] if not card.get("option"))
        first, clicked, nowhere, chosen, cleared = self.play(models=[off], do=["card:" + dim, "card:nowhere", "card:" + lit, "cancel"])
        self.assertEqual((first["reading"]["tray"], [(item["clickable"], item["dim"]) for item in first["reading"]["hand"]]),
                         (None, [(True, False), (False, True), (False, True)]))   # the 军争 deck: the 闪 stands first
        self.assertEqual([(step["state"]["choice"]["chosen"], step["sent"]) for step in (clicked, nowhere)], [([], [])] * 2)
        option = next(option for option in off["request"]["options"] if option["card"])
        self.assertEqual((chosen["state"]["choice"]["chosen"], chosen["reading"]["bar"]["useTip"]), ([option["id"]], option["words"]))
        self.assertEqual((cleared["state"]["choice"]["chosen"], cleared["sent"]), ([], []))
        # what 大乔 has equipped is offered by 妖吻: the 朱雀羽扇 and the 骅骝 stand in the row of the hand on loan, after the cards of her hand
        give = _stop(dict(mode="five_player_identity", difficulty="medium", hero="daqiao", identity="lord", seed=20261494, hero_pool="all"),
                     PROMPT, "ask:yaowen:give",
                     where=lambda model: presenter.loans_of(model) and any(item.get("option") for item in model["hand"]))
        loans = presenter.loans_of(give)
        self.assertEqual([(card["name"], card["from"]) for card in loans],
                         [("诸葛连弩", "装备"), ("八卦阵", "装备"), ("绝影", "装备")])   # the pool of 110 (2026-12-24)
        first, chosen, up, held, instead, played = self.play(models=[give], do=["card:" + loans[0]["id"], "card:" + loans[0]["id"], "card:" + give["hand"][0]["id"],
                                                                           "card:" + loans[0]["id"], "use"])
        self.assertEqual((first["reading"]["tray"], [(item["name"], item["from"], item["clickable"]) for item in first["reading"]["hand"]], first["reading"]["bar"]["word"]),
                         (None, [("火攻", None, True), ("桃", None, True), ("闪", None, True),
                                 ("诸葛连弩", "装备", True), ("八卦阵", "装备", True), ("绝影", "装备", True)], "确定"))   # the pool of 110 (2026-12-24)
        self.assertEqual((chosen["state"]["choice"]["chosen"], [item["chosen"] for item in chosen["reading"]["hand"]], chosen["reading"]["bar"]["useTip"]),
                         ([loans[0]["option"]], [False, False, False, True, False, False], "诸葛连弩 ♦A"))   # the pool of 110 (2026-12-24)

        self.assertEqual((up["state"]["choice"]["chosen"], up["reading"]["bar"]["useOn"]), ([], False))
        self.assertEqual((held["state"]["choice"]["chosen"], [item["chosen"] for item in held["reading"]["hand"]]),
                         ([give["hand"][0]["option"]], [True, False, False, False, False, False]))   # the pool of 110 (2026-12-24)
        # the prompt asks for ONE card (2026-12-20: until then every card offered could be put down): the loan takes the card's place
        self.assertEqual((instead["state"]["choice"]["chosen"], instead["reading"]["bar"]["useTip"]), ([loans[0]["option"]], "诸葛连弩 ♦A"))

        self.assertEqual(played["sent"], self.answer_to(give["request"]["id"], {"type": "choice", "ids": [loans[0]["option"]]}))
        # where the prompt takes several (the same request made up to take three): a card of the hand goes down with one on loan,
        # and the key that confirms sends both
        several = dict(give, request=dict(give["request"], max=3))
        first, held, both, played = self.play(models=[several], do=["card:" + give["hand"][0]["id"], "card:" + loans[0]["id"], "use"])
        self.assertEqual((first["reading"]["bar"]["word"], held["state"]["choice"]["chosen"]), ("确定", [give["hand"][0]["option"]]))
        self.assertEqual((both["state"]["choice"]["chosen"], both["reading"]["bar"]["useTip"]), ([give["hand"][0]["option"], loans[0]["option"]], "火攻 ♥3；诸葛连弩 ♦A"))   # the pool of 110 (2026-12-24)

        self.assertEqual(played["sent"], self.answer_to(give["request"]["id"], {"type": "choice", "ids": [give["hand"][0]["option"], loans[0]["option"]]}))

    def test_in_a_prompt_whose_answers_are_seats_the_person_s_own_plate_is_clicked_like_any_other(self):
        """The user's sixth list (2026-12-12), item 5: in a prompt whose answers are seats every plate can be clicked, the person's own
        included, and no seat is a button on the line (until that day the person's own seat alone was one).  2026-12-22 the 祈愿 whose
        seat it asks is one 段 with the card that pays: the card is clicked first and the plates open with it; the click puts the
        answer down and 确定 sends the two."""
        wish = _stop(dict(mode="duel", difficulty="medium", hero="chansey", seed=20261201, hero_pool="all"), PROMPT, "qiyuan:cost",   # the pool of 110 (2026-12-24)
                     where=lambda model: len([o for o in model["request"]["options"] if o.get("seat")]) >= 2
                     and any(o.get("seat") == "P1" for o in model["request"]["options"]))
        card = next(card for card in wish["hand"] if card.get("option"))
        steps = self.play(models=[wish], do=["card:" + card["id"], "seat:P1"])
        first, mine = steps[0], steps[2]
        self.assertEqual(((first["reading"]["me"]["you"], first["reading"]["me"]["targetable"], first["reading"]["me"]["targeted"]),
                          [(seat["id"], seat["targetable"]) for seat in first["reading"]["seats"]], first["reading"]["bar"]["buttons"]),
                         ((True, False, False), [("AI1", False)], []))
        option = next(option for option in wish["request"]["options"] if option["id"] == "target:P1")
        # the click puts the answer down; 确定 sends the two, and each request once
        self.assertEqual((mine["state"]["choice"]["chosen"], mine["reading"]["me"]["targeted"], mine["reading"]["bar"]["useTip"], mine["reading"]["bar"]["useOn"]),
                         ([card["option"], "target:P1"], True,
                          next(o["words"] for o in wish["request"]["options"] if o["id"] == card["option"]) + "；" + option["words"], True))
        self.assertEqual(mine["sent"], [])
        steps = self.play(models=[wish], do=["card:" + card["id"], "seat:P1", "use"])
        first, sent = steps[0], steps[3]
        self.assertEqual(sent["sent"], self.answer_to(wish["request"]["id"],
                                                      {"type": "choice", "ids": [card["option"], "target:P1"]}))
        steps = self.play(models=[wish], do=["card:" + card["id"], "seat:AI1", "seat:P1", "use"])
        other, again = steps[2], steps[4]
        self.assertEqual((other["state"]["choice"]["chosen"], other["reading"]["me"]["targeted"], other["reading"]["seats"][0]["targeted"]),
                         ([card["option"], "target:AI1"], False, True))
        self.assertEqual(other["sent"], [])
        self.assertEqual(again["sent"], self.answer_to(wish["request"]["id"],
                                                       {"type": "choice", "ids": [card["option"], "target:P1"]}))
        # a seat that is no answer: nothing
        self.assertEqual(self.play(models=[wish], do=["card:" + card["id"], "seat:nope"])[2]["sent"], [])

    def test_the_cost_of_a_skill_is_its_question_and_a_button_and_a_seat_answer_as_they_are_clicked(self):
        """剑刃 (2026-12-20, the user's words: 不需要发动技能和弃置牌的两次确定… 技能选项点击即生效… 第三个背水选项按钮名字叫
        背水; 2026-12-22 the user's decision ②: the cost, the branch and the target are ONE 段).  The card to throw away is
        the first place: the key says 弃置 only for a card that was chosen and 取消 is the whole 段 not used.  The branch is
        chosen in its place, the third of the buttons 背水 with its sentence in the tool tip; the target's place opens on two
        of the branches and the seat is clicked on its plate; 确定 sends the whole."""
        cost = _stop(JIANREN, PROMPT, "jianren:cost")
        number = cost["request"]["id"]
        peach = next(card for card in cost["hand"] if card.get("option"))   # the 军争 deck: the cost asks 决斗 ♣A (no 桃 in the hand)
        words = next(option["words"] for option in cost["request"]["options"] if option["id"] == peach["option"])
        first, down, up, down_again = self.play(models=[cost], do=["card:" + peach["id"], "card:" + peach["id"], "card:" + peach["id"]])
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"],
                          first["reading"]["bar"]["cancelTip"], first["reading"]["bar"]["buttons"], first["sent"]),
                         ("弃置", False, True, "取消", [], []))
        self.assertEqual((down["sent"], down["state"]["choice"]["chosen"], down["reading"]["bar"]["useOn"], down["reading"]["bar"]["useTip"]),
                         ([], [peach["option"]], False, ""))
        self.assertEqual((up["state"]["choice"]["chosen"], up["reading"]["bar"]["useOn"]), ([], False))
        self.assertEqual((down_again["state"]["choice"]["chosen"], down_again["sent"]), ([peach["option"]], []))
        # the branch: chosen in its place; the target's place opens on two of the branches; 确定 sends the three
        buttons = [{"id": "boost", "text": "此杀对其中一名目标伤害+1", "card": False, "look": "", "checked": False, "tip": ""},
                   {"id": "uncounted", "text": "此杀不计次数（次数用尽亦可）", "card": False, "look": "", "checked": False, "tip": ""},
                   {"id": "both", "text": "背水", "card": False, "look": "", "checked": False,
                    "tip": next(option["tip"] for option in cost["request"]["options"] if option["id"] == "both")}]
        steps = self.play(models=[cost], do=["card:" + peach["id"], "button:both", "seat:AI2", "use"])   # the pool of 110: AI2 pairs (2026-12-24)
        first, branch, aimed, played = steps[0], steps[2], steps[3], steps[4]
        self.assertEqual((first["reading"]["bar"]["buttons"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"], first["sent"]),
                         ([], False, True, []))              # the branch's place is asked after the card: no buttons yet
        self.assertEqual((branch["state"]["choice"]["chosen"], branch["reading"]["bar"]["useOn"]), ([peach["option"], "both"], False))
        self.assertEqual((aimed["state"]["choice"]["chosen"], aimed["reading"]["bar"]["useOn"], aimed["sent"]),
                         ([peach["option"], "both", "target:AI2"], True, []))
        self.assertEqual(played["sent"], self.answer_to(number, {"type": "choice", "ids": [peach["option"], "both", "target:AI2"]}))   # the pool of 110 (2026-12-24)
        # 取消 with a card down is the whole 段 not used, sent at once; a click after the answer sends nothing
        steps = self.play(models=[cost], do=["card:" + peach["id"], "cancel", "cancel"])
        chosen, declined, again = steps[1], steps[2], steps[3]
        self.assertEqual((chosen["sent"], chosen["state"]["choice"]["chosen"]), ([], [peach["option"]]))
        self.assertEqual(declined["sent"], self.answer_to(number, {"type": "choice", "ids": ["pass"]}))
        self.assertEqual(again["sent"], [])
        # a branch chosen after the target's place was filled leaves the seat with nowhere (the click on the plate comes
        # to nothing on that way), and 确定 sends the two
        steps = self.play(models=[cost], do=["card:" + peach["id"], "button:boost", "seat:AI2", "button:uncounted", "use"])
        boost, aimed, uncounted, played = steps[1], steps[3], steps[4], steps[5]
        self.assertEqual((aimed["state"]["choice"]["chosen"], uncounted["state"]["choice"]["chosen"], played["sent"]),
                         ([peach["option"], "boost", "target:AI2"], [peach["option"], "uncounted"],
                          self.answer_to(number, {"type": "choice", "ids": [peach["option"], "uncounted"]})))   # the pool of 110 (2026-12-24)

    def test_the_costs_of_the_second_batch_are_sent_by_the_key_or_declined_and_a_cost_of_two_takes_two(self):
        """The second batch of that day (the user's word: 检查并优化当前案例里提到的，所有游戏里类似的操作机制): 祈愿 and 双刃
        ask their cost as the skill's whole question -- the key sends a card that is down and 取消 says 不发动 / 不拼点;
        突袭 takes exactly two of the cards shown (the key sends nothing for one) and 冰魄 two of the hand -- 冰魄 is
        crafted on 祈愿's model -- and the pass alone is sent by 取消 with nothing down."""
        def three(model):
            return presenter.waits_for_person(model) and len([card for card in model["hand"] if card.get("option")]) >= 3

        # 祈愿 and 妖吻 are one 段 since 2026-12-22: the cost is the first place, whom the second, both sent by 确定
        qiyuan = _stop(dict(mode="duel", difficulty="medium", seed=BASE_SEED + 4, hero="chansey", hero_pool="all"), PROMPT, "qiyuan:cost", three)
        number = qiyuan["request"]["id"]
        card = next(card for card in qiyuan["hand"] if card["id"] == "card:hearts_3_standard_1")   # the 军争 deck (the rebase's #67/#69 moved the deal, 2026-12-24)

        words = next(option["words"] for option in qiyuan["request"]["options"] if option["id"] == card["option"])
        seat = next(option for option in qiyuan["request"]["options"] if option.get("seat"))
        steps = self.play(models=[qiyuan], do=["card:" + card["id"], "seat:" + seat["seat"], "use"])
        first, down, played = steps[0], steps[1], steps[3]
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"],
                          first["reading"]["bar"]["cancelTip"], first["sent"]), ("弃置", False, True, "取消", []))
        self.assertEqual((down["sent"], down["reading"]["bar"]["useOn"], down["reading"]["bar"]["useTip"]), ([], False, ""))
        self.assertEqual(played["sent"], self.answer_to(number, {"type": "choice", "ids": [card["option"], seat["id"]]}))
        shuangren = _stop(dict(mode="duel", difficulty="medium", seed=BASE_SEED + 22, hero="emboar", hero_pool="all"), PROMPT, "shuangren:pindian", three)
        first, declined = self.play(models=[shuangren], do=["cancel"])
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["cancelTip"], declined["sent"]),
                         ("确定", "不拼点", self.answer_to(shuangren["request"]["id"], {"type": "choice", "ids": ["pass"]})))
        # 突袭: exactly two of the cards shown, in the tray -- and the secret pick of one of them is the second place
        mixuan = _stop(dict(mode="duel", difficulty="medium", seed=BASE_SEED + 2, hero="bisharp", hero_pool="all"), PROMPT, "mixuan:cards")
        number = mixuan["request"]["id"]
        names = [option["id"] for option in mixuan["request"]["options"] if option["category"] == "name"]
        self.assertEqual((len(names), mixuan["request"]["min"], mixuan["request"]["max"]), (4, 0, 4))     # 艾路雷朵's four cards (6 before the rebase's #67/#69, 2026-12-24)

        steps = self.play(models=[mixuan], do=["tray:shown:0", "use", "tray:shown:1"])
        first, one, dark, two = steps[0], steps[1], steps[2], steps[3]
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelTip"], first["sent"]),
                         ("确定", False, "取消", []))
        self.assertEqual((one["state"]["choice"]["chosen"], dark["sent"]), ([names[0]], []))          # one of two: nothing is sent
        self.assertEqual((two["state"]["choice"]["chosen"], two["reading"]["bar"]["useOn"]), (names[:2], False))   # whom I pick is still to come
        # the third click is the first card of the zone as it stands for the pick -- the first of the two named, whichever
        # the request lists first among the picks (until 2026-12-24 the two orders were the same by the cards the game dealt)
        self.assertEqual(self.play(models=[mixuan], do=["tray:shown:0", "tray:shown:1", "tray:shown:0", "use"])[4]["sent"],
                         self.answer_to(number, {"type": "choice", "ids": names[:2] + ["pick:card:diamonds_6_contention_1"]}))   # the pool of 110 (2026-12-24)

        steps = self.play(models=[mixuan], do=["tray:shown:0", "cancel", "cancel"])
        one, declined, again = steps[1], steps[2], steps[3]
        self.assertEqual((one["sent"], one["state"]["choice"]["chosen"]), ([], [names[0]]))        # the 段's 取消 leaves what is down down
        self.assertEqual((declined["sent"], again["sent"]),
                         (self.answer_to(number, {"type": "choice", "ids": ["pass"]}), []))
        # 冰魄: two cards of the hand, or 不发动
        bingpo = dict(qiyuan, request=dict(qiyuan["request"], prompt="bingpo:pay", min=2, max=2, title="冰魄", message="你可以弃置两张手牌，防止此伤害。",
                                           options=[dict(option, label="不发动", words=presenter.in_signs("不发动"))
                                                    if option["category"] == "pass" else option
                                                    for option in qiyuan["request"]["options"]
                                                    if option["category"] in ("pass", "discard")],
                                           context={key: value for key, value in qiyuan["request"]["context"].items()
                                                    if key != "segment"}))          # not a 段: a prompt of its own shape
        cards = [card for card in bingpo["hand"] if card.get("option")][:3]
        first, one, dark, two = self.play(models=[bingpo], do=["card:" + cards[0]["id"], "use", "card:" + cards[1]["id"]])
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelTip"], first["sent"]),
                         ("弃置", False, "不发动", []))
        self.assertEqual((one["state"]["choice"]["chosen"], dark["sent"]), ([cards[0]["option"]], []))
        self.assertEqual((two["state"]["choice"]["chosen"], two["reading"]["bar"]["useOn"]), ([cards[0]["option"], cards[1]["option"]], True))
        _, _, _, third = self.play(models=[bingpo], do=["card:" + cards[0]["id"], "card:" + cards[1]["id"], "card:" + cards[2]["id"]])
        self.assertEqual(third["state"]["choice"]["chosen"], [cards[1]["option"], cards[2]["option"]])      # a third takes the first's place
        first, declined, again = self.play(models=[bingpo], do=["cancel", "cancel"])
        self.assertEqual((declined["sent"], again["sent"]), (self.answer_to(bingpo["request"]["id"], {"type": "choice", "ids": ["pass"]}), []))

    def test_the_question_of_the_third_batch_is_answered_by_its_click_and_declined_by_取消(self):
        """战姿 (the third batch of that day): the stance is the skill's whole question -- each button sends its answer,
        the way out is never drawn (取消 sends it), and the key that confirms stays dark.  The frozen computer's game
        at BASE_SEED asks it of the person."""
        stance = _stop(dict(mode="duel", difficulty="medium", seed=BASE_SEED, hero="aegislash", hero_pool="all"), PROMPT, "zhanzi:stance")
        number = stance["request"]["id"]
        first, taken = self.play(models=[stance], do=["button:jianzi"])
        self.assertEqual((first["reading"]["bar"]["word"], first["reading"]["bar"]["useOn"], first["reading"]["bar"]["cancelOn"],
                          first["reading"]["bar"]["cancelTip"], first["reading"]["bar"]["buttons"], first["sent"]),
                         ("确定", False, True, "不发动",
                          [{"id": "jianzi", "text": "获得【剑姿】", "card": False, "look": "", "checked": False, "tip": ""},
                           {"id": "dunzi", "text": "获得【盾姿】", "card": False, "look": "", "checked": False, "tip": ""}], []))
        self.assertEqual(taken["sent"], self.answer_to(number, {"type": "choice", "ids": ["jianzi"]}))
        self.assertEqual(self.play(models=[stance], do=["button:dunzi"])[1]["sent"],
                         self.answer_to(number, {"type": "choice", "ids": ["dunzi"]}))
        _, declined, again = self.play(models=[stance], do=["cancel", "cancel"])
        self.assertEqual((declined["sent"], again["sent"]),
                         (self.answer_to(number, {"type": "choice", "ids": ["pass"]}), []))

    def test_a_段_is_chosen_place_by_place_使用_sends_the_whole_and_取消_leaves_it_whole_at_once(self):
        """A 段 (2026-12-21, the user's rule: 「遵从技能/出牌的顺序逻辑」, 「在每个分水岭之前需要点确定确认」 -- so before 确定
        nothing is done, and 取消 is the whole not used).  The button of a skill that opens by one opened it -- 英勇: 将一张【杀】当
        【决斗】使用 -- and it is ONE question: the place of the card lights first,
        then the place of the seat; a click sends nothing at any step, and the key that confirms sends the whole in one answer.
        With nothing chosen the three 杀 are lit and the rest dim, no seat can be clicked, the key says 使用 and is dark, and
        取消 is lit from the first.  A seat clicked again comes up, another seat takes its place; 取消 after a pick is the whole
        段 left, sent at once -- not what was chosen put back first and the 段 left by a second 取消."""
        yingyong = _segment(SEGMENT_GAMES["yingyong"], "yingyong")
        number = yingyong["request"]["id"]
        kill = next(card for card in yingyong["hand"] if card["name"] == "火杀")   # 2026-12-28: the stop of the 火杀, the 雷杀 and the plain 杀
        words = next(option["words"] for option in yingyong["request"]["options"] if option["id"] == kill["option"])

        def bar(step):
            return step["reading"]["bar"]

        def hand(step):
            return [(item["clickable"], item["dim"], item["chosen"]) for item in step["reading"]["hand"]]

        def seats(step, flag):
            return {entry["id"]: entry[flag] for entry in step["reading"]["seats"]}

        nothing = dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None, as_kind=None)
        nobody = {seat["id"]: False for seat in yingyong["seats"] if not seat["me"]}       # the other seats, as the reading lists them
        first, early, down, too_soon, aimed, let_go, other, sent, again = self.play(
            models=[yingyong], do=["seat:AI4", "card:" + kill["id"], "use", "seat:AI4", "seat:AI4", "seat:AI3", "use", "use"])
        self.assertEqual((first["sent"], first["state"]["choice"], first["reading"]["tray"], bar(first)["buttons"]), ([], nothing, None, []))
        self.assertEqual(hand(first), [(True, False, False), (False, True, False), (True, False, False), (False, True, False),
                                       (True, False, False), (False, True, False)])   # six cards, the three 杀 lit (the 12-28 雷击 rule kept the plain 杀 in the deal; tmp/fix148's probe)

        self.assertEqual((seats(first, "targetable"), seats(first, "targeted")), (nobody, nobody))
        self.assertEqual((bar(first)["use"], bar(first)["cancel"], bar(first)["word"], bar(first)["useOn"], bar(first)["useTip"],
                          bar(first)["cancelOn"], bar(first)["cancelTip"]), (False, True, "使用", False, "", True, "取消"))
        # the key that confirms stands where it answers (2027-01-01, #94): on the segment's first place nothing is
        # legal yet, so the 使用 key is hidden until the 确定 is legal
        self.assertEqual((bar(first)["context"], bar(first)["hint"], bar(first)["detail"]),
                         ("英勇" + GAP + "将一张【杀】当【决斗】使用。", "英勇", "将一张【杀】当【决斗】使用。"))
        self.assertEqual((early["sent"], early["state"]["choice"], seats(early, "targetable")), ([], nothing, seats(first, "targetable")))
        self.assertEqual((down["sent"], down["state"]["choice"]["chosen"], hand(down), bar(down)["useOn"]),
                         ([], [kill["option"]], [(True, False, False), (False, True, False), (True, False, True), (False, True, False),
                          (True, False, False), (False, True, False)], False))   # the 火杀 is the third card (the 12-28 雷击 rule moved the deal)

        self.assertEqual((bar(down)["hint"], bar(down)["detail"]), ("已选【火杀】", "选择此【决斗】的目标。"))   # the hand's 杀 is a 火杀 now (2026-12-24)
        # (大狼犬 is down at this stop since 2026-12-24, the pack L00: its plate is in the reading, and is not to be clicked)
        self.assertEqual((set(seats(down, "targetable").values()), set(seats(down, "targeted").values())), ({True}, {False}))   # four targets: every seat can be named (2026-12-24)
        self.assertEqual((too_soon["sent"], bar(too_soon)["useOn"]), ([], False))
        self.assertEqual((aimed["sent"], aimed["state"]["choice"]["chosen"], [seat for seat, flag in seats(aimed, "targeted").items() if flag],
                          bar(aimed)["hint"], bar(aimed)["detail"], bar(aimed)["useOn"], bar(aimed)["useTip"]),
                         ([], [kill["option"], "target:AI4"], ["AI4"], "已选【火杀】→ 狩猎凤蝶", "点「使用」，或换一名角色", True, words + "；狩猎凤蝶"))   # the pool of 110 (2026-12-24; the hand's 杀 is a 火杀)
        self.assertEqual((let_go["state"]["choice"]["chosen"], bar(let_go)["useOn"]), ([kill["option"]], False))
        self.assertEqual((other["state"]["choice"]["chosen"], bar(other)["hint"], bar(other)["useTip"]),
                         ([kill["option"], "target:AI3"], "已选【火杀】→ 月精灵", words + "；月精灵"))   # the pool of 110 (2026-12-24)

        # the 使用 key stands where it answers since #94 (2027-01-01): on the places before anything is legal
        # (early, down) it is hidden, and 确定 is the key that sends the place
        self.assertEqual([(bar(step)["use"], bar(step)["cancel"]) for step in (early, down, aimed, other)],
                         [(False, True), (False, True), (True, True), (True, True)])
        self.assertEqual((sent["sent"], again["sent"]),
                         (self.answer_to(number, {"type": "choice", "ids": [kill["option"], "target:AI3"]}), []))
        _, chosen, aimed, left, again = self.play(models=[yingyong], do=["card:" + kill["id"], "seat:AI4", "cancel", "cancel"])
        self.assertEqual([step["sent"] for step in (chosen, aimed)], [[], []])
        self.assertEqual(left["sent"], self.answer_to(number, {"type": "choice", "ids": ["pass"]}))
        self.assertEqual(again["sent"], [])
        self.assertEqual(self.play(models=[yingyong], do=["cancel", "cancel"])[1]["sent"], self.answer_to(number, {"type": "choice", "ids": ["pass"]}))
        # 杂耍: the place of the seats takes one to two.  The first seat does not answer -- the key says 使用 or one more seat --,
        # the second fills the place, and a seat clicked again comes up
        zashua = _segment(SEGMENT_GAMES["zashua"], "zashua")
        number = zashua["request"]["id"]
        kill = next(card for card in zashua["hand"] if card["name"] == "杀")
        first, down, one, two, one_again, two_again, sent = self.play(
            models=[zashua], do=["card:" + kill["id"], "seat:AI3", "seat:AI1", "seat:AI3", "seat:AI1", "use"])
        self.assertEqual((bar(first)["hint"], bar(first)["detail"], bar(first)["word"]), ("杂耍", "将一张牌当【杀】使用。", "使用"))
        self.assertEqual((bar(down)["context"], bar(down)["useOn"]),
                         ("【杂耍】已选【杀】：选择此【杀】的目标，可再点至多两名角色。（可以多选：选好以后点「使用」）", False))
        self.assertEqual([(bar(step)["hint"], bar(step)["detail"]) for step in (one, two, one_again, two_again)], [
            ("已选【杀】→ 猫头夜鹰", "点「使用」，或再点一名角色"), ("已选【杀】→ 猫头夜鹰、椰蛋树", "点「使用」"),
            ("已选【杀】→ 椰蛋树", "点「使用」，或再点一名角色"), ("已选【杀】", "选择此【杀】的目标，可再点至多两名角色。（可以多选：选好以后点「使用」）")])
        self.assertEqual([(bar(step)["useOn"], step["sent"]) for step in (one, two, one_again, two_again)],
                         [(True, []), (True, []), (True, []), (False, [])])
        self.assertEqual(sent["sent"], [])                                                # nothing down: the key sends nothing
        down, one, two, played = self.play(models=[zashua], do=["card:" + kill["id"], "seat:AI3", "seat:AI1", "use"])[1:]
        self.assertEqual((two["state"]["choice"]["chosen"], played["sent"]),
                         ([kill["option"], "target:AI3", "target:AI1"],
                          self.answer_to(number, {"type": "choice", "ids": [kill["option"], "target:AI3", "target:AI1"]})))

    def test_the_host_is_told_when_a_game_comes_onto_the_page_and_again_when_it_leaves(self):
        """``playing`` (the user's sixth list, 2026-12-12, item 4): the lobby of the host hides the head of its page while a game is on
        show, as it does for a battle, and is told by the page -- true when the table comes onto the page, false when the set-up is
        back --, each time that it changes and only then.  A page mounted with nothing to tell tells nothing."""
        opening, result = self.samples["opening"], self.samples["result"]
        form = json.dumps({"v": VERSION, "kind": "form", **self.form})
        first, ended, asked, left = self.play(models=[opening], do=["take:" + self.table(result), "back", "take:" + form])
        self.assertEqual(([step["told"] for step in (first, ended, asked, left)], [step["screen"] for step in (first, ended, asked, left)]),
                         ([[True], [True], [True], [True, False]], ["game", "game", "game", "setup"]))
        # from the set-up a game is opened without a word: the table is what brings it onto the page; and begun again from the end of
        # a game, the next game is told like the first
        steps = self.play(form=self.form, seed=20261207, store={"pokeshark.settings.pool": "standard"},
                          do=["start", "take:" + self.table(opening), "take:" + self.table(result), "again", "take:" + self.table(opening)])
        self.assertEqual([step["told"] for step in steps], [[], [], [True], [True], [True], [True, True]])
        self.assertEqual([step["screen"] for step in steps[4:]], ["setup", "game"])
        self.assertEqual(self.play(models=[opening], playing=False)[0]["told"], None)

    def test_the_end_is_laid_over_the_table_and_再来一局_starts_the_same_setup_with_another_seed(self):
        result = self.samples["result"]
        steps = self.play(form=self.form, seed=20261207, store={"pokeshark.settings.pool": "standard"},
                        do=["hero:caocao", "identity:loyalist", "start", "resign", "leave",
                                                            "take:" + self.table(result), "resign", "again", "back"])
        first, hero, identity, started, resign, leave, end, resign_end, again, back = steps
        self.assertEqual((resign["sent"], leave["sent"], leave["state"]["armed"]), ([], [], ""))     # no game is on: nothing to ask for
        self.assertEqual((first["reading"]["lobby"], first["reading"]["title"]), (False, "PokeShark"))
        self.assertEqual(end["reading"]["overlay"], {   # the 军争 deck (2026-12-23)
            "title": "你赢了", "text": "反贼赢了", "facts": "打了 64 回合" + GAP + "·" + GAP + "种子 20261213",
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}})
        self.assertEqual((end["reading"]["top"]["resign"], end["reading"]["top"]["auto"], end["reading"]["bar"]["context"]),
                         (False, False, "对局结束。"))
        self.assertEqual((resign_end["sent"], resign_end["state"]["armed"]), ([], ""))
        self.assertEqual(again["sent"], [{"v": VERSION, "kind": "open", "mode": "duel", "difficulty": "simple", "hero": "caocao",
                                          "identity": None, "seed": None, "pool": "standard", "marks": "auto"}])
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

    # the log (what the user's UI review of 2026-12-11 asked for: by turns, with the sign of each line, at two levels)

    SAID = {"use": "张辽使用【顺手牵羊】", "response": "夏侯惇打出或视为打出【闪】", "damage": "夏侯惇受到孙权造成的1点杀伤害，体力降至3。",
            "heal": "夏侯惇回复1点体力，当前4/4。", "equip": "张辽装备【诸葛连弩】", "skill": "孙权发动制衡，弃置1张牌并摸牌。",
            "judgement": "张辽进行乐不思蜀判定，翻开【桃】（hearts:3）。", "draw": "张飞获得【杀】。", "discard": "夏侯惇弃置1张牌。",
            "gain": "张飞获得【杀】。", "result": "对局结束：主公与忠臣胜利。", "target": "【杀】已锁定夏侯惇为实际目标。",
            "chain": "无懈响应链结束，当前目标的锦囊效果生效。", "other": "牌堆不足，弃牌堆洗回牌堆后重新检查。"}
    """A sentence of every kind a line of the log can be (``presenter.log_kind``), as the rules write it."""
    SIGNS = {"use": "\u2192", "response": "\u25c7", "damage": "\u25bc", "heal": "\u25b2", "equip": "\u25c6", "skill": "\u2605",
             "judgement": "\u25a1", "draw": "\u25b3", "discard": "\u25bd", "gain": "\u203b", "result": "\u25a0",
             "target": "\u00b7", "chain": "\u00b7", "other": "\u00b7"}
    """What the page puts before a line of each kind (the sign of the kinds that have one, else the mark of a line)."""

    def log_of_one_turn(self) -> list[dict]:
        """Lines of the log of one turn, made for the test: the line that opens the turn (it says whose it was), a line of
        every kind -- the one that is private is the drawing of a card, as the rules tell only me --, and the line that
        closes it."""
        lines = [{"seq": 1, "turn": 7, "text": "张飞的回合开始。", "private": False, "parts": None, "kind": "turn", "level": 1,
                  "owner": "张飞"}]
        for seq, (kind, words) in enumerate(self.SAID.items(), start=2):
            lines.append({"seq": seq, "turn": 7, "text": words, "private": kind == "draw", "parts": None, "kind": kind,
                          "level": 0 if kind in presenter.BATTLE_KINDS else 1, "owner": None})
        lines.append({"seq": 99, "turn": 7, "text": "张飞的回合结束。", "private": False, "parts": None, "kind": "turn", "level": 1,
                      "owner": None})
        return lines

    def test_the_log_is_shown_by_turns_under_a_head_with_the_sign_of_each_line_s_kind(self):
        """The log of a turn under its head -- the number of the turn and whose it was, read off the line that opened it, which
        is never a line of its own --, and before each line the sign of its kind (the presenter's: ``LOG_ICONS``); a line only
        I was told is one of the log like the others.  At the level of the battle only what matters most is shown, under the
        same head; back at the level of everything the whole turn is there again."""
        first, battle, everything = self.play(models=[dict(self.samples["opening"], log=self.log_of_one_turn())], do=["level:0", "level:1"])
        self.assertEqual(first["reading"]["log"], [
            "第 7 回合\u00a0 张飞",
            "\u2192 张辽使用【顺手牵羊】", "\u25c7 夏侯惇打出或视为打出【闪】", "\u25bc 夏侯惇受到孙权造成的1点杀伤害，体力降至3。",
            "\u25b2 夏侯惇回复1点体力，当前4/4。", "\u25c6 张辽装备【诸葛连弩】", "\u2605 孙权发动制衡，弃置1张牌并摸牌。",
            "\u25a1 张辽进行乐不思蜀判定，翻开【桃】（hearts:3）。", "\u25b3 张飞获得【杀】。", "\u25bd 夏侯惇弃置1张牌。",
            "\u203b 张飞获得【杀】。", "\u25a0 对局结束：主公与忠臣胜利。", "\u00b7 【杀】已锁定夏侯惇为实际目标。",
            "\u00b7 无懈响应链结束，当前目标的锦囊效果生效。", "\u00b7 牌堆不足，弃牌堆洗回牌堆后重新检查。"])
        self.assertEqual(battle["reading"]["log"], [
            "第 7 回合\u00a0 张飞",
            "\u2192 张辽使用【顺手牵羊】", "\u25c7 夏侯惇打出或视为打出【闪】", "\u25bc 夏侯惇受到孙权造成的1点杀伤害，体力降至3。",
            "\u25b2 夏侯惇回复1点体力，当前4/4。", "\u25c6 张辽装备【诸葛连弩】", "\u2605 孙权发动制衡，弃置1张牌并摸牌。",
            "\u25a0 对局结束：主公与忠臣胜利。"])
        self.assertEqual(everything["reading"]["log"], first["reading"]["log"])
        # the blocks as the page holds them: what kind each line is and whether only I was told it
        self.assertEqual(first["blocks"][:3] + first["blocks"][8:9], [
            {"kind": "head", "turn": 7, "text": "第 7 回合\u00a0 张飞"},
            {"kind": "line", "turn": 7, "text": "\u2192 张辽使用【顺手牵羊】", "parts": None, "of": "use", "private": False},
            {"kind": "line", "turn": 7, "text": "\u25c7 夏侯惇打出或视为打出【闪】", "parts": None, "of": "response", "private": False},
            {"kind": "line", "turn": 7, "text": "\u25b3 张飞获得【杀】。", "parts": None, "of": "draw", "private": True}])
        self.assertEqual([block["of"] for block in first["blocks"] if block["kind"] == "line"], list(self.SAID))
        # the signs are the presenter's, every one
        self.assertEqual(self.SIGNS, dict(presenter.LOG_ICONS, **{kind: presenter.LOG_MARK for kind in ("target", "chain", "other")}))

    def test_the_log_has_two_levels_chosen_by_two_keys_and_the_one_chosen_is_kept(self):
        """Two levels, 战斗 and 全部, by two keys; the one chosen is kept and read back.  The level of the battle shows the
        cards played, the damage, the healing, the equipment, the skills and the end of the game -- of the log of the
        sample that saw the end of a game: 67 lines under 18 heads, where everything is 96 under 19 (2026-12-12: until the
        window of 无懈可击 left the use of 乐不思蜀 -- the user's sixth list, item 1 -- everything was 97 under 19 and the
        battle 67 under 17: the window's line at the use is gone, and the game's 无懈可击, played at turn 48 then, is played
        at turn 50, a turn that had no line of the battle)."""
        result = self.samples["result"]
        shown = [line for line in result["log"] if line["kind"] != "turn"]
        battle = [line for line in shown if line["level"] == 0]
        first, at_battle, again, odd = self.play(models=[result], store={}, do=["level:0", "level:1", "level:7"])
        self.assertEqual((first["reading"]["top"]["logLevel"], first["reading"]["top"]["logTitle"], first["reading"]["top"]["logLevels"]),
                         (1, "对战记录", ["战斗", "全部"]))
        self.assertEqual((len(first["reading"]["log"]), len(shown), len({line["turn"] for line in shown})), (183, 148, 35))   # the 军争 deck
        self.assertEqual((at_battle["reading"]["top"]["logLevel"], len(at_battle["reading"]["log"]), len(battle),
                          len({line["turn"] for line in battle})), (0, 109, 85, 24))
        # ... and they are the lines of the log that are of the battle, each with the sign of its kind before it
        self.assertEqual([text for text in at_battle["reading"]["log"] if not text.startswith("第 ")],
                         [presenter.LOG_ICONS[line["kind"]] + " " + _shown(line) for line in battle])
        self.assertEqual((again["reading"]["top"]["logLevel"], len(again["reading"]["log"])), (1, 183))   # the 军争 deck
        self.assertEqual((odd["reading"]["top"]["logLevel"], len(odd["reading"]["log"])), (1, 183))     # no third level: everything (the 军争 deck)
        self.assertEqual([step["kept"] for step in (first, at_battle, again, odd)], [{}, {"pokeshark.settings.log_level": "0"},
                                                                                     {"pokeshark.settings.log_level": "1"},
                                                                                     {"pokeshark.settings.log_level": "1"}])
        read = self.play(models=[result], store={"pokeshark.settings.log_level": "0"})[0]
        self.assertEqual((read["reading"]["top"]["logLevel"], len(read["reading"]["log"])), (0, 109))   # the 军争 deck

    def test_the_log_is_opened_and_shut_by_its_keys_and_how_the_player_left_it_is_kept(self):
        """The keys of the log: the strip's » shuts it, its « opens it, and the key on the line above the table turns it over.
        How the player last had it is kept and read back; where nothing was kept the client says nothing (``None``) and
        the page has it open on a window wide enough for it (that is the page's to say: ``LOG_FROM``) -- and its key turns
        it over from there (``Client.toggleLog``)."""
        play = self.samples["play"]
        first, shut, opened, shut_again, turned, turned_again = self.play(
            models=[play], store={"pokeshark.settings.log_open": "false"}, do=["shut", "open", "shut", "log", "log"])
        self.assertEqual([step["reading"]["top"]["logOpen"] for step in (first, shut, opened, shut_again, turned, turned_again)],
                         [False, False, True, False, True, False])
        self.assertEqual([step["kept"] for step in (first, shut, opened, shut_again, turned, turned_again)], [
            {"pokeshark.settings.log_open": "false"}, {"pokeshark.settings.log_open": "false"}, {"pokeshark.settings.log_open": "true"},
            {"pokeshark.settings.log_open": "false"}, {"pokeshark.settings.log_open": "true"}, {"pokeshark.settings.log_open": "false"}])
        nothing = self.play(models=[play])[0]
        self.assertEqual((nothing["reading"]["top"]["logOpen"], nothing["kept"]), (None, None))
        kept = self.play(models=[play], store={"pokeshark.settings.log_open": "true"})[0]
        self.assertEqual((kept["reading"]["top"]["logOpen"], kept["kept"]), (True, {"pokeshark.settings.log_open": "true"}))
        # ... and where nothing was kept the key turns the log over from the state shown: shut at its first press on a page
        # wide enough for the log, opened at its first press on a narrower one (2026-12-12: until then the first press left
        # it open on a wide page, for the key began from what was kept and nothing was)
        wide = self.play(models=[play], store={}, do=["log", "log", "log"], wide=True)
        narrow = self.play(models=[play], store={}, do=["log", "log"], wide=False)
        self.assertEqual([step["reading"]["top"]["logOpen"] for step in wide], [None, False, True, False])
        self.assertEqual([step["reading"]["top"]["logOpen"] for step in narrow], [None, True, False])
        self.assertEqual([step["kept"] for step in wide], [{}, {"pokeshark.settings.log_open": "false"}, {"pokeshark.settings.log_open": "true"},
                                                          {"pokeshark.settings.log_open": "false"}])

    def test_the_log_grows_with_what_each_model_tells_and_keeps_its_last_1500_lines(self):
        """The log grows with every model: what each tells is put under what is there, each turn under its head (the line
        that opens a turn is not a line of its own), and its last 1500 lines are kept -- the head of their turn over them."""
        opening, prompt = self.samples["opening"], self.samples["prompt"]
        first, more = self.play(models=[opening, prompt])
        self.assertEqual((len(first["reading"]["log"]), len(more["reading"]["log"])), (4, 6))
        self.assertEqual(more["reading"]["log"][-2:], ["第 10 回合", "\u00b7 【杀】（♣J）已锁定甘宁为实际目标。"])   # the 军争 deck
        lines = [{"seq": number, "turn": 1, "text": f"line {number}", "private": number % 2 == 0} for number in range(1501)]
        kept = self.play(models=[dict(opening, log=lines)])[0]["reading"]["log"]
        self.assertEqual((kept[:2], kept[-1], len(kept)), (["第 1 回合", "\u00b7 line 1"], "\u00b7 line 1500", 1501))

    # the top bar and the hint over the hand (the user's UI review of 2026-12-11)

    def test_the_phases_of_a_turn_are_chips_of_which_is_on_and_which_are_done(self):
        """The top bar names the turn, its phase and whose it is, and shows the phases of a turn as chips: the one the game is
        in, those the turn has been through and those still to come; a game that is over has none on, and says 对局结束
        instead of the turn.  A phase whose name has four letters or more is two on its chip.  A model written before there
        were phases has none."""
        opening = self.samples["opening"]
        first = self.play(models=[opening])[0]["reading"]["top"]
        # the opening is the cue of the first turn's draw phase (2026-12-18): the game is IN it
        self.assertEqual((first["turn"], first["turnPhase"], first["who"]), ("第 1 回合", "摸牌阶段", "周瑜"))
        self.assertEqual(first["phases"], [
            {"id": "preparation", "name": "准备阶段", "short": "准备", "state": "done"},
            {"id": "judgment", "name": "判定阶段", "short": "判定", "state": "done"},
            {"id": "draw", "name": "摸牌阶段", "short": "摸牌", "state": "on"},
            {"id": "play", "name": "出牌阶段", "short": "出牌", "state": "next"},
            {"id": "discard", "name": "弃牌阶段", "short": "弃牌", "state": "next"},
            {"id": "end", "name": "结束阶段", "short": "结束", "state": "next"}])
        states = [self.play(models=[self.samples[name]])[0]["reading"]["top"] for name in ("discard", "spectate", "result")]
        self.assertEqual([phase["state"] for phase in states[0]["phases"]], ["done", "done", "done", "done", "on", "next"])
        self.assertEqual([phase["state"] for phase in states[1]["phases"]], ["on", "next", "next", "next", "next", "next"])
        self.assertEqual((states[2]["turn"], states[2]["turnPhase"], states[2]["who"], [phase["state"] for phase in states[2]["phases"]]),
                         ("对局结束", "", "", ["none"] * 6))
        self.assertEqual([(states[0]["turn"], states[0]["turnPhase"], states[0]["who"]), (states[1]["turn"], states[1]["turnPhase"], states[1]["who"])],
                         [("第 6 回合", "弃牌阶段", "吕布"), ("第 28 回合", "准备阶段", "孙权")])   # the 军争 deck
        # a model without phases, and one whose phase is none of theirs: no chips, and none on
        bare = dict(opening)
        del bare["phases"]
        self.assertEqual(self.play(models=[bare])[0]["reading"]["top"]["phases"], [])
        astray = dict(opening, phase="nope")
        self.assertEqual([phase["state"] for phase in self.play(models=[astray])[0]["reading"]["top"]["phases"]], ["none"] * 6)
        # on a page of the lobby the head of that page names the game: the line above the table has no title of its own
        self.assertEqual((first["title"], self.play(models=[opening], embedded=True)[0]["reading"]["top"]["title"]), ("PokeShark", ""))

    def test_the_sprite_of_a_hero_the_theme_has_no_portrait_of_is_the_host_s(self):
        """A hero the theme has no portrait of (the heroes named after Pokemon: their pictures stay out of the game's
        repository) is drawn with the sprite the host keeps for it, where the host said where: the hero's id, under the name
        the assets keep it where that is another, and ``.gif``.  A hero the theme has a portrait of has none; nor has one
        whose id is no name a file may have; nor any where the host said of no place."""
        wild, opening = self.samples["wild"], self.samples["opening"]

        def plates(reading):
            return [(seat["name"], seat["art"], seat["sprite"]) for seat in reading["seats"] + [reading["me"]]]

        def first_seat(model):
            return self.play(models=[model], sprites="/assets/pkm/")[0]["reading"]["seats"][0]

        self.assertEqual(plates(self.play(models=[wild], sprites="/assets/pkm/")[0]["reading"]), [   # the sample's game (2026-12-26; probed)
            ("伊裴尔塔尔", None, "/assets/pkm/yveltal.gif"), ("君主蛇", None, "/assets/pkm/serperior.gif"),
            ("巨钳螳螂", None, "/assets/pkm/scizor.gif"), ("天蝎王", None, "/assets/pkm/gliscor.gif"),
            ("重泥挽马", None, "/assets/pkm/mudsdale.gif")])   # the sample's game (2026-12-26)

        self.assertEqual([sprite for _, _, sprite in plates(self.play(models=[wild])[0]["reading"])], [None] * 5)
        with_sprites = self.play(models=[opening], sprites="/assets/pkm/")[0]["reading"]
        self.assertEqual([sprite for _, _, sprite in plates(with_sprites)], [None] * 5)
        theme = self.theme
        aliased = _hero_of(wild, presenter.hero_view("porygonz", theme))

        def named(model, name):
            reading = self.play(models=[model], sprites="/assets/pkm/")[0]["reading"]
            return [(seat["id"], seat["name"], seat["sprite"]) for seat in reading["seats"] + [reading["me"]]
                    if seat["name"] == name]

        # the seat replaced by the alias draws the host's sprite (the sample has no 3D龙Z of its own now)
        self.assertEqual([item[2] for item in named(aliased, "3D龙Z")], ["/assets/pkm/porygon-z.gif"])
        # 土地云 here is the therian form (灵兽形态): the bare name is the incarnate form's
        therian = _hero_of(wild, presenter.hero_view("landorus", theme))
        self.assertEqual([item[2] for item in named(therian, "土地云")], ["/assets/pkm/landorus-therian.gif"])
        # 凤王 (the pack L00, 2026-12-24) is Ho-Oh in the assets; the two pages read one table of these names
        hooh = _hero_of(wild, presenter.hero_view("hooh", theme))
        self.assertEqual([item[2] for item in named(hooh, "凤王")], ["/assets/pkm/ho-oh.gif"])
        self.assertEqual(_inside(["SPRITE_ALIASES"])["kept"]["SPRITE_ALIASES"], seat_ui.SPRITE_ALIASES)
        unnamed = dict(presenter.hero_view("porygonz", theme), id="Porygon-Z")
        # the seat replaced with an id that is no sprite's name draws none
        self.assertEqual([item[2] for item in named(_hero_of(aliased, unnamed), "3D龙Z")], [None])
        # the host's address is used as the lobby gives it (a slash at its end) and as it comes without one
        again = self.play(models=[wild], sprites="/assets/pkm")[0]["reading"]
        self.assertEqual((again["seats"][0]["sprite"], again["me"]["sprite"]), ("/assets/pkm/yveltal.gif", "/assets/pkm/mudsdale.gif"))   # the sample's game (2026-12-26)


    def test_the_hint_over_the_hand_says_what_to_do_next_and_under_it_what_is_chosen(self):
        """Over the hand a short line says what to do next -- a card, then whom it is for --, and under it what is chosen and
        what to do with it; a card played by its name names itself in the brackets of the sentence (a skill's card keeps its
        own: ``请选择【决斗】的目标`` of 奇袭, read in tests/test_shark_ui.py).  The whole sentence that said where the
        player is until 2026-12-11 is the tool tip of the hint."""
        play = self.samples["play"]
        aimed = next(item for item in play["request"]["actions"] if item["card"] and item["targets"])
        free = next(item for item in play["request"]["actions"] if item["card"] and not item["targets"])
        first, chosen, early, aimed_at, let_go, ready = self.play(
            models=[play], do=["card:" + aimed["card"]["id"], "use", "seat:" + aimed["targets"][0], "card:" + aimed["card"]["id"],
                               "card:" + free["card"]["id"]])
        aimed_word = "【" + aimed["card"]["name"] + "】"
        self.assertEqual([(step["reading"]["bar"]["hint"], step["reading"]["bar"]["detail"]) for step in (first, chosen, early, aimed_at, let_go, ready)], [
            ("请选择要使用的手牌或技能", ""), (presenter.HINT_CARD_SEATS.format(aimed_word), "点要指定的角色"),
            (presenter.HINT_CARD_SEATS.format(aimed_word), "点要指定的角色"),
            ("已选" + aimed_word + "\u2192 " + next(seat["hero"]["name"] for seat in play["seats"] if seat["id"] == aimed["targets"][0]), "点「使用」，或换一名角色"),
            ("请选择要使用的手牌或技能", ""), ("已选【" + free["card"]["name"] + "】", "点「使用」")])
        self.assertEqual([step["sent"] for step in (chosen, early, aimed_at, let_go)], [[], [], [], []])    # a key pressed too soon sends nothing
        self.assertEqual([step["reading"]["bar"]["context"] for step in (first, aimed_at)], [
            "出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。",
            "已选" + aimed_word + "\u2192 " + next(seat["hero"]["name"] for seat in play["seats"] if seat["id"] == aimed["targets"][0])])
        self.assertEqual((first["reading"]["bar"]["context"], presenter.HINT_PLAY, presenter.HINT_CARD_SEATS.format(aimed_word)),
                         (presenter.PLAYING, "请选择要使用的手牌或技能", presenter.HINT_CARD_SEATS.format(aimed_word)))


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
            var dragged = null;
            // a card of the hand dragged to where it is used (2026-12-25): ask:<card> says where it can be let go (``Client.dragOf``),
            // drop:<card>@<where> lets it go there -- the table, a seat, or nowhere (``Client.dropCard``)
            if (name === 'card') client.clickCard(id);
            else if (name === 'seat') client.clickSeat(id);
            else if (name === 'skill') client.clickSkill(id);
            else if (name === 'button') client.clickButton(id);
            else if (name === 'tray') client.clickTray(id.slice(0, id.lastIndexOf(':')), Number(id.slice(id.lastIndexOf(':') + 1)));
            else if (name === 'tray-row') client.clickTrayRow(id);
            else if (name === 'use') client.use();
            else if (name === 'cancel') client.cancel();
            else if (name === 'ask') dragged = client.dragOf(id);
            else if (name === 'drop') client.dropCard(id.slice(0, id.indexOf('@')), id.slice(id.indexOf('@') + 1));
            else throw new Error('no such step: ' + what);
            return {choice: client.choice.data(), plan: PokeShark.plan(client.model, client.choice),
                    kept: {order: client.choice.order, split: client.choice.split, mark: client.choice.mark, note: client.choice.note},
                    answers: sent.slice(before).map(function (message) { return message.answer; }), dragged: dragged};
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
    # games of the wild kingdom (the heroes drawn from the pool ``wild``): skills that leave piles and states on the seats,
    # a pile of mine answered in a zone of the tray (花舞, 雪隐), a prompt whose answers are all to use, a limited skill
    # spent and an awaken one that happened, skills gained from other heroes -- five in the region -- and a card turned over
    dict(mode="five_player_identity", difficulty="medium", hero="mudsdale", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="bellossom", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="froslass", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="hawlucha", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="aegislash", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="ditto", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="flygon", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="five_player_identity", difficulty="medium", hero="zoroark", identity="rebel", hero_pool="wild", seed=WALK_SEED),
    dict(mode="duel", difficulty="medium", hero="scizor", hero_pool="wild", seed=WALK_SEED + 1),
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
    if name == "tray":
        zone, _, index = id_.rpartition(":")          # a zone of a pile of mine is pile:<its id>: the place is after the last colon
        return presenter.click_tray(model, choice, zone, int(index))
    if name == "tray-row":
        return presenter.click_tray_row(model, choice, id_)
    if name == "ask":                                     # what ``drag_of`` says of the card: nothing is done
        return None
    if name == "drop":
        card_id, _, where = id_.partition("@")            # the table, a seat, or nowhere
        return presenter.drop_card(model, choice, card_id, where)
    return CLICKS[name](model, choice, id_) if name in ("card", "seat", "skill", "button") else CLICKS[name](model, choice)


def _drag_of(model: dict, choice, what: str):
    """What ``presenter.drag_of`` says of the card a step ``ask:<card>`` names (None for any other step, as the walk in node gives it)."""
    return json.loads(json.dumps(presenter.drag_of(model, choice, what.partition(":")[2]))) if what.startswith("ask:") else None


def _make_walk(rng: random.Random, model: dict, length: int = 10) -> list[str]:
    """Steps of clicks until one of them answers: mostly what can be clicked now, sometimes anything, sometimes a key -- and
    sometimes a card of the hand dragged (2026-12-25): any card, let go anywhere, or asked where it can be let go."""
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
        tray = view["tray"]
        if tray is not None:                              # the tray: what may be clicked there is clicked, and what may not
            for zone in tray["zones"]:
                for index, item in enumerate(zone["items"]):
                    (good if not item["off"] and not item["locked"] else any_).append(f"tray:{zone['id']}:{index}")
                if tray["layout"] == "order":
                    any_.append(f"tray-row:{zone['id']}")
            any_ += [f"tray:{tray['zones'][0]['id']}:99", "tray:nope:0", "tray-row:nope"]
        if model["request"]["kind"] == PROMPT:
            any_ += ["button:" + option["id"] for option in model["request"]["options"]]
            any_ += ["skill:" + skill["id"] for skill in mine["hero"]["skills"]]
        roll = rng.random()
        if roll < 0.08:
            step = "use"
        elif roll < 0.18:
            step = "cancel"
        # a card dragged to where it is used: where it can be it is used, where it cannot nothing happens -- both on both pages
        elif roll < 0.30 and model["request"]["kind"] == PLAY and model["hand"]:
            card = rng.choice(model["hand"])
            step = f"ask:{card['id']}" if roll < 0.24 else f"drop:{card['id']}@{rng.choice(['table', 'nowhere'] + [seat['id'] for seat in model['seats']])}"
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
                    "kept": {"order": choice.order, "split": choice.split, "mark": choice.mark, "note": choice.note},
                    "answers": [answer] if answer is not None else [], "dragged": _drag_of(model, choice, what)})
    return out


@unittest.skipUnless(_node() is not None, "needs node")
class MirrorTests(unittest.TestCase):
    """The page's copy of the rules of a click is ``pokeshark/presenter.py``'s.  On every stop of the games of
    ``WALK_GAMES`` at which the person has to answer, a random walk of clicks -- a card, a seat, a skill's button, a
    button of the line, a thing in the tray or the clear part of one of its rows, 使用 or 取消, and since 2026-12-25 a
    card of the hand dragged anywhere or asked where it can be let go -- is done on a
    ``presenter.Choice`` and on the client in node; after every step the choice (with the arrangement of the tray that
    arranges it keeps), the whole plan and what was answered are the same.  The walks are drawn by ``WALK_SEED``, so
    that the same walks come every time."""

    def test_the_seats_of_a_many_seat_use_are_named_from_the_first_click(self):
        # 2026-12-17, the user's word: 方天画戟 and the like name their seats from the first click -- the model's
        # actions carry ``most``; the answer to 使用 carries the whole ordered list.  The rules of a click are what
        # is mirrored: the model is crafted, the same dict on both sides.
        model = next(stop for stop in _stops_of(dict(mode="five_player_identity", difficulty="medium",
                                                     hero="diaochan", identity="lord", seed=WALK_SEED))
                     if stop["request"]["kind"] == PLAY)
        model = json.loads(json.dumps(model))
        card = model["hand"][0]
        card_id = card["id"]
        others = [seat["id"] for seat in model["seats"] if not seat["me"]][:3]
        names = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
        model["request"] = {"kind": PLAY, "id": 7, "seat": model["me"], "min": 1, "max": 1, "actions": [
            {"id": f"play:kill:{card_id}:{seat}", "label": "使用【杀】", "card": card, "skill": None,
             "target_names": [names[seat]], "targets": [seat], "cost": [], "choice": None, "most": 3}
            for seat in others]}
        steps = ["card:" + card_id] + ["seat:" + seat for seat in others] + ["seat:nope", "use"]
        case = [{"model": model, "steps": steps}]
        want = _python_walk(model, steps)
        have = _run(case, WALKS, WALK_RUN)[0]
        self.assertEqual(len(have), len(steps))
        self.assertEqual(differences(want, have, "step"), [])
        final = have[-1]["answers"]
        self.assertEqual(final, [{"type": "action", "id": f"play:kill:{card_id}:{others[0]}",
                                  "targets": others}])       # three seats, in the order they were clicked

        # one seat only: the answer names it alone, and the asking of the rules goes as it always did
        model_one = json.loads(json.dumps(model))
        steps_one = ["card:" + card_id, "seat:" + others[0], "use"]
        want_one = _python_walk(model_one, steps_one)
        have_one = _run([{"model": model_one, "steps": steps_one}], WALKS, WALK_RUN)[0]
        self.assertEqual(have_one[-1]["answers"], [{"type": "action", "id": f"play:kill:{card_id}:{others[0]}",
                                                    "targets": [others[0]]}])
        self.assertEqual(differences(want_one, have_one, "step"), [])

    def test_a_段_is_read_and_answered_the_same_on_both_pages(self):
        """A 段 (2026-12-21): 英勇's -- the card, then the seat, another seat, 使用; and 取消 after a pick -- and 杂耍's, whose
        place of the seats takes one to two; and 升拳's with a 青釭剑 worn, on loan; and 热焰's two ways.  The models are the stops
        ``tmp/seg1/probe_scenes.py`` of the round's folder walked, the steps its walks, with what cannot be clicked among them.
        A walk ends with the answer: the page answers a request once."""
        yingyong = _segment(SEGMENT_GAMES["yingyong"], "yingyong")
        kill = "card:" + next(card["id"] for card in yingyong["hand"] if card["name"] == "火杀")   # 2026-12-24
        zashua = _segment(SEGMENT_GAMES["zashua"], "zashua")
        reyan = _segment(SEGMENT_GAMES["reyan"], "reyan")
        reyan_kill = "card:" + next(card["id"] for card in reyan["hand"] if card.get("option"))   # the 军争 deck: no 杀 in the hand, the 桃 pays

        loaned, loaned_option = with_a_loan(_segment(SEGMENT_GAMES["shengquan"], "shengquan"), presenter.Theme.load())
        loaned = dict(loaned, log=[], sounds=[])
        sword = "card:" + loaned_option["card"]["id"]
        loaned_flash = "card:" + next(card["id"] for card in loaned["hand"] if card["name"] == "闪")
        cases = [
            # 热焰: the place of the cost on the way of the discard alone, skipped on the way of 翻面 -- and the key that
            # confirms says 弃置 on the first way and 确定 on the second
            {"model": reyan, "steps": ["button:turn", "seat:AI4", "cancel"]},
            {"model": reyan, "steps": ["button:discard", reyan_kill, "seat:AI4", "cancel"]},    # the 军争 deck dealt no 杀: the 桃 pays
            {"model": yingyong, "steps": ["seat:AI4", "card:nope", kill, "use", "seat:AI4", "skill:yingyong", "seat:AI3", "seat:AI3",
                                           "seat:AI3", "use"]},
            {"model": yingyong, "steps": [kill, "seat:AI4", "cancel"]},
            {"model": yingyong, "steps": ["cancel"]},
            {"model": zashua, "steps": ["card:" + zashua["hand"][0]["id"], "seat:nope", "seat:AI3", "seat:AI1", "seat:AI3", "seat:AI1",
                                        "seat:AI3", "seat:AI1", "use"]},
            # 升拳 with a 青釭剑 worn, on loan: chosen there, a card of the hand in its place, the loan again, the seat let go
            {"model": loaned, "steps": ["seat:AI3", sword, "seat:AI3", loaned_flash, sword, "seat:AI3", "cancel"]},
        ]
        want = [_python_walk(case["model"], case["steps"]) for case in cases]
        have = _run(cases, WALKS, WALK_RUN)
        self.assertEqual(differences(want, have, "step"), [])
        card = next(option["id"] for option in yingyong["request"]["options"] if option.get("slot") == 0)
        their_card = next(option["id"] for option in zashua["request"]["options"]
                          if option["card"] and option["card"]["id"] == zashua["hand"][0]["id"])
        self.assertEqual([[answer for step in record for answer in step["answers"]] for record in want], [
            [{"type": "choice", "ids": ["pass"]}], [{"type": "choice", "ids": ["pass"]}],
            [{"type": "choice", "ids": [card, "target:AI3"]}], [{"type": "choice", "ids": ["pass"]}], [{"type": "choice", "ids": ["pass"]}],
            [{"type": "choice", "ids": [their_card, "target:AI3", "target:AI1"]}], [{"type": "choice", "ids": ["pass"]}]])
        self.assertEqual([len(record) for record in have], [len(case["steps"]) for case in cases])
        # what the key that confirms says on each step: 确定 on the way of 热焰's 翻面 (no card is thrown away there),
        # 弃置 on the way of its discard -- the same on both pages
        words = lambda record: [step["plan"]["word"] for step in record]      # noqa: E731
        self.assertEqual((words(want[0]), words(have[0])), (["确定"] * 3, ["确定"] * 3))
        self.assertEqual((words(want[1]), words(have[1])), (["弃置"] * 4, ["弃置"] * 4))
        # … and 弃置 before anything is chosen: the way is open that throws a card away
        self.assertEqual(words(_python_walk(reyan, ["button:nope"])), ["弃置"])

    def test_a_chain_used_at_once_names_one_seat_or_two_on_both_pages(self):
        """铁索连环 used at once (2026-12-24): the question takes one seat or two -- the models are those of
        ``tests/test_contention_cards.py`` (``chain_models``): 预知's plain question, 动指's and 不眠's 段.  A click puts a seat
        down and the key that confirms is on from the first; a second is added; a third takes the first's place; the key sends
        what is down.  取消 of a plain question lets the seat go and sends nothing; of a 段 it sends its pass."""
        chain = {skill: dict(model, log=[], sounds=[]) for skill, model in _chain_models().items()}
        first, second, third = "AI1", "AI3", "AI2"
        cases = [
            {"model": chain["yuzhi"], "steps": ["seat:nope", "seat:" + first, "use"]},
            {"model": chain["yuzhi"], "steps": ["seat:" + first, "seat:" + second, "seat:" + third, "use"]},
            {"model": chain["yuzhi"], "steps": ["seat:" + first, "seat:" + first, "use"]},            # let go again: nothing to send
            {"model": chain["dongzhi"], "steps": ["seat:AI2", "seat:AI4", "seat:AI1", "cancel", "use"]},
            {"model": chain["bumian"], "steps": ["seat:AI2", "seat:P1", "seat:AI3", "use"]},
            {"model": chain["bumian"], "steps": ["seat:AI2", "cancel"]},
            {"model": chain["bumian"], "steps": ["cancel"]},
        ]
        want = [_python_walk(case["model"], case["steps"]) for case in cases]
        have = _run(cases, WALKS, WALK_RUN)
        self.assertEqual(differences(want, have, "step"), [])
        self.assertEqual([[answer for step in record for answer in step["answers"]] for record in want], [
            [{"type": "choice", "ids": ["target:AI1"]}],
            [{"type": "choice", "ids": ["target:AI3", "target:AI2"]}],
            [],                                                   # one down, let go again: the key that confirms does nothing
            [],                                                   # 取消 of a plain question lets the seat go: nothing is sent, nothing chosen
            [{"type": "choice", "ids": ["target:AI2", "target:P1"]}],
            [{"type": "choice", "ids": ["pass"]}],                # 取消 of a 段 is its pass
            [{"type": "choice", "ids": ["pass"]}]])
        # the key that confirms is off while nothing is down, on after one seat and after two; its tool tip names who is chosen
        self.assertEqual([step["plan"]["useOn"] for record in want[:2] for step in record], [False, True, True, True, True, True, True])
        self.assertEqual([record[1]["plan"]["useTip"] for record in want[:2]], ["关羽", "关羽；赵云"])

    def test_a_card_dragged_to_where_it_is_used_comes_to_the_same_on_both_pages(self):
        """A card of the hand dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用).  ``ask:<card>`` is what
        ``drag_of`` says of it -- where it can be let go and what letting it go there answers --; ``drop:<card>@<where>`` lets it go
        there, on the page's copy of the rules (``Client.dragOf``, ``Client.dropCard``) and on the presenter's.  The stops are those of
        ``DragTests`` of ``tests/test_shark_presenter.py`` (the frozen computer) and the answers are what
        ``tmp/probe_drag_expect_ui.py`` of the round's folder printed.  Asking touches nothing; let go where the card is not for, the
        choice stands as it was."""
        def holds(kind):
            return lambda model: any(piece["kind"] == kind for piece in model["hand"])

        def stop(setup, where=None):
            return dict(_first_stop(setup, PLAY, where=where), log=[], sounds=[])
        arrows = stop(dict(_FIVE, seed=20261211), holds("arrows"))           # 刘备: 雷杀, 万箭齐发, 闪, 藤甲; 雷杀 is for AI1 and AI3
        wounded = stop(dict(_FIVE, seed=_BASE_SEED), holds("draw_two"))      # 甘宁, wounded: 火攻, 桃, 无中生有 ×2, 决斗
        chain = stop(dict(_FIVE, seed=20261208, hero_pool="all"), holds("iron_chain"))   # 太阳精灵: 借刀杀人, 铁索连环, 火杀
        prompt = dict(_first_stop(dict(_FIVE, seed=_BASE_SEED), PROMPT, None, lambda model: any(
            piece.get("option") for piece in model["hand"])), log=[], sounds=[])          # a window of 无懈可击
        asked_flash = dict(_first_stop(dict(_FIVE, seed=20261211, identity="loyalist"), PROMPT, None, lambda model: any(
            (piece.get("option") or "").startswith("flash:") for piece in model["hand"])), log=[], sounds=[])   # a 杀 is answered by a 闪
        whole, kill, flash = (_piece(arrows, *key)["id"] for key in (("万箭齐发",), ("雷杀",), ("闪",)))
        tao, duel = _piece(wounded, "桃")["id"], _piece(wounded, "决斗")["id"]
        iron, borrow = _piece(chain, "铁索连环")["id"], _piece(chain, "借刀杀人")["id"]
        answering = next(piece["id"] for piece in prompt["hand"] if piece.get("option"))
        other_card, flash_card = _piece(asked_flash, "火杀")["id"], _piece(asked_flash, "闪")["id"]
        self.assertEqual((whole, kill, flash, tao, duel, iron, borrow, answering, other_card, flash_card), (
            "card:hearts_A_standard_2", "card:spades_5_contention_1", "card:hearts_2_standard_2", "card:hearts_8_standard_1",
            "card:clubs_A_standard_2", "card:clubs_K_contention_1", "card:clubs_K_standard_1", "card:clubs_K_standard_2",
            "card:hearts_10_contention_1", "card:hearts_J_contention_1"))
        action = lambda answer_id: {"type": "action", "id": answer_id}      # noqa: E731
        # … each walk ends with its answer: the page answers a request once (``Client.answered``)
        cases = [
            {"model": arrows, "steps": [f"ask:{whole}", f"ask:{kill}", f"ask:{flash}", f"drop:{flash}@table", f"drop:{whole}@AI2",
                                         f"drop:{whole}@nowhere", f"drop:{whole}@P1", "cancel", f"drop:{kill}@table", f"drop:{kill}@P1",
                                         f"drop:{kill}@AI3"]},
            {"model": arrows, "steps": [f"drop:{whole}@table"]},
            {"model": wounded, "steps": [f"card:{duel}", "seat:AI4", f"drop:{tao}@AI4", f"drop:{tao}@table"]},
            {"model": wounded, "steps": [f"card:{duel}", "seat:AI4", f"drop:{duel}@table", f"drop:{duel}@AI3"]},
            {"model": chain, "steps": [f"ask:{iron}", f"drop:{iron}@table"]},                     # the table: 重铸
            {"model": chain, "steps": [f"ask:{iron}", f"drop:{iron}@nowhere", f"drop:{iron}@P1"]}, # the person's own seat takes it
            {"model": chain, "steps": [f"ask:{borrow}", f"drop:{borrow}@AI2", "seat:AI3", "use"]},
            # the second seat dropped, not clicked: the drop names it as the click does (2027-01-01, PENDING 136)
            {"model": chain, "steps": [f"drop:{borrow}@AI2", f"drop:{borrow}@AI3"]},
            {"model": prompt, "steps": [f"ask:{answering}", f"drop:{answering}@table", f"drop:{answering}@AI1", f"card:{answering}", "use"]},
            # a 杀 answered by the 闪 of the hand: asked, let go on the table (it answers), at a seat (given up)
            {"model": asked_flash, "steps": [f"ask:{other_card}", f"ask:{flash_card}", f"drop:{flash_card}@table", f"drop:{flash_card}@AI1"]},
        ]
        want = [_python_walk(case["model"], case["steps"]) for case in cases]
        have = _run(cases, WALKS, WALK_RUN)
        self.assertEqual(differences(want, have, "step"), [])
        # what was answered on each walk -- the same on both pages
        answers = lambda records: [[answer for step in record for answer in step["answers"]] for record in records]   # noqa: E731
        expected = [
            [action("play:kill:card:spades_5_contention_1:AI3")],
            [action("play:arrows:card:hearts_A_standard_2")],
            [action("play:tao:card:hearts_8_standard_1")],
            [action("play:duel:card:clubs_A_standard_2:AI3")],
            [action("recast:card:clubs_K_contention_1")],
            [action("play:iron_chain:card:clubs_K_contention_1:P1")],
            [action("play:borrow_sword:card:clubs_K_standard_1:AI2:AI3")],
            [action("play:borrow_sword:card:clubs_K_standard_1:AI2:AI3")],   # the second seat dropped: the same answer the clicks give
            [{"type": "choice", "ids": ["negate:" + answering]}],
            [{"type": "choice", "ids": ["flash:" + flash_card]}],
        ]
        self.assertEqual(answers(want), expected)
        self.assertEqual(answers(have), expected)
        # where the cards can be let go, and what that comes to: a trick for everybody on the table alone; 雷杀 on two seats; the 闪
        # nowhere; 铁索连环 on the table (重铸) and on every seat, the person's own among them; 借刀杀人 on seats that keep it for the second
        asked = lambda records, number: [step["dragged"] for step in records[number]]     # noqa: E731
        where_iron = {"card": iron, "table": action("recast:card:clubs_K_contention_1"),
                      "seats": [[seat, action(f"play:iron_chain:card:clubs_K_contention_1:{seat}")] for seat in ("AI3", "AI1", "AI2", "AI4", "P1")]}
        expected_asked = [
            [{"card": whole, "table": action("play:arrows:card:hearts_A_standard_2"), "seats": []},
             {"card": kill, "table": None, "seats": [["AI1", action("play:kill:card:spades_5_contention_1:AI1")],
                                                     ["AI3", action("play:kill:card:spades_5_contention_1:AI3")]]},
             None] + [None] * 8,
            [None],
            [None] * 4, [None] * 4,
            [where_iron, None],
            [where_iron, None, None],
            [{"card": borrow, "table": None, "seats": [[seat, None] for seat in ("AI2", "AI3", "AI1", "AI4", "P1")]}, None, None, None],
            [None, None],                                                  # the two drops of the new case: no ask piece on the way
            # a response: asked of the card that answers, let go on the table (it answers), at a seat (given up)
            [{"card": answering, "table": {"type": "choice", "ids": ["negate:" + answering]}, "seats": []}, None, None, None, None],
            [None, {"card": flash_card, "table": {"type": "choice", "ids": ["flash:" + flash_card]}, "seats": []}, None, None],
        ]
        self.assertEqual([asked(want, number) for number in range(len(cases))], expected_asked)
        self.assertEqual([asked(have, number) for number in range(len(cases))], expected_asked)
        self.assertEqual(want[6][3]["choice"]["chosen"], [])          # the drop answered; the click then put the card up again
        self.assertEqual(want[9][2]["choice"]["chosen"], ["flash:" + flash_card])

    def test_on_every_step_of_every_walk_the_choice_the_plan_and_the_answer_are_the_presenter_s(self):
        stops = [stop for setup in WALK_GAMES for stop in _stops_of(setup)]
        # … and the 段 the person's button opens in four games of five, one for each skill that opens by a 段 (2026-12-21)
        stops += [_segment(setup, skill) for skill, setup in SEGMENT_GAMES.items()]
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


# ---- the page's own layout ----------------------------------------------------------------------------------------


@unittest.skipUnless(QPainter is not None and _node() is not None, "needs PyQt5 and node")
class LayoutTests(unittest.TestCase):
    """The page lays its own table and its own hand out (a browser places nothing for it), by the rules of the desktop page
    (ui/table_view.py, ui/hand.py): the measures are the desktop page's, and the two say the same of every room there can
    be -- how ``count`` seats stand on a table ``width`` by ``height`` and of which kind their cards are (``choose``:
    ``TableView._choose``), how many cards stand on a row along the top (``rowsOf``: ``TableView._rows``), and at which size
    the cards of a hand are drawn by how many there are and how much room they have (``handSize``: ``HandView._measure``).
    What the script keeps to itself is read through ``_inside``; how it is drawn into the page is looked at in a browser
    by hand."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_the_measures_the_page_lays_itself_out_by_are_the_desktop_page_s(self):
        names = ["CARD_SIZES", "HAND_WHOLE", "SEAT", "PLATE", "SHORT", "TOP_ROW", "ROW_PILES", "LOG_FROM", "TRAY_LEAST",
                 "HAND_SIDE", "HAND_GAP", "HAND_HEIGHT", "HAND_RAISED", "HAND_BOTTOM", "LOG_ICONS", "LOG_MARK",
                 "HINT_CARD_SEATS", "HINT_SKILL_SEATS", "HAND_SHRUNK", "HAND_LEAST", "HAND_READABLE", "LOAN_GAP",
                 "WIDE_READABLE", "BROAD_FRAME", "BROAD_ROOM", "BROAD_DOWN", "BROAD_LEAST", "BROAD_MOST", "BROAD_STEP", "PILL",
                 "STAGE_SIDE", "UP_SIDE", "STAGE_ROOM", "STAGE_WIDE", "STAGE_HAND"]
        kept = _inside(names)["kept"]
        self.assertEqual(kept["CARD_SIZES"], {name: list(size) for name, size in card_ui.SIZES.items()})
        self.assertEqual(kept["CARD_SIZES"], {"hand": [104, 146], "small": [92, 129], "mini": [52, 74], "mid": [84, 118],
                                              "stage": [104, 146], "wide": [128, 180]})
        self.assertEqual((kept["HAND_WHOLE"], list(hand_ui.WHOLE)), (["hand", "small", "mid"], ["hand", "small", "mid"]))
        # with cards of mine on loan in the row too (2026-12-12): the sizes the hand goes down to, the least a card shows, the least
        # it shows and can still be read, and the gap before the cards on loan
        self.assertEqual((kept["HAND_SHRUNK"], kept["HAND_LEAST"], kept["HAND_READABLE"], kept["LOAN_GAP"]),
                         (list(hand_ui.SHRUNK), hand_ui.LEAST, hand_ui.READABLE, hand_ui.LOAN_GAP))
        self.assertEqual((kept["HAND_SHRUNK"], kept["HAND_LEAST"], kept["HAND_READABLE"], kept["LOAN_GAP"]), (["hand", "small", "mid", "mini"], 4, 30, 16))
        self.assertEqual({kind: [seat_ui.size_of(kind).width(), seat_ui.size_of(kind).height()] for kind in (seat_ui.STANDARD, seat_ui.COMPACT)},
                         {"standard": [146, 182], "compact": [114, 114]})
        self.assertEqual((kept["SEAT"], kept["PLATE"]), ({"standard": [146, 182], "compact": [114, 114]}, [146, 182]))
        self.assertEqual((kept["SHORT"], kept["TOP_ROW"], kept["ROW_PILES"]), (view_ui.SHORT, view_ui.TOP_ROW, view_ui.ROW_PILES))
        self.assertEqual((kept["SHORT"], kept["TOP_ROW"], kept["ROW_PILES"]), (150, 340, 126))
        self.assertEqual((kept["LOG_FROM"], kept["TRAY_LEAST"]), (page_module.LOG_FROM, [page_module.TRAY_LEAST.width(), page_module.TRAY_LEAST.height()]))
        self.assertEqual((kept["LOG_FROM"], kept["TRAY_LEAST"]), (1100, [310, 120]))
        self.assertEqual((kept["HAND_SIDE"], kept["HAND_GAP"], kept["HAND_HEIGHT"], kept["HAND_RAISED"], kept["HAND_BOTTOM"]),
                         (hand_ui.SIDE, hand_ui.GAP, hand_ui.HEIGHT, hand_ui.RAISED, hand_ui.BOTTOM))
        self.assertEqual((kept["HAND_SIDE"], kept["HAND_GAP"], kept["HAND_HEIGHT"], kept["HAND_RAISED"], kept["HAND_BOTTOM"]),
                         (6, 0, 176, 24, 6))       # no gap between two whole cards (2026-12-19, the user's word)
        # what each card of a hand too long for the wide card still shows of itself; and the horseshoe of broad cards (ui/table_view.py,
        # 2026-12-20): what a broad card is wider than its portrait, with its room and without; the least and the largest portrait; the
        # step the ways of the horseshoe are compared in; what the pill of the stage's sentence takes; the least width of the stage
        # between two sides; how many seats a side holds
        horse = (hand_ui.WIDE_READABLE, seat_ui.BROAD_FRAME, view_ui.BROAD_ROOM, view_ui.BROAD_DOWN, view_ui.BROAD_LEAST, view_ui.BROAD_MOST,
                 view_ui.BROAD_STEP, view_ui.PILL, view_ui.STAGE_SIDE, view_ui.UP_SIDE)
        self.assertEqual((kept["WIDE_READABLE"], kept["BROAD_FRAME"], kept["BROAD_ROOM"], kept["BROAD_DOWN"], kept["BROAD_LEAST"],
                          kept["BROAD_MOST"], kept["BROAD_STEP"], kept["PILL"], kept["STAGE_SIDE"], kept["UP_SIDE"]), horse)
        self.assertEqual(horse, (37, 156, 162, 18, 64, 176, 16, 12, 300, 2))
        # what the stage keeps over a card it draws and under it (its sentence and its targets), and how tall it has to be to draw
        # the wide card and the hand's own (the horseshoe leaves it so much under the top row: ``stage_least``)
        stage = (kept["STAGE_ROOM"], kept["STAGE_WIDE"], kept["STAGE_HAND"])
        self.assertEqual(stage, (view_ui.STAGE_ROOM, view_ui.STAGE_WIDE, view_ui.STAGE_HAND))
        self.assertEqual(stage, (90, 270, 236))
        # what stands before a line of the log by its kind, and the sentence that asks for the target of a card: the presenter's
        self.assertEqual((kept["LOG_ICONS"], kept["LOG_MARK"]), (presenter.LOG_ICONS, presenter.LOG_MARK))
        self.assertEqual((kept["HINT_CARD_SEATS"], kept["HINT_SKILL_SEATS"]), (presenter.HINT_CARD_SEATS, presenter.HINT_SKILL_SEATS))
        self.assertEqual((kept["HINT_CARD_SEATS"], kept["HINT_SKILL_SEATS"]), ("请选择{}的目标", "请选择【{}】的目标"))

    def test_the_seats_stand_by_the_room_there_is_as_the_desktop_page_puts_them(self):
        rooms = [(count, width, height) for count in range(0, 11) for width in range(80, 1800, 37) for height in range(20, 900, 53)]
        got = _inside(["choose"], [{"name": "choose", "args": list(room)} for room in rooms])["results"]
        # the desktop page's answer: on the horseshoe (2026-12-20) the size of the portrait of a broad card stands for the kind of
        # the cards, as the page has it
        desktop = [[how, kind.across] if how == view_ui.AROUND else [how, kind]
                   for how, kind in (view_ui.TableView._choose(*room) for room in rooms)]
        self.assertEqual(got, desktop)
        self.assertEqual(len(got), 8789)
        # the same on a page tall enough for the wide card (the fourth number), where the stage under the top row keeps room for that card
        tall = [list(room) + [True] for room in rooms]
        got = _inside(["choose"], [{"name": "choose", "args": room} for room in tall])["results"]
        self.assertEqual(len(got), 8789)
        self.assertEqual(got, [[how, kind.across] if how == view_ui.AROUND else [how, kind]
                               for how, kind in (view_ui.TableView._choose(*room) for room in tall)])
        # and how much of the table the stage keeps under the top row is one number on the two pages, for every height and either kind
        # of page
        heights = sorted({height for _, _, height in rooms})
        least = _inside(["stageLeast"], [{"name": "stageLeast", "args": [height, wide]} for height in heights for wide in (False, True)])["results"]
        self.assertEqual(least, [view_ui.stage_least(height, wide) for height in heights for wide in (False, True)])
        # every way there is was come to: the horseshoe of broad cards, with the portrait from the least to the largest; a row along
        # the top with the piles; such a row with the piles in the stage; two columns of whole and of compact cards; rows of compact
        # cards; one on each side; one at the left edge
        self.assertEqual({one[0] for one in got}, {view_ui.AROUND, "row", "top", "columns", "sides", "beside"})
        portraits = {one[1] for one in got if one[0] == view_ui.AROUND}
        self.assertEqual((min(portraits), max(portraits)), (view_ui.BROAD_LEAST, view_ui.BROAD_MOST))
        self.assertEqual(sorted({one[1] for one in got if one[0] != view_ui.AROUND}), ["compact", "standard"])
        self.assertEqual({(how, what) for how, what in desktop if how != view_ui.AROUND},
                         {("row", "standard"), ("top", "standard"), ("columns", "standard"), ("columns", "compact"), ("top", "compact"),
                          ("sides", "standard"), ("sides", "compact"), ("beside", "standard"), ("beside", "compact")})
        tops = [(count, side, width) for count in range(0, 13) for side in (114, 146) for width in range(60, 1700, 53)]
        got = _inside(["rowsOf"], [{"name": "rowsOf", "args": list(top)} for top in tops])["results"]
        self.assertEqual(got, [{"rows": rows, "perRow": per_row} for rows, per_row in (view_ui.TableView._rows(*top) for top in tops)])
        self.assertEqual((len(got), got[:1], got[-1]), (806, [{"rows": 0, "perRow": 0}], {"rows": 2, "perRow": 10}))

    def test_on_the_tall_phone_the_seats_stand_on_the_circle_that_runs_from_my_right_hand(self):
        """Where each seat stands on the tall phone's table, by the count of foes (2026-12-18, the user's word: 在我右上方的角色却是最后一个
        结算的，这不符合逆时针结算的顺序): I stand at the bottom left of the table, and the order of play is the circle from my
        right hand, up and over the top to my left -- so the seat nearest my right hand is the first after mine and the one
        before me again stands at my left.  The cells of that circle, one after another, are br, mr, tr, tm, tl, ml, bl; the top
        row holds three, the right column fills from its bottom up and the left one from its top down.  Where the plates are
        whole cards two columns wide (three foes or fewer) the top row holds two and the third stands at the right under them;
        one alone is centred (tc).  The tests have no layout: where a cell is on the table is read off the style sheet with them,
        and looked at in a browser by the probes of the round (``round/phone_layout``)."""
        cells = _inside(["SEAT_CELLS"])["kept"]["SEAT_CELLS"]
        circle = ["br", "mr", "tr", "tm", "tl", "ml", "bl"]
        self.assertEqual(cells, {"1": ["tc"], "2": ["tr", "tl"], "3": ["mr", "tr", "tl"],
                                 "4": ["mr", "tr", "tm", "tl"], "5": ["mr", "tr", "tm", "tl", "ml"],
                                 "6": ["br", "mr", "tr", "tm", "tl", "ml"], "7": circle})
        for count in range(4, 8):          # the circle, each cell in its turn: the lower right from six foes, the left column from five
            filled = {"br": count >= 6, "mr": True, "tr": True, "tm": True, "tl": True, "ml": count >= 5, "bl": count == 7}
            self.assertEqual(cells[str(count)], [cell for cell in circle if filled[cell]])
        style = (SCRIPT.parent / "shark.css").read_text(encoding="utf-8")
        for rule in (                   # where a cell is: in the two columns of the seats' box, and in the flanked grid (rows and columns from 1)
                '.sk-seats > .sk-plate[data-cell="tc"] { grid-area: 1 / 1; }',
                '.sk-seats > .sk-plate[data-cell="tr"] { grid-area: 1 / 2; }',
                '.sk-seats > .sk-plate[data-cell="tl"] { grid-area: 1 / 1; }',
                '.sk-seats > .sk-plate[data-cell="mr"] { grid-area: 2 / 2; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="tl"] { grid-area: 1 / 2 / 2 / 5; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="tm"] { grid-area: 1 / 6 / 2 / 7; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="tr"] { grid-area: 1 / 8 / 2 / 11; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="ml"] { grid-area: 2 / 1 / 3 / 3; align-self: start; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="mr"] { grid-area: 2 / 10 / 3 / 12; align-self: start; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="bl"] { grid-area: 4 / 1 / 5 / 3; align-self: end; }',
                '.sk-table.is-flank .sk-seats > .sk-plate[data-cell="br"] { grid-area: 4 / 10 / 5 / 12; align-self: end; }',
                '.sk-table.is-flank > .sk-hint-line { position: relative; grid-area: 5 / 1 / 6 / 12;',
                'position: relative; grid-area: 2 / 4 / 5 / 9; margin: 0; min-height: 0; min-width: 0;',
                '.sk-table.is-flank[data-foes="4"] .sk-stage { grid-area: 2 / 1 / 5 / 9; }',
                '.sk-table.is-flank[data-foes="4"] .sk-piles { grid-area: 2 / 1 / 5 / 9; }'):
            self.assertIn(rule, style)
        # every plate of the flanked table is exactly the same size (2026-12-19, the user's word: the top row's cards
        # were visibly bigger; 2026-12-20, the user's word: 竖屏时每个角色卡可以宽度和高度更大一点): ONE width, ``--plate``
        # (108 where the phone has the room), and the eleven columns are cut so that the two outer tracks make a side
        # plate and the three tracks of each part of the top row make one of its plates -- (P - s) + g + (s - g) is P --,
        # the stage taking what is between the side plates (2s + P + g); one height for all (128; 84 on a low phone), the
        # rows of the tall phone's own plates, and the equipment in three rows -- the weapon, the armour, the horses
        # splitting the third
        for rule in (
                '--plate: min(108px, calc((100% - 128px) / 2));',
                '--s: calc((100% - 3 * var(--plate) - 2 * var(--sk-gap)) / 2);',
                'grid-template-rows: auto auto minmax(0, 1fr) auto auto;',
                'var(--s) calc(var(--plate) - var(--s)) var(--sk-gap) calc(var(--s) - var(--sk-gap)) var(--sk-gap)\n'
                '            var(--plate) var(--sk-gap) calc(var(--s) - var(--sk-gap)) var(--sk-gap) calc(var(--plate) - var(--s)) var(--s);',
                '.sk-table.is-flank .sk-seats > .sk-plate { width: 100%; height: 128px; }',
                '.sk-table.is-flank .sk-plate .sk-equip:nth-child(1) { grid-area: 1 / 1 / 2 / 3; }',
                '.sk-table.is-flank .sk-plate .sk-equip:nth-child(2) { grid-area: 2 / 1 / 3 / 3; }',
                '.sk-table.is-flank .sk-plate .sk-equip:nth-child(3) { grid-area: 3 / 1; }',
                '.sk-table.is-flank .sk-plate .sk-equip:nth-child(4) { grid-area: 3 / 2; }',
                '.sk-table.is-tight.is-flank .sk-seats > .sk-plate { height: 84px; }',
                '.sk-table.is-tight.is-flank .sk-plate .sk-portrait { height: 20px; }',
                '.sk-table.is-tight.is-flank .sk-plate .sk-equips { grid-auto-rows: 10px; }'):
            self.assertIn(rule, style)
        # what a flanked table needs to be tall (``layoutTable``): the three rows of plates and the line of the hint
        self.assertIn("var needed = flank ? 128 * 3 + 27 :", SCRIPT.read_text(encoding="utf-8"))
        # in landscape the one row reads right to left, its right end being my right (the rule of 2026-12-16)
        self.assertIn("display: flex; flex-wrap: nowrap; justify-content: center; align-items: stretch; gap: 5px;\n"
                      "        direction: rtl; min-width: 0;", style)

    def test_after_a_settlement_that_is_done_the_cards_of_the_stage_stand_half_seen(self):
        """结算完成的牌，在牌桌上淡出为半透明 (2026-12-20, the user's word): after the engine's word that a card's or a skill's
        resolution is over (``result``), after the discard and through the draw, and whenever the person's own play phase is
        waited for, the cards on the stage go half-seen -- by a transition, where anything moves on the page.  The list of
        the kinds is the desktop page's (ui/fx.py, ``SETTLED``): a damage is told in the middle of an exchange, so the cards
        stand whole then.  How the page draws the class and the transition is looked at in a browser (the probes of the
        round); the tests have no layout."""
        kept = _inside(["SETTLED"])["kept"]["SETTLED"]
        self.assertEqual(kept, list(fx_ui.SETTLED))
        self.assertEqual(kept, ["result", "draw", "discard"])
        self.assertEqual((fx_ui.SETTLED_OPACITY, fx_ui.SETTLE_MS), (0.45, 450))
        style = (SCRIPT.parent / "shark.css").read_text(encoding="utf-8")
        for rule in ('.sk-stage .sk-stage-cards .sk-card { transition: opacity var(--sk-settle-ms, 450ms) ease; }',
                     '.sk-stage.is-settled .sk-stage-cards .sk-card { opacity: 0.45; }'):
            self.assertIn(rule, style)
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("SETTLED.indexOf(stage.kind) >= 0 || playing", script)
        self.assertIn("(this.moves() ? this.ms(450) : 0) + 'ms'", script)

    def test_the_settlement_prompts_of_the_two_pages_are_the_same_list(self):
        """过河拆桥、顺手牵羊、寒冰剑的弃置段一击化 (2026-12-22, 2026-12-27): the list of the places that settle at the
        last pick is one list on both pages -- presenter.SETTLEMENT_PROMPTS and the script's own."""
        kept = _inside(["SETTLEMENT_PROMPTS"])["kept"]["SETTLEMENT_PROMPTS"]
        self.assertEqual(kept, list(presenter.SETTLEMENT_PROMPTS))
        self.assertIn("card_choice_area", kept)
        self.assertIn("card_choice_visible_card", kept)

    def test_the_seats_stand_round_the_stage_the_same_way_on_both_pages(self):
        """Where the seats stand on a table that has the room for broad cards (2026-12-20, the user's UI kit: 角色区域使用横向信息卡片):
        round the stage -- some on the top row, some down each side, at the most ``UP_SIDE`` on a side (``horseshoes``: the right side
        never behind the left) -- and which way it is stood is said by the room there is (``around_split`` of ui/table_view.py,
        ``aroundSplit`` here): the way that leaves the largest portrait for every card; where more than one way leaves the same (the
        sizes compared no larger than ``BROAD_MOST`` and in steps of ``BROAD_STEP``), the tall phone's own way (``phone_split``: the
        cells of ``SEAT_CELLS``), then the one whose sides hold as many as each other, then the one with the most on its top row.
        The two pages say the same for every room, on a page tall enough for the wide card as on any other; how it looks is seen in
        pictures of the round."""
        self.assertEqual([view_ui.phone_split(count) for count in range(1, 9)],
                         [(1, 0, 0), (2, 0, 0), (2, 1, 0), (3, 1, 0), (3, 1, 1), (3, 2, 1), (3, 2, 2), (4, 2, 2)])
        self.assertEqual(view_ui.horseshoes(1), [(1, 0, 0)])
        self.assertEqual(view_ui.horseshoes(5), [(5, 0, 0), (4, 1, 0), (3, 1, 1), (3, 2, 0), (2, 2, 1), (1, 2, 2)])
        rooms = [(count, width, height) for count in range(1, 11) for width in range(80, 1800, 61) for height in range(20, 900, 89)]
        got = _inside(["aroundSplit"], [{"name": "aroundSplit", "args": list(room)} for room in rooms])["results"]
        self.assertEqual(len(got), 2900)
        self.assertEqual(got, [list(view_ui.around_split(*room)) for room in rooms])
        # ... and on a page tall enough for the wide card, where the stage under the top row keeps room for that card
        got = _inside(["aroundSplit"], [{"name": "aroundSplit", "args": list(room) + [True]} for room in rooms])["results"]
        self.assertEqual(got, [list(view_ui.around_split(*room, True)) for room in rooms])
        # a table with room for anything (1920 x 1080: 1628 x 754) has the phone's own way, whatever the count and whatever the page;
        # and one that has the room for no other way (996 x 348, the lobby's table at 1366 x 768 with the log shut, where the stage
        # keeps room for the hand's card) has it at every count up to seven -- until the stage kept that room, three in a row up to five
        for tall in (False, True):
            self.assertEqual([view_ui.around_split(count, 1628, 754, tall) for count in range(1, 11)],
                             [view_ui.phone_split(count) for count in range(1, 11)])
        self.assertEqual([view_ui.around_split(count, 996, 348) for count in range(1, 8)], [view_ui.phone_split(count) for count in range(1, 8)])
        # the portrait a table leaves, never more than the largest: the lobby's table (1136 x 772: 880 x 446) has the largest for
        # three and 120 from five on, where the stage keeps room for the hand's card, and -- on a page tall enough for the wide card,
        # where it keeps room for that card -- 150 for three, 126 and 120 from four on; 1366 x 768 (1074 x 442): 176 for five and 124
        # from six, and on a tall page 146 for five; the short page of 1062 x 640 (996 x 348) leaves 86 at every count; a table with
        # room for anything leaves more than the largest, a table that has not the room for the least leaves less than it (and its
        # seats stand as they did before the kit)
        self.assertEqual([view_ui.TableView._choose(count, 1628, 754)[1] for count in range(1, 8)], [view_ui.broad(176)] * 7)
        self.assertEqual([view_ui.TableView._choose(count, 880, 446)[1].across for count in range(1, 8)], [176, 176, 176, 126, 120, 120, 120])
        self.assertEqual([view_ui.TableView._choose(count, 880, 446, True)[1].across for count in range(1, 8)], [150, 150, 150, 126, 120, 120, 120])
        self.assertEqual([view_ui.TableView._choose(count, 1074, 442, True)[1].across for count in range(1, 8)], [146, 146, 146, 146, 146, 124, 124])
        self.assertEqual([view_ui.TableView._choose(count, 1074, 442)[1].across for count in range(1, 8)], [176, 176, 176, 176, 176, 124, 124])
        self.assertEqual([view_ui.TableView._choose(count, 996, 348)[1].across for count in range(1, 8)], [86] * 7)
        self.assertEqual([view_ui.broad_portrait(count, 1628, 754) for count in (1, 4, 7)], [492, 355, 228])
        self.assertGreater(view_ui.broad_portrait(7, 996, 348), view_ui.BROAD_LEAST)
        self.assertLess(view_ui.broad_portrait(7, 590, 243), view_ui.BROAD_LEAST)
        self.assertEqual([list(view_ui.TableView._choose(count, 590, 243)) for count in (1, 4, 7)],
                         [["beside", "standard"], ["columns", "compact"], ["columns", "compact"]])
        # how much of the table the horseshoe leaves the stage under its top row (the user's word of 2026-12-20, 牌桌上的牌 … 大小合适，但
        # 己方手牌中的则明显偏小，和牌桌上的对齐): room for the wide card on a page tall enough for it, else for the hand's own; where
        # either would leave less than the least broad card, room for the middle card, and where even that would, the least a stage is
        # drawn whole -- one number on the two pages, and a table one pixel taller turns from one to the next
        ladder = [(268, False), (297, False), (298, False), (325, False), (326, False), (754, False), (359, True), (360, True), (754, True)]
        self.assertEqual(_inside(["stageLeast"], [{"name": "stageLeast", "args": list(step)} for step in ladder])["results"],
                         [view_ui.stage_least(*step) for step in ladder])
        self.assertEqual([view_ui.stage_least(*step) for step in ladder], [162, 162, 208, 208, 236, 236, 236, 270, 270])

    def test_the_cards_of_the_hand_are_whole_at_the_largest_size_that_fits_and_overlapped_where_none_does(self):
        """The cards of a hand stand side by side, whole, while they fit the room (the user's UI review of 2026-12-11) -- and where they
        do not, they stay at the hand card, one under the next, while each can be read (2026-12-20, the user's word: 己方手牌中的则明显偏小，
        和牌桌上的对齐; until that day the hand went down to 92 or 84 wide, a card smaller than the stage's, and was overlapped at the
        whole one only where none of them fit)."""
        hands = [(count, width) for count in range(0, 25) for width in range(60, 1500, 23)]
        got = _inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": [count, width]} for count, width in hands])["results"]
        self.assertEqual(got, [hand_ui.HandView._measure(count, width)[0] for count, width in hands])
        self.assertEqual((len(got), sorted(set(got))), (1575, ["hand"]))
        # five cards in the hand of the sample at the room the lobby's page has: the hand card at every size of the page -- 80 and 91
        # of each where they do not stand side by side, whole at the widest (until 2026-12-20 "mid", "small" and "hand")
        self.assertEqual([_inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": [5, width]}])["results"][0] for width in (436, 482, 550)],
                         ["hand", "hand", "hand"])
        self.assertEqual([hand_ui.HandView._measure(5, width)[1] for width in (436, 482, 550)], [80.0, 91.5, 104.0])
        # on a phone the hand is a single compact row of 74 x 104 ``phone`` cards (2026-12-13 mobile layout redesign)
        self.assertEqual(_inside(["handSize"], [{"name": "handSize", "page": {"flows": True}, "args": [count, 300]} for count in (1, 9, 20)])["results"],
                         ["phone", "phone", "phone"])

    def test_on_a_phone_the_hand_and_its_loans_stay_on_one_row_with_touch_sized_strips(self):
        """Phone hand layout (2026-12-13; 2026-12-18 the cards a step smaller, 64 x 90): compact cards stand with loaned cards on one single row -- whole and
        centred while all fit, overlapped down to 40 px touch strips when wider, scrolling horizontally inside .sk-hand
        instead of wrapping to a second row when a large hand exceeds the screen width."""
        cases = [
            ([0, 0, 504], {"lefts": [], "reveals": [], "span": 0}),
            ([5, 0, 504], {"lefts": [92, 156, 220, 284, 348], "reveals": [0, 0, 0, 0, 0], "span": 320}),
            ([2, 2, 504], {"lefts": [119, 183, 257, 321], "reveals": [0, 0, 0, 0], "span": 266}),
            ([0, 4, 364], {"lefts": [54, 118, 182, 246], "reveals": [0, 0, 0, 0], "span": 256}),
            ([8, 0, 504], {"lefts": [4, 66, 127, 189, 251, 313, 374, 436], "reveals": [62, 62, 62, 62, 62, 62, 62, 0], "span": 496}),
            ([9, 0, 364], {"lefts": [4, 44, 84, 124, 164, 204, 244, 284, 324], "reveals": [40, 40, 40, 40, 40, 40, 40, 40, 0], "span": 384}),
            ([7, 3, 364], {"lefts": [4, 44, 84, 124, 164, 204, 244, 318, 358, 398], "reveals": [40, 40, 40, 40, 40, 40, 0, 40, 40, 0], "span": 458}),
        ]
        got = _inside(["PHONE_CARD", "phoneHandLayout"],
                      [{"name": "phoneHandLayout", "args": args} for args, _ in cases])
        self.assertEqual(got["kept"]["PHONE_CARD"], [64, 90])
        for (args, want), actual in zip(cases, got["results"]):
            self.assertEqual(actual, want, args)
            for rev in actual["reveals"]:
                if rev:
                    self.assertGreaterEqual(rev, 40, args)

    def test_with_cards_of_mine_on_loan_the_hand_is_measured_as_the_desktop_page_measures_it(self):
        """The last ``kept`` cards of a row are cards of mine on loan (2026-12-12, the user's sixth list): ``handSize`` says the size of
        its cards as ``HandView._measure`` does -- whole side by side at the largest size that fits, the hand card kept, one card under
        the next, as long as it can be read beside the cards on loan (until 2026-12-20 it went down a size then) --, the step of the hand's
        cards in ``layoutHand`` is the desktop's, and ``loanStep``
        how far one of them stands from the next is ``HandView._loan_step``'s, over hands of none to twenty-four cards, at every width
        the hand of a page has, with none to ten on loan."""
        hands = [(count, width, kept) for count in range(0, 25) for width in range(200, 700, 37) for kept in range(0, min(count, 10) + 1)]
        got = _inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": list(hand)} for hand in hands])["results"]
        measured = [hand_ui.HandView._measure(*hand) for hand in hands]
        self.assertEqual((len(got), sorted(set(got))), (3080, ["hand", "mid", "mini", "small"]))
        rows = []
        for (count, width, kept), name, (own, step) in zip(hands, got, measured):
            self.assertEqual(name, own, (count, width, kept))
            card, plain = card_ui.SIZES[name][0], count - kept
            room = width - (kept * card + max(kept - 1, 0) * hand_ui.GAP + (hand_ui.LOAN_GAP if kept else 0))
            apart = card + hand_ui.GAP if plain <= 1 else min(card + hand_ui.GAP, max(hand_ui.LEAST, (room - 2 * hand_ui.SIDE - card) / (plain - 1)))
            self.assertEqual(round(apart, 9), round(step, 9), (count, width, kept))
            rows.append({"name": "loanStep", "args": [kept, width, (plain - 1) * apart + card + hand_ui.LOAN_GAP if plain else 0, card]})
        self.assertEqual([round(step, 9) for step in _inside(["loanStep"], rows)["results"]],
                         [round(hand_ui.HandView._loan_step(*row["args"]), 9) for row in rows])
        # five cards, two of them on loan, in the hands the page has on a desk: the hand card, 48 and 71 of each where they do not
        # stand side by side, whole at the widest -- since 2026-12-19 the cards stand with no air between them, so the whole card fits
        # further up (until 2026-12-20: "hand", "mid", "hand")
        self.assertEqual([_inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": [5, width, 2]}])["results"][0] for width in (436, 482, 550)],
                         ["hand", "hand", "hand"])
        self.assertEqual([hand_ui.HandView._measure(5, width, 2) for width in (436, 482, 550)], [("hand", 48.0), ("hand", 71.0), ("hand", 104.0)])

    def test_on_a_page_tall_enough_the_widest_card_stands_first_among_the_whole_sizes(self):
        """2026-12-20, the user's words (the suit and the rank of a card of the hand were too small to read in the hand; and on the
        preview that afternoon: 牌桌上的牌 … 大小合适，但己方手牌中的则明显偏小，和牌桌上的对齐): on a page at least ``WIDE_LEAST`` (760) tall
        the cards of the hand are the wide card (128 x 180) in a row of ``WIDE_HEIGHT`` -- the stage's card too from that height
        (``stageSize``), so that on a page the cards of the table and those of the hand are one size --: side by side where they fit, and
        where they do not, one under the next at the wide card as long as each shows ``WIDE_READABLE`` of itself (until the afternoon the
        hand then had the size it always had, a card smaller than the stage's, and only from 900 on was wide at all).  Under that height
        the hand keeps its own largest card, the hand card, the same way -- and the table leaves the stage room for the card the hand
        draws (``stageLeast``: ``test_the_seats_stand_round_the_stage_the_same_way_on_both_pages``).  ``handSize`` says what ``HandView._measure`` says, its fourth number the height of the page
        (``HandView._page_height`` there, the page's element here); how tall the row is and how far the next stands under it are the
        desktop's (``row_height``).  How it looks is seen in pictures of the round."""
        kept = _inside(["WIDE", "WIDE_LEAST", "WIDE_HEIGHT", "WIDE_ROW", "WIDE_READABLE"])["kept"]
        self.assertEqual(kept, {"WIDE": hand_ui.WIDE, "WIDE_LEAST": hand_ui.WIDE_LEAST, "WIDE_HEIGHT": hand_ui.WIDE_HEIGHT,
                                "WIDE_ROW": hand_ui.WIDE_HEIGHT + 4, "WIDE_READABLE": hand_ui.WIDE_READABLE})
        self.assertEqual((kept["WIDE"], kept["WIDE_LEAST"], kept["WIDE_HEIGHT"], kept["WIDE_ROW"], kept["WIDE_READABLE"]),
                         ("wide", 760, 210, 214, 37))
        hands = [(count, width, kept, tall) for count in range(0, 25) for width in range(200, 1500, 53) for kept in (0, 2)
                 for tall in (0, 759, 760, 1080)]
        got = _inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": list(hand)} for hand in hands])["results"]
        self.assertEqual(len(got), 25 * 25 * 2 * 4)
        self.assertEqual(got, [hand_ui.HandView._measure(*hand)[0] for hand in hands])
        self.assertEqual(sorted(set(got)), ["hand", "mid", "mini", "small", "wide"])
        # the wide card from 760 on, and there wherever the hand has it at that width (side by side, or one under the next while each
        # card can be read)
        for (count, width, kept, tall), name in zip(hands, got):
            on_tall = hand_ui.HandView._measure(count, width, kept, 760)[0] == "wide"
            self.assertEqual(name == "wide", tall >= 760 and on_tall, (count, width, kept, tall))
        self.assertEqual([_inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": list(hand)}])["results"][0]
                          for hand in ((5, 1230, 0, 759), (5, 1230, 0, 760), (9, 1230, 0, 1080), (10, 1230, 0, 1080), (12, 1230, 0, 1080),
                                       (5, 676, 0, 1080), (6, 676, 0, 1080), (0, 676, 0, 1080), (5, 676, 2, 1080), (3, 300, 5, 1080))],
                         ["hand", "wide", "wide", "wide", "wide", "wide", "wide", "wide", "wide", "mid"])
        # six cards that do not stand side by side at the wide card (666 of room: 1366 x 768 on the desktop) keep it, 105 px of each;
        # cards on loan with a hand that cannot be read at it have the size they always had
        steps = _inside(["handSize"], [{"name": "handSize", "page": {"flows": False}, "args": list(hand)} for hand in ((6, 666, 0, 768), (6, 666, 0, 768))])["results"]
        self.assertEqual(steps, ["wide", "wide"])
        script = SCRIPT.read_text(encoding="utf-8")
        # the page's own height decides, as the height of the page does on the desktop; the row is the wide card's where it stands;
        # the stage's widest card is asked of the same height
        self.assertIn("var size = this.handSize(count, width, kept, this.element.clientHeight);", script)
        self.assertIn("var keep = sizes[0], keepLeast = keep === WIDE ? WIDE_READABLE : HAND_READABLE;", script)
        self.assertIn("if (size !== keep && readableAt(keep, keepLeast)) size = keep;", script)
        self.assertIn("var names = !short && height >= STAGE_WIDE && this.element.clientHeight >= WIDE_LEAST ? ['wide', 'stage', 'mid'] : ['stage', 'mid'];",
                      script)
        # the table asks whether the page is tall enough for the wide card, and leaves the stage room for the card the hand draws
        self.assertIn("var tall = this.element.clientHeight >= WIDE_LEAST;", script)
        self.assertIn("this.choose(count, width, height, tall)", script)
        self.assertIn("aroundSplit(count, width, height, tall)", script)
        self.assertIn("handHeight = wide ? WIDE_HEIGHT : HAND_HEIGHT,", script)
        self.assertIn("rowHeight = wide ? WIDE_ROW : parseFloat(style.getPropertyValue('--sk-hand-row')) || HAND_HEIGHT;", script)

    def test_a_copy_flies_to_a_card_of_the_stage_turned_over_as_it_will_lie(self):
        """A card of the stage turned over (a judgement, ``is-turned``) stands edge-on at the first frame of its turn: measured on the
        window it is a line, and until 2026-12-29 the copy of every such card glided to the corner of the PAGE instead of on to the stage
        and faded there (``scale(NaN)`` in the console at every judgement, on master's page too: seen in a headless browser, by no test --
        the node tests have no layout).  ``boxOf`` reads a turned card off the layout, in whole pixels.  The boxes are what the page
        measured at 844 x 390 in an eight-player game, the first flight of the game (``tmp/probe_web_turn_flight.py`` of the round's
        folder); the copy's frames came out ``translate(392px, 164px) scale(1.000)`` and no animation held NaN to turn 13."""
        lying = [391.71875, 163.90625, 52, 74]                       # the card's box on the window once it lies
        edge_on = [417.71875, 162.23028564453125, 0, 77.3519287109375]   # ... at the first frame of its turn (perspective widens its height)
        laid = [386, 11, 52, 74]                                      # where the stage lays it: offsetLeft, offsetTop, its size
        stage = [6, 153, 832, 95.8125]                                # the box of the stage, the nearest one that is placed
        cards = [{"rect": lying, "names": ["sk-card", "has-face"], "place": laid},      # a card that lies: its box as it is
                 {"rect": [784, 176.8125, 41.08001708984375, 58.46000671386719], "names": ["sk-card", "sk-card--mini", "has-face"],
                  "place": laid},                                                      # the pile's card, scaled by its transform: as it is
                 {"rect": edge_on, "names": ["sk-card", "is-turned"], "place": laid}]  # turned over: where it will lie
        got = _run({"line": "    root.PokeShark.inside = {boxOf: boxOf};", "cards": cards, "stage": stage}, "", BOX_OF)
        self.assertEqual(got, [lying, cards[1]["rect"], [392, 164, 52, 74]])
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("var to = boxOf(target), from = flight.from;", script)     # the one flight that ends on a card of the stage


# ---- a whole game over the link ----------------------------------------------------------------------------------


PLAYER = r"""
'use strict';
var real = globalThis.setTimeout;
globalThis.setTimeout = function (fn) { return real(fn, 0); };   // the page holds its pauses for no time
require(process.argv[2]);
var PokeShark = globalThis.PokeShark;
var tables = 0, done = false, marks = 0, marked = false;
var client = new PokeShark.Client(function (message) { process.stdout.write(JSON.stringify(message) + '\n'); });
client.changed = function () {
    if (!done && client.model && client.model.result !== null) {
        done = true;
        real(function () {
            process.stdout.write(JSON.stringify({done: true, tables: tables, marks: marks, reading: PokeShark.read(client)}) + '\n');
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
        // the marks of identity by hand (2026-12-29): at the person's first play phase the player marks the last seat that can be
        // marked (周瑜, AI2: the one hidden seat that lives to the end) a rebel -- the link sends the model again (``again``)
        if (MARKS && !marked && client.model && client.model.request && client.model.request.kind === 'play' && client.model.request.seat === 'P1') {
            marked = true;
            client.mark(client.model.seats.filter(function (one) { return one.markable; }).pop().id, 'rebel');
            marks += 1;
        }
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

    def over_the_link(self, marks: bool = False):
        """The page in node plays the game of ``FIVE`` over a ``SharkLink`` under 托管: ``(what the page said at the end,
        the link, where its records go, the last model the link sent)``.  ``marks``: the page marks the identities by hand
        (2026-12-29) and marks a seat at its first play phase (``PLAYER``)."""
        room = tempfile.TemporaryDirectory(prefix="shark_whole_")
        self.addCleanup(room.cleanup)
        data = Path(room.name) / "data"
        player = Path(room.name) / "player.js"                 # the page in node: its clock holds nothing
        # the page opens the game with the pool its set-up has on where nothing was kept (宝可梦 since 2026-12-11): this
        # game is 甘宁's, so what it is told to start names the pool of the Three Kingdoms
        player.write_text(PLAYER + "\nvar MARKS = " + json.dumps(marks) + ";\nvar START = "
                          + json.dumps(dict(FIVE, pool="standard", **({"marks": "manual"} if marks else {}))) + ";\n", encoding="utf-8")
        process = subprocess.Popen([_node(), str(player), str(SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, encoding="utf-8")
        watchdog = threading.Timer(120, process.kill)
        watchdog.start()
        sent: list[dict] = []
        try:
            def send(message):
                sent.append(message)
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
        return done, link, data, [message for message in sent if message["kind"] == "table"][-1]["view"]

    def test_the_page_plays_a_whole_game_over_the_link_under_托管_to_the_end_the_desktop_page_comes_to(self):
        done, link, data, _ = self.over_the_link()
        kept = records.read(data)
        self.assertEqual((done["tables"], len(kept), kept[0]["where"]), (212, 1, "standalone"))   # the 军争 deck: a shorter game (2026-12-23)
        self.assertEqual(fingerprint(link.table), fingerprint(played(TableSetup(**FIVE))))
        self.assertEqual(done["reading"]["overlay"], {
            "title": "你输了", "text": "主公和忠臣赢了", "facts": "打了 19 回合" + GAP + "·" + GAP + "种子 20261207",   # the 军争 deck
            "status": "", "tips": {"again": "同样的设置，另起一局", "back": "回到开局的页面，换模式、武将或身份"}})
        # the log to the end: by turns, each under its head (the line that opens a turn is not a line of its own); the last block says the game is over
        # (the 军争 deck, 2026-12-23: the game ends in 19 turns)
        told = [event for event in link.table.events(HUMAN) if event["kind"] == "log"]
        lines = presenter.game_view(link.table, presenter.Theme.load())["log"]
        shown = [line for line in lines if line["kind"] != "turn"]
        self.assertEqual((len(lines), len(told)), (195, 195))
        self.assertEqual((len(done["reading"]["log"]), len(shown), len({line["turn"] for line in shown})), (178, 158, 20))
        self.assertEqual((done["reading"]["bar"]["context"], done["reading"]["top"]["turn"], done["reading"]["top"]["autoOn"]),
                         ("对局结束。", "对局结束", True))
        self.assertEqual(done["reading"]["log"][:4], ["第 0 回合", "· 正式对局已建立，使用160张牌组。", "第 1 回合\u00a0 孙权",
                                                     "→ 孙权使用【青釭剑】（♠6）。"])   # the 军争 deck (2026-12-23)
        self.assertEqual(done["reading"]["log"][-1], "\u25a0 对局结束：主公与忠臣胜利。")   # the 军争 deck


    def test_a_game_in_which_the_page_marks_a_seat_by_hand_is_played_out_to_the_same_end(self):
        """The marks of identity by hand (2026-12-29, the user's word: 标记身份; the way is said with the game since the user's second
        word of that day): the page opens the game saying it marks by hand,
        marks 周瑜 a rebel at the person's first play phase -- the link answers with the model of that moment again (``again``) --,
        and the game is played out to the end the table plays: one message more, the same record, the mark on nobody's account."""
        done, link, data, _ = self.over_the_link(marks=True)
        kept = records.read(data)
        self.assertEqual((done["tables"], done["marks"], len(kept), kept[0]["where"]), (213, 1, 1, "standalone"))    # 212 models and the one again
        self.assertEqual(fingerprint(link.table), fingerprint(played(TableSetup(**FIVE))))
        self.assertEqual((link.marks, "marks" in kept[0]["setup"]), (presenter.RoleMarks("manual", {"AI2": "rebel"}), False))
        reading = done["reading"]
        self.assertEqual((reading["marks"]["mode"], [(seat["id"], seat["role"], seat["roleKind"], seat["markable"]) for seat in reading["seats"]]),
                         ("manual", [("AI4", "内奸", "named", False), ("AI3", "反贼", "named", False), ("AI1", "主公", "named", False),
                                     ("AI2", "反贼", "manual", True)]))
        self.assertEqual([(seat["role"], seat["roleKind"], seat["markable"], seat["mark"]) for seat in reading["seats"] if seat["id"] == "AI2"],
                         [("反贼", "manual", True, {"role": "rebel", "how": "manual", "sure": None})])
        self.assertEqual((reading["me"]["role"], reading["me"]["markable"], reading["overlay"]["title"]), ("反贼", False, "你输了"))

    def test_the_page_follows_a_game_of_the_computer_as_the_tree_has_it_now_to_its_end(self):
        """The test above is the game of the computer of the starting point, pinned line by line (``tests/frozen_ai.py``).
        This one is whatever the computer of ``engine/ai.py`` plays from the same set-up today: the page reads a model at
        every message on the way and comes to the end, where the end laid over the table and the bar say what the last
        model says.  (What the two pages read of a game that is over is compared where the model is one of the samples;
        not here: ``_reading`` refuses a page at the end of a game whose own seat fell -- its plate carries the band of
        the last damage.)"""
        games, untaken = frozen_ai.live_games()
        with games:
            done, link, data, last = self.over_the_link()
            same = played(TableSetup(**FIVE))                # the table's own way of playing it, by the same computer
            kept = records.read(data)
            again = Table.replay(kept[0])                    # the record is played again by the computer that played it
        table = link.table
        result = table.result
        self.assertEqual((result.end_reason, result.turns > 0, table._engine.ai_issues, untaken), ("normal", True, [], []))
        self.assertEqual(fingerprint(table), fingerprint(same))
        self.assertEqual((len(kept), kept[0]["where"]), (1, "standalone"))
        self.assertEqual(fingerprint(again), fingerprint(table))
        end = last["result"]
        reading = done["reading"]
        self.assertEqual((reading["overlay"]["title"], reading["overlay"]["text"], reading["overlay"]["facts"]),
                         (end["title"], end["text"],
                          "打了 " + str(end["turns"]) + " 回合" + GAP + "·" + GAP + "种子 " + str(last["seed"])))
        self.assertEqual((reading["bar"]["context"], reading["top"]["turn"], reading["top"]["autoOn"]),
                         ("对局结束。", "对局结束", True))
        # the log as the page reads it at the end: from the line that opens the game to the block that says it is over --
        # the sign of the kind of the line and the words of the rules
        over = [line for line in last["log"] if line["kind"] == "result"]
        self.assertEqual((len(over), reading["log"][:2], reading["log"][-1]),
                         (1, ["第 0 回合", "· 正式对局已建立，使用160张牌组。"], "■ " + over[0]["text"]))   # the 军争 deck


if __name__ == "__main__":
    unittest.main()

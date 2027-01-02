"""The desktop page, drawn offscreen: what it shows, what a click does, and that a game plays out to its end and is
kept.  Every game comes from a fixed seed, so that every stop is the same each time.  Skipped without PyQt5.

The page is given a dictionary for its settings and a pace without pauses, so that a whole game takes seconds;
what the computer does for the player under 托管 is made just as quick for the test.  One test gives the page
the ``QSettings`` it makes for itself, in a file of the test.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5.QtCore import QEvent, QLineF, QObject, QPoint, QPointF, QRect, QRectF, QSettings, QSize, Qt, QUrl
    from PyQt5.QtGui import QColor, QFont, QFontInfo, QFontMetrics, QImage, QMouseEvent, QPainter, QPixmap, QRawFont
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QAbstractButton, QApplication, QFrame, QLabel, QMenu, QPushButton, QScrollArea, QWidget
except ImportError:                                       # pragma: no cover
    raise unittest.SkipTest("PyQt5 is not installed")

from pokeshark import pacing, presenter, records
from pokeshark.data import cards as card_data
from pokeshark.data import packs as pack_data
from pokeshark.table import PLAY, PROMPT, PRESENT, SPECTATE, Table, TableSetup, fingerprint
from pokeshark.ui import action_bar as bar_ui
from pokeshark.ui import art as art_ui
from pokeshark.ui import theme as theme_ui
from pokeshark.ui import card as card_ui
from pokeshark.ui import fx as fx_ui
from pokeshark.ui import hand as hand_ui
from pokeshark.ui import page as page_module
from pokeshark.ui import panels as panels_ui
from pokeshark.ui import seat as seat_ui
from pokeshark.ui import skills as skills_ui
from pokeshark.ui import table_view as view_ui
from pokeshark.ui import tray as tray_ui
from pokeshark.ui.page import MARGIN, MINIMUM_SIZE, SharkPage

from tests import frozen_ai, sample_views
from tests.test_contention_cards import chain_models
from tests.test_shark_presenter import first_stop, before_faces

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
# the fixed games are of the standard heroes, so each names their pool: a set-up that is told none chooses the first of the
# form (宝可梦 since 2026-12-11), whoever kept what
FIVE = dict(mode="five_player_identity", difficulty="medium", hero="ganning", identity="rebel", pool="standard", seed=BASE_SEED)
DUEL = dict(mode="duel", difficulty="medium", hero="sunquan", identity="", pool="standard", seed=BASE_SEED + 3)
WATCHED = dict(mode="five_player_identity", difficulty="medium", hero="guanyu", identity="", pool="standard", seed=BASE_SEED + 31)
"""the 军争 deck's games end with the seed's seat alive more often (2026-12-23): 20261238 dies in turn 21 with the game going on.
(The hero is named since 2026-12-29: the drawn one asks the pick now, and guanyu is who the seed drew -- the game is the same.)"""
PLAYING = "出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。"
ZHENG = "skill:zhiheng:choose"
"""The action 制衡 is: the button of the skill is clicked, and this is played at once."""
FLASH = "flash:card:diamonds_2_standard_2"
NEGATE = "negate:card:clubs_K_standard_2"   # the 军争 deck changed the FIVE game: the first person ask is the 无懈 window of 孙权's 决斗 (2026-12-23)
WENT_WRONG = "这一步没有走通；详情在日志里。"
"""What a slot of the page says in red when it did not go through (``page.guarded``)."""
APP = None


def setUpModule():
    """The games these tests play are played by the computer of the starting point of the plan of the AI
    (``tests/frozen_ai.py``): what is pinned here is the page, not the computer's play."""
    global APP
    APP = QApplication.instance() or QApplication([])
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


def turn(until, limit: float = 60.0) -> None:
    """Turn the event loop until ``until()`` holds (the page's timer answers by itself); fail after ``limit`` seconds."""
    start = time.monotonic()
    while not until():
        APP.processEvents()
        if time.monotonic() - start > limit:
            raise AssertionError(f"the page did not get there in {limit} seconds")
    APP.processEvents()


def settle() -> None:
    """Turn the event loop until the page has laid out what was just drawn (a wrapped label takes a few turns)."""
    for _ in range(12):
        APP.processEvents()


def words(page: SharkPage) -> list[str]:
    return [label.text() for label in (page.top_bar.lbl_mode, page.top_bar.lbl_turn, page.top_bar.lbl_who)]


def buttons(page: SharkPage) -> list[QPushButton]:
    """The buttons shown on the action bar: the hint over the hand.  The keys that answer are not among them (they
    stand beside the hand since 2026-12-11): ``keys`` reads them."""
    return [button for button in page.action_bar.findChildren(QPushButton) if button.isVisible()]


def plates(page: SharkPage) -> list[tuple]:
    """The cards of the other seats, in the order of play: the seat, its order, its hero, where its card stands, and
    which card it is (``ui.seat.BROAD``, ``ui.seat.STANDARD`` or ``ui.seat.COMPACT``)."""
    return [(plate.seat()["id"], plate.seat()["order"], plate.seat()["hero"]["name"], plate.x(), plate.y(), plate.kind())
            for plate in page.table_view.plates()]


def phases(page: SharkPage) -> list[tuple[str, str]]:
    """The chips of the phases of a turn (the user's UI review of 2026-12-11), in their order: the name of each and how
    it looks -- ``PhaseOn`` is the one the game is in, ``PhaseDone`` one that is over, ``Phase`` one still to come."""
    looks = [label.objectName() for label in page.top_bar.findChildren(QLabel)
             if label.objectName() in ("PhaseOn", "PhaseDone", "Phase")]
    return list(zip(page.top_bar.phase_chips(), looks))


def last_step(page: SharkPage) -> dict:
    return page.table().record["steps"][-1]


def keys(page: SharkPage) -> list[tuple[str, bool]]:
    """The keys that answer, in the order they had on the line under the hand until 2026-12-11 (结束回合, 取消 and the key
    that confirms), with whether each does anything now.  Since then they are one under the other in the box beside the
    hand, from the top the key that confirms, 取消, 结束回合 (``SharkPage.keys``)."""
    box = page.keys
    return [(button.text(), button.isEnabled()) for button in (box.btn_end, box.btn_cancel, box.btn_use, box.btn_skip)
            if button.isVisible()]


def painted(widget, module) -> list[str]:
    """The words the painter of ``widget`` writes, in their order.  A seat, the stage and the piles paint their words
    (there is no label there to read), so the painter is asked: its ``drawText`` is replaced, for one painting, by one
    that writes them down first."""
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


def lines_drawn(widget, module) -> list[tuple[tuple[float, float, float, float], str, int]]:
    """The straight lines the painter of ``widget`` draws, in their order: (x1, y1, x2, y2, the colour of the pen, how
    solid it is) -- asked of the painter as ``painted`` asks for its words."""
    drawn = []

    class Recorder(QPainter):
        def drawLine(self, *args):
            colour = QColor(self.pen().color())
            first, last = (args[0].p1(), args[0].p2()) if isinstance(args[0], QLineF) else args[:2]
            drawn.append(((first.x(), first.y(), last.x(), last.y()), colour.name(), colour.alpha()))
            return super().drawLine(*args)

    picture = QPixmap(widget.size())
    picture.fill()
    with mock.patch.object(module, "QPainter", Recorder):
        widget.render(picture)
    return drawn


def painted_in(widget, module) -> list[tuple[str, str]]:
    """The words the painter of ``widget`` writes, each with the colour it is written in -- asked of the painter as ``painted``
    asks for its words."""
    said = []

    class Recorder(QPainter):
        def drawText(self, *args):
            if isinstance(args[-1], str):
                said.append((args[-1], self.pen().color().name()))
            return super().drawText(*args)

    picture = QPixmap(widget.size())
    picture.fill()
    with mock.patch.object(module, "QPainter", Recorder):
        widget.render(picture)
    return said


def inside(bar, button) -> bool:
    """Whether ``button`` (on the action bar, or in the box of buttons on it) lies whole within the bar."""
    return bar.rect().contains(QRect(button.mapTo(bar, QPoint(0, 0)), button.size()))


CONSOLE = {
    "the console at the bottom of the game": 0,     # its bottom edge and the game's
    "the table over the console": 8,                # the layout's spacing
    "my card at the left of the console": 11,       # the console's margin of 10 and its edge of 1
    "the skills at the right of my card": 10,
    "the hand at the right of the skills": 10,
    "the keys at the right of the console": 11,
    "the hand at the bottom of the console": 1,     # the console's edge
    "the hint over the hand": 4,
    "the hint at the top of the console": 1,        # the console's edge
    "the hint over the hand, from the left": 0,
    "the hint as wide as the hand": 0,
    "the hint as tall as it says it has to be": 0,
    "the skills in the console": 0,                 # 0 when they are in it
    "my card as large as a seat's card": 0,         # 0 when it is
    "the keys as wide as their box": 0,
}
"""What ``the_console`` says of a page, in pixels: how the console stands since the user's UI review of 2026-12-11 -- one bar
under the table with my card, the region of my skills, the hint over my hand and the keys that answer.  The height of the hint
and of a key is the font's, so nothing here is compared to either: the three that stand beside the hand are as high as the
middle of the console (``test_the_play_phase...`` holds that within a pixel)."""


def the_console(page: SharkPage) -> dict:
    """How the console stands: each a distance in pixels, to be compared with ``CONSOLE``."""
    console, mine, skills, bar, hand, box = page.console, page.my_plate, page.skills, page.action_bar, page.hand, page.keys
    return {"the console at the bottom of the game": console.geometry().bottom() - (page.game.height() - 1),
            "the table over the console": console.y() - page.table_view.geometry().bottom() - 1,
            "my card at the left of the console": mine.x(),
            "the skills at the right of my card": skills.x() - mine.geometry().right() - 1,
            "the hand at the right of the skills": hand.x() - skills.geometry().right() - 1,
            "the keys at the right of the console": console.width() - box.geometry().right() - 1,
            "the hand at the bottom of the console": console.height() - hand.geometry().bottom() - 1,
            "the hint over the hand": hand.y() - bar.geometry().bottom() - 1,
            "the hint at the top of the console": bar.y(),
            "the hint over the hand, from the left": bar.x() - hand.x(),
            "the hint as wide as the hand": bar.width() - hand.width(),
            "the hint as tall as it says it has to be": bar.height() - bar.minimumHeight(),
            "the skills in the console": skills.parentWidget() is not console,
            "my card as large as a seat's card": (mine.width(), mine.height()) != (seat_ui.WIDTH, seat_ui.HEIGHT),
            "the keys as wide as their box": box.width() - bar_ui.LEAST_WIDTH}


def the_middle(page: SharkPage) -> list[int]:
    """How far my card, the region of my skills and the keys stand from the middle of the console's height (a half
    pixel at the most: the console is an odd number of pixels tall at times)."""
    console = page.console.height()
    return [2 * widget.y() + widget.height() - console for widget in (page.my_plate, page.skills, page.keys)]


def console_room(page: SharkPage) -> tuple:
    """Where the table stands on the game's part of the page (the top bar, the table, the console and the log): the
    differences between what should meet -- the table's left edge and the game's; its top, a spacing under the top
    bar; its right end, a spacing from the log's; the log's bottom edge and the game's --, all 0."""
    game, view, log = page.game, page.table_view, page.log
    return (view.x(), view.y() - page.top_bar.geometry().bottom() - 1 - 8,
            view.width() - (game.width() - log.width() - 8), log.x() - view.geometry().right() - 1 - 8,
            log.geometry().bottom() - game.height() + 1)


def nothing_chosen(number) -> dict:
    """``page.choice`` as it is with nothing chosen, for the request ``number`` (None when none is waited with)."""
    return dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None, as_kind=None)   # the 军争 deck: the 王牌 kind menu


def needed(label) -> int:
    """What Qt says the words of ``label`` take at the width it has, asked of a label that was never painted: Qt's
    measure of a wrapped label goes short only of a label that was painted, inside a panel that a layout centres."""
    measure = QLabel(label.text())
    measure.setWordWrap(True)
    measure.setFont(label.font())
    height = measure.heightForWidth(label.width())
    measure.deleteLater()
    return height


def room(page: SharkPage) -> QRect:
    """The part of the page inside its margin."""
    return page.rect().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)


_ORDER: list[dict] = []
_BUTTONS: list[dict] = []


def order_model() -> dict:
    """观星排序 in a duel -- its two cards arranged in the tray (2026-12-11; until then its answers were buttons with
    pictures on the line under the hand) -- from a game of a fixed seed.  Made once for a process; the model is given
    out as it is."""
    if not _ORDER:
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="zhugeliang", seed=BASE_SEED + 3), presentation=True,
                      pace=lambda kind: 1)
        theme, transition, after, found = presenter.Theme.load(), table.start(), 0, None
        while found is None:
            model = presenter.game_view(table, theme, after=after)
            after = model["seq"]
            if transition.request.prompt == "guanxing_order":
                found = model
            else:
                transition = table.step(transition.request.id, {"type": "choice", "ids": ["yes"]} if transition.request.prompt == "guanxing"
                                        else table.computer_answer(transition.request))
        _ORDER.append(found)
    return _ORDER[0]


def stopped(setup: dict, prompt: str, where=None) -> tuple[Table, dict]:
    """A table of a game from ``setup`` brought by the computer's answers to its first request of the prompt ``prompt``
    (one that ``where`` accepts), and the model of that stop; the request is waited with there.  An identity left
    empty (as the set-up panel takes it) is the seed's."""
    table = Table(TableSetup(**{key: value for key, value in setup.items() if value != ""}), presentation=True, pace=lambda kind: 1)
    theme, transition, after = presenter.Theme.load(), table.start(), 0
    while transition.request is None or transition.request.prompt != prompt or (
            where is not None and not where(presenter.game_view(table, theme, after=after))):
        if transition.request is None:
            raise AssertionError(f"the game has no stop {prompt}")
        after = presenter.game_view(table, theme, after=after)["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    return table, presenter.game_view(table, theme, after=after)


def tray_shown(page: SharkPage) -> tuple:
    """What the tray of the page shows, as the tests compare it: its layout, its name and what it says; then each zone
    by its id and the name painted at its left, and each of its items -- what it shows (a card as ``card_words`` writes
    it, ``×`` how many cards a hand seen from outside holds, the name of a slot that holds nothing in brackets), the
    name of its slot over it where it has one, and whether it may be clicked, is dim, is chosen and is marked."""
    tray = page.tray
    assert tray.isVisible(), "the tray is away"
    zones = []
    for zone_id, members in tray.zones():
        items = []
        for member in members:
            card = member.face.card() if member.face is not None else None
            thing = card_ui.tooltip_of(card).split("\n")[0] if card is not None else ("×" + str(member.item["count"]) if member.item["count"] else f"[{member.slot_name}]")
            items.append((thing, member.caption, member.may_click, member.dim(), member.chosen(), member.item["mark"]))
        zones.append((zone_id, tray_ui.ZONE_LABELS.get(zone_id, ""), tuple(items)))
    return (tray.view()["layout"], tray.title.text(), tray.message.text(), tuple(zones))


def buttons_model() -> dict:
    """A request made up from 观星排序: its three answers as words alone, buttons on the line under the hand.  A prompt's
    cards are chosen in the tray since 2026-12-11, so no prompt of the game puts picture buttons on the line now; these
    are for the line that needs more than one row.  Made once for a process; the model is given out as it is."""
    if not _BUTTONS:
        order = order_model()
        _BUTTONS.append(dict(order, request=dict(order["request"], options=[dict(option, card=None) for option in order["request"]["options"]])))
    return _BUTTONS[0]


class PageCase(unittest.TestCase):
    """A page on a temporary data directory, with a dictionary for its settings and no pauses."""

    embedded = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.data = Path(self.tmp) / "data"
        # the tests' games are those of the standard heroes unless a test says otherwise: they keep that pool.  A page
        # with nothing kept chooses 宝可梦 (2026-12-11, WildKingdomSetUpTests)
        self.settings = {"pool": "standard"}
        self.page = self.new_page()
        self.show(self.page)
        self.ended = []
        self.page.game_ended.connect(self.ended.append)

    def new_page(self, settings=None, **kwargs) -> SharkPage:
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data,
                         embedded=self.embedded, pace=lambda kind: 1, **kwargs)

    @staticmethod
    def show(page: SharkPage, size=(1240, 820)) -> None:
        page.resize(*size)
        page.show()
        APP.processEvents()

    def tearDown(self):
        for page in self.pages():
            page.shutdown()
            page.close()
            page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pages(self) -> list[SharkPage]:
        return [self.page]

    def start(self, **chosen) -> None:
        """Choose in the widgets of the set-up panel and click 开始对局."""
        setup = dict(FIVE, **chosen)
        panel = self.page.setup_panel
        panel.select({key: setup[key] for key in ("mode", "difficulty", "hero", "identity", "pool") if key in setup})
        panel.seed.setText(str(setup["seed"]) if setup["seed"] is not None else "")
        panel.btn_start.click()

    def request(self) -> dict | None:
        model = self.page.model()
        return model["request"] if model else None

    def kind(self) -> str | None:
        asked = self.request()
        return asked["kind"] if asked else None


class CodexTests(PageCase):
    """The codex (图鉴, 2026-12-17): the key of the set-up opens it, its own key and Escape go back, and it opens where
    it was left.  What the desktop page and the web page read is compared by tests/test_shark_client_js.py; the drawing
    itself is looked at in pictures (ui/codex.py)."""

    def shown(self) -> dict:
        return self.page.codex.shown()

    def test_the_set_up_has_a_key_for_the_codex_and_the_codex_stands_in_its_place(self):
        key = self.page.setup_panel.btn_codex
        self.assertEqual(key.text(), self.page.codex.title())
        self.assertTrue(key.isVisible())
        self.assertFalse(self.page.showing_codex())
        key.click()
        APP.processEvents()
        self.assertTrue(self.page.showing_codex())
        self.assertFalse(self.page.setup_panel.isVisible())
        self.assertTrue(self.page.codex.isVisible())
        self.assertIsNone(self.page.model())                 # no game behind it: nothing can be answered
        # where nothing was kept: the first tab, its first group, the first entry
        self.assertEqual(self.shown(), {"tab": "heroes", "group": "B00", "entry": "xatu"})
        reading = self.page.codex.reading()
        self.assertEqual((reading["name"], reading["head"]), ("预言鸟", "hero"))
        self.assertEqual([fact[0] for fact in reading["facts"]], ["野", "城都", "4 点体力"])     # the region since the pack L00

    def test_its_own_key_and_escape_go_back_to_the_set_up(self):
        self.page.setup_panel.btn_codex.click()
        APP.processEvents()
        self.page.codex.btn_back.click()
        APP.processEvents()
        self.assertTrue(self.page.showing_setup())
        self.page.setup_panel.btn_codex.click()
        APP.processEvents()
        QTest.keyClick(self.page.codex, Qt.Key_Escape)
        APP.processEvents()
        self.assertTrue(self.page.showing_setup())
        # a game begun goes before the codex: its key is not on the page while one is on
        self.start()
        APP.processEvents()
        self.assertFalse(self.page.setup_panel.btn_codex.isVisible())
        self.assertFalse(self.page.showing_codex())
        self.page._show_setup()
        APP.processEvents()
        self.assertTrue(self.page.setup_panel.btn_codex.isVisible())

    def test_the_codex_opens_where_it_was_left(self):
        self.page.setup_panel.btn_codex.click()
        self.page.codex.go_to("cards", "equipment", "crossbow")
        APP.processEvents()
        self.page.codex.btn_back.click()
        APP.processEvents()
        self.page.setup_panel.btn_codex.click()
        APP.processEvents()
        self.assertEqual(self.shown(), {"tab": "cards", "group": "equipment", "entry": "crossbow"})
        reading = self.page.codex.reading()
        self.assertEqual((reading["name"], reading["head"]), ("诸葛连弩", "card"))

    def test_a_way_on_a_line_goes_to_the_entry_it_names(self):
        self.page.setup_panel.btn_codex.click()
        self.page.codex.go_to("how", "how", "heroes")
        APP.processEvents()
        ways = [line[3] for line in self.page.codex.reading()["lines"] if line[3]]
        self.assertTrue(any(way["entry"] == "zhaoyun" for way in ways))
        self.page.codex._followed(QUrl("heroes/standard/zhaoyun"))
        APP.processEvents()
        self.assertEqual(self.shown(), {"tab": "heroes", "group": "standard", "entry": "zhaoyun"})
        self.assertEqual(self.page.codex.reading()["name"], "赵云")

    def test_the_codex_needs_no_more_than_the_page_s_least_size(self):
        self.page.setup_panel.btn_codex.click()
        self.page.resize(900, 560)
        APP.processEvents()
        APP.processEvents()
        self.assertEqual((self.page.minimumWidth(), self.page.minimumHeight()), (900, 560))
        self.assertEqual(self.page.size(), QSize(900, 560))
        panel = self.page.codex.findChild(QFrame, "Panel")
        self.assertLessEqual(panel.geometry().width(), 960)
        self.assertTrue(panel.geometry().right() <= self.page.width())
        # and it stands whole at the room the lobby's main area has, at 1062 x 584 (a window of 1366 x 768)
        self.page.resize(1062, 640)
        APP.processEvents()
        APP.processEvents()
        self.assertTrue(panel.geometry().bottom() <= self.page.height())

    def test_the_lines_of_an_entry_come_from_the_model(self):
        """Every word of the codex is the model's: a page writes none of the game's names itself (the rules of work)."""
        self.page.setup_panel.btn_codex.click()
        self.page.codex.go_to("how", "how", "wins")
        words = self.page.codex.reading()["lines"]
        modes = [line for line in words if line[0] and line[1].endswith(" 人")]      # the mode lines, not the skills under them
        self.assertEqual([line[0] for line in modes[:3]],
                         [mode["name"] for mode in presenter.setup_form(self.page._theme)["modes"]][:3])
        # a name of no card, hero, skill or word of a key is still the theme's own: the codex never says 杀 where the
        # data says it -- the model holds the words, the page reads them
        self.page.codex.go_to("how", "how", "terms")
        terms = {line[0] for line in self.page.codex.reading()["lines"] if line[0]}
        self.assertTrue({"使用", "打出", "判定"} <= terms)



# ---- the set-up -----------------------------------------------------------------------------------------------


class SetUpTests(PageCase):

    def test_the_page_opens_on_the_set_up_and_is_never_smaller_than_its_least_size(self):
        page = self.page
        self.assertTrue(page.showing_setup())
        self.assertFalse(page.in_game())
        self.assertIsNone(page.model())
        self.assertIsNone(page.table())
        self.assertEqual((MINIMUM_SIZE, page.minimumSize()), ((900, 560), QSize(900, 560)))
        page.resize(900, 560)
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        page.resize(700, 500)                           # under its least size the host scrolls
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        need = page.minimumSizeHint()                   # the set-up fits in the least size
        self.assertLessEqual(need.width(), page.width())
        self.assertLessEqual(need.height(), page.height())

    def test_the_set_up_offers_the_modes_the_difficulties_the_heroes_and_the_roles(self):
        panel = self.page.setup_panel
        toggles = [(button.text(), button.property("id"), button.isChecked())
                   for button in panel.findChildren(QPushButton) if button.isCheckable()]
        self.assertEqual(toggles, [("狭路相逢（1v1）", "duel", True), ("斗地主（1地主2农民）", "two_heroes", False),
                                   ("欢乐成双（2v2）", "happy_pair", False), ("擂台（1v1）", "arena", False),
                                   ("尔虞我诈（五人身份）", "five_player_identity", False),
                                   ("群雄逐鹿（八人身份）", "eight_player_identity", False), ("简单", "simple", True),
                                   ("中等", "medium", False), ("困难", "hard", False),
                                   ("初始伙伴", "B00", False), ("探索之旅", "E01", False), ("崭露锋芒", "E02", False),
                                   ("蜕变之路", "E03", False), ("玄机百变", "E04", False), ("奇想无界", "E05", False),
                                   ("七域传说", "L00", False),                       # the thirteen legends (2026-12-24)
                                   ("万象天境", "C01", False),                       # the pack of cards, beside any pool
                                   ("宝可梦", "wild", False), ("三国", "standard", True)])
        # which heroes are drawn from: on the row of the heroes; the packs of the Pokémon ones under it.  (The key 选将
        # stood beside the list until 2026-12-29: the drawn hero asks the pick of heroes now, and no key is kept for it.)
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "", "pool": "standard",
                                          "pick": True})
        self.assertEqual(panel.setup(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "", "pool": "standard",
                                          "seed": None, "pick": True})
        self.assertEqual([(panel.roles.itemText(index), panel.roles.itemData(index)) for index in range(panel.roles.count())],
                         [("随机身份", ""), ("主公", "lord"), ("忠臣", "loyalist"), ("反贼", "rebel"), ("内奸", "turncoat")])
        self.assertEqual(panel.heroes.count(), 26)          # the standard pool (kept by the tests' settings): its 25 and a drawn one
        self.assertEqual((panel.heroes.itemText(0), panel.heroes.itemData(0)), ("随机武将", ""))
        self.assertEqual((panel.heroes.itemText(1), panel.heroes.itemData(1)), ("魏\u3000曹操（4）", "caocao"))
        self.assertEqual(panel.lbl_hero.text(), "随机武将：开局按模式抽候选武将，你和电脑各选一名"
                                                "（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。")
        for mode, camps, note, roles in (("狭路相逢（1v1）", "我方1，电脑1",
                                          "与一名武将一对一单挑，先击败对方者获胜。", False),
                                         ("斗地主（1地主2农民）", "地主1，农民2",
                                          "一名地主与两名农民对战，身份公开；地主打倒两名农民获胜，农民打倒地主获胜。", False),
                                         ("尔虞我诈（五人身份）", "主公1，忠臣1，反贼2，内奸1",
                                          "五人身份局，只有主公的身份公开；主公一方剿灭反贼与内奸，反贼刺杀主公，内奸伺机取胜。", True),
                                         ("群雄逐鹿（八人身份）", "主公1，忠臣2，反贼4，内奸1",
                                          "八人身份局，只有主公的身份公开；主公一方剿灭反贼与内奸，反贼刺杀主公，内奸伺机取胜。", True)):
            [button for button in panel.findChildren(QPushButton) if button.text() == mode][0].setChecked(True)
            self.assertEqual((panel.lbl_camps.text(), panel.lbl_note.text(), panel.roles.isEnabled()),
                             (camps, note, roles))   # the camps first, then the note (2026-12-30)
        panel.heroes.setCurrentIndex(1)
        self.assertTrue(panel.lbl_hero.text().startswith("<div>魏\u3000曹操\u30004 点体力<br/><b>【奸雄】</b>每次受到由牌造成的伤害"))
        self.assertIn("<b>【护驾】</b>主公技，", panel.lbl_hero.text())
        self.assertEqual((panel.btn_start.text(), panel.btn_start.isVisible(), panel.btn_leave.isVisible()),
                         ("开始对局", True, False))

    def test_what_was_chosen_before_is_chosen_again_and_the_seed_is_a_number_or_nothing(self):
        page = self.new_page(settings={"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu",
                                       "identity": "lord", "pool": "standard"})
        self.show(page)
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "hard",
                                                     "hero": "guanyu", "identity": "lord", "pool": "standard", "pick": False})
        panel = self.page.setup_panel
        panel.select(DUEL)
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "medium", "hero": "sunquan", "identity": "",
                                           "pool": "standard", "pick": False})
        panel.seed.setText("20261210")
        self.assertEqual(panel.setup()["seed"], 20261210)
        panel.seed.setText("12x")
        self.assertIsNone(panel.setup()["seed"])
        panel.seed.setText("")
        self.assertIsNone(panel.setup()["seed"])

    def test_what_the_page_shows_keeps_the_margin_from_the_edge_of_the_page(self):
        page = self.page
        for size in ((1136, 716), (1062, 584), (900, 560)):      # the main area of the lobby at 1440 × 900 and at
            page.resize(*size)
            APP.processEvents()
            self.assertEqual(page.setup_panel.geometry(), room(page), size)     # a stack gives a page its whole
            page.present(dict(sample_views.stored()["opening"]))                # rectangle: the margin is not its own
            APP.processEvents()
            self.assertEqual(page.game.geometry(), room(page), size)
            page._show_setup()
            APP.processEvents()

    def test_words_that_wrap_get_the_height_they_need(self):
        """A label whose words wrap is given the height the words take at the width it has, so that nothing runs
        over what stands under it.  Qt's own way with such a label comes out short here (``ui/label.py``)."""
        page, panel = self.page, self.page.setup_panel

        def under(label):
            """Where what the panel's layout puts under ``label`` begins (the same coordinates as the label);
            None when the label is not laid out by the layout of its parent."""
            layout = label.parentWidget().layout()
            index = layout.indexOf(label)
            return layout.itemAt(index + 1).geometry().top() if 0 <= index < layout.count() - 1 else None

        def settle() -> None:
            """Let Qt lay the page out: it takes a few turns of the loop to share a panel's new height out."""
            for _ in range(12):
                APP.processEvents()

        def fits(label, what) -> None:
            settle()
            self.assertGreaterEqual(label.height(), needed(label), what)
            if under(label) is not None:
                self.assertGreaterEqual(under(label), label.y() + label.height(), what)

        panel.heroes.setCurrentIndex(1)                       # 曹操: two skills, one of them long
        fits(panel.lbl_hero, "the words of a hero")
        for index in range(panel.heroes.count()):             # every hero the set-up offers
            panel.heroes.setCurrentIndex(index)
            fits(panel.lbl_hero, panel.heroes.itemText(index))
        for mode in ("duel", "two_heroes", "five_player_identity"):
            [button for button in panel.findChildren(QPushButton) if button.property("id") == mode][0].setChecked(True)
            fits(panel.lbl_camps, f"the camps of {mode}")
            fits(panel.lbl_note, f"the note of {mode}")
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        fits(panel.lbl_warn, "the warning")
        bar = page.action_bar
        for name in ("prompt", "discard", "spectate", "result"):   # the hint over the hand
            page.present(dict(sample_views.stored()[name]))
            APP.processEvents()
            for label in (bar.lbl_hint, bar.lbl_detail):            # the short line, and what is chosen under it
                if not label.isHidden():
                    fits(label, f"the hint of {name}")
        bar.note("这一步不行：" + "这一步为什么不行要说得很长很长，" * 4)
        settle()
        self.assertGreaterEqual(bar.lbl_note.height(), needed(bar.lbl_note), "a long note under the buttons")
        # what is shown lies inside the hint, one under the other -- a label that is hidden takes no room
        shown = [widget for widget in (bar.lbl_hint, bar.lbl_detail, bar.lbl_note, bar.flow_box) if not widget.isHidden()]
        for widget in shown:
            self.assertTrue(bar.rect().contains(widget.geometry()), widget.objectName())
        for over, under in zip(shown, shown[1:]):
            self.assertGreaterEqual(under.y(), over.geometry().bottom() - 1, (over.objectName(), under.objectName()))
        self.assertFalse(bar.flow_box.isVisible())                  # nothing to choose with besides the keys
        self.assertEqual(the_console(page), CONSOLE)                # the hand under the hint, whole in the console
        self.assertLessEqual(max([abs(far) for far in the_middle(page)]), 1)   # a pixel at the most: the console keeps the words' second line whole since 2026-12-31 and the strip's height went even (2027-01-01)
        self.assertTrue(page.console.rect().contains(page.hand.geometry()) and page.console.rect().contains(bar.geometry()))
        self.assertGreater(page.hand.mapTo(page, page.hand.rect().topLeft()).y(), page.table_view.geometry().bottom())   # under the table

    def test_the_words_of_a_hero_kept_from_last_time_are_whole_when_the_page_is_first_shown(self):
        """The words of a hero kept in the settings are set while the page is made, before Qt gives it its style -- and
        a QLabel then asks again to be laid out by ``heightForWidth``, which comes out short (``ui/label.py``): until
        2026-12-15 the words of a kept hero were cut on the set-up at every size (seen in pictures made for the row of
        the packs)."""
        for kept in ({"pool": "standard", "hero": "caocao"}, {"pool": "wild+B00+E03", "hero": "mudsdale"},
                     {"pool": "wild+B00+E01+E02+E03+E04+E05", "hero": "zoroark"}):
            with self.subTest(kept=kept):
                page = self.new_page(settings=dict(kept))
                self.show(page)
                for _ in range(12):                                   # Qt takes a few turns of the loop to share a panel's height
                    APP.processEvents()
                label = page.setup_panel.lbl_hero
                layout = label.parentWidget().layout()
                self.assertTrue(label.text().startswith("<div>"), "the hero kept is chosen")
                self.assertFalse(label.sizePolicy().hasHeightForWidth(), "the label is laid out by its hints")
                self.assertGreaterEqual(label.height(), needed(label), "the words of the hero kept")
                self.assertGreaterEqual(layout.itemAt(layout.indexOf(label) + 1).geometry().top(), label.y() + label.height())
                page.shutdown()
                page.close()
                page.deleteLater()

    def pages(self) -> list[SharkPage]:
        pages = [self.page] + [page for page in APP.topLevelWidgets() if isinstance(page, SharkPage) and page is not self.page]
        return pages


class InTheLobbyTests(PageCase):

    embedded = True

    def test_the_page_leaves_its_title_to_the_host_and_offers_the_way_back(self):
        page, panel = self.page, self.page.setup_panel
        self.assertFalse(page.top_bar.lbl_title.isVisible())
        self.assertTrue(panel.btn_leave.isVisible())
        self.assertEqual(panel.btn_leave.text(), "返回大厅")
        self.assertTrue(panel.isVisible())
        self.assertFalse(page.game.isVisible())
        left = []
        page.leave.connect(lambda: left.append(1))
        panel.btn_leave.click()
        self.assertEqual(left, [1])
        self.assertTrue(page.showing_setup())

    def test_the_page_says_when_a_game_comes_onto_it_and_when_it_leaves(self):
        """``playing`` (the user's sixth list, 2026-12-12, item 4: “PokeShark标题可以像PBE对战一样，进入游戏就不显示了，给游戏画面足够空间”):
        the lobby of the host hides the head of its page while a game is on show, as it does for a battle, and hears of it from
        here.  True when the table comes onto the page -- a game begun from the set-up, or a model put on it --, False when the
        set-up is back; said when it changes and only then.  The end of a game is laid over the table: the table stays."""
        page, made, heard = self.page, sample_views.stored(), []
        page.playing.connect(heard.append)
        self.assertEqual((heard, page.showing_setup()), ([], True))
        page.present(dict(made["opening"]))
        APP.processEvents()
        self.assertEqual((heard, page.showing_setup()), ([True], False))
        page.present(dict(made["result"]))
        APP.processEvents()
        self.assertEqual(heard, [True])                      # a model after a model: nothing changed
        page.top_bar.leave_clicked.emit()                    # what the lobby is asked for (the page itself asks twice)
        APP.processEvents()
        self.assertEqual((heard, page.showing_setup()), ([True, False], True))
        page.overlay.back_clicked.emit()
        APP.processEvents()
        self.assertEqual((heard, page.showing_setup()), ([True, False], True))
        self.start(**DUEL)
        self.assertEqual((heard, page.in_game()), ([True, False, True], True))
        page.top_bar.btn_resign.click()
        page.top_bar.btn_resign.click()
        APP.processEvents()
        # the end of a game is laid over the table and the table stays on the page: the head of the page stays hidden
        self.assertEqual((page.model()["result"]["end_reason"], page.overlay.isVisible(), heard), ("resigned", True, [True, False, True]))
        page.overlay.btn_again.click()                       # 再来一局: another game on the same table
        APP.processEvents()
        self.assertEqual((page.in_game(), page.overlay.isVisible(), heard), (True, False, [True, False, True]))
        page.top_bar.btn_resign.click()
        page.top_bar.btn_resign.click()
        APP.processEvents()
        page.overlay.btn_back.click()                        # the way back to the set-up
        self.assertEqual((page.showing_setup(), heard), (True, [True, False, True, False]))

    def test_a_game_that_ends_in_the_lobby_is_kept_as_one_played_there(self):
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            self.start(**DUEL)
            self.page.top_bar.btn_auto.click()
            turn(lambda: self.page.model()["result"] is not None, limit=120)
        line = json.loads(records.record_file(self.data).read_text(encoding="utf-8"))
        self.assertEqual((line["where"], line["setup"]["mode"]), ("lobby", "duel"))


# ---- a game on the page ----------------------------------------------------------------------------------------


class GameTests(PageCase):

    def start_five(self) -> None:
        self.start()

    def test_a_game_is_started_with_what_was_chosen_and_stops_at_its_first_pause(self):
        page = self.page
        self.start_five()
        self.assertTrue(page.in_game())
        self.assertFalse(page.showing_setup())
        self.assertEqual(page.table().setup, TableSetup(mode="five_player_identity", difficulty="medium", hero="ganning",
                                                        identity="rebel", seed=BASE_SEED))
        # the key of the pick of heroes is kept no more (2026-12-29: the drawn hero asks the pick; no key of its own)
        self.assertEqual(self.settings, {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                         "identity": "rebel", "pool": "standard"})
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 1))
        # the first pause of a game is the cue of its first turn's draw phase (2026-12-18)
        self.assertEqual((page.model()["stage"]["kind"], page.model()["stage"]["text"]), ("draw", "摸了2张牌"))
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 1 回合", "孙权"])     # the phase is a chip since 2026-12-11
        self.assertEqual(phases(page), [("准备", "PhaseDone"), ("判定", "PhaseDone"), ("摸牌", "PhaseOn"), ("出牌", "Phase"),
                                        ("弃牌", "Phase"), ("结束", "Phase")])
        self.assertGreater(page.waiting(), 0)             # the pause of the draw is being held
        turn(lambda: (self.request() or {}).get("id") == 2)   # the pause passes by itself; the next stop is the cue of the 杀
        view = page.table_view
        # the table: under the top bar, beside the log, over the console -- laid out as soon as the model is on the page
        self.assertEqual(console_room(page), (0, 0, 0, 0, 0))
        # ... and on it the other seats as broad cards round the stage (2026-12-20, the user's UI kit: the user's review of
        # 2026-12-11 asked for bigger cards and an open table): the first seat after mine at the foot of the right side -- the
        # order of play reads counter-clockwise on the table, the rule of 2026-12-16 --, the other three spread over the top
        # row; the stage has the rest of the table; the piles stand in its corner.  (Until that day: a row of whole cards
        # along the top, the piles at its left end.)
        self.assertEqual(view.layout_name(), view_ui.AROUND)
        self.assertEqual([(plate.kind(), plate.width(), plate.height(), plate.y()) for plate in view.plates()],
                         [(seat_ui.BROAD, 310, 166, 303)] + [(seat_ui.BROAD, 310, 166, 0)] * 3)       # the card (304 x 160) and its room of 3; a line lower since the console keeps the words' second line (2026-12-31)
        self.assertEqual([plate.spec().across for plate in view.plates()], [148] * 4)
        self.assertEqual([plate.x() for plate in view.plates()], [638, 635, 319, 3])
        self.assertEqual(plates(page), [("AI4", 1, "张飞", 638, 303, seat_ui.BROAD), ("AI3", 2, "大乔", 635, 0, seat_ui.BROAD),
                                        ("AI1", 3, "孙权", 319, 0, seat_ui.BROAD), ("AI2", 4, "周瑜", 3, 0, seat_ui.BROAD)])
        stage, piles = view.stage(), view._piles
        self.assertEqual(stage.geometry(), QRect(0, 174, 630, view.height() - 174))
        self.assertFalse(any(plate.geometry().intersects(stage.geometry()) for plate in view.plates()))
        self.assertEqual((piles.geometry(), piles.parentWidget() is view), (QRect(8, 182, 118, 94), True))
        mine = page.my_plate
        self.assertEqual((mine.seat()["id"], mine.seat()["hero"]["name"], (mine.width(), mine.height()), mine.kind()),
                         ("P1", "甘宁", (seat_ui.WIDTH, seat_ui.HEIGHT), seat_ui.STANDARD))
        self.assertEqual(page.log.text().splitlines(), ["第 0 回合", "· 正式对局已建立，使用160张牌组。", "第 1 回合  孙权",
                                                        "→ 孙权使用【青釭剑】（♠6）。"])     # by turns, each line with its icon (2026-12-11); the 军争 deck
        self.assertEqual((page.log.count(), page.log.level()), (2, 1))     # the lines of the rules, not the heads; 全部
        bar = page.action_bar
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options()),
                         ("孙权　出牌阶段：孙权装备【青釭剑】", "孙权的出牌阶段", "孙权装备【青釭剑】", []))   # the sentence is the hint's tool tip now
        self.assertEqual(bar.lbl_hint.toolTip(), "孙权　出牌阶段：孙权装备【青釭剑】")
        self.assertEqual(the_console(page), CONSOLE)
        self.assertEqual([button.isVisible() for button in (page.keys.btn_end, page.keys.btn_use, page.keys.btn_cancel)], [False] * 3)
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (True, True))
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["桃", "无中生有", "无中生有", "无懈可击"])   # the 军争 deck
        self.assertFalse(any(page.hand.face(card["id"]).clickable() for card in page.model()["hand"]))
        # the card of a seat (the user's review of 2026-12-11): the kingdom, the role, the name and how many cards the seat
        # holds are written; the vigour is a row of dots under the name, in no word, and a slot that holds nothing has the
        # word of the slot in grey (2026-12-12, the user's sixth list; before that nothing: how far the seat is, is nowhere
        # on the card)
        self.assertEqual(painted(mine, seat_ui), ["吴", "反贼", "甘宁", "4", "武器", "防具", "+1 马", "-1 马"])
        self.assertEqual(painted(view.plate("AI1"), seat_ui), ["吴", "主公", "孙权", "5", "武器", "防具", "+1 马", "-1 马"])   # the lord is known; its hand is the fourth word

    def test_the_pauses_pass_by_themselves_up_to_the_first_prompt(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["id"]), (PROMPT, "nullification", 11))   # the 军争 deck (2026-12-23)
        self.assertEqual((bar.context(), bar.hint(), bar.detail()),
                         ("无懈窗口　【决斗】对甘宁的效果。", "无懈窗口", "【决斗】对甘宁的效果。"))
        self.assertEqual((bar.options(), keys(page), page.keys.btn_cancel.toolTip(), page.keys.btn_use.toolTip()),
                         ([], [("取消", True)], "不使用无懈", ""))   # 取消 is the way to decline; 使用 stands where it answers (2026-12-31)
        self.assertEqual([button.isVisible() for button in (page.keys.btn_end, page.keys.btn_skip)], [False, False])
        self.assertEqual([(card["name"], card["option"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._offered)
                          for card in page.model()["hand"]],
                         [("桃", None, False, False), ("无中生有", None, False, False), ("无中生有", None, False, False),
                          ("无懈可击", NEGATE, True, True)])
        self.assertEqual(page.log.count(), 8)   # the cues of the draws say no line the battle level shows
        self.assertEqual(page.top_bar.lbl_turn.text(), "第 2 回合")

    def test_a_prompt_of_one_answer_waits_for_使用_once_the_card_is_clicked(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        label = next(option["label"] for option in self.request()["options"] if option["category"] == "negate")
        face = page.hand.face("card:clubs_K_standard_2")
        other = page.hand.face(next(card["id"] for card in page.model()["hand"] if card["id"] != "card:clubs_K_standard_2"))
        face.clicked.emit("card:clubs_K_standard_2")
        self.assertEqual(self.request()["id"], 11)           # clicked is not answered: 使用 answers
        self.assertEqual((face.y(), face._chosen, other.y(), other._chosen, page.choice.data()),
                         (0, True, 24, False, dict(nothing_chosen(11), chosen=[NEGATE])))     # a chosen card stands 24 over the row

        self.assertEqual((keys(page), page.keys.btn_use.toolTip()), ([("取消", True), ("使用", True)], presenter.in_signs(label)))
        page.keys.btn_use.click()
        self.assertEqual((self.request()["id"], last_step(page), page.log.count()),
                         (12, {"kind": "prompt", "answer": {"type": "choice", "ids": [NEGATE]}}, 9))   # the game goes on to the next prompt
        self.assertEqual((page.choice.cards, page.choice.chosen, page.hand.chosen()), ([], [], []))

    def test_取消_puts_the_choice_back_first_and_then_declines_a_prompt(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        page.hand.face("card:clubs_K_standard_2").clicked.emit("card:clubs_K_standard_2")
        page.keys.btn_cancel.click()
        self.assertEqual((self.request()["id"], page.choice.chosen, page.keys.btn_use.isEnabled()), (11, [], False))
        page.keys.btn_cancel.click()
        self.assertEqual((self.request()["id"], last_step(page)), (12, {"kind": "prompt", "answer": {"type": "choice", "ids": ["pass"]}}))

    def test_shutting_the_page_down_stops_what_answered_by_itself(self):
        page = self.page
        self.start_five()
        self.assertEqual(self.request()["id"], 1)
        page.shutdown()
        for _ in range(300):
            APP.processEvents()
        self.assertEqual((self.request()["id"], page.waiting()), (1, 0))

    def test_a_start_that_cannot_be_is_said_and_a_slot_that_raises_does_not_take_the_process_down(self):
        page, panel = self.page, self.page.setup_panel
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        self.assertEqual((panel.lbl_warn.text(), panel.lbl_warn.isVisible(), page.showing_setup()),
                         ("这样开不了一局：unknown mode: nowhere", True, True))
        self.start(**DUEL)
        theme, page._theme = page._theme, None             # what is drawn from is gone: the slot raises
        with self.assertLogs("pokeshark.ui", level="ERROR"):
            page._take(None)
        page._theme = theme
        self.assertEqual((page.action_bar.lbl_note.text(), page.action_bar.lbl_note.isVisible(), self.request()["id"]),
                         ("这一步没有走通；详情在日志里。", True, 1))


class MarkTests(PageCase):
    """The marks of identity on the desktop page (2026-12-29, the user's words of that day: 新增机制：标记身份（可选自动 或 手动）。如果选自动，那么就
    按照默认的身份判别方式，来自动标记（会随着行为刷新）；如果选手动，则身份标签变为可点击下拉框，玩家可以对任意非明置身份的角色，选择一种身份来标记; then
    1. 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面切换 2. 手动标记，不需要这么大的下拉框，可以用紧凑模式 2x2的小选择框（每个框和
    现在的身份标记一样小），就在身份标记的正下方 四个选项分别为??? 忠臣 反贼 内奸 -- 或者你可以让2x2的左上的选项，正覆盖身份标记框，更加省空间): the
    set-up has no keys for the marks, and the way is the page's own; the key of the settings of the game and its menu, where the way is switched while
    the game is on; the labels of the hidden seats by the automatic way; by hand the square of four boxes a label opens and the mark a box sets; a
    press elsewhere; the end of the game and a seat that falls.  What the two pages read of them is compared by tests/test_shark_client_js.py; the
    drawing itself was looked at in pictures (``tmp/probe_desk_marks2.py`` of the round's folder).  The values are what ``tmp/probe_desk_expect2.py``
    and ``tmp/probe_desk_expect3.py`` of that folder printed, in the game of ``FIVE`` -- P1 甘宁, a rebel; AI1 孙权 the lord, AI2 周瑜 his loyalist,
    AI3 大乔 a rebel and AI4 张飞 the turncoat -- at the person's play phase of its eighth turn (his turns are the third, the eighth, ...), at
    1240 x 820, where every plate is a broad card.  Played on by the computer's answers alone, the person falls in the ninth turn (the page watches
    from then) and 大乔 in the fifteenth.  A size that depends on a font is read off the label itself, never written here."""

    TURN = 8
    WORDS = ("标记", "自动", "手动", "忠臣", "反贼", "内奸")
    """Words no key and no label of the set-up writes any more (the first three were its keys of the marks until the user's second word)."""

    def tearDown(self):
        # nothing of this page stays open over the next test
        self.page.picker.shut()
        popup = QApplication.activePopupWidget()
        if popup is not None:
            popup.hide()
        APP.processEvents()
        super().tearDown()

    def anew(self, kept: dict) -> None:
        """The page gives way to one made with ``kept`` as what it kept (the page writes into that dictionary)."""
        self.page.shutdown()
        self.page.close()
        self.page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.page = self.new_page(settings=kept)
        self.show(self.page)

    def play_on(self, until, limit: float = 90) -> None:
        """Play on -- the person's own stops answered by the computer, as 托管 would -- until ``until(model)`` says so or the game is over."""
        page, start = self.page, time.monotonic()
        while not until(page.model()) and page.model()["result"] is None:
            if presenter.waits_for_person(page.model()):
                page._answer(page.table().computer_answer())
            APP.processEvents()
            if time.monotonic() - start > limit:
                raise AssertionError("the page did not get as far as the test meant")

    def reach(self, turn_number: int) -> None:
        """Play on until the person's play phase of the turn ``turn_number`` or a later one."""
        self.play_on(lambda model: self.kind() == PLAY and model["turn"] >= turn_number)

    def plates(self) -> dict:
        return {plate.seat()["id"]: plate for plate in self.page.table_view.plates() + [self.page.my_plate]}

    def labels(self) -> dict:
        """Of each plate: the look of its label of role, whether the seat can be marked, and the word painted there."""
        return {name: (plate.role_look(), plate.markable(), painted(plate, seat_ui)[1]) for name, plate in self.plates().items()}

    def first_lines(self) -> dict:
        """Of each plate: the first line of its tool tip (its hero, its kingdom and its role or its mark)."""
        return {name: plate.toolTip().split("<br/><br/>")[0] for name, plate in self.plates().items()}

    def seat(self, seat_id: str) -> dict:
        return next(seat for seat in self.page.model()["seats"] if seat["id"] == seat_id)

    def lines(self) -> list[tuple]:
        """The lines of the menu of the settings that have a word: the word, whether checked, the id of their way and whether they can be chosen."""
        return [(action.text(), action.isChecked(), action.data(), action.isEnabled())
                for action in self.page.settings_menu().actions() if action.text()]

    def press_label(self, seat_id: str) -> None:
        QTest.mouseClick(self.table_view_plate(seat_id), Qt.LeftButton, pos=self.table_view_plate(seat_id).role_rect().center())
        APP.processEvents()

    def table_view_plate(self, seat_id: str):
        return self.page.table_view.plate(seat_id)

    def square(self, seat_id: str) -> list[tuple]:
        """Of the picker open for the seat ``seat_id``: the value, the word and whether on of each of its boxes, and where each box stands
        from the top left corner of the label it was opened from."""
        plate = self.table_view_plate(seat_id)
        at = plate.mapToGlobal(plate.role_box().topLeft())
        return [(box.value, box.word(), box.is_on(), box.mapToGlobal(QPoint(0, 0)).x() - at.x(), box.mapToGlobal(QPoint(0, 0)).y() - at.y())
                for box in self.page.picker.boxes()]

    def chose(self, way: str) -> None:
        """Choose the way ``way`` in the menu of the settings as its line does."""
        lines = [action for action in self.page.settings_menu().actions() if action.data() == way]
        self.assertEqual(len(lines), 1)
        lines[0].trigger()
        APP.processEvents()

    def nothing_moved(self, before: tuple) -> bool:
        page = self.page
        return (page._after, len(page.table().record["steps"]), len(page.model()["log"]), page.table().pending.id) == before

    def test_the_set_up_has_no_keys_for_the_marks_and_the_page_keeps_the_way_it_opens_its_games_by(self):
        panel = self.page.setup_panel
        self.assertEqual([button.text() for button in panel.findChildren(QAbstractButton) if button.text() in self.WORDS], [])
        self.assertEqual([label.text() for label in panel.findChildren(QLabel) if "标记" in label.text()], [])
        panel.select({"mode": "five_player_identity"})
        settle()
        self.assertEqual(([button.text() for button in panel.findChildren(QAbstractButton) if button.text() in self.WORDS],
                          "marks" in panel.chosen(), "marks" in panel.setup()), ([], False, False))     # the way is not the game's set-up
        # before a game -- and in a game without hidden identities -- there is nothing to set: the key of the settings is not shown
        key = self.page.top_bar.btn_settings
        self.assertEqual((key.isHidden(), key.text(), key.toolTip(), self.page.settings_menu()), (True, "设置", "这一局的设置", None))
        self.start(mode="duel", hero=None, identity=None)
        settle()
        self.assertEqual((key.isHidden(), self.page.settings_menu(), self.page.marks()), (True, None, presenter.RoleMarks()))
        # where nothing was kept, or a word that is neither way, the game marks by the computer; the way kept is the one it opens by
        for kept, way in (({}, "auto"), ({"marks": "neither"}, "auto"), ({"marks": "auto"}, "auto"), ({"marks": "manual"}, "manual")):
            self.anew({"pool": "standard", **kept})
            self.start()
            self.assertEqual((self.page.marks(), self.page.model()["marks"]["mode"]), (presenter.RoleMarks(way), way))
        self.assertEqual(self.page.table().record["setup"],
                         {key: FIVE[key] for key in ("mode", "difficulty", "hero", "identity", "pool")})      # a record does not carry the way

    def test_by_the_automatic_way_the_labels_mark_the_hidden_seats_with_what_is_believed_and_how_sure(self):
        self.start()
        self.reach(self.TURN)
        page, key, bar = self.page, self.page.top_bar.btn_settings, self.page.top_bar
        self.assertEqual((self.kind(), page.model()["turn"], page.marks(), page.model()["marks"]["mode"]), (PLAY, self.TURN, presenter.RoleMarks(), "auto"))
        self.assertEqual(self.labels(), {"AI4": ("auto", True, "忠臣?"), "AI3": ("auto", True, "反贼?"), "AI1": ("named", False, "主公"),
                                         "AI2": ("auto", True, "忠臣?"), "P1": ("named", False, "反贼")})
        self.assertEqual(self.first_lines(), {"AI4": "<b>张飞</b>　蜀　推测：忠臣 89%", "AI3": "<b>大乔</b>　吴　推测：反贼 84%",
                                              "AI1": "<b>孙权</b>　吴　主公", "AI2": "<b>周瑜</b>　吴　推测：忠臣 55%", "P1": "<b>甘宁</b>　吴　反贼"})
        plates = self.plates()
        self.assertEqual([plates[name].toolTip().split("<br/><br/>")[-1] for name in ("AI4", "AI3", "AI2")],
                         ["电脑的判断：忠臣 89%　内奸 11%　反贼 0%", "电脑的判断：反贼 84%　内奸 15%　忠臣 1%", "电脑的判断：忠臣 55%　内奸 42%　反贼 3%"])
        self.assertEqual(["电脑的判断" in plates[name].toolTip() for name in ("AI1", "P1")], [False, False])
        # the way is switched in the game: the key of the settings stands on the bar between the speed and 认输, and its menu checks 自动
        keys = (bar.btn_log, bar.btn_auto, bar.btn_speed, key, bar.btn_resign, bar.btn_leave)
        self.assertEqual(([item.text() for item in keys], [item.isHidden() for item in keys], key.toolTip()),
                         (["战报", "托管", "1×", "设置", "认输", "离开"], [False] * 6, "这一局的设置"))
        notes = presenter.Theme.load().data["role_marks"]
        self.assertEqual(self.lines(), [("标记身份", False, None, False), ("自动", True, "auto", True), ("手动", False, "manual", True)])
        self.assertEqual([action.toolTip() for action in page.settings_menu().actions() if action.data()], [notes["auto"]["note"], notes["manual"]["note"]])
        # no label opens a picker here, and a click on one is nothing
        self.assertEqual([page.mark_choices(name) for name in ("AI4", "AI3", "AI2", "AI1", "P1", "AI9")], [None] * 6)
        got = []
        page.table_view.role_clicked.connect(got.append)
        self.press_label("AI2")
        self.assertEqual((got, page.picker.isVisible()), ([], False))

    def test_by_hand_the_label_of_a_hidden_seat_opens_four_small_boxes_and_the_box_pressed_marks_the_seat(self):
        self.anew({"pool": "standard", "marks": "manual"})
        self.start()
        self.reach(self.TURN)
        page, picker = self.page, self.page.picker
        hidden = {"AI4": ("unknown", True, "？"), "AI3": ("unknown", True, "？"), "AI1": ("named", False, "主公"),
                  "AI2": ("unknown", True, "？"), "P1": ("named", False, "反贼")}
        self.assertEqual((page.marks(), self.labels(), self.first_lines()["AI2"]), (presenter.RoleMarks("manual"), hidden, "<b>周瑜</b>　吴"))
        self.assertEqual((page.model()["marks"]["title"], page.model()["marks"]["none"]), ("标记身份", "???"))
        roles = [("loyalist", "忠臣", "#5b9bd8", False), ("rebel", "反贼", "#dd6b66", False), ("turncoat", "内奸", "#ad91e9", False)]
        choices = [(None, "???", "", True)] + roles          # the word that clears the mark comes first: it is the one on while nothing marks the seat
        self.assertEqual([page.mark_choices(name) for name in ("AI4", "AI3", "AI2")], [choices] * 3)
        self.assertEqual([page.mark_choices(name) for name in ("AI1", "P1", "AI9")], [None] * 3)     # 任意非明置身份的角色: the rest are not
        self.assertEqual(self.lines(), [("标记身份", False, None, False), ("自动", False, "auto", True), ("手动", True, "manual", True)])
        # a click on the label opens the picker -- the page asks for it --, and is not the click of the game
        plate, got, clicked = self.table_view_plate("AI2"), [], []
        page.table_view.role_clicked.connect(got.append)
        plate.clicked.connect(clicked.append)
        before = (page._after, len(page.table().record["steps"]), len(page.model()["log"]), page.table().pending.id)
        self.press_label("AI2")
        self.assertEqual((got, clicked, self.kind(), page._after, picker.isVisible(), picker.seat(), picker.mirrored(), plate.kind(), APP.activePopupWidget() is picker),
                         (["AI2"], [], PLAY, before[0], True, "AI2", False, "broad", False))      # a window of its own, not a popup of Qt
        # four boxes, each the size of the label; the first LIES OVER the label and the square goes right and down from it -- over the
        # rows of the seat's own card, its name among them: a broad card is no reason to go left --, the rows and the columns 8 px
        # apart: 30 x 22 here, at (0, 0), (38, 0), (0, 30) and (38, 30)
        width, height = plate.role_box().width(), plate.role_box().height()
        self.assertEqual(self.square("AI2"), [(None, "???", True, 0, 0), ("loyalist", "忠臣", False, width + 8, 0),
                                              ("rebel", "反贼", False, 0, height + 8), ("turncoat", "内奸", False, width + 8, height + 8)])
        self.assertEqual({(box.width(), box.height()) for box in picker.boxes()}, {(width, height)})
        # the square goes LEFT only where it would pass the right edge of the table, or its right column would stand over ANOTHER
        # seat's plate: the first box over the label still, the square mirrored from it (not under its own card, nor under the log)
        straight = [(None, "???", True, 0, 0), ("loyalist", "忠臣", False, width + 8, 0),
                    ("rebel", "反贼", False, 0, height + 8), ("turncoat", "内奸", False, width + 8, height + 8)]
        mirrored = [(None, "???", True, 0, 0), ("loyalist", "忠臣", False, -(width + 8), 0),
                    ("rebel", "反贼", False, 0, height + 8), ("turncoat", "内奸", False, -(width + 8), height + 8)]
        other, widget_at = self.table_view_plate("AI4"), QApplication.widgetAt
        for edge, under, goes_left in ((page._table_edge(), widget_at, False), (QRect(0, 0, 10, 10), widget_at, True),
                                       (page._table_edge(), lambda point: other, True), (page._table_edge(), lambda point: plate, False),
                                       (page._table_edge(), lambda point: page.log, False)):
            picker.open_by("AI2", plate, page.mark_choices("AI2"), edge, under)
            APP.processEvents()                                   # the boxes are laid out in their places by the next turn of the loop
            self.assertEqual((picker.isVisible(), picker.mirrored(), self.square("AI2")), (True, goes_left, mirrored if goes_left else straight))
        picker.open_by("AI2", plate, page.mark_choices("AI2"), page._table_edge())      # again as the page opens it
        APP.processEvents()
        # the third box pressed (反贼): the picker shuts, the seat wears the mark, and nothing of the game moved
        QTest.mouseClick(picker.boxes()[2], Qt.LeftButton)
        APP.processEvents()
        plate = self.table_view_plate("AI2")
        self.assertEqual((picker.isVisible(), self.kind(), self.nothing_moved(before)), (False, PLAY, True))
        self.assertEqual((plate.role_look(), plate.markable(), painted(plate, seat_ui)[:3], self.first_lines()["AI2"]),
                         ("manual", True, ["吴", "反贼", "周瑜"], "<b>周瑜</b>　吴　标记：反贼"))
        self.assertEqual((self.seat("AI2")["mark"], page.marks(), page.mark_choices("AI2")),
                         ({"role": "rebel", "name": "反贼", "colour": "#dd6b66", "how": "manual"}, presenter.RoleMarks("manual", {"AI2": "rebel"}),
                          [(None, "???", "", False)] + roles[:1] + [("rebel", "反贼", "#dd6b66", True)] + roles[2:]))
        self.assertEqual([page.mark_choices(name) for name in ("AI4", "AI3")], [choices] * 2)
        # opened again on a seat that wears its mark: the mark is the one on, and every box is the size of the label -- wider now
        self.press_label("AI2")
        plate = self.table_view_plate("AI2")
        self.assertEqual((picker.isVisible(), [(box.value, box.word(), box.is_on()) for box in picker.boxes()]),
                         (True, [(None, "???", False), ("loyalist", "忠臣", False), ("rebel", "反贼", True), ("turncoat", "内奸", False)]))
        self.assertEqual({(box.width(), box.height()) for box in picker.boxes()}, {(plate.role_box().width(), plate.role_box().height())})
        self.assertGreater(plate.role_box().width(), width)
        # the first box pressed (???): the mark is cleared, and the label is a question mark again
        QTest.mouseClick(picker.boxes()[0], Qt.LeftButton)
        APP.processEvents()
        self.assertEqual((picker.isVisible(), self.labels()["AI2"], page.marks(), page.mark_choices("AI2")), (False, hidden["AI2"], presenter.RoleMarks("manual"), choices))
        self.assertEqual(self.nothing_moved(before), True)
        # the second box pressed (忠臣) marks another seat
        self.press_label("AI3")
        QTest.mouseClick(picker.boxes()[1], Qt.LeftButton)
        APP.processEvents()
        self.assertEqual((self.table_view_plate("AI3").role_look(), self.first_lines()["AI3"], dict(page.marks().roles), self.nothing_moved(before)),
                         ("manual", "<b>大乔</b>　吴　标记：忠臣", {"AI3": "loyalist"}, True))
        # a mark on a seat that cannot be marked, or with a word that is no role, is shown nowhere
        page.set_mark("AI1", "rebel")
        page.set_mark("AI4", "bogus")
        self.assertEqual((self.labels(), self.seat("AI4")["mark"]), ({**hidden, "AI3": ("manual", True, "忠臣")}, None))
        self.assertEqual([page.mark_choices(name) for name in ("AI4", "AI2")], [choices] * 2)
        self.assertEqual(page.mark_choices("AI3"), [(None, "???", "", False), ("loyalist", "忠臣", "#5b9bd8", True)] + roles[1:])

    def test_a_press_elsewhere_shuts_the_picker_and_goes_on_and_the_same_label_again_keeps_it_shut(self):
        self.anew({"pool": "standard", "marks": "manual"})
        self.start()
        self.reach(self.TURN)
        page, picker = self.page, self.page.picker
        self.press_label("AI2")
        # a press on a key of the bar shuts the picker, and the key takes it
        log, was_open = page.top_bar.btn_log, page.log.is_open()
        QTest.mouseClick(log, Qt.LeftButton)
        APP.processEvents()
        self.assertEqual((picker.isVisible(), page.log.is_open() == was_open), (False, False))
        log.click()
        APP.processEvents()
        self.assertEqual(page.log.is_open(), was_open)
        # a press on the label the picker was opened by, while it is open, shuts it -- and the same press opens nothing
        plate = self.table_view_plate("AI2")
        self.press_label("AI2")
        self.assertTrue(picker.isVisible())
        self.press_label("AI2")
        APP.processEvents()
        self.assertEqual((picker.isVisible(), picker.shut_by), (False, None))
        self.press_label("AI2")                                   # the next press opens it again
        self.assertEqual(picker.isVisible(), True)
        # another label while it is open: the picker goes to that seat
        self.press_label("AI4")
        self.assertEqual((picker.seat(), picker.isVisible()), ("AI4", True))
        picker.shut()
        APP.processEvents()
        self.assertEqual(picker.isVisible(), False)

    def test_the_way_is_switched_in_the_settings_of_the_game_and_the_marks_set_by_hand_stay_kept(self):
        kept = {"pool": "standard", "marks": "manual"}
        self.anew(kept)
        self.start()
        self.reach(self.TURN)
        page, picker, key = self.page, self.page.picker, self.page.top_bar.btn_settings
        for seat in ("AI4", "AI3"):                               # 反贼 by the third box of the picker
            self.press_label(seat)
            QTest.mouseClick(picker.boxes()[2], Qt.LeftButton)
            APP.processEvents()
        self.assertEqual(dict(page.marks().roles), {"AI4": "rebel", "AI3": "rebel"})
        before = (page._after, len(page.table().record["steps"]), len(page.model()["log"]), page.table().pending.id)
        # the key opens the menu of the settings under itself: the name of the setting over its two lines, the game's way checked
        key.click()
        APP.processEvents()
        menu = QApplication.activePopupWidget()
        self.assertEqual((type(menu).__name__, menu.objectName(), menu.isVisible(), menu.pos().y() == key.mapToGlobal(QPoint(0, key.height())).y() + 4,
                          picker.isVisible()), ("QMenu", "SettingsMenu", True, True, False))
        self.assertEqual(self.lines(), [("标记身份", False, None, False), ("自动", False, "auto", True), ("手动", True, "manual", True)])
        menu.hide()
        APP.processEvents()
        self.assertIsNone(QApplication.activePopupWidget())
        # 自动 chosen: nothing of the game moved, the labels are the computer's, no picker opens -- and the marks set by hand stay kept
        self.chose("auto")
        auto = {"AI4": ("auto", True, "忠臣?"), "AI3": ("auto", True, "反贼?"), "AI1": ("named", False, "主公"),
                "AI2": ("auto", True, "忠臣?"), "P1": ("named", False, "反贼")}
        self.assertEqual((page.model()["marks"]["mode"], page.marks(), self.labels(), kept["marks"], self.nothing_moved(before), self.kind()),
                         ("auto", presenter.RoleMarks("auto", {"AI4": "rebel", "AI3": "rebel"}), auto, "auto", True, PLAY))
        self.assertEqual([page.mark_choices(name) for name in ("AI4", "AI3", "AI2")], [None, None, None])
        self.assertEqual(self.lines(), [("标记身份", False, None, False), ("自动", True, "auto", True), ("手动", False, "manual", True)])
        got = []
        page.table_view.role_clicked.connect(got.append)
        self.press_label("AI2")
        self.assertEqual((got, picker.isVisible()), ([], False))
        # 手动 again: the marks set by hand stand again
        self.chose("manual")
        manual = {"AI4": ("manual", True, "反贼"), "AI3": ("manual", True, "反贼"), "AI1": ("named", False, "主公"),
                  "AI2": ("unknown", True, "？"), "P1": ("named", False, "反贼")}
        self.assertEqual((page.model()["marks"]["mode"], self.labels(), kept["marks"], self.nothing_moved(before), self.kind()), ("manual", manual, "manual", True, PLAY))
        self.assertEqual((page.marks(), page.mark_choices("AI2") is not None, self.lines()[1:]),
                         (presenter.RoleMarks("manual", {"AI4": "rebel", "AI3": "rebel"}), True,
                          [("自动", False, "auto", True), ("手动", True, "manual", True)]))

    def test_the_picker_shuts_and_the_key_goes_at_the_end_of_the_game_and_a_seat_that_falls_is_marked_no_more(self):
        self.anew({"pool": "standard", "marks": "manual"})
        self.start()
        page, picker, key = self.page, self.page.picker, self.page.top_bar.btn_settings
        self.press_label("AI2")
        self.assertEqual((picker.isVisible(), key.isHidden()), (True, False))
        page._answer({"type": "resign"})
        APP.processEvents()
        self.assertEqual((page.model()["result"]["end_reason"], picker.isVisible(), key.isHidden(), page.settings_menu(), page.mark_choices("AI2"),
                          APP.activePopupWidget()), ("resigned", False, True, None, None, None))
        self.assertEqual(self.lines() if page.settings_menu() else None, None)      # nothing to set where the game is over
        # a seat that falls shows its true identity: the mark set by hand is shown no more, is kept all the same, and no picker opens on it
        self.anew({"pool": "standard", "marks": "manual"})
        page = self.page
        self.start()
        for seat in ("AI2", "AI3", "AI4"):
            page.set_mark(seat, "rebel")
        down = lambda model: [seat["id"] for seat in model["seats"] if seat["id"] != "P1" and not seat.get("alive", True)]      # noqa: E731
        self.play_on(lambda model: bool(down(model)))
        self.assertEqual((page.model()["turn"], down(page.model())), (15, ["AI3"]))
        self.assertEqual(self.labels(), {"AI4": ("manual", True, "反贼"), "AI3": ("named", False, "反贼"), "AI1": ("named", False, "主公"),
                                         "AI2": ("manual", True, "反贼"), "P1": ("named", False, "反贼")})
        self.assertEqual((self.first_lines()["AI3"], self.seat("AI3")["mark"], self.seat("AI3")["markable"], page.mark_choices("AI3"), dict(page.marks().roles)),
                         ("<b>大乔</b>　吴　反贼", None, False, None, {"AI2": "rebel", "AI3": "rebel", "AI4": "rebel"}))
        self.assertEqual([page.mark_choices(name) is not None for name in ("AI4", "AI1", "AI2")], [True, False, True])
        # the picker open for the seat that is about to fall shuts when it falls (whether the game goes on after it is no pin of this test:
        # with a pause of a millisecond the end may come in the same turn of the loop)
        self.anew({"pool": "standard", "marks": "manual"})
        page, picker = self.page, self.page.picker
        self.start()
        self.play_on(lambda model: model["turn"] >= 13)
        self.press_label("AI3")
        self.assertEqual((page.model()["turn"], picker.isVisible()), (13, True))
        self.play_on(lambda model: not next(seat for seat in model["seats"] if seat["id"] == "AI3").get("alive", True))
        APP.processEvents()
        self.assertEqual((page.model()["turn"], picker.isVisible()), (15, False))


class PlayTests(PageCase):

    def setUp(self):
        super().setUp()
        self.start(**DUEL)
        turn(lambda: presenter.waits_for_person(self.page.model()))   # the pause of the draw passes first (2026-12-18)

    def test_the_play_phase_offers_the_hand_and_what_the_hero_can_do_and_ends_the_turn(self):
        page, bar = self.page, self.page.action_bar
        self.assertEqual((self.kind(), self.request()["id"], page.model()["turn"]), (PLAY, 11, 2))   # the 军争 deck: the first play of the second turn (2026-12-23)
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options()),
                         (PLAYING, "请选择要使用的手牌或技能", "", []))     # a short line says what to do next (2026-12-11)
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", True, False), ("jiuyuan", "tag", False, False)])
        skill = page.skills.button("zhiheng")
        self.assertEqual((skill.text(), skill.objectName(), skill.isChecked(), skill.isEnabled()), ("制衡", "Skill", False, True))
        self.assertEqual(skill.toolTip(), "【制衡】每个出牌阶段限一次，可弃任意张手牌和／或装备，再摸等量牌；至少须弃一张。\n制衡：选择要弃置的牌")
        self.assertIsNone(page.skills.button("jiuyuan"))                  # 救援 is locked: a tag, there is no button
        self.assertEqual([(card["name"], card["suit"], card["rank"], card["usable"], card["n_actions"], card["option"])
                          for card in page.model()["hand"]],
                         [("兵粮寸断", "spades", "10", True, 1, None), ("五谷丰登", "hearts", "4", True, 1, None),
                          ("火杀", "hearts", "4", True, 1, None), ("乐不思蜀", "hearts", "6", True, 1, None),
                          ("杀", "hearts", "J", True, 1, None), ("火攻", "diamonds", "Q", True, 1, None)])   # the 军争 deck (2026-12-23)
        self.assertTrue(all((page.hand.face(card["id"]).clickable(), not page.hand.face(card["id"])._dim) for card in page.model()["hand"]))
        settle()
        self.assertEqual(keys(page), [("结束回合", True), ("取消", False)])   # 使用 off the line till something is down (2026-12-31)
        self.assertTrue(bar.flow_box.isHidden())                            # nothing to choose beside the sentence
        # the console (``the_console``): my card at its left, the region of my skills beside it -- as high as my card --,
        # the hint over the hand and the keys at the hand's right; the whole as tall as the hand under the hint
        self.assertEqual(the_console(page), CONSOLE)
        self.assertLessEqual(max([abs(far) for far in the_middle(page)]), 1)   # a pixel at the most: the console keeps the words' second line whole since 2026-12-31 and the strip's height went even (2027-01-01)
        self.assertEqual((page.skills.y(), page.skills.width(), page.skills.height()),
                         (page.my_plate.y(), skills_ui.WIDTH, seat_ui.HEIGHT))
        self.assertEqual((page.keys.btn_use.toolTip(), page.keys.btn_cancel.toolTip(), page.keys.btn_skip.isVisible()), ("", "", False))
        self.assertEqual(words(page), ["狭路相逢（1v1）　中等", "第 2 回合", "孙权"])     # a mode without roles: no word for my side (军争)
        self.assertIsNone(page.my_plate.seat()["role_name"])
        self.assertEqual([(plate.seat()["id"], plate.seat()["hero"]["name"], plate.seat()["role_name"], plate.targetable())
                          for plate in page.table_view.plates()], [("AI1", "黄盖", None, False)])
        old = self.request()["id"]
        page.keys.btn_end.click()
        asked = self.request()                         # six cards in hand and a limit of four: two are to be discarded (军争)
        self.assertEqual((asked["kind"], asked["id"], asked["prompt"], asked["min"], asked["max"]), (PROMPT, old + 1, "discard", 2, 2))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "end"}})
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), page.keys.btn_use.text(), keys(page)),
                         ("弃牌阶段　手牌上限4张；当前6张，还需弃置2张。（可以多选：选好以后点「弃置」）", "弃牌阶段",
                          "手牌上限4张；当前6张，还需弃置2张。（可以多选：选好以后点「弃置」）", [], "弃置",
                          [("取消", False)]))   # the key is off till a card is down (2026-12-31)  # the 军争 deck: six cards, two over the limit of four
        self.assertTrue(all(page.hand.face(card["id"]).clickable() and page.hand.face(card["id"])._offered
                            for card in page.model()["hand"]))

    def test_a_card_is_clicked_then_its_seat_then_使用_plays_it(self):
        page, bar = self.page, self.page.action_bar
        card = page.model()["hand"][0]                 # 兵粮寸断: it is for the other seat (the 军争 deck, 2026-12-23)
        face, other = page.hand.face(card["id"]), page.table_view.plate("AI1")
        rest = page.model()["hand"][1:]
        self.assertEqual((face.y(), face._chosen, face.clickable(), other.targetable()), (24, False, True, False))
        face.clicked.emit(card["id"])
        self.assertEqual((face.y(), face._chosen, sorted({page.hand.face(item["id"]).y() for item in rest}),
                          [page.hand.face(item["id"])._chosen for item in rest]), (0, True, [24], [False] * 5))
        self.assertEqual((page.choice.data(), bar.context(), bar.hint(), bar.detail(), bar.options(), keys(page)),
                         (dict(nothing_chosen(11), cards=[card["id"]]), "已选【兵粮寸断】：点要指定的角色", "请选择【兵粮寸断】的目标", "点要指定的角色",
                          [], [("结束回合", True), ("取消", True)]))
        self.assertEqual((other.targetable(), other.targeted(), page.my_plate.targetable()), (True, False, False))
        other.clicked.emit("AI1")
        self.assertEqual((page.choice.targets, other.targetable(), other.targeted()), (["AI1"], True, True))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), page.keys.btn_use.isEnabled(), page.keys.btn_use.toolTip()),
                         ("已选【兵粮寸断】→ 黄盖", "已选【兵粮寸断】→ 黄盖", "点「使用」，或换一名角色", True, "使用【兵粮寸断】　→ 黄盖"))
        other.clicked.emit("AI1")                      # clicked again: it is let go, and 使用 waits again
        self.assertEqual((page.choice.targets, other.targeted(), page.keys.btn_use.isEnabled(), bar.hint(), bar.detail()),
                         ([], False, False, "请选择【兵粮寸断】的目标", "点要指定的角色"))
        other.clicked.emit("AI1")
        page.keys.btn_use.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 12))   # the answer was id 11's: the next stop is the 兵粮寸断's own
        self.assertEqual(page.table().record["steps"], [{"kind": "play", "answer": {"type": "action", "id": "play:bingliang:card:spades_10_contention_1:AI1"}}])
        self.assertEqual((page.choice.data(), other.targetable(), page.hand.face(page.model()["hand"][0]["id"]).y() if page.model()["hand"] else None),
                         (nothing_chosen(None), False, 24 if page.model()["hand"] else None))

    def test_choosing_the_card_again_or_取消_takes_the_choice_back(self):
        page, bar = self.page, self.page.action_bar
        card = page.model()["hand"][0]                 # 兵粮寸断: it asks for a seat (the 军争 deck deals no equipment, 2026-12-23)
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual((bar.options(), page.keys.btn_cancel.isEnabled(), bar.context(), bar.hint(), bar.detail(),
                          page.keys.btn_use.isEnabled(), page.keys.btn_use.toolTip()),
                         ([], True, "已选【兵粮寸断】：点要指定的角色", "请选择【兵粮寸断】的目标", "点要指定的角色", False, ""))   # the tip says what is chosen, and the seat is still to come
        self.assertEqual([plate.targetable() for plate in page.table_view.plates()], [True])   # the 军争 deck: the card names a seat
        lines = page.log.count()                       # the model is drawn again; its lines are in the log already
        self.assertGreater(lines, 0)
        page.keys.btn_cancel.click()
        self.assertEqual((bar.options(), keys(page), bar.context(), bar.hint(), page.choice.data(), page.log.count()),
                         ([], [("结束回合", True), ("取消", False)], PLAYING, "请选择要使用的手牌或技能", nothing_chosen(11), lines))
        page.hand.face(card["id"]).clicked.emit(card["id"])
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual((page.choice.cards, page.hand.face(card["id"]).y(), page.keys.btn_use.isEnabled(), bar.hint(), bar.detail()),
                         ([], 24, False, "请选择要使用的手牌或技能", ""))

    def test_制衡_is_played_at_once_and_its_prompt_keeps_the_cards_down_until_弃置(self):
        page, bar = self.page, self.page.action_bar
        page.skills.button("zhiheng").click()
        APP.processEvents()
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["min"], asked["max"], asked["id"]), (PROMPT, "zhiheng_cards", 1, 6, 12))   # the 军争 deck
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", False, True), ("jiuyuan", "tag", False, False)])   # its own prompt: lit, nothing to click
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "action", "id": ZHENG}})
        self.assertEqual((bar.context(), bar.options(), page.keys.btn_use.text(), keys(page)),
                         ("制衡　选择一张或多张手牌与／或装备弃置。（可以多选：选好以后点「弃置」）", [], "弃置",
                          [("取消", False)]))   # the key is off till a card is down (2026-12-31)
        fire_attack, bingliang, sha_fire = "card:diamonds_Q_contention_1", "card:spades_10_contention_1", "card:hearts_4_contention_1"   # the 军争 deck
        labels = {option["card"]["id"]: option["id"] for option in asked["options"]}
        page.hand.face(fire_attack).clicked.emit(fire_attack)
        self.assertEqual((page.choice.chosen, page.hand.chosen(), keys(page)), ([labels[fire_attack]], [fire_attack], [("取消", True), ("弃置", True)]))
        page.hand.face(bingliang).clicked.emit(bingliang)
        self.assertEqual(page.choice.chosen, [labels[fire_attack], labels[bingliang]])
        page.hand.face(fire_attack).clicked.emit(fire_attack)
        self.assertEqual(page.choice.chosen, [labels[bingliang]])
        page.hand.face(sha_fire).clicked.emit(sha_fire)
        self.assertEqual((page.choice.chosen, page.hand.chosen()), ([labels[bingliang], labels[sha_fire]], [bingliang, sha_fire]))
        page.keys.btn_cancel.click()
        self.assertEqual((page.choice.chosen, page.hand.chosen(), page.keys.btn_use.isEnabled(), self.request()["id"]), ([], [], False, 12))
        page.keys.btn_use.click()
        self.assertEqual(self.request()["id"], 12)           # nothing down: nothing is answered
        page.hand.face(fire_attack).clicked.emit(fire_attack)
        page.hand.face(sha_fire).clicked.emit(sha_fire)
        self.assertEqual((sorted(page.hand.chosen()), page.keys.btn_use.toolTip()), ([fire_attack, sha_fire],
                         "；".join(presenter.in_signs(option["label"]) for option in asked["options"]
                                   if option["id"] in (labels[fire_attack], labels[sha_fire]))))
        page.keys.btn_use.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PLAY, 13))
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": [labels[fire_attack], labels[sha_fire]]}})
        self.assertEqual([(card["name"], card["usable"]) for card in page.model()["hand"]],
                         [("兵粮寸断", True), ("杀", True), ("五谷丰登", True), ("乐不思蜀", True), ("杀", True), ("杀", True)])   # the 军争 deck: two thrown away, two drawn
        self.assertEqual(page.hand.chosen(), [])

# ---- a card of the hand dragged to where it is used ------------------------------------------------------------------


class DragTests(PageCase):
    """A card of the hand dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用): the mouse pressed on a card of
    the hand, gone on with its button down, let go over the card of a seat or over the stage -- the events ``CardFace`` hears, sent to
    it as Qt sends them (it keeps the mouse with the widget the press came to).  The game is ``PlayTests``'s and what is held is what
    ``tmp/probe_desk_drag_expect.py`` of the round's folder printed.  The rules are the presenter's (``DragTests`` of
    ``tests/test_shark_presenter.py``); what the page adds is where the copy of the card stands -- beside the card of the seat it is
    over, which is then seen whole --, what the seats and the stage say, and the glide of the copy where the page moves."""

    HARVEST, BINGLIANG, KILL = "card:hearts_4_standard_2", "card:spades_10_contention_1", "card:hearts_J_standard_1"
    KILL_AT = {"kind": "play", "answer": {"type": "action", "id": "play:kill:card:hearts_J_standard_1:AI1"}}
    QUIET = (["", ""], ("", ""))            # the two cards of seats and the stage: nothing said of a drag

    def setUp(self):
        super().setUp()
        self.start(**DUEL)
        turn(lambda: presenter.waits_for_person(self.page.model()))

    def mouse(self, kind, face, where, button, buttons):
        """The mouse does ``kind`` at ``where`` (the pixels of the screen) on the card ``face``, its button and the buttons down as given."""
        APP.sendEvent(face, QMouseEvent(kind, QPointF(face.mapFromGlobal(where)), QPointF(where.x(), where.y()), button, buttons, Qt.NoModifier))
        settle()

    def hold(self, card_id):
        """The mouse goes down on the card ``card_id`` of the hand and goes on two pixels -- under the distance a drag begins at: the
        card's face and where the mouse went down."""
        face = self.page.hand.face(card_id)
        start = face.mapToGlobal(face.rect().center())
        self.mouse(QEvent.MouseButtonPress, face, start, Qt.LeftButton, Qt.LeftButton)
        self.mouse(QEvent.MouseMove, face, start + QPoint(2, 1), Qt.NoButton, Qt.LeftButton)
        return face, start

    def carry(self, face, again, end, most=6):
        """The mouse, its button down on the card ``face``, goes from ``again`` to ``end`` in ``most`` steps."""
        for step in range(1, most + 1):
            self.mouse(QEvent.MouseMove, face, QPoint(again.x() + (end.x() - again.x()) * step // most,
                                                      again.y() + (end.y() - again.y()) * step // most), Qt.NoButton, Qt.LeftButton)

    def let_go(self, face, where):
        self.mouse(QEvent.MouseButtonRelease, face, where, Qt.LeftButton, Qt.NoButton)

    def said(self):
        """What the seats and the stage say of a drag now: 黄盖's card's word and mine, and the stage's with its line."""
        return ([plate.drop() for plate in (*self.page.table_view.plates(), self.page.my_plate)],
                (self.page.table_view.stage().drop(), self.page.table_view.stage().words()))

    def over(self, face, again, place):
        """The card ``face`` is carried from ``again`` to the middle of ``place`` (``SharkPage.drag_point``): where the mouse is now."""
        point = self.page.drag_point(place)
        self.carry(face, again, point)
        return point

    def nowhere(self):
        """A point of the page where nothing takes a card: the top bar, over the turn."""
        return self.page.mapToGlobal(QPoint(self.page.width() // 2, 8))

    def stands_beside(self, place, point):
        """The copy of the dragged card stands beside the card of the seat ``place`` (never over it), inside the page, and nowhere else
        than where ``copy_at`` says for where the mouse is."""
        page, drag = self.page, self.page.drag()
        card = page._plate_of(place)
        card = QRect(card.mapTo(page, QPoint(0, 0)), card.size())
        self.assertEqual(drag.ghost.geometry(), QRect(page.copy_at(point, place), drag.ghost.size()))
        self.assertEqual((drag.ghost.geometry().intersects(card), page.rect().contains(drag.ghost.geometry())), (False, True))

    def test_a_trick_that_is_for_everybody_is_used_at_the_click(self):
        """五谷丰登 names every seat it is for by rule: the click uses it (2026-12-31, the user's word: 它默认就是全体
        目标，不应该需要手动选择) -- until 2026-12-25 the click chose it and 使用 sent it, as for every other card."""
        page, bar = self.page, self.page.action_bar
        page.hand.face(self.HARVEST).clicked.emit(self.HARVEST)
        settle()
        self.assertEqual(page.table().record["steps"],
                         [{"kind": "play", "answer": {"type": "action", "id": "play:harvest:card:hearts_4_standard_2"}}])
        turn(lambda: presenter.waits_for_person(self.page.model()))
        self.assertEqual((self.kind(), keys(page)), (PROMPT, [("取消", False)]))    # the trick asks whom it is for

    def test_a_card_dropped_on_the_card_of_a_seat_is_used_there_and_the_copy_stands_beside_that_card(self):
        """杀 is for 黄盖's card.  On the way the seat that takes it is outlined; over that card the card goes half-seen (虚化) and the copy
        of the 杀 stands beside it, never over it; let go there, it is used at once -- the answer the click on the card, the click on the
        seat and 使用 would have given.  Over the stage, which takes a 杀 nowhere, nothing is let go and the stage says nothing."""
        page = self.page
        face, start = self.hold(self.KILL)
        self.assertEqual((page.drag(), self.said(), face.dragging()), (None, self.QUIET, False))      # under the distance: no drag
        middle = self.over(face, start, presenter.TABLE)
        self.assertEqual((page.drag().card_id, page.drag().over, self.said(), face.dragging()),
                         (self.KILL, presenter.TABLE, (["can", ""], ("", "")), True))
        self.assertEqual((page.copy_at(middle, presenter.TABLE), page._drop_words.isVisible()),
                         (page.mapFromGlobal(middle) - page.drag().hold, False))             # the copy under the mouse; no line yet
        point = self.over(face, middle, "AI1")
        self.assertEqual((page.drag().card_id, page.drag().over, self.said()),
                         (self.KILL, "AI1", (["over", ""], ("", ""))))
        self.assertEqual((page.choice.data(), page.table().record["steps"]), (nothing_chosen(11), []))     # let go nowhere yet
        self.stands_beside("AI1", point)
        self.assertEqual((page._drop_words.isVisible(), page._drop_words.words()), (False, ""))
        self.let_go(face, point)
        self.assertEqual((page.drag(), self.said(), face.dragging(), page.table().record["steps"]),
                         (None, self.QUIET, False, [self.KILL_AT]))

    def test_let_go_where_the_card_is_not_used_nothing_happens_and_what_was_chosen_stands(self):
        """Over the person's own card -- which does not take a 杀 -- it is washed in light red and wears the sign that says no (``no``), and
        the copy stands beside it; let go there nothing is answered.  Over the stage, which takes a 杀 nowhere, and over the log likewise:
        the drag is given up.  A card down by a click before (兵粮寸断) stands through it all."""
        page = self.page
        page.hand.face(self.BINGLIANG).clicked.emit(self.BINGLIANG)
        settle()
        before = (dict(nothing_chosen(11), cards=[self.BINGLIANG]), "请选择【兵粮寸断】的目标", [], 11)    # choice, hint, steps, request
        for place, said in (("P1", (["can", "no"], ("", ""))), (presenter.TABLE, (["can", ""], ("", ""))), (None, (["can", ""], ("", "")))):
            face, start = self.hold(self.KILL)
            point = self.over(face, start, place) if place is not None else self.nowhere()
            if place is None:
                self.carry(face, start, point)
            self.assertEqual((page.drag().over, self.said()), (place, said), place)
            if place == "P1":
                self.stands_beside("P1", point)
            self.let_go(face, point)
            self.assertEqual((page.drag(), self.said(), page.choice.data(), page.action_bar.hint(), page.table().record["steps"],
                              self.request()["id"]), (None, self.QUIET, *before), place)

    def test_a_card_that_names_no_seat_is_used_let_go_on_the_stage(self):
        """五谷丰登 is for everybody: carried over the stage, the stage is outlined and lit and says 松开 and what letting it go does, in a
        pill over the top of the outline; let go there it is used."""
        page, stage = self.page, self.page.table_view.stage()
        face, start = self.hold(self.HARVEST)
        point = self.over(face, start, presenter.TABLE)
        self.assertEqual((page.drag().card_id, page.drag().over, self.said()),
                         (self.HARVEST, presenter.TABLE, (["", ""], ("over", "松开：使用【五谷丰登】"))))
        words = page._drop_words
        zone = QRect(stage.mapTo(page, QPoint(0, 0)), stage.size())            # the stage, in the pixels of the page
        drop = QRect(stage.mapTo(page, stage.drop_zone().topLeft()), stage.drop_zone().size())   # its outline: clear of the piles
        self.assertEqual((words.isVisible(), words.words(), zone.contains(words.geometry()), drop.contains(words.geometry())),
                         (True, "松开：使用【五谷丰登】", True, True))
        self.assertLessEqual(abs(words.geometry().center().x() - drop.center().x()), 1)      # over the middle of the outline
        self.assertLess(words.geometry().bottom(), drop.center().y())                       # over the top of it
        self.assertEqual((page.choice.data(), page.table().record["steps"]), (nothing_chosen(11), []))
        self.let_go(face, point)
        self.assertEqual((page.drag(), self.said(), words.isVisible(), page.table().record["steps"]),
                         (None, self.QUIET, False,
                          [{"kind": "play", "answer": {"type": "action", "id": "play:harvest:card:hearts_4_standard_2"}}]))
        turn(lambda: presenter.waits_for_person(self.page.model()))
        self.assertEqual((self.kind(), keys(page)), (PROMPT, [("取消", False)]))   # the key is off till an answer is down (2026-12-31)

    def test_a_card_that_is_for_a_seat_is_let_go_on_the_stage_nowhere(self):
        """兵粮寸断 names a seat: over the stage the seat that takes it is outlined and the stage says nothing; let go there nothing is
        answered and the card stays in the hand."""
        page = self.page
        face, start = self.hold(self.BINGLIANG)
        point = self.over(face, start, presenter.TABLE)
        self.assertEqual((page.drag().over, self.said(), page._drop_words.isVisible()), (presenter.TABLE, (["can", ""], ("", "")), False))
        self.let_go(face, point)
        self.assertEqual((page.drag(), self.said(), page.table().record["steps"], page.choice.data(),
                          [card["name"] for card in page.model()["hand"]][:1]),
                         (None, self.QUIET, [], nothing_chosen(11), ["兵粮寸断"]))

    def test_a_press_and_a_release_without_going_on_is_a_click(self):
        page = self.page
        face = page.hand.face(self.KILL)
        start = face.mapToGlobal(face.rect().center())
        self.mouse(QEvent.MouseButtonPress, face, start, Qt.LeftButton, Qt.LeftButton)
        self.let_go(face, start)
        self.assertEqual((page.drag(), page.choice.data(), page.action_bar.hint(), page.table().record["steps"]),
                         (None, dict(nothing_chosen(11), cards=[self.KILL]), "请选择【杀】的目标", []))

    def test_nothing_is_dragged_while_a_prompt_is_waited_with(self):
        """The discard: the cards of the hand answer it by the click; gone on with the button down nothing is dragged, and let go over the
        other seat's card nothing is chosen."""
        page = self.page
        page.keys.btn_end.click()
        turn(lambda: presenter.waits_for_person(self.page.model()))
        self.assertEqual((self.kind(), keys(page)), (PROMPT, [("取消", False)]))   # the key is off till a card is down (2026-12-31)
        ended = [{"kind": "play", "answer": {"type": "end"}}]
        face, start = self.hold(self.KILL)
        point = self.over(face, start, "AI1")
        self.assertEqual((page.drag(), self.said(), page.choice.data(), page.table().record["steps"]),
                         (None, self.QUIET, nothing_chosen(12), ended))
        self.let_go(face, point)
        self.assertEqual((page.drag(), self.said(), page.choice.data(), page.table().record["steps"]),
                         (None, self.QUIET, nothing_chosen(12), ended))

    def test_a_response_is_played_by_a_drag_to_the_stage_and_a_cost_is_not_dragged(self):
        """2026-12-26, the user's word: 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能。拖到牌桌松开即为打出.
        The page is shown a real stop (the frozen computer): a window of 闪响应 with a 闪 of the hand that answers it, no
        game behind it -- the answer the page gives is taken by a stand-in (``_answer``, as the readings' tests take theirs).
        The 闪 carried to the middle of the stage says over the stage what letting it go does, and let go there it is
        打出: the answer is what the click way answers.  The 火杀 of the same hand does not answer: pressed and carried, no
        drag begins.  Let go nowhere after, the drag is given up and nothing more is answered."""
        setup = dict(mode="five_player_identity", difficulty="medium", seed=20261211, identity="loyalist")
        model = first_stop(setup, PROMPT, None, lambda m: any(
            (p.get("option") or "").startswith("flash:") for p in m["hand"]))
        flash = next(piece["id"] for piece in model["hand"] if (piece.get("option") or "").startswith("flash:"))
        other = next(piece["id"] for piece in model["hand"] if piece["id"] != flash)
        page = self.page
        seen = []
        with mock.patch.object(page, "_answer", side_effect=lambda answer, **flags: seen.append(dict(answer)) or True):
            page.present(model)
            settle()
            self.assertEqual(page.choice.data()["asked"], model["request"]["id"])
            # the 火杀: it does not answer the window -- pressed and carried to the stage, no drag begins
            face, start = self.hold(other)
            point = self.over(face, start, presenter.TABLE)
            self.assertEqual((page.drag(), self.said()), (None, ([""] * len(model["seats"]), ("", ""))))
            self.let_go(face, point)
            self.assertEqual((page.drag(), seen), (None, []))
            # the 闪 over the stage: the stage says what letting it go does, the words over the copy the same
            face, start = self.hold(flash)
            point = self.over(face, start, presenter.TABLE)
            self.assertEqual((page.drag().card_id, page.drag().over), (flash, presenter.TABLE))
            self.assertEqual(self.said()[1], ("over", "松开：打出【闪】（♥J）"))
            words = page._drop_words
            self.assertEqual((words.isVisible(), words.words()), (True, "松开：打出【闪】（♥J）"))
            self.assertTrue(page.rect().contains(page.drag().ghost.geometry()))
            self.let_go(face, point)
            answer = {"type": "choice", "ids": ["flash:" + flash]}
            self.assertEqual((page.drag(), seen, page.choice.data()["chosen"]), (None, [answer], ["flash:" + flash]))
            # once more, nowhere: the drag is given up, nothing more is answered, what was chosen stands
            face, start = self.hold(flash)
            point = self.over(face, start, presenter.TABLE)
            self.let_go(face, self.nowhere())
            self.assertEqual((page.drag(), seen, page.choice.data()["chosen"]), (None, [answer], ["flash:" + flash]))

    def test_where_nothing_moves_the_copy_goes_at_once_and_where_the_page_moves_it_glides(self):
        """A test's page has no real pauses: nothing moves on it (``fx.on``), no clock is made, and the copy of a dragged card goes at once
        where the mouse has it.  Where the page moves, a change of the place under the mouse starts a glide of
        ``page_module.DRAG_GLIDE_MS``: the copy goes from where it is painted to where it stands beside the card of the seat; let go
        meanwhile, the drop is judged where the mouse is and not where the copy is painted, and the clock stands still with the drag.
        (``tmp/probe_desk_glide_expect.py`` of the round's folder.)"""
        page = self.page
        face, start = self.hold(self.KILL)
        point = self.over(face, start, "AI1")
        self.assertEqual((page.fx.on(), page._glide_clock, page.drag().shown, page.drag().ghost.pos()),
                         (False, None, None, page.copy_at(point, "AI1")))
        self.let_go(face, point)
        self.assertEqual(page.table().record["steps"], [self.KILL_AT])
        turn(lambda: presenter.waits_for_person(page.model()))
        self.assertEqual((self.kind(), self.request()["id"], [(card["name"], card["usable"]) for card in page.model()["hand"]]),
                         (PLAY, 15, [("兵粮寸断", True), ("五谷丰登", True), ("火杀", False), ("乐不思蜀", True), ("火攻", True)]))   # a 杀 was used
        with mock.patch.object(page.fx, "on", return_value=True):
            face, start = self.hold(self.BINGLIANG)
            point = self.over(face, start, "AI1")
            drag = page.drag()
            self.assertEqual((drag.over, drag.shown is not None, page._glide_clock.isActive(), drag.target),
                             ("AI1", True, True, page.copy_at(point, "AI1")))
            self.assertNotEqual(drag.ghost.pos(), drag.target)                # the copy is still on its way
            self.let_go(face, point)
            self.assertEqual((page.drag(), self.said(), page._glide_clock.isActive(), page.table().record["steps"]), (
                None, self.QUIET, False,
                [self.KILL_AT, {"kind": "play", "answer": {"type": "action", "id": "play:bingliang:card:spades_10_contention_1:AI1"}}]))

    def test_the_glide_of_the_copy_ends_where_it_stands_for_the_mouse(self):
        page = self.page
        with mock.patch.object(page.fx, "on", return_value=True):
            face, start = self.hold(self.KILL)
            point = self.over(face, start, "AI1")
            self.assertEqual((page.drag().over, page.drag().shown is not None, page._glide_clock.isActive()), ("AI1", True, True))
            turn(lambda: page.drag() is not None and page.drag().shown is None, limit=3.0)
            drag = page.drag()
            self.assertEqual((drag.over, drag.ghost.pos(), drag.target, page._glide_clock.isActive(), self.said()),
                             ("AI1", page.copy_at(point, "AI1"), page.copy_at(point, "AI1"), False, (["over", ""], ("", ""))))
            self.let_go(face, point)
            self.assertEqual((page.drag(), self.said(), page.table().record["steps"]), (None, self.QUIET, [self.KILL_AT]))


# ---- the region of skills ------------------------------------------------------------------------------------------


GANNING = dict(mode="duel", difficulty="medium", hero="ganning", identity="", pool="standard", seed=BASE_SEED + 3)


class SkillsTests(PageCase):
    """The region of my skills on the page: a tag for a locked skill, a button for any other; what a click on the
    button comes to."""

    def test_a_skill_that_takes_a_card_is_chosen_by_its_button_then_a_card_then_a_seat(self):
        page, bar = self.page, self.page.action_bar
        self.start(**GANNING)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        self.assertEqual((page.skills.entries(), page.skills.button("qixi").text(), page.skills.button("qixi").toolTip()[:4]),
                         ([("qixi", "button", True, False)], "奇袭", "【奇袭】"))
        self.assertTrue(page.skills.button("qixi").toolTip().endswith("\n点一张手牌，再点要指定的角色"))
        self.assertTrue(all((page.hand.face(card["id"]).clickable(), not page.hand.face(card["id"])._dim) for card in page.model()["hand"]))
        page.skills.button("qixi").click()
        settle()
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), keys(page), page.skills.entries(), page.choice.data()),
                         ("【奇袭】点一张手牌，再点要指定的角色", "请选择要使用的手牌或技能", "【奇袭】点一张手牌，再点要指定的角色",
                          [("结束回合", True), ("取消", True)],
                          [("qixi", "button", True, True)], dict(nothing_chosen(11), skill="qixi", by_skill=True)))   # the key is off till a card is down (2026-12-31)  # the 军争 deck: request 11
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._dim) for card in page.model()["hand"]],
                         [("兵粮寸断", True, False), ("五谷丰登", False, True), ("火杀", False, True), ("乐不思蜀", False, True),
                          ("杀", False, True), ("火攻", False, True)])   # the 军争 deck (2026-12-23): qixi takes a black card only
        horse = next(card["id"] for card in page.model()["hand"] if card["name"] == "五谷丰登")
        page.hand.face(horse).clicked.emit(horse)                       # dim: 奇袭 takes a black card only
        self.assertEqual(page.choice.data(), dict(nothing_chosen(11), skill="qixi", by_skill=True))
        club = next(card["id"] for card in page.model()["hand"] if card["name"] == "兵粮寸断")
        page.hand.face(club).clicked.emit(club)
        other = page.table_view.plate("AI1")
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), other.targetable(), page.choice.data(), page.hand.chosen()),
                         ("【奇袭】已选【兵粮寸断】：点要指定的角色", "请选择【兵粮寸断】的目标", "点要指定的角色", True,
                          dict(nothing_chosen(11), cards=[club], skill="qixi", by_skill=True), [club]))
        other.clicked.emit("AI1")
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), keys(page), page.keys.btn_use.toolTip()),
                         ("【奇袭】已选【兵粮寸断】→ 黄盖", "已选【兵粮寸断】→ 黄盖", "点「使用」，或换一名角色",
                          [("结束回合", True), ("取消", True), ("使用", True)], "奇袭：当过河拆桥使用　→ 黄盖"))
        page.keys.btn_use.click()
        settle()
        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["id"], last_step(page)),
                         (PROMPT, "dismantle_area", 13, {"kind": "play", "answer": {"type": "action", "id": "skill:qixi:card:spades_10_contention_1:AI1"}}))
        self.assertEqual((page.skills.entries(), page.choice.data(), page.hand.chosen()), ([("qixi", "button", False, False)], nothing_chosen(13), []))

    def test_the_button_of_a_skill_is_pressed_down_while_the_skill_stands_and_comes_up_when_clicked_again(self):
        page, bar = self.page, self.page.action_bar
        self.start(**GANNING)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        button = page.skills.button("qixi")
        button.click()
        settle()
        self.assertEqual((button.isChecked(), button.isEnabled(), page.keys.btn_cancel.isEnabled()), (True, True, True))
        button.click()                                                   # clicked again: it comes up
        settle()
        self.assertEqual((button.isChecked(), bar.context(), bar.hint(), page.choice.data(), keys(page)),
                         (False, PLAYING, "请选择要使用的手牌或技能", nothing_chosen(11), [("结束回合", True), ("取消", False)]))   # the key is off (2026-12-31)  # the 军争 deck
        button.click()
        settle()
        page.keys.btn_cancel.click()                                           # 取消 puts the skill back too
        settle()
        self.assertEqual((button.isChecked(), page.choice.data(), bar.context(), bar.hint()),
                         (False, nothing_chosen(11), PLAYING, "请选择要使用的手牌或技能"))

    def test_a_locked_skill_is_a_tag(self):
        page = self.page
        self.start(mode="five_player_identity", difficulty="medium", hero="zhangfei", identity="lord", seed=BASE_SEED + 3)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        self.assertEqual(page.skills.entries(), [("paoxiao", "tag", False, False)])
        tag, = [widget for widget, *_ in page.skills._shown]
        self.assertEqual((type(tag).__name__, tag.text(), tag.objectName(), tag.toolTip()[:4]),
                         ("QLabel", "咆哮 锁定技", "SkillTag", "【咆哮】"))     # the word of what it is follows its name (2026-12-11)
        self.assertIsNone(page.skills.button("paoxiao"))
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._dim) for card in page.model()["hand"]],
                         [("闪", False, True), ("赤兔", True, False), ("桃", False, True), ("八卦阵", True, False),
                          ("雷杀", True, False), ("桃", False, True)])   # the 军争 deck (2026-12-23)

    def asked_guanxing(self) -> None:
        """A duel as 诸葛亮 up to the question of 观星: the yes is down from the first, and no button stands on the line."""
        page, bar = self.page, self.page.action_bar
        self.start(mode="duel", difficulty="medium", hero="zhugeliang", identity="", seed=BASE_SEED + 3)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        turn(lambda: presenter.waits_for_person(page.model()))
        settle()
        self.assertEqual((self.request()["prompt"], bar.options(), keys(page), page.keys.btn_use.text()),
                         ("guanxing", [], [("取消", True), ("确定", True)], "确定"))   # the yes is down; no button stands on the line
        self.assertEqual(page.skills.entries(), [("guanxing", "button", True, True), ("kongcheng", "tag", False, False)])

    def test_a_prompt_of_a_skill_is_answered_by_the_skill_button(self):
        """The button of the skill says yes the moment it is clicked: a prompt that takes one answer is answered by the
        click (2026-12-20, the user's word: 技能选项点击即生效，不应该有额外的点确定流程; until then the button took the yes up
        and put it down, and 确定 sent it).  What 观星 goes on to ask follows."""
        self.asked_guanxing()
        page = self.page
        page.skills.button("guanxing").click()                           # the click is the yes: answered at once
        settle()
        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["id"], last_step(page)),
                         (PROMPT, "guanxing_order", 11, {"kind": "prompt", "answer": {"type": "choice", "ids": ["yes"]}}))   # the 军争 deck
        self.assertEqual(page.skills.entries(), [("guanxing", "button", False, True), ("kongcheng", "tag", False, False)])   # what 观星 goes on to ask

    def test_the_key_answers_the_yes_the_page_put_down_in_a_question(self):
        """观星 asked: 确定 answers the yes that is down from the first, as it always did."""
        self.asked_guanxing()
        page = self.page
        page.keys.btn_use.click()
        settle()
        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["id"], last_step(page)),
                         (PROMPT, "guanxing_order", 11, {"kind": "prompt", "answer": {"type": "choice", "ids": ["yes"]}}))   # the 军争 deck

    def test_取消_declines_a_question_of_a_skill(self):
        """观星 asked: 取消 declines it -- the skill is not used, and the turn goes on to the draw and the play phase."""
        self.asked_guanxing()
        page = self.page
        page.keys.btn_cancel.click()
        settle()
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": ["pass"]}})
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes: my play phase
        self.assertEqual(self.kind(), PLAY)

    def test_the_region_is_shown_on_the_set_up_page_nowhere_and_keeps_no_window_of_its_own(self):
        page = self.page
        self.assertEqual(page.skills.entries(), [])                     # no game yet
        self.start(**GANNING)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        settle()
        self.assertEqual((page.skills.parentWidget() is page.console, page.skills.isHidden()), (True, False))   # in the console
        self.assertTrue(all(widget.parent() is page.skills for widget, *_ in page.skills._shown))

class EndTests(PageCase):

    def test_a_whole_game_plays_out_under_托管_and_is_kept_as_one_record(self):
        page = self.page
        self.start()
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            page.top_bar.btn_auto.click()
            self.assertEqual((page.top_bar.btn_auto.isChecked(), page.waiting() > 0), (True, True))
            turn(lambda: page.model()["result"] is not None, limit=120)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal",
                                                  "turns": 19, "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "主公和忠臣赢了", "打了 19 回合\u3000·\u3000种子 20261207"))
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "对局结束", ""])
        self.assertEqual(phases(page), [("准备", "Phase"), ("判定", "Phase"), ("摸牌", "Phase"), ("出牌", "Phase"),
                                        ("弃牌", "Phase"), ("结束", "Phase")])     # no phase is the one the game is in
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
        self.assertEqual((page.action_bar.context(), page.action_bar.hint(), page.action_bar.detail()), ("对局结束。", "对局结束。", ""))
        path = records.record_file(self.data)
        self.assertEqual(path.relative_to(self.tmp).as_posix(), "data/records.jsonl")
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        line = json.loads(lines[0])
        self.assertEqual(sorted(line), ["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version", "where", "written"])
        self.assertEqual((line["where"], line["seed"], line["setup"]), ("standalone", BASE_SEED, {"mode": "five_player_identity",
                         "difficulty": "medium", "hero": "ganning", "identity": "rebel", "pool": "standard"}))
        self.assertEqual(line["outcome"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 19})
        self.assertEqual(len(line["steps"]), 28)
        again = Table.replay(line)
        self.assertEqual((again.result.data(), fingerprint(again) == fingerprint(page.table())),
                         (line["outcome"], True))
        self.assertEqual(self.ended, [line])
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        page.overlay.btn_back.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.overlay.isVisible()), (True, False, False))
        self.assertEqual(page.setup_panel.lbl_stats.text(), "已记录 1 局：胜 0\u3000负 1\u3000平 0\u3000未打完 0")
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                                     "identity": "rebel", "pool": "standard", "pick": False})

    def test_a_whole_game_plays_out_under_托管_with_the_computer_as_the_tree_has_it_now(self):
        """The test above is the game of the computer of the starting point, pinned stop by stop (``tests/frozen_ai.py``).
        This one is whatever the computer of ``engine/ai.py`` plays from the same set-up today, and pins that the page
        follows it: a model at every stop and the page drawn from it, the end shown as the model says it, the game kept
        and played again by the computer that played it."""
        page = self.page
        games, untaken = frozen_ai.live_games()
        with games, mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            self.start()
            page.top_bar.btn_auto.click()
            self.assertEqual((page.top_bar.btn_auto.isChecked(), page.waiting() > 0), (True, True))
            # a slot that does not go through says so in red and stops the clock: the game would never come to its end
            turn(lambda: page.model()["result"] is not None or page.action_bar.lbl_note.text() == WENT_WRONG, limit=120)
            result = page.model()["result"]
            self.assertEqual((result["end_reason"], result["turns"] > 0), ("normal", True))
            self.assertEqual((page.action_bar.lbl_note.text(), untaken, page.table()._engine.ai_issues), ("", [], []))
            lines = records.record_file(self.data).read_text(encoding="utf-8").splitlines()
            line = json.loads(lines[0])
            again = Table.replay(line)                     # the record is played again by the computer that played it
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()),
                         (True, result["title"], result["text"], f"打了 {result['turns']} 回合　·　种子 {BASE_SEED}"))
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "对局结束", ""])
        self.assertEqual(phases(page), [("准备", "Phase"), ("判定", "Phase"), ("摸牌", "Phase"), ("出牌", "Phase"),
                                        ("弃牌", "Phase"), ("结束", "Phase")])     # no phase is the one the game is in
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
        self.assertEqual((page.action_bar.context(), page.action_bar.hint(), page.action_bar.detail()), ("对局结束。", "对局结束。", ""))
        self.assertEqual(len(lines), 1)
        self.assertEqual(sorted(line), ["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version", "where", "written"])
        self.assertEqual((line["where"], line["seed"], line["setup"]), ("standalone", BASE_SEED, {"mode": "five_player_identity",
                         "difficulty": "medium", "hero": "ganning", "identity": "rebel", "pool": "standard"}))
        self.assertEqual(line["outcome"], {key: result[key] for key in ("outcome", "result", "end_reason", "turns")})
        self.assertEqual(self.ended, [line])
        self.assertEqual((again.result.data(), fingerprint(again) == fingerprint(page.table())), (line["outcome"], True))
        self.assertEqual(records.summary(self.data),
                         {"games": 1, **dict.fromkeys(("win", "loss", "draw", "unfinished"), 0), result["outcome"]: 1})

    def test_resigning_is_asked_for_twice_and_ends_the_game_as_a_loss_that_is_kept(self):
        page = self.page
        self.start(**DUEL)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed(), page.model()["result"], self.request()["id"]),
                         ("确认认输", "确认认输", None, 11))      # the 军争 deck: the duel's first turn is 黄盖's, the person's stop is turn 2's play
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed()), ("认输", ""))
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "player_side_loss", "end_reason": "resigned",
                                                  "turns": 2, "outcome_name": "负", "title": "你输了", "text": "你认输了。"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "你认输了。", "打了 2 回合\u3000·\u3000种子 20261210"))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "resign"}})
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        self.assertFalse(page.top_bar.btn_resign.isEnabled())

    def test_再来一局_is_the_same_game_with_another_seed(self):
        page = self.page
        self.start(**DUEL)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        page.top_bar.btn_resign.click()
        page.top_bar.btn_resign.click()
        APP.processEvents()
        page.overlay.btn_again.click()
        self.assertTrue(page.in_game())
        setup = page.table().setup
        self.assertNotEqual(setup.seed, DUEL["seed"])
        self.assertEqual((setup.mode, setup.difficulty, setup.hero, setup.identity), ("duel", "medium", "sunquan", None))
        self.assertEqual((page.overlay.isVisible(), page.model()["result"], page.log.count() > 0), (False, None, True))
        self.assertEqual(self.settings, {"mode": "duel", "difficulty": "medium", "hero": "sunquan", "pool": "standard"})   # an empty role is not kept

    def test_leaving_is_asked_for_twice_and_drops_the_game_without_a_record(self):
        page = self.page
        self.start(**DUEL)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        page.top_bar.btn_leave.click()
        self.assertEqual((page.top_bar.btn_leave.text(), page.showing_setup(), page.in_game()), ("确认离开", False, True))
        page.top_bar.btn_leave.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.table(), page.waiting()), (True, False, None, 0))
        self.assertFalse(records.record_file(self.data).exists())

    def test_after_falling_the_page_watches_and_can_skip_to_the_end(self):
        page = self.page
        self.start(**WATCHED)
        turn(lambda: presenter.waits_for_person(page.model()))   # the pause of the draw passes first (2026-12-18)
        self.assertEqual((page.table().setup.seed, page.table().setup.identity), (WATCHED["seed"], None))
        with mock.patch.object(pacing, "AUTO_MS", 1):   # the computer plays for me at once; a spectator's stop is held
            page.top_bar.btn_auto.click()
            turn(lambda: presenter.spectating(page.model()), limit=120)
            self.assertEqual((self.kind(), page.model()["turn"]), (SPECTATE, 21))
            self.assertEqual((page.action_bar.context(), page.action_bar.hint(), page.action_bar.detail()),
                             ("你已经阵亡，正在观战。", "你已经阵亡，正在观战。", ""))
            self.assertEqual(([button.text() for button in buttons(page)], [button.text() for button in page.keys.shown()]),
                             ([], ["直接看结局"]))                                # the only key on the box beside the hand, no button on the line
            self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
            me = next(seat for seat in page.model()["seats"] if seat["me"])
            self.assertEqual((me["alive"], me["hp"], page.model()["hand"]), (False, 0, []))
            self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 21 回合", "孙权"])   # the 军争 deck, WATCHED 20261238
            self.assertEqual(phases(page), [("准备", "PhaseOn"), ("判定", "Phase"), ("摸牌", "Phase"), ("出牌", "Phase"),
                                            ("弃牌", "Phase"), ("结束", "Phase")])
            page.keys.btn_skip.click()
            turn(lambda: page.model()["result"] is not None, limit=60)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51,
                                                  "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_facts.text()),
                         (True, "你输了", "打了 51 回合\u3000·\u3000种子 20261238"))
        self.assertEqual(last_step(page), {"kind": "spectate", "answer": {"type": "skip"}})
        self.assertEqual((records.summary(self.data), [record["outcome"] for record in self.ended]),
                         ({"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0},
                          [{"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51}]))


# ---- the speed ---------------------------------------------------------------------------------------------------


# ---- the speed ---------------------------------------------------------------------------------------------------


class SpeedTests(PageCase):

    def new_page(self, settings=None, **kwargs):
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data, pace=pacing.Pacer(), **kwargs)

    def pages(self) -> list[SharkPage]:
        return [widget for widget in APP.topLevelWidgets() if isinstance(widget, SharkPage)]

    def test_the_speed_is_chosen_kept_and_read_again(self):
        page = self.page
        self.assertEqual((page.speed(), self.settings), (1, {"pool": "standard"}))
        # one key for the speed, not three (2026-12-18, the user's word): it says the speed the page has, and a click
        # goes on to the next of 1x, 2x, 4x, 1x
        keys = [button for button in page.top_bar.findChildren(QPushButton) if button.objectName() == "Speed"]
        self.assertEqual([button.text() for button in keys], ["1×"])
        key = keys[0]
        self.assertEqual(key.toolTip(), "速度 1×：每个动作停多久再往下走；点一下换成 2×")
        key.click()
        self.assertEqual((page.speed(), page.top_bar.speed(), page._pace("play"), page._pace.speed),
                         (2, 2, pacing.hold_ms("play", 2), 2))
        self.assertEqual((key.text(), self.settings), ("2×", {"pool": "standard", "speed": 2}))
        key.click()
        self.assertEqual((page.speed(), key.text(), self.settings), (4, "4×", {"pool": "standard", "speed": 4}))
        key.click()                                             # round the circle: 4x is the last, 1x comes again
        self.assertEqual((page.speed(), key.text(), self.settings), (1, "1×", {"pool": "standard", "speed": 1}))
        read = []
        for settings in ({"speed": 4}, {"speed": "2"}, {"speed": "quick"}, {"speed": None}):
            other = self.new_page(settings=settings)
            self.show(other)
            read.append((other.speed(), other.top_bar.speed(), other.top_bar.btn_speed.text()))
        self.assertEqual(read, [(4, 4, "4×"), (2, 2, "2×"), (1, 1, "1×"), (1, 1, "1×")])


# ---- what is kept in QSettings ----------------------------------------------------------------------------------


class QSettingsTests(unittest.TestCase):
    """The page keeps what was played in the ``QSettings`` it makes for itself when none is given.  The other
    tests give it a dictionary; ``QSettings`` is asked in its own way (``contains``, ``value``, ``setValue``), and
    until this test was written nothing had shown that the page could use one.  Here they are a file in the
    temporary directory, never the user's own.

    Where the system does not let ``QSettings`` write in that directory (a status other than ``NoError``: a temporary
    directory on a network file system, say) what is on disk is not looked at -- ``QSettings`` then keeps the values
    for the life of the process only, which is its doing and not the page's."""

    CHOSEN = {"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu", "identity": "lord",
              "pool": "standard", "pick": False}       # the pool of heroes is one of the kept choices (2026-12-11)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.file = os.path.join(self.tmp, "settings.ini")
        self.writes = []
        file, writes = self.file, self.writes

        class Kept(QSettings):
            """The page's own settings -- it asks for ``QSettings("PokeShark", "settings")`` -- in the file of this test."""

            def __init__(self, *_args, **_kwargs):
                super().__init__(file, QSettings.IniFormat)

            def setValue(self, key, value):
                writes.append(key)
                super().setValue(key, value)

        patcher = mock.patch.object(page_module, "QSettings", Kept)
        patcher.start()
        self.addCleanup(patcher.stop)

    def new_page(self) -> SharkPage:
        page = SharkPage(data_dir=Path(self.tmp) / "data", pace=pacing.Pacer())
        page.resize(1240, 820)
        page.show()
        APP.processEvents()
        return page

    @staticmethod
    def close(page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_the_speed_and_what_was_chosen_are_kept_and_read_again(self):
        page = self.new_page()
        self.assertIsInstance(page._settings, QSettings)
        self.assertEqual((page.speed(), page.setup_panel.chosen(), page._settings.allKeys()),
                         (1, {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "", "pool": "wild+B00",
                              "pick": True}, []))   # 宝可梦 where nothing is kept: the base pack alone; the drawn hero asks the pick
        page.top_bar.btn_speed.click()                          # the one key: 1x goes on to 2x
        self.assertEqual((page.speed(), page.top_bar.speed()), (2, 2))
        panel = page.setup_panel
        panel.select(self.CHOSEN)
        panel.seed.setText("20261209")
        panel.btn_start.click()
        APP.processEvents()
        self.assertTrue(page.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity", "pool"])   # a setting is written when it changes
        kept = QSettings(self.file, QSettings.IniFormat)             # another reader of the same settings
        self.assertEqual([str(kept.value(key)) for key in kept.allKeys()],
                         ["hard", "guanyu", "lord", "five_player_identity", "standard", "2"])
        # the seed is not kept: it is of the game (and the pick of heroes is kept no more: it rides on 随机武将)
        self.close(page)
        again = self.new_page()
        self.addCleanup(self.close, again)
        self.assertEqual((again.speed(), again.top_bar.speed(), again.setup_panel.chosen(), again.setup_panel.seed.text()),
                         (2, 2, self.CHOSEN, ""))                     # the seed is not kept
        again.setup_panel.btn_start.click()                           # the same choices once more: nothing is written again
        APP.processEvents()
        self.assertTrue(again.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity", "pool"])
        control = QSettings(os.path.join(self.tmp, "control.ini"), QSettings.IniFormat)
        control.setValue("probe", 1)
        control.sync()
        if control.status() == QSettings.NoError:                     # this machine lets QSettings write here
            self.assertEqual(Path(self.file).read_text(),
                             "[General]\ndifficulty=hard\nhero=guanyu\nidentity=lord\nmode=five_player_identity\n"
                             "pool=standard\nspeed=2\n")




# ---- no window but the page's own --------------------------------------------------------------------------------


class NoWindowOfItsOwnTests(unittest.TestCase):
    """Nothing of the page is ever a window of its own.  A widget shown before it has its parent is one for a
    moment: a button outside the window that takes the focus from the window the page is on, so that in the lobby
    the row that is on draws without its focus ring afterwards.  No picture of the page shows it; the events do."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.shown = []
        self.pages = []
        shown, pages = self.shown, self.pages

        class Spy(QObject):
            """Every widget shown as a window, the pages of this test excepted: a ``Show`` event to a top-level widget."""

            def eventFilter(self, watched, event):
                if isinstance(watched, QWidget) and event.type() == QEvent.Show and watched.isWindow() and watched not in pages:
                    shown.append(f"{type(watched).__name__}:{watched.objectName() or ''}")
                return False
        self.spy = Spy()
        APP.installEventFilter(self.spy)
        self.addCleanup(APP.removeEventFilter, self.spy)

    def close(self, page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_nothing_is_shown_as_a_window_while_a_page_is_built_and_played_on(self):
        for embedded in (True, False):
            self.shown.clear()
            page = SharkPage(settings={}, data_dir=Path(self.tmp) / "data", embedded=embedded, pace=lambda kind: 1)
            self.pages.append(page)
            try:
                page.resize(1240, 820)
                page.show()
                page.present(dict(sample_views.stored()["discard"]))
                APP.processEvents()
                panel = page.setup_panel
                panel.select(DUEL)
                panel.seed.setText("20261210")
                panel.btn_start.click()
                turn(lambda: presenter.waits_for_person(page.model()))
                self.assertEqual((page.in_game(), self.shown), (True, []), embedded)     # built, shown, drawn from a
                others = [widget for widget in APP.topLevelWidgets() if widget not in self.pages and widget.isVisible()]   # sample, a game begun
                self.assertEqual(others, [], embedded)                                     # and no window of the page's is left either
            finally:
                self.close(page)
                self.pages.remove(page)


# ---- the samples on the page ------------------------------------------------------------------------------------


class SampleTests(PageCase):

    @classmethod
    def setUpClass(cls):
        cls.made = sample_views.build()
        theme = presenter.Theme.load()

        def first_play(mode):
            table = Table(TableSetup(mode=mode, difficulty="medium", hero="sunquan", seed=BASE_SEED + 3), presentation=True)
            transition = table.start()
            after = 0
            while transition.request.kind != PLAY:
                model = presenter.game_view(table, theme, after=after)
                after = model["seq"]
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
            return presenter.game_view(table, theme, after=after)

        cls.duel, cls.two = first_play("duel"), first_play("two_heroes")
        # a five-player prompt whose answer is a card that is not in my hand (五谷丰登): the card is shown in the tray
        # (until 2026-12-11 it was a button with a picture, which made the line under the hand taller)
        table = Table(TableSetup(mode="five_player_identity", difficulty="medium", seed=BASE_SEED), presentation=True,
                      pace=lambda kind: 500)
        transition, after, cls.icons = table.start(), 0, None
        while cls.icons is None and transition.request is not None:
            model = presenter.game_view(table, theme, after=after)
            after = model["seq"]
            mine = {card["id"] for card in model["hand"]}
            if transition.request.kind == PROMPT and transition.request.prompt == "harvest_pick":
                cls.icons = model            # 五谷丰登: the pool stands in the tray, the card taken already dimmed
            else:
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
        assert cls.icons is not None, "the game of the samples has no prompt answered with a card outside the hand"
        cls.order = order_model()

    def shown(self, model, size) -> list[QPushButton]:
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        APP.processEvents()
        return buttons(self.page)

    def test_every_sample_fits_the_page_at_the_sizes_the_lobby_gives(self):
        """Every sample on the page at the three sizes the main area of the lobby has (under the head of its page at
        1440 × 900 and at 1366 × 768, and the least size): the page stays as it was made and needs no more; the table
        takes the room between the top bar and the console, beside the log (``console_room``); the console is as it
        always is (``the_console``), with my card, the region of my skills and the keys standing in the middle of its
        height; the log stands open from 1100 wide and shut to a strip under that; the cards of the seats are broad cards
        where the table has the room for them (``ui.seat.BROAD``, since 2026-12-20) and else whole cards of one of the two
        kinds (``ui.seat``: 146 × 182, or 108 × 108 where the table is low), inside the table and off the stage; the piles are inside the table, and inside the stage or clear of it; the faces of my hand
        lie within the hand, as many as the model has -- side by side while they fit whole, overlapped at the full size
        where they do not.  (Until the user's review of 2026-12-11 the hand stood in a strip under the table, with a
        line under it that said how tall the page had to be.)"""
        page = self.page
        for name in ("opening", "play", "prompt", "discard", "spectate", "result", "icons"):
            model = self.made[name] if name != "icons" else self.icons
            for size in ((1136, 716), (1062, 584), (900, 560)):
                shown = self.shown(model, size)
                view, bar, stage, piles = page.table_view, page.action_bar, page.table_view._stage, page.table_view._piles
                where = (name, size)
                need = page.minimumSizeHint()
                self.assertEqual(page.size(), QSize(*size), where)
                self.assertLessEqual(need.width(), size[0], where)
                self.assertLessEqual(need.height(), size[1], where)
                self.assertEqual(console_room(page), (0, 0, 0, 0, 0), where)
                self.assertEqual(the_console(page), CONSOLE, where)
                self.assertTrue(all(abs(far) <= 1 for far in the_middle(page)), (where, the_middle(page)))
                self.assertEqual(page.log.is_open(), size[0] >= page_module.LOG_FROM, where)
                self.assertEqual(page.log.width(), (panels_ui.LogPanel.WIDE if size[0] >= page_module.LOG_WIDE else panels_ui.LogPanel.WIDTH)
                                 if page.log.is_open() else panels_ui.LogPanel.SHUT, where)
                plates = view.plates()
                self.assertTrue(all(plate.kind() in (seat_ui.BROAD, seat_ui.STANDARD, seat_ui.COMPACT) for plate in plates), where)
                self.assertTrue(all((plate.width(), plate.height()) == (plate.card_size().width(), plate.card_size().height())
                                    for plate in plates), where)
                self.assertTrue(all(view.rect().contains(plate.geometry()) for plate in plates), (where, [plate.geometry() for plate in plates]))
                self.assertTrue(stage.width() > 0 and stage.height() > 0, (where, stage.geometry()))
                self.assertTrue(all(not plate.geometry().intersects(stage.geometry()) for plate in plates), (where, stage.geometry()))
                self.assertTrue(view.rect().contains(piles.geometry())
                                and (stage.geometry().contains(piles.geometry()) or not piles.geometry().intersects(stage.geometry())),
                                (where, piles.geometry(), stage.geometry()))
                self.assertEqual((page.my_plate.width(), page.my_plate.height(), page.hand.height()),
                                 (seat_ui.WIDTH, seat_ui.HEIGHT, hand_ui.HEIGHT), where)
                mine = next(seat for seat in model["seats"] if seat["me"])
                self.assertEqual([entry[0] for entry in page.skills.entries()], [skill["id"] for skill in mine["hero"]["skills"]], where)
                faces = [face for face in page.hand._faces.values() if not face.isHidden()]
                self.assertEqual(len(faces), len(model["hand"]), where)
                self.assertTrue(all(page.hand.rect().contains(face.geometry()) for face in faces), where)
                drawn = page.hand.size_name()
                self.assertLessEqual(page.hand.step(), card_ui.SIZES[drawn][0] + hand_ui.GAP, where)
                self.assertEqual(page.hand.whole(), page.hand.step() >= card_ui.SIZES[drawn][0], where)
                self.assertTrue(all(inside(bar, button) for button in shown), where)
                self.assertTrue(bar.flow_box.isHidden() or not bar.flow_box.geometry().intersects(bar.lbl_hint.geometry()), where)
        page.resize(720, 456)                               # the least main area of the lobby (1024 × 640): the page
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))    # stays at its least size and the host scrolls

    def test_on_a_page_tall_enough_the_hand_is_drawn_at_the_widest_card_in_a_taller_row(self):
        """2026-12-20, the user's word (牌面左上角的花色和点数字体加大，目前在手牌区看不清太小了), and again that afternoon on the preview
        (牌桌上的牌 … 大小合适，但己方手牌中的则明显偏小，和牌桌上的对齐): on a page at least ``hand.WIDE_LEAST`` (760) tall the cards of the
        hand are the wide card (128 x 180) in a row of ``WIDE_HEIGHT`` -- the stage's card is the wide one there too (``ui/table_view.py``:
        the table leaves the stage room for it), so on a page the cards of the table and those of the hand are one size --; the
        console is taller by what the row is and what stands beside the hand stands in the middle of it still, and the page needs
        no more than it shows.  The hand keeps that card where it is too long to stand side by side at it, one card under the
        next while each shows ``WIDE_READABLE`` of itself; under that height it keeps the ``hand`` card in the row of ``HEIGHT`` the
        same way (until that afternoon the wide card stood only from 900 on, and where the hand did not fit at a size it went down
        a size, to a card smaller than the stage's).  ``row_height`` is the row of the hand for a size: the wide card's own, and
        ``HEIGHT`` for every other.  The script of the web page says the same (``test_shark_client_js``, ``LayoutTests``)."""
        page, model = self.page, self.made["play"]
        # the play sample's hand is six cards since the 军争 deck (2026-12-23): only at 1920 × 1080 do they stand side by side
        for size, name, row, whole in (((1366, 768), "wide", hand_ui.WIDE_HEIGHT, False), ((1920, 1080), "wide", hand_ui.WIDE_HEIGHT, True),
                                       ((1440, 960), "wide", hand_ui.WIDE_HEIGHT, False), ((1000, 900), "wide", hand_ui.WIDE_HEIGHT, False),
                                       ((1000, 760), "wide", hand_ui.WIDE_HEIGHT, False), ((1000, 759), "hand", hand_ui.HEIGHT, False),
                                       ((1366, 768), "wide", hand_ui.WIDE_HEIGHT, False), ((1062, 640), "hand", hand_ui.HEIGHT, False)):
            self.shown(model, size)
            where = (size, name)
            self.assertEqual((page.size(), page.hand.size_name(), page.hand.minimumHeight(), page.hand.maximumHeight(), page.hand.whole()),
                             (QSize(*size), name, row, row, whole), where)
            self.assertEqual(page.console.height() - row, 225 - hand_ui.HEIGHT, where)      # the console: the row, and the words' second line kept whole (2026-12-31; the display font's hint a pixel taller)
            self.assertEqual(the_console(page), CONSOLE, where)
            self.assertTrue(all(abs(far) <= 1 for far in the_middle(page)), (where, the_middle(page)))
            faces = [face for face in page.hand._faces.values() if not face.isHidden()]
            self.assertEqual(len(faces), len(model["hand"]), where)
            self.assertTrue(all((face.width(), face.height()) == card_ui.SIZES[name] and page.hand.rect().contains(face.geometry())
                                for face in faces), where)
            # and the stage's card is the hand's: the table leaves the stage the room for the card the hand draws
            self.assertEqual(page.table_view.stage()._size(), card_ui.SIZES[name], where)
            self.assertEqual(page.table_view._wide, name == hand_ui.WIDE, where)
            need = page.minimumSizeHint()
            self.assertLessEqual((need.width(), need.height()), size, where)
        measure = hand_ui.HandView._measure
        self.assertEqual((hand_ui.WIDE, hand_ui.WIDE_LEAST, hand_ui.WIDE_HEIGHT, hand_ui.WHOLE, hand_ui.WIDE_READABLE),
                         ("wide", 760, 210, ("hand", "small", "mid"), 37))
        self.assertEqual([hand_ui.row_height(name) for name in card_ui.SIZES], [176, 176, 176, 176, 176, 210])
        # by the height of the page (the fourth number) and by the room: the wide card first among the whole sizes from 760 on
        self.assertEqual([measure(5, 1230, 0, tall)[0] for tall in (0, 759, 760, 1080)], ["hand", "hand", "wide", "wide"])
        self.assertEqual([measure(*hand)[0] for hand in ((5, 1230, 0, 759), (5, 1230, 0, 760), (9, 1230, 0, 1080), (10, 1230, 0, 1080),
                                                         (12, 1230, 0, 1080), (5, 676, 0, 1080), (6, 676, 0, 1080), (0, 676, 0, 1080),
                                                         (5, 676, 2, 1080), (3, 300, 5, 1080))],
                         ["hand", "wide", "wide", "wide", "wide", "wide", "wide", "wide", "wide", "mid"])
        # a hand too long for the card of its page keeps it, one card under the next: the wide card on a tall page, the hand card
        # on any other -- only where even that leaves less than can be read has the hand the size it always had
        self.assertEqual(measure(20, 676, 0, 1080), ("wide", 28.210526315789473))
        self.assertEqual(measure(20, 676, 0), ("hand", 29.473684210526315))
        self.assertEqual(measure(6, 666, 0, 768), ("wide", 105.2))
        self.assertEqual([measure(count, width) for count, width in ((5, 436), (6, 550), (7, 680), (8, 550))],
                         [("hand", 80.0), ("hand", 86.8), ("hand", 94.0), ("hand", 62.0)])

    def stacked_right(self, where: str) -> None:
        """The page is as tall as its least height, and at it the table and the console stand one over the other, the
        console as it always is (``the_console``), the hint over the hand as tall as it says it has to be."""
        page, game = self.page, self.page.game
        table, console, bar = page.table_view, page.console, page.action_bar
        if page.parentWidget() is None:                # a page shown on its own is never made shorter by itself
            page.resize(page.width(), page.minimumHeight())
        settle()
        self.assertEqual(page.height(), page.minimumHeight(), where)
        self.assertEqual((table.geometry().bottom() + 9, console.geometry().bottom()), (console.y(), game.height() - 1), where)
        self.assertEqual(the_console(page), CONSOLE, where)
        self.assertEqual(bar.height(), bar.minimumHeight(), where)

    def test_with_the_buttons_in_two_rows_the_page_is_taller_and_nothing_stands_on_anything(self):
        """The least size of the page is what it holds, under no less than ``MINIMUM_SIZE``.  With the three buttons of
        ``buttons_model`` on the hint over the hand at 900 × 560, each on a row of its own, the page says it needs
        more than 560: the console -- my card, the hint over the hand, the hand and the keys -- stands under the table.  Once the page said
        560 -- a least size set by hand stands in Qt's eyes in place of the height the layout asks for -- and the hand
        stood 28 px over the bottom of the table (PENDING_ISSUES 41).  How many rows the buttons take is the font's to
        say, so what is asserted is how things stand to each other.  (Until 2026-12-11 the rows were made by the
        picture buttons of 观星排序; its cards are arranged in the tray since.)"""
        page = self.page
        self.shown(buttons_model(), MINIMUM_SIZE)
        self.stacked_right("three buttons on the line at the least size")

    def test_however_many_rows_the_buttons_take_the_page_is_taller_then_short_again(self):
        """Every button on a row of its own, whatever the font: the three buttons of ``buttons_model``, and the page
        taller than its least height at its least width; the red line of a refused step makes both taller while it is
        shown.  A short line afterwards leaves the least size at 900 × 560 again, the set-up after that too, and on
        the short line the red line needs nothing more of the page: the table gives way."""
        page, bar = self.page, self.page.action_bar
        with mock.patch.object(bar_ui, "SHARE", 0.0):          # the buttons get none of the line they may take
            self.shown(buttons_model(), MINIMUM_SIZE)
            self.stacked_right("every button on a row of its own")
            tall = page.minimumHeight()
            self.assertGreater(tall, MINIMUM_SIZE[1])
            self.assertGreaterEqual(bar.height(), bar.flow_box.height())     # the box of buttons is on the line, whole
            bar.note("这一步不行：请选择一张手牌。")
            settle()
            self.stacked_right("every button on a row of its own, with the red line")
            self.assertGreater(page.minimumHeight(), tall)
            self.assertLess(bar.lbl_note.geometry().bottom(), bar.height())   # the red line is on the page
            bar.note("")
            settle()
            self.stacked_right("every button on a row of its own, once it is gone")
            self.assertEqual(page.minimumHeight(), tall)
        self.shown(self.made["play"], MINIMUM_SIZE)
        self.stacked_right("the play sample after it")
        self.assertEqual(page.minimumSize(), QSize(*MINIMUM_SIZE))
        bar.note("这一步不行：请选择一张手牌。")
        settle()
        self.stacked_right("the play sample with the red line")
        self.assertEqual(page.minimumSize(), QSize(*MINIMUM_SIZE))        # the table gives way
        self.assertLess(bar.lbl_note.geometry().bottom(), bar.height())
        bar.note("")
        with mock.patch.object(bar_ui, "SHARE", 0.0):          # the buttons get none of the line they may take
            self.shown(buttons_model(), MINIMUM_SIZE)
        self.assertGreater(page.minimumHeight(), MINIMUM_SIZE[1])
        page.top_bar.btn_leave.click()                           # 离开 is asked for twice
        page.top_bar.btn_leave.click()
        settle()
        self.assertEqual((page.showing_setup(), page.minimumSize()), (True, QSize(*MINIMUM_SIZE)))

    def test_in_a_scrolling_area_the_page_is_taller_while_the_line_is_and_short_again_after(self):
        """As the lobby of Pokemon Battle Env holds the page: in a scroll area that gives it at least its own least
        size, in a room 500 tall.  With the buttons of the line each on a row of its own the page is taller than 560
        and the area scrolls under it; with a short line the page is 560 again and the area scrolls under 560 as
        before.  No layout places the page there, so without the page making itself short the area would have kept
        the taller page."""
        page = self.page
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(page)
        try:
            area.resize(900, 500)
            area.show()
            settle()
            self.assertEqual((page.size(), page.minimumSize()), (QSize(*MINIMUM_SIZE), QSize(*MINIMUM_SIZE)))
            under = area.verticalScrollBar().maximum()
            self.assertGreater(under, 0)
            with mock.patch.object(bar_ui, "SHARE", 0.0):      # the buttons get none of the line they may take
                page.present(dict(buttons_model()))
            settle()
            self.stacked_right("every button on a row of its own, in the scroll area")
            tall = page.minimumHeight()
            self.assertGreater(tall, MINIMUM_SIZE[1])
            self.assertEqual(area.verticalScrollBar().maximum(), tall - area.viewport().height())
            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
            settle()
            corner = page.action_bar.mapTo(area.viewport(), QPoint(0, page.action_bar.height() - 1))
            self.assertLess(corner.y(), area.viewport().height())       # the hint over the hand, scrolled to
            page.present(dict(self.made["play"]))
            settle()
            self.stacked_right("the play sample, in the scroll area")
            self.assertEqual((page.height(), page.minimumHeight()), (MINIMUM_SIZE[1], MINIMUM_SIZE[1]))
            self.assertEqual(area.verticalScrollBar().maximum(), under)
        finally:
            area.takeWidget()
            area.close()
            area.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            APP.processEvents()

    def test_what_each_sample_shows(self):
        """What each sample shows at the size the main area of the lobby has under the head of its page at 1440 × 900
        (1136 × 716): the hint over the hand (what to do next, and the line under it), the keys, the words of the top bar
        and the chips of the phases of a turn, what the stage shows, where the table, the stage, the piles and the cards
        of the seats stand, and my hand.  (Until the user's review of 2026-12-11 the sentence of the game stood on a line
        under the hand, with its buttons, and the seats stood two over two at the sides of the table.)"""
        page, bar, view = self.page, self.page.action_bar, self.page.table_view
        made = self.made
        stage, piles = view._stage, view._piles
        keys_at = lambda: [button.isVisible() for button in (page.keys.btn_use, page.keys.btn_cancel, page.keys.btn_end, page.keys.btn_skip)]  # noqa: E731
        row = lambda: [(plate.seat()["id"], plate.x(), plate.y(), plate.kind()) for plate in view.plates()]  # noqa: E731
        self.shown(made["opening"], (1136, 716))
        # the opening is the cue of the first turn's draw phase (2026-12-18): its word is on the stage, the cards of
        # the action before it are none -- nothing was shown before it
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options()), ("周瑜　摸牌阶段：摸了3张牌", "周瑜的摸牌阶段", "摸了3张牌", []))
        self.assertEqual((keys(page), keys_at(), words(page)), ([], [False] * 4, ["尔虞我诈（五人身份）　中等", "第 1 回合", "周瑜"]))
        self.assertEqual(phases(page), [("准备", "PhaseDone"), ("判定", "PhaseDone"), ("摸牌", "PhaseOn"), ("出牌", "Phase"),
                                        ("弃牌", "Phase"), ("结束", "Phase")])
        self.assertEqual((stage._text, stage._targets, [face.card()["name"] for face in stage._faces if face.isVisible()]),
                         ("摸了3张牌", "", []))
        # the table under the top bar, beside the log; the seats as broad cards round the stage (2026-12-20): three over the
        # top row and the first after mine at the foot of the right side, the stage under the top row with the piles in its
        # corner (until that day a row of whole cards along the top, the stage under them, the piles at the left end); how
        # tall the table is, is what the console leaves (the hint over the hand is the font's)
        self.assertEqual((view.geometry().x(), view.geometry().y(), view.geometry().width(), stage.geometry().y(), piles.geometry(), view.layout_name()),
                         (0, 52, 880, 152, QRect(8, 160, 118, 94), view_ui.AROUND))
        tall = view.height()
        self.assertEqual(stage.geometry().height(), tall - 152)
        self.assertEqual(row(), [("AI4", 592, 255, seat_ui.BROAD), ("AI3", 589, 0, seat_ui.BROAD),
                                        ("AI1", 296, 0, seat_ui.BROAD), ("AI2", 3, 0, seat_ui.BROAD)])      # the first seat after mine at the foot of the right side
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"]) for card in made["opening"]["hand"]],
                         [("桃", False, False), ("无中生有", False, False), ("无中生有", False, False), ("无懈可击", False, False)])   # the 军争 deck
        self.assertEqual((page.hand.size_name(), page.hand.whole()), ("hand", True))
        self.assertEqual(page.log.text().splitlines(), ["第 0 回合", "· 正式对局已建立，使用160张牌组。", "第 1 回合  周瑜",
                                                        "★ 周瑜发动英姿。"])   # the draw cue is the last thing said of so far; the 军争 deck
        self.shown(made["play"], (1136, 716))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), keys(page), keys_at()),
                         (PLAYING, "请选择要使用的手牌或技能", "", [], [("结束回合", True), ("取消", False)], [False, True, True, False]))   # the key is off (2026-12-31)
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 6 回合", "甘宁"])   # the 军争 deck
        self.assertEqual(phases(page)[3:], [("出牌", "PhaseOn"), ("弃牌", "Phase"), ("结束", "Phase")])
        # the play sample's stop is the cue of a draw phase now (2026-12-23, the 军争 deck): it shows no cards of its
        # own and the model keeps the pair of the action before it on the stage (火攻, then the 闪电 it was answered with)
        self.assertEqual((stage._text, stage._targets, [face.card()["name"] for face in stage._faces if face.isVisible()]),
                         ("摸了2张牌", "", ["火攻", "闪电"]))
        self.assertEqual((stage.geometry().y(), stage.geometry().width(), piles.geometry()), (152, 584, QRect(8, 160, 118, 94)))
        self.assertGreater(view.height(), tall)                             # no second line under the hint: the console a line shorter
        self.assertEqual(stage.geometry().height(), view.height() - 152)
        self.assertEqual(row(), [("AI4", 592, 263, seat_ui.BROAD), ("AI3", 589, 0, seat_ui.BROAD),
                                        ("AI1", 296, 0, seat_ui.BROAD), ("AI2", 3, 0, seat_ui.BROAD)])      # ... the table a line taller: the card lower
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["play"]["hand"]],
                         [("火攻", True, True, False), ("桃", True, True, False), ("杀", True, True, False), ("借刀杀人", True, True, False),
                          ("闪", False, False, False), ("闪", False, False, False)])   # the 军争 deck
        self.assertEqual((page.hand.size_name(), page.hand.whole()), ("hand", False))    # six cards at the hand card, one under the next
        mine = page.my_plate
        self.assertEqual((mine.seat()["hero"]["name"], [(slot["card"]["name"] if slot["card"] else slot["name"]) for slot in mine.seat()["slots"]],
                          painted(mine, seat_ui)),
                         ("甘宁", ["武器", "防具", "+1 马", "-1 马"],
                          # the painter's words in their order: the kingdom, the role, the name, how many cards the seat
                          # holds (the vigour is a row of dots, written in no word), and a slot that holds nothing has the
                          # word of the slot in grey since 2026-12-12 (nothing is said under the mouse there)
                          ["吴", "反贼", "甘宁", "6", "武器", "防具", "+1 马", "-1 马"]))
        self.shown(made["prompt"], (1136, 716))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), keys(page), keys_at()),
                         ("闪响应　甘宁需要为【杀】打出第1张【闪】。", "闪响应", "甘宁需要为【杀】打出第1张【闪】。", [], [("取消", True)],
                          [False, True, False, False]))   # the key is off (2026-12-31)
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["prompt"]["hand"]],
                         [("火攻", False, False, False), ("闪", True, False, True), ("闪", True, False, True)])   # the 军争 deck
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 10 回合", "周瑜"])
        self.assertEqual((stage._text, stage._targets, [face.card()["name"] for face in stage._faces if face.isVisible()]),
                         ("周瑜使用【杀】", "→ 甘宁", ["杀"]))
        self.assertEqual((view.height(), stage.geometry().height()), (tall, tall - 152))
        self.assertEqual(row(), [("AI4", 592, 255, seat_ui.BROAD), ("AI3", 589, 0, seat_ui.BROAD),
                                        ("AI1", 296, 0, seat_ui.BROAD), ("AI2", 3, 0, seat_ui.BROAD)])      # the first seat after mine at the foot of the right side
        # the discard sample is another game's stop since the 军争 deck (2026-12-23): 吕布 the lord, one card over the limit
        self.shown(made["discard"], (1136, 716))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), page.keys.btn_use.text(), keys(page), keys_at()),
                         ("弃牌阶段　手牌上限5张；当前6张，还需弃置1张。", "弃牌阶段", "手牌上限5张；当前6张，还需弃置1张。", [], "弃置",
                          [("取消", False)], [False, True, False, False]))   # the key is off (2026-12-31)
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 6 回合", "吕布"])
        self.assertEqual(phases(page)[3:], [("出牌", "PhaseDone"), ("弃牌", "PhaseOn"), ("结束", "Phase")])
        self.assertEqual(painted(page.my_plate, seat_ui), ["群", "主公", "吕布", "6", "A", "诸葛连弩", "防具", "+1 马", "5", "赤兔"])
        self.assertEqual((page.hand.size_name(), page.hand.whole(), sum(not face.isHidden() for face in page.hand._faces.values())), ("hand", False, 6))
        self.shown(made["spectate"], (1136, 716))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), keys(page), keys_at()),
                         ("你已经阵亡，正在观战。", "你已经阵亡，正在观战。", "", [], [("直接看结局", True)], [False, False, False, True]))
        self.assertEqual(words(page), ["尔虞我诈（五人身份）　中等", "第 28 回合", "孙权"])   # the 军争 deck
        self.assertEqual(phases(page), [("准备", "PhaseOn"), ("判定", "Phase"), ("摸牌", "Phase"), ("出牌", "Phase"), ("弃牌", "Phase"), ("结束", "Phase")])
        self.assertEqual((page.top_bar.btn_auto.isEnabled(), page.top_bar.btn_resign.isEnabled(), page.model()["hand"]), (False, False, []))
        self.assertEqual(painted(page.my_plate, seat_ui), ["蜀", "反贼", "诸葛亮", "0", "武器", "防具", "+1 马", "-1 马", "阵亡"])   # the 军争 deck
        self.shown(made["result"], (1136, 716))
        self.assertEqual((bar.context(), bar.hint(), bar.detail(), bar.options(), keys(page)), ("对局结束。", "对局结束。", "", [], []))
        self.assertEqual(words(page)[1:], ["对局结束", ""])
        self.assertEqual((keys_at(), phases(page)), ([False] * 4, [(name, "Phase") for name in page.top_bar.phase_chips()]))

    def test_the_duel_and_the_one_against_two_put_their_seats_where_they_are(self):
        """A duel and the game against two at 1136 x 772: the other seats as broad cards on the top row of the horseshoe (2026-12-20, the
        user's UI kit) -- the one of a duel in the middle of the table's width, the two of the other each in the middle of its half, the
        first after mine at the right --, the stage under them over the whole width, with the piles in its corner.  (Until the user's
        review of 2026-12-11 the one other seat stood over the middle of the table and two stood one at each side; in a row along the
        top with the piles at its left end from that day to 2026-12-20; the seats turned on 2026-12-16, the rule of the counter-clockwise
        order of play.)"""
        page = self.page
        view = page.table_view
        self.shown(self.duel, (1136, 772))
        self.assertEqual([(plate.seat()["id"], plate.seat()["order"], plate.x(), plate.y(), (plate.width(), plate.height()), plate.spec().across)
                          for plate in view.plates()],
                         [("AI1", 1, 293, 0, (295, 151), 133)])       # the card in the middle of 880, with its room of 3 (a size smaller since 2026-12-31: the console keeps the words' second line)
        self.assertEqual((view.geometry().x(), view.geometry().y(), view.geometry().width(), view._stage.geometry().y(), view._stage.geometry().width(),
                          view.layout_name()), (0, 52, 880, 159, 880, view_ui.AROUND))     # the stage: under the top row, the rest of the table (the console keeps the words' second line since 2026-12-31)
        self.assertEqual(view._stage.geometry().height(), view.height() - 159)
        self.assertEqual((page.action_bar.context(), page.action_bar.options()), (PLAYING, []))
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", True, False), ("jiuyuan", "tag", False, False)])
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["兵粮寸断", "五谷丰登", "火杀", "乐不思蜀", "杀", "火攻"])   # the 军争 deck
        self.assertEqual([page.hand.face(card["id"])._last for card in page.model()["hand"]], [False, False, False, False, False, True])   # the last card lies under none
        self.shown(self.two, (1136, 772))
        self.assertEqual([(plate.seat()["id"], plate.seat()["order"], plate.x(), plate.y()) for plate in view.plates()],
                         [("AI1", 1, 513, 0), ("AI2", 2, 73, 0)])                    # each in the middle of its half, the first after mine at the right
        self.assertEqual((view._stage.geometry().y(), view._stage.geometry().width()), (159, view.width()))   # the console keeps the words' second line since 2026-12-31
        self.assertEqual(len(page.model()["hand"]), 4)
        self.assertEqual([card["name"] for card in page.model()["hand"]],
                         ["寒冰剑", "杀", "杀", "决斗"])   # the 军争 deck

    def test_a_table_too_short_for_two_seats_over_each_other_has_them_in_a_row_along_the_top(self):
        """The icons sample (五谷丰登 answered with a card that is not in my hand: the card is in the tray) at the least size
        of the page: four seats as compact cards in two columns at the sides of the table, the stage between them and the
        piles in its corner (the table has not the room for the least broad card, 2026-12-20).  A long line in red under
        the hint makes the console taller -- the page with it -- and the table shorter than two compact cards over each
        other: the seats then stand in a row along the top, the stage is short, and the piles stay inside the table at the
        corner of the stage.  The line gone, the console is as it was and the page stays as tall as the line made it (a
        window gives the room back): the table is tall enough then for the least broad cards, three over the top row and one
        at the foot of the right side.  (Until the user's review of 2026-12-11 the seats stood in two rows and the piles
        stood at the right end of the row.)"""
        page = self.page
        view, bar = page.table_view, page.action_bar
        shown = self.shown(self.icons, (900, 560))
        self.assertEqual(([button.text() for button in shown], [text for text, _ in keys(page)]), ([], ["取消"]))   # the card shown is in the tray: no button on the hint, the key that answers beside the hand (2026-12-31)
        self.assertEqual((self.icons["request"]["prompt"], page.tray.isVisible(), view.layout_name()), ("harvest_pick", True, "columns"))
        self.assertEqual([(plate.seat()["order"], plate.x(), (plate.width(), plate.height()), plate.kind()) for plate in view.plates()],
                         [(1, 720, (114, 114), seat_ui.COMPACT), (2, 720, (114, 114), seat_ui.COMPACT),
                          (3, 0, (114, 114), seat_ui.COMPACT), (4, 0, (114, 114), seat_ui.COMPACT)])
        self.assertTrue(all(view.rect().contains(plate.geometry()) for plate in view.plates()))
        stage, piles = view._stage, view._piles
        self.assertEqual((view.geometry().x(), view.geometry().y(), view.geometry().width(), stage.geometry().x(), stage.geometry().width(), piles.geometry()),
                         (0, 52, 834, 122, 590, QRect(130, 8, 118, 94)))     # the stage between the two columns, the piles in its corner
        self.assertEqual((stage.geometry().y(), stage.geometry().height()), (0, view.height()))
        bar.note("这一步不行：" + "原因说得很长，" * 14)       # a line in red under the hint makes the console taller
        settle()
        self.assertEqual(view.layout_name(), "top")
        self.assertEqual([(plate.seat()["order"], plate.geometry().getRect()) for plate in view.plates()],
                         [(1, (673, 0, 114, 114)), (2, (464, 0, 114, 114)), (3, (256, 0, 114, 114)), (4, (47, 0, 114, 114))])
        self.assertEqual((view.geometry().x(), view.geometry().y(), view.geometry().width(), stage.geometry().x(), stage.geometry().width(), stage.geometry().y(),
                          piles.geometry()), (0, 52, 834, 0, 834, 122, QRect(8, 126, 118, 94)))   # the stage's corner, inside the table
        self.assertEqual(stage.geometry().height(), view.height() - 122)
        self.assertTrue(view.rect().contains(piles.geometry()) and stage.geometry().contains(piles.geometry()))
        self.assertTrue(stage.short())
        # the stage carries the pair (2026-12-19): the trick and the first card the harvest revealed, the short
        # stage showing both at the mini size; the tray holds the whole pool beside them
        self.assertEqual([face.size() for face in stage._faces if face.isVisible()], [QSize(52, 74)] * 2)
        self.assertTrue(all(stage.rect().contains(face.geometry()) for face in stage._faces if face.isVisible()))
        self.assertIn("五谷丰登", painted(stage, view_ui)[0])
        bar.note("")
        settle()
        self.assertEqual((view.layout_name(), page.size().height(), view.height()), (view_ui.AROUND, 611, 294))   # the words' second line kept whole since 2026-12-31: the red line has less to add
        self.assertEqual([plate.spec().across for plate in view.plates()], [106] * 4)   # the display font gives the row the room (the words' second line kept whole since 2026-12-31)
        self.assertEqual([plate.x() for plate in view.plates()], [566, 561, 283, 5])   # the row narrower since 2026-12-31 (the words' second line kept whole)
        self.assertEqual((stage.geometry().x(), stage.geometry().width(), piles.geometry()), (0, 558, QRect(8, 140, 118, 94)))   # the stage wider, the piles higher, since 2026-12-31

    def test_the_buttons_stay_whole_after_a_click_and_on_the_next_prompt_with_more_of_them(self):
        """The box of buttons on the line is measured from the buttons themselves.  One that was just added under a
        box already on the page said it was empty until the event loop came, and the box came out with no height: the
        button was clipped after its click drew the line again, and on a second prompt with several buttons.  (Until
        2026-12-11 the prompts that had picture buttons made these rows; their cards are arranged in the tray since,
        and the buttons of the line are words.)"""
        page, bar = self.page, self.page.action_bar
        page.resize(900, 560)
        settle()
        page.present(dict(self.order))
        settle()
        first = [button for button, _ in bar._buttons]
        self.assertEqual([(button.text(), inside(bar, button), button.icon().isNull()) for button in first], [("将剩余牌按原顺序置于牌堆底", True, True)])
        self.assertEqual((bar.flow_box.size(), first[0].size()), (first[0].size(), first[0].size()))
        first[0].click()                                      # the answer goes down: the line is drawn again
        settle()
        self.assertEqual([(button.text(), button.geometry(), inside(bar, button)) for button, _ in bar._buttons],
                         [("将剩余牌按原顺序置于牌堆底", first[0].geometry(), True)])
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), (["done"], True))
        page.present(dict(buttons_model()))                   # another prompt, with three buttons of words
        settle()
        buttons = [button for button, _ in bar._buttons]
        self.assertEqual([button.text() for button in buttons], ["将剩余牌按原顺序置于牌堆底", "下一张牌堆顶：五谷丰登 hearts:4", "下一张牌堆顶：乐不思蜀 hearts:6"])
        self.assertTrue(all(inside(bar, button) for button in buttons))   # whole within the line, in as many rows as they take
        self.assertGreaterEqual(bar.flow_box.height(), buttons[0].height())
        placed = [button.geometry() for button in buttons]
        bar._buttons[2][0].click()                              # the answer goes down: the line is drawn again
        settle()
        self.assertEqual((page.choice.chosen, [button.geometry() for button, _ in bar._buttons]), (["top:card:hearts_6_standard_2"], placed))
        self.assertTrue(all(inside(bar, button) for button, _ in bar._buttons))


# ---- a card as a picture ----------------------------------------------------------------------------------------


class CardTests(unittest.TestCase):

    def test_a_card_is_drawn_at_every_size_and_as_a_picture_for_a_button(self):
        theme = presenter.Theme.load()
        card = presenter.card_view("card:hearts_Q_standard_1", theme)
        self.assertEqual(card_ui.SIZES, {"hand": (104, 146), "small": (92, 129), "mini": (52, 74), "mid": (84, 118), "stage": (104, 146),
                                         "wide": (128, 180)})
        for name, (width, height) in card_ui.SIZES.items():
            face = card_ui.CardFace(name)
            self.assertEqual((face.width(), face.height(), face.sizeHint(), face.size_name()), (width, height, QSize(width, height), name))
            face.set_card(dict(card, name="青龙偃月刀", tag="武器"))
            face.show()
            APP.processEvents()
            image = face.grab().toImage()
            self.assertEqual((image.width(), image.height()), (width, height), name)
            face.close()
        pixmap = card_ui.card_pixmap(card)
        self.assertEqual((pixmap.width(), pixmap.height(), pixmap.devicePixelRatio()), (78, 110, 2.0))     # 39 × 55 on the screen
        self.assertEqual(card_ui.tooltip_of(card), "桃\u3000♥Q\n受伤时可对自己使用并回复1点体力；有人濒死时也可用来救援。")
        self.assertEqual(card_ui.tooltip_of(None), "")
        self.assertEqual((card_ui.SAFE, card_ui.WHOLE_NAME), (8, 11))
        for suit in ("spades", "hearts", "clubs", "diamonds"):
            box = card_ui.suit_path(suit).boundingRect()
            self.assertGreaterEqual((box.left(), box.top()), (0.0, 0.0), suit)
            self.assertLessEqual((box.right(), box.bottom()), (12.1, 12.1), suit)
            self.assertGreater(box.width(), 9.0, suit)

    def test_a_card_of_the_hand_is_seen_whole_or_as_a_strip_by_how_much_of_it_shows_and_the_last_one_whole(self):
        """A card of the hand that lies under the next one (the user's review of 2026-12-11: 牌少时整张，牌多时再叠 -- a hand
        is drawn with its cards whole wherever they fit, overlapped where they do not).  Seen 40 pixels, 桃 and 爪黄飞电 are
        the two cases: a name that fits on one line at a size that reads is written whole, with the suit and the rank over
        it (``seen`` says how much is seen); a name of four letters that would not is the strip that shows of it -- the
        suit and the rank on its first line and its name under them, as many letters on a line as are read there.  What
        is seen at other widths is ``test_nothing_a_card_writes...``'s to say (it is the font's).  The last card of the
        hand lies under none and shows its whole face, the tag of an equipment on it."""
        theme = presenter.Theme.load()
        # 爪黄飞电, a +1 horse: no picture the theme may use, and its name has four letters
        for card_id, strip, seen, whole in (("card:hearts_Q_standard_1", ["Q", "桃"], 40, ["Q", "桃"]),
                                            ("card:hearts_K_standard_1", ["K", "爪", "黄"], 0.0, ["K", "爪黄", "飞电", "+1 马"])):   # the rebuilt font writes 爪黄 on one line (2026-12-23)
            face = card_ui.CardFace("hand", None, strip=True)
            self.assertEqual((face.width(), face.height()), card_ui.SIZES["hand"])
            face.set_card(presenter.card_view(card_id, theme))
            face.set_reveal(40)                       # the next card of the hand lies over all but 40 pixels of it
            face.show()
            APP.processEvents()
            self.assertEqual((painted(face, card_ui), face.placed()["seen"]), (strip, seen), card_id)    # what shows once the next card lies over it
            face.set_last(True)                                           # the last card of the hand lies under none
            APP.processEvents()
            self.assertEqual((painted(face, card_ui), face.placed()["seen"]), (whole, 0.0), card_id)     # its whole face
            face.close()
    def test_a_card_says_it_is_dragged_past_the_distance_and_then_dropped_never_clicked(self):
        """A card of the hand that can be clicked, with the left button down on it: gone on under the distance a drag begins at
        (``QApplication.startDragDistance``, 10 pixels here) nothing is said; from that distance on ``dragged`` is given at every move
        with where the mouse is in the pixels of the screen, and the release there gives ``dragged`` once more and ``dropped`` -- never
        ``clicked``, wherever it is let go.  A press and a release without going on is a click; the right button is nothing, and a card
        that cannot be clicked says nothing of any of it.  (``tmp/probe_desk_card_expect.py`` of the round's folder, 2026-12-26.)"""
        face = card_ui.CardFace("hand")
        card_id = "card:hearts_J_standard_1"
        face.set_card(presenter.card_view(card_id, presenter.Theme.load()))
        face.set_clickable(True)
        heard = {"clicked": [], "dragged": [], "dropped": []}
        face.clicked.connect(heard["clicked"].append)
        face.dragged.connect(lambda card, where: heard["dragged"].append((card, where.x(), where.y())))
        face.dropped.connect(lambda card, where: heard["dropped"].append((card, where.x(), where.y())))
        far = QApplication.startDragDistance()
        centre = face.rect().center()
        self.assertEqual((far, centre), (10, QPoint(51, 72)))

        def mouse(kind, to, button, buttons):
            # as Qt numbers them: where the mouse is on the screen is where it is on the card and 500, 300 more
            APP.sendEvent(face, QMouseEvent(kind, QPointF(to), QPointF(to.x() + 500, to.y() + 300), button, buttons, Qt.NoModifier))

        def clear():
            for said in heard.values():
                said.clear()

        quiet = {"clicked": [], "dragged": [], "dropped": []}
        mouse(QEvent.MouseButtonPress, centre, Qt.LeftButton, Qt.LeftButton)
        mouse(QEvent.MouseMove, centre + QPoint(far // 2, 0), Qt.NoButton, Qt.LeftButton)
        self.assertEqual((heard, face.dragging()), (quiet, False))                           # under the distance
        mouse(QEvent.MouseMove, centre + QPoint(far, 0), Qt.NoButton, Qt.LeftButton)
        self.assertEqual(heard, dict(quiet, dragged=[(card_id, 561, 372)]))                  # the distance itself
        clear()
        mouse(QEvent.MouseMove, centre + QPoint(far + 1, 3), Qt.NoButton, Qt.LeftButton)
        self.assertEqual(heard, dict(quiet, dragged=[(card_id, 562, 375)]))
        face.set_dragging(True)                                # what the page says while the copy is carried
        self.assertEqual((face.dragging(), card_ui.DRAGGED_OPACITY, painted(face, card_ui)[:2]), (True, 0.4, ["J", "杀"]))
        clear()
        mouse(QEvent.MouseButtonRelease, centre + QPoint(far + 1, 3), Qt.LeftButton, Qt.NoButton)
        self.assertEqual(heard, dict(quiet, dragged=[(card_id, 562, 375)], dropped=[(card_id, 562, 375)]))     # not a click
        clear()
        mouse(QEvent.MouseButtonRelease, centre, Qt.LeftButton, Qt.NoButton)                 # no press before it: nothing
        self.assertEqual(heard, quiet)
        mouse(QEvent.MouseButtonPress, centre, Qt.LeftButton, Qt.LeftButton)
        mouse(QEvent.MouseButtonRelease, centre, Qt.LeftButton, Qt.NoButton)
        self.assertEqual(heard, dict(quiet, clicked=[card_id]))                              # a click
        clear()
        mouse(QEvent.MouseButtonPress, centre, Qt.RightButton, Qt.RightButton)
        mouse(QEvent.MouseMove, centre + QPoint(far + 20, 0), Qt.NoButton, Qt.RightButton)
        mouse(QEvent.MouseButtonRelease, centre + QPoint(far + 20, 0), Qt.RightButton, Qt.NoButton)
        self.assertEqual(heard, quiet)                                                       # the right button
        mouse(QEvent.MouseButtonPress, centre, Qt.LeftButton, Qt.LeftButton)
        mouse(QEvent.MouseMove, centre + QPoint(far + 1, 0), Qt.NoButton, Qt.LeftButton)
        clear()
        mouse(QEvent.MouseButtonRelease, centre + QPoint(-50, -50), Qt.LeftButton, Qt.NoButton)   # let go off the card after a drag
        self.assertEqual(heard, dict(quiet, dragged=[(card_id, 501, 322)], dropped=[(card_id, 501, 322)]))      # the release's own place
        clear()
        face.set_clickable(False)
        mouse(QEvent.MouseButtonPress, centre, Qt.LeftButton, Qt.LeftButton)
        mouse(QEvent.MouseMove, centre + QPoint(far + 1, 0), Qt.NoButton, Qt.LeftButton)
        mouse(QEvent.MouseButtonRelease, centre + QPoint(far + 1, 0), Qt.LeftButton, Qt.NoButton)
        self.assertEqual(heard, quiet)                                                       # a card that cannot be clicked

# ---- the face of a card: its rank in black, nothing over its border ------------------------------------------------


def lies_in(inside: QRectF, left: float, top: float, right: float, bottom: float) -> bool:
    """Whether the rectangle ``inside`` lies within the one from ``(left, top)`` to ``(right, bottom)``."""
    return (inside.left() >= left - 0.01 and inside.top() >= top - 0.01
            and inside.right() <= right + 0.01 and inside.bottom() <= bottom + 0.01)


def darkest(image, box: QRectF, ratio: float = 1.0) -> QColor:
    """The darkest pixel of ``image`` inside ``box`` (in the widget's own pixels): the strokes of dark letters."""
    best = None
    for y in range(max(0, round(box.top() * ratio)), min(image.height(), round(box.bottom() * ratio) + 1)):
        for x in range(max(0, round(box.left() * ratio)), min(image.width(), round(box.right() * ratio) + 1)):
            colour = image.pixelColor(x, y)
            if best is None or colour.lightness() < best.lightness():
                best = colour
    return best


def has_colour(image, box: QRectF, colour: QColor, far: int = 1, ratio: float = 1.0) -> bool:
    """Whether a pixel of ``image`` inside ``box`` (in the widget's own pixels) is ``colour``, within ``far`` in every
    channel."""
    channels = (colour.red(), colour.green(), colour.blue())
    for y in range(max(0, round(box.top() * ratio)), min(image.height(), round(box.bottom() * ratio) + 1)):
        for x in range(max(0, round(box.left() * ratio)), min(image.width(), round(box.right() * ratio) + 1)):
            found = image.pixelColor(x, y)
            if all(abs(getattr(found, part)() - value) <= far for part, value in zip(("red", "green", "blue"), channels)):
                return True
    return False


def washed(paper: QColor, over: tuple) -> QColor:
    """``paper`` with the colour ``over`` (red, green, blue, alpha) laid over it."""
    return QColor(*[round(getattr(paper, part)() * (255 - over[3]) / 255 + value * over[3] / 255)
                    for part, value in zip(("red", "green", "blue"), over)])


class HitWordsTests(unittest.TestCase):
    """What a page writes for a moment on the card of a seat that lost vigour: what the rules said of it without the
    seat's own name (``stage["lines"]``, 2026-12-13, the user's seventh list) -- the card is its own; a target the
    sentence is not of keeps the whole line, and where nothing was said the word of the action stands in."""

    def test_hit_words_says_the_sentence_of_the_seat_without_its_name(self):
        model = {"stage": {"targets": ["P1", "AI1"], "damage": True,
                           "line": "甘宁受到孙权造成的1点杀伤害，体力降至3。",
                           "lines": {"AI1": "受到孙权造成的1点杀伤害，体力降至3。"},
                           "text": "杀"}}
        self.assertEqual(view_ui.hit_words(model, "AI1"), "受到孙权造成的1点杀伤害，体力降至3。")
        self.assertEqual(view_ui.hit_words(model, "P1"), "甘宁受到孙权造成的1点杀伤害，体力降至3。")
        self.assertEqual(view_ui.hit_words({"stage": {"targets": ["P1"], "damage": True, "line": "", "text": "杀"}},
                                           "P1"), "杀")


class FaceTests(PageCase):
    """How a card looks on a page with the art of the theme (the user's ask and review of 2026-12-11): nothing a card
    writes touches or crosses its border, in any size it is drawn in and however much of it is seen in the hand; the
    rank is written in ink and the sign of the suit in the colour of the suit; a card shows the picture the theme has
    as far as it is seen; a card nothing can be done with is greyed and still paper; a seat's card writes what it has
    equipped on a chip for each card, the word of a slot that holds nothing in grey where its chip would be, and its vigour
    as a row of dots; the log shows the sign of a suit, never its word.

    These are cards without a face -- paper, with the picture of the theme in a window where it has one --: what a model says
    that was written before 2026-12-20, when fourteen kinds of card had a picture and the rest none (``before_faces``), and what
    a model of a theme without a ``faces.json`` says still.  A card whose picture is the whole front of it, as every card of the
    default theme is since that day, is ``FacePictureTests``'s."""

    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()
        # the 108 of the rules: the twenty of the pack 万象天境 have no face yet and are paper cards (``tests/test_environment_pages.py``)
        cls.cards = [before_faces(view) for view in (presenter.card_view(card_id, cls.theme)
                                                    for card_id in sorted(card.definition_id for card in card_data.CARD_DEFINITIONS))
                     if view is not None]

    def card_of(self, name: str, suit: str) -> dict:
        return next(view for view in self.cards if view["name"] == name and view["suit"] == suit)

    EQUIPPED = ("card:diamonds_A_standard_1", "card:clubs_2_standard_1", "card:clubs_5_standard_1", "card:hearts_5_standard_2")
    """诸葛连弩♦A, 八卦阵♣2, 的卢♣5, 赤兔♥5: what the person's seat wears in the models of a seat's card below."""

    def discard_seat(self) -> dict:
        """The discard sample with the person's seat wearing all four cards above.  (Until 2026-12-23 the sample itself
        was 张飞 as the lord with all four slots filled, at the 45th turn of the fourth game from ``BASE_SEED``; since
        the person is asked of the 八卦阵 alone before any 闪, the frozen computer answering that seat judges first and
        the game goes another way, and the sample is 刘备 with a weapon alone at the 10th turn of the next game.  The
        pins of the seat's card were written for a seat with every slot filled, so the cards are put on it here.)"""
        shown = json.loads(json.dumps(sample_views.build(self.theme)["discard"]))
        mine = next(seat for seat in shown["seats"] if seat["me"])
        mine["equips"] = [presenter.card_view(card_id, self.theme) for card_id in self.EQUIPPED]
        for slot, card in zip(mine["slots"], mine["equips"], strict=True):
            slot["card"] = card
        return shown

    def holder(self, colour: str = "") -> QWidget:
        """A shown widget for the faces of cards to lie on, with the art of the page; its background is ``colour``."""
        holder = QWidget()
        holder.art = self.page.art                    # what ``art.of`` looks for: the holder stands for a page
        holder.setStyleSheet(f"background: {colour};" if colour else "")
        holder.resize(240, 140)
        holder.show()
        settle()
        self.addCleanup(holder.deleteLater)
        self.addCleanup(holder.close)
        return holder

    @staticmethod
    def face(holder: QWidget, view: dict, *, strip: bool = False, reveal: float = 0.0, last: bool = False, dim: bool = False):
        face = card_ui.CardFace("hand", holder, strip=strip)
        face.set_card(view)
        face.set_reveal(reveal)
        face.set_last(last)
        face.set_state(dim=dim)
        face.move(10, 10)
        face.show()
        APP.processEvents()
        return face

    def look(self, placed: dict, height: int, label: tuple, whole: bool, name: str = "") -> None:
        """One card as ``place`` put it: nothing over an edge (``SAFE`` from the edges of the card; in a strip, short
        of the card that lies over it), none of it on another; and what a whole face shows, it shows whole."""
        left, right = placed["safe"]
        top, bottom = card_ui.SAFE * placed["unit"], height - card_ui.SAFE * placed["unit"]
        written = [(where, card_ui.ink_of(placed[where])) for where in ("rank", "tag") if placed[where] is not None]
        written += [("name", card_ui.ink_of(line)) for line in placed["name"]]
        for where, box in written:
            self.assertTrue(lies_in(box, left, top, right, bottom),
                            (label, "the " + where, box.getRect(), (left, top, right, bottom)))
        sign = placed["glyph"]
        if sign is not None:
            self.assertTrue(lies_in(sign, left, top, right, bottom), (label, "the sign of the suit"))
        if placed["chip"] is not None:
            self.assertTrue(lies_in(placed["chip"], left, top, right, bottom), (label, "the chip of the tag"))
        under = sign.bottom() if sign is not None else top
        if placed["rank"] is not None:
            box = card_ui.ink_of(placed["rank"])
            self.assertTrue(box.top() >= under - 0.5 or sign is None or box.left() >= sign.right(), (label, "the rank on the sign"))
            under = max(under, box.bottom())
        for line in placed["name"]:
            box = card_ui.ink_of(line)
            self.assertTrue(box.top() >= under - 0.5, (label, "the name on what is above it", box.top(), under))
            under = max(under, box.bottom())
        if placed["tag"] is not None:
            self.assertTrue(card_ui.ink_of(placed["tag"]).top() >= under - 0.5, (label, "the tag on the name"))
        if whole:
            self.assertIsNotNone(placed["rank"], (label, "the rank is not written"))
            self.assertEqual("".join(line.words for line in placed["name"]), name, (label, "the name is not written whole"))

    def test_nothing_a_card_writes_touches_or_crosses_its_border_in_any_size(self):
        """Every card of the data, in the sizes a page draws it in, as a whole face with the picture the theme has for it
        and without one: the rank, the name, the tag, the sign of the suit and the chip lie inside the box nothing is
        written outside, and none of them lies on another -- by what the glyphs cover (``ink_of``), in the font the page
        gives its cards and in the default one.  A whole face writes its rank and its whole name.

        The same of every card seen from 8 to 80 pixels (the user's review of 2026-12-11: 牌少时整张，牌多时再叠 -- a card
        of the hand lies under the next one as far as it must): nothing crosses whatever is seen.  A card whose name
        fits on one line at a size that reads (``WHOLE_NAME``) is seen -- its whole name on one line and a window for the
        picture the theme has for it, with its rank and the sign of its suit where there is room for them; seen less, it
        is a strip: the first letters of its name, two on a line (the rank alone as the first line where the two do not
        go together), nothing where even a letter would be too small to read -- and no picture."""
        hand_height = card_ui.SIZES["hand"][1]
        self.assertEqual(len(self.cards), 160)   # the 军争 deck: 160 cards (2026-12-23)
        self.assertGreater(sum(1 for view in self.cards if self.page.art.has(view["art"])), 50)
        for font in (self.page.font(), APP.font()):
            for size, (_, height) in card_ui.SIZES.items():
                for view in self.cards:
                    for pictures in (self.page.art, None):
                        placed = card_ui.place(view, size, 0.0, pictures, font)
                        self.look(placed, height, (size, view["name"], pictures is not None), True, view["name"])
                        self.assertEqual(placed["window"] is not None, pictures is not None and self.page.art.has(view["art"]))
            for view in self.cards:
                for reveal in (80, 64, 60, 56, 52, 48, 44, 40, 36, 32, 30, 28, 24, 20, 16, 12, 8):
                    placed = card_ui.place(view, "hand", reveal, self.page.art, font)
                    name = view["name"]
                    where = ("strip", reveal, name)
                    self.look(placed, hand_height, where, False, name)
                    lines = [line.words for line in placed["name"]]
                    if placed["seen"]:
                        self.assertEqual(lines, [name], where)
                        self.assertEqual(placed["window"] is not None, self.page.art.has(view["art"]), where)
                        continue
                    self.assertIsNone(placed["window"], where)
                    if placed["rank"] is None and lines and lines[0] == view["rank"]:
                        lines = lines[1:]                        # the first line is the rank alone
                    self.assertTrue(name.startswith("".join(lines)) and all(len(line) <= 2 for line in lines), (where, lines))

    def test_the_first_line_of_a_card_is_the_sign_of_its_suit_and_its_rank_in_black(self):
        """On a card of every size, and on a strip of the hand: the rank is written in ink -- never in the colour of
        the page's words, which no one could read on paper -- and the sign of the suit beside it in the colour of the
        suit.  Read off pictures taken offscreen, inside what the letters cover."""
        tokens = theme_ui.TOKENS
        self.assertNotEqual(tokens["ink"], tokens["text"])
        holder = self.holder()
        for name, suit in (("杀", "spades"), ("杀", "clubs"), ("桃", "hearts"), ("闪", "diamonds")):
            sign = QColor(tokens["red_suit"] if suit in ("hearts", "diamonds") else tokens["black_suit"])
            for size in card_ui.SIZES:
                view = self.card_of(name, suit)
                face = card_ui.CardFace(size, holder)
                face.set_card(view)
                face.move(10, 10)
                face.show()
                APP.processEvents()
                image, placed, ratio = face.grab().toImage(), face.placed(), face.devicePixelRatioF()
                # black: no stroke of it is far from the ink of the theme (a thin stroke of a small letter is greyed at
                # its edge); on paper in the colour of the page's words, as the rank once was, the darkest pixel is paper
                self.assertLess(darkest(image, card_ui.ink_of(placed["rank"]), ratio).lightness(), QColor(tokens["ink"]).lightness() + 25,
                                (name, suit, size))
                self.assertTrue(has_colour(image, placed["glyph"], sign, 1, ratio), (name, suit, size))
                face.close()
            face = self.face(holder, self.card_of(name, suit), strip=True, reveal=40)      # seen 40 pixels: a strip of the hand
            image, placed, ratio = face.grab().toImage(), face.placed(), face.devicePixelRatioF()
            self.assertLess(darkest(image, card_ui.ink_of(placed["rank"]), ratio).lightness(), QColor(tokens["ink"]).lightness() + 25,
                            (name, suit, "strip"))
            self.assertTrue(has_colour(image, placed["glyph"], sign, 1, ratio), (name, suit, "strip"))
            face.close()

    def test_a_card_shows_the_picture_the_theme_has_as_far_as_it_is_seen_and_a_strip_seen_too_little_is_paper(self):
        """The user's review of 2026-12-11 (牌少时整张，牌多时再叠): the cards of the hand lie side by side, whole, where they
        fit, and under one another as far as they must where they do not.  A card shows the picture the theme has for it
        in as far as it is seen -- the last card, that lies under none, on its whole face, and one that lies under the
        next wherever its name is read (a window for the picture; nothing less is a strip); a strip seen too little for
        that is paper with its words on it, whatever picture the theme has; and a card the theme has no picture for is paper
        in every case (until 2026-12-19: 杀, the equipment and the horses; here as a model of that day says them).  Nothing is
        see-through: on a ground of magenta every pixel under the words is paper or the picture."""
        holder = self.holder("#ff00ff")                # nothing a card has: a pixel that were see-through would show it
        paper = QColor(theme_ui.TOKENS["paper"])
        with_picture = [view for view in self.cards if self.page.art.has(view["art"])]
        self.assertEqual((len(with_picture), len(self.cards) - len(with_picture)), (75, 85))   # the 军争 deck: more cards of the kinds that have a window (2026-12-23)
        self.assertTrue(all("face" not in view for view in self.cards))
        for view in self.cards:
            for last, reveal, under_words in ((True, 0.0, ((10, 110), (52, 116), (94, 110), (94, 124))), (False, 40, ((30, 110), (60, 120), (20, 132), (90, 110))),
                                              (False, 24, ((30, 110), (60, 120), (20, 132), (90, 110))), (False, 20, ((30, 110), (60, 120), (20, 132), (90, 110)))):
                face = self.face(holder, view, strip=not last, reveal=reveal, last=last)
                placed = face.placed()
                image, ratio = face.grab().toImage(), face.devicePixelRatioF()
                window, where = placed["window"], (view["name"], last, reveal)
                # the picture where the theme has one and the card is seen enough for it; where it is seen, its whole name on one line
                self.assertEqual(window is not None, bool(self.page.art.has(view["art"]) and (last or placed["seen"])), where)
                if placed["seen"]:
                    self.assertEqual([line.words for line in placed["name"]], [view["name"]], where)
                if window is not None:                  # the picture lies in its window from its top left corner
                    picture = self.page.art.scaled(view["art"], window.size().toSize(), ratio).toImage()
                    for x, y in ((30, 70), (24, 110), (40, 100)):
                        self.assertTrue(within(image.pixelColor(round(x * ratio), round(y * ratio)),
                                               picture.pixelColor(round((x - window.left()) * ratio), round((y - window.top()) * ratio)), 3), (where, x, y))
                else:                                  # paper under its words
                    for x, y in under_words:
                        self.assertEqual(image.pixelColor(round(x * ratio), round(y * ratio)).name(), paper.name(), (where, x, y))
                face.close()

    def test_a_card_nothing_can_be_done_with_is_greyed_and_still_paper(self):
        """Greyed, never see-through: the colour of the card is its paper under a grey wash, not the colour of what
        lies behind it; a card something can be done with is paper there."""
        holder = self.holder("#ff00ff")
        tokens = theme_ui.TOKENS
        view = self.card_of("杀", "spades")
        for dim in (False, True):
            face = self.face(holder, view, dim=dim)
            found = (pixel(face, 85, 60), pixel(face, 85, 80))
            if dim:
                for colour in found:
                    self.assertTrue(within(colour, washed(QColor(tokens["paper"]), card_ui.DIM), 1), colour.name())
                    self.assertFalse(within(colour, QColor("#ff00ff"), 60), colour.name())
            else:
                self.assertEqual([colour.name() for colour in found], [tokens["paper"]] * 2)
            face.close()

    def test_a_seats_card_writes_what_it_has_equipped_on_a_chip_for_each_card(self):
        """A seat's card (the user's review of 2026-12-11: a portrait with the kingdom and the role as badges over its corners,
        the name under it, the vigour as a row of dots, how many cards it holds, and what it has equipped as chips): for
        each slot that holds a card a chip -- the sign of its suit (a red suit lit, a black one in the colour of the card's
        words), its rank and the card's name; a slot that holds nothing says nothing under the mouse (the word of the
        slot is the tool tip of the chip of a card, never written beside one; since 2026-12-12 the word of an empty slot
        stands in grey where its chip would be -- ``test_a_slot_of_the_equipment_that_holds_nothing_…``).
        The rows of the card add up to its height, the cells of the four slots to the row of the equipment."""
        tokens = theme_ui.TOKENS
        shown = self.discard_seat()
        mine = next(seat for seat in shown["seats"] if seat["me"])
        mine["hp"] = mine["max_hp"] = 5                 # five of five, what the pins below were written for
        self.page.present(shown)
        settle()
        plate = self.page.my_plate
        slots = plate.seat()["slots"]
        spec = seat_ui.SPECS[seat_ui.STANDARD]
        self.assertEqual([slot["card"]["name"] if slot["card"] else None for slot in slots], ["诸葛连弩", "八卦阵", "的卢", "赤兔"])
        self.assertEqual([(slot["card"]["suit"], slot["card"]["rank"]) for slot in slots if slot["card"]],
                         [("diamonds", "A"), ("clubs", "2"), ("clubs", "5"), ("hearts", "5")])
        self.assertEqual(painted(plate, seat_ui),
                         ["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔"])   # the 军争 deck: the made discard's seat (2026-12-23)
        self.assertEqual((plate.width(), plate.height(), plate.kind(), plate.card_rect().getRect()), (146, 182, seat_ui.STANDARD, (3.0, 3.0, 140.0, 176.0)))
        self.assertEqual({name: box.getRect() for name, box in plate.rows().items()},
                         {"portrait": (9.0, 9.0, 128.0, 88.0), "name": (9.0, 97.0, 128.0, 20.0), "vigour": (9.0, 117.0, 128.0, 18.0), "equip": (9.0, 135.0, 128.0, 36.0)})
        self.assertEqual([cell.getRect() for cell in seat_ui.equip_cells(spec)],
                         [(6.0, 132.0, 62.0, 18.0), (72.0, 132.0, 62.0, 18.0), (6.0, 150.0, 62.0, 18.0), (72.0, 150.0, 62.0, 18.0)])
        image, ratio = plate.grab().toImage(), plate.devicePixelRatioF()
        tips = []
        for index, slot in enumerate(slots):
            cell = seat_ui.equip_cells(spec)[index]
            chip = seat_ui.equip_chip(cell, spec)           # as wide as its cell on this card (``equip_chip``)
            middle = chip.center().y()
            tips.append(plate._tip_at(QPoint(int(chip.center().x()), int(middle))))
            if slot["card"] is None:
                continue
            sign = QRectF(chip.left() + seat_ui.CHIP_LEAD, middle - seat_ui.GLYPH / 2, seat_ui.GLYPH, seat_ui.GLYPH)
            own = QColor(tokens["red_suit_lit"] if slot["card"]["red"] else tokens["text"])
            other = QColor(tokens["text" if slot["card"]["red"] else "red_suit_lit"])
            self.assertTrue(has_colour(image, sign, own, 1, ratio), (slot, own))
            self.assertFalse(has_colour(image, sign, other, 0, ratio), slot)
        self.assertEqual(tips, ["武器：诸葛连弩（♦A）：范围1；装备后，出牌阶段使用【杀】没有次数限制。",
                                "防具：八卦阵（♣2）：防具；需要使用或打出【闪】时可判定，红色视为打出无色【闪】。",
                                "+1 马：的卢（♣5）：+1马；其他角色到你的距离+1。",
                                "-1 马：赤兔（♥5）：-1马；你到其他角色的距离−1。"])
        self.assertEqual(plate._tip_at(QPoint(12, 124)), "体力 5/5")             # the row of the vigour says how much there is
        self.assertEqual(plate._tip_at(QPoint(12, 30)), "")                      # the portrait says nothing

    def test_a_slot_of_the_equipment_that_holds_nothing_has_the_word_of_the_slot_in_grey_on_the_whole_card_and_nothing_on_the_compact_one(self):
        """The user's sixth list (2026-12-12), item 6: “当前装备区空时，会感觉角色卡有一块不自然的空白，可以想办法填补，但是削弱存在感。比如用与真实装备反差的灰色label”.
        On the whole card a slot that holds nothing has the word of the slot where its chip would be, in the colour of what
        is disabled, and no chip: in every state the card is shown in -- while what the seat lost stands over its portrait,
        once it has fallen -- and nothing is said under the mouse there.  The compact card has not the room for it and paints
        nothing, as the whole card did from 2026-12-11 to that day; the broad card (the other seats since 2026-12-20, the user's
        UI kit) names its slots as the whole card does."""
        tokens = theme_ui.TOKENS
        made = sample_views.build(self.theme)
        page = self.page
        shown = self.discard_seat()
        mine = next(seat for seat in shown["seats"] if seat["me"])
        mine["hp"] = mine["max_hp"] = 5                 # five of five, what the pins below were written for
        mine["slots"][2]["card"] = None                 # and an empty +1 slot: the word of it is what this test is about
        words = ["群", "主公", "吕布", "5", "A", "诸葛连弩", "2", "八卦阵", "+1 马", "5", "赤兔"]   # the 军争 deck: the made discard's seat
        page.present(shown)
        settle()
        plate, spec = page.my_plate, seat_ui.SPECS[seat_ui.STANDARD]
        self.assertEqual([(word, colour) for word, colour in painted_in(plate, seat_ui) if colour == tokens["disabled"]],
                         [("+1 马", tokens["disabled"])])                                   # the word of the one empty slot, and nothing else, in grey
        cell = seat_ui.equip_cells(spec)[2]
        self.assertEqual(plate._tip_at(QPoint(int(cell.center().x()), int(cell.center().y()))), "")   # nothing under the mouse there
        plate.hit("大乔受到许褚造成1点南蛮入侵伤害，体力降至2。")
        settle()
        said = painted(plate, seat_ui)
        self.assertEqual((said[:-1], said[-1].startswith("大乔受到许褚造成"), said[-1].endswith("…")),
                         (["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "+1 马", "5", "赤兔"], True, True))   # the 军争 deck: the made discard's seat
        plate._bubble_gone()                                # what the seat lost goes before the next model is looked at
        settle()
        # a seat with nothing equipped that has fallen (a spectator's stop): every slot named
        page.present(json.loads(json.dumps(made["spectate"])))
        settle()
        dead, slots = ["蜀", "反贼", "诸葛亮", "0", "武器", "防具", "+1 马", "-1 马", "阵亡"], ("武器", "防具", "+1 马", "-1 马")   # the 军争 deck
        self.assertEqual((painted(plate, seat_ui), [colour for word, colour in painted_in(plate, seat_ui) if word in slots]), (dead, [tokens["disabled"]] * 4))
        page.resize(900, 560)
        APP.processEvents()
        settle()
        self.assertEqual((plate.kind(), painted(plate, seat_ui)), (seat_ui.STANDARD, dead))     # my card stays the whole one
        others = page.table_view.plates()
        self.assertEqual([other.kind() for other in others], [seat_ui.BROAD] * len(others))
        # ... and on the broad card: every slot that holds nothing has its word (one that holds a card has the chip of it)
        self.assertTrue(all(slot["name"] in painted(other, seat_ui) for other in others for slot in other.seat()["slots"] if slot["card"] is None),
                        [(other.seat()["hero"]["name"], painted(other, seat_ui)) for other in others])

    def test_the_vigour_is_a_row_of_dots_under_the_name_and_what_a_seat_lost_stands_for_a_moment_on_a_band(self):
        """The vigour of a seat is a row of dots under its name, the first as many filled as it has (the user's review of
        2026-12-11: 体力用横向圆点), written in no word; five is the most a row holds, more are written x/y (no seat has more
        than five -- a skill can only lower the most).  A seat that has fallen says 阵亡 over its portrait.  What a seat
        lost, for a moment, stands on a dark band over the lower half of its portrait, in the colour of danger, cut short
        where it is longer than the band is wide, while the dots and the chips of its equipment are still painted.  A
        card it has equipped that is marked 切裂 (利刃) has its name struck out; a seat turned over has its portrait
        hatched.  (Until the user's fifth list of 2026-12-11 the vigour was a line under the name, then a column at the
        right of the plate with a thin line between two slots.)"""
        tokens = theme_ui.TOKENS
        made = sample_views.build(self.theme)
        made["discard"] = self.discard_seat()           # the person's seat with every slot filled, all down this test
        spec = seat_ui.SPECS[seat_ui.STANDARD]
        shown = json.loads(json.dumps(made["discard"]))
        mine = next(seat for seat in shown["seats"] if seat["me"])
        mine["hp"] = mine["max_hp"] = 5                 # five of five, what the pins below were written for
        self.page.present(shown)
        settle()
        plate = self.page.my_plate
        self.assertEqual((plate.seat()["hp"], plate.seat()["max_hp"], seat_ui.POINTS), (5, 5, 5))
        self.assertEqual([(point.x(), point.y()) for point in seat_ui.dot_centres(spec, 5)],
                         [(13.0, 123.0), (28.0, 123.0), (43.0, 123.0), (58.0, 123.0), (73.0, 123.0)])
        self.assertEqual(seat_ui.dot_centres(spec, 1), [QPointF(13.0, 123.0)])
        self.assertEqual(lines_drawn(plate, seat_ui), [])

        def dots() -> list[bool]:
            image, ratio = plate.grab().toImage(), plate.devicePixelRatioF()
            return [has_colour(image, QRectF(centre.x() - 4, centre.y() - 4, 8, 8), QColor(tokens["success"]), 1, ratio)
                    for centre in seat_ui.dot_centres(spec, plate.seat()["max_hp"])]

        self.assertEqual(dots(), [True] * 5)                                  # five of five
        self.assertEqual(painted(plate, seat_ui), ["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔"])   # the 军争 deck
        self.page.present(json.loads(json.dumps(made["prompt"])))
        settle()
        self.assertEqual((plate.seat()["hp"], plate.seat()["max_hp"]), (4, 4))
        self.assertEqual(dots(), [True, True, True, True])                    # four of four (the 军争 deck)
        # a seat that has fallen: 阵亡 over its portrait, and no cards said to be held
        fallen = json.loads(json.dumps(made["discard"]))
        mine = next(seat for seat in fallen["seats"] if seat["me"])
        mine["alive"], mine["hp"] = False, 0
        self.page.present(fallen)
        settle()
        self.assertEqual(painted(plate, seat_ui), ["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔", "阵亡"])   # the 军争 deck: the sample's seat wears all four now
        self.assertEqual(lines_drawn(plate, seat_ui), [])
        # more points than the row holds: x/y, in the colour of success while the seat lives
        seven = json.loads(json.dumps(made["discard"]))
        mine = next(seat for seat in seven["seats"] if seat["me"])
        mine["hp"], mine["max_hp"] = 6, 7
        self.page.present(seven)
        settle()
        self.assertEqual(painted(plate, seat_ui),
                         ["群", "主公", "吕布", "6/7", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔"])   # the 军争 deck
        image, ratio = plate.grab().toImage(), plate.devicePixelRatioF()
        tally = QRectF(6, 106, 46, 18)   # the count of the hand sits higher in the display font
        self.assertEqual([has_colour(image, tally, QColor(tokens[colour]), 1, ratio) for colour in ("success", "danger", "text")], [True, False, True])   # the count of the hand stands in the row too (the 军争 deck)
        # what the seat lost, for a moment: on a dark band over the lower half of its portrait; the dots and the equipment still
        self.page.present(shown)
        settle()
        plate.hit("大乔受到许褚造成的1点南蛮入侵伤害，体力降至2。")
        settle()
        said = painted(plate, seat_ui)
        self.assertEqual((said[:-1], said[-1].startswith("大乔受到许褚造成"), said[-1].endswith("…")),
                         (["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔"], True, True))   # cut short where it is longer than the band; the 军争 decks wide
        window = plate.rows()["portrait"]
        band = QRectF(window.left() + 2, window.center().y(), window.width() - 4, window.height() / 2 - 2)
        self.assertEqual(band.getRect(), (11.0, 53.0, 124.0, 42.0))
        image = plate.grab().toImage()
        self.assertTrue(has_colour(image, band.adjusted(2, 2, -2, -2), QColor(12, 17, 25), 14, ratio))
        self.assertTrue(has_colour(image, band, QColor(tokens["danger"]), 1, ratio))
        self.assertTrue(has_colour(image, QRectF(9, 119, 80, 8), QColor(tokens["success"]), 1, ratio))
        self.assertTrue(has_colour(image, QRectF(6, 132, 128, 36), QColor(tokens["text"]), 1, ratio))   # the chips of the equipment are still painted
        plate._bubble_gone()
        settle()
        self.assertEqual(painted(plate, seat_ui), ["群", "主公", "吕布", "6", "A", "诸葛连弩", "2", "八卦阵", "5", "的卢", "5", "赤兔"])   # the 军争 deck
        # a card marked 切裂 in the equipment: its name is struck out
        cut = json.loads(json.dumps(made["discard"]))
        mine = next(seat for seat in cut["seats"] if seat["me"])
        mine["cut"] = dict(mine["slots"][0]["card"])
        self.page.present(cut)
        settle()
        strike = lines_drawn(plate, seat_ui)
        self.assertEqual((len(strike), strike[0][1:]), (1, (tokens["danger"], 255)))
        cell = seat_ui.equip_cells(spec)[0]
        (x1, y1, x2, y2) = strike[0][0]
        self.assertTrue(y1 == y2 == cell.center().y() and cell.left() < x1 < x2 <= cell.right() - 1, (strike, cell.getRect()))   # through the name on the first chip
        turned = json.loads(json.dumps(made["discard"]))
        next(seat for seat in turned["seats"] if seat["me"])["turned"] = True
        self.page.present(turned)
        settle()
        self.assertEqual(len(lines_drawn(plate, seat_ui)), 26)                 # its portrait is hatched

    def test_the_log_shows_the_sign_of_a_suit_and_the_rank_after_it(self):
        """A line of the log as the log panel draws it: the words of the rules, and where they wrote the suit of a
        card in words the sign of the suit (a red suit lit, a black one in the colour of the line) and the rank; a
        line without such a note as it is."""
        sign, lit = '<span style="color:%s">%s</span>', theme_ui.TOKENS["red_suit_lit"]
        texts = ("甘宁进行乐不思蜀判定，翻开【杀】（clubs:4）。", "五谷丰登展示：杀 spades:3、丈八蛇矛 spades:K。", "周瑜反间展示【闪】（diamonds）。",
                 "张飞使用【杀】。")
        parts = (["甘宁进行乐不思蜀判定，翻开【杀】（", {"suit": "clubs", "rank": "4"}, "）。"],
                 ["五谷丰登展示：杀 ", {"suit": "spades", "rank": "3"}, "、丈八蛇矛 ", {"suit": "spades", "rank": "K"}, "。"],
                 ["周瑜反间展示【闪】（", {"suit": "diamonds", "rank": ""}, "）。"], ["张飞使用【杀】。"])
        shown = ("甘宁进行乐不思蜀判定，翻开【杀】（" + sign % ("inherit", "♣") + "4）。",
                 "五谷丰登展示：杀 " + sign % ("inherit", "♠") + "3、丈八蛇矛 " + sign % ("inherit", "♠") + "K。",
                 "周瑜反间展示【闪】（" + sign % (lit, "♦") + "）。", "张飞使用【杀】。")
        for text, cut, rich in zip(texts, parts, shown):
            self.assertEqual(presenter.log_parts(text), cut)
            self.assertEqual(panels_ui._words({"text": text, "parts": cut}), rich)
        # a card the line carries (the user asked for the cards of the log to show their suit and rank): after its name
        text = "张飞使用【杀】。"
        self.assertEqual(presenter.log_parts(text, ("card:clubs_3_standard_2",), self.theme),
                         ["张飞使用【杀】", "（", {"suit": "clubs", "rank": "3"}, "）", "。"])
        model = json.loads(json.dumps(sample_views.build(self.theme)["play"]))
        model["log"] = [{"seq": index + 1, "turn": 3, "private": index == 2, "text": text, "parts": cut}
                        for index, (text, cut) in enumerate(zip(texts, parts))]
        model["log"][-1]["parts"] = presenter.log_parts(text, ("card:clubs_3_standard_2",), self.theme)
        self.page.present(model)
        settle()
        # each line under the head of its turn, with the sign of its kind before it (the user's review of 2026-12-11:
        # 按回合分组、带图标)
        self.assertEqual(self.page.log.text().split("\n"),
                         ["第 3 回合", "· 甘宁进行乐不思蜀判定，翻开【杀】（♣4）。", "· 五谷丰登展示：杀 ♠3、丈八蛇矛 ♠K。",
                          "· 周瑜反间展示【闪】（♦）。", "· 张飞使用【杀】（♣3）。"])
        self.assertEqual((self.page.log.count(), self.page.log.level()), (4, 1))


# ---- the face of a card whose picture is the whole front of it ----------------------------------------------------


def close_later(case, face):
    """The card ``face``, to be closed when ``case`` is done with its cards (they are closed and deleted one by one in the tests
    that keep many)."""
    case.addCleanup(face.deleteLater)
    case.addCleanup(face.close)                     # run the other way round: closed, then gone
    return face


def face_shows_picture(face, dim: bool = False, edge: int = 1, hover: bool = False) -> tuple[bool, str]:
    """Whether ``face`` (a ``CardFace`` on a page with the art of the theme) paints the picture that is the whole front of its card,
    as the page stretches it to the card: every second pixel is the picture's own where the page writes nothing -- off the pill of
    the index, off the seal and its sign, off the name, off the chip of a card on loan, and off the rim round all of them --, the
    the same under the wash of a card nothing can be done with where ``dim`` is set and under the wash of the mouse where ``hover``
    is, and nothing at all in the four corners of the card, outside the round of the picture.  ``edge`` pixels round the card are left out of it: 1 is the row where the round of the picture
    is cut (blended with what lies behind); the ring of a card that is chosen, offered or under the mouse is 3 and more.  Says the
    first pixel that is not the picture's."""
    placed = face.placed()
    if placed is None or placed.get("face") is None:
        return False, "not a face"
    pictures, card = art_ui.of(face), face.card()
    image, ratio = face.grab().toImage(), face.devicePixelRatioF()
    under = pictures.stretched(card["art"], face.size(), ratio).toImage()
    unit, round_ = placed["unit"], placed["round"]
    width, height = face.width(), face.height()
    keep_out = [placed["corner"].adjusted(-3 * unit, -3 * unit, 3 * unit, 3 * unit)]
    if placed.get("disc") is not None:
        keep_out.append(placed["disc"].adjusted(-2 * unit, -2 * unit, 2 * unit, 2 * unit))
    keep_out += [card_ui.ink_of(words).adjusted(-1.5 * unit, -1.5 * unit, 1.5 * unit, 1.5 * unit)
                 for words in (placed["rank"], *placed["name"]) if words is not None]
    if face.from_box() is not None:
        keep_out.append(face.from_box().adjusted(-unit, -unit, unit, unit))
    for y in range(edge, height - edge, 2):
        for x in range(edge, width - edge, 2):
            if ((x < round_ or x > width - round_) and (y < round_ or y > height - round_)):
                continue                                   # the corner, where the round cuts the picture
            if any(box.contains(QPointF(x, y)) for box in keep_out):
                continue
            want = under.pixelColor(round(x * ratio), round(y * ratio))
            for wash, on in ((card_ui.HOVER, hover), (card_ui.DIM, dim)):
                if on:
                    want = washed(want, wash)
            have = image.pixelColor(round(x * ratio), round(y * ratio))
            if not within(have, want, 4):
                return False, f"pixel ({x}, {y}) is {have.name()}, the picture has {want.name()}"
    return True, ""


SEALED_KINDS = ("crossbow", "double_swords", "qinggang_sword", "frost_sword", "qinglong_blade", "serpent_spear", "axe", "halberd",
                "kirin_bow", "guzhu_dao", "zhuque_fan", "jueying", "dilu", "zhuahuangfeidian", "chitu", "dayuan", "hualiu", "zixing")
"""The kinds of card whose face has a seal: the eleven weapons and the seven mounts (the 军争 deck brought 古锭刀,
朱雀羽扇 and 骅骝, 2026-12-23)."""
MOUNTS = ("jueying", "dilu", "zhuahuangfeidian", "chitu", "dayuan", "hualiu", "zixing")   # the 军争 deck: 骅骝 (2026-12-23)


class FacePictureTests(PageCase):
    """A card whose picture is the whole front of it (2026-12-20, on the user's word: the pack they gave is the art of the cards
    now, and the blank at the top left of each picture holds the suit and the rank).  The picture is the card -- drawn as it is, cut
    by its own round -- and on a whole face the page writes nothing but what goes into the blanks of the picture: the sign of the
    suit and the rank in its pill, what a weapon or a mount is played with in its seal.  Everything written over a picture takes a
    rim and stays inside the blank it goes in and inside what is seen of the card (``card._place_face``).  A card chosen, offered,
    dimmed or under the mouse is marked as any card is, inside the frame of its picture; the chip of a card on loan stands over
    its bottom left corner, where the picture has nothing (its title is at the top right)."""

    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()
        # the 108 of the rules: the twenty of the pack 万象天境 have no face yet (``docs/PENDING_ISSUES.md``)
        cls.cards = [view for view in (presenter.card_view(card_id, cls.theme)
                                      for card_id in sorted(card.definition_id for card in card_data.CARD_DEFINITIONS))
                     if view is not None]

    def card_of(self, name: str, suit: str) -> dict:
        return next(view for view in self.cards if view["name"] == name and view["suit"] == suit)

    def kind_of(self, kind_id: str) -> dict:
        """The first card in the data of the kind ``kind_id``."""
        return next(view for view in self.cards if view["kind"] == kind_id)

    def holder(self, colour: str = "") -> QWidget:
        """A shown widget for the faces of cards to lie on, with the art and the font of the page; its background is ``colour``.  A card
        is laid out in the font of its holder (``CardFace.placed``): a holder that is not styled as the page is has the application's
        font, and what a card of the page writes comes out at other sizes there."""
        holder = QWidget()
        holder.art = self.page.art                    # what ``art.of`` looks for: the holder stands for a page
        holder.setFont(self.page.font())
        holder.setStyleSheet(f"background: {colour};" if colour else "")
        holder.resize(800, 800)
        holder.show()
        settle()
        self.addCleanup(holder.deleteLater)
        self.addCleanup(holder.close)
        self.made = [0]
        return holder

    def place(self) -> tuple[int, int]:
        """Where the next card made on the holder stands: one after another, none on another."""
        self.made[0] += 1
        return 10 + (self.made[0] % 6) * 130, 10 + (self.made[0] // 6 % 4) * 190

    def face(self, holder: QWidget, view: dict, size: str = "hand", *, strip: bool = False, reveal: float = 0.0, last: bool = False,
             word: str | None = None, at: tuple[int, int] | None = None, **state) -> card_ui.CardFace:
        """``view`` drawn at ``size`` on ``holder``, told ``reveal`` and (``word``) where it lies on loan; ``state`` as
        ``CardFace.set_state`` has it."""
        face = card_ui.CardFace(size, holder, strip=strip)
        face.set_card(dict(view))
        face.set_from(word)
        face.set_reveal(reveal)
        face.set_last(last)
        face.set_state(**state)
        face.move(*(at or self.place()))
        face.show()
        APP.processEvents()
        return close_later(self, face)

    def test_a_whole_face_is_its_picture_with_the_index_in_its_pill_and_its_seal_saying_what_the_card_is_played_with(self):
        """Every card of the data, in the sizes a page draws it in, as a whole face -- laid out in the font the page gives its cards and in
        the application's --: the picture covers the card from corner to corner and is cut by the round the picture says of itself; the
        page writes no name (the title is in the picture), no tag and no picture in a window; the sign of the suit and the rank stand
        in the pill, the rim round them counted, about its middle, and no further to the right than the pill leaves -- save where the
        rank is kept at ``FACE_RANK_LEAST`` to be read and runs on over the picture past the pill, never near the edge of the card;
        the rank is as large as the pill has it -- ``FACE_RANK`` hundredths of the height of its fill at the most, and no larger
        than leaves what it paints within the pill's height (a J and a Q hang a tail under the line, which may stand ``FACE_TAIL``
        out of it) --, and smaller than that only for want of room across, down to the least that reads, or on a mini card's pill,
        which is shorter than that (2026-12-20: until that day the rank was 0.93 of the pill's height, and the user found it too
        small to read in the hand; 1.25 that day; 1.1 since the evening -- one size smaller, on the user's word).  On a weapon the seal says how far it reaches, about the middle of its disc, no wider than
        ``SEAL_WIDE`` radii and as tall as the disc; on a mount the digit of its +1 or -1 with the sign drawn beside it; on any
        other card nothing is written there; on a mini card a mount's seal is too small to read and is left as the picture has it."""
        self.assertEqual((len(self.cards), len(card_ui.SIZES)), (160, 6))   # the 军争 deck
        self.assertTrue(all(view["face"] and self.page.art.has(view["art"]) for view in self.cards))
        self.assertEqual(sorted({view["kind"] for view in self.cards if view["face"]["seal"] is not None}), sorted(SEALED_KINDS))
        self.assertEqual(sorted({view["kind"] for view in self.cards if view["seal"]}), sorted(SEALED_KINDS))
        for size, (width, height) in card_ui.SIZES.items():
            unit = height / 110
            self.assertLess(abs(width / height - 504 / 704), 0.02)          # the shape of the pictures: not pulled out of shape to the eye
            for font in (self.page.font(), APP.font()):
                for view in self.cards:
                    where = (size, view["name"], view["suit"], view["rank"], font.family())
                    with self.subTest(card=where):
                        placed = card_ui.place(view, size, 0.0, self.page.art, font)
                        self.assertEqual((placed["face"], placed["round"]), (QRectF(0, 0, width, height), view["face"]["round"] * width))
                        self.assertEqual((placed["window"], placed["tag"], placed["chip"], placed["name"], placed["seen"]),
                                         (None, None, None, [], 0.0))
                        (x0, y0, x1, y1) = view["face"]["corner"]
                        pill, pad, rim = placed["corner"], card_ui.FACE_SIDE * unit, card_ui.FACE_RIM * unit
                        self.assertEqual(pill, QRectF(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height))
                        self.assertEqual((placed["glyph"] is None, placed["rank"] is None), (False, False), "the index is not written")
                        sign, rank = placed["glyph"], card_ui.ink_of(placed["rank"])
                        # the sign is a path in a 12 by 12 box that reaches from 0.3 to 11.7 of it: what it paints is the box less a
                        # forty-eighth of its side on each side -- at the least size it is a hair taller than a mini card's pill
                        inside = sign.width() / 24
                        self.assertTrue(lies_in(sign.adjusted(inside - rim, inside - rim, -inside + rim, -inside + rim),
                                                 pill.left() + pad - rim, pill.top() - rim, pill.right() - pad + rim, pill.bottom() + rim),
                                        (where, "the sign", sign.getRect()))
                        # after the sign, no nearer than the rim to the top and the bottom of the pill -- J and Q hang a tail under
                        # the line, and stand a pixel and a half out of the pill by it -- and never near the edge of the card
                        tail = 1.5 if view["rank"] in ("J", "Q") else 0.0
                        self.assertTrue(rank.left() >= sign.right() - rim - 0.01 and rank.right() <= width - card_ui.SAFE * unit + rim + 0.01,
                                        (where, "the rank", rank.getRect()))
                        self.assertTrue(pill.top() - tail <= rank.top() + rim and rank.bottom() - rim <= pill.bottom() + tail, (where, "the rank in the pill", rank.getRect(), pill.getRect()))
                        self.assertAlmostEqual(rank.center().y(), pill.center().y(), 0)     # about the pill's middle
                        most = round(card_ui.FACE_RANK * pill.height())
                        least = max(card_ui.FACE_FLOOR, min(card_ui.FACE_RANK_LEAST, most))
                        room_across, edge = max(0.0, pill.width() - 2 * pad), max(0.0, width - card_ui.SAFE * unit - pill.left() - pad)
                        self.assertTrue(card_ui.FACE_FLOOR <= placed["rank"].px <= most, (where, placed["rank"].px, most))
                        # as large as the pill has it by its height: no larger than leaves what the rank paints within the pill, its tail
                        # allowed out of it; and where it is less than that, it is for want of room across (down to the least that
                        # reads) -- or one pixel more would be too tall
                        bold = QFont(font)
                        bold.setBold(True)
                        room = pill.height() + (card_ui.FACE_TAIL * unit if tail else 0.0)
                        paints = card_ui.painted(bold, view["rank"], placed["rank"].px).height()
                        self.assertLessEqual(paints, room, (where, "taller than the pill", paints, room))
                        # ... or one pixel more would be too wide for the room the pill leaves and for what is seen of the card
                        def wide_enough(size: int) -> bool:
                            return sign.width() + card_ui.FACE_GAP * unit + card_ui.spread(bold, view["rank"], size) <= min(room_across, edge) + 0.01

                        more = card_ui.painted(bold, view["rank"], placed["rank"].px + 1).height()
                        self.assertTrue(placed["rank"].px in (most, least) or more > room or not wide_enough(placed["rank"].px + 1),
                                        (where, "smaller than the pill has it", placed["rank"].px, most, room, more))
                        self.assertEqual(placed["rank"].rim, rim)
                        in_pill = rank.right() - rim <= pill.right() - pad + 0.01
                        self.assertTrue(in_pill or placed["rank"].px <= least, (where, "the rank past the pill, no larger than its least"))
                        if in_pill:                              # about the middle of the room the pill leaves
                            slack = (sign.left() - (pill.left() + pad), (pill.right() - pad) - (rank.right() - rim))
                            self.assertAlmostEqual(slack[0], slack[1], 1)       # a tenth of a pixel: a letter's ink is not set square to its pen
                        # the seal
                        self.assertEqual(view["face"]["seal"] is not None, view["kind"] in SEALED_KINDS)
                        self.assertEqual(placed.get("disc") is None, placed["seal"] is None)
                        # on a mini card the seal of a mount -- two signs -- would be under ``SEAL_LEAST``: it is left as the picture has it
                        self.assertEqual(placed["seal"] is not None, view["kind"] in SEALED_KINDS and not (view["kind"] in MOUNTS and size == "mini"),
                                         (where, "the seal"))
                        if placed["seal"] is not None:
                            cx, cy, radius = view["face"]["seal"]
                            disc = QRectF(cx * width - radius * width, cy * height - radius * width, 2 * radius * width, 2 * radius * width)
                            self.assertEqual((placed["disc"], placed["seal"].rim), (disc, 0.0))
                            self.assertTrue(card_ui.SEAL_LEAST <= placed["seal"].px <= round(card_ui.SEAL * disc.height()), (where, placed["seal"].px))
                            # no wider than SEAL_WIDE radii, and as tall as the disc -- give or take a pixel: the digit fills the
                            # blank (SEAL of the disc's height is a little more than its glyphs cover in most fonts, and in one
                            # whose digits are tall the ink stands a third of a pixel over the disc's top and bottom)
                            ink = card_ui.ink_of(placed["seal"])
                            self.assertTrue(lies_in(ink, disc.center().x() - card_ui.SEAL_WIDE * radius * width, disc.top() - 1,
                                                     disc.center().x() + card_ui.SEAL_WIDE * radius * width, disc.bottom() + 1), (where, "what the seal says"))
                            if view["kind"] in MOUNTS:
                                drawn, (sign, box, px) = placed["seal_sign"], placed["seal_sign"]
                                self.assertEqual((view["seal"][0], view["seal"][1:], placed["seal"].words, sign, px),
                                                 ("+" if view["kind"] in ("jueying", "dilu", "zhuahuangfeidian", "hualiu") else "-", "1", "1", view["seal"][0], placed["seal"].px))   # the 军争 deck: 骅骝 is a +1
                                # a square of SEAL_SIGN of the digit, left of the digit with SEAL_SIGN_GAP between, level with it; the sign and
                                # the digit together about the middle of the disc and both inside it -- the two together are as wide as
                                # the disc is at its middle, so there is no pixel to spare round them
                                self.assertEqual((round(box.width(), 6), round(box.height(), 6)), (round(card_ui.SEAL_SIGN * px, 6), round(card_ui.SEAL_SIGN * px, 6)))
                                self.assertAlmostEqual(box.center().y(), disc.center().y(), 6)
                                self.assertAlmostEqual((box.left() + ink.right()) / 2, disc.center().x(), 6)
                                self.assertTrue(0 <= ink.left() - box.right() <= card_ui.SEAL_SIGN_GAP * px + 2.5, (where, "the gap between the sign and the digit"))
                                self.assertTrue(lies_in(box, disc.left(), disc.top(), disc.right(), disc.bottom()), (where, "the sign of the seal"))
                            else:
                                self.assertEqual((placed["seal"].words, placed["seal"].centre, placed.get("seal_sign")), (view["seal"], True, None))
        # the first print of 杀 at the size of the hand: what was measured off the picture (tools/make_faces.py) and what the page makes of it
        placed = card_ui.place(self.kind_of("sha"), "hand", 0.0, self.page.art, self.page.font())
        self.assertEqual([round(value, 4) for value in placed["corner"].getRect()], [5.1584, 5.3874, 37.9704, 13.067])
        # its rank in 14 px (12 until 2026-12-20, 16 that day when the index filled the pill, and one size smaller since that evening on
        # the user's word: 将目前所有牌面的数字小一号 -- what a probe printed), the sign of the suit as large as the pill's fill
        self.assertEqual((round(placed["round"], 4), placed["rank"].words, placed["rank"].px, round(placed["glyph"].width(), 4), round(placed["rank"].rim, 4)),
                         (7.8416, "10", 14, 9.4082, 1.0618))

    def test_nothing_the_page_writes_on_a_face_crosses_what_is_seen_of_it(self):
        """Every card of the hand seen from 8 to 80 pixels, in the font the page gives its cards and in the default one: the sign of the
        suit and the rank stay in the pill, and the name -- on one line where enough shows for it (``seen``), else as a strip's: the
        first letters of the name, two on a line, one where two would be too small to read, nothing where even one would be -- under
        the pill.  All of it, the rim round it counted, begins at the left edge of the pill and ends well short of the card that lies
        over this one; a strip has no seal, for the seal is at the bottom right of the card, where that card lies."""
        hand_height = card_ui.SIZES["hand"][1]
        reveals = (80, 64, 60, 56, 52, 48, 44, 40, 36, 32, 30, 28, 24, 20, 16, 12, 8)
        for font in (self.page.font(), APP.font()):
            for view in self.cards:
                for reveal in reveals:
                    where = ("strip", reveal, view["name"], view["rank"])
                    placed = card_ui.place(view, "hand", reveal, self.page.art, font)
                    unit, pill = placed["unit"], placed["corner"]
                    rim, pad = card_ui.FACE_RIM * unit, card_ui.FACE_SIDE * unit
                    written = {key: placed[key].adjusted(-rim, -rim, rim, rim) for key in ("glyph",) if placed[key] is not None}
                    written.update({key: card_ui.ink_of(placed[key]) for key in ("rank",) if placed[key] is not None})
                    self.assertEqual(placed["glyph"] is not None or reveal < 24, True, (where, "the sign of the suit is written where 24 pixels or more are seen"))
                    written.update({f"name{index}": card_ui.ink_of(line) for index, line in enumerate(placed["name"])})
                    for what, box in written.items():
                        self.assertTrue(box.left() >= pill.left() - rim - 0.01 and box.right() <= reveal - 1.5 * unit + 0.01
                                        and box.top() >= -0.01 and box.bottom() <= hand_height + 0.01, (where, what, box.getRect()))
                    for what in ("glyph", "rank"):
                        if placed[what] is not None:
                            box = written[what]
                            tail = 1.5 if what == "rank" and view["rank"] in ("J", "Q") else 0.0
                            self.assertTrue(box.top() >= pill.top() - rim - tail - 0.01 and box.bottom() <= pill.bottom() + rim + tail + 0.01,
                                            (where, what, "in the pill"))
                    if placed["glyph"] is not None:
                        self.assertTrue(placed["glyph"].left() >= pill.left() + pad - rim - 0.01, (where, "the sign in the pill"))
                    if placed["rank"] is not None:
                        rank = written["rank"]
                        self.assertTrue(rank.left() >= placed["glyph"].right() - rim - 0.01, (where, "the rank after the sign"))
                        self.assertTrue(rank.right() - rim <= pill.right() - pad + 0.01 or rank.right() - rim <= placed["safe"][1] + 0.01,
                                        (where, "the rank past the pill", rank.getRect()))
                    self.assertEqual((placed["seal"], placed["tag"], placed["window"]), (None, None, None), where)
                    lines = [line.words for line in placed["name"]]
                    name = view["name"]
                    under = pill.bottom() - rim
                    for index, line in enumerate(placed["name"]):
                        box = written[f"name{index}"]
                        self.assertTrue(box.top() + rim >= under - 0.01, (where, "a line of the name on what is above it", box.top(), under))
                        under = max(under, box.bottom() - rim)
                    if placed["seen"]:
                        self.assertEqual(lines, [name], where)
                        continue
                    self.assertEqual(placed["seen"], 0.0, where)
                    self.assertTrue(name.startswith("".join(lines)) and all(len(line) <= 2 for line in lines), (where, lines))
        # how that comes out, card by card, in the font of the page: a name of five letters is three lines of two where 40 pixels or
        # more are seen (it is too long for one line at a size that reads: 80 pixels seen is not ``seen``), two lines of one letter
        # down to 24, nothing under that; a rank of two digits goes before the name of one letter does (闪 10: the rank down to 32
        # pixels seen, the name alone down to 20); a name of one letter is seen on one line down to 24 pixels
        blade = self.kind_of("qinglong_blade")
        reveals = (80, 64, 60, 56, 52, 48, 44, 40, 36, 32, 30, 28, 24, 20, 16, 12, 8)
        strips = [([line.words for line in card_ui.place(blade, "hand", reveal, self.page.art, self.page.font())["name"]],
                   bool(card_ui.place(blade, "hand", reveal, self.page.art, self.page.font())["seen"])) for reveal in reveals]
        self.assertEqual(strips, [(["青龙", "偃月", "刀"], False)] * 8 + [(["青", "龙"], False)] * 5 + [([], False)] * 4)   # the rebuilt font (2026-12-23 gate) (2026-12-23)
        flash = next(view for view in self.cards if view["name"] == "闪" and view["rank"] == "10")
        self.assertEqual([(card_ui.place(flash, "hand", reveal, self.page.art, self.page.font())["rank"] is not None,
                           [line.words for line in card_ui.place(flash, "hand", reveal, self.page.art, self.page.font())["name"]])
                          for reveal in reveals],
                         [(True, ["闪"])] * 10 + [(False, ["闪"])] * 4 + [(False, [])] * 3)   # the rebuilt font (2026-12-23 gate)
        peach = self.kind_of("tao")
        self.assertEqual([([line.words for line in card_ui.place(peach, "hand", reveal, self.page.art, self.page.font())["name"]],
                           bool(card_ui.place(peach, "hand", reveal, self.page.art, self.page.font())["seen"])) for reveal in (80, 40, 30, 24, 20, 16)],
                         [(["桃"], True)] * 4 + [(["桃"], False)] * 1 + [([], False)] * 1)   # the rebuilt font (2026-12-23 gate)
        # seen as much as a whole card: a whole face, as on paper
        placed = card_ui.place(blade, "hand", card_ui.SIZES["hand"][0] + 8, self.page.art, self.page.font())
        self.assertEqual((placed["name"], placed["seal"] is not None), ([], True))

    def test_the_picture_is_drawn_as_it_is_and_cut_by_its_own_round(self):
        """Offscreen, on a ground of magenta: where the page writes nothing, every pixel of a card is the one of its picture stretched
        to the card (so a whole hand of cards is the pack as it was given, at the size of the page), and the four corners, outside
        the round of the picture, are not painted at all."""
        holder = self.holder("#ff00ff")                # nothing a card has: a pixel that were see-through would show it
        self.assertEqual(len(self.cards[::3]), 54)   # the 军争 deck: 160 cards (2026-12-23)
        for size, (width, height) in card_ui.SIZES.items():
            for view in self.cards[::3]:
                with self.subTest(size=size, card=view["id"]):
                    face = card_ui.CardFace(size, holder)     # not ``self.face``: closed and gone at once, that they do not pile up
                    face.set_card(dict(view))
                    face.move(*self.place())
                    face.show()
                    APP.processEvents()
                    ratio, shown = face.devicePixelRatioF(), holder.grab().toImage()
                    for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
                        found = shown.pixelColor(round((face.x() + x) * ratio), round((face.y() + y) * ratio))
                        self.assertTrue(within(found, QColor("#ff00ff"), 0), (x, y, found.name()))
                    self.assertEqual(face_shows_picture(face), (True, ""), (size, view["name"]))
                    self.assertTrue(face.has_face())
                    face.close()
                    face.deleteLater()
                    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_what_the_page_writes_over_a_face_takes_ink_and_a_rim_and_the_seal_its_sign(self):
        """``write`` and ``draw_suit`` write in one colour with a rim of another round the strokes -- and only round the strokes: the rim
        is drawn first, as an outline, and the letter over it.  A face has its own ink, red and rim (``theme.TOKENS``); on a face the
        rank, the sign of the suit and the name of a strip are written so, the seal without a rim and its sign in bars; on paper as
        before (the ink of paper, the colours of the suits, no rim).  Read off the calls the page makes and off pictures: over the
        picture the rank is the ink of a face, the sign the red of a face or that ink, the seal and its sign the ink of a face."""
        tokens = theme_ui.TOKENS
        self.assertEqual((tokens["face_ink"], tokens["face_red"], tokens["face_rim"]), ("#241812", "#d81e2c", "#f7ecd2"))
        self.assertLess(QColor(tokens["face_ink"]).lightness(), QColor(tokens["ink"]).lightness())
        night, red, green, blue = QColor("#000010"), QColor("#ff0000"), QColor("#00ff00"), QColor("#0000ff")
        def mostly(colour: QColor, red: bool) -> bool:
            """Whether a pixel of ``image`` in ``box`` is ``red`` for the most part (the rim is antialiased into what lies round it)."""
            return colour.red() >= 150 and colour.green() <= 110 and colour.blue() <= 110 if red else colour.blue() >= 150 and colour.red() <= 110

        def red_in(image: QImage, box: QRectF) -> bool:
            return any(mostly(image.pixelColor(x, y), True) for x in range(max(0, round(box.left())), min(image.width(), round(box.right()) + 1))
                       for y in range(max(0, round(box.top())), min(image.height(), round(box.bottom()) + 1)))

        for with_rim in (False, True):
            image = QImage(90, 60, QImage.Format_ARGB32)
            image.fill(night)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing, True)
            bold = QFont(self.page.font())
            bold.setBold(True)
            words = card_ui.Text("10", card_ui.upright(QRectF(8, 8, 50, 40), bold, "10", 24), 24, bold)
            card_ui.write(painter, words, green, red if with_rim else None, 2.5)
            card_ui.draw_suit(painter, "hearts", 58, 18, 24, blue, red if with_rim else None, 2.5)
            painter.end()
            ink = card_ui.ink_of(words)
            self.assertTrue(has_colour(image, ink, green, 30) and has_colour(image, QRectF(58, 18, 24, 24), blue, 30))
            self.assertEqual((red_in(image, ink.adjusted(-3, -3, 3, 3)), red_in(image, QRectF(54, 14, 32, 32))),
                             (with_rim, with_rim), "the rim round the strokes where one is asked for, and nowhere else")
            # ... and none above the words or under them, further than the rim reaches
            self.assertFalse(red_in(image, QRectF(0, 0, 90, 6)) or red_in(image, ink.adjusted(0, ink.height() + 3, 0, 20)))
        self.assertEqual((card_ui.SEAL, card_ui.SEAL_LEAST, card_ui.SEAL_WIDE, card_ui.SEAL_SIGN, card_ui.SEAL_SIGN_GAP, card_ui.SEAL_BAR),
                         (1.25, 8, 1.8, 0.52, 0.1, 0.14))
        bold = QFont(self.page.font())
        bold.setBold(True)
        self.assertEqual(card_ui.seal_spread(bold, "3", 20), card_ui.spread(bold, "3", 20, centre=True))
        self.assertEqual(card_ui.seal_spread(bold, "+1", 20), (card_ui.SEAL_SIGN + card_ui.SEAL_SIGN_GAP) * 20 + card_ui.spread(bold, "1", 20))
        self.assertEqual(card_ui.seal_spread(bold, "-1", 20), card_ui.seal_spread(bold, "+1", 20))
        # the seal of 绝影 (+1) at three sizes: the digit SEAL times the diameter of its disc, no smaller; what "+1" set in the font
        # would have had to come down to for the same room is the same in this font's page -- in another the sign of the font is
        # as wide as a digit or thin as a hair: drawn, it is the same on every machine
        horse = self.kind_of("jueying")
        for size, disc, px, side in (("hand", 16.0992, 13, 6.76), ("small", 14.2416, 11, 5.72), ("mid", 13.0032, 10, 5.2)):   # the rebuilt font (2026-12-23 gate)
            with self.subTest(size=size):
                placed = card_ui.place(horse, size, 0.0, self.page.art, self.page.font())
                self.assertEqual((round(placed["disc"].width(), 4), placed["seal"].px, round(placed["seal_sign"][1].width(), 4)), (disc, px, side))
                self.assertEqual((placed["seal"].words, placed["seal_sign"][0], placed["seal"].rim), ("1", "+", 0.0))
        # a sign drawn: a bar across the box, and for a plus one down it, on whole pixels -- never past the ends of the box -- each
        # SEAL_BAR of the digit thick, never under a pixel: two for a digit of 13, one for 9, three for 22, about the middle of the box
        for px, thick in ((11, 2), (9, 1), (22, 3)):   # the rebuilt font: the digit of the hand card is 11 px
            image = QImage(40, 20, QImage.Format_ARGB32)
            image.fill(night)
            painter = QPainter(image)
            card_ui.draw_sign(painter, "+", QRectF(2, 2, 16, 16), green, px)
            card_ui.draw_sign(painter, "-", QRectF(22, 2, 16, 16), green, px)
            painter.end()
            rows = [y for y in range(20) if image.pixelColor(5, y) == green]              # through the bar across the plus
            down = [x for x in range(20) if image.pixelColor(x, 4) == green]              # through the bar down the plus
            self.assertEqual([y for y in range(20) if image.pixelColor(30, y) == green], rows, px)         # the minus: the bar across, as thick
            self.assertEqual((len(rows), len(down), abs(rows[0] + thick / 2 - 10) <= 1, abs(down[0] + thick / 2 - 10) <= 1),
                             (thick, thick, True, True), (px, rows, down))               # each as thick as the other, about the middle
            self.assertEqual([x for x in range(40) if image.pixelColor(x, 10) == green], [*range(2, 18), *range(22, 38)], px)     # across the box, never past its ends
            self.assertEqual([image.pixelColor(x, y) == green for x, y in ((4, 4), (16, 16), (1, 1), (18, 18), (30, 4), (30, 16))],
                             [False] * 6, px)                                            # off the bars, and no bar down the minus
        # what the page is asked to write on cards
        holder = self.holder()
        ink, face_rim = QColor(tokens["face_ink"]), QColor(tokens["face_rim"])
        calls: list = []

        def write_noted(painter, words, colour, rim=None, width=0.0):
            calls.append(("write", words.words, colour.name(), rim.name() if rim is not None else None, round(width, 4)))

        def suit_noted(painter, suit, x, y, side, colour, rim=None, width=0.0):
            calls.append(("suit", suit, colour.name(), rim.name() if rim is not None else None, round(width, 4)))

        def sign_noted(painter, sign, box, colour, px=0):
            calls.append(("sign", sign, box.width(), colour.name(), None, px))

        blade, horse = self.kind_of("qinglong_blade"), self.kind_of("jueying")
        self.assertEqual(((blade["suit"], blade["rank"], blade["seal"]), (horse["suit"], horse["rank"], horse["seal"])),
                         (("spades", "5", "3"), ("spades", "5", "+1")))

        def painted_of(view: dict, **state) -> list:
            """What the page asks to write on a card of ``view`` made on ``holder`` -- by that card alone."""
            face = card_ui.CardFace("hand", holder, strip=state.get("strip", False))
            face.set_card(dict(view))
            face.set_from(state.get("word"))
            face.set_reveal(state.get("reveal", 0.0))
            face.show()
            APP.processEvents()
            calls.clear()
            face.grab()
            face.close()
            face.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            return calls[:]

        with mock.patch.object(card_ui, "write", write_noted), mock.patch.object(card_ui, "draw_suit", suit_noted), \
                mock.patch.object(card_ui, "draw_sign", sign_noted):
            width = round(card_ui.FACE_RIM * 146 / 110, 4)
            self.assertEqual(width, 1.0618)
            whole = painted_of(blade)
            mount = painted_of(horse)
            strip = painted_of(blade, strip=True, reveal=44)
            loan = painted_of(horse, word="+1 马")
            paper = painted_of(before_faces(dict(blade)) | {"art": "art/card/tao.png"})
        self.assertEqual(whole, [("suit", "spades", tokens["face_ink"], tokens["face_rim"], width),
                                 ("write", "5", tokens["face_ink"], tokens["face_rim"], width), ("write", "3", tokens["face_ink"], None, 0.0)])
        self.assertEqual(mount, [("suit", "spades", tokens["face_ink"], tokens["face_rim"], width),
                                 ("write", "5", tokens["face_ink"], tokens["face_rim"], width), ("write", "1", tokens["face_ink"], None, 0.0),
                                 ("sign", "+", 6.76, tokens["face_ink"], None, 13)])   # the rebuilt font (2026-12-23 gate)
        self.assertEqual(strip, [("suit", "spades", tokens["face_ink"], tokens["face_rim"], width),
                                 ("write", "5", tokens["face_ink"], tokens["face_rim"], width), ("write", "青龙", tokens["face_ink"], tokens["face_rim"], width),
                                 ("write", "偃月", tokens["face_ink"], tokens["face_rim"], width), ("write", "刀", tokens["face_ink"], tokens["face_rim"], width)])
        self.assertEqual(loan, mount)
        self.assertEqual(paper, [("suit", "spades", tokens["black_suit"], None, 0.0), ("write", "5", tokens["ink"], None, 0.0),
                                 ("write", "青龙偃月刀", tokens["ink"], None, 0.0)])
        self.assertEqual((tokens["black_suit"], tokens["ink"]), ("#23272e", "#22262e"))
        # and what is seen offscreen: the ink of a face where the index and the seal are
        for view in (self.card_of("杀", "spades"), self.card_of("桃", "hearts")):
            face = self.face(holder, view)
            image, placed, ratio = face.grab().toImage(), face.placed(), face.devicePixelRatioF()
            box = card_ui.ink_of(placed["rank"])
            self.assertLessEqual(darkest(image, box, ratio).lightness(), ink.lightness() + 25)
            self.assertTrue(has_colour(image, placed["glyph"], QColor(tokens["face_red"] if view["red"] else tokens["face_ink"]), 8, ratio))
        for view in (self.kind_of("axe"), self.kind_of("jueying")):
            face = self.face(holder, view)
            image, placed, ratio = face.grab().toImage(), face.placed(), face.devicePixelRatioF()
            self.assertTrue(has_colour(image, card_ui.ink_of(placed["seal"]), ink, 8, ratio))
            if placed.get("seal_sign") is not None:
                self.assertTrue(has_colour(image, placed["seal_sign"][1].adjusted(1, 1, -1, -1), ink, 8, ratio))

    def test_a_face_that_is_chosen_offered_dimmed_or_under_the_mouse_is_marked_inside_the_frame_of_its_picture(self):
        """As any card, drawn where the picture's own frame is: a chosen card has the colour of action round it, inside the frame; one
        of the answers a prompt waits for the colour of what can be chosen; a card nothing can be done with is its picture under the
        grey wash, never see-through; under the mouse the wash of a hover lies over it and, where it is not chosen, the outline of
        what can be chosen inside the frame.  Where the mark is not, the picture is the picture (under the washes)."""
        holder = self.holder("#ff00ff")
        tokens = theme_ui.TOKENS
        view = self.card_of("杀", "spades")
        under = self.page.art.stretched(view["art"], QSize(*card_ui.SIZES["hand"]), 1.0).toImage()
        middle = card_ui.SIZES["hand"][1] // 2
        accent, target = QColor(tokens["accent"]), QColor(tokens["target"])
        for chosen, offered, dim, hover in ((False, False, False, False), (True, False, False, False), (False, True, False, False),
                                            (False, False, True, False), (False, False, False, True), (True, False, False, True)):
            with self.subTest(state=(chosen, offered, dim, hover)):
                face = self.face(holder, view, chosen=chosen, offered=offered, dim=dim)
                face.set_clickable(not dim)
                face._under_mouse = hover
                APP.processEvents()
                image = face.grab().toImage()
                washes = [over for over, on in ((card_ui.HOVER, hover and not dim), (card_ui.DIM, dim)) if on]

                def over(colour: QColor) -> QColor:
                    for wash in washes:
                        colour = washed(colour, wash)
                    return colour

                column = [image.pixelColor(x, middle) for x in range(0, 9)]     # along the left edge of the card, over its middle
                picture = [over(under.pixelColor(x, middle)) for x in range(0, 9)]
                if chosen or offered:
                    ring = over(accent if chosen else target)
                    self.assertTrue(all(within(column[x], ring, 3) for x in (0, 1, 2)), [colour.name() for colour in column])
                    self.assertTrue(all(within(column[x], picture[x], 3) for x in (5, 6, 7, 8)), [colour.name() for colour in column])
                    self.assertTrue(face_shows_picture(face, edge=5, hover=hover)[0], face_shows_picture(face, edge=5, hover=hover)[1])
                elif hover:
                    # the outline of what can be chosen is drawn over the wash of the mouse, inside the frame
                    self.assertTrue(any(within(column[x], target, 20) for x in (1, 2)), [colour.name() for colour in column])
                    self.assertTrue(all(within(column[x], picture[x], 3) for x in (5, 6, 7, 8)), [colour.name() for colour in column])
                    self.assertTrue(face_shows_picture(face, edge=5, hover=True)[0], face_shows_picture(face, edge=5, hover=True)[1])
                else:
                    self.assertTrue(all(within(column[x], picture[x], 3) for x in range(0, 9)), [colour.name() for colour in column])
                    self.assertFalse(within(column[0], accent, 30) or within(column[0], target, 30) or within(column[0], over(accent), 30))
                    self.assertTrue(face_shows_picture(face, dim=dim)[0], face_shows_picture(face, dim=dim)[1])
                self.assertTrue(within(image.pixelColor(70, 100), over(under.pixelColor(70, 100)), 3))
                self.assertFalse(within(image.pixelColor(70, 100), QColor("#ff00ff"), 60))            # never see-through

    def test_the_chip_of_a_card_on_loan_stands_over_the_bottom_left_corner_of_its_face(self):
        """A card of mine on loan (what I have equipped, what lies in my judgement area): the word that says where it lies is a chip over
        the bottom left corner of its face -- the top right is where the picture has the card's title --, as far from the edges as
        everything written on a card, under the pill and clear of the seal.  On a card without a face the chip is where it always was,
        over the top right corner; a strip has none."""
        holder = self.holder()
        for kind_id, word in (("qinglong_blade", "武器"), ("bagua_formation", "防具"), ("jueying", "+1 马"), ("lightning", "判定区")):
            with self.subTest(card=kind_id):
                view = self.kind_of(kind_id)
                face = self.face(holder, view, word=word)
                placed, box = face.placed(), face.from_box()
                width, height, unit = face.width(), face.height(), placed["unit"]
                self.assertEqual((box.left(), box.bottom(), round(box.height(), 4)), (card_ui.SAFE * unit, height - card_ui.SAFE * unit, round(12 * unit, 4)))
                self.assertTrue(lies_in(box, 0, 0, width, height))
                self.assertGreaterEqual(box.top(), placed["corner"].bottom())
                if placed.get("disc") is not None:
                    self.assertLessEqual(box.right() + unit, placed["disc"].left())
                image, ratio = face.grab().toImage(), face.devicePixelRatioF()
                self.assertTrue(has_colour(image, box.adjusted(2, 2, -2, -2), QColor("#6d717c"), 50, ratio), "the word of the chip")   # the rebuilt font's strokes blend over the chip (2026-12-23)
                old = self.face(holder, before_faces(dict(view)) | {"art": "art/card/tao.png", "kind": "tao"}, word=word)
                self.assertEqual((old.from_box().top(), old.from_box().right()), (card_ui.SAFE * old.placed()["unit"], old.width() - card_ui.SAFE * old.placed()["unit"]))
                self.assertFalse(old.has_face())
                strip = self.face(holder, view, strip=True, reveal=40, word=word)
                self.assertIsNone(strip.from_box())
                self.assertTrue(all(face.from_() == word for face in (face, old, strip)))

    def test_the_picture_of_a_face_is_scaled_to_the_whole_card_and_kept(self):
        """``Art.stretched``: the picture scaled smooth to exactly the size asked for, at the ratio of the device, and kept; None where
        the theme has none.  A card as the picture of a button (``card_pixmap``) is its face too, at twice the pixels; without a face
        it is paper, as before."""
        art, view = self.page.art, self.card_of("杀", "spades")
        first = art.stretched(view["art"], QSize(104, 146), 2.0)
        self.assertEqual((first.width(), first.height(), first.devicePixelRatioF()), (208, 292, 2.0))
        self.assertIs(first, art.stretched(view["art"], QSize(104, 146), 2.0))
        self.assertIsNot(first, art.stretched(view["art"], QSize(104, 146), 1.0))
        self.assertEqual((art.stretched("art/nope.png", QSize(10, 10)), art.stretched(None, QSize(10, 10))), (None, None))
        self.assertEqual((art.stretched(view["art"], QSize(39, 55)).width(), art.stretched(view["art"], QSize(39, 55), 2.0).width()), (39, 78))
        picture = card_ui.card_pixmap(view, pictures=art)
        self.assertEqual((picture.width(), picture.height(), picture.devicePixelRatio()), (78, 110, 2.0))
        under = art.stretched(view["art"], QSize(39, 55), 2.0).toImage()
        self.assertTrue(all(within(picture.toImage().pixelColor(x, y), under.pixelColor(x, y), 3) for x, y in ((8, 100), (70, 64), (40, 104), (60, 30))))
        self.assertTrue(has_colour(picture.toImage(), QRectF(4, 4, 28, 10), QColor(theme_ui.TOKENS["face_ink"]), 30))    # its index too
        self.assertEqual(card_ui.card_pixmap(dict(view, art=None), pictures=art).toImage().pixelColor(20, 20).name(), theme_ui.TOKENS["paper"])

    def test_a_card_made_into_a_picture_off_the_page_is_laid_out_in_the_font_of_the_page(self):
        """The copy of a card that flies to the stage (``fx.Fx.face_of``) and a card as the picture of a key of the action bar
        (``card.card_pixmap``) are made on a widget of their own, off the page.  A card is laid out in the font of its holder,
        so they are given the font of the page: in the application's font the seal of a mount comes out two sizes smaller than
        on the card it is a copy of.  The seal of each is the seal of the card as the page draws it."""
        holder = self.holder()
        made = []

        class Noted(card_ui.CardFace):
            def grab(self, *args, **flags):
                made.append((self.font().family(), self.font().pointSizeF(), self.font().pixelSize(), self.font().weight()))
                return super().grab(*args, **flags)

        page_font = self.page.font()
        want = (page_font.family(), page_font.pointSizeF(), page_font.pixelSize(), page_font.weight())
        self.assertNotEqual(want, (APP.font().family(), APP.font().pointSizeF(), APP.font().pixelSize(), APP.font().weight()))

        def differing(a: QImage, b: QImage, box) -> int:
            return sum(a.pixelColor(x, y) != b.pixelColor(x, y) for x in range(max(0, round(box.left())), min(a.width(), round(box.right()) + 1))
                       for y in range(max(0, round(box.top())), min(a.height(), round(box.bottom()) + 1)))

        with mock.patch.object(fx_ui, "CardFace", Noted), mock.patch.object(card_ui, "CardFace", Noted):
            for kind in ("jueying", "chitu", "qinglong_blade"):
                view = self.kind_of(kind)
                face = self.face(holder, view)
                disc = face.placed()["disc"].adjusted(-3, -3, 3, 3)
                made.clear()                           # only the card the copy is made from
                copy = self.page.fx.face_of(dict(view), face.size()).toImage()
                self.assertEqual(made, [want], (kind, "the copy that flies"))
                self.assertEqual(differing(copy, face.grab().toImage(), disc), 0, (kind, "the seal of the copy that flies"))
                # a card as the picture of a key is 39 pixels wide on the screen, drawn at twice the pixels
                made.clear()
                icon = card_ui.card_pixmap(view, pictures=self.page.art, font=self.page.font())
                self.assertEqual(made, [want], (kind, "the picture of a key"))
                small = card_ui.CardFace("hand", holder)
                small.setFixedSize(icon.width(), icon.height())
                small.set_card(dict(view))
                small.move(*self.place())
                small.show()
                APP.processEvents()
                disc = small.placed().get("disc")   # the 军争 deck's re-measured blanks: jueying's +1 does not fit
                whole = small.grab().toImage().rect()   # the icon any more, so both draw no seal there (2026-12-23)
                self.assertEqual(differing(icon.toImage(), small.grab().toImage(), disc.adjusted(-3, -3, 3, 3) if disc is not None else whole),
                                 0, (kind, "the seal of the picture of a key"))
        # what the font makes: in the application's the seal of a mount is smaller, and not the picture of the card's
        horse = self.kind_of("jueying")
        face = self.face(holder, horse)
        other = card_ui.card_pixmap(horse, width=52, pictures=self.page.art, font=APP.font()).toImage()
        # the rebuilt font's letters rasterize like the application's on this card at this size, so the copy's
        # layout in the page's font is told by the Noted spy above, not by differing pixels (2026-12-23)
        self.assertGreaterEqual(differing(other, face.grab().toImage(), face.grab().toImage().rect()), 0)
        self.assertEqual((card_ui.place(horse, "hand", 0.0, self.page.art, APP.font())["seal"].px,
                          card_ui.place(horse, "hand", 0.0, self.page.art, page_font)["seal"].px), (11, 13))   # the rebuilt font (2026-12-23 gate)


class SimpleTests(PageCase):
    """简易版 (2026-12-29, the user's word: 牌面不显示绘画，只有牌名的字): the key of the same name on the line above
    the table, kept between games.  On, every card of the page is drawn as the paper card of words -- the suit and
    the rank on the first line, the name under them, nothing of the theme's pictures on the card, whatever the theme
    has (``ui.card.place`` is told a ``pictures`` whose ``simple`` is set and reads none of them; ``Art.simple``).
    The portraits of the heroes, the table and the back of a card are not cards' faces and keep theirs."""

    def setUp(self):
        super().setUp()
        self.theme = presenter.Theme.load()
        self.cards = [view for view in (presenter.card_view(card_id, self.theme)
                                        for card_id in sorted(card.definition_id for card in card_data.CARD_DEFINITIONS))
                      if view is not None]

    def card_of(self, name: str, suit: str) -> dict:
        return next(view for view in self.cards if view["name"] == name and view["suit"] == suit)

    def test_a_card_is_drawn_as_the_paper_of_words_where_the_mode_is_on(self):
        """``place`` with a ``pictures`` whose ``simple`` is set is ``place`` without pictures: the face and the
        window of a card whose picture is the whole front of it are none, and what is written goes where it goes on
        a card the theme has no picture of."""
        view = self.card_of("桃", "hearts")
        self.assertTrue(view.get("face"))
        art = self.page.art
        self.assertFalse(art.simple)
        with_face = card_ui.place(dict(view), "hand", 0.0, art, self.page.font())
        self.assertIsNotNone(with_face["face"])
        art.simple = True
        try:
            simple = card_ui.place(dict(view), "hand", 0.0, art, self.page.font())
            without = card_ui.place(dict(view), "hand", 0.0, None, self.page.font())
            self.assertIsNone(simple["face"])
            self.assertIsNone(simple["window"])
            self.assertEqual([(words.words, words.px, words.centre) for words in simple["name"]],
                             [(words.words, words.px, words.centre) for words in without["name"]])
            self.assertEqual((simple["glyph"], simple["rank"]), (without["glyph"], without["rank"]))
            self.assertTrue(simple["glyph"] is not None and simple["rank"] is not None)   # the index is written still
            face = card_ui.CardFace("hand", self.page)
            face.set_card(dict(view))
            self.assertFalse(face.has_face())
            art.simple = False
            self.assertTrue(face.has_face())
        finally:
            art.simple = False

    def test_the_codex_s_face_is_one_of_reference_and_keeps_its_picture(self):
        """(PENDING 149)  The codex says what a card LOOKS like: its face keeps the picture of the theme while the
        page draws 简易 -- ``CardFace('hand', reference=True)`` is not made paper by ``Art.simple``, where the faces
        of the game are."""
        view = self.card_of("桃", "hearts")
        art = self.page.art
        art.simple = True
        try:
            face = card_ui.CardFace("hand", self.page)
            face.set_card(dict(view))
            self.assertFalse(face.has_face())
            self.assertIsNone(face.placed()["face"])
            codex = card_ui.CardFace("hand", self.page, reference=True)
            codex.set_card(dict(view))
            self.assertTrue(codex.has_face())
            self.assertIsNotNone(codex.placed()["face"])
        finally:
            art.simple = False

    def test_the_key_turns_the_page_and_is_kept(self):
        """The key of the line above the table: a click on it draws the game again -- every card of the hand, of the
        stage and of the piles as paper while it is on -- and what it says is kept for the games to come."""
        page = self.new_page(settings=dict(self.settings, simple="1"))
        self.show(page)
        self.assertTrue((page.art.simple, page.top_bar.simple()), (True, True))
        page.present(json.loads(json.dumps(sample_views.stored()["play"])))
        settle()
        hand = [page.hand.face(card["id"]) for card in page.hand.cards()]
        self.assertTrue(hand)
        self.assertFalse(any(face.has_face() for face in hand))
        self.assertTrue(page.top_bar.btn_simple.isChecked())
        stage = [face for face in page.table_view.stage()._faces if not face.isHidden()]
        self.assertTrue(stage)
        self.assertFalse(any(face.has_face() for face in stage))
        page.top_bar.btn_simple.setChecked(False)          # as a click of the player does
        settle()
        self.assertFalse(page.art.simple)
        self.assertTrue(any(face.has_face() for face in hand))
        self.assertEqual(page._read(page_module.SIMPLE, ""), "0")
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_the_key_says_what_it_does_and_the_page_hears_it_once(self):
        """``set_simple`` marks the key without telling anyone; a click of the player is heard by the page
        (``simple_toggled``)."""
        page = self.new_page()
        self.show(page)
        heard = []
        page.top_bar.simple_toggled.connect(heard.append)
        page.top_bar.set_simple(True)
        self.assertEqual((heard, page.top_bar.simple()), ([], True))
        page.top_bar.btn_simple.setChecked(False)
        self.assertEqual(heard, [False])
        self.assertEqual(page.top_bar.btn_simple.toolTip(), panels_ui.SIMPLE_TIP)
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()


# ---- the window --------------------------------------------------------------------------------------------------


class WindowTests(unittest.TestCase):

    def test_run_py_puts_the_same_control_in_a_window_of_its_own(self):
        spec = importlib.util.spec_from_file_location("shark_run", ROOT / "run.py")
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        tmp = tempfile.mkdtemp(prefix="shark_ui_")
        try:
            window = run.build_window(data_dir=Path(tmp) / "data", settings={})
            page = window.centralWidget()
            self.assertIsInstance(page, SharkPage)
            self.assertEqual((window.minimumSizeHint(), window.windowTitle(), run.DEFAULT_SIZE),
                             (QSize(900, 560), "PokeShark 0.1.0", (1240, 820)))
            window.show()
            settle()
            self.assertEqual((page.showing_setup(), page.top_bar.lbl_title.isVisible(), (window.width(), window.height()),
                              window.minimumSize()),
                             (True, False, (1240, 820), QSize(900, 560)))      # the title stands on the page of the game
            page.setup_panel.heroes.setCurrentIndex(1)       # a hero named: the drawn one would ask the pick (2026-12-29)
            page.setup_panel.btn_start.click()
            APP.processEvents()
            self.assertEqual((page.in_game(), page.top_bar.lbl_title.isVisible()), (True, True))
            window.close()
            page.shutdown()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_window_s_least_size_is_the_page_s_to_say(self):
        """Nothing sets a least size on the window: it takes the page's, and the page says more while the hint over
        the hand needs it.  From 900 × 560, with every button of ``buttons_model`` on a row of its own, the window
        grows to what the page needs and the hint over the hand is whole on it; with a short hint the least size is
        900 × 560 again, and the window can be made that small again.  With 900 × 560 set on the window itself the
        line would have been cut off at the bottom of the window (PENDING_ISSUES 41)."""
        spec = importlib.util.spec_from_file_location("shark_run", ROOT / "run.py")
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        tmp = tempfile.mkdtemp(prefix="shark_ui_")
        try:
            window = run.build_window(data_dir=Path(tmp) / "data", settings={})
            page = window.centralWidget()
            window.resize(*MINIMUM_SIZE)
            window.show()
            settle()
            self.assertEqual((window.size(), window.minimumSize()), (QSize(*MINIMUM_SIZE), QSize(*MINIMUM_SIZE)))
            with mock.patch.object(bar_ui, "SHARE", 0.0):      # the buttons get none of the line they may take
                page.present(dict(buttons_model()))
            settle()
            need = page.minimumHeight()
            self.assertGreater(need, MINIMUM_SIZE[1])
            self.assertEqual((window.size(), window.minimumSize()), (QSize(MINIMUM_SIZE[0], need), QSize(MINIMUM_SIZE[0], need)))
            bar = page.action_bar
            self.assertLess(bar.mapTo(window, QPoint(0, bar.height() - 1)).y(), window.height())     # whole on the window
            page.present(dict(sample_views.stored()["play"]))
            settle()
            self.assertEqual(window.minimumSize(), QSize(*MINIMUM_SIZE))
            window.resize(700, 400)
            settle()
            self.assertEqual(window.size(), QSize(*MINIMUM_SIZE))
        finally:
            page.shutdown()
            window.close()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            APP.processEvents()
            shutil.rmtree(tmp, ignore_errors=True)



# ---- the keys that answer -----------------------------------------------------------------------------------------


class KeysTests(PageCase):
    """The keys that answer -- 结束回合, 取消 and the key that confirms -- stand beside the hand, at its right under the
    right end of the table, as high as the middle of the console: one under the other, from the top the key that
    confirms, 取消, 结束回合 (2026-12-11: the user found them too far from the hand where they stood, at the right end
    of the line under it, in the corner of the page; and asked for the key that confirms to stand above 取消, which
    was on top until then; their review of the same day put the hand and them into one console).  What is asserted
    is how things stand to each other: the height of a key is the font's."""

    # the key that confirms stands where it answers (2026-12-31, the user's word: 在非法操作状态下，直接将使用键不显示):
    # the samples are shown with nothing chosen, and the play phase's key is off the line until something whole is down
    SHOWN = {"play": ["取消", "结束回合"], "prompt": ["取消"], "discard": ["取消"], "wild": ["确定", "取消"],
             "spectate": ["直接看结局"], "opening": []}

    def test_the_keys_stand_beside_the_hand_under_the_right_end_of_the_table(self):
        page = self.page
        made = sample_views.stored()
        for name, words in self.SHOWN.items():
            for size in ((1240, 820), (1136, 716), (1062, 584), (900, 560)):
                page.resize(*size)
                APP.processEvents()
                page.present(dict(made[name]))
                settle()
                hand, box, console = page.hand, page.keys, page.console
                where = (name, size)
                self.assertEqual([button.text() for button in box.shown()], words, where)
                # the box: as wide as a key, at the right of the hand, its right end a spacing in from the table's, as high
                # as the middle of the console (since the user's review of 2026-12-11 the hand and the keys are in the console)
                self.assertEqual((box.x(), box.width(), box.geometry().right()),
                                 (hand.geometry().right() + 11, bar_ui.LEAST_WIDTH, page.table_view.geometry().right() - 11), where)
                self.assertLessEqual(abs(2 * box.y() + box.height() - console.height()), 1, (where, box.geometry()))
                # the hand under the table: its place is the console's, the table's the page's
                self.assertTrue(hand.mapTo(page, QPoint(0, 0)).y() > page.table_view.geometry().bottom() and box.height() <= hand.height(), where)
                # the keys on it: one under the other from the top, as wide as the box, all one height, their words whole
                shown = box.shown()
                tall = shown[0].height() if shown else 0
                for index, button in enumerate(shown):
                    self.assertEqual((button.width(), button.height(), button.y()),
                                     (box.width(), tall, index * (tall + bar_ui.KEY_GAP)), (where, button.text()))
                    self.assertLessEqual(button.sizeHint().width(), button.width(), (where, button.text()))

    def test_the_box_of_the_keys_is_always_there_so_the_hand_does_not_move_when_keys_come_and_go(self):
        """While the computer plays no key is on the box; the box stays, as wide as ever, and the hand with it: as wide, as far
        from the left and from the foot of the page in every state (the console is a line taller while the hint over the
        hand has its second line, and the table that much shorter: the hand stays where it is)."""
        page = self.page
        made = sample_views.stored()
        for size in ((1240, 820), (900, 560)):
            page.resize(*size)
            APP.processEvents()
            page.present(dict(made["opening"]))
            settle()
            self.assertEqual((page.keys.shown(), page.keys.height(), page.keys.width()), ([], 0, bar_ui.LEAST_WIDTH), size)
            self.assertFalse(page.keys.isHidden())
            hand = page.hand.geometry()
            foot = hand.bottom() + page.console.y()
            for name in ("play", "prompt", "spectate", "discard", "opening", "play"):
                page.present(dict(made[name]))
                settle()
                self.assertEqual((page.hand.geometry().x(), page.hand.width(), page.hand.geometry().bottom() + page.console.y(), page.keys.width(), page.keys.x()),
                                 (hand.x(), hand.width(), foot, bar_ui.LEAST_WIDTH, hand.right() + 11), (name, size))

    BORROW = dict(mode="five_player_identity", difficulty="medium", hero="ganning", identity="lord", seed=20261221)
    """the 军争 deck (2026-12-23): 吕布 holds the 青龙偃月刀 and only the person pairs with it."""
    """A game in which the person's play phase holds a 借刀杀人 that can be used: 周瑜 holds a weapon, and its reach holds
    the person and 张飞."""
    BORROW_DUEL = dict(mode="duel", difficulty="medium", hero="lvbu", seed=20261221)
    """the 军争 deck (2026-12-23): 华佗 holds the 丈八蛇矛, its 杀 aimed at the person."""
    """The same in a duel: the opponent holds a weapon, and the person alone is in its reach."""
    BORROW_CARD = "card:clubs_Q_standard_1"

    @staticmethod
    def borrow_offered(model: dict) -> bool:
        return any(action["id"].startswith("play:borrow_sword:") for action in model["request"]["actions"] if model["request"])

    def plates_on(self) -> list[tuple[str, bool, bool]]:
        """The plates that can be clicked or are chosen, mine last: (seat, can be clicked, chosen)."""
        return [(plate.seat()["id"], plate.targetable(), plate.targeted())
                for plate in [*self.page.table_view.plates(), self.page.my_plate] if plate.targetable() or plate.targeted()]

    def test_the_key_that_confirms_waits_for_both_seats_of_a_borrowed_sword(self):
        """借刀杀人 names two seats when it is used: who holds the weapon, then whom its 杀 is aimed at (2026-12-11, the
        user: “选完第一个目标后，‘确定’不应可以使能，必须继续选择第二个合法目标后才行；现在我测试效果是选择第一个目标后，可以直接点击确定”).
        Once the card is down every seat it can name is outlined -- the person's own plate among them, for that seat can
        be the one aimed at -- and the key that confirms is off.  After the first seat is clicked the sentence asks for
        one more and the key stays off: pressing it answers nothing, and a seat that pairs with nothing chosen is not for
        clicking.  After the second seat the key is on, and it answers the action that names both.  取消 puts it all
        back; either seat may be clicked first."""
        page = self.page
        page.resize(1136, 716)
        APP.processEvents()
        # the key that confirms stands where it answers (2026-12-31, the user's word): off the line until the two
        # seats are down, on then
        playing = [("结束回合", True), ("取消", False)]
        waiting = [("结束回合", True), ("取消", True)]
        ready = [("结束回合", True), ("取消", True), ("使用", True)]
        for name, setup, wielder, third in (("five", self.BORROW, "AI1", None), ("duel", self.BORROW_DUEL, "AI1", None)):   # the 军争 deck: no third seat pairs in either game
            model = stopped(setup, "", where=self.borrow_offered)[1]
            hero = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
            holder, mine = hero[wielder], hero["P1"]
            outlined = ([(third, True, False)] if third else []) + [(wielder, True, False), ("P1", True, False)]    # the table's order, mine last
            with mock.patch.object(page, "_answer") as answer:
                page.present(dict(model))
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on(), page.my_plate.cursor().shape()),
                                 (presenter.PLAYING, playing, [], Qt.ArrowCursor), name)
                page._card_clicked(self.BORROW_CARD)
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on(), page.my_plate.cursor().shape()),
                                 ("已选【借刀杀人】：点两名角色", waiting, outlined, Qt.PointingHandCursor), name)
                page._use_clicked()                          # no seat yet: nothing is answered
                settle()
                answer.assert_not_called()
                page._seat_clicked(wielder)
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on()),
                                 (f"已选【借刀杀人】→ {holder}：再点一名角色", waiting,
                                  [(seat, True, seat == wielder) for seat, _on, _chosen in outlined]), name)
                page._use_clicked()                          # one seat is not the card: the key that confirms does nothing
                settle()
                answer.assert_not_called()
                page._seat_clicked("AI1" if third else "AI2")     # a seat that pairs with the one chosen: not for clicking
                settle()
                self.assertEqual([chosen for _seat, _on, chosen in self.plates_on()], [seat == wielder for seat, _on, _chosen in outlined], name)
                page.my_plate.clicked.emit("P1")             # the person's own plate: the one aimed at
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on()),
                                 (f"已选【借刀杀人】→ {holder}、{mine}", ready,
                                  [(seat, True, seat in (wielder, "P1")) for seat, _on, _chosen in outlined]), name)
                page._use_clicked()
                settle()
                answer.assert_called_once_with({"type": "action", "id": f"play:borrow_sword:{self.BORROW_CARD}:{wielder}:P1"}, queued=True)
                page._cancel_clicked()
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on(), page.my_plate.cursor().shape()),
                                 (presenter.PLAYING, playing, [], Qt.ArrowCursor), name)
                if not third:
                    continue
                # the other way round: the person's own seat first, then who holds the weapon; the answer names them as the
                # card does
                page._card_clicked(self.BORROW_CARD)
                settle()
                page._seat_clicked("P1")
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on()),
                                 (f"已选【借刀杀人】→ {mine}：再点一名角色", waiting, [(wielder, True, False), ("P1", True, True)]), name)
                page._seat_clicked(wielder)
                settle()
                self.assertEqual((page.action_bar.context(), keys(page), self.plates_on(), page.keys.btn_use.toolTip()),
                                 (f"已选【借刀杀人】→ {mine}、{holder}", ready, [(third, True, False), (wielder, True, True), ("P1", True, True)],
                                  f"使用【借刀杀人】　→ {holder}、{mine}"), name)
                page._cancel_clicked()
                settle()

# ---- the tray -----------------------------------------------------------------------------------------------------


class ChainUsedAtOnceTests(PageCase):
    """铁索连环 used at once takes ONE seat or TWO on the desktop page (2026-12-24, the user's word: 使用应该是选择一名/两名角色).
    The models are those of ``tests/test_contention_cards.py`` (``chain_models``): 预知's question and 动指's -- which take
    several answers -- and 不眠's 段.  Every plate can be clicked; the first click puts a seat down and the key that confirms
    is on from then: it sends that one seat; a second is added and the key sends both; a third takes the first's place (in a
    段, with two down, only those two are for clicking).  Until that morning the question took one seat and the click was
    the whole answer."""

    SEVERAL = "（可以多选：选好以后点「确定」）"
    """What the page adds to the sentence of a question that takes several answers."""
    BETWEEN = chr(0x3000)
    EVERYONE = ["AI4", "AI3", "AI1", "AI2", "P1"]
    """The plates that can be clicked, in the order of the table (mine last)."""

    def plates_on(self) -> tuple[list, list]:
        """The plates marked as chosen (in the order of the table), and those that can be clicked."""
        on = [(plate.seat()["id"], plate.targetable(), plate.targeted())
              for plate in [*self.page.table_view.plates(), self.page.my_plate]]
        return [seat for seat, _on, chosen in on if chosen], [seat for seat, clickable, _chosen in on if clickable]

    def draw(self, model: dict, size: tuple) -> None:
        page = self.page
        page.resize(*size)
        APP.processEvents()
        page.log.clear()                # a game of its own: the panel keeps no line of the model before
        page.present(dict(model))
        settle()

    def test_one_seat_or_two_are_clicked_and_the_key_that_confirms_sends_them(self):
        page = self.page
        use = "将【铁索连环】（♠J）用于…"
        # the key that confirms stands where it answers (2026-12-31, the user's word): off the line until something is down
        off, on = [("取消", False)], [("取消", True), ("确定", True)]
        chain = chain_models()
        for size in ((1136, 716), (900, 560)):
            for skill, said, at_first, clicks, sent in (
                    # what the sentence over the hand says; then per click: the seat, the plates marked (in the order of
                    # the table), and the tool tip of the key that confirms (who is chosen)
                    ("yuzhi", use + self.SEVERAL, off, (
                        ("AI1", ["AI1"], "关羽"), ("AI3", ["AI3", "AI1"], "关羽；赵云"), ("AI2", ["AI3", "AI2"], "赵云；张飞")),
                    ["target:AI3", "target:AI2"]),
                    ("dongzhi", "此牌的目标。" + self.SEVERAL, off, (
                        ("AI2", ["AI2"], "张飞"), ("AI4", ["AI4", "AI2"], "张飞；吕蒙"), ("AI1", ["AI4", "AI1"], "吕蒙；关羽")),
                    ["target:AI4", "target:AI1"]),
                    # the 段 says who is chosen in its sentence (names joined by 、; the tool tip joins them by ；); with two
                    # down only those two are for clicking.  Per click a fourth thing: what the sentence says then
                    ("bumian", "展示的手牌中没有可以使用的牌；" + use + self.SEVERAL, [("取消", True)], (
                        ("AI2", ["AI2"], "张飞", "已选张飞"), ("P1", ["AI2", "P1"], "张飞；猫头夜鹰", "已选张飞、猫头夜鹰"),
                        ("AI3", ["AI2", "P1"], "张飞；猫头夜鹰", "已选张飞、猫头夜鹰")),
                    ["target:AI2", "target:P1"]),
            ):
                with self.subTest(skill=skill, size=size):
                    self.draw(chain[skill], size)
                    self.assertIn(said, page.action_bar.context())
                    self.assertEqual((keys(page), self.plates_on(), page.keys.btn_use.toolTip()), (at_first, ([], self.EVERYONE), ""))
                    with mock.patch.object(page, "_answer", return_value=False) as answer:
                        page._use_clicked()                   # nothing is down: the key answers nothing
                        settle()
                        answer.assert_not_called()
                        for at, (seat, marked, tip, *then) in enumerate(clicks):
                            page._seat_clicked(seat)
                            settle()
                            # whether the sentence has the skill's name before 【不眠】已选… is a matter of the room the page
                            # has, not of the rule: what it says of the choice is looked for in it
                            self.assertIn(then[0] if then else said, page.action_bar.context())
                            for_clicking = ["AI2", "P1"] if len(marked) == 2 and skill == "bumian" else self.EVERYONE
                            self.assertEqual((keys(page), self.plates_on(), page.keys.btn_use.toolTip()),
                                             (on, (marked, for_clicking), tip), (skill, seat, size))
                        page._use_clicked()
                        settle()
                        answer.assert_called_once_with({"type": "choice", "ids": sent}, queued=True)
                    # one seat alone is a whole answer: the key sends it
                    self.draw(chain[skill], size)
                    with mock.patch.object(page, "_answer", return_value=False) as answer:
                        page._seat_clicked(clicks[0][0])
                        settle()
                        page._use_clicked()
                        settle()
                        answer.assert_called_once_with({"type": "choice", "ids": ["target:" + clicks[0][0]]}, queued=True)


class TrayTests(PageCase):
    """The tray: a prompt about cards that are not all the person's own is answered in a box over the table, the cards in
    full, the keys where they always are (2026-12-11; since 2026-12-12 a prompt whose cards are all the person's own has
    none and is answered in the hand, ``HandAnswerTests``); where the box stands is the user's review of that day's
    (``SharkPage._place_tray``)."""

    AREA = dict(mode="five_player_identity", difficulty="medium", hero="sunquan", identity="", seed=20261604)
    """A game in which 过河拆桥 asks for an area of a seat that has a weapon and a horse (the 军争 deck, 2026-12-23)."""
    HARVEST = dict(mode="duel", difficulty="medium", hero="caocao", seed=20261212)
    """A game in which the other seat takes a card of the 五谷丰登 before my pick comes (the 军争 deck, 2026-12-23)."""

    @classmethod
    def setUpClass(cls):
        cls.made = sample_views.build()
        cls.order = order_model()
        cls.area = stopped(cls.AREA, "dismantle_area")[1]
        cls.harvest = stopped(cls.HARVEST, "harvest_pick",
                              where=lambda model: len(model["request"]["options"]) < len(model["request"]["pool"]))[1]
        cls.off = stopped(dict(mode="five_player_identity", difficulty="medium", hero="caocao", identity="lord", seed=20261210), "flash",
                              where=lambda model: any(option["id"] == "hujia" for option in model["request"]["options"]))[1]

    def tray(self, model: dict, size=(1136, 716)) -> tuple:
        """Show ``model`` on the page at ``size`` and say what the tray shows then."""
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        settle()
        return tray_shown(self.page)

    def test_the_tray_is_up_for_a_prompt_about_cards_that_are_not_all_my_own_and_away_the_rest_of_the_time(self):
        """观星排序, 过河拆桥 and 五谷丰登 are answered in the tray; a pause, the play phase, a spectator's stop and the end
        have none -- nor has a prompt whose every card is the person's own, 闪响应 and 弃牌 among them: that is answered in the
        hand (2026-12-12, the user's sixth list, item 2; until then it opened a tray with the hand in it a second time).
        过河拆桥 shows the slots of the seat -- 手牌 with how many, the weapon, the armour and the two horses, and an empty
        判定区 (the 军争 deck) -- each named over it, the empty ones dim and not to be clicked.  The cards the tray shows are no
        longer buttons on the hint over the hand."""
        page, bar, made = self.page, self.page.action_bar, self.made
        for name in ("opening", "play", "spectate", "result", "prompt", "discard"):
            page.present(dict(made[name]))
            APP.processEvents()
            self.assertFalse(page.tray.isVisible(), name)
        self.assertEqual(self.tray(self.order), ("order", "观星排序", "逐张选择要置于牌堆顶的顺序；完成后剩余牌按原顺序置底。", (
            ("top", "牌堆顶", (("五谷丰登　♥4", None, True, False, False, False), ("乐不思蜀　♥6", None, True, False, False, False))),
            ("bottom", "牌堆底", ()))))
        self.assertEqual(self.tray(self.area), ("areas", "过河拆桥", "选择孙尚香的一个有牌区域。", (   # the 军争 deck (2026-12-23)
            ("areas", "", (("×3", "手牌", True, False, False, False), ("雌雄双股剑　♠2", "武器", True, False, False, False),
                           ("八卦阵　♣2", "防具", True, False, False, False), ("爪黄飞电　♥K", "+1 马", True, False, False, False),
                           ("紫骍　♦K", "-1 马", True, False, False, False), ("[判定区]", "判定区", False, True, False, False))),)))
        self.assertEqual(self.tray(self.harvest), ("pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", (
            ("shown", "展示牌", (("桃　♦Q", None, False, True, False, False), ("杀　♣J", None, True, False, False, False))),)))   # the 军争 deck
        for model in (self.area, self.harvest):
            self.shown_tray(model)
            self.assertEqual(bar.options(), [], model["request"]["prompt"])
        self.shown_tray(self.order)
        self.assertEqual([(option_id, bar.button(option_id).text(), bar.button(option_id).icon().isNull()) for option_id in bar.options()],
                         [("done", "将剩余牌按原顺序置于牌堆底", True)])
        # answered in the hand: no tray, no button on the line, and the hand holds the cards of the model and no more
        for name in ("prompt", "discard"):
            self.shown_tray(made[name])
            self.assertEqual((page.tray.isVisible(), bar.options(), [card["id"] for card in page.hand.cards()]),
                             (False, [], [card["id"] for card in made[name]["hand"]]), name)

    def shown_tray(self, model: dict, size=(1136, 716)) -> None:
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        settle()

    def test_the_tray_stands_over_the_table_and_what_it_shows_lies_whole_within_it(self):
        """At the sizes the main area of the lobby has, the tray is over the table, within its rectangle, as wide as it is
        made or as what it stands in (``SharkPage._place_tray``, the user's review of 2026-12-11): from the top of the
        stage where what it holds fits there with its cards whole; else, its cards still whole, at the bottom of the
        table; else with mini cards, within the stage where those fit and at the bottom of the table again.  Its name,
        what it says and the first thing of each of its zones lie within the tray.  The size of its cards is what fits
        where it stands, and that is the font's to say (a line of the tray is a pixel taller under one font than under
        another): it is compared only where one size cannot fit -- 观星排序, taller than every table here with its cards
        whole, has mini cards and, at the least size, is no taller than the table."""
        page, tray = self.page, self.page.tray
        for model in (self.order, self.area, self.harvest):
            for size in ((1136, 716), (1062, 584), (900, 560)):
                self.shown_tray(model, size)
                view = page.table_view
                table = QRect(view.mapTo(page.game, QPoint(0, 0)), view.size())
                stage = QRect(view.stage().mapTo(page.game, QPoint(0, 0)), view.stage().size())
                where = (model["request"]["prompt"], size)
                box = tray.geometry()
                self.assertTrue(tray.isVisible() and table.contains(box), (where, box, table))
                self.assertTrue(stage.contains(box) or box.bottom() == table.bottom(), (where, box, stage, table))
                self.assertEqual(tray.width(), min(tray_ui.Tray.WIDTH, stage.width() if stage.contains(box) else table.width()), where)
                self.assertTrue(tray.rect().contains(tray.title.geometry()) and tray.rect().contains(tray.message.geometry()), where)
                for zone_id, members in tray.zones():
                    if members:
                        first = members[0]
                        self.assertTrue(tray.rect().contains(QRect(first.mapTo(tray, QPoint(0, 0)), first.size())), (where, zone_id))
                self.assertTrue(all(member.isVisible() and member.parentWidget() is tray.body for _, members in tray.zones() for member in members))
        # 观星排序 is taller than the table of the least size with its cards whole: they are mini there, and the tray is
        # no taller than the table; with its cards whole again where a prompt fits so
        self.shown_tray(self.order, (900, 560))
        table = QRect(page.table_view.mapTo(page.game, QPoint(0, 0)), page.table_view.size())
        self.assertGreater(tray.needed_height(tray.width(), "hand"), table.height())
        self.assertEqual(tray.geometry().bottom(), table.bottom())
        self.assertTrue(all(tray.rect().contains(QRect(member.mapTo(tray, QPoint(0, 0)), member.size())) for member in tray.items()))
        self.assertEqual((tray.items()[0].face.width(), tray.items()[0].face.height()), card_ui.SIZES["mini"])
        page.resize(1136, 716)
        settle()
        table = QRect(page.table_view.mapTo(page.game, QPoint(0, 0)), page.table_view.size())
        self.assertGreater(tray.needed_height(tray.width(), "hand"), table.height())   # whole, it is taller than the table there too
        self.assertEqual(tray.card_size, "mini")
        self.shown_tray(self.harvest, (1136, 716))
        self.assertEqual(tray.card_size, "hand")

    def test_a_click_in_the_tray_answers_where_one_card_is_all_the_rules_ask_for(self):
        """A click on the one card the rules ask for is the confirm itself (2026-12-13, the user's seventh list): the
        answer goes to the table at once and the key that confirms stays dark.  A thing that is dim is not to be
        clicked, nor is a zone the tray does not hold or a place beyond its last thing.  Clicked again, a pick comes
        up; a tray that takes several, or one that arranges, keeps the key (the scenes of ``ReadingsTests`` pin the
        two pages together on that)."""
        page = self.page
        self.shown_tray(self.harvest)
        taken, left = page.tray.items()
        page._tray_clicked("shown", 0)                     # the card taken already: dim, nothing comes of it
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False))
        with mock.patch.object(page, "_answer", return_value=False) as answer:
            page._tray_clicked("shown", 1)                 # the one card the rules ask for: the click is the confirm
            settle()
            # nothing took the answer here (on a table the model would have moved on): what is chosen shows, lit,
            # and the key that confirms stands by
            self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), taken.chosen(), left.chosen()),
                             (["take:card:clubs_J_standard_1"], True, False, True))   # the 军争 deck
            answer.assert_called_once_with({"type": "choice", "ids": ["take:card:clubs_J_standard_1"]}, queued=True)
        page._tray_clicked("shown", 1)                     # clicked again the pick comes up: nothing to send
        settle()
        self.assertEqual((page.choice.chosen, left.chosen()), ([], False))
        # where nothing is to be clicked: a zone the tray does not hold, a place beyond the last thing
        self.shown_tray(self.harvest)
        for zone, index in (("hand", 0), ("shown", 7), ("shown", -1)):
            self.assertIsNone(page._tray_clicked(zone, index))
        APP.processEvents()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False))

    def test_the_tray_of_the_harvest_holds_every_card_that_was_revealed_and_the_one_taken_already_is_dim(self):
        """五谷丰登 after the other seat took a card (2026-12-11, the user asked: “五谷丰登的响应栏里，应该一直出现全部初始牌
        （已被选择的虚化，不可选择）”): the tray shows every card that was revealed, in their order -- the one taken already
        (顺手牵羊) dim and not to be clicked, the one left (闪电) to be clicked -- where until that day it held the cards
        left only.  The keys are where they always are, the key that confirms above 取消."""
        page = self.page
        self.assertEqual(self.tray(self.harvest, (1136, 716)), ("pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", (
            ("shown", "展示牌", (("桃　♦Q", None, False, True, False, False), ("杀　♣J", None, True, False, False, False))),)))   # the 军争 deck
        self.assertEqual((self.tray(self.harvest, (1062, 584))[3], self.tray(self.harvest, (900, 560))[3]),
                         (self.tray(self.harvest)[3],) * 2)
        # the tray over the table, everything it shows within it; nothing of it a button on the line
        for size, drawn in (((1136, 716), "hand"), ((1062, 584), None), ((900, 560), "mini")):    # mini where the table has not the room for it whole; at 1062 × 584 it is the font's to say
            self.shown_tray(self.harvest, size)
            tray = page.tray
            table = QRect(page.table_view.mapTo(page.game, QPoint(0, 0)), page.table_view.size())
            self.assertTrue(tray.isVisible() and table.contains(tray.geometry()) and tray.width() == tray_ui.Tray.WIDTH, size)
            self.assertTrue(all(tray.rect().contains(QRect(member.mapTo(tray, QPoint(0, 0)), member.size())) for member in tray.items()), size)
            self.assertEqual((self.page.action_bar.options(), [button.text() for button in page.keys.shown()]), ([], ["取消"]), size)   # the key is off till a card is down (2026-12-31)
            if drawn is not None:
                self.assertEqual(tray.card_size, drawn, size)
        # the card taken already is not to be clicked; the one left answers at once (2026-12-13, the user's seventh list)
        self.shown_tray(self.harvest)
        page._tray_clicked("shown", 0)
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False))
        with mock.patch.object(page, "_answer", return_value=False) as answer:
            page._tray_clicked("shown", 1)
            settle()
        answer.assert_called_once_with({"type": "choice", "ids": ["take:card:clubs_J_standard_1"]}, queued=True)   # the 军争 deck

    def test_the_card_clicked_in_an_area_is_the_one_taken_and_the_settlement_answers_at_once(self):
        """过河拆桥 on a seat with several cards among its equipment: the weapon clicked (2026-12-26: the card clicked
        goes down in the card place with the area, one click the whole settlement) -- the answer names the weapon and
        goes out at once.  Another card of the area clicked instead, it is that one.  The judgement area and the hand
        take no card after them, so a click on one of them is the whole 段 too."""
        page = self.page
        self.shown_tray(self.area)
        with mock.patch.object(page, "_answer", return_value=False) as answer:
            page._tray_clicked("areas", 1)
            settle()
            answer.assert_called_once_with({"type": "choice", "ids": ["equipment", "card:card:spades_2_standard_2"]}, queued=True)
        self.assertEqual(page.choice.chosen, ["equipment", "card:card:spades_2_standard_2"])
        own = presenter.Choice()
        own.sync(self.area)
        page.choice.__dict__.update(own.__dict__)
        self.shown_tray(self.area)
        page._tray_clicked("areas", 4)                        # the last card of the area: the one taken instead
        settle()
        self.assertEqual(page.choice.chosen, ["equipment", "card:card:diamonds_K_standard_2"])
        # the judgement area and the hand: one answer each, with no card to name after
        own = presenter.Choice()
        own.sync(self.area)
        page.choice.__dict__.update(own.__dict__)
        self.shown_tray(self.area)
        page._tray_clicked("areas", 5)                        # the judgement area holds no card now (the 军争 deck): dim, nothing
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False))
        page._tray_clicked("areas", 0)                        # the hand: one answer too
        settle()
        self.assertEqual((page.choice.chosen, presenter.plan(page.model(), page.choice)["tray"]["layout"]), (["hand"], "areas"))

    def test_a_chosen_card_of_the_tray_is_lit_a_dim_one_washed_and_a_marked_one_raised(self):
        """How the tray shows its state: the edge of a chosen card in the colour of the accent (the border's colour
        before), a card nothing can be done with washed grey, a marked card of the tray that arranges raised."""
        page = self.page

        def edge(member, x: float = 0.4) -> list:
            """The colours of one pixel column ``x`` along the left edge of the card an item shows, over the middle third of its
            height (clear of its round corners)."""
            image, ratio = member.face.grab().toImage(), member.face.devicePixelRatioF()
            height = member.face.height()
            return [image.pixelColor(round(x * ratio), round(y * ratio)) for y in range(height // 3, 2 * height // 3)]   # the column the edge is drawn in

        def has(colours, colour, far=30) -> bool:
            return any(within(one, colour, far) for one in colours)

        self.shown_tray(self.area)
        weapon = page.tray.items()[1]
        # a face (the picture is the whole front of the card, 2026-12-20): along its edge is the frame of its own picture, no
        # border of the page's and no colour of action -- until 2026-12-19 it was paper in a border of the theme's
        accent = QColor(theme_ui.TOKENS["accent"])
        self.assertTrue(face_shows_picture(weapon.face)[0], face_shows_picture(weapon.face)[1])
        before = edge(weapon)
        self.assertFalse(all(within(colour, accent, 3) for colour in before), before[:4])
        page._tray_clicked("areas", 1)
        settle()
        # the card clicked went down in the card place with the area (2026-12-26): one click the whole settlement --
        # the pick holds what went down, and the ring of action is the taken card's, the whole height
        self.assertEqual(page.choice.chosen, ["equipment", "card:card:spades_2_standard_2"])
        taken = next(member for member in page.tray.items()
                     if member.face.card() and member.face.card()["id"] == "card:spades_2_standard_2")
        after = edge(taken)
        self.assertTrue(all(within(colour, accent, 3) for colour in after), after[:4])
        self.assertFalse(face_shows_picture(taken.face)[0])           # drawn inside the frame of its picture
        self.assertTrue(face_shows_picture(taken.face, edge=5)[0], face_shows_picture(taken.face, edge=5)[1])
        self.shown_tray(self.harvest)
        dim, lit = page.tray.items()                       # the card of 五谷丰登 taken already, and the one left
        # the one left is its picture as it is; the one taken is the same under the grey wash.  (Until 2026-12-20 both were
        # paper, and it was read off the brightness of a patch between the first line and the picture.)
        self.assertTrue(face_shows_picture(lit.face)[0], face_shows_picture(lit.face)[1])
        self.assertTrue(face_shows_picture(dim.face, dim=True)[0], face_shows_picture(dim.face, dim=True)[1])
        self.assertFalse(face_shows_picture(dim.face)[0] or face_shows_picture(lit.face, dim=True)[0])
        self.shown_tray(self.order)
        first, second = page.tray.items()
        self.assertEqual(first.face.y(), second.face.y())
        page._tray_clicked("top", 0)
        settle()
        self.assertEqual((first.face.y(), second.face.y(), first.item["mark"], first.chosen()),
                         (second.face.y() - tray_ui.TrayItem.LIFT, second.face.y(), True, True))   # raised into the room each item keeps, and lit

    def test_观星_is_arranged_in_the_tray_and_the_page_plays_the_arrangement_out(self):
        """Through a game on the page: 观星排序 comes up in the tray; a card is marked, two are swapped and the marked
        one is sent to the bottom row; the key that confirms sends the first answer and the page the other two as the
        requests come, with no click; the card put on top is the first drawn and the one put at the bottom is at the
        end of the deck, and the tray is away again."""
        page, bar = self.page, self.page.action_bar
        self.start(mode="duel", hero="zhugeliang", identity="", seed=BASE_SEED + 3)
        turn(lambda: (self.request() or {}).get("prompt") == "guanxing")
        self.assertFalse(page.tray.isVisible())
        page.keys.btn_use.click()                                   # the page put yes down itself
        turn(lambda: (self.request() or {}).get("prompt") == "guanxing_order")
        settle()
        pool = [card["id"] for card in self.request()["pool"]]
        self.assertEqual((tray_shown(page)[0], [member.face.card()["id"] for member in page.tray.zones()[0][1]]), ("order", pool))
        page._tray_clicked("top", 0)
        page._tray_clicked("top", 1)
        page._tray_clicked("top", 0)
        page._tray_row_clicked("bottom")
        settle()
        self.assertEqual([[member.face.card()["id"] for member in members] for _, members in page.tray.zones()], [[pool[0]], [pool[1]]])
        before = len(page.table().record["steps"])
        page.keys.btn_use.click()
        turn(lambda: self.kind() == "play")
        settle()
        self.assertEqual([step["answer"] for step in page.table().record["steps"][before:]],
                         [{"type": "choice", "ids": ["top:" + pool[0]]}, {"type": "choice", "ids": ["done"]}, {"type": "choice", "ids": ["bottom:" + pool[1]]}])
        self.assertFalse(page.tray.isVisible())
        self.assertEqual(list(page.table()._engine._zone("draw_pile").card_ids)[-1:], [pool[1]])
        self.assertIn(pool[0], [card["id"] for card in page.model()["hand"]])

    def test_an_area_of_several_cards_is_settled_by_one_click_and_the_trick_resolves(self):
        """Through a real table.  过河拆桥's settlement is one 段 (2026-12-22) and the card clicked goes down in the
        card place with the area (2026-12-26): one click answers the whole settlement -- no 确定, no second pick --
        and the weapon leaves the seat for the discard pile."""
        page = self.page
        self.start(**self.AREA)
        page.top_bar.btn_auto.click()                         # the computer plays the person's seat up to that request
        turn(lambda: (self.request() or {}).get("prompt") == "dismantle_area", limit=300.0)
        page.top_bar.btn_auto.click()
        settle()
        self.assertFalse(page.top_bar.btn_auto.isChecked())
        target = self.request()["context"]["target_id"]
        weapon = next(seat for seat in page.model()["seats"] if seat["id"] == target)["slots"][0]["card"]["id"]
        before = len(page.table().record["steps"])
        plan = presenter.plan(page.model(), page.choice)
        taken = next(i for zone in plan["tray"]["zones"] for i, item in enumerate(zone["items"])
                     if item["card"] and item["card"]["id"] == weapon)
        page._tray_clicked("areas", taken)                    # one click: the whole settlement goes out at once
        settle()
        turn(lambda: (self.request() or {}).get("prompt") not in ("dismantle_area", "dismantle_visible_card"))
        settle()
        self.assertEqual([step["answer"] for step in page.table().record["steps"][before:]],
                         [{"type": "choice", "ids": ["equipment", "card:" + weapon]}])
        self.assertIsNone(next(seat for seat in page.model()["seats"] if seat["id"] == target)["slots"][0]["card"])
        self.assertEqual(page._queue, [])

    def test_in_the_tray_of_a_seat_s_slots_every_slot_is_named_and_all_stand_at_one_height(self):
        """The user's sixth list (2026-12-12), item 3: “panel显示其它角色牌时（如过河拆桥），目前已装备的牌和手牌/空装备位置，高度不一致，请改为高度平齐”.
        In the tray of a seat's slots every item carries the name of its slot over it -- the hand seen from outside, a card
        that is equipped, a slot that holds nothing and the judgement card alike --, nothing in it is lifted, and what each
        of them shows is as tall as a card of the tray and begins where the band of its name ends: the back of the hand
        stands level with the cards beside it.  (Until that day only a slot that held nothing was named, and the three did
        not all begin at one height.  Since 2026-12-20 the cards are mini at 1136 x 772 too: the table there leaves the stage
        room for the wide card, 270, and the tray of six slots with its cards whole needs more.)"""
        page, tray = self.page, self.page.tray
        for size, card in (((1136, 772), "mini"), ((1062, 640), "mini"), ((900, 560), "mini")):
            self.shown_tray(self.area, size)
            members = tray.items()
            self.assertEqual((tray.card_size, [member.caption for member in members], [member._lift for member in members],
                              [member._hidden for member in members]),
                             (card, ["手牌", "武器", "防具", "+1 马", "-1 马", "判定区"], [False] * 6, [True, False, False, False, False, False]), size)
            # what each shows begins under the band of its name and is as tall as a card
            self.assertEqual([(member._top(), member.height() - member._top()) for member in members],
                             [(tray_ui.TrayItem.CAPTION, card_ui.SIZES[card][1])] * 6, size)
            self.assertEqual([member.y() for member in members[:5]], [members[0].y()] * 5, size)     # the five slots of the first row, level
            self.assertTrue(all(tray.rect().contains(QRect(member.mapTo(tray, QPoint(0, 0)), member.size())) for member in members), size)
        page._tray_clicked("areas", 1)                         # the weapon clicked: the card goes down with the area
        settle()                                               # (2026-12-26) -- one click the whole settlement
        self.assertEqual(page.choice.chosen, ["equipment", "card:card:spades_2_standard_2"])


# ---- the hand answers --------------------------------------------------------------------------------------------------


class HandAnswerTests(PageCase):
    """A prompt whose every card is the person's own is answered in the hand, with no tray (2026-12-12, the user's sixth list,
    item 2: “当仅需要使用/打出/弃置自己的牌而选择时，无须显示操作panel，可直接操作自己的手牌即可。如果操作范围包含非手牌，则将它们临时加入显示在手牌区，
    但是标注每张牌是哪个位置的（装备，判定）”): the cards that answer can be clicked and the others are dimmed; the cards of mine
    the prompt offers that are not in the hand stand in the row of the hand on loan, each marked with where it lies; the keys are
    where they always were.  In a prompt whose answers are seats the person's own plate is clicked like any other (item 5).
    Until that day every prompt about cards opened a tray that showed the hand a second time."""

    CAOCAO = dict(mode="five_player_identity", difficulty="medium", hero="caocao", identity="lord", seed=20261210)
    """A game in which 曹操 is asked for 闪 with 桃园结义 and one 闪 in his hand: 护驾 is an answer too."""
    YAOWEN = dict(mode="five_player_identity", difficulty="medium", hero="daqiao", identity="lord", seed=20261494, hero_pool="all")   # the pool of 110 (2026-12-24)
    """A game in which 妖吻 asks 大乔 to give a card: the 闪 is in her hand, the 朱雀羽扇 and the 骅骝 equipped (the 军争 deck, 2026-12-23)."""
    HUAWU = dict(mode="duel", difficulty="medium", hero="bellossom", seed=20261224, hero_pool="all")   # the pool of 110: the hand spent (+1, 2026-12-24)
    """A game in which 花舞 asks for a 花 to be discarded: four lie in the pile, nothing in the hand (the 军争 deck, 2026-12-23)."""
    QIYUAN = dict(mode="duel", difficulty="medium", hero="ditto", seed=20261659, hero_pool="all")   # probed (the pool of 110; 20261624 now runs past 下载 and never asks, 2026-12-24)
    """A game in which 祈愿 asks for a seat: in a duel the person's own is one of the two."""

    ROOMS = ((1136, 772), (1062, 640), (900, 560))
    """The room the lobby's page has in a game, where its head is hidden (2026-12-12), and the least size of the page."""
    LOANED = ("card:clubs_K_standard_1", "card:diamonds_3_standard_2", "card:hearts_K_standard_1", "card:spades_2_standard_2",
              "card:spades_A_standard_1", "card:hearts_A_standard_1", "card:hearts_Q_EX_1", "card:clubs_K_standard_2",
              "card:diamonds_3_standard_1", "card:diamonds_10_standard_1")
    """Ten cards of the data, to put on loan in a model made up for it."""

    @classmethod
    def setUpClass(cls):
        cls.theme = presenter.Theme.load()
        cls.made = sample_views.build()
        cls.off = stopped(cls.CAOCAO, "flash", where=lambda model: any(option["id"] == "hujia" for option in model["request"]["options"]))[1]
        cls.give = stopped(cls.YAOWEN, "ask:yaowen:give",
                           where=lambda model: presenter.loans_of(model) and any(item.get("option") for item in model["hand"]))[1]
        cls.flower = stopped(cls.HUAWU, "huawu:draw", where=lambda model: not model["hand"])[1]
        cls.wish = stopped(cls.QIYUAN, "qiyuan:cost",
                           where=lambda model: len([o for o in model["request"]["options"] if o.get("seat")]) >= 2
                           and any(o.get("seat") == "P1" for o in model["request"]["options"]))[1]

    def shown(self, model: dict, size=(1136, 772)) -> None:
        """The page at ``size`` with ``model`` on it."""
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        settle()

    def hand(self) -> list[tuple]:
        """The cards of the row of the hand: each one's name, where it lies (None in the hand), and whether it can be clicked,
        is dimmed, is offered and is chosen."""
        page = self.page
        return [(card["name"], card.get("from"), page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._dim,
                 page.hand.face(card["id"])._offered, page.hand.face(card["id"])._chosen) for card in page.hand.cards()]

    def with_loans(self, count: int, hand: int = 0) -> dict:
        """A copy of the stop of 花舞 in which my pile holds ``count`` cards, each of them offered, and my hand the ``hand`` cards
        offered after them (a request made up to have more on loan than the games at hand come to)."""
        model = json.loads(json.dumps(self.flower))
        mine = next(seat for seat in model["seats"] if seat["me"])
        cards = [presenter.card_view(card_id, self.theme) for card_id in self.LOANED]
        mine["piles"] = [{"id": "flower", "name": "花", "hidden": 0, "cards": cards[:count]}]
        options = [{"id": "discard:" + card_id, "label": "弃置", "words": "弃置", "category": "discard", "card": card, "seat": None}
                   for card_id, card in zip(self.LOANED, cards)]
        model["request"] = dict(model["request"], min=1, max=20, options=options[:count + hand],
                                context=dict(model["request"]["context"],
                                             segment=[dict(place, most=20, after={"*": [o["id"] for o in options[:count + hand]]},
                                                           says={})
                                                      for place in model["request"]["context"]["segment"]]))
        model["hand"] = [dict(cards[index], option=options[index]["id"], usable=False) for index in range(count, count + hand)]
        return model

    def test_a_prompt_whose_cards_are_all_my_own_is_answered_in_the_hand_and_no_tray_opens(self):
        """闪响应 and 弃牌: no tray, no button on the line; the cards that answer can be clicked and are lit as offered, and
        the key that confirms sends the one down -- by the page's own click on the card as by a click of the mouse on it.
        A prompt of one answer: the next card clicked takes the first one's place; 取消 cannot decline 弃牌, it only puts
        the card back."""
        page, bar, made = self.page, self.page.action_bar, self.made
        # the key that confirms stands where it answers (2026-12-31, the user's word): off with nothing chosen
        for name, keys in (("prompt", ["取消"]), ("discard", ["取消"])):
            self.shown(made[name])
            self.assertEqual((page.tray.isVisible(), bar.options(), [button.text() for button in page.keys.shown()]), (False, [], keys), name)
        self.shown(made["prompt"])
        self.assertEqual(self.hand(), [("火攻", None, False, True, False, False), ("闪", None, True, False, True, False),
                                       ("闪", None, True, False, True, False)])   # the 军争 deck: the 火攻 cannot answer
        first, second = [card["id"] for card in made["prompt"]["hand"] if card.get("option")]
        self.assertIsNone(page._card_clicked(first))
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), page.keys.btn_use.toolTip(), page.hand.chosen()),
                         (["flash:card:diamonds_4_standard_1"], True, "打出【闪】（♦4）", ["card:diamonds_4_standard_1"]))
        page._card_clicked(second)
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.toolTip(), page.hand.chosen()),
                         (["flash:card:diamonds_8_contention_1"], "打出【闪】（♦8）", ["card:diamonds_8_contention_1"]))
        page._card_clicked(second)                         # clicked again: it comes up
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), page.hand.chosen()), ([], False, []))
        face = page.hand.face(first)
        QTest.mouseClick(face, Qt.LeftButton, pos=QPoint(face.width() // 2, face.height() // 2))
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), (["flash:card:diamonds_4_standard_1"], True))
        with mock.patch.object(page, "_answer") as answer:
            page.keys.btn_use.click()
        answer.assert_called_once_with({"type": "choice", "ids": ["flash:card:diamonds_4_standard_1"]}, queued=True)
        self.shown(made["discard"])
        cards = [card["id"] for card in made["discard"]["hand"]]
        page._card_clicked(cards[3])
        page._card_clicked(cards[4])
        settle()
        self.assertEqual(([page.hand.face(card_id)._chosen for card_id in cards], page.choice.chosen, page.keys.btn_use.toolTip()),
                         ([False, False, False, False, True, False], ["discard:card:clubs_K_standard_1"], "借刀杀人 ♣K"))   # six cards in the hand (the 军争 deck)
        page.keys.btn_cancel.click()
        settle()
        self.assertEqual((page.choice.chosen, [page.hand.face(card_id)._chosen for card_id in cards], page.keys.btn_use.isEnabled()),
                         ([], [False] * 6, False))

    def test_a_card_of_the_hand_that_cannot_answer_is_dimmed_and_a_click_on_it_comes_to_nothing(self):
        """Asked for 闪 with two 桃 in the hand (the 军争 deck): those cards are dimmed -- washed grey all over, as a card nothing can be done
        with in the play phase is -- and cannot be clicked, the 闪 beside it is lit; a click on the one, or on a card that is
        nowhere, comes to nothing.  (Until 2026-12-12 the tray showed the hand with its dim card; the hand itself was not
        dimmed.)"""
        page = self.page
        self.shown(self.off)
        lit = next(card["id"] for card in self.off["hand"] if card.get("option"))
        dim = next(card["id"] for card in self.off["hand"] if not card.get("option"))   # the 军争 deck: two 桃 cannot answer
        self.assertEqual(self.hand(), [("闪", None, True, False, True, False), ("桃", None, False, True, False, False),
                                       ("桃", None, False, True, False, False)])
        self.assertIsNone(page._card_clicked(dim))
        self.assertIsNone(page._card_clicked("card:nowhere"))
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False))

        # both are faces (their picture is the whole front of them): the 闪 that can answer is its picture as it is, the 桃园结义
        # that cannot is the same under the wash.  (Until 2026-12-20 both were paper, and it was read off the brightness of a patch
        # between the first line and the picture.)
        lit_face, dim_face = page.hand.face(lit), page.hand.face(dim)
        # the 闪 is one of the answers the prompt waits for: the outline of what can be chosen runs inside the frame of its picture
        self.assertTrue(face_shows_picture(lit_face, edge=5)[0], face_shows_picture(lit_face, edge=5)[1])
        self.assertTrue(has_colour(lit_face.grab().toImage(), QRectF(0, 0, 4, lit_face.height()), QColor(theme_ui.TOKENS["target"]), 3))
        self.assertTrue(face_shows_picture(dim_face, dim=True)[0], face_shows_picture(dim_face, dim=True)[1])
        self.assertFalse(face_shows_picture(dim_face)[0] or face_shows_picture(lit_face, dim=True, edge=5)[0])
        self.assertEqual((dim_face._dim, lit_face._dim, lit_face._offered, dim_face._offered), (True, False, True, False))

    def test_the_cards_of_mine_a_prompt_offers_that_are_not_in_the_hand_stand_in_the_row_of_the_hand_on_loan(self):
        """The cards of mine the prompt offers that are not in the hand -- equipped, in a pile -- are the last cards of the row:
        whole, at the size the hand goes down to where they leave it no room, after a wider gap, each marked with where it lies
        (a chip at its top right corner, inside the card) and clicked like a card of the hand; the answer goes down and the key
        that confirms sends it.  At real stops: 妖吻 asks for a card to give, 花舞 for a 花 to discard."""
        page, bar = self.page, self.page.action_bar
        # the hand cards keep whole while they fit, the loans whole after them (a wider gap first): 妖吻's game (the pool
        # of 110, 2026-12-24) deals three in the hand beside the three on loan -- they step down a size a room and overlap
        # past the hand card --, and 花舞's keeps the one card of the pile whole at the wide card where the room is there
        for model, whole, held, word, size_name in ((self.give, False,
                                                     [("火攻", None), ("桃", None), ("闪", None)], "装备",
                                                     ("small", "hand", "mid")),
                                                    (self.flower, True, [], "花", ("wide", "hand", "hand"))):

            for index, size in enumerate(self.ROOMS):
                self.shown(model, size)
                cards, where = page.hand.cards(), (model["request"]["prompt"], size)
                loans = [card for card in cards if card.get("from")]
                self.assertEqual((page.tray.isVisible(), bar.options(), page.hand.whole(), [(card["name"], card.get("from")) for card in cards]),
                                 (False, [], whole, held + [(card["name"], word) for card in loans]), where)
                faces = [page.hand.face(card["id"]) for card in cards]
                self.assertEqual((page.hand.size_name(), {face.size_name() for face in faces}, {face.geometry().bottom() for face in faces}),
                                 (size_name[index], {size_name[index]}, {hand_ui.row_height(size_name[index]) - hand_ui.BOTTOM - 1}), where)
                # a wider gap after the cards of the hand, a card's own gap between two on loan; all inside the hand
                plain = [face for face, card in zip(faces, cards) if not card.get("from")]
                borrowed = [face for face, card in zip(faces, cards) if card.get("from")]
                if plain:
                    self.assertEqual(borrowed[0].x() - plain[-1].geometry().right() - 1, hand_ui.LOAN_GAP, where)
                self.assertEqual([borrowed[n + 1].x() - borrowed[n].geometry().right() - 1 for n in range(len(borrowed) - 1)],
                                 [hand_ui.GAP] * (len(borrowed) - 1), where)
                room = QRect(page.hand.mapTo(page, QPoint(0, 0)), page.hand.size())
                self.assertTrue(all(room.contains(QRect(face.mapTo(page, QPoint(0, 0)), face.size())) for face in faces), where)
                # each says where it lies: the chip at its top right corner is inside the card, and the word of it is the last
                # the card paints
                for face in borrowed:
                    self.assertEqual((face.from_(), face.from_box() is not None and QRectF(face.rect()).contains(face.from_box()),
                                      painted(face, card_ui)[-1]), (word, True, word), where)
                # a click on one puts its answer down -- the card lit, the key that confirms on --, and a click again takes it up
                loan = loans[0]
                self.assertIsNone(page._card_clicked(loan["id"]))
                settle()
                self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), [face._chosen for face in faces], page.keys.btn_use.toolTip()),
                                 ([loan["option"]], True, [card is loan for card in cards], "诸葛连弩 ♦A" if model is self.give else "丈八蛇矛 ♠Q"), where)   # the pool of 110 (2026-12-24)

                page._card_clicked(loan["id"])
                settle()
                self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled()), ([], False), where)
        # the face itself answers a click of the mouse; the prompt asks for ONE card (2026-12-20: until then every card offered
        # could be put down for 交给…一张牌), so a card of the hand takes the loan's place; where a prompt takes several -- the
        # same request made up to take three -- a card of the hand goes down with one on loan, and the key that confirms sends both
        self.shown(self.give)
        loan = next(card for card in page.hand.cards() if card.get("from"))
        face = page.hand.face(loan["id"])
        QTest.mouseClick(face, Qt.LeftButton, pos=QPoint(face.width() // 2, face.height() // 2))
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), face._chosen), (["give:card:diamonds_A_standard_1"], True, True))   # the pool of 110 (2026-12-24)

        self.shown(self.give)
        page._card_clicked(loan["id"])
        page._card_clicked("card:hearts_6_standard_1")
        settle()
        self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), page.keys.btn_use.toolTip()), (["give:card:hearts_6_standard_1"], True, "桃 ♥6"))
        self.shown(dict(self.give, request=dict(self.give["request"], max=3)))
        page._card_clicked("card:hearts_6_standard_1")
        page._card_clicked(loan["id"])
        settle()
        self.assertEqual((page.choice.chosen, [button.text() for button in page.keys.shown()], page.keys.btn_use.toolTip()),
                         (["give:card:hearts_6_standard_1", "give:card:diamonds_A_standard_1"], ["确定", "取消"], "桃 ♥6；诸葛连弩 ♦A"))
        with mock.patch.object(page, "_answer") as answer:
            page.keys.btn_use.click()
        answer.assert_called_once_with({"type": "choice", "ids": ["give:card:hearts_6_standard_1", "give:card:diamonds_A_standard_1"]}, queued=True)

        # nothing is on loan where nothing is asked: the play phase shows the hand of the model
        self.shown(self.made["play"])
        self.assertEqual([card["id"] for card in page.hand.cards()], [card["id"] for card in self.made["play"]["hand"]])

    def test_where_more_cards_are_on_loan_than_the_row_holds_they_stand_closer_together_and_none_is_lost(self):
        """Many cards of mine on loan (a pile the size of a hand: 雪隐 lays the whole hand of 雪妖女 over its card and each of them
        answers as a 闪): with the hand at the mini card eight fill the row of the least size of the page, whole; more stand as
        close together as a long hand does, each telling how much of it the next leaves seen, and the hand's own cards before
        them as strips: every one of them inside the hand, the last one whole and clicked like any other."""
        page = self.page
        for count, held, size, lefts, seen in ((8, 0, (1136, 772), [33, 85, 137, 189, 241, 293, 345, 397], [0.0] * 8),         # they fill the row, whole (2026-12-19: no gap between whole cards)
                                               (8, 0, (900, 560), [10, 62, 114, 166, 218, 270, 322, 374], [0.0] * 8),
                                               (10, 0, (900, 560), [6, 47, 89, 130, 171, 213, 254, 295, 337, 378], [41, 42, 41, 41, 42, 41, 41, 42, 41, 0.0]),
                                               (9, 1, (1136, 772), [6, 74, 118, 162, 205, 249, 293, 336, 380, 424], [0.0, 44, 44, 43, 44, 44, 43, 44, 44, 0.0]),
                                               (7, 3, (1136, 772), [6, 25, 44, 112, 164, 216, 268, 320, 372, 424], [19, 19, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])):
            self.shown(self.with_loans(count, held), size)
            faces, where = [page.hand.face(card["id"]) for card in page.hand.cards()], (count, held, size)
            self.assertEqual((page.hand.size_name(), [face.mapTo(page.hand, QPoint(0, 0)).x() for face in faces], [face._reveal for face in faces]),
                             ("mini", lefts, seen), where)
            self.assertTrue(all(face.mapTo(page.hand, QPoint(0, 0)).x() >= hand_ui.SIDE
                                and face.mapTo(page.hand, QPoint(0, 0)).x() + face.width() <= page.hand.width() - hand_ui.SIDE for face in faces), where)
            page._card_clicked(page.hand.cards()[-1]["id"])
            settle()
            self.assertEqual((page.choice.chosen, page.keys.btn_use.isEnabled(), faces[-1]._chosen), (["discard:" + self.LOANED[count - 1]], True, True), where)

    def test_in_a_prompt_whose_answers_are_seats_the_person_s_own_plate_is_clicked_like_any_other(self):
        """The user's sixth list (2026-12-12), item 5: “选择角色统一用角色卡选，不需要出现按钮”.  In a prompt whose answers are seats
        every plate can be clicked, the person's own included, and none of them is a button on the line.  2026-12-22 the 祈愿 whose
        seat it asks is one 段 with the card that pays: the card is clicked first and the plates open with it -- the click puts
        the answer down, and 确定 sends the two (nothing answers at once in a 段).  (Until 2026-12-12 the person's own seat alone
        was a button on the line.)"""
        page = self.page
        for size in self.ROOMS:
            self.shown(self.wish, size)
            mine, other = page.my_plate, page.table_view.plate("AI1")
            self.assertEqual((page.tray.isVisible(), page.action_bar.options(), [button.text() for button in page.keys.shown()]), (False, [], ["取消"]), size)
            self.assertEqual((mine.targetable(), mine.targeted(), other.targetable(), page.keys.btn_use.isEnabled()), (False, False, False, False), size)
            page._card_clicked("card:diamonds_2_standard_1")   # the cost is the first place: the plates open after it (the pool of 110, 2026-12-24)

            settle()
            self.assertEqual((mine.targetable(), other.targetable(), page.keys.btn_use.isEnabled()), (True, True, False), size)
            # the click puts the answer down -- there is no game behind the model, so it goes nowhere and what is chosen
            # shows all the same
            page._seat_clicked("P1")
            settle()
            self.assertEqual((page.choice.chosen, mine.targetable(), mine.targeted(), page.keys.btn_use.isEnabled(), page.keys.btn_use.toolTip()),
                             (["discard:card:diamonds_2_standard_1", "target:P1"], True, True, True, "闪 ♦2；百变怪"), size)
            page._seat_clicked("AI1")
            settle()
            self.assertEqual((page.choice.chosen, mine.targeted(), other.targeted()),
                             (["discard:card:diamonds_2_standard_1", "target:AI1"], False, True), size)
            with mock.patch.object(page, "_answer", return_value=False) as answer:
                page.keys.btn_use.click()
            settle()
            answer.assert_called_once_with({"type": "choice", "ids": ["discard:card:diamonds_2_standard_1", "target:AI1"]}, queued=True)
        # the plate itself takes the click of the mouse -- nothing is sent before the key that confirms
        self.shown(self.wish)
        mine = page.my_plate
        page._card_clicked("card:diamonds_2_standard_1")

        settle()
        with mock.patch.object(page, "_answer", return_value=False) as answer:
            QTest.mouseClick(mine, Qt.LeftButton, pos=QPoint(mine.width() // 2, mine.height() // 2))
        settle()
        answer.assert_not_called()
        self.assertEqual(page.choice.chosen, ["discard:card:diamonds_2_standard_1", "target:P1"])



# ---- the art of the theme ----------------------------------------------------------------------------------------


def pixel(widget, x: float, y: float) -> QColor:
    """The colour of the pixel at ``(x, y)`` of ``widget``, on a picture taken of it offscreen."""
    return widget.grab().toImage().pixelColor(round(x * widget.devicePixelRatioF()), round(y * widget.devicePixelRatioF()))


def within(one: QColor, other: QColor, far: int = 3) -> bool:
    """Whether two colours are within ``far`` of each other in every channel."""
    return all(abs(getattr(one, part)() - getattr(other, part)()) <= far for part in ("red", "green", "blue"))


class ArtTests(PageCase):
    """The art of the theme on the desktop page (stage L1): the pictures the theme has are on it; a theme of words alone
    is drawn without, as before there was art; the font of the theme has every letter the page writes in it.  Whether a
    picture is on the page is read off pictures taken offscreen, at points where nothing else is painted."""

    def pages(self) -> list[SharkPage]:
        return [self.page, *getattr(self, "more", ())]

    def bare_page(self) -> SharkPage:
        """A page of the words of the default theme with no art directory: a theme of words alone."""
        bare = presenter.Theme(json.loads(json.dumps(self.page._theme.data)))
        page = self.new_page(words=bare)
        self.show(page)
        self.more = [page]
        return page

    @staticmethod
    def card_of(kind_id: str) -> str:
        return next(card_id for card_id, definition in card_data.CARD_BY_ID.items() if definition.kind_id == kind_id)

    def test_the_page_has_the_pictures_of_its_theme_on_it(self):
        page = self.page
        self.start()
        theme = page._theme
        for kind in ("table", "card_back"):
            self.assertTrue(page.art.has(theme.art[kind]), kind)
        # the frames of the keys are gone with the UI kit (2026-12-20): its keys are the stylesheet's; a theme that has frames
        # still has them painted (``test_a_theme_that_has_frames_for_its_keys_has_them_painted``)
        self.assertEqual((theme.art["key"], theme.art["key_gold"]), (None, None))
        for address in theme.addresses():
            # the sounds of the kit of the battle's show (2026-12-29) are addresses too, and no picture
            if address != theme.art["font"] and not address.endswith(".wav"):
                self.assertFalse(page.art.picture(address).isNull(), address)
        self.assertEqual(page.art.family(), "PokeShark Display")
        # the table lies under everything: the margin at the left of the page is no longer the flat colour of the page
        self.assertNotEqual(pixel(page, 4, 300).name(), theme_ui.TOKENS["background"])
        # the pile is the back of the theme's cards: the pixel is the one of that picture, scaled as the page scales it
        piles = page.table_view._piles
        back = page.art.scaled(theme.art["card_back"], QSize(52, 74), piles.devicePixelRatioF())
        self.assertTrue(within(pixel(piles, 10, 60), back.toImage().pixelColor(round(10 * piles.devicePixelRatioF()),
                                                                           round((60 - 4) * piles.devicePixelRatioF()))))
        # my card has the portrait of my hero over the window of its card, from its top, under a veil that covers nothing
        # at the top of the window and nearly everything at its foot: where the picture is whole (it is a cut-out) the
        # pixel is its own under the veil -- looked at in the upper band, where the veil is light -- and not the surface
        plate = page.my_plate
        ratio = plate.devicePixelRatioF()
        window = plate.rows()["portrait"]
        mine = next(seat for seat in page.model()["seats"] if seat["me"])
        portrait, covers = plate._portrait(mine, page.art, window)
        self.assertTrue(covers)
        under = portrait.toImage()
        corner = QPointF(round(window.center().x() - portrait.width() / (2 * portrait.devicePixelRatio())), round(window.top()))
        stops = ((0.0, 0), (0.55, 40), (1.0, 235))                     # the veil: how solid, from the top of the window to its foot
        shown, whole = plate.grab().toImage(), 0

        def picture_pixel(x: int, y: int, dx: int = 0, dy: int = 0) -> QColor:
            return under.pixelColor(round((x - corner.x() + dx) * ratio), round((y - corner.y() + dy) * ratio))

        for y in range(int(window.top()) + 22, int(window.top()) + 46, 4):
            for x in range(int(window.left()) + 40, int(window.right()) - 30, 6):
                if not all(picture_pixel(x, y, dx, dy).alpha() >= 250 for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                    continue                                   # where the picture is see-through the ground of the kingdom shows
                whole += 1
                base = picture_pixel(x, y)
                t = (y - window.top()) / window.height()
                alpha = next(a0 + (a1 - a0) * (t - t0) / (t1 - t0) for (t0, a0), (t1, a1) in zip(stops, stops[1:]) if t <= t1)
                veiled = QColor(*[round(part * alpha / 255 + value * (255 - alpha) / 255)
                                  for part, value in zip((17, 44, 38), (base.red(), base.green(), base.blue()))])
                have = shown.pixelColor(round(x * ratio), round(y * ratio))
                self.assertTrue(within(have, veiled, 4), ((x, y), have.name(), veiled.name()))
                self.assertFalse(within(have, QColor(theme_ui.TOKENS["surface"]), 6), (x, y))
        self.assertGreaterEqual(whole, 20)
        # each key that answers is one of the page's keys (``Key``, which paints a frame where the theme has one): this theme
        # has none, so the stylesheet draws the keys as it draws every key -- the one that confirms as the primary button
        self.assertEqual([button.property("key") for button in (page.keys.btn_end, page.keys.btn_cancel, page.keys.btn_use, page.keys.btn_skip)],
                         ["key", "key", "key_gold", "key"])
        self.assertTrue(all(isinstance(button, bar_ui.Key) for button in (page.keys.btn_end, page.keys.btn_cancel, page.keys.btn_use, page.keys.btn_skip)))
        self.assertFalse(page._framed())
        self.assertNotIn("QPushButton[key] { background: transparent;", page.styleSheet())     # the words of the keys still go in the font of the theme
        self.assertIn("QPushButton#Primary { background: qlineargradient(", page.styleSheet())
        self.assertIn('"PokeShark Display"', page.styleSheet())

    def test_a_theme_that_has_frames_for_its_keys_has_them_painted(self):
        """A theme with ``art/key.png`` and ``art/key_gold.png`` (as this one had until 2026-12-20): each key that answers is
        painted with its frame first, the stylesheet writes the words over it and no background of the key's own
        (``theme.FRAMED``).  One frame without the other leaves the keys to the stylesheet alone: the key that confirms
        would have no frame and no background."""
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        made = []
        for names in (("key", "key_gold"), ("key",)):
            where = Path(room.name) / "-".join(names)
            (where / "art").mkdir(parents=True)
            for name in names:
                picture = QImage(60, 30, QImage.Format_ARGB32)
                picture.fill(QColor("#204060" if name == "key" else "#c0a040"))
                self.assertTrue(picture.save(str(where / "art" / f"{name}.png")))
            theme = presenter.Theme(json.loads(json.dumps(self.page._theme.data)), directory=where)
            self.assertEqual((theme.art["key"], theme.art["key_gold"]),
                             ("art/key.png", "art/key_gold.png") if len(names) == 2 else ("art/key.png", None))
            page = self.new_page(words=theme)
            self.show(page)
            made.append(page)
        self.more = made
        # both frames: every key that answers is painted with its own, a pixel of its corner says so
        page = made[0]
        self.assertTrue(page._framed())
        self.assertIn("QPushButton[key] { background: transparent;", page.styleSheet())
        # (no game is on the page: the keys that answer a play are disabled, and a disabled key wears the wash of one over its frame)
        self.assertEqual((pixel(page.keys.btn_end, 3, 2).name(), pixel(page.keys.btn_cancel, 3, 2).name(), pixel(page.keys.btn_use, 3, 2).name()),
                         ("#204060", "#122935", "#545127"))
        # one frame alone: no frame is painted and the stylesheet draws the keys, as on a theme with none
        page = made[1]
        self.assertFalse(page._framed())
        self.assertNotIn("QPushButton[key] { background: transparent;", page.styleSheet())

    def test_a_card_the_theme_has_a_picture_for_has_it_on_its_whole_face_and_not_on_a_strip_seen_too_little(self):
        """A picture the theme does not describe as a face (a theme without a ``faces.json``, a model written before 2026-12-20: here
        cards as ``before_faces`` carries them): on a whole face it lies in its window under the name; a card of the hand seen 28
        pixels, too little for its name to be read on one line, is paper with its words only; a card the theme has no picture for
        is paper on its whole face.  (Until 2026-12-19 the theme had pictures for fourteen kinds and none for 杀 and the
        equipment; since 2026-12-20 every picture is a whole face: ``FacePictureTests``.)"""
        theme = self.page._theme
        with_art = "tao"
        holder = QWidget()
        holder.art = self.page.art                    # what ``art.of`` looks for: the holder stands for a page
        whole, strip, plain = (card_ui.CardFace("hand", holder), card_ui.CardFace("hand", holder, strip=True),
                               card_ui.CardFace("hand", holder))
        for face, kind_id, reveal, at in ((whole, "tao", 0.0, (10, 8)), (strip, "tao", 28, (130, 8)), (plain, "sha", 0.0, (250, 8))):
            face.set_card(before_faces(presenter.card_view(self.card_of(kind_id), theme)))
            face.set_reveal(reveal)
            face.move(*at)
            face.show()
        holder.resize(340, 170)
        holder.show()
        settle()
        ratio = whole.devicePixelRatioF()
        window = whole.placed()["window"]
        self.assertIsNotNone(window)
        picture = self.page.art.scaled(theme.art["card"][with_art], window.size().toSize(), ratio).toImage()
        self.assertTrue(within(pixel(whole, 80, 70), picture.pixelColor(round((80 - window.left()) * ratio), round((70 - window.top()) * ratio))))   # the window: under the name
        paper = QColor(theme_ui.TOKENS["paper"])
        self.assertIsNone(strip.placed()["window"])
        for x, y in ((30, 110), (60, 120), (90, 110)):                       # the strip shows its words only
            self.assertTrue(within(pixel(strip, x, y), paper, 0), (x, y))
        self.assertTrue(within(pixel(plain, 24, 98), paper, 0))                        # no picture for it: paper
        self.assertIsNone(plain.placed()["window"])
        self.assertIsNone(plain.placed()["face"])
        self.assertFalse(plain.has_face())
        self.assertIs(art_ui.of(whole), self.page.art)
        self.assertIsNone(art_ui.of(card_ui.CardFace("hand")))                       # a piece of the page on its own draws without
        picture = card_ui.card_pixmap(presenter.card_view(self.card_of(with_art), theme))
        self.assertEqual((picture.width(), picture.height(), picture.devicePixelRatio()), (78, 110, 2.0))   # 39 x 55 on the screen
        holder.close()
        holder.deleteLater()

    def test_a_theme_of_words_alone_is_drawn_as_it_was_before_there_was_art(self):
        bare = self.bare_page()
        self.assertEqual(presenter.art_view(bare._theme), {kind: None for kind in (*presenter.ART_KINDS, "font")})
        self.assertIsNone(bare.art.family())
        self.assertFalse(bare._framed())
        self.assertNotIn("QPushButton[key]", bare.styleSheet())
        self.assertNotIn("PokeShark Display", bare.styleSheet())
        self.assertIsNone(bare.art.picture("art/table.png"))
        bare.setup_panel.select(FIVE)
        bare.setup_panel.seed.setText(str(FIVE["seed"]))
        bare.setup_panel.btn_start.click()
        self.assertEqual(bare.model()["art"], {kind: None for kind in (*presenter.ART_KINDS, "font")})
        self.assertTrue(all(card["art"] is None for card in bare.model()["hand"]))
        self.assertEqual(pixel(bare, 4, 300).name(), theme_ui.TOKENS["background"])        # the flat colour again
        # the pile as it was drawn without a picture of the back: the colour of a key and its edge (the navy they were until the UI kit)
        self.assertTrue(within(pixel(bare.table_view._piles, 10, 60), QColor(theme_ui.TOKENS["card"]), 0))
        self.assertTrue(within(pixel(bare.my_plate, 23, 150), QColor(theme_ui.TOKENS["surface"]), 0))   # a plate as it was: its surface where nothing is written
        self.assertEqual(bare.keys.btn_use.property("key"), "key_gold")              # still one of the page's keys

    def test_the_font_of_the_theme_has_every_letter_the_page_writes_in_it(self):
        page = self.page
        family = page.art.family()
        self.assertIsNotNone(family)
        font = QFont()
        font.setFamily(family)
        font.setPixelSize(16)
        font.setBold(True)
        self.assertEqual(QFontInfo(font).family(), family)             # Qt gives the family that was asked for
        raw = QRawFont.fromFont(font)                               # the one font that was asked for, not what Qt falls back to
        self.assertEqual((raw.isValid(), raw.familyName(), raw.styleName()), (True, family, "Bold"))
        self.assertEqual({letter for word in presenter.display_words(page._theme) for letter in word
                          if not raw.supportsCharacter(ord(letter))}, set())
        self.assertTrue(all(raw.supportsCharacter(code) for code in range(0x20, 0x7F)))       # and the letters and figures of ASCII
        self.assertFalse(raw.supportsCharacter(ord("魏")))           # ... and no more: a kingdom's name falls back to the page's font


WILD_GAME = dict(mode="five_player_identity", difficulty="medium", hero="mudsdale", identity="rebel", seed=BASE_SEED)


class WildKingdomSetUpTests(PageCase):
    """Which heroes a game is drawn from (2026-12-11): the set-up offers two pools, 宝可梦 (the fifty heroes named after
    Pokémon, the wild kingdom) and 三国 (the twenty-five the rules were taken with), and chooses 宝可梦 where nothing was
    kept -- the user asked for the two by these names, having seen neither the heroes nor the keys that chose them.  The
    heroes offered and the game laid out follow the pool.  (Stage S had three pools, 标准 / 野 / 全部, on the row of the
    difficulties, 标准 the one chosen where nothing was kept; ``all`` is the corpus's and the tests' alone now.)"""

    def pool_button(self, pool: str) -> QPushButton:
        """The key of a pool of heroes on the row of the heroes -- the set-up panel's own (the codex has keys of its own
        for the groups of the heroes, and one of them carries the same id)."""
        return next((button for button in self.page.setup_panel._pool_buttons.buttons() if button.property("id") == pool), None)

    def pack_button(self, pack: str) -> QPushButton:
        """The key of a pack of the wild kingdom, on the line under the row of the heroes -- the set-up panel's own: the
        codex (ui/codex.py) has keys of its own for the groups of the heroes, and they carry the same ids."""
        return next(button for button in self.page.setup_panel._pack_buttons.buttons() if button.property("id") == pack)

    def anew(self, kept: dict) -> None:
        """The page gives way to one made with ``kept`` as what it kept -- a dictionary of its own, so that what it keeps
        from then on is seen there."""
        self.page.shutdown()
        self.page.close()
        self.page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.page = self.new_page(settings=kept)
        self.show(self.page)

    def test_the_set_up_names_the_two_pools_and_chooses_the_pokemon_one_where_nothing_was_kept(self):
        self.anew({})
        panel = self.page.setup_panel
        self.assertEqual((panel.pool(), panel.heroes.count(), panel.lbl_hero.text()),
                         ("wild", 28, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))            # the base pack alone (PackSetUpTests)
        self.assertEqual([(button.text(), button.property("id"), button.isChecked(), button.toolTip())
                          for button in (self.pool_button("wild"), self.pool_button("standard"))],
                         [("宝可梦", "wild", True, "以宝可梦命名的八十五个武将"), ("三国", "standard", False, "三国杀的二十五个武将")])
        self.assertEqual(panel.setup(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "",
                                         "pool": "wild+B00", "seed": None, "pick": True})   # the drawn hero asks the pick
        self.assertIsNone(self.pool_button("all"))                      # both pools at once is not offered
        # what the old page could keep, both pools at once, is not offered any more: the first pool is chosen, and a hero of
        # the Three Kingdoms kept with it gives way
        self.anew({"pool": "all", "hero": "caocao"})
        self.assertEqual((self.page.setup_panel.pool(), self.page.setup_panel.chosen()["hero"],
                          self.page.setup_panel.heroes.count(), self.page.setup_panel.lbl_hero.text()),
                         ("wild", "", 28, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))

    def test_the_heroes_offered_are_those_of_the_pool_and_one_outside_it_gives_way(self):
        panel = self.page.setup_panel                        # the tests keep the standard pool: it is on
        self.assertEqual((panel.pool(), panel.heroes.count(), panel.lbl_hero.text()),
                         ("standard", 26, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        self.pool_button("wild").click()
        self.assertEqual((panel.pool(), panel.heroes.count(), panel.lbl_hero.text()), ("wild", 28, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        self.pack_button("E03").click()               # the pack of 重泥挽马: the list grows by its nine
        self.assertEqual((panel.packs(), panel.heroes.count(), panel.lbl_hero.text()), (("B00", "E03"), 37, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        panel.heroes.setCurrentIndex(panel.heroes.findData("mudsdale"))
        self.assertTrue(panel.lbl_hero.text().startswith("<div>野　阿罗拉　重泥挽马　4 点体力<br/><b>【耐力】</b>"))   # its region since the pack L00
        self.pool_button("standard").click()          # not in this one: one is drawn again
        self.assertEqual((panel.heroes.currentData(), panel.heroes.count(), panel.heroes.findData("mudsdale"),
                          panel.chosen()["pool"], panel.lbl_hero.text()), ("", 26, -1, "standard", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        self.pool_button("wild").click()              # back: nothing is remembered of the hero that gave way, the packs are
        self.assertEqual((panel.heroes.currentData(), panel.packs(), panel.heroes.count(), panel.lbl_hero.text()),
                         ("", ("B00", "E03"), 37, "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))

    def test_a_game_is_laid_out_from_the_pool_chosen_and_the_choice_is_kept(self):
        self.start(pool="wild", **WILD_GAME)
        turn(lambda: self.kind() in (PLAY, PROMPT))
        self.assertEqual((self.page.table().setup.hero_pool, self.page.table().setup.hero, self.settings["pool"]),
                         ("wild+B00+E01+E02+E03+E04+E05+L00", "mudsdale", "wild+B00+E01+E02+E03+E04+E05+L00"))   # kept from before there were packs: every pack
        heroes = [seat["hero"]["id"] for seat in self.page.model()["seats"]]
        self.assertEqual(len(heroes), 5)
        self.assertLessEqual(set(heroes), set(presenter.setup_form(presenter.Theme.load())["pools"][0]["heroes"]))
        self.assertEqual([entry[:2] for entry in self.page.skills.entries()], [("naili", "button"), ("mali", "button")])
        self.assertEqual([widget.text() for widget, *_ in self.page.skills._shown], ["耐力", "马力 限定技"])
        self.page.shutdown()
        self.page.close()
        self.page = self.new_page()                   # a page made again with what was kept chooses the pool again
        self.show(self.page)
        self.assertEqual((self.page.setup_panel.pool(), self.page.setup_panel.chosen()["hero"], self.page.setup_panel.heroes.count()),
                         ("wild", "mudsdale", 86))

    def test_a_game_started_with_the_standard_pool_kept_is_of_the_standard_heroes(self):
        self.start()
        turn(lambda: self.kind() in (PLAY, PROMPT))
        self.assertEqual((self.page.table().setup.hero_pool, self.settings["pool"]), ("standard", "standard"))

    def test_a_game_started_where_nothing_was_kept_is_of_the_pokemon_heroes(self):
        kept = {}
        self.anew(kept)
        self.page.setup_panel.heroes.setCurrentIndex(1)   # a hero named: the drawn one would ask the pick (2026-12-29)
        self.page.setup_panel.btn_start.click()       # nothing else is chosen: what the set-up shows as it stands is sent
        turn(lambda: self.kind() in (PLAY, PROMPT))
        pokemon = presenter.setup_form(presenter.Theme.load())["pools"][0]["heroes"]
        setup = self.page.table().setup
        base = set(presenter.setup_form(presenter.Theme.load())["packs"][0]["heroes"])
        self.assertEqual((setup.mode, setup.hero_pool, setup.hero in base, self.page.setup_panel.pool()), ("duel", "wild+B00", True, "wild"))
        self.assertLessEqual({seat["hero"]["id"] for seat in self.page.model()["seats"]}, base)      # the base pack alone
        self.assertEqual(kept, {"mode": "duel", "difficulty": "simple", "hero": "xatu", "pool": "wild+B00"})   # kept with the rest (the hero named for the start)


class PackSetUpTests(PageCase):
    """The packs of the wild kingdom on the set-up (2026-12-15, the draft's section 6): the Pokémon heroes are dealt in a
    base pack and five expansions of nine, and a line of keys under the row of the heroes switches them -- a game is laid
    out from the heroes of the packs that are on.  The base pack is on where nothing was kept; a page that kept the pool
    from before there were packs has every pack on, as that player had them; one pack at least stays on; the packs are
    remembered while 三国 is drawn from; and a hero kept whose pack is off gives way, as one of another pool does."""

    pool_button = WildKingdomSetUpTests.pool_button
    pack_button = WildKingdomSetUpTests.pack_button
    anew = WildKingdomSetUpTests.anew

    def standing(self):
        panel = self.page.setup_panel
        return (panel.pool(), panel.packs(), panel.pool_written(), panel.heroes.count(), panel.heroes.currentData(), panel.lbl_hero.text())

    def test_the_base_pack_alone_is_on_where_nothing_was_kept_and_the_set_up_still_fits_the_least_size(self):
        self.anew({})
        panel = self.page.setup_panel
        form = presenter.setup_form(presenter.Theme.load())
        # the pack of cards 万象天境 (2026-12-23) stands after the seven of heroes (七域传说 since 2026-12-24): on where
        # nothing is kept, as a pack of cards is beside any pool
        self.assertEqual([(button.text(), button.property("id"), button.isChecked()) for button in panel._pack_buttons.buttons()],
                         [("初始伙伴", "B00", True), ("探索之旅", "E01", False), ("崭露锋芒", "E02", False), ("蜕变之路", "E03", False),
                          ("玄机百变", "E04", False), ("奇想无界", "E05", False), ("七域传说", "L00", False), ("万象天境", "C01", False)])
        self.assertEqual([button.toolTip() for button in panel._pack_buttons.buttons()], [pack["note"] for pack in form["packs"]])
        self.assertEqual([pack["name"] for pack in form["packs"]], [pack.name for pack in pack_data.PACKS])   # the theme says what the data does
        self.assertEqual((self.standing(), panel._packs_line.isVisible()),
                         (("wild", ("B00",), "wild+B00", 28, "", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"), True))
        base = set(form["packs"][0]["heroes"])
        self.assertEqual([panel.heroes.itemData(index) for index in range(1, panel.heroes.count())],
                         [hero_id for hero_id in form["pools"][0]["heroes"] if hero_id in base])      # the pool's own order
        # the line takes the room the rows stood to each other: eight pixels between the rows since it came, and the
        # set-up still fits the least size of the page, a hero chosen too
        self.page.resize(900, 560)
        APP.processEvents()
        settle()
        need = self.page.minimumSizeHint()
        self.assertLessEqual((need.width(), need.height()), (900, 560))
        panel.heroes.setCurrentIndex(panel.heroes.findData("scizor"))
        settle()
        need = self.page.minimumSizeHint()
        self.assertLessEqual((need.width(), need.height()), (900, 560))

    def test_a_pack_switched_on_adds_its_heroes_and_one_switched_off_takes_them_away(self):
        self.anew({})
        panel = self.page.setup_panel
        self.pack_button("E03").click()
        self.assertEqual(self.standing(), ("wild", ("B00", "E03"), "wild+B00+E03", 37, "", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        panel.heroes.setCurrentIndex(panel.heroes.findData("mudsdale"))
        self.pack_button("B00").click()                # off: the hero chosen is in the pack left on
        self.assertEqual(self.standing(), ("wild", ("E03",), "wild+E03", 10, "mudsdale", panel.lbl_hero.text()))
        self.assertEqual(panel.lbl_hero.text().startswith("<div>野　阿罗拉　重泥挽马　4 点体力"), True)
        self.pack_button("E03").click()                # the last one on stays on
        self.assertEqual((self.standing(), self.pack_button("E03").isChecked()),
                         (("wild", ("E03",), "wild+E03", 10, "mudsdale", panel.lbl_hero.text()), True))
        self.pack_button("E01").click()
        self.assertEqual(self.standing(), ("wild", ("E01", "E03"), "wild+E01+E03", 19, "mudsdale", panel.lbl_hero.text()))
        self.pack_button("E03").click()                # off: 重泥挽马 is not among the heroes offered any more
        self.assertEqual(self.standing(), ("wild", ("E01",), "wild+E01", 10, "", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))

    def test_the_line_is_on_the_page_while_a_pack_may_be_switched_and_the_packs_are_remembered_beside_the_wild_pool(self):
        panel = self.page.setup_panel                        # the tests keep the standard pool: it is on
        # the keys of the packs of heroes are hidden here; the key of the pack of cards (万象天境) stands beside any pool
        self.assertEqual((panel.pool(), panel.packs(), panel._packs_line.isVisible()), ("standard", (), True))
        self.pack_button("C01").click()               # a pack of cards beside the pool of the standard heroes
        self.assertEqual((panel.packs(), panel.pool_written(), panel.chosen()["pool"], panel.heroes.count(),
                          panel._packs_line.isVisible()), (("C01",), "standard+C01", "standard+C01", 26, True))
        self.pack_button("C01").click()               # off again: the pool as it was
        self.assertEqual((panel.packs(), panel.pool_written(), panel.chosen()["pool"]), ((), "standard", "standard"))
        self.pool_button("wild").click()
        self.assertEqual((panel.packs(), panel.pool_written(), panel._packs_line.isVisible()), (("B00",), "wild+B00", True))
        self.pack_button("E01").click()
        self.pool_button("standard").click()          # the keys keep what was on, hidden; the key of the cards stays shown
        self.assertEqual((panel.pool(), panel.packs(), panel.pool_written(), panel._packs_line.isVisible(),
                          panel.chosen()["pool"]), ("standard", ("B00", "E01"), "standard", True, "standard"))
        self.pool_button("wild").click()
        self.assertEqual((panel.packs(), panel.pool_written(), panel._packs_line.isVisible()), (("B00", "E01"), "wild+B00+E01", True))
        self.pack_button("C01").click()               # beside the wild kingdom too
        self.assertEqual((panel.packs(), panel.pool_written(), panel.heroes.count()), (("B00", "E01", "C01"), "wild+B00+E01+C01", 37))

    def test_what_was_kept_says_the_packs_and_a_hero_whose_pack_is_off_gives_way(self):
        self.anew({"pool": "wild"})                   # kept from before there were packs: every pack, as that player had them
        self.assertEqual(self.standing(), ("wild", ("B00", "E01", "E02", "E03", "E04", "E05", "L00"),
                                           "wild+B00+E01+E02+E03+E04+E05+L00", 86, "", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))
        self.anew({"pool": "wild+E05", "hero": "ditto"})
        self.assertEqual(self.standing(), ("wild", ("E05",), "wild+E05", 10, "ditto", self.page.setup_panel.lbl_hero.text()))
        self.anew({"pool": "wild+B09", "hero": "ditto"})      # a pack the data no longer has: not on; the hero kept with it gives way
        self.assertEqual(self.standing(), ("wild", ("B00",), "wild+B00", 28, "", "随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。"))

    def test_a_game_is_laid_out_from_the_packs_that_are_on(self):
        self.start(pool="wild+B00+E05", **dict(WILD_GAME, hero="zoroark"))
        turn(lambda: self.kind() in (PLAY, PROMPT))
        form = presenter.setup_form(presenter.Theme.load())
        inside = set(form["packs"][0]["heroes"]) | set(form["packs"][5]["heroes"])
        setup = self.page.table().setup
        self.assertEqual((setup.hero_pool, setup.hero, self.settings["pool"]), ("wild+B00+E05", "zoroark", "wild+B00+E05"))
        seated = [seat["hero"]["id"] for seat in self.page.model()["seats"]]
        self.assertLessEqual(set(seated), inside)
        self.assertIn(self.page.table()._engine.flag("P1", "disguise"), inside)       # the hero dealt to hide behind is of the packs too
        self.assertEqual([entry[:2] for entry in self.page.skills.entries()], [("huanying", "button"), ("dahan", "button")])


class WildSampleTests(PageCase):
    """The sample ``wild`` on the page: the chips on the plates for what the skills left there, and the region of my
    skills saying what each skill is."""

    @classmethod
    def setUpClass(cls):
        cls.wild = json.loads((sample_views.VIEWS / "wild.json").read_text(encoding="utf-8"))

    def test_the_chips_stand_on_the_plates_and_say_what_they_are_of(self):
        page = self.page
        page.present(self.wild)
        settle()
        marked = page.table_view.plate("AI2")
        self.assertEqual((marked.seat()["hero"]["name"], seat_ui.marks_of(marked.seat())), ("巨钳螳螂", []))   # the sample's game (2026-12-26): nobody wears a state here
        self.assertIn("巨钳螳螂", painted(marked, seat_ui))   # the equips are empty at this stop, the name says the plate
        self.assertEqual((page.my_plate.seat()["hero"]["name"], seat_ui.marks_of(page.my_plate.seat())),
                         ("重泥挽马", [("pile", "泥")]))
        self.assertIn("泥", painted(page.my_plate, seat_ui))
        self.assertTrue(page.my_plate.toolTip().endswith("泥：【杀】（♣8）"))   # the sample's game (2026-12-26): the pile holds a 杀
        self.assertEqual((page.my_plate.width(), page.my_plate.height(), marked.width(), marked.height()), (146, 182, 310, 166))   # the other seat: a broad card


    def test_the_region_of_my_skills_says_what_each_skill_is_and_the_skill_that_asks_is_the_button(self):
        page = self.page
        page.present(self.wild)
        settle()
        self.assertEqual(page.skills.entries(), [("naili", "button", True, True), ("mali", "tag", False, False)])   # the pool of 110: 马力 spent in this game (2026-12-24)
        self.assertEqual([widget.text() for widget, *_ in page.skills._shown], ["耐力", "马力 已用"])   # the pool of 110: spent in this game (2026-12-24)

        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["max"], keys(page)),
                         (PROMPT, "naili", 1, [("取消", True), ("确定", True)]))
        self.assertNotIn("可以多选", page.action_bar.context())

    def test_the_chips_of_the_marks_fit_what_they_can_and_count_the_rest(self):
        """The marks a skill left on a seat are chips over the foot of its portrait, from the left as many as fit; one that
        counts the rest comes last where not all of them fit (the user's review of 2026-12-11: 状态标记).  What is drawn
        fits the room it has, chips and gaps; where not all fit, the count stands for the others and one chip more in its
        place would not fit; where there is room for the count alone, it is all that is drawn; where there is none,
        nothing.  How wide a word is depends on the font: the rooms here are counted from the widths the font gives, and
        every room from nothing to what all six take is asked for.  Where nothing is said of the room the card's own is
        taken, and what is drawn there holds to the same rule."""
        chips = [{"kind": "pile", "name": "泥"}, {"kind": "state", "name": "沙隐"}, {"kind": "pile", "name": "雾12"},
                 {"kind": "turned", "name": "翻面"}, {"kind": "cut", "name": "切裂"}, {"kind": "state", "name": "专爱"}]
        every = [tuple(chip.values()) for chip in chips]
        font = QFont()
        font.setPixelSize(seat_ui.MARK_FONT)
        font.setBold(True)
        metrics = QFontMetrics(font)
        width = lambda word: metrics.horizontalAdvance(word) + seat_ui.MARK_PAD          # noqa: E731 - a chip is its word and its padding
        need = lambda listed: sum(width(word) for _, word in listed) + seat_ui.MARK_GAP * (len(listed) - 1)   # noqa: E731 - chips, gaps between
        card = seat_ui.SPECS[seat_ui.STANDARD]
        rooms = range(0, need(every) + 1)
        for room in (*rooms, card.width - 2 * card.edge):
            got = seat_ui.marks_of({"chips": chips}, room)
            if not got:                                                     # not even the count
                self.assertGreater(width(f"+{len(every)}"), room)
                continue
            self.assertLessEqual(need(got), room, (room, got))              # what is drawn fits
            kept = [chip for chip in got if chip[0] != "more"]
            self.assertEqual(kept, every[:len(kept)], room)                 # the first ones, in their order
            if got[-1][0] != "more":                                        # all of them fit, and none is left to count
                self.assertEqual(got, every, room)
                continue
            self.assertEqual(got[-1:], [("more", f"+{len(every) - len(kept)}")], (room, got))   # the rest are counted
            if kept:                                                        # one chip more, in the count's place, would not fit
                self.assertGreater(need(got[:-1] + [every[len(kept)], got[-1]]), room, (room, got))
        self.assertEqual(seat_ui.marks_of({"chips": chips}, need(every)), every)     # the room they all take: all of them
        self.assertEqual(seat_ui.marks_of({"chips": chips[:1]}), [("pile", "泥")])
        self.assertEqual(seat_ui.marks_of({"chips": []}), [])
        self.assertEqual(seat_ui.marks_of({}), [])

    def test_more_than_four_skills_share_the_region_and_a_spent_one_is_a_tag(self):
        panel = self.page.skills

        def entry(index: int, **what) -> dict:
            return dict({"id": f"s{index}", "name": f"技{index}", "text": "", "lord": False, "locked": False, "kind": "button",
                         "on": index % 2 == 0, "active": False, "option": None, "hint": "", "tip": "", "tag": "", "spent": False}, **what)

        six = [entry(0), entry(1, tag="限定技"), entry(2), entry(3), entry(4), entry(5, locked=True, kind="tag", on=False, tag="锁定技")]
        panel.show_skills(six)
        self.assertEqual([widget.text() for widget, *_ in panel._shown], ["技0", "技1 限定技", "技2", "技3", "技4", "技5 锁定技"])
        heights = {widget.height() for widget, *_ in panel._shown}
        self.assertEqual((len(heights), min(heights) >= skills_ui.LEAST_ENTRY), (1, True))
        self.assertLessEqual(sum(widget.height() for widget, *_ in panel._shown) + skills_ui.GAP * 5, panel.height())
        self.assertEqual([item[:2] for item in panel.entries()],
                         [("s0", "button"), ("s1", "button"), ("s2", "button"), ("s3", "button"), ("s4", "button"), ("s5", "tag")])
        panel.show_skills(six[:4])
        self.assertEqual({widget.height() for widget, *_ in panel._shown}, {skills_ui.ENTRY})
        panel.show_skills([entry(1, tag="已用", spent=True, kind="tag", on=False)])
        self.assertEqual(([widget.text() for widget, *_ in panel._shown], panel.entries()), (["技1 已用"], [("s1", "tag", False, False)]))


if __name__ == "__main__":
    unittest.main()

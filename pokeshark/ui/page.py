"""The page: one control that is the whole game -- the set-up before it, the table during it, the end after it.

It runs in two places and is the same control in both: in a window of its own (``run.py`` at the root of the
repository) and on a page of the lobby of Pokemon Battle Env (``embedded=True``: outside a game the head of
that page names it; while a game is on show the lobby hides that head, hearing ``playing``).  The stylesheet is
set on the control and never on the application.

Nothing here runs in a thread.  A ``QTimer`` drives the table: a pause is held as long as ``pacing`` says and is
then acknowledged, a spectator's page goes on by itself, and with 托管 on the computer answers for the player
after a moment.  Every answer is one call on the thread of the window (a decision takes under a millisecond).

What the player chose is a ``presenter.Choice`` and what comes of it is ``presenter.plan``: after every click the
page puts the choice right, shows the plan on the hand (the cards that are down, those that can be clicked), on the
seats (those that can be chosen), in the region of my skills, on the hint over the hand and on the keys beside it
(the console under the table), and gives the table the answer the key that was clicked came to.

What the page looks like since the user's UI review of 2026-12-11: a top bar with the game's name, the turn, the
phases of the turn as chips and the keys of the page (the log, 托管, the speed, 认输, 离开); under it, on the left, the
open table (``ui/table_view.py``: the other seats and the stage) over the console -- one bar with my card, the
region of my skills, the hint over my hand and the keys that answer --; on the right the log, which stands open on a
page at least ``LOG_FROM`` wide and is shut to a strip on a narrower one (the choice is kept, ``LOG_OPEN``), and is
wider from ``LOG_WIDE``.  A page that is only ``MINIMUM_SIZE`` has the log shut and the seats compact.
"""

from __future__ import annotations

import functools
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSettings, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QStackedLayout, QVBoxLayout, QWidget

from pokeshark import pacing, presenter, records
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Refused, Table, TableSetup

from . import art
from . import fx
from . import theme as look
from .action_bar import ActionBar, AnswerKeys
from .codex import CodexPage
from .draft import DraftPanel
from .hand import WIDE_LEAST as HAND_WIDE_LEAST
from .hand import HandView
from .panels import LogPanel, ResultOverlay, TopBar
from .seat import SeatPlate
from .setup_panel import SetupPanel
from .skills import SkillsPanel
from .table_view import TableView, hit_words
from .tray import Tray

LOG = logging.getLogger("pokeshark.ui")
SETTINGS = ("PokeShark", "settings")
"""Where what was played last time is kept: the speed, the mode, the difficulty, the hero, the role."""
MINIMUM_SIZE = (900, 560)
"""The least size of the page: under it the host scrolls.  The main area of the lobby, under the head of its page, is
1062 × 584 in a window of 1366 × 768 -- where the page then fits whole -- and 720 × 456 in the least window.
While what the page shows needs more than this (the hint over the hand with its picture buttons in several rows, or
with the line in red of a refused step), its least size is taller and the host scrolls under it then too
(``SharkPage._keep_least``)."""
MARGIN = 12
"""The room between the edge of the page and whatever it shows."""
BAND = 0
"""How far down from the top of the page (and up from its bottom) the picture of the table is darkened further: 0
since 2026-12-11 -- the line above the table and the console under it are panels of their own now (before that the
words of the one and of the line that answers stood on the picture alone)."""
SPEED, MODE, DIFFICULTY, HERO, IDENTITY = "speed", "mode", "difficulty", "hero", "identity"
POOL = "pool"
PICK = "pick"
"""Whether the pick of heroes (选将, ``engine/draft.py``) is on; on where nothing was kept, as the set-up's key is."""
LOG_OPEN = "log_open"
"""Whether the player last had the log standing open or shut; nothing kept: it stands open on a page at least
``LOG_FROM`` wide and is shut to a strip on a narrower one (the user's UI review of 2026-12-11)."""
LOG_FROM = 1100
LOG_WIDE = 1240          # from this width the log is the wider one (``panels.LogPanel.WIDE``)
TRAY_LEAST = QSize(310, 120)
"""How much of a stage the tray needs to stand in it (``_place_tray``); a smaller one gives way to the whole table."""


def guarded(method: Callable) -> Callable:
    """A slot that does not take the process down: PyQt leaves the application on an exception raised in a slot,
    so what a slot raises is logged and said on the page, and the game is left waiting."""
    @functools.wraps(method)
    def slot(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except Exception:                              # noqa: BLE001 - the point is that the window stays
            LOG.exception("%s did not go through", method.__name__)
            self._timer.stop()
            self.action_bar.note("这一步没有走通；详情在日志里。")
            return None
    return slot


def _ask_again(widget: QWidget) -> None:
    """Make ``widget`` and everything in it say how much room they need *now*, instead of what Qt kept from the last
    time (``_needed`` asks what it says right after).

    Two things are kept.  A layout keeps the least size it worked out the last time it laid its items out, until it is
    told to ask again (``invalidate``) -- and a widget that changed how tall it has to be marks only the layout it is
    in directly, not the ones above it.  And the place a widget takes in a layout keeps the least size it asked of the
    widget, until the widget says that its geometry changed (``updateGeometry``); ``QLayoutItem.invalidate`` does not
    make it forget.  So every widget in ``widget`` says so, and every layout under it is told to ask again.
    """
    for child in widget.children():
        if isinstance(child, QWidget):
            child.updateGeometry()
            _ask_again(child)
    _ask_again_in(widget.layout())


def _ask_again_in(layout) -> None:
    if layout is None:
        return
    layout.invalidate()
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        _ask_again_in(item.layout())


class SharkPage(QWidget):
    """The game as one control.

    ``settings`` is where the choice of the set-up and the speed is kept, a mapping (``QSettings`` by default);
    ``data_dir`` is where the records of the games go (``saves/`` of the repository by default); ``embedded``
    says that the page is on a page of the lobby (no title of its own); ``pace`` is how long a pause is held
    (``pacing.Pacer``, whose speed the page sets; tests give a shorter one); ``sprites`` is a directory of the
    host's with pictures for the heroes the theme has no portrait of (``ui/art.py``).

    ``game_ended`` carries the record of a game that ended; ``leave`` says that the player asked to go back to
    where the page was opened from.  ``shutdown`` stops everything when the host closes.  ``playing`` says that the
    table came onto the page (True) or went off it (False), each time that it changes: the lobby of the host hides
    the head of its page while a game is on show, as it does for a battle (2026-12-12, the user's sixth list).
    """

    game_ended = pyqtSignal(dict)
    leave = pyqtSignal()
    playing = pyqtSignal(bool)

    MINIMUM_SIZE = MINIMUM_SIZE

    def __init__(self, parent=None, *, settings: Mapping | None = None, data_dir=None, embedded: bool = False,
                 words: presenter.Theme | None = None, pace: Callable | None = None, sprites=None) -> None:
        super().__init__(parent)
        self.setObjectName("SharkPage")
        self.setMinimumSize(*MINIMUM_SIZE)
        self._embedded = bool(embedded)
        self._theme = words if words is not None else presenter.Theme.load()
        self._pace = pace if pace is not None else pacing.Pacer()
        self._settings = settings if settings is not None else QSettings(*SETTINGS)
        self._data_dir = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parents[2] / "saves"
        self._table: Table | None = None
        self._model: dict | None = None
        self._after = 0                      # the seq of the last model read: what comes after is new
        self.choice = presenter.Choice()     # what the player clicked for the request waited with now
        self._queue: list = []               # answers still to send of one arrangement of the tray (ui/tray.py)
        self._last_setup: dict | None = None
        self._playing = False               # whether the table is on the page (``playing`` is said when that changes)
        self._log_choice = self._read_log()
        self._vigour: dict[str, int] = {}          # the vigour of every seat as the model before showed it (ui/fx.py)
        self._stage_cards: list[str] = []          # the cards the stage showed
        self.art = art.Art(self._theme, sprites)
        """The pictures and the font of the theme; every piece of the page asks it (``ui/art.py``)."""
        self.fx = fx.Fx(self, live=lambda: isinstance(self._pace, pacing.Pacer))
        """The motion of the page (``ui/fx.py``): nothing moves where the pauses are not real."""
        self._build()
        self.setStyleSheet(look.stylesheet(self.art.family(), framed=self._framed()))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._time_is_up)
        self._use_speed(self._read_speed())
        self.top_bar.set_speed(self.speed())
        self._show_setup()

    def _build(self) -> None:
        # a QStackedLayout gives each of its pages the whole of its rectangle, so the margin around them is
        # kept by a layout of the page's own that holds the stack
        frame = QVBoxLayout(self)
        frame.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        self._stack = QStackedLayout()
        frame.addLayout(self._stack)
        # before a game: the set-up
        self.setup_panel = SetupPanel(presenter.setup_form(self._theme), title=self._theme.name,
                                      embedded=self._embedded, chosen=self._read_setup())
        self._stack.addWidget(self.setup_panel)
        # during it and after it: the table
        self.game = QWidget(self)
        column = QVBoxLayout(self.game)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.top_bar = TopBar(self._embedded)
        column.addWidget(self.top_bar)
        body = QHBoxLayout()
        body.setSpacing(8)
        centre = QVBoxLayout()
        centre.setSpacing(8)
        self.table_view = TableView()
        # the cards of a settlement that is done go half-seen by fading where anything moves on the page (2026-12-20)
        self.table_view.set_live(self.fx.on, self.fx.ms)
        centre.addWidget(self.table_view, 1)
        # the console: one bar under the table with my card, my skills, my hand and the keys that answer (the user's
        # UI review of 2026-12-11 asked for the bottom of the page to be one piece)
        self.console = QFrame(self.game)
        self.console.setObjectName("Console")
        strip = QHBoxLayout(self.console)
        strip.setContentsMargins(10, 0, 10, 0)
        strip.setSpacing(10)
        self.my_plate = SeatPlate()
        strip.addWidget(self.my_plate, 0, Qt.AlignVCenter)
        self.skills = SkillsPanel()                     # the skills of my hero, always on the page during a game
        strip.addWidget(self.skills, 0, Qt.AlignVCenter)
        # over the hand, inside the console: the hint of what to do next and the buttons that choose with it (the
        # review asked for the hint near the keys, not a line of its own under the page)
        middle = QVBoxLayout()
        middle.setSpacing(4)
        self.action_bar = ActionBar()
        middle.addWidget(self.action_bar)
        self.hand = HandView()
        middle.addWidget(self.hand, 1)
        strip.addLayout(middle, 1)
        self.keys = AnswerKeys()                        # the keys that answer: at the right of the hand
        strip.addWidget(self.keys, 0, Qt.AlignVCenter)
        centre.addWidget(self.console)
        body.addLayout(centre, 1)
        self.log = LogPanel()
        body.addWidget(self.log)
        column.addLayout(body, 1)
        self._stack.addWidget(self.game)
        # the tray: over the table while a prompt about cards is answered (ui/tray.py)
        self.tray = Tray(self.game)
        self.tray.clicked.connect(self._tray_clicked)
        self.tray.row_clicked.connect(self._tray_row_clicked)
        # the end of a game, over all of it
        self.overlay = ResultOverlay(self)
        # beside the set-up, opened by its key and left by its own (ui/codex.py): the codex, 图鉴.  Last in the stack, so
        # that the set-up stays its first page
        self.codex = CodexPage(presenter.codex_view(self._theme), self)
        self._stack.addWidget(self.codex)
        # the screen of the pick of heroes (选将, 2026-12-25): what a game of the pick shows before its table is
        # laid out (``ui/draft.py``)
        self.draft = DraftPanel(pictures=self.art)
        self._stack.addWidget(self.draft)
        self.draft.confirmed.connect(self._pick_confirmed)
        self.draft.leave_clicked.connect(self._show_setup)
        self.setup_panel.set_codex(self.codex.title())

        self.setup_panel.start_clicked.connect(self._start)
        self.setup_panel.leave_clicked.connect(self.leave)
        self.setup_panel.codex_clicked.connect(self._show_codex)
        self.codex.back_clicked.connect(self._show_setup)
        self.top_bar.log_toggled.connect(self._log_toggled)
        self.log.btn_open.clicked.connect(lambda: self._log_toggled(True))
        self.log.btn_shut.clicked.connect(lambda: self._log_toggled(False))     # the log does not keep the choice itself
        self.top_bar.speed_chosen.connect(self._speed_chosen)
        self.top_bar.auto_toggled.connect(self._auto_toggled)
        self.top_bar.resign_clicked.connect(self._resign_clicked)
        self.top_bar.leave_clicked.connect(self._show_setup)
        self.hand.clicked.connect(self._card_clicked)
        self.table_view.clicked.connect(self._seat_clicked)
        self.my_plate.clicked.connect(self._seat_clicked)     # my own plate is a seat's too, where what is chosen can be for it
        self.action_bar.button_clicked.connect(self._button_clicked)
        self.skills.skill_clicked.connect(self._skill_clicked)
        self.keys.use_clicked.connect(self._use_clicked)
        self.keys.cancel_clicked.connect(self._cancel_clicked)
        self.keys.end_clicked.connect(self._end_clicked)
        self.keys.skip_clicked.connect(self._skip_clicked)
        self.action_bar.least_changed.connect(self._keep_least)
        self.hand.row_changed.connect(self._keep_least)      # the hand's row is taller while its cards are the wide one
        self.overlay.again_clicked.connect(self._again)
        self.overlay.back_clicked.connect(self._show_setup)

    # -- what the page is like --------------------------------------------------------------------------------

    def model(self) -> dict | None:
        """The model shown now (``presenter.game_view``), or None on the set-up."""
        return self._model

    def table(self) -> Table | None:
        """The game behind the page, or None on the set-up."""
        return self._table

    def in_game(self) -> bool:
        return self._table is not None

    def showing_setup(self) -> bool:
        """Whether the set-up is on the page, no game being shown."""
        return self._stack.currentIndex() == 0

    def showing_codex(self) -> bool:
        """Whether the codex (图鉴) is on the page: opened from the set-up, no game being shown."""
        return self._stack.currentWidget() is self.codex

    def speed(self) -> int:
        return self._pace.speed if isinstance(self._pace, pacing.Pacer) else 1

    def waiting(self) -> int:
        """How many milliseconds are left before the timer answers by itself; 0 when nothing is waited for."""
        return self._timer.remainingTime() if self._timer.isActive() else 0

    def resizeEvent(self, _event) -> None:
        self.overlay.resize(self.size())
        self._fit_log()
        # the row of the hand follows the height of the page (the wide card from ``hand.WIDE_LEAST``, ui/hand.py): its
        # height is said before the page is laid out, which takes the needs as they are now.  The stage draws its widest
        # card from the same height, that the cards of the table and those of the hand are one size (2026-12-20) -- and
        # the table leaves the stage the room that card needs (``table_view.stage_least``)
        self.table_view.set_wide(self.height() >= HAND_WIDE_LEAST)
        self.hand._relayout()
        self._lay_out()                                  # the log's new width changed the table's: laid out before the tray
        self._place_tray()

    def _needed(self) -> int:
        """How tall the page has to be for what it shows now -- the set-up, or the table with the game on it: what
        the layout of that page asks, and the margin of the page around it.  It is asked of that layout itself and
        not of the page's own: a layout never says less than the least size its widget was given, and what a layout
        says is kept from the last time it laid things out.

        Every widget and every layout under that page is first made to say what it needs now (``_ask_again``).  The
        hint over the hand stands two layouts down, inside the console, and what Qt keeps of a need is kept at each
        level: until 2026-12-11 the page asked without that, said what was kept from the time before, and followed the
        hint one step late -- a line in red came and the page grew only after it was gone, while for that time the hand
        stood over the bottom of the console (seen in pictures)."""
        shown = self._stack.currentWidget()
        _ask_again(shown)
        return 2 * MARGIN + shown.minimumSizeHint().height()

    def _keep_least(self) -> None:
        """The page's least size is ``MINIMUM_SIZE``, or taller while what it shows needs more: the hint over the
        hand with its buttons in several rows, or with the line in red of a refused step.  The page has to say it
        itself: a least size set by hand stands in Qt's eyes in place of the height the layout asks for, and given
        560 the page laid the row of the hand over the bottom of the table (PENDING_ISSUES 41, once).  A host scrolls
        under a page taller than its room.

        Said after every model is put on the page and when the hint over the hand says its least height changed (the
        line in red of a refused step comes and goes between two models).

        Where no layout places the page -- the scroll area of the lobby -- a page that was made taller only by the
        least size it had is made short again when that is gone: nothing else would tell the scroll area."""
        least, was = max(MINIMUM_SIZE[1], self._needed()), self.minimumHeight()
        self.setMinimumSize(MINIMUM_SIZE[0], least)
        parent = self.parentWidget()
        if least < was <= self.height() and parent is not None and parent.layout() is None:
            self.resize(self.width(), least)

    # -- the log ------------------------------------------------------------------------------------------------

    def log_open(self) -> bool:
        """Whether the log stands open beside the table."""
        return self.log.is_open()

    def _fit_log(self) -> None:
        """The log stands as the player last had it; where nothing was kept, open on a page wide enough for it and
        shut to a strip on a narrower one."""
        open_ = self._log_choice if self._log_choice is not None else self.width() >= LOG_FROM
        self.log.set_wide(self.width() >= LOG_WIDE)
        self.log.set_open(open_)
        self.top_bar.set_log_open(open_)

    @guarded
    def _log_toggled(self, on: bool) -> None:
        """The player opened or shut the log: it is kept, and it stays so at every width."""
        on = bool(on)
        if on != self._log_choice:
            self._log_choice = on
            self._write(LOG_OPEN, on)
        self._fit_log()

    def _read_log(self) -> bool | None:
        """What was kept of whether the log stands open, or None where nothing was."""
        kept = self._read(LOG_OPEN, None)
        if kept is None or kept == "":
            return None
        return str(kept).strip().lower() in ("true", "1", "yes", "on")

    def _framed(self) -> bool:
        """Whether the theme frames its keys: it has both of the frames, or the stylesheet leaves the keys as they
        are (one frame without the other would leave the key that confirms with no frame and no background)."""
        return all(self.art.has(self._theme.art[kind]) for kind in ("key", "key_gold"))

    def paintEvent(self, _event) -> None:
        """The page paints its own background: in a window of its own nothing dark lies under it, and a plain
        widget with a stylesheet paints none.  A theme that has a picture of a table (``art/table.png``) has it
        under everything, as it is: a veil of a tenth is laid over it, so that the table's own colour shows where the
        picture is lighter (until 2026-12-20 it was darkened by six tenths, for the navy look)."""
        painter = QPainter(self)
        picture = self.art.scaled(self._theme.art["table"], self.size(), self.devicePixelRatioF())
        if picture is None:
            painter.fillRect(self.rect(), QColor(look.TOKENS["background"]))
            return
        painter.drawPixmap(QPoint(0, 0), picture)
        painter.fillRect(self.rect(), QColor(16, 66, 56, 31))
        # darker still under the line above the table and under the line that answers, where words stand on it alone
        for top in (True, False) if BAND else ():
            band = QLinearGradient(QPointF(0, 0 if top else self.height()), QPointF(0, BAND if top else self.height() - BAND))
            band.setColorAt(0.0, QColor(8, 26, 22, 110))
            band.setColorAt(1.0, QColor(8, 26, 22, 0))
            painter.fillRect(QRectF(0, 0 if top else self.height() - BAND, self.width(), BAND), QBrush(band))

    # -- the set-up -------------------------------------------------------------------------------------------

    @guarded
    def _show_setup(self) -> None:
        """Back to the set-up.  A game that is not over is dropped, and not kept as a record."""
        self._timer.stop()
        self.top_bar.disarm()
        self.top_bar.btn_auto.setChecked(False)
        self._table = self._model = None
        self.choice.reset()
        self.overlay.hide()
        self.fx.stop()
        self._vigour, self._stage_cards = {}, []
        self.setup_panel.set_stats(self._stats())
        self._stack.setCurrentWidget(self.setup_panel)
        self._say_playing(False)                      # back at the set-up: no game is on show
        self._keep_least()                            # the set-up needs no more than the least size

    def _stats(self) -> dict | None:
        try:
            return records.summary(self._data_dir)
        except OSError as error:
            LOG.warning("the records in %s could not be read: %s", self._data_dir, error)
            return None

    @guarded
    def _show_codex(self) -> None:
        """The key of the set-up: the codex stands on the page, as it was left, until its key that goes back is pressed
        (``_show_setup``) or Escape."""
        self._stack.setCurrentWidget(self.codex)
        self._keep_least()

    @guarded
    def _start(self, chosen: Mapping[str, Any]) -> None:
        seed = chosen.get("seed")
        try:
            setup = TableSetup(mode=str(chosen["mode"]), difficulty=str(chosen["difficulty"]),
                               hero=chosen.get("hero") or None, identity=chosen.get("identity") or None,
                               seed=int(seed) if seed else None,
                               hero_pool=str(chosen.get("pool") or "standard"),     # which heroes are drawn from
                               pick=bool(chosen.get("pick")))                       # or chosen at the table (选将)
            table = Table(setup, presentation=True, pace=self._pace)
        except ValueError as error:
            self.setup_panel.warn(f"这样开不了一局：{error}")
            return
        self.setup_panel.warn("")
        self._last_setup = dict(chosen, seed=None)     # 再来一局: the same, another game
        for key in (MODE, DIFFICULTY, HERO, IDENTITY, POOL):
            self._write(key, chosen.get(key, ""))
        self._write(PICK, "1" if chosen.get("pick") else "0")
        self._table = table
        self._after = 0
        self.choice.reset()
        self.fx.stop()
        self._vigour, self._stage_cards = {}, []
        self.log.clear()
        self.overlay.hide()
        self._stack.setCurrentWidget(self.game)
        self._say_playing(True)                       # the table is on the page from here to the set-up
        self._take(table.start())

    def _say_playing(self, on: bool) -> None:
        """Say that the table is on the page, or that it is not; said when it changes, so that the lobby of the host
        hears each change once."""
        if bool(on) != self._playing:
            self._playing = bool(on)
            self.playing.emit(self._playing)

    @guarded
    def _again(self) -> None:
        if self._last_setup is not None:
            self._start(self._last_setup)

    # -- driving the game -------------------------------------------------------------------------------------

    @guarded
    def _take(self, transition) -> None:
        """Show where the game stopped and arm what answers it by itself."""
        model = presenter.game_view(self._table, self._theme, after=self._after)
        self._after = model["seq"]
        self._model = model
        self._draw(model)
        follow = presenter.followed(model, self._queue)
        if follow is not None:
            self._queue.pop(0)                   # the next of the answers one arrangement of the tray came to
            self._answer(follow, queued=True)
            return
        self._queue = []
        self._arm(model)
        if model["result"] is not None:
            self._ended(model)

    def _draw(self, model: dict, again: bool = False) -> None:
        """Put a model on every piece of the page.  ``again``: the model shown is shown once more because what was
        chosen changed -- its lines are in the log already, and what it hit is not shown again."""
        if model.get("draft") is not None:
            # the pick of heroes: the game has no table yet (``engine/draft.py``); its screen answers the one
            # request it waits with
            self._model = model
            self.choice.reset()
            self._queue = []
            self._stack.setCurrentWidget(self.draft)
            self.draft.present(model, self.art)
            return
        if self._stack.currentWidget() is self.draft:
            self._stack.setCurrentWidget(self.game)     # the pick was answered: the table comes onto the page
        # first of all, while the model before is still the page's and nothing is drawn again: where the cards that leave
        # the stage stood (``_gone`` reads the model the page showed)
        gone = [] if again else self._gone(model)
        previous = self._model
        self._model = model
        self.choice.sync(model)
        plan = presenter.plan(model, self.choice)
        if not again:
            fresh, flights = self._leaving(model)       # and where the cards that come onto the stage stand now
            self.top_bar.set_model(model)
            self.table_view.set_model(model)
            stage = self.table_view.stage()
            for card, source in flights:
                # a card played -- out of my hand, or by the seat whose card it came from -- flies to where the stage
                # shows it (ui/fx.py); the cards of the discard phase fly on to the pile, where they lie now
                # (2026-12-18, the user's word: the phase is to be seen)
                face = stage.shown(card["id"])
                if face is not None and not face.isHidden():
                    where = QRect(face.mapTo(self.game, QPoint(0, 0)), face.size())
                    if model["stage"]["kind"] == "discard":
                        where = self.table_view.discard_rect(self.game)
                    self.fx.fly(self.fx.face_of(card, face.size()), source, where)
                    # ... and for a moment the way from the seat that used the card to the card of each seat it is
                    # for (2026-12-19, the user's word: the line was to start at the real user, not at the stage)
                    actor = self._seat_card(model["stage"]["actor"]) if model["stage"]["actor"] else None
                    from_rect = where if actor is None or actor.isHidden() \
                        else QRect(actor.mapTo(self.game, QPoint(0, 0)), actor.size())
                    for seat_id in model["stage"]["targets"]:
                        plate = self._seat_card(seat_id)
                        if plate is not None and not plate.isHidden():
                            self.fx.trail(from_rect, QRect(plate.mapTo(self.game, QPoint(0, 0)), plate.size()),
                                          "danger" if model["stage"]["damage"] else "target")
            for card, where, size in gone:
                # a card a seat put on goes on from the stage to the card of that seat (ui/fx.py)
                seat = next((seat for seat in model["seats"]
                             if any(equip["id"] == card["id"] for equip in seat["equips"])), None)
                plate = self._seat_card(seat["id"]) if seat is not None else None
                if plate is not None and not plate.isHidden():
                    self.fx.fly(self.fx.face_of(card, size), where,
                                QRect(plate.mapTo(self.game, QPoint(0, 0)), plate.size()))
            if model["stage"]["kind"] in fx.TURNED:
                for card_id in fresh:                    # a card that was turned over turns into place
                    face = stage.shown(card_id)
                    if face is not None and not face.isHidden():
                        self.fx.turn(face)
            if model["stage"]["kind"] == "draw" and previous is not None:
                self._draw_phase_motion(model, previous)
            mine = next(seat for seat in model["seats"] if seat["me"])
            self.my_plate.set_seat(mine, model["identities"])
            if model["stage"]["damage"] and mine["id"] in model["stage"]["targets"]:
                self.my_plate.hit(hit_words(model, mine["id"]))
            self.log.add_lines(model["log"])
            self._lost(model)
        self.table_view.set_choosing(plan["targetable"], plan["targeted"])
        # my own plate too: an action of the play can name my own seat (借刀杀人: whom the 杀 is aimed at can be the user
        # of the trick, 2026-12-11), and so can the answer of a prompt (祈愿: 指定一名角色; 2026-12-12, the user's sixth
        # list -- until then it was a button on the line)
        self.my_plate.set_choosing(self._model["me"] in plan["targetable"], self._model["me"] in plan["targeted"])
        # the hand, and last in its row the cards of mine a prompt offers that are not in it, on loan (``plan["loans"]``)
        self.hand.set_hand(model["hand"] + plan["loans"], self._hand_mode(model), presenter.cards_down(model, self.choice),
                           plan["clickable"], plan["dim"])
        self.skills.show_skills(plan["skills"])
        self.action_bar.show_plan(plan)
        self.keys.show_plan(plan)
        self._lay_out()
        self.tray.show_tray(plan["tray"], self._theme, size=self.tray.card_size)   # the size of its cards is ``_place_tray``'s to say
        self._place_tray()
        self._keep_least()

    def _lay_out(self) -> None:
        """Lay the game's page out now, and not at the next turn of the event loop.  The hint over the hand may have
        changed how tall it is, and so the console, and so where the table begins and how much of the page it has: the
        tray is put within the stage right after this, and what flies to the stage starts from where things stand
        (``ui/fx.py``).  Qt lays a page out when its event loop comes round to it; a layout that is told to take the
        rectangle of its widget takes its items's needs as they are now (``_ask_again``)."""
        game = getattr(self, "game", None)             # not built yet: a resize that came while the page was made
        layout = game.layout() if game is not None else None
        if layout is not None:
            _ask_again(game)                           # which forgets the rectangle the layout had: the widget's is taken
            layout.setGeometry(game.contentsRect())

    def _leaving(self, model: dict) -> tuple[list[str], list[tuple[dict, QRect]]]:
        """The cards that came onto the stage with ``model`` -- played, or put on, or turned over --: their ids, and each
        with where it stood before, in the pixels of the game -- a card of my hand where it lay, else the card of the seat
        that played it (``stage["actor"]``): it flies from there to the stage (``ui/fx.py``).  Where it stood is asked
        before anything is drawn again: a card that left my hand is still in the hand."""
        shown = [card["id"] for card in model["stage"]["cards"]]
        fresh = [card_id for card_id in shown if card_id not in self._stage_cards]
        self._stage_cards = shown
        actor_id = model["stage"]["actor"]
        actor = self.table_view.plate(actor_id) if actor_id else None
        if actor is None and actor_id == model["me"]:
            actor = self.my_plate
        found = []
        for card_id in fresh:
            card = next(card for card in model["stage"]["cards"] if card["id"] == card_id)
            face = self.hand.face(card_id)
            if face is not None and not face.isHidden():
                found.append((card, QRect(face.mapTo(self.game, QPoint(0, 0)), face.size())))
            elif actor is not None and not actor.isHidden():
                found.append((card, QRect(actor.mapTo(self.game, QPoint(0, 0)), actor.size())))
        return fresh, found

    def _draw_phase_motion(self, model: dict, previous: dict) -> None:
        """The draw phase (2026-12-18, the user's word: 摸牌/弃牌阶段加一个动画，牌移动的效果): the backs of the drawn
        cards fly from the deck to the card of every seat whose hand grew -- mine by face, to my hand.  The cue carries
        no cards (they are private), so the page reads the growth off the hands of the model before (``previous``)."""
        before = {seat["id"]: seat["hand"] for seat in previous["seats"]}
        before_mine = {card["id"] for card in previous["hand"]}
        deck = self.table_view.deck_rect(self.game)
        for seat in model["seats"]:
            grew = seat["hand"] - before.get(seat["id"], seat["hand"])
            if grew <= 0:
                continue
            if seat["me"]:
                fresh = [card for card in model["hand"] if card["id"] not in before_mine]
                if fresh:
                    box = QRect(self.hand.mapTo(self.game, QPoint(0, 0)), self.hand.size())
                    for card in fresh[:3]:
                        self.fx.fly(self.fx.face_of(card, QSize(52, 74)), deck, box)
                    continue
            plate = self._seat_card(seat["id"])
            if plate is None or plate.isHidden():
                continue
            target = QRect(plate.mapTo(self.game, QPoint(0, 0)), plate.size())
            back = self.fx.back_of(QSize(52, 74))
            for _ in range(min(grew, 3)):
                self.fx.fly(back, deck, target)

    def _seat_card(self, seat_id: str) -> QWidget | None:
        """The card of the seat ``seat_id`` on the page: my own, or one on the table (None where there is none)."""
        if seat_id == self._model["me"]:
            return self.my_plate
        return self.table_view.plate(seat_id)

    def _gone(self, model: dict) -> list[tuple[dict, QRect, QSize]]:
        """The cards that leave the stage with ``model``, each with where it stood and how large, in the pixels of the
        game: a card that a seat put on is shown on the stage for one pause and is the equipment of that seat in the
        model after -- so it goes on from the stage to the seat's card (``_draw``).  Asked before anything is drawn
        again: the stage still shows the cards as they stood."""
        if self._model is None:
            return []
        stage, shown, found = self.table_view.stage(), {card["id"] for card in model["stage"]["cards"]}, []
        for card in self._model["stage"]["cards"]:
            face = stage.shown(card["id"])
            if card["id"] not in shown and face is not None and not face.isHidden():
                found.append((card, QRect(face.mapTo(self.game, QPoint(0, 0)), face.size()), face.size()))
        return found

    def _lost(self, model: dict) -> None:
        """What the seats lost or gained since the model before: a number rises from the card of each and one that lost shakes
        (``ui/fx.py``).  The number is read off the two models: the rules say it in a sentence, not as a figure."""
        before, self._vigour = self._vigour, {seat["id"]: seat["hp"] for seat in model["seats"]}
        for seat in model["seats"]:
            was = before.get(seat["id"])
            if was is None or was == seat["hp"]:
                continue
            card = self.my_plate if seat["me"] else self.table_view.plate(seat["id"])
            if card is None:
                continue
            lost = was - seat["hp"]
            self.fx.number(card, f"-{lost}" if lost > 0 else f"+{-lost}", "danger" if lost > 0 else "success")
            if lost > 0:
                self.fx.shake(card)

    def _place_tray(self) -> None:
        """The tray stands where a prompt about cards belongs -- over the stage, the middle of the table -- and never
        outside the table; over the card of a seat only where the stage has not the room for it:

        * within the stage, as wide as it is made there and from its top, while what it holds fits in the stage's height
          with its cards whole;
        * else, its cards still whole, at the bottom of the table: over the stage and, where the seats stand in a row
          along the top (``ui/table_view.py``), over the foot of their cards -- their portraits, names and vigour stay
          seen; a table whose seats stand at its sides has the tray over the stage alone there;
        * else with mini cards: within the stage where those fit, else at the bottom of the table again, scrolling only
          where even the table has not the room.

        A stage too small to hold the tray at all (smaller than ``TRAY_LEAST``: many seats, a small table) gives way to
        the whole table.  (Until 2026-12-11 the tray stood within the stage or over the whole table from its top, over
        the seats once they stood in a row along the top; and in the room the lobby has at 1440 × 900 its cards were
        mini in every prompt, the stage there being 210 tall.)"""
        if self._model is None or not self.tray.view():
            return
        table = QRect(self.table_view.mapTo(self.game, QPoint(0, 0)), self.table_view.size())
        stage = QRect(self.table_view.stage().mapTo(self.game, QPoint(0, 0)), self.table_view.stage().size())

        def fits(size: str) -> bool:
            """Whether the tray with its cards ``size`` fits in the stage -- which gives way to the table when small."""
            return (stage.width() >= TRAY_LEAST.width() and stage.height() >= TRAY_LEAST.height()
                    and self.tray.needed_height(min(Tray.WIDTH, stage.width()), size) <= stage.height())

        size = "hand"
        if fits(size):
            room, top, wide = stage, stage.top(), stage.width()
        else:
            whole = self.tray.needed_height(min(Tray.WIDTH, table.width()), size)
            if whole <= table.height():
                room, top, wide = table, table.bottom() - whole + 1, table.width()
            else:
                size = "mini"                        # too tall for the table with its cards whole
                if fits(size):
                    room, top, wide = stage, stage.top(), stage.width()
                else:
                    small = self.tray.needed_height(min(Tray.WIDTH, table.width()), size)
                    room, top, wide = table, table.bottom() - min(small, table.height()) + 1, table.width()
        width = min(Tray.WIDTH, wide)
        # too tall for the stage with its cards whole (观星 at the least size of the page): its cards are mini, as the
        # stage's are when it is short -- both rows are seen then; whole again where there is room
        if size != self.tray.card_size:
            self.tray.show_tray(self.tray.view(), size=size)
        height = min(self.tray.needed_height(width), room.bottom() - top + 1)
        self.tray.setGeometry(room.x() + (wide - width) // 2, top, width, max(height, 0))

    def _arm(self, model: dict) -> None:
        """Answer by itself what is answered by itself: a pause once it was held, a spectator's stop, the
        player's own turn when the computer plays it."""
        self._timer.stop()
        request = model["request"]
        if request is None:
            return
        speed = self.speed()
        if presenter.is_pause(model):
            wait = request["ms"]
        elif presenter.spectating(model):
            wait = pacing.SPECTATE_MS // speed
        elif presenter.waits_for_person(model) and self.top_bar.btn_auto.isChecked():
            wait = pacing.AUTO_MS // speed
        else:
            return
        self._timer.start(max(0, int(wait)))

    @guarded
    def _time_is_up(self) -> None:
        table = self._table
        if table is None or table.pending is None:
            return
        kind = table.pending.kind
        if kind == PRESENT:
            self._answer({"type": "presented"})
        elif kind == SPECTATE:
            self._answer({"type": "next"})
        elif self._model is not None and presenter.waits_for_person(self._model) and self.top_bar.btn_auto.isChecked():
            self._answer(table.computer_answer())
        else:
            self._arm(self._model)

    def _answer(self, answer: Mapping[str, Any], *, queued: bool = False) -> bool:
        """Give the table an answer; False (and a note on the page) when the table refuses it.  An answer that is not
        one the tray left to send puts an end to those."""
        if not queued:
            self._queue = []
        table = self._table
        if table is None or table.pending is None:
            return False
        try:
            transition = table.step(table.pending.id, answer, seat=HUMAN)
        except Refused as error:
            LOG.info("an answer was refused: %s", error)
            self._queue = []                    # what the tray left to send was for an answer the table did not take
            self.action_bar.note(f"这一步不行：{error.detail or error.reason}")
            return False
        self._take(transition)
        return True

    @staticmethod
    def _hand_mode(model: dict) -> str:
        request = model["request"]
        if request is None or not presenter.waits_for_person(model):
            return "idle"
        return "play" if request["kind"] == PLAY else "prompt"

    def _ended(self, model: dict) -> None:
        """The game is over: keep its record and lay the end over the table."""
        result = model["result"]
        record = dict(self._table.record, written=datetime.now().isoformat(timespec="seconds"),
                      where="lobby" if self._embedded else "standalone")
        try:
            records.append(self._data_dir, record)
        except OSError as error:
            LOG.warning("the record of the game could not be written to %s: %s", self._data_dir, error)
        self.top_bar.disarm()
        self.overlay.show_result(result, f"打了 {result['turns']} 回合\u3000·\u3000种子 {self._table.setup.seed}")
        self.game_ended.emit(record)

    # -- what the player clicks -------------------------------------------------------------------------------

    @guarded
    def _card_clicked(self, card_id: str) -> None:
        self._came_to(presenter.click_card(self._model, self.choice, card_id) if self._model is not None else None)

    @guarded
    def _seat_clicked(self, seat_id: str) -> None:
        # in a prompt that takes one answer a seat, a button on the line and a skill's own button answer as they are
        # clicked (``presenter.answered_now``, 2026-12-20): what came of the click goes the way a click in the tray does
        self._clicked(presenter.click_seat(self._model, self.choice, seat_id) if self._model is not None else None)

    @guarded
    def _button_clicked(self, button_id: str) -> None:
        self._clicked(presenter.click_button(self._model, self.choice, button_id) if self._model is not None else None)

    @guarded
    def _skill_clicked(self, skill_id: str) -> None:
        self._clicked(presenter.click_skill(self._model, self.choice, skill_id) if self._model is not None else None)

    @guarded
    def _tray_clicked(self, zone_id: str, index: int) -> None:
        self._clicked(presenter.click_tray(self._model, self.choice, zone_id, index) if self._model is not None else None)

    def _clicked(self, answer: Mapping[str, Any] | None) -> None:
        """Go on with what a click came to when it may be one of several answers (a pick in the tray that is a whole
        answer -- 2026-12-13, the user's seventh list --, a word clicked in a prompt that takes one answer): the
        answer is given to the table and the rest of the arrangement is sent by the page as the requests come
        (``_take``); nothing came of it, and what is chosen shows all the same."""
        if self._model is None:
            self._came_to(None)
            return
        if answer is None:
            self._came_to(None)
            return
        plan = presenter.plan(self._model, self.choice)
        self._queue = list(plan["queue"])
        if not self._answer(answer, queued=True):
            self._draw(self._model, again=True)       # nothing took the answer (no game, or it said no and says so):
                                                      # what is chosen shows all the same

    @guarded
    def _tray_row_clicked(self, zone_id: str) -> None:
        self._came_to(presenter.click_tray_row(self._model, self.choice, zone_id) if self._model is not None else None)

    @guarded
    def _use_clicked(self) -> None:
        if self._model is None:
            return
        plan = presenter.plan(self._model, self.choice)
        if plan["answer"] is None:
            self._came_to(None)
            return
        # one arrangement of the tray is several answers to the rules (观星, an area with several cards): the first is
        # this one, the rest are sent by the page as the requests come (``_take``)
        self._queue = list(plan["queue"])
        self._answer(plan["answer"], queued=True)

    @guarded
    def _cancel_clicked(self) -> None:
        self._came_to(presenter.cancel(self._model, self.choice) if self._model is not None else None)

    def _came_to(self, answer: Mapping[str, Any] | None) -> None:
        """Go on with what a click came to: an answer is given to the table; a choice that changed is shown."""
        if answer is None:
            if self._model is not None:
                self._draw(self._model, again=True)
        else:
            self._answer(answer)

    @guarded
    def _end_clicked(self) -> None:
        model = self._model
        if model is not None and model["request"] is not None and model["request"]["kind"] == PLAY:
            self._answer({"type": "end"})

    @guarded
    def _skip_clicked(self) -> None:
        if self._model is not None and presenter.spectating(self._model):
            self._answer({"type": "skip"})

    @guarded
    def _resign_clicked(self) -> None:
        if self._model is not None and self._model["result"] is None:
            self._answer({"type": "resign"})

    @guarded
    def _speed_chosen(self, speed: int) -> None:
        self._use_speed(speed)
        self._write(SPEED, speed)
        if self._model is not None:
            self._arm(self._model)              # what is waited for now is waited for at the new speed

    @guarded
    def _auto_toggled(self, _on: bool) -> None:
        if self._model is not None:
            self._arm(self._model)

    def _use_speed(self, speed: int) -> None:
        speed = speed if speed in pacing.SPEEDS else 1
        if isinstance(self._pace, pacing.Pacer):
            self._pace.speed = speed

    # -- what is kept between games ---------------------------------------------------------------------------

    def _read(self, key: str, default):
        """A setting, or ``default`` when it was never kept or kept empty.  ``self._settings`` is ``QSettings`` --
        which is not asked with ``in``: it answers ``contains`` -- or a plain mapping (the tests give one)."""
        try:
            settings = self._settings
            if isinstance(settings, QSettings):
                value = settings.value(key) if settings.contains(key) else None
            else:
                value = settings[key] if key in settings else None
        except Exception as error:                      # noqa: BLE001 - settings the system would not let us read
            LOG.warning("the setting %s could not be read: %s", key, error)
            return default
        return default if value is None or value == "" else value

    def _write(self, key: str, value) -> None:
        """Keep a setting, and write it only when it changed."""
        try:
            if str(self._read(key, "")) != str(value):
                settings = self._settings
                if isinstance(settings, QSettings):
                    settings.setValue(key, value)
                else:
                    settings[key] = value
        except Exception as error:                      # noqa: BLE001 - the game goes on without the memory
            LOG.warning("the setting %s could not be kept: %s", key, error)

    def _read_speed(self) -> int:
        try:
            return int(str(self._read(SPEED, 1)))
        except ValueError:
            return 1

    def _read_setup(self) -> dict:
        read = {}
        for key in (MODE, DIFFICULTY, HERO, IDENTITY, POOL):
            try:
                read[key] = str(self._read(key, ""))
            except Exception:                          # noqa: BLE001 - covered by _read, kept for safety
                read[key] = ""
        # the pick of heroes: off where nothing was kept, "1" a kept on (a game of the drawn heroes is laid out
        # as it always was)
        read[PICK] = str(self._read(PICK, "")) == "1"
        return read

    # -- showing a model without a game -----------------------------------------------------------------------

    def present(self, model: dict) -> None:
        """Draw one model (a sample of ``tests/shark_views/``, say) with no game behind it: nothing can be
        answered from it.  For looking at a page and for the tests."""
        self._timer.stop()
        self.choice.reset()
        self._queue = []
        if model.get("draft") is not None:
            self._stack.setCurrentWidget(self.draft)
            self._say_playing(True)
            self.draft.present(model, self.art)
            self._model = model
            return
        self._stack.setCurrentWidget(self.game)
        self._say_playing(True)
        self._draw(model)

    @guarded
    def _pick_confirmed(self, hero_id: str) -> None:
        """The key that confirms on the draft screen (``ui/draft.py``): the hero picked goes to the table."""
        self._answer({"type": "pick", "hero": str(hero_id)})

    # -- the end ----------------------------------------------------------------------------------------------

    def shutdown(self) -> None:
        """The host is closing: stop what would answer by itself.  A game in progress is not kept."""
        self._timer.stop()
        self.fx.stop()
        self.top_bar.disarm()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

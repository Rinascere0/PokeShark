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

A card of the hand can also be dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用; ``_card_dragged``): with the
left button down on a card that can be clicked, the mouse going further than a drag begins makes a copy of the card follow it.  A card
whose use names no seat to choose -- a trick that is for everybody, a card used on the person's own seat -- is let go on the middle of
the table, which is outlined meanwhile and says what letting it go does; a card that is for a seat chosen is let go on that seat's card,
which is outlined where the card can be let go and goes half-seen while the card is over it; a seat the card is over and cannot be let go
on is washed in light red and wears the sign that says no.  Let go anywhere else, the drag is given up.  Over the card of a seat the copy
stands beside that card, which is then seen whole (``copy_at``), gliding there.  What the rules of a drag are is the presenter's
(``presenter.drag_of``, ``presenter.drop_card``), the same on the web page.

What the page looks like since the user's UI review of 2026-12-11: a top bar with the game's name, the turn, the
phases of the turn as chips and the keys of the page (the log, 托管, the speed, 认输, 离开); under it, on the left, the
open table (``ui/table_view.py``: the other seats and the stage) over the console -- one bar with my card, the
region of my skills, the hint over my hand and the keys that answer --; on the right the log, which stands open on a
page at least ``LOG_FROM`` wide and is shut to a strip on a narrower one (the choice is kept, ``LOG_OPEN``), and is
wider from ``LOG_WIDE``.  A page that is only ``MINIMUM_SIZE`` has the log shut and the seats compact.

The marks of identity (2026-12-29, the user's word: 标记身份，可选自动 或 手动): in a game of identities the page has the hidden
seats' labels of role marked -- by the automatic way, with what is inferred of each seat from what was done in public
(the model's ``marks`` and each seat's ``mark``, ``presenter.RoleMarks``: made again at every model, so the marks follow what
the seats do), or by the player's own hand.  The way is chosen among the SETTINGS OF THE GAME -- a menu by the key 设置 of the line
above the table (``_settings_clicked``; the user's second word of that day: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面
切换; until then two keys of the set-up) --, may change while the game is on, and is kept (``MARKS``); it is the page's and not the
game's.  By hand the label of a seat that can be marked opens a PICKER (``ui/seat.py``: ``role_clicked``; ``ui/pick.py``): four boxes the
size of the label in a square of two by two, the word that clears the mark over the label itself, and the box chosen there sets the mark
(``set_mark``) -- the model is made again with the marks and shown; nothing moves in the game, the table does not hold the marks, and a
record does not carry them.
"""

from __future__ import annotations

import functools
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSettings, QSize, QSizeF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMenu,
                             QStackedLayout, QVBoxLayout, QWidget)

from pokeshark import pacing, presenter, records
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Refused, Table, TableSetup

from . import art
from . import fx
from . import theme as look
from .pick import Picker
from .action_bar import ActionBar, AnswerKeys
from .codex import CodexPage
from .draft import DraftPanel
from .hand import WIDE_LEAST as HAND_WIDE_LEAST
from .hand import HandView
from .panels import LogPanel, ResultOverlay, TopBar
from .seat import BenchStrip, DROP_CAN, DROP_NO, DROP_OVER, SeatPlate
from .setup_panel import SetupPanel
from .skills import SkillsPanel
from .table_view import DropWords, TableView, drop_pill, hit_words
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
MARKS = "marks"
"""How the page marks the identities it cannot see in a game of identities (2026-12-29): ``presenter.MANUAL`` where the player
chose it in the settings of a game, ``presenter.AUTO`` where nothing was kept.  The page's own, as the speed is -- not a part of the
set-up a game is laid out from."""
LOG_OPEN = "log_open"
"""Whether the player last had the log standing open or shut; nothing kept: it stands open on a page at least
``LOG_FROM`` wide and is shut to a strip on a narrower one (the user's UI review of 2026-12-11)."""
SIMPLE = "simple"
"""简易版: whether the page draws every card as paper -- the words on it, no picture of the theme (``Art.simple``,
ui/art.py).  Off where nothing was kept, as the key of the same name on the line above the table starts off."""
LOG_FROM = 1100
LOG_WIDE = 1240          # from this width the log is the wider one (``panels.LogPanel.WIDE``)
TRAY_LEAST = QSize(310, 120)
"""How much of a stage the tray needs to stand in it (``_place_tray``); a smaller one gives way to the whole table."""
DRAG_OPACITY = 0.92
"""How seen the copy of a card is that follows the mouse while the card is dragged to where it is used."""
DRAG_GLIDE_MS = 120
"""How long the copy of a dragged card takes to go from where it stood to where it stands after the mouse came over another place
(``_glide``): under the mouse, or beside the card of the seat it is over.  Nothing of it where nothing moves on the page."""
DRAG_GLIDE_TICK = 16
"""How often the clock of a glide goes round, in milliseconds."""
DRAG_GAP = 8
"""The air between the card of a seat and the copy of the dragged card that stands beside it (``docked``), in pixels."""
DRAG_EDGE = 4
"""The air the copy of a dragged card keeps to the sides of the page, in pixels."""
DRAG_HIDDEN = 0.35
"""Of the smaller of the copy of a dragged card and the card of another seat, over how much of it the two must cover for a place of the
copy to hide that seat's card (``docked``)."""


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


class Drag:
    """A card of the hand dragged to where it is used (the module says): the card; the request it is dragged for; what letting it go
    comes to by where (``presenter.drag_of``); the copy of the card that follows the mouse, and where in that copy the mouse holds it;
    and where the mouse is over now -- ``presenter.TABLE``, the id of a seat, or None.  ``SharkPage.drag`` gives it to a test."""

    __slots__ = ("card_id", "asked", "answer", "ghost", "hold", "over", "cursor", "target", "shown")

    def __init__(self, card_id: str, asked: int, answer: dict) -> None:
        self.card_id = card_id
        self.asked = asked                     # the request the drag began for: one come since makes it nothing
        self.answer = answer                   # what ``presenter.drag_of`` said of the card when the drag began
        self.ghost: QLabel | None = None       # the copy of the card that follows the mouse
        self.hold = QPoint()                   # where in the copy the mouse holds it
        self.over: str | None = None           # where the mouse is over now
        self.cursor = False                    # whether the page set the cursor of a hand that drags
        self.target = QPoint()                 # where the copy stands for the mouse as it is now (``SharkPage.copy_at``)
        self.shown: QPointF | None = None      # where the copy is painted while it glides there; None: it stands at its place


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
        self._marks = presenter.RoleMarks()
        """How the page marks the hidden identities and the marks the player set by hand in the game on the page (``marks``);
        none of the marks at the opening of a game."""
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
        self._drag: Drag | None = None        # the card of the hand dragged to where it is used (``_card_dragged``)
        self._drop_words: DropWords | None = None     # the words over the stage's outline while a dragged card is let go on the table
        self._glide_clock: QTimer | None = None       # the clock of a glide of the copy of the dragged card (``_glide``)
        self._glide_until = 0.0                       # until when (``time.monotonic``) it goes round
        self.fx = fx.Fx(self, live=lambda: isinstance(self._pace, pacing.Pacer))
        """The motion of the page (``ui/fx.py``): nothing moves where the pauses are not real."""
        self._build()
        self.setStyleSheet(look.stylesheet(self.art.family(), framed=self._framed()))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._time_is_up)
        self._use_speed(self._read_speed())
        self.top_bar.set_speed(self.speed())
        self._use_simple(self._read_simple())
        self._show_setup()

    def _build(self) -> None:
        # a QStackedLayout gives each of its pages the whole of its rectangle, so the margin around them is
        # kept by a layout of the page's own that holds the stack
        frame = QVBoxLayout(self)
        frame.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        self._stack = QStackedLayout()
        frame.addLayout(self._stack)
        # before a game: the set-up
        self.setup_panel = SetupPanel(presenter.setup_form(self._theme),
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
        my_column = QVBoxLayout()
        my_column.setContentsMargins(0, 0, 0, 0)
        my_column.setSpacing(0)
        my_column.addWidget(self.my_plate, 0, Qt.AlignVCenter)
        # the bench of the arena (擂台): the heroes that wait to mount my seat, under my card; hidden in every
        # other mode and once the bench has run out
        self.bench = BenchStrip(self.art)
        my_column.addWidget(self.bench)
        strip.addLayout(my_column, 0)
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
        self.top_bar.simple_toggled.connect(self._simple_toggled)
        self.top_bar.resign_clicked.connect(self._resign_clicked)
        self.top_bar.leave_clicked.connect(self._show_setup)
        self.hand.clicked.connect(self._card_clicked)
        self.hand.dragged.connect(self._card_dragged)
        self.hand.dropped.connect(self._card_dropped)
        self.table_view.clicked.connect(self._seat_clicked)
        self.table_view.role_clicked.connect(self._role_clicked)
        self.top_bar.settings_clicked.connect(self._settings_clicked)
        self.picker = Picker(self)                           # the picker of the marks (ui/pick.py): a window of its own while it is open
        self.picker.chosen.connect(self.set_mark)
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
        self._drag_stop()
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
        self._marks = presenter.RoleMarks(self._read_marks(), {})           # the marks of identity are the game's: none at its opening
        self._table = table
        self._after = 0
        self.choice.reset()
        self.fx.stop()
        self._drag_stop()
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
        self._drag_stop()                      # a drag is for the request the page showed: one come since ends it
        model = presenter.game_view(self._table, self._theme, after=self._after, marks=self._marks)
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
            if model["stage"]["kind"] == "draw" and previous is not None and "seats" in previous:
                # ``previous`` of the pick of heroes has no seats: the battle's first model draws with nothing
                # of a hand before to read (the fight that follows a draft drew this KeyError before)
                self._draw_phase_motion(model, previous)
            mine = next(seat for seat in model["seats"] if seat["me"])
            self.my_plate.set_seat(mine, model["identities"], model.get("marks"))
            self.bench.set_bench(mine.get("bench"), self.art)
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
        # the picker of the marks, open while the model came: placed again by the plate as it stands now, or shut where its seat
        # can be marked no more (ui/pick.py)
        if self.picker.isVisible():
            self._place_picker()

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
        if self._model is None or self._model.get("stage") is None:
            # a model of the pick of heroes (``engine/draft.py``) has no stage: nothing of it stood on one, so
            # nothing goes on from it (the battle that follows its last answer drew this KeyError before)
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

    # -- a card dragged -------------------------------------------------------------------------------------------------

    def drag(self) -> Drag | None:
        """The card of the hand being dragged to where it is used now, with what it is over; None while none is."""
        return self._drag

    @guarded
    def _card_dragged(self, card_id: str, where: QPoint) -> None:
        """The mouse went on with the left button down on the card ``card_id`` of the hand, further than a drag begins
        (``CardFace.dragged``; ``where`` in the pixels of the screen): where the card can be dragged (``presenter.drag_of``) the drag
        begins and the copy of the card follows the mouse; where it cannot, the mouse going on is nothing."""
        if self._drag is not None and self._drag.card_id != card_id:
            self._drag_stop()
        if self._drag is None:
            self._drag_start(card_id, where)
        if self._drag is not None:
            self._drag_move(where)

    def _drag_start(self, card_id: str, where: QPoint) -> None:
        """The drag of the card ``card_id`` begins where the card can be dragged: what letting it go comes to is asked of the presenter,
        a copy of the card stands under the mouse, and the seats and the stage say where it can be let go."""
        model = self._model
        if model is None or model.get("request") is None or not presenter.waits_for_person(model):
            return
        answer = presenter.drag_of(model, self.choice, card_id)
        face = self.hand.face(card_id)
        if answer is None or face is None or face.card() is None:
            return
        picture = self.fx.face_of(face.card(), face.size(), bare=True)   # the face as the hand draws it, a copy to follow the mouse
        # (``bare``: nothing behind its rounded corners, which showed light over the table until 2026-12-26)
        self._drag = Drag(card_id, model["request"]["id"], answer)
        ghost = self._drag.ghost = QLabel(self)
        ghost.setPixmap(picture)
        ghost.resize(picture.size())
        ghost.setAttribute(Qt.WA_TransparentForMouseEvents, True)      # nothing of it takes what is under the mouse
        ghost.setGraphicsEffect(QGraphicsOpacityEffect(ghost))
        ghost.graphicsEffect().setOpacity(DRAG_OPACITY)
        ghost.show()
        ghost.raise_()
        self._drag.hold = face.mapFromGlobal(where)                     # where in the card the mouse holds it
        if self._drop_words is None:
            self._drop_words = DropWords(self)
        if QApplication.overrideCursor() is None:
            QApplication.setOverrideCursor(Qt.ClosedHandCursor)
            self._drag.cursor = True
        self.hand.set_dragging(card_id)
        self._say_drag()

    def _drag_move(self, where: QPoint) -> None:
        """The mouse dragging the card is at ``where`` (the pixels of the screen): the copy follows -- under the mouse, or beside the card
        of the seat it is over (``copy_at``) --, gliding to where it stands when the place under the mouse changes, and where it is over
        is said to the seats and the stage."""
        drag = self._drag
        if drag is None or drag.ghost is None:
            return
        place = self.drag_place(where)
        at = self.copy_at(where, place)
        if place != drag.over:
            drag.over = place
            self._glide()
            self._say_drag()
        drag.target = at
        if drag.shown is None:                     # it stands where the mouse is: no glide goes
            drag.ghost.move(at)

    def copy_at(self, where: QPoint, place: str | None) -> QPoint:
        """Where the copy of the dragged card has its corner at the top left, in the pixels of the page, while the mouse is at ``where``
        (the pixels of the screen) over ``place`` (``drag_place``): under the mouse, where the mouse holds it; over the card of a seat,
        BESIDE that card, on the side of it that looks to the middle of the table (``docked``): the seat that goes half-seen, or that is
        washed in light red and wears the sign that says no, is seen whole.  (Until 2026-12-26 the copy lay over it.)  The web page has
        the same rule (``Page.copyAt`` of shark.js), for a finger too."""
        drag = self._drag
        at = self.mapFromGlobal(where) - drag.hold if drag is not None else QPoint()
        if drag is None or place is None or place == presenter.TABLE:
            return at
        plate = self._plate_of(place)
        if plate is None:
            return at
        return self.docked(plate, at, drag.ghost.size() if drag.ghost is not None else QSize())

    def docked(self, plate: SeatPlate, at: QPoint, size: QSize) -> QPoint:
        """The corner at the top left of the copy (``size``) of the dragged card put nowhere over the card of the seat ``plate`` (in the
        pixels of the page; ``at``: where the copy would stand under the mouse): beyond one of the four sides of the card -- under it,
        over it, at its right, at its left --, the one that stands inside the page, that hides the card of no other seat (``DRAG_HIDDEN``)
        and that is nearest to the middle of the stage, in that order; a side that stands out of the page is the last taken, and then
        the one that stands least out of it.  Along the side the copy follows where the mouse is, kept ``DRAG_EDGE`` inside the page."""
        stage = self.table_view.stage()
        middle = QPointF(stage.mapTo(self, QPoint(0, 0))) + QPointF(stage.width() / 2, stage.height() / 2)
        card = QRectF(QPointF(plate.mapTo(self, QPoint(0, 0))), QSizeF(plate.size()))
        others = []
        for other in (*self.table_view.plates(), self.my_plate):
            if other is not plate and other.seat() is not None:
                others.append(QRectF(QPointF(other.mapTo(self, QPoint(0, 0))), QSizeF(other.size())))
        width, height, w, h = self.width(), self.height(), size.width(), size.height()

        def inside(value: float, most: float) -> float:
            return max(DRAG_EDGE, min(most - DRAG_EDGE, value))

        def hidden(x: float, y: float, box: QRectF) -> float:
            """How much of the smaller of the copy (at (``x``, ``y``)) and the card ``box`` the two cover."""
            across, down = min(x + w, box.right()) - max(x, box.left()), min(y + h, box.bottom()) - max(y, box.top())
            if across <= 0 or down <= 0:
                return 0.0
            return across * down / min(w * h, box.width() * box.height())

        corners = [
            QPointF(inside(at.x(), width - w), card.bottom() + DRAG_GAP),        # under the card
            QPointF(inside(at.x(), width - w), card.top() - DRAG_GAP - h),       # over the card
            QPointF(card.right() + DRAG_GAP, inside(at.y(), height - h)),        # at its right
            QPointF(card.left() - DRAG_GAP - w, inside(at.y(), height - h)),     # at its left
        ]
        best, best_key = corners[0], None
        for corner in corners:
            out = max(DRAG_EDGE - corner.x(), corner.x() - (width - w - DRAG_EDGE), DRAG_EDGE - corner.y(), corner.y() - (height - h - DRAG_EDGE))
            covered = 0
            if out <= 0:
                covered = sum(1 for box in others if hidden(corner.x(), corner.y(), box) > DRAG_HIDDEN)
            key = (1 if out > 0 else 0, covered, round((corner.x() + w / 2 - middle.x()) ** 2 + (corner.y() + h / 2 - middle.y()) ** 2), out)
            less = best_key is None or key[:2] < best_key[:2] or (key[:2] == best_key[:2] and key[2:] < best_key[2:])
            if less:
                best, best_key = corner, key
        return best.toPoint()

    def _glide(self) -> None:
        """The place under the mouse changed while a card is dragged: the copy of it goes from where it is painted to where it stands for
        the mouse as it goes on (``_glide_tick``), for ``DRAG_GLIDE_MS`` -- where nothing moves on the page it goes there at once."""
        drag = self._drag
        if drag is None or drag.ghost is None or not self.fx.on():
            return
        drag.shown = QPointF(drag.ghost.pos())
        if self._glide_clock is None:
            self._glide_clock = QTimer(self)
            self._glide_clock.setInterval(DRAG_GLIDE_TICK)
            self._glide_clock.timeout.connect(self._glide_tick)
        self._glide_until = time.monotonic() + DRAG_GLIDE_MS / 1000
        if not self._glide_clock.isActive():
            self._glide_clock.start()

    def _glide_tick(self) -> None:
        """The clock of a glide goes round: the copy of the dragged card goes a good part of the way to where it stands for the mouse,
        and stands there when the glide is over (or within a pixel of it)."""
        drag = self._drag
        if drag is None or drag.ghost is None or drag.shown is None:
            self._glide_stop()
            return
        gap = QPointF(drag.target) - drag.shown
        if time.monotonic() >= self._glide_until or abs(gap.x()) < 1.0 and abs(gap.y()) < 1.0:
            self._glide_stop()
            return
        drag.shown = drag.shown + gap * 0.34
        drag.ghost.move(drag.shown.toPoint())

    def _glide_stop(self) -> None:
        """The glide is over (or there is no drag to glide): the copy stands where the mouse has it, and the clock stands still."""
        if self._glide_clock is not None:
            self._glide_clock.stop()
        if self._drag is not None:
            self._drag.shown = None
            if self._drag.ghost is not None:
                self._drag.ghost.move(self._drag.target)

    @guarded
    def _card_dropped(self, card_id: str, where: QPoint) -> None:
        """The left button came up after the card ``card_id`` was dragged (``CardFace.dropped``; ``where`` in the pixels of the screen):
        let go where the card can be used, what is chosen becomes what a click on the card and a click there would have made and the
        answer is given as a click's is (``presenter.drop_card``); anywhere else the drag is given up and nothing that was chosen
        before is touched."""
        if self._drag is None or self._drag.card_id != card_id:
            return
        self._drag_move(where)
        drag, self._drag = self._drag, None
        place, asked = drag.over, drag.asked
        self._drag_end(drag)
        answer = None
        if place is not None and self._model is not None and (self._model.get("request") or {"id": None})["id"] == asked:
            answer = presenter.drop_card(self._model, self.choice, card_id, place)
        self._clicked(answer)

    def _drag_stop(self) -> None:
        """End the drag that goes now, if one goes: the card is let go nowhere, and nothing is answered."""
        if self._drag is not None:
            drag, self._drag = self._drag, None
            self._drag_end(drag)

    def _drag_end(self, drag: Drag) -> None:
        """The drag ``drag`` is over: its copy of the card goes now, the card stands whole again, the seats and the stage say nothing of
        a drag, and the cursor is the window's again."""
        drag.over = None
        self._drag = None                                  # while it is ended no glide goes (``_glide_tick``)
        if self._glide_clock is not None:
            self._glide_clock.stop()
        drag.shown = None
        self.hand.set_dragging(None)
        self._say_drag()
        if self._drop_words is not None:
            self._drop_words.hide()
        if drag.ghost is not None:
            ghost = drag.ghost                   # gone now, not when the event loop comes: hidden and taken from the page first
            ghost.hide()
            ghost.setParent(None)
            ghost.deleteLater()
            drag.ghost = None
        if drag.cursor:
            QApplication.restoreOverrideCursor()
            drag.cursor = False

    def drag_place(self, where: QPoint) -> str | None:
        """What the mouse at ``where`` (the pixels of the screen) is over of the places a dragged card can be let go on: the id of the
        seat whose card is there, ``presenter.TABLE`` for the stage -- and the piles where they stand in it, the middle of the table --,
        else None."""
        for plate in (*self.table_view.plates(), self.my_plate):
            seat = plate.seat()
            if seat is not None and not plate.isHidden() and QRect(plate.mapToGlobal(QPoint(0, 0)), plate.size()).contains(where):
                return seat["id"]
        middle = [self.table_view.stage()]
        if self.table_view.stage().piles_inside():
            middle.append(self.table_view.piles())    # the piles stand in the stage: they are the middle of the table too
        for node in middle:
            if not node.isHidden() and QRect(node.mapToGlobal(QPoint(0, 0)), node.size()).contains(where):
                return presenter.TABLE
        return None

    def drag_point(self, place: str | None) -> QPoint:
        """Where the mouse is let go to leave a dragged card at ``place`` -- what ``drag_place`` gives --, in the pixels of the screen:
        the middle of a seat's card, or of the stage; with None, a point of the page where nothing is."""
        if place == presenter.TABLE:
            stage = self.table_view.stage()
            return stage.mapToGlobal(stage.drop_zone().center())
        if place is not None:
            plate = self._plate_of(place)
            if plate is not None:
                return plate.mapToGlobal(plate.rect().center())
        return self.mapToGlobal(QPoint(1, 1))

    def _plate_of(self, place: str) -> SeatPlate | None:
        """The card of the seat ``place`` on the page: one of the table, or my own (None where there is none)."""
        plate = self.table_view.plate(place)
        if plate is None and self.my_plate.seat() is not None and self.my_plate.seat()["id"] == place:
            plate = self.my_plate
        return plate

    def _say_drag(self) -> None:
        """Show on the seats and on the stage what the card being dragged can be let go on and where it is over now (``Drag.over``): a
        seat that takes it outlined, half-seen and lit while it is over that; a seat it is over and that does not take it washed in light
        red with the sign that says no; the stage outlined where the card can be let go on the table -- with what that does written over
        the outline, and 松开 while it is over it.  With no drag going nothing of it is shown."""
        drag = self._drag
        answer = drag.answer if drag is not None else None
        takes = {seat for seat, _ in answer["seats"]} if answer is not None else set()
        state, words = "", ""
        if answer is not None and answer["table"] is not None:
            table = answer["table"]
            if table["type"] == "choice":                  # a response prompt: the option the card answers by (打出【闪】♥J…)
                label = next((option["words"] for option in self._model["request"]["options"]
                              if option["id"] in table["ids"]), "")
            else:
                label = next((action["label"] for action in self._model["request"]["actions"]
                               if action["id"] == table["id"]), "")
            over = drag.over == presenter.TABLE
            state = DROP_OVER if over else DROP_CAN
            words = ("松开：" if over else "") + label
        self.table_view.stage().set_drop(state, words)
        self._say_drop_words(words, state == DROP_OVER)
        for plate in (*self.table_view.plates(), self.my_plate):
            seat_id = plate.seat()["id"] if plate.seat() is not None else None
            state = ""
            if answer is not None and seat_id is not None:
                if seat_id in takes:
                    state = DROP_OVER if drag.over == seat_id else DROP_CAN
                elif drag.over == seat_id:
                    state = DROP_NO
            plate.set_drop(state)

    def _say_drop_words(self, words: str, lit: bool) -> None:
        """What letting the dragged card go on the table does is written in a pill over the top of the stage's outline -- by a widget
        above the copy of the card (``DropWords``); with no words nothing stands there."""
        if self._drop_words is None:
            return
        stage = self.table_view.stage()
        pill, shown, font = drop_pill(QRectF(stage.drop_zone()), words, stage.font()) if words else (QRectF(), "", stage.font())
        if pill.isEmpty():
            self._drop_words.hide()
            return
        corner = stage.mapTo(self, QPoint(0, 0)) + pill.topLeft().toPoint()
        self._drop_words.setGeometry(QRect(corner, pill.size().toSize()))
        self._drop_words.set_words(shown, font, lit, pill.topLeft() - QPointF(pill.topLeft().toPoint()))
        self._drop_words.show()
        self._drop_words.raise_()                         # above the copy of the card (raised with it in ``_drag_start``)

    # -- the marks of identity ---------------------------------------------------------------------------------

    def marks(self) -> presenter.RoleMarks:
        """How the page marks the hidden identities of the game on it, and the marks the player set by hand."""
        return self._marks

    def _marks_shown(self) -> None:
        """The marks changed -- one set by hand or cleared, or another way chosen in the settings of the game --: the model is made
        again with them (``presenter.RoleMarks``) and put on the page again.  Nothing moves in the game, and what the page answered
        stays answered."""
        if self._table is None:
            return
        model = presenter.game_view(self._table, self._theme, after=self._after, marks=self._marks)
        self._after = model["seq"]
        self.table_view.set_seats(model)
        self._draw(model, again=True)

    @guarded
    def _settings_clicked(self) -> None:
        """The key of the settings of the game was pressed (``TopBar``): the menu of the settings opens under the key -- not under the
        mouse, nor waiting on it: it shuts by itself where the mouse presses elsewhere.  The way the identities are marked is chosen
        there (the user's word of 2026-12-29: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面切换).  Nothing where the
        game has nothing to set."""
        menu = self.settings_menu()
        if menu is None:
            return
        key = self.top_bar.btn_settings
        menu.popup(key.mapToGlobal(QPoint(0, key.height() + 4)))

    def settings_menu(self) -> QMenu | None:
        """What the settings of the game offer: the name of the setting (the model's ``marks.title``) over the ways of marking
        (``marks.ways``), a line each with the one the game marks by now checked; the note of a way is the tool tip of its line.  None
        where the game has nothing to set -- none is on, it has no marks, or it is over (``TopBar`` hides the key there too).  The lines
        are told apart by the id of their way (``data``).

        The name of the setting is a line that cannot be chosen, not a section of the menu: under a stylesheet a section of ``QMenu`` shows
        its line and not its words (seen offscreen on 2026-12-29; the head of the menu of the marks the day before never showed)."""
        model = self._model
        marks = model.get("marks") if model is not None else None
        if self._table is None or not marks or presenter.is_over(model):
            return None
        tokens = look.TOKENS
        menu = QMenu(self)
        menu.setObjectName("SettingsMenu")
        menu.setStyleSheet(
            f"QMenu {{ background: {tokens['deep']}; color: {tokens['text']}; border: 1px solid {tokens['border']};"
            f" border-radius: 8px; padding: 6px; }}"
            f"QMenu::item {{ padding: 6px 16px 6px 10px; border-radius: 4px; }}"
            f"QMenu::item:selected {{ background: {tokens['hover']}; }}"
            f"QMenu::item:disabled {{ color: {tokens['muted']}; }}"
            f"QMenu::separator {{ height: 1px; background: {tokens['border']}; margin: 4px 6px; }}"
        )
        title = menu.addAction(marks["title"])
        title.setEnabled(False)
        menu.addSeparator()
        ways = QActionGroup(menu)
        ways.setExclusive(True)
        for way in marks["ways"]:
            action = menu.addAction(way["name"])
            action.setData(way["id"])
            action.setCheckable(True)
            action.setChecked(way["id"] == marks["mode"])
            action.setToolTip(way.get("note", ""))
            action.triggered.connect(lambda _checked=False, chosen=way["id"]: self._marks_chosen(chosen))
            ways.addAction(action)
        return menu

    @guarded
    def _marks_chosen(self, way: str) -> None:
        """Another way of marking the identities was chosen in the settings of the game: it is kept for the games to come, and the game
        on the page marks by it from now -- the marks set by hand stay kept (shown by the manual way alone), so that they stand again
        where the way comes back to it."""
        way = presenter.MANUAL if way == presenter.MANUAL else presenter.AUTO
        self._write(MARKS, way)
        if way == self._marks.mode:
            return
        self._marks = presenter.RoleMarks(way, self._marks.roles)
        self._marks_shown()

    @guarded
    def _role_clicked(self, seat_id: str) -> None:
        """The label of role of the seat ``seat_id`` -- one that opens the picker -- was clicked: the picker opens with its first box
        over the label (``ui/pick.py``), and the box pressed there sets the seat's mark (``set_mark``); a press elsewhere shuts it
        with nothing chosen and goes on to what it was for -- a press on the same label again shuts it, and it stays shut; none opens
        over the end of a game."""
        choices, plate = self.mark_choices(seat_id), self.table_view.plate(seat_id)
        if self.picker.shut_by == seat_id:                 # the same press shut the picker of this seat: it stays shut
            self.picker.shut_by = None
            return
        if choices is None or plate is None:
            return
        self.picker.open_by(seat_id, plate, choices, self._table_edge())

    def _table_edge(self) -> QRect:
        """The table on the screen: the picker of the marks stays inside it on the right (the log stands beside it)."""
        return QRect(self.table_view.mapToGlobal(QPoint(0, 0)), self.table_view.size())

    def _place_picker(self) -> None:
        """A model came while the picker of the marks is open: it is placed again by the plate of its seat as the plate stands now,
        with what the seat may be marked with now -- or shut where the seat can be marked no more, or the game is over."""
        seat_id = self.picker.seat() or ""
        choices, plate = self.mark_choices(seat_id), self.table_view.plate(seat_id)
        if choices is None or plate is None or presenter.is_over(self._model):
            self.picker.shut()
            return
        self.picker.open_by(seat_id, plate, choices, self._table_edge())

    def mark_choices(self, seat_id: str) -> list[tuple[str | None, str, str, bool]] | None:
        """What the picker of the seat ``seat_id`` offers, in its order: the value (None for the word that clears the mark, which comes
        first and lies over the label), its word, the colour of its role (``""`` for none) and whether it is the one the seat is marked
        with now.  None where no picker opens: no game is on, the page does not mark by hand, or the seat cannot be marked."""
        model = self._model
        seat = next((item for item in model["seats"] if item["id"] == seat_id), None) if model is not None else None
        marks = model.get("marks") if model is not None else None
        if seat is None or not marks or marks["mode"] != presenter.MANUAL or not seat.get("markable") or presenter.is_over(model):
            return None
        current = seat["mark"]["role"] if seat.get("mark") and seat["mark"]["how"] == presenter.MANUAL else None
        return [(None, marks.get("none") or presenter.NONE, "", current is None)] + [
            (role["role"], role["name"], role.get("colour", ""), role["role"] == current) for role in marks["roles"]]

    def set_mark(self, seat_id: str, role_id: str | None) -> None:
        """Mark the seat ``seat_id`` by hand with the role ``role_id`` -- or clear its mark where ``role_id`` is None -- and show it
        (``_marks_shown``).  Nothing moves in the game, and what the page answered stays answered.  A seat that cannot be marked takes
        no mark: the presenter shows none there."""
        if self._table is None or self._model is None or self._marks.mode != presenter.MANUAL:
            return
        roles = dict(self._marks.roles)
        if role_id is None:
            roles.pop(seat_id, None)
        else:
            roles[seat_id] = role_id
        self._marks = presenter.RoleMarks(self._marks.mode, roles)
        self._marks_shown()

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

    @guarded
    def _simple_toggled(self, on: bool) -> None:
        """The key 简易: from now on every card of the page is drawn as paper, the words on it alone.  What is on the
        page is drawn again -- the cards through ``_draw``, the option keys' pictures with them --, and the choice is
        kept for the games to come."""
        self._use_simple(on)
        self._write(SIMPLE, "1" if on else "0")
        if self._model is not None:
            self._draw(self._model, again=True)
            for widget in self.game.findChildren(QWidget):
                widget.update()               # the cards of the stage, of the piles and of the plates draw as paper too

    def _use_simple(self, on: bool) -> None:
        self.art.simple = bool(on)
        self.top_bar.set_simple(bool(on))

    def _read_simple(self) -> bool:
        return str(self._read(SIMPLE, "")) == "1"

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
        return read

    def _read_marks(self) -> str:
        """How the identities were marked in the game before: ``presenter.MANUAL`` where that was kept, else ``presenter.AUTO``."""
        return presenter.MANUAL if str(self._read(MARKS, "")) == presenter.MANUAL else presenter.AUTO

    # -- showing a model without a game -----------------------------------------------------------------------

    def present(self, model: dict) -> None:
        """Draw one model (a sample of ``tests/shark_views/``, say) with no game behind it: nothing can be
        answered from it.  For looking at a page and for the tests."""
        self._timer.stop()
        self.choice.reset()
        self._queue = []
        self._drag_stop()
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
        self._drag_stop()
        self.top_bar.disarm()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

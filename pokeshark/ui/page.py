"""The page: one control that is the whole game -- the set-up before it, the table during it, the end after it.

It runs in two places and is the same control in both: in a window of its own (``run.py`` at the root of the
repository) and on a page of the lobby of Pokemon Battle Env (``embedded=True``: the head of that page names
it).  The stylesheet is set on the control and never on the application.

Nothing here runs in a thread.  A ``QTimer`` drives the table: a pause is held as long as ``pacing`` says and is
then acknowledged, a spectator's page goes on by itself, and with 托管 on the computer answers for the player
after a moment.  Every answer is one call on the thread of the window (a decision takes under a millisecond).
"""

from __future__ import annotations

import functools
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from PyQt5.QtCore import QSettings, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QHBoxLayout, QStackedLayout, QVBoxLayout, QWidget

from pokeshark import pacing, presenter, records
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Refused, Table, TableSetup

from . import theme as look
from .action_bar import ActionBar
from .hand import HandView
from .panels import LogPanel, ResultOverlay, TopBar
from .seat import SeatPlate
from .setup_panel import SetupPanel
from .table_view import TableView

LOG = logging.getLogger("pokeshark.ui")
SETTINGS = ("PokeShark", "settings")
"""Where what was played last time is kept: the speed, the mode, the difficulty, the hero, the role."""
MINIMUM_SIZE = (900, 560)
"""The least size of the page: under it the host scrolls.  The main area of the lobby, under the head of its page, is
1062 × 584 in a window of 1366 × 768 -- where the page then fits whole -- and 720 × 456 in the least window."""
MARGIN = 12
"""The room between the edge of the page and whatever it shows."""
SPEED, MODE, DIFFICULTY, HERO, IDENTITY = "speed", "mode", "difficulty", "hero", "identity"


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


class SharkPage(QWidget):
    """The game as one control.

    ``settings`` is where the choice of the set-up and the speed is kept, a mapping (``QSettings`` by default);
    ``data_dir`` is where the records of the games go (``saves/`` of the repository by default); ``embedded``
    says that the page is on a page of the lobby (no title of its own); ``pace`` is how long a pause is held
    (``pacing.Pacer``, whose speed the page sets; tests give a shorter one).

    ``game_ended`` carries the record of a game that ended; ``leave`` says that the player asked to go back to
    where the page was opened from.  ``shutdown`` stops everything when the host closes.
    """

    game_ended = pyqtSignal(dict)
    leave = pyqtSignal()

    MINIMUM_SIZE = MINIMUM_SIZE

    def __init__(self, parent=None, *, settings: Mapping | None = None, data_dir=None, embedded: bool = False,
                 words: presenter.Theme | None = None, pace: Callable | None = None) -> None:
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
        self._selected: str | None = None    # the card of the hand chosen in the play phase
        self._last_setup: dict | None = None
        self._build()
        self.setStyleSheet(look.stylesheet())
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
        centre.addWidget(self.table_view, 1)
        strip = QHBoxLayout()
        strip.setSpacing(10)
        self.my_plate = SeatPlate()
        strip.addWidget(self.my_plate, 0, Qt.AlignTop)
        self.hand = HandView()
        strip.addWidget(self.hand, 1)
        centre.addLayout(strip)
        body.addLayout(centre, 1)
        self.log = LogPanel()
        body.addWidget(self.log)
        column.addLayout(body, 1)
        self.action_bar = ActionBar()
        column.addWidget(self.action_bar)
        self._stack.addWidget(self.game)
        # the end of a game, over all of it
        self.overlay = ResultOverlay(self)

        self.setup_panel.start_clicked.connect(self._start)
        self.setup_panel.leave_clicked.connect(self.leave)
        self.top_bar.speed_chosen.connect(self._speed_chosen)
        self.top_bar.auto_toggled.connect(self._auto_toggled)
        self.top_bar.resign_clicked.connect(self._resign_clicked)
        self.top_bar.leave_clicked.connect(self._show_setup)
        self.hand.clicked.connect(self._card_clicked)
        self.action_bar.option_clicked.connect(self._option_clicked)
        self.action_bar.ok_clicked.connect(self._ok_clicked)
        self.action_bar.cancel_clicked.connect(self._cancel_clicked)
        self.action_bar.end_clicked.connect(self._end_clicked)
        self.action_bar.skip_clicked.connect(self._skip_clicked)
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

    def speed(self) -> int:
        return self._pace.speed if isinstance(self._pace, pacing.Pacer) else 1

    def waiting(self) -> int:
        """How many milliseconds are left before the timer answers by itself; 0 when nothing is waited for."""
        return self._timer.remainingTime() if self._timer.isActive() else 0

    def resizeEvent(self, _event) -> None:
        self.overlay.resize(self.size())
        self.top_bar.lbl_mode.setVisible(self.width() >= 1040)
        self.my_plate.set_compact(self.width() < 1040)

    def paintEvent(self, _event) -> None:
        """The page paints its own background: in a window of its own nothing dark lies under it, and a plain
        widget with a stylesheet paints none."""
        QPainter(self).fillRect(self.rect(), QColor(look.TOKENS["background"]))

    # -- the set-up -------------------------------------------------------------------------------------------

    @guarded
    def _show_setup(self) -> None:
        """Back to the set-up.  A game that is not over is dropped, and not kept as a record."""
        self._timer.stop()
        self.top_bar.disarm()
        self.top_bar.btn_auto.setChecked(False)
        self._table = self._model = None
        self.overlay.hide()
        self.setup_panel.set_stats(self._stats())
        self._stack.setCurrentWidget(self.setup_panel)

    def _stats(self) -> dict | None:
        try:
            return records.summary(self._data_dir)
        except OSError as error:
            LOG.warning("the records in %s could not be read: %s", self._data_dir, error)
            return None

    @guarded
    def _start(self, chosen: Mapping[str, Any]) -> None:
        seed = chosen.get("seed")
        try:
            setup = TableSetup(mode=str(chosen["mode"]), difficulty=str(chosen["difficulty"]),
                               hero=chosen.get("hero") or None, identity=chosen.get("identity") or None,
                               seed=int(seed) if seed else None)
            table = Table(setup, presentation=True, pace=self._pace)
        except ValueError as error:
            self.setup_panel.warn(f"这样开不了一局：{error}")
            return
        self.setup_panel.warn("")
        self._last_setup = dict(chosen, seed=None)     # 再来一局: the same, another game
        for key in (MODE, DIFFICULTY, HERO, IDENTITY):
            self._write(key, chosen.get(key, ""))
        self._table = table
        self._after = 0
        self._selected = None
        self.log.clear()
        self.overlay.hide()
        self._stack.setCurrentWidget(self.game)
        self._take(table.start())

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
        self._arm(model)
        if model["result"] is not None:
            self._ended(model)

    def _draw(self, model: dict) -> None:
        """Put a model on every piece of the page."""
        self._model = model
        request = model["request"]
        playing = request is not None and request["kind"] == PLAY
        if not playing:
            self._selected = None
        self.top_bar.set_model(model)
        self.table_view.set_model(model)
        mine = next(seat for seat in model["seats"] if seat["me"])
        self.my_plate.set_seat(mine, model["identities"])
        if model["stage"]["damage"] and HUMAN in model["stage"]["targets"]:
            self.my_plate.hit(model["stage"]["text"])
        self.hand.set_hand(model["hand"], self._hand_mode(model), self._selected)
        self.log.add_lines(model["log"])
        self.action_bar.show_request(model)
        if playing and self._selected is not None:
            self.action_bar.show_actions(self._actions_of(model, self._selected))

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

    def _answer(self, answer: Mapping[str, Any]) -> bool:
        """Give the table an answer; False (and a note on the page) when the table refuses it."""
        table = self._table
        if table is None or table.pending is None:
            return False
        try:
            transition = table.step(table.pending.id, answer, seat=HUMAN)
        except Refused as error:
            LOG.info("an answer was refused: %s", error)
            self.action_bar.note(f"这一步不行：{error.detail or error.reason}")
            return False
        self._take(transition)
        return True

    @staticmethod
    def _hand_mode(model: dict) -> str:
        request = model["request"]
        if request is None:
            return "idle"
        return {PLAY: "play", PROMPT: "prompt"}.get(request["kind"], "idle")

    @staticmethod
    def _actions_of(model: dict, card_id: str) -> list[dict]:
        """In the play phase: what can be done with the card ``card_id`` of the hand."""
        found = []
        for action in model["request"]["actions"]:
            used = ([action["card"]] if action["card"] else []) + list(action["cost"])
            if card_id in [card["id"] for card in used]:
                found.append(action)
        return found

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
        model = self._model
        if model is None or not presenter.waits_for_person(model):
            return
        if model["request"]["kind"] == PLAY:
            self._selected = None if self._selected == card_id else card_id
            self.hand.set_hand(model["hand"], "play", self._selected)
            if self._selected is None:
                self.action_bar.show_request(model)
            else:
                self.action_bar.show_actions(self._actions_of(model, card_id))
        else:
            card = next((card for card in model["hand"] if card["id"] == card_id), None)
            if card is not None and card["option"]:
                self._choose(card["option"])

    @guarded
    def _option_clicked(self, option_id: str) -> None:
        model = self._model
        if model is None or not presenter.waits_for_person(model):
            return
        if model["request"]["kind"] == PLAY:
            self._answer({"type": "action", "id": option_id})
        else:
            self._choose(option_id)

    def _choose(self, option_id: str) -> None:
        """A prompt: one of its options.  A prompt that takes one answer is answered at once; one that takes
        several keeps the options that are down until 确定."""
        if self._model["request"]["max"] > 1:
            self.action_bar.toggle(option_id)
        else:
            self._answer({"type": "choice", "ids": [option_id]})

    @guarded
    def _ok_clicked(self) -> None:
        ids = self.action_bar.chosen()
        if ids and self._model is not None and self._model["request"]["kind"] == PROMPT:
            self._answer({"type": "choice", "ids": ids})

    @guarded
    def _cancel_clicked(self) -> None:
        if self._model is not None:
            self._selected = None
            self._draw(dict(self._model, log=[]))      # the same model again: its lines are in the log already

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
        for key in (MODE, DIFFICULTY, HERO, IDENTITY):
            try:
                read[key] = str(self._read(key, ""))
            except Exception:                          # noqa: BLE001 - covered by _read, kept for safety
                read[key] = ""
        return read

    # -- showing a model without a game -----------------------------------------------------------------------

    def present(self, model: dict) -> None:
        """Draw one model (a sample of ``tests/shark_views/``, say) with no game behind it: nothing can be
        answered from it.  For looking at a page and for the tests."""
        self._timer.stop()
        self._stack.setCurrentWidget(self.game)
        self._draw(model)

    # -- the end ----------------------------------------------------------------------------------------------

    def shutdown(self) -> None:
        """The host is closing: stop what would answer by itself.  A game in progress is not kept."""
        self._timer.stop()
        self.top_bar.disarm()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

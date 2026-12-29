"""The three pieces around the table: the line above it, the log beside it and the end of a game over it."""

from __future__ import annotations

from collections import deque
from html import escape

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                             QVBoxLayout, QWidget)

from pokeshark import pacing, presenter

from . import theme

RESIGN = "认输"
LEAVE = "离开"
SETTINGS = "设置"
SETTINGS_TIP = "这一局的设置"
SIMPLE_TIP = "简易版：牌面不画图，只写字；点一下换回来"
"""What the key 简易 says when the mouse rests on it.  The web page's key says the same (``TIPS.simple`` of shark.js,
and the tests of the two pages hold them together)."""
TOP = 44                 # the height of the line above the table
WIDE_BAR = 1080
"""A line above the table at least this wide shows the six phases of a turn as chips; a narrower one names the phase
in its words only."""
LOG_TITLE = "对战记录"
BATTLE, EVERYTHING = "战斗", "全部"
"""The two levels of the log (the user's UI review of 2026-12-11): the battle -- cards played, damage, healing,
equipment, skills --, and everything the rules say.  The rules have no third, more detailed level to show."""
LINE_COLOURS = {"damage": "danger", "heal": "success", "skill": "skill", "judgement": "judgement", "use": "target",
                "response": "target", "equip": "accent", "discard": "muted", "turn": "turn", "result": "accent",
                "target": "muted", "chain": "muted", "system": "muted"}
"""The colour of a line of the log by its kind (``presenter.log_kind``); a line of another kind is in the colour of
the page's words."""
STRONG = ("damage", "heal", "skill")
DONE = "\u2713"
"""What stands before a phase the turn has been through on its chip: a mark that says it is done."""
"""The kinds of lines written bold."""


class Field(QWidget):
    """The zone that stands over the whole table while the environment pack is on (万象天境, 2026-12-23), on the line
    above the table between whose turn it is and the keys: a tile for each of its slots (``table["field"]`` of the model:
    the weather, the terrain) -- as a chip of a seat is, in the colour of the environment cards: the name of what stands
    there and how many turns it has left --, or the word of the slot dim where nothing does.  The mouse resting on a tile
    says what the environment does and who set it (``tip`` of the model).  A game laid out without the pack has no such
    zone and shows none of it.  (``.sk-field`` of shark.css draws the same.)"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._tiles: list[QLabel] = []
        self._shown: list[dict] = []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.hide()

    def set_field(self, tiles) -> None:
        """``tiles`` is ``table["field"]`` of the model (the weather, then the terrain), or nothing where the model has no
        such key (a game laid out without the pack)."""
        self._shown = [dict(tile) for tile in (tiles or ())]
        while len(self._tiles) < len(self._shown):
            tile = QLabel()
            self.layout().addWidget(tile)
            self._tiles.append(tile)
        for index, label in enumerate(self._tiles):
            if index >= len(self._shown):
                label.hide()
                continue
            tile = self._shown[index]
            look = "FieldTile" if tile["kind"] is not None else "FieldEmpty"
            if label.objectName() != look:
                label.setObjectName(look)
                label.style().unpolish(label)
                label.style().polish(label)
            label.setText(self._written(tile))
            label.setToolTip(tile["tip"])
            label.show()
        self.setVisible(bool(self._shown))

    def tiles(self) -> list[dict]:
        """What the tiles say, from the left: the ``id`` of the slot, ``words`` as a tile writes them in plain text
        (``雪景 2回合``; the word of the slot where nothing stands), ``on`` (whether an environment stands there), the
        ``name`` and the ``turns`` apart as the web's reading carries them, ``slot`` the word of the slot and ``tip``
        (``reading.top.field`` of shark.js says the same; the tests compare them)."""
        return [{"id": tile["id"], "words": self._words(tile), "on": tile["kind"] is not None,
                 "name": tile["name"], "turns": tile["turns"], "slot": tile["slot_name"], "tip": tile["tip"]}
                for tile in self._shown]

    @staticmethod
    def _words(tile: dict) -> str:
        return tile["slot_name"] if tile["kind"] is None else f"{tile['name']} {tile['turns']}回合"

    def _written(self, tile: dict) -> str:
        """What a tile writes: its plain words (``_words``), the count of the turns smaller and not bold."""
        if tile["kind"] is None:
            return escape(tile["slot_name"])
        return (f"<b>{escape(tile['name'])}</b>"
                f"<span style=\"font-size:10px;font-weight:400\"> {tile['turns']}回合</span>")


class TopBar(QFrame):
    """The line above the table, in three parts: at the left what is played; in the middle whose turn it is and
    which phase of it (``第 N 回合``, the phases of a turn as chips -- the one the game is in golden, those before it
    dim -- and the seat whose turn it is), then the zone over the whole table while the environment pack is on
    (``Field``); at the right the controls that hold for the whole game.  Resigning and leaving are asked for twice:
    the first click arms the button for three seconds."""

    HEIGHT = TOP
    ARM_FOR = 3000

    log_toggled = pyqtSignal(bool)
    auto_toggled = pyqtSignal(bool)
    speed_chosen = pyqtSignal(int)
    settings_clicked = pyqtSignal()
    simple_toggled = pyqtSignal(bool)
    resign_clicked = pyqtSignal()
    leave_clicked = pyqtSignal()
    """``settings_clicked``: the key of the settings of the game was pressed; the page opens its menu by the key (``SharkPage._settings_clicked``)."""

    def __init__(self, embedded: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(TOP)
        self._armed: QPushButton | None = None
        self._setting = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.disarm)
        self._phases: list[QLabel] = []
        self._model: dict | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(8)
        self.lbl_title = QLabel("PokeShark")
        self.lbl_title.setObjectName("Title")
        self.lbl_mode = QLabel()
        self.lbl_mode.setObjectName("Hint")
        self.lbl_turn = QLabel()
        self.lbl_turn.setObjectName("Turn")
        self.lbl_who = QLabel()
        self.lbl_who.setObjectName("Context")
        self.phases = QWidget(self)
        self.phases.setObjectName("Phases")         # a pill of their own (the UI kit: ``.phases``)
        chips = QHBoxLayout(self.phases)
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(4)
        for widget in (self.lbl_title, self.lbl_mode):
            row.addWidget(widget)
        # on a page of the lobby the head of the page names it.  Said only once the label has its parent (the layout
        # gives it one): shown before that, a widget is a window of its own for a moment and takes the focus
        self.lbl_title.setVisible(not embedded)
        row.addStretch(1)
        for widget in (self.lbl_turn, self.phases, self.lbl_who):
            row.addWidget(widget)
        self.field = Field(self)
        row.addWidget(self.field)
        row.addStretch(1)
        self.btn_log = QPushButton("战报")
        self.btn_log.setObjectName("Log")
        self.btn_log.setCheckable(True)
        self.btn_log.setChecked(True)
        self.btn_log.setToolTip("收起或展开右边的对战记录")
        self.btn_log.toggled.connect(self._log_key)
        row.addWidget(self.btn_log)
        self.btn_auto = QPushButton("托管")
        self.btn_auto.setCheckable(True)
        self.btn_auto.setToolTip("让电脑替你出牌，直到你再点一次")
        row.addWidget(self.btn_auto)
        # one key for the speed, not three (2026-12-18, the user's word: 1x/2x/4x 可以直接用一个按钮): it says
        # the speed the page has now, and a click goes on to the next of ``pacing.SPEEDS`` -- 1x, 2x, 4x, 1x
        self._speed = 1
        self.btn_speed = QPushButton("1×")
        self.btn_speed.setObjectName("Speed")
        self.btn_speed.setToolTip(self._speed_tip(1))
        self.btn_speed.clicked.connect(self._speed_clicked)
        row.addWidget(self.btn_speed)
        # the settings of the game (2026-12-29, the user's word: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面切换):
        # a key before those of danger, shown where the game has something to set -- its ``marks``: an identity game --, opening the
        # menu of the page by the key.  Born hidden
        self.btn_settings = QPushButton(SETTINGS)
        self.btn_settings.setToolTip(SETTINGS_TIP)
        self.btn_settings.setHidden(True)
        row.addWidget(self.btn_settings)
        # 简易版 (2026-12-29, the user's word: 牌面不显示绘画，只有牌名的字): one key that holds for the whole game, as
        # the speed's is.  On, every card of the page is drawn as paper -- the words on it, no picture of the theme
        # (``Art.simple``, ui/art.py) --; the portraits of the heroes, the table and the back of a card stay as they are
        self.btn_simple = QPushButton("简易")
        self.btn_simple.setCheckable(True)
        self.btn_simple.setToolTip(SIMPLE_TIP)
        self.btn_simple.toggled.connect(self._simple_key)
        row.addWidget(self.btn_simple)
        self.btn_resign = QPushButton(RESIGN)
        self.btn_resign.setObjectName("Danger")
        self.btn_resign.setToolTip("认输：这一局按你输了记")
        self.btn_leave = QPushButton(LEAVE)
        self.btn_leave.setToolTip("离开这一局；没有打完的一局不记录")
        row.addWidget(self.btn_resign)
        row.addWidget(self.btn_leave)
        self.btn_auto.toggled.connect(self.auto_toggled)
        self.btn_settings.clicked.connect(lambda: self.settings_clicked.emit())
        self.btn_resign.clicked.connect(lambda: self._two_step(self.btn_resign, self.resign_clicked))
        self.btn_leave.clicked.connect(lambda: self._two_step(self.btn_leave, self.leave_clicked))
        self.set_speed(1)
        self._fit()

    def _speed_tip(self, speed: int) -> str:
        after = self._after(speed)
        return f"速度 {speed}×：每个动作停多久再往下走；点一下换成 {after}×" if after != speed else \
            f"速度 {speed}×：每个动作停多久再往下走"

    @staticmethod
    def _after(speed: int) -> int:
        speeds = list(pacing.SPEEDS)
        return speeds[(speeds.index(speed) + 1) % len(speeds)] if speed in speeds else speeds[0]

    def speed(self) -> int:
        return self._speed

    def set_speed(self, speed: int) -> None:
        """Mark the key with ``speed`` without telling anyone."""
        self._setting = True
        self._speed = speed
        self.btn_speed.setText(f"{speed}×")
        self.btn_speed.setToolTip(self._speed_tip(speed))
        self._setting = False

    def set_log_open(self, open_: bool) -> None:
        """Mark the key of the log by whether the log stands open, without telling anyone."""
        self._setting = True
        self.btn_log.setChecked(bool(open_))
        self._setting = False

    def simple(self) -> bool:
        """Whether the page draws every card 简易 (the key says so)."""
        return self.btn_simple.isChecked()

    def set_simple(self, on: bool) -> None:
        """Mark the key 简易 by whether the page draws every card as paper, without telling anyone."""
        self._setting = True
        self.btn_simple.setChecked(bool(on))
        self._setting = False

    def _simple_key(self, on: bool) -> None:
        if not self._setting:
            self.simple_toggled.emit(bool(on))

    def _log_key(self, on: bool) -> None:
        if not self._setting:
            self.log_toggled.emit(bool(on))

    def _speed_clicked(self) -> None:
        if self._setting:
            return
        speed = self._after(self._speed)
        # the key says the new speed at once: the page is told, and marks it too (``set_speed``); were it to refuse
        # -- it does not -- the key would say what is not
        self._setting = True
        self._speed = speed
        self.btn_speed.setText(f"{speed}×")
        self.btn_speed.setToolTip(self._speed_tip(speed))
        self._setting = False
        self.speed_chosen.emit(speed)

    def armed(self) -> str:
        """The button that waits for its second click: ``"认输"``, ``"离开"`` or nothing."""
        return self._armed.text() if self._armed is not None else ""

    def _two_step(self, button: QPushButton, signal) -> None:
        if self._armed is button:
            self.disarm()
            signal.emit()
        elif button.isEnabled():
            self.disarm()
            self._armed = button
            button.setText("确认" + (RESIGN if button is self.btn_resign else LEAVE))
            self._timer.start(self.ARM_FOR)

    def disarm(self) -> None:
        """The button that waited for its second click goes back to what it was."""
        button, self._armed = self._armed, None
        self._timer.stop()
        if button is not None:
            button.setText(RESIGN if button is self.btn_resign else LEAVE)

    def phase_chips(self) -> list[str]:
        """The words on the chips of the phases, in the order of a turn (empty before the first model): the name of each
        phase as its chip writes it, without the mark that says it is done."""
        return [chip.text().lstrip(DONE) for chip in self._phases]

    def phase_shown(self) -> bool:
        """Whether the chips of the phases are on the line (a narrow one has only the phase in words)."""
        return not self.phases.isHidden()

    def set_model(self, model: dict) -> None:
        over = presenter.is_over(model)
        watching = presenter.spectating(model)
        mine = next(seat for seat in model["seats"] if seat["me"])
        self._model = model
        self.lbl_mode.setText(f"{model['mode_name']}　{model['difficulty_name']}")
        if over:
            self.lbl_who.setText("")
        else:
            self.lbl_who.setText(model["current_name"])
        self._show_phases(model)
        self.field.set_field(model["table"].get("field"))
        self.btn_auto.setEnabled(mine["alive"] and not over)
        self.btn_resign.setEnabled(not over and not watching)
        # the key of the settings stands where the game has something to set and is not over
        self.btn_settings.setHidden(model.get("marks") is None or over)
        if over or watching:
            self.disarm()

    def field_tiles(self) -> list[dict]:
        """What the zone over the whole table says (``Field.tiles``): nothing in a game laid out without the environment
        pack."""
        return self.field.tiles()

    def _show_phases(self, model: dict) -> None:
        """The words of the turn and the chips of its phases: one for each phase in the order of a turn (the theme's,
        ``model["phases"]``), the one the game is in golden and those before it dim."""
        phases = model.get("phases") or []
        while len(self._phases) < len(phases):
            chip = QLabel()
            chip.setAlignment(Qt.AlignCenter)
            self.phases.layout().addWidget(chip)
            self._phases.append(chip)
        for chip in self._phases[len(phases):]:
            chip.hide()
        at = next((index for index, phase in enumerate(phases) if phase["id"] == model["phase"]), -1)
        over = presenter.is_over(model)
        for index, (chip, phase) in enumerate(zip(self._phases, phases)):
            word = phase["name"][:2] if len(phase["name"]) >= 4 else phase["name"]
            done = 0 <= index < at and not over          # a phase the turn has been through: a mark says it is done
            chip.setText(DONE + word if done else word)
            chip.setToolTip(phase["name"])
            look = "PhaseOn" if index == at and at >= 0 and not over else ("PhaseDone" if done else "Phase")
            if chip.objectName() != look:
                chip.setObjectName(look)
                chip.style().unpolish(chip)
                chip.style().polish(chip)
            chip.show()
        self._fit()

    def _fit(self) -> None:
        """A narrow line has no room for the chips of the phases: the phase stands in the words of the turn then."""
        wide = self.width() >= WIDE_BAR
        self.phases.setVisible(wide and bool(self._phases))
        self.lbl_mode.setVisible(self.width() >= 1040)
        if self._model is not None:
            over = presenter.is_over(self._model)
            words = "对局结束" if over else f"第 {self._model['turn']} 回合"
            self.lbl_turn.setText(words if wide or over else words + f"　{self._model['phase_name']}")

    def resizeEvent(self, _event) -> None:
        self._fit()


class LogPanel(QFrame):
    """The log of the game as my seat may read it, by turns: a head over the lines of each (``第 N 回合`` and whose
    it was), the lines coloured by their kind (``presenter.log_kind``) and a line only I was told golden.  Two levels
    are shown by two keys: the battle, and everything.  The whole of it stands open beside the table or is shut to a
    narrow strip with one key to open it (``set_open``); the page says which (``ui/page.py``)."""

    WIDTH = 224
    WIDE = 260                 # on a page 1240 wide or more
    SHUT = 34                  # shut: a strip with the key that opens it
    KEEP = 1500
    LEVELS = (BATTLE, EVERYTHING)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("LogPanel")
        self._lines: deque[dict] = deque()
        self._level = 1
        self._shown_turn: int | None = None      # the turn whose head was written last
        self._open = True
        self._wide = False
        self.setFixedWidth(self.WIDTH)
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 6, 8, 6)
        box.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(4)
        self.lbl_title = QLabel(LOG_TITLE)
        self.lbl_title.setObjectName("LogTitle")        # the kit: the log's name in 16 px, in the colour of the page's words
        self.btn_battle = QPushButton(BATTLE)
        self.btn_all = QPushButton(EVERYTHING)
        self._levels = QButtonGroup(self)
        self._levels.setExclusive(True)
        for index, button in enumerate((self.btn_battle, self.btn_all)):
            button.setObjectName("Level")
            button.setCheckable(True)
            button.setToolTip("只列出出牌、伤害、回复、装备和技能" if index == 0 else "列出规则说的每一句")
            self._levels.addButton(button, index)
        self._levels.buttonClicked[QAbstractButton].connect(lambda button: self.set_level(self._levels.id(button)))
        self.btn_shut = QPushButton("»")
        self.btn_shut.setObjectName("Shut")
        self.btn_shut.setToolTip("收起对战记录（顶栏的「战报」再展开）")
        self.btn_shut.clicked.connect(self._shut)
        head.addWidget(self.lbl_title)
        head.addStretch(1)
        head.addWidget(self.btn_battle)
        head.addWidget(self.btn_all)
        head.addWidget(self.btn_shut)
        self.view = QTextBrowser()
        self.view.setObjectName("Log")
        self.view.setReadOnly(True)
        self.view.setOpenLinks(False)
        self.view.setLineWrapMode(QTextBrowser.WidgetWidth)
        self.btn_open = QPushButton("«")
        self.btn_open.setObjectName("Shut")
        self.btn_open.setToolTip("展开对战记录")
        self.btn_open.clicked.connect(self._unfold)
        self.btn_open.hide()
        box.addLayout(head)
        box.addWidget(self.view, 1)
        box.addWidget(self.btn_open, 0, Qt.AlignTop)
        self.btn_all.setChecked(True)
        self._strip(False)

    # -- what is shown ----------------------------------------------------------------------------------------

    def is_open(self) -> bool:
        """Whether the log stands open (False: it is shut to the strip with the key that opens it)."""
        return self._open

    def set_open(self, open_: bool) -> None:
        """Open the log, or shut it to a strip; the key of the top bar is told only by the page."""
        if bool(open_) != self._open:
            self._strip(bool(open_))

    def set_wide(self, wide: bool) -> None:
        """Whether the page is wide enough for the log to be ``WIDE`` rather than ``WIDTH``."""
        if bool(wide) != self._wide:
            self._wide = bool(wide)
            if self._open:
                self.setFixedWidth(self.WIDE if wide else self.WIDTH)

    def _shut(self) -> None:
        self._strip(False)

    def _unfold(self) -> None:
        self._strip(True)

    def _strip(self, open_: bool) -> None:
        self._open = open_
        self.lbl_title.setVisible(open_)
        self.btn_battle.setVisible(open_)
        self.btn_all.setVisible(open_)
        self.btn_shut.setVisible(open_)
        self.view.setVisible(open_)
        self.btn_open.setVisible(not open_)
        self.setFixedWidth((self.WIDE if self._wide else self.WIDTH) if open_ else self.SHUT)

    def level(self) -> int:
        """The level shown: 0 the battle, 1 everything."""
        return self._level

    def set_level(self, level: int) -> None:
        """Show the level ``level`` (0 the battle, 1 everything); the key of it is marked without telling anyone."""
        level = 1 if level else 0
        self._levels.button(level).setChecked(True)
        if level != self._level:
            self._level = level
            self._write_all()

    def shown(self, line: dict) -> bool:
        """Whether ``line`` is a line of the log shown at the level shown now (the line that opens a turn is never
        one: it is in the head of the turn)."""
        return line.get("kind") != "turn" and (self._level == 1 or not line.get("level", 1))

    def add_lines(self, lines: list[dict]) -> None:
        if not lines:
            return
        self._lines.extend(lines)
        if len(self._lines) > self.KEEP:               # the oldest go, and the whole text is written again
            for _ in range(len(self._lines) - self.KEEP):
                self._lines.popleft()
            self._write_all()
            return
        for block in self._blocks_of(lines):
            self.view.append(block)
        self.view.moveCursor(QTextCursor.End)

    def _write_all(self) -> None:
        """Write the whole log again (after the level changed, or the oldest lines were dropped)."""
        self._shown_turn = None
        self.view.setHtml("".join(self._blocks_of(list(self._lines))))
        self.view.moveCursor(QTextCursor.End)

    def _blocks_of(self, lines: list[dict]) -> list[str]:
        """The blocks of the lines of ``lines`` that are shown at the level shown now, each turn under its head.  The
        line that opens a turn (``kind`` ``turn``) is never a line of its own: it says whose turn it was."""
        made = []
        for line in lines:
            if line.get("kind") == "turn" or (self._level == 0 and line.get("level", 1)):
                continue
            if line["turn"] != self._shown_turn:
                whose = next((other.get("owner") for other in reversed(self._lines)
                              if other["turn"] == line["turn"] and other.get("owner")), "")
                made.append(_head(line["turn"], whose, first=self._shown_turn is None))
                self._shown_turn = line["turn"]
            made.append(_block(line))
        return made

    def resizeEvent(self, _event) -> None:
        super().resizeEvent(_event)
        if self._open:
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.maximum())          # the log is read from its end: it stays there through a resize

    def count(self) -> int:
        """How many lines of the log are shown at the level shown now (the heads of the turns are not lines)."""
        return sum(1 for line in self._lines if self.shown(line))

    def text(self) -> str:
        return self.view.toPlainText()

    def clear(self) -> None:
        self._lines.clear()
        self._shown_turn = None
        self.view.clear()


class ResultOverlay(QFrame):
    """The end of the game, laid over the table: whether I won, which side did, and what to do next."""

    again_clicked = pyqtSignal()
    back_clicked = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Overlay")
        box = QVBoxLayout(self)
        box.setContentsMargins(40, 40, 40, 40)
        box.setSpacing(12)
        box.addStretch(1)
        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("Headline")
        self.lbl_text = QLabel()
        self.lbl_text.setObjectName("Verdict")
        self.lbl_text.setWordWrap(True)
        self.lbl_facts = QLabel()
        self.lbl_facts.setObjectName("Hint")
        for widget in (self.lbl_title, self.lbl_text, self.lbl_facts):
            widget.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
            box.addWidget(widget)
        box.addSpacing(12)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        self.btn_again = QPushButton("再来一局")
        self.btn_again.setObjectName("Primary")
        self.btn_again.setToolTip("同样的设置，另起一局")
        self.btn_back = QPushButton("返回开局")
        self.btn_back.setToolTip("回到开局的页面，换模式、武将或身份")
        buttons.addWidget(self.btn_again)
        buttons.addWidget(self.btn_back)
        buttons.addStretch(1)
        box.addLayout(buttons)
        box.addStretch(1)
        self.btn_again.clicked.connect(self.again_clicked)
        self.btn_back.clicked.connect(self.back_clicked)
        self.hide()

    def show_result(self, result: dict, facts: str = "") -> None:
        self.lbl_title.setText(result["title"])
        self.lbl_text.setText(result["text"])
        self.lbl_facts.setText(facts)
        self.show()
        self.raise_()


def _head(turn: int, whose: str, first: bool) -> str:
    """The head over the lines of a turn: ``第 N 回合`` and whose it was (``whose``; empty where the rules did not
    say), as rich text, two blanks between them.

    The room between the two is a no-break space and a space, as the web page writes it (``HEAD_GAP`` of shark.js):
    HTML and Qt's rich text alike fold plain spaces into one, and keep a no-break one (a full-width one is folded
    into a plain one).  What the view gives back as plain text has two plain spaces there, for it writes a no-break
    one as a plain one; the readings of the two pages are compared with that in mind."""
    margin = 0 if first else 8
    whose = f"&nbsp; {escape(whose)}" if whose else ""
    return (f'<div style="margin-top:{margin}px;line-height:160%"><span style="color:{theme.TOKENS["turn"]};font-size:12px">'
            f'第 {turn} 回合{whose}</span></div>')


def _block(line: dict) -> str:
    """A line of the log as rich text: the sign of its kind (``presenter.LOG_ICONS``), then its words in the colour of its
    kind -- bold for the kinds that matter most -- or in gold where only I was told."""
    kind = line.get("kind", "other")
    words = theme.TOKENS["private"] if line.get("private") else theme.TOKENS.get(LINE_COLOURS.get(kind, "text"), theme.TOKENS["text"])
    weight = "font-weight:600;" if kind in STRONG and not line.get("private") else ""
    mark = presenter.LOG_ICONS.get(kind, presenter.LOG_MARK)
    return (f'<div style="margin-top:5px;line-height:160%;{weight}"><span style="color:{words}">'
            f'{mark} {_words(line)}</span></div>')


def _words(line: dict) -> str:
    """A line of the log as rich text: its words (``presenter.log_parts``), and where the rules wrote the suit of a
    card in words, the sign of the suit in its colour as the dark panel shows it -- a red suit lit, a black suit in the
    colour of the line -- and the rank after it."""
    made = []
    for part in line.get("parts") or [line["text"]]:
        if isinstance(part, str):
            made.append(escape(part))
        else:
            red = part["suit"] in ("hearts", "diamonds")
            colour = theme.TOKENS["red_suit_lit"] if red else "inherit"
            sign, rank = presenter.suit_sign(part["suit"]), escape(str(part.get("rank") or ""))
            # the two below are joined, not written as one f-string with strings inside its braces: the Python 3.12.3
            # of the machine this was written on does not read all of those (CLAUDE.md, Pitfalls)
            made.append('<span style="color:' + colour + '">' + sign + "</span>" + rank)
    return "".join(made)

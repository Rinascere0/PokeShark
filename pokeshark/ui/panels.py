"""The three pieces around the table: the line above it, the log beside it and the end of a game over it."""

from __future__ import annotations

from collections import deque
from html import escape

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                             QVBoxLayout)

from pokeshark import pacing, presenter

from . import theme

RESIGN = "认输"
LEAVE = "离开"
TOP = 42                 # the height of the line above the table


class TopBar(QFrame):
    """The line above the table: what is played, whose turn it is, who I am, and the controls that hold for the
    whole game.  Resigning and leaving are asked for twice: the first click arms the button for three seconds."""

    HEIGHT = TOP
    ARM_FOR = 3000

    auto_toggled = pyqtSignal(bool)
    speed_chosen = pyqtSignal(int)
    resign_clicked = pyqtSignal()
    leave_clicked = pyqtSignal()

    def __init__(self, embedded: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(TOP)
        self._armed: QPushButton | None = None
        self._setting = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.disarm)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 12, 0)
        row.setSpacing(10)
        self.lbl_title = QLabel("PokeShark")
        self.lbl_title.setObjectName("Title")
        self.lbl_mode = QLabel()
        self.lbl_mode.setObjectName("Hint")
        self.lbl_turn = QLabel()
        self.lbl_turn.setObjectName("Context")
        self.lbl_me = QLabel()
        self.lbl_me.setObjectName("Hint")
        for widget in (self.lbl_title, self.lbl_mode, self.lbl_turn, self.lbl_me):
            row.addWidget(widget)
        self.lbl_title.setVisible(not embedded)        # on a page of the lobby the head of the page names it
        row.addStretch(1)
        self.btn_auto = QPushButton("托管")
        self.btn_auto.setCheckable(True)
        self.btn_auto.setToolTip("让电脑替你出牌，直到你再点一次")
        row.addWidget(self.btn_auto)
        self._speeds = QButtonGroup(self)
        self._speeds.setExclusive(True)
        for speed in pacing.SPEEDS:
            button = QPushButton(f"{speed}×")
            button.setObjectName("Speed")
            button.setCheckable(True)
            button.setToolTip(f"速度 {speed}×：每个动作停多久再往下走")
            self._speeds.addButton(button, speed)
            row.addWidget(button)
        self._speeds.buttonClicked[QAbstractButton].connect(self._speed_clicked)
        self.btn_resign = QPushButton(RESIGN)
        self.btn_resign.setObjectName("Danger")
        self.btn_resign.setToolTip("认输：这一局按你输了记")
        self.btn_leave = QPushButton(LEAVE)
        self.btn_leave.setToolTip("离开这一局；没有打完的一局不记录")
        row.addWidget(self.btn_resign)
        row.addWidget(self.btn_leave)
        self.btn_auto.toggled.connect(self.auto_toggled)
        self.btn_resign.clicked.connect(lambda: self._two_step(self.btn_resign, self.resign_clicked))
        self.btn_leave.clicked.connect(lambda: self._two_step(self.btn_leave, self.leave_clicked))
        self.set_speed(1)

    def speed(self) -> int:
        return self._speeds.checkedId()

    def set_speed(self, speed: int) -> None:
        """Mark the button of ``speed`` without telling anyone."""
        self._setting = True
        self._speeds.button(speed).setChecked(True)
        self._setting = False

    def _speed_clicked(self, button: QAbstractButton) -> None:
        if not self._setting:
            self.speed_chosen.emit(self._speeds.id(button))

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

    def set_model(self, model: dict) -> None:
        over = presenter.is_over(model)
        watching = presenter.spectating(model)
        mine = next(seat for seat in model["seats"] if seat["me"])
        self.lbl_mode.setText(f"{model['mode_name']}\u3000{model['difficulty_name']}")
        self.lbl_turn.setText("对局结束" if over else
                              f"第 {model['turn']} 回合\u3000{model['phase_name']}\u3000·\u3000{model['current_name']}")
        role = mine["role_name"] if mine["role_name"] and model["identities"] else ""
        self.lbl_me.setText(f"你：{mine['hero']['name']}（{mine['hero']['kingdom_name']}）" + (f"\u3000{role}" if role else ""))
        self.btn_auto.setEnabled(mine["alive"] and not over)
        self.btn_resign.setEnabled(not over and not watching)
        if over or watching:
            self.disarm()


class LogPanel(QFrame):
    """The log of the game as my seat may read it.  A line of the rules is written as the rules wrote it; a line
    only I was told is golden."""

    WIDTH = 224
    KEEP = 1500

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("LogPanel")
        self.setFixedWidth(self.WIDTH)
        self._blocks: deque[str] = deque()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        title = QLabel("战报")
        title.setObjectName("Hint")
        self.view = QTextBrowser()
        self.view.setObjectName("Log")
        self.view.setReadOnly(True)
        self.view.setOpenLinks(False)
        self.view.setLineWrapMode(QTextBrowser.WidgetWidth)
        box.addWidget(title)
        box.addWidget(self.view, 1)

    def add_lines(self, lines: list[dict]) -> None:
        if not lines:
            return
        blocks = [_block(line) for line in lines]
        self._blocks.extend(blocks)
        if len(self._blocks) > self.KEEP:              # the oldest go, and the whole text is written again
            for _ in range(len(self._blocks) - self.KEEP):
                self._blocks.popleft()
            self.view.setHtml("".join(self._blocks))
        else:
            for block in blocks:
                self.view.append(block)
        self.view.moveCursor(QTextCursor.End)

    def count(self) -> int:
        """How many lines are shown."""
        return len(self._blocks)

    def text(self) -> str:
        return self.view.toPlainText()

    def clear(self) -> None:
        self._blocks.clear()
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


def _block(line: dict) -> str:
    words = theme.TOKENS["private"] if line.get("private") else theme.TOKENS["text"]
    number = theme.TOKENS["turn"]
    return (f'<div style="margin:0"><span style="color:{number}">[{line["turn"]}]</span>'
            f'&nbsp;<span style="color:{words}">{escape(line["text"])}</span></div>')

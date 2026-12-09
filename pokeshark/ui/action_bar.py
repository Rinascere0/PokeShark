"""The line under the hand: what is waited for, and the buttons that answer it.

A prompt is answered by its own buttons: a card among the answers as a small picture with a word under it, the
rest as words.  A prompt that takes several answers has buttons that stay down, with 确定 and 取消.  In my play
phase the line says so; once a card of the hand is chosen it holds one button for each thing that can be done
with that card, and 结束回合 is always there.  While the seat has fallen and watches, it offers to skip to the end.
"""

from __future__ import annotations

import re

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLayout, QLayoutItem, QPushButton, QVBoxLayout

from pokeshark import presenter

from .card import SIZES, card_pixmap, tooltip_of
from .label import WrappedLabel

ICON_WIDTH = 39
ICON_HEIGHT = round(ICON_WIDTH * SIZES["hand"][1] / SIZES["hand"][0])
NOTE_FOR = 2600
CARD_ONLY = re.compile(r"[^\s【（]+ [a-z]+:\S+")
"""An option said as a card with its suit and its rank (``杀 clubs:10``): nothing is left to write beside the picture."""


def option_words(label: str) -> str:
    """What is written beside the picture of a card among a prompt's answers: what is done with the card when the
    label says it (打出, 使用, 弃置手牌, ...), nothing when the label is only the card with its suit and its rank."""
    if CARD_ONLY.fullmatch(label):
        return ""
    return re.split(r"[【（]", label, maxsplit=1)[0]


class FlowLayout(QLayout):
    """A layout that puts its widgets side by side and starts a new line when the width runs out."""

    def __init__(self, parent=None, spacing: int = 8) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), place=False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, place=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        left, top, right, bottom = self.getContentsMargins()
        return size + QSize(left + right, top + bottom)

    def _arrange(self, rect: QRect, place: bool) -> int:
        """Line the items up in ``rect`` (and move them when ``place``); answer how tall they are."""
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            size = item.sizeHint()
            next_x = x + size.width() + self.spacing()
            if line and next_x - self.spacing() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self.spacing(), 0
                next_x = x + size.width() + self.spacing()
            if place:
                item.setGeometry(QRect(QPoint(x, y), size))
            x, line = next_x, max(line, size.height())
        return y + line - rect.y()


class ActionBar(QFrame):
    """The line under the hand.  ``show_request`` takes a model of ``presenter.game_view``; ``show_actions`` the
    actions of one chosen card in the play phase."""

    option_clicked = pyqtSignal(str)
    ok_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    end_clicked = pyqtSignal()
    skip_clicked = pyqtSignal()

    PLAYING = "出牌阶段：点一张手牌，再点它要做的事。"
    SEVERAL = "（可以多选：选好以后点「确定」）"
    WAITING = "等待中…"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ActionBar")
        self.setMinimumHeight(96)
        self._request: dict | None = None
        self._buttons: list[tuple[QPushButton, str]] = []
        self._note_timer = QTimer(self)
        self._note_timer.setSingleShot(True)
        self._note_timer.timeout.connect(lambda: self.note(""))
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(4)
        self.lbl_context = WrappedLabel()               # the words wrap: the label says how tall they are
        self.lbl_context.setObjectName("Context")
        self.flow = FlowLayout(spacing=8)
        self.lbl_note = WrappedLabel()
        self.lbl_note.setObjectName("Note")
        self.lbl_note.hide()
        left.addWidget(self.lbl_context)
        left.addLayout(self.flow)
        left.addWidget(self.lbl_note)
        row.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(6)
        pair = QHBoxLayout()
        pair.setSpacing(8)
        self.btn_ok = QPushButton("确定")
        self.btn_ok.setMinimumWidth(76)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setMinimumWidth(76)
        pair.addWidget(self.btn_ok)
        pair.addWidget(self.btn_cancel)
        right.addLayout(pair)
        self.btn_end = QPushButton("结束回合")
        self.btn_skip = QPushButton("直接看结局")
        right.addWidget(self.btn_end)
        right.addWidget(self.btn_skip)
        row.addLayout(right)
        self.btn_ok.clicked.connect(self.ok_clicked)
        self.btn_cancel.clicked.connect(self.cancel_clicked)
        self.btn_end.clicked.connect(self.end_clicked)
        self.btn_skip.clicked.connect(self.skip_clicked)
        self.lbl_context.setText(self.WAITING)
        self._hide_answers()

    # -- what is shown ----------------------------------------------------------------------------------------

    def context(self) -> str:
        return self.lbl_context.text()

    def options(self) -> list[str]:
        """The ids of the options (or, in the play phase with a card chosen, of the actions) on the line."""
        return [option_id for _, option_id in self._buttons]

    def button(self, option_id: str) -> QPushButton | None:
        """The button of the option (or, with a card chosen, of the action) ``option_id``; None when there is none."""
        return next((button for button, shown in self._buttons if shown == option_id), None)

    def chosen(self) -> list[str]:
        """The options that are down, in the order they are shown."""
        return [option_id for button, option_id in self._buttons if button.isCheckable() and button.isChecked()]

    def toggle(self, option_id: str) -> bool:
        """Turn the button of ``option_id`` of a prompt that takes several answers; answer whether it is down now.
        False when there is no such button."""
        for button, shown in self._buttons:
            if shown == option_id and button.isCheckable():
                button.toggle()
                return button.isChecked()
        return False

    def note(self, text: str) -> None:
        """A line in red under the buttons (why a step was refused); it goes after a moment."""
        self._note_timer.stop()
        self.lbl_note.setText(text)
        self.lbl_note.setVisible(bool(text))
        if text:
            self._note_timer.start(NOTE_FOR)

    def show_request(self, model: dict) -> None:
        """Show what the game waits for now, and the buttons that answer it."""
        self._clear()
        self.note("")
        request = model.get("request")
        self._request = request
        if presenter.is_over(model):
            self.lbl_context.setText("对局结束。")
        elif request is None:
            self.lbl_context.setText(self.WAITING)
        elif request["kind"] == presenter.PLAY:
            self.lbl_context.setText(self.PLAYING)
            self.btn_end.show()
            self._add_skills()
        elif request["kind"] == presenter.PROMPT:
            several = request["max"] > 1
            self.lbl_context.setText("\u3000".join(part for part in (request["title"], request["message"]) if part)
                                     + (self.SEVERAL if several else ""))
            for option in request["options"]:
                self._add_option(option, several)
            if several:
                self.btn_ok.show()
                self.btn_ok.setEnabled(False)
                self.btn_cancel.show()
        elif presenter.spectating(model):
            self.lbl_context.setText("你已经阵亡，正在观战。")
            self.btn_skip.show()
        else:
            cue = model["stage"]["text"]
            self.lbl_context.setText(f"{model['current_name']}\u3000{model['phase_name']}" + (f"：{cue}" if cue else ""))

    def show_actions(self, actions: list[dict]) -> None:
        """The play phase, a card chosen: one button for each thing that can be done with it."""
        self._clear()
        self.note("")
        self.btn_cancel.show()
        for action in actions:
            words = action["label"] + ("\u3000→ " + "、".join(action["target_names"]) if action["target_names"] else "")
            button = QPushButton(words)
            button.setMinimumHeight(30)
            used = ([action["card"]] if action["card"] else []) + list(action["cost"])
            if used:
                button.setToolTip("\n".join(tooltip_of(card) for card in used))
            button.clicked.connect(lambda _checked=False, action=action: self.option_clicked.emit(action["id"]))
            self.flow.addWidget(button)
            self._buttons.append((button, action["id"]))
        self._add_skills()

    def _add_option(self, option: dict, several: bool) -> None:
        button = QPushButton()
        if option["card"]:
            button.setIcon(QIcon(card_pixmap(option["card"])))
            button.setIconSize(QSize(ICON_WIDTH, ICON_HEIGHT))
            button.setText(option_words(option["label"]))     # the card, its suit and its rank are on the picture
            button.setMinimumHeight(ICON_HEIGHT + 14)
            button.setToolTip(tooltip_of(option["card"]))
        else:
            button.setText(option["label"])
            if option["category"] == "pass":
                button.setObjectName("Pass")
        button.setCheckable(several)
        if several:
            button.toggled.connect(lambda _on=False: self._count())
        else:
            button.clicked.connect(lambda _checked=False, option=option: self.option_clicked.emit(option["id"]))
        self.flow.addWidget(button)
        self._buttons.append((button, option["id"]))

    def _count(self) -> None:
        request = self._request or {}
        count = len(self.chosen())
        self.btn_ok.setEnabled(request.get("min", 1) <= count <= request.get("max", 1))

    def _clear(self) -> None:
        """Take the buttons off the line now: a deferred delete alone would leave them drawn until the event loop
        got to it, under the buttons that come after them."""
        while self.flow.count():
            widget = self.flow.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._buttons = []
        self._hide_answers()

    def _add_skills(self) -> None:
        """The play phase: a button for each thing my hero can do that takes no card of the hand to name it
        (制衡, 苦肉, ...).  What is done with a card of the hand stands under that card instead."""
        for action in (self._request or {}).get("actions", []):
            if action["card"] or action["cost"]:
                continue
            words = action["label"] + ("\u3000→ " + "、".join(action["target_names"]) if action["target_names"] else "")
            button = QPushButton(words)
            button.setObjectName("Skill")
            button.setMinimumHeight(30)
            if action.get("skill_text"):
                button.setToolTip(f"【{action['skill_name']}】{action['skill_text']}")
            button.clicked.connect(lambda _checked=False, action=action: self.option_clicked.emit(action["id"]))
            self.flow.addWidget(button)
            self._buttons.append((button, action["id"]))

    def _hide_answers(self) -> None:
        for button in (self.btn_ok, self.btn_cancel, self.btn_end, self.btn_skip):
            button.hide()

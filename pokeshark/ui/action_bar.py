"""The line under the hand: what is waited for, the buttons that choose with, and the keys that answer.

On the left the sentence that says where the player is (``presenter.plan`` writes it), and beside it what is chosen
with besides the cards of the hand, the seats and the skills (which have a region of their own, ``ui/skills.py``):
the answers of a prompt that are neither cards of the hand nor seats nor a skill's.  The buttons take as much of the line as they need on one row, up to a
part of it; past that they wrap, and the sentence keeps the rest of the width.  On the right 结束回合 in my play phase
and the two keys that are always there while the page waits for the player: 取消, and the key that confirms -- it says
使用, 弃置 or 确定 by what is to be answered.  While the seat has fallen and watches, the line offers to skip to the
end.

The line is as tall as what it holds: one row, more when the buttons wrap.  It says so itself (``_share``), for a
least height set by hand stands in Qt's eyes in place of the height the layout would ask for; the page asks the line,
and is taller than its own least size only while this is more than its share.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLayout, QLayoutItem, QPushButton, QVBoxLayout, QWidget

from .card import SIZES, card_pixmap
from .label import WrappedLabel

ICON_WIDTH = 39
ICON_HEIGHT = round(ICON_WIDTH * SIZES["hand"][1] / SIZES["hand"][0])
NOTE_FOR = 2600
LEAST_WIDTH = 96          # of the key that confirms
SHARE = 0.75
"""The part of the line left of the keys that the buttons may take at the most; the sentence has the rest."""
MARGIN = 12
LEAST_HEIGHT = 48
"""The least height of the line: a sentence and the keys beside it, nothing taller."""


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

    @staticmethod
    def _size(item: QLayoutItem) -> QSize:
        """How much room an item takes, asked of its widget itself.  An item whose widget is not shown yet -- a
        button just added under a box that is on the page already -- says it is empty until the event loop comes,
        and a box measured from it comes out with no height."""
        widget = item.widget()
        return widget.sizeHint() if widget is not None else item.sizeHint()

    def _arrange(self, rect: QRect, place: bool) -> int:
        """Line the items up in ``rect`` (and move them when ``place``); answer how tall they are."""
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            size = self._size(item)
            next_x = x + size.width() + self.spacing()
            if line and next_x - self.spacing() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self.spacing(), 0
                next_x = x + size.width() + self.spacing()
            if place:
                item.setGeometry(QRect(QPoint(x, y), size))
            x, line = next_x, max(line, size.height())
        return y + line - rect.y()


class ActionBar(QFrame):
    """The line under the hand.  ``show_plan`` takes what ``presenter.plan`` says for what is chosen now; the page
    shows it again after every click, so the buttons say what ``plan`` says and keep no state of their own."""

    button_clicked = pyqtSignal(str)           # the id of a button on the line
    use_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    end_clicked = pyqtSignal()
    skip_clicked = pyqtSignal()
    least_changed = pyqtSignal()                  # the least height of the line changed: the page's least size follows

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ActionBar")
        self.setMinimumHeight(LEAST_HEIGHT)
        self._buttons: list[tuple[QPushButton, str]] = []
        self._note_timer = QTimer(self)
        self._note_timer.setSingleShot(True)
        self._note_timer.timeout.connect(lambda: self.note(""))
        row = QHBoxLayout(self)
        row.setContentsMargins(MARGIN, 8, MARGIN, 8)
        row.setSpacing(MARGIN)
        left = QVBoxLayout()
        left.setSpacing(4)
        line = QHBoxLayout()                           # the sentence, and the buttons beside it
        line.setSpacing(MARGIN)
        self.lbl_context = WrappedLabel()               # the words wrap: the label says how tall they are
        self.lbl_context.setObjectName("Context")
        self.flow_box = QWidget(self)
        self.flow = FlowLayout(self.flow_box, spacing=8)
        self.flow_box.hide()
        line.addWidget(self.lbl_context, 1)
        line.addWidget(self.flow_box)
        left.addLayout(line)
        self.lbl_note = WrappedLabel()
        self.lbl_note.setObjectName("Note")
        self.lbl_note.hide()
        left.addWidget(self.lbl_note)
        row.addLayout(left, 1)
        keys = QHBoxLayout()
        keys.setSpacing(8)
        self.btn_end = QPushButton("结束回合")
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setMinimumWidth(76)
        self.btn_use = QPushButton("使用")
        self.btn_use.setObjectName("Primary")
        self.btn_use.setMinimumWidth(LEAST_WIDTH)
        self.btn_skip = QPushButton("直接看结局")
        for button in (self.btn_end, self.btn_cancel, self.btn_use, self.btn_skip):
            keys.addWidget(button)
        row.addLayout(keys)
        self.btn_cancel.clicked.connect(self.cancel_clicked)
        self.btn_use.clicked.connect(self.use_clicked)
        self.btn_end.clicked.connect(self.end_clicked)
        self.btn_skip.clicked.connect(self.skip_clicked)
        self.lbl_context.setText("")
        self._hide_answers()

    # -- what is shown ----------------------------------------------------------------------------------------

    def context(self) -> str:
        return self.lbl_context.text()

    def options(self) -> list[str]:
        """The ids of the buttons on the line, from left to right."""
        return [button_id for _, button_id in self._buttons]

    def button(self, button_id: str) -> QPushButton | None:
        """The button ``button_id`` on the line; None when there is none."""
        return next((button for button, shown in self._buttons if shown == button_id), None)

    def note(self, text: str) -> None:
        """A line in red under the buttons (why a step was refused); it goes after a moment."""
        self._note_timer.stop()
        self.lbl_note.setText(text)
        self.lbl_note.setVisible(bool(text))
        if text:
            self._note_timer.start(NOTE_FOR)
        self._share()                                # the line is taller while the note is on it

    def show_plan(self, plan: dict) -> None:
        """Show what ``presenter.plan`` says for what is chosen now."""
        self._clear()
        self.note("")
        self.lbl_context.setText(plan["context"])
        for entry in plan["buttons"]:
            self._add(entry)
        self.btn_end.setVisible(plan["end"])
        self.btn_cancel.setVisible(plan["cancel"])
        self.btn_cancel.setEnabled(plan["cancelOn"])
        self.btn_cancel.setToolTip(plan["cancelTip"])
        self.btn_use.setVisible(plan["use"])
        self.btn_use.setText(plan["word"])
        self.btn_use.setEnabled(plan["useOn"])
        self.btn_use.setToolTip(plan["useTip"])
        self.btn_skip.setVisible(plan["skip"])
        self._share()

    def resizeEvent(self, _event) -> None:
        self._share()

    def _share(self) -> None:
        """Say how much room the buttons take -- on one row as far as they need, up to ``SHARE`` of the line left of
        the keys; past that, in as many rows as that room holds -- and then how tall the line has to be."""
        natural = sum(button.sizeHint().width() for button, _ in self._buttons) + self.flow.spacing() * max(0, len(self._buttons) - 1)
        keys = [button for button in (self.btn_end, self.btn_cancel, self.btn_use, self.btn_skip) if not button.isHidden()]
        keys_width = sum(button.sizeHint().width() for button in keys) + 8 * max(0, len(keys) - 1)
        room = max(0, self.width() - 2 * MARGIN - MARGIN - keys_width - MARGIN)       # the line left of the keys
        beside = room                                 # what the sentence has
        if natural:
            width = min(natural, int(room * SHARE))
            self.flow_box.setFixedSize(width, self.flow.heightForWidth(width))
            self.flow_box.show()
            beside -= width + MARGIN
        else:
            self.flow_box.hide()
        self._say_how_tall(beside, room)

    def _say_how_tall(self, beside: int, room: int) -> None:
        """The line's least height is what it holds now -- the sentence with ``beside`` pixels to stand in, the
        buttons, the keys, and the line in red while there is one -- under no less than ``LEAST_HEIGHT``.

        It is worked out from what the words take (``taken``) and not read back from the layout.  While a new
        sentence is put on the line, the old buttons are still beside it and the label is narrow for a moment; it
        says its words are very tall then, and a least height read from that would stay after the words were laid
        out right.  It is said at all because a least height set by hand stands in Qt's eyes in place of the height
        the layout would ask for: with 48 set and nothing said again, the page gave the line one row where its
        picture buttons took two and laid the hand over the bottom of the table."""
        keys = [button for button in (self.btn_end, self.btn_cancel, self.btn_use, self.btn_skip) if not button.isHidden()]
        tallest = max((button.sizeHint().height() for button in keys), default=0)
        if self.lbl_context.text():
            tallest = max(tallest, self.lbl_context.taken(max(0, beside)))
        if not self.flow_box.isHidden():
            tallest = max(tallest, self.flow_box.height())
        if not self.lbl_note.isHidden():
            tallest += 4 + self.lbl_note.taken(room)
        least = max(LEAST_HEIGHT, 8 + tallest + 8)
        if least != self.minimumHeight():
            self.setMinimumHeight(least)
            self.least_changed.emit()

    def _add(self, entry: dict) -> None:
        """One button on the line: the answer of a prompt it stands for -- with the picture of its card when it is
        one."""
        button = QPushButton()
        if entry["card"]:
            button.setIcon(QIcon(card_pixmap(entry["card"])))
            button.setIconSize(QSize(ICON_WIDTH, ICON_HEIGHT))
            button.setMinimumHeight(ICON_HEIGHT + 14)
        button.setText(entry["text"])
        if entry["look"]:
            button.setObjectName(entry["look"])
        button.setCheckable(True)
        button.setChecked(entry["checked"])
        button.setToolTip(entry["tip"])
        button.clicked.connect(lambda _checked=False, entry=entry: self.button_clicked.emit(entry["id"]))
        self.flow.addWidget(button)
        self._buttons.append((button, entry["id"]))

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

    def _hide_answers(self) -> None:
        for button in (self.btn_use, self.btn_cancel, self.btn_end, self.btn_skip):
            button.hide()

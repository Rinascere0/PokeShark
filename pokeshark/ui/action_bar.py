"""The hint over the hand, inside the console at the bottom of the page -- what is waited for and the buttons that
choose with -- and the keys that answer.  (Until 2026-12-11 it was a line of its own under the hand: the user's UI
review asked for it to be one piece with the hand and the keys.)

On the left the hint that says what to do next: a short line by the state of the game and, under it, what is chosen
or what the prompt says of it (``presenter.plan`` writes both; the user's UI review of 2026-12-11 asked for the long
sentence to go -- it is the tool tip of the hint now), and beside it what is chosen
with besides the cards of the hand, the seats and the skills (which have a region of their own, ``ui/skills.py``):
the answers of a prompt that are neither cards of the hand nor seats nor a skill's.  The buttons take as much of the
line as they need on one row, up to a part of it; past that they wrap, and the sentence keeps the rest of the width.

The keys -- 结束回合 in my play phase, 取消, the key that confirms (it says 使用, 弃置 or 确定 by what is to be
answered) and 直接看结局 while the seat has fallen and watches -- are not on the line: they stand beside the hand, at
the right end of its row and at its top, under the right end of the table (``AnswerKeys``).  Until 2026-12-11 they
stood at the right end of the line, in the corner of the page under the log; the user found them too far from the
hand and asked for them at the upper right of the hand.

The line is as tall as what it holds: one row, more when the buttons wrap.  It says so itself (``_share``), for a
least height set by hand stands in Qt's eyes in place of the height the layout would ask for; the page asks the line,
and is taller than its own least size only while this is more than its share.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLayout, QLayoutItem, QPushButton, QVBoxLayout, QWidget

from . import art, theme
from .card import SIZES, card_pixmap
from .label import WrappedLabel

ICON_WIDTH = 39
ICON_HEIGHT = round(ICON_WIDTH * SIZES["hand"][1] / SIZES["hand"][0])
NOTE_FOR = 2600
LEAST_WIDTH = 96          # of every key that answers: the box of the keys is this wide
KEY_GAP = 6               # between two keys one under the other
SHARE = 0.75
"""The part of the line that the buttons may take at the most; the sentence has the rest."""
MARGIN = 12             # between the words, the buttons and the keys beside them
EDGE = 2                # from the console's edge to the words (the console has its own margin)
LEAST_HEIGHT = 20
"""The least height of the hint: one line of words, nothing taller."""
LIT = QColor(255, 255, 255, 44)
OFF = QColor(8, 26, 22, 150)
HELD = QColor(0, 0, 0, 70)
"""What is laid over the frame of a key under the mouse, while its key does nothing, and while it is held down."""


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


class Key(QPushButton):
    """One of the keys that answer (``AnswerKeys``): 结束回合, 取消, the key that confirms and 直接看结局.  A theme
    that has frames of its own (``presenter.find_art``: ``key.png``, ``key_gold.png``) has them painted here, first;
    the stylesheet of the page then writes the words over it and no background of the key's own (``theme.FRAMED``).
    A theme that has none leaves the key to the stylesheet alone.  The key is as large either way: the frame is painted
    in the rectangle the stylesheet gives it."""

    def __init__(self, text: str, frame: str = "key", parent=None) -> None:
        super().__init__(text, parent)
        self._frame = frame                     # which picture of the theme's art frames the key
        self.setProperty("key", frame)          # what the stylesheet tells the keys of a theme with frames by

    def paintEvent(self, event) -> None:
        pictures = art.of(self)
        if pictures is None:
            super().paintEvent(event)
            return
        tint = OFF if not self.isEnabled() else (HELD if self.isDown() else (LIT if self.underMouse() else None))
        picture = pictures.root(self._frame, tint)
        if picture is None:                     # the theme has no frame for this key: the stylesheet alone
            super().paintEvent(event)
            return
        painter = QPainter(self)
        art.frame(painter, picture, self.width(), self.height())
        if self.hasFocus():
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(QPen(QColor(theme.TOKENS["accent"]), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 7, 7)
        painter.end()
        super().paintEvent(event)


class ActionBar(QFrame):
    """The hint over the hand, inside the console (the module says what it holds).  ``show_plan`` takes what
    ``presenter.plan`` says for what is chosen now; the page shows it again after every click, so the buttons say what
    ``plan`` says and keep no state of their own."""

    button_clicked = pyqtSignal(str)           # the id of a button on the line
    least_changed = pyqtSignal()                  # the least height of the line changed: the page's least size follows

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ActionBar")
        self.setMinimumHeight(LEAST_HEIGHT)
        self.setContentsMargins(0, 0, 0, 0)
        self._buttons: list[tuple[QPushButton, str]] = []
        self._note_timer = QTimer(self)
        self._note_timer.setSingleShot(True)
        self._note_timer.timeout.connect(lambda: self.note(""))
        row = QHBoxLayout(self)
        row.setContentsMargins(EDGE, 0, EDGE, 0)
        row.setSpacing(MARGIN)
        left = QVBoxLayout()
        left.setSpacing(4)
        line = QHBoxLayout()                           # the words, and the buttons beside them
        line.setSpacing(MARGIN)
        words = QVBoxLayout()                          # the hint, and under it what is chosen
        words.setSpacing(2)
        self.lbl_hint = WrappedLabel()
        self.lbl_hint.setObjectName("HintLine")
        self.lbl_detail = WrappedLabel()
        self.lbl_detail.setObjectName("Detail")
        words.addWidget(self.lbl_hint)
        words.addWidget(self.lbl_detail)
        line.addLayout(words, 1)
        self.lbl_context = WrappedLabel()               # the whole sentence (``context``): the hint's tool tip
        self.lbl_context.setObjectName("Context")
        self.lbl_context.hide()
        self.flow_box = QWidget(self)
        self.flow = FlowLayout(self.flow_box, spacing=8)
        self.flow_box.hide()
        line.addWidget(self.flow_box)
        left.addLayout(line)
        self.lbl_note = WrappedLabel()
        self.lbl_note.setObjectName("Note")
        self.lbl_note.hide()
        left.addWidget(self.lbl_note)
        row.addLayout(left, 1)
        self.lbl_context.setText("")
        self._clear()

    # -- what is shown ----------------------------------------------------------------------------------------

    def context(self) -> str:
        """The whole sentence that says where the player is (the tool tip of the hint)."""
        return self.lbl_context.text()

    def hint(self) -> str:
        """The short line that says what to do next."""
        return self.lbl_hint.text()

    def detail(self) -> str:
        """The line under the hint: what is chosen, or what the prompt says of it."""
        return self.lbl_detail.text()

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
        """Show what ``presenter.plan`` says for what is chosen now.  The keys that answer are ``AnswerKeys``'."""
        self._clear()
        self.note("")
        self.lbl_context.setText(plan["context"])
        # a plan written before there were hints (a sample) has the sentence only: it stands as the hint then
        self.lbl_hint.setText(plan.get("hint") or plan["context"])
        self.lbl_hint.setToolTip(plan["context"])
        self.lbl_detail.setText(plan.get("detail") or "")
        for entry in plan["buttons"]:
            self._add(entry)
        self._share()

    def resizeEvent(self, _event) -> None:
        self._share()

    def _share(self) -> None:
        """Say how much room the buttons take -- on one row as far as they need, up to ``SHARE`` of the line; past
        that, in as many rows as that room holds -- and then how tall the line has to be."""
        natural = sum(button.sizeHint().width() for button, _ in self._buttons) + self.flow.spacing() * max(0, len(self._buttons) - 1)
        room = max(0, self.width() - 2 * EDGE)             # the line, all of it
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
        buttons, and the line in red while there is one -- under no less than ``LEAST_HEIGHT``.

        It is worked out from what the words take (``taken``) and not read back from the layout.  While a new
        sentence is put on the line, the old buttons are still beside it and the label is narrow for a moment; it
        says its words are very tall then, and a least height read from that would stay after the words were laid
        out right.  It is said at all because a least height set by hand stands in Qt's eyes in place of the height
        the layout would ask for: with 48 set and nothing said again, the page gave the line one row where its
        picture buttons took two and laid the hand over the bottom of the table."""
        tallest = 0
        if self.lbl_hint.text():
            tallest = self.lbl_hint.taken(max(0, beside))
        # the line under the hint is reserved whole (2026-12-31, the user's word: 保持手牌栏高度不变，即黄色提示语
        # 位置也不变，小字在它下方生成): it stands empty while nothing is said, and the hand does not move when
        # what is chosen puts its words there
        tallest += 2 + max(self.lbl_detail.taken(max(0, beside)), self.lbl_detail.fontMetrics().height())
        if not self.flow_box.isHidden():
            tallest = max(tallest, self.flow_box.height())
        if not self.lbl_note.isHidden():
            tallest += 4 + self.lbl_note.taken(room)
        least = max(LEAST_HEIGHT, tallest)
        if least != self.minimumHeight():
            self.setMinimumHeight(least)
            self.least_changed.emit()

    def _add(self, entry: dict) -> None:
        """One button on the line: the answer of a prompt it stands for -- with the picture of its card when it is
        one."""
        button = QPushButton()
        if entry["card"]:
            button.setIcon(QIcon(card_pixmap(entry["card"], pictures=art.of(self), font=self.font())))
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


class AnswerKeys(QFrame):
    """The keys that answer, one under the other: from the top the key that confirms (使用, 弃置 or 确定 by what is
    to be answered, in the gold frame of the theme), 取消 under it, and 结束回合 in my play phase -- 直接看结局 in its
    place while the seat has fallen and watches.  (Until 2026-12-11 取消 was on top; the user asked for the key that
    confirms to stand above it.)  They stand beside the hand, at the right end of the console, as high as the middle
    of it: under the right end of the table, where the hand ends.  (Until 2026-12-11 they stood at the right end of
    the line under the hand, in the corner of the page under the log; the user's UI review asked for the keys that
    answer to stand by the hand.)

    The box is always on the page and always as wide, whatever keys are on it: a box that went and came would move
    the hand beside it each time.  It is as tall as the keys that are on it, none when there are none (while the
    computer plays).  ``show_plan`` takes what ``presenter.plan`` says; the page shows it again after every click, so
    the keys keep no state of their own."""

    use_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    end_clicked = pyqtSignal()
    skip_clicked = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("AnswerKeys")
        self.setFixedWidth(LEAST_WIDTH)
        self.btn_cancel = Key("取消")
        self.btn_use = Key("使用", frame="key_gold")
        self.btn_use.setObjectName("Primary")
        self.btn_end = Key("结束回合")
        self.btn_skip = Key("直接看结局")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(KEY_GAP)
        for button in self.keys():
            button.setFixedWidth(LEAST_WIDTH)
            column.addWidget(button)
        self.btn_cancel.clicked.connect(self.cancel_clicked)
        self.btn_use.clicked.connect(self.use_clicked)
        self.btn_end.clicked.connect(self.end_clicked)
        self.btn_skip.clicked.connect(self.skip_clicked)
        self.show_plan({"cancel": False, "cancelOn": False, "cancelTip": "", "use": False, "useOn": False, "useTip": "",
                        "word": "使用", "end": False, "skip": False})

    def keys(self) -> list[Key]:
        """The four keys, from the top down: the key that confirms over 取消."""
        return [self.btn_use, self.btn_cancel, self.btn_end, self.btn_skip]

    def shown(self) -> list[Key]:
        """The keys on the box now, from the top down."""
        return [button for button in self.keys() if not button.isHidden()]

    def show_plan(self, plan: dict) -> None:
        """Show what ``presenter.plan`` says: which keys are on the box, whether each does something now, and what
        the key that confirms says."""
        self.btn_cancel.setVisible(plan["cancel"])
        self.btn_cancel.setEnabled(plan["cancelOn"])
        self.btn_cancel.setToolTip(plan["cancelTip"])
        self.btn_use.setVisible(plan["use"])
        self.btn_use.setText(plan["word"])
        self.btn_use.setEnabled(plan["useOn"])
        self.btn_use.setToolTip(plan["useTip"])
        self.btn_end.setVisible(plan["end"])
        self.btn_skip.setVisible(plan["skip"])

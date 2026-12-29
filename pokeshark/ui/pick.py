"""The picker of the marks of identity (2026-12-29, the user's words of that day: 手动标记，不需要这么大的下拉框，可以用紧凑模式 2x2的小选择框（每个框和
现在的身份标记一样小），就在身份标记的正下方 四个选项分别为??? 忠臣 反贼 内奸; and 或者你可以让2x2的左上的选项，正覆盖身份标记框，更加省空间).

A popup of FOUR BOXES in a square of two by two, every box the size of the LABEL of the seat's role it is opened from
(``SeatPlate.role_box``) and painted as a mark set by hand is: the word in the colour of its role on the dark of the card,
inside a dashed rim -- the one the seat is marked with now filled with the colour of its role and rimmed with light.  The
first (the word that clears the mark) LIES OVER THE LABEL itself, and the square goes right and down from it; where that
is no room -- past the right edge of the table, or over another seat's plate --, it goes left instead (``mirrored``: the
first box its top right one).  The web page draws the same (``Page.showRoleMenu`` of ``shark.js``).

A press on a box is the choice (``chosen``).  A press anywhere else shuts the picker and goes on to what it was for (the picker is
a window of its own that takes no focus, and watches every press of the application while it is open: a ``Qt.Popup`` would have taken
the press itself, and in the tests -- where a press is sent straight to its widget -- would not have shut at all); a press on the label
of the same seat shuts it and it stays shut (``shut_by``).  ``SharkPage`` shuts it when the game is over or its seat can be marked no
more, and places it again by its plate when a model comes.
"""

from __future__ import annotations

from typing import Callable

from PyQt5.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QGridLayout, QWidget

from .seat import SeatPlate, _colour, _dashed

AIR = 4
"""The air round every box and between two: the four boxes tile a square 8 px larger every way (the web page's cells have it too)."""


class Box(QWidget):
    """One option of the picker, drawn as the label of a role is (``SeatPlate`` paints the label); a press on it is ``clicked``."""

    clicked = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.value: object = None
        """The role it marks with, or None for the word that clears the mark."""
        self._word, self._colour, self._on, self._under = "", QColor(), False, False
        self._font, self._radius = QFont(), 0
        self.setCursor(Qt.PointingHandCursor)

    def set_option(self, value: object, word: str, colour: str, on: bool, size: QSize, font: QFont) -> None:
        """What the box is: its value (None for the word that clears the mark), its word, the colour of its role (``""`` for none),
        whether it is the one the seat is marked with now, and the size and the font of the label it is opened from."""
        self.value, self._word, self._on = value, word, bool(on)
        self._colour = QColor(colour) if colour else _colour("muted")
        self._font, self._radius = QFont(font), size.height() // 2
        self.setFixedSize(size)
        self.update()

    def word(self) -> str:
        return self._word

    def is_on(self) -> bool:
        return self._on

    def enterEvent(self, _event) -> None:
        self._under = True
        self.update()

    def leaveEvent(self, _event) -> None:
        self._under = False
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if self.rect().contains(event.pos()):
            self.clicked.emit()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        light = _colour("highlight")
        painter.setFont(self._font)
        if self._on:
            # the one the seat is marked with now: filled with the colour of its role, rimmed with light -- and the word that
            # clears the mark, while nothing marks the seat, the dark of the card rimmed with light too
            painter.setBrush(self._colour if self.value is not None else QColor(10, 30, 26))
            painter.setPen(QPen(light, 1))
        else:
            painter.setBrush(QColor(10, 30, 26, 242))
            painter.setPen(QPen(self._colour, 1) if self._under else _dashed(self._colour))
        painter.drawRoundedRect(box, self._radius, self._radius)
        painter.setPen(QColor("#ffffff") if self._on and self.value is not None else (light if self._on else self._colour))
        painter.drawText(box, Qt.AlignCenter, self._word)


class Picker(QWidget):
    """The square of boxes by the label of a seat's role (``open_by``); ``chosen`` carries the seat and the value of the box pressed
    (None: the word that clears the mark)."""

    chosen = pyqtSignal(str, object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent, Qt.ToolTip | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)     # above the page, no focus of its own
        self.setObjectName("Picker")
        self.setAttribute(Qt.WA_TranslucentBackground, True)       # nothing but the boxes is seen
        self._boxes: list[Box] = []
        self._seat: str | None = None
        self._plate: SeatPlate | None = None
        self.shut_by: str | None = None
        """The seat whose picker a press on the label shut just now (the same press reaches the page next: it opens nothing)."""
        self._mirrored = False
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(AIR, AIR, AIR, AIR)
        self._grid.setSpacing(2 * AIR)

    def boxes(self) -> list[Box]:
        """The boxes of the picker, in their order (the word that clears the mark first): those it holds now."""
        return [box for box in self._boxes if not box.isHidden()]

    def seat(self) -> str | None:
        """The seat the picker was opened for."""
        return self._seat

    def showEvent(self, _event) -> None:
        QApplication.instance().installEventFilter(self)      # every press of the application is seen while it is open

    def hideEvent(self, _event) -> None:
        QApplication.instance().removeEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        """A press anywhere but on the picker shuts it -- and goes on to what it was for.  Was it on the label of the picker's own seat,
        that is remembered (``shut_by``): the page is reached by the same press next, and opens nothing then -- the picker stays shut."""
        if event.type() != QEvent.MouseButtonPress or watched is self or self.isAncestorOf(watched):
            return False
        on_label = isinstance(watched, SeatPlate) and watched is self._plate and watched.role_rect().contains(event.pos())
        self.shut_by = self._seat if on_label else None
        self.close()
        return False

    def mirrored(self) -> bool:
        """Whether the square goes LEFT from the label (its first box the top right one)."""
        return self._mirrored

    def paintEvent(self, _event) -> None:
        """The panel the four boxes sit on: the deep of the theme with a hair of its border round it, as the box of the settings of the
        game is painted (the web page's ``.sk-role-menu`` has the same)."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(_colour("border"), 1))
        painter.setBrush(_colour("deep"))
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)

    def open_by(self, seat_id: str, plate: SeatPlate, options: list[tuple[object, str, str, bool]], edge: QRect,
                under: Callable[[QPoint], QWidget | None] = QApplication.widgetAt) -> None:
        """Open the picker with its first box over the label of the role of the plate ``plate`` (the seat ``seat_id``).

        ``options``, in their order: the value (None for the word that clears the mark), its word, the colour of its role (``""``
        for none) and whether it is the one the seat is marked with now.  Every box is the size of the label and writes in its font.
        ``edge`` is the box, on the screen, the square stays inside on the right (the table), and ``under`` says what widget stands
        under a point of the screen: where the square would pass that edge, or its right column would stand over ANOTHER seat's plate,
        it is mirrored.  The rows of the seat's own card (a broad one's name and vigour) may stand under the right column: a popup
        covers its own card and shuts by any press elsewhere; it covers nobody else's, and the four boxes keep their order."""
        self._seat, self._plate, self._mirrored, self.shut_by = seat_id, plate, False, None
        while len(self._boxes) < len(options):
            box = Box(self)
            box.clicked.connect(lambda box=box: self._pick(box))
            self._boxes.append(box)
        label: QRect = plate.role_box()
        for index, box in enumerate(self._boxes):
            if index >= len(options):
                box.hide()
                continue
            box.set_option(*options[index], label.size(), plate.badge_font())
            self._grid.addWidget(box, index // 2, index % 2)
            box.show()
        self.adjustSize()
        # the first box over the label: the air round it goes before the label's own corner
        origin = plate.mapToGlobal(label.topLeft()) - QPoint(AIR, AIR)
        beyond = origin.x() + self.width() > edge.right() - 2          # past the right edge of the table
        if not beyond:
            found = under(QPoint(origin.x() + self.width() - AIR - label.width() // 2, origin.y() + AIR + label.height() // 2))
            while found is not None and not isinstance(found, SeatPlate):
                found = found.parentWidget()
            beyond = found is not None and found is not plate
        if beyond:
            self._mirrored = True
            for index, box in enumerate(self._boxes[:len(options)]):
                self._grid.addWidget(box, index // 2, 1 - index % 2)
            origin.setX(plate.mapToGlobal(label.topRight()).x() + 1 - self.width() + AIR)
        self.move(max(0, origin.x()), origin.y())
        self.show()

    def shut(self) -> None:
        """Shut the picker, nothing chosen."""
        if self.isVisible():
            self.close()

    def _pick(self, box: Box) -> None:
        self.close()
        self.chosen.emit(self._seat or "", box.value)

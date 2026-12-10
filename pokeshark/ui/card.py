"""A card as the page draws it.

The standard game has no pictures that this repository may use (``NOTICE.md`` says why), so a card is drawn
here: its rank and its suit in a corner, its name across the face, the slot it goes into underneath.  A theme
changes the words; the shapes of the suits are the page's own.

In the hand the cards stand overlapped, each under the next, and what shows of a card is the strip at its left:
drawn ``strip``, a card keeps its suit and its rank on one line at the top of that strip and its name under
them, two letters on a line.  The last card of the hand lies under none and shows its whole face.
"""

from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QApplication, QWidget

from pokeshark import presenter

from . import theme

SIZES = {"hand": (78, 110), "mini": (52, 74), "mid": (84, 118), "stage": (104, 146), "wide": (128, 180)}
"""The name of a size and its width and height."""
STRIP = 36
"""How much of a card of the hand stands out of the one after it: a little less than half its width."""


def suit_path(suit: str | None) -> QPainterPath:
    """The sign of a suit in a 12 by 12 box; an unknown suit is a small ring."""
    path = QPainterPath()
    if suit == "hearts":
        path.moveTo(6, 11.2)
        path.cubicTo(-2.6, 5.2, 0.5, 0, 6, 3.5)
        path.cubicTo(11.5, 0, 14.6, 5.2, 6, 11.2)
    elif suit == "spades":
        path.moveTo(6, 0.3)
        path.cubicTo(11.2, 5.4, 13.2, 8.7, 9.3, 8.7)
        path.lineTo(6.9, 8.2)
        path.lineTo(7.9, 11.7)
        path.lineTo(4.1, 11.7)
        path.lineTo(5.1, 8.2)
        path.lineTo(2.7, 8.7)
        path.cubicTo(-1.2, 8.7, 0.8, 5.4, 6, 0.3)
    elif suit == "diamonds":
        path.addPolygon(QPolygonF([QPointF(6, 0.4), QPointF(10.9, 6), QPointF(6, 11.6), QPointF(1.1, 6)]))
    elif suit == "clubs":
        path.addEllipse(QPointF(6, 3.1), 2.9, 2.9)
        path.addEllipse(QPointF(3.0, 7.5), 2.9, 2.9)
        path.addEllipse(QPointF(9.0, 7.5), 2.9, 2.9)
        path.addPolygon(QPolygonF([QPointF(4.6, 8), QPointF(7.4, 8), QPointF(8.5, 11.7), QPointF(3.5, 11.7)]))
    else:
        path.addEllipse(QPointF(6, 6), 3.6, 3.6)
    path.closeSubpath()
    return path


def draw_suit(painter: QPainter, suit: str | None, x: float, y: float, side: float, colour: QColor) -> None:
    """Draw the sign of ``suit`` with its top left corner at ``(x, y)``, ``side`` pixels wide."""
    painter.save()
    painter.translate(x, y)
    painter.scale(side / 12.0, side / 12.0)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(colour))
    painter.drawPath(suit_path(suit))
    painter.restore()


def tooltip_of(card: dict | None) -> str:
    """What a card says when the mouse rests on it (``presenter.card_tip``: the web page writes the same)."""
    return presenter.card_tip(card)


class CardFace(QWidget):
    """The face of one card, or an empty slot.

    ``clicked`` carries the id of the card.  A card can be clicked only when ``set_clickable`` says so, and the
    cursor over it says the same.  ``set_state`` dims a card (nothing can be done with it now), marks it as the
    one chosen, or as one of the answers a prompt waits for.
    """

    clicked = pyqtSignal(str)

    def __init__(self, size: str = "hand", parent=None, strip: bool = False) -> None:
        super().__init__(parent)
        self._size = size
        self._strip = bool(strip)              # drawn for the strip that shows of a card of the hand (the module says)
        self._last = False                 # ... unless it is the last card of the hand, which shows its whole face
        self._card: dict | None = None
        self._slot = ""                   # the word written in an empty slot
        self._clickable = self._dim = self._chosen = self._offered = False
        self._under_mouse = self._pressed = False
        width, height = SIZES[size]
        self.setFixedSize(width, height)

    # -- what is shown ----------------------------------------------------------------------------------------

    def sizeHint(self) -> QSize:
        return QSize(*SIZES[self._size])

    def card(self) -> dict | None:
        return self._card

    def set_card(self, card: dict | None, slot: str = "") -> None:
        """Show ``card``; None shows an empty slot with the word ``slot`` in it."""
        self._card = card
        self._slot = slot
        self.setToolTip(tooltip_of(card))
        self.update()

    def set_clickable(self, clickable: bool) -> None:
        self._clickable = clickable
        self.setCursor(Qt.PointingHandCursor if clickable else Qt.ArrowCursor)

    def clickable(self) -> bool:
        """Whether a click on the card is told (``clicked``) now."""
        return self._clickable

    def set_last(self, last: bool) -> None:
        """Say whether the card is the last of the hand: one drawn ``strip`` shows its whole face then."""
        if self._last != bool(last):
            self._last = bool(last)
            self.update()

    def set_state(self, *, dim: bool = False, chosen: bool = False, offered: bool = False) -> None:
        self._dim, self._chosen, self._offered = dim, chosen, offered
        self.update()

    # -- painting ---------------------------------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        width, height = self.width(), self.height()
        unit = height / 110.0                    # every measure below is in hundredths of the card's height
        if self._dim:
            painter.setOpacity(0.4)
        face = QRectF(1.2 * unit, 1.2 * unit, width - 2.4 * unit, height - 2.4 * unit)
        if self._card is None:
            self._paint_slot(painter, face, unit)
            return
        card = self._card
        if self._chosen or self._offered:
            edge = QColor(theme.TOKENS["accent"] if self._chosen else theme.TOKENS["success"])
            painter.setPen(QPen(edge, 2.6 * unit))
        else:
            painter.setPen(QPen(QColor(theme.TOKENS["border"]), 1.2 * unit))
        painter.setBrush(QBrush(QColor(theme.TOKENS["paper"])))
        painter.drawRoundedRect(face, 7 * unit, 7 * unit)
        painter.setPen(QPen(QColor(card.get("colour") or "#9a9a9a"), 1.1 * unit))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(face.adjusted(3.4 * unit, 3.4 * unit, -3.4 * unit, -3.4 * unit), 4.4 * unit, 4.4 * unit)
        if self._strip and not self._last:
            self._paint_strip(painter, card, unit)
            return
        ink = QColor(theme.TOKENS["red_suit"] if card.get("red") else theme.TOKENS["black_suit"])
        rank = QFont(self.font())
        rank.setPixelSize(max(6, round(17 * unit)))
        rank.setBold(True)
        painter.setFont(rank)
        painter.setPen(ink)
        painter.drawText(QRectF(6.5 * unit, 3.5 * unit, 34 * unit, 19 * unit), Qt.AlignLeft | Qt.AlignVCenter,
                         card.get("rank") or "")
        draw_suit(painter, card.get("suit"), 7.5 * unit, 23 * unit, 12.5 * unit, ink)
        name = card.get("name") or ""
        letters = QFont(self.font())
        pixels = min(16.0 * unit, (width - 9.0 * unit) / max(len(name), 1))
        letters.setPixelSize(max(6, int(pixels)))
        letters.setBold(True)
        painter.setFont(letters)
        painter.setPen(QColor(theme.TOKENS["ink"]))
        painter.drawText(QRectF(3 * unit, 0.48 * height, width - 8 * unit, 0.30 * height),
                         Qt.AlignHCenter | Qt.AlignVCenter, name)
        if card.get("tag") and unit >= 0.8:
            tag = QFont(self.font())
            tag.setPixelSize(max(6, round(9.5 * unit)))
            painter.setFont(tag)
            painter.setPen(QColor("#6d717c"))
            painter.drawText(QRectF(2 * unit, height - 19 * unit, width - 4 * unit, 13 * unit),
                             Qt.AlignHCenter | Qt.AlignVCenter, card["tag"])
        if self._under_mouse and self._clickable and not self._dim:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 34))
            painter.drawRoundedRect(face, 7 * unit, 7 * unit)

    def _paint_strip(self, painter: QPainter, card: dict, unit: float) -> None:
        """What shows of a card of the hand once the next one lies over it: in the strip at its left the suit and the
        rank on one line, the name under them two letters on a line.  The tag has no room here: it is on the last
        card of the hand, which shows its whole face, and in the tool tip."""
        ink = QColor(theme.TOKENS["red_suit"] if card.get("red") else theme.TOKENS["black_suit"])
        draw_suit(painter, card.get("suit"), 5.5 * unit, 5.5 * unit, 11.5 * unit, ink)
        rank = QFont(self.font())
        rank.setPixelSize(max(6, round(15 * unit)))
        rank.setBold(True)
        painter.setFont(rank)
        painter.setPen(ink)
        painter.drawText(QRectF(18 * unit, 3 * unit, 24 * unit, 16 * unit), Qt.AlignLeft | Qt.AlignVCenter,
                         card.get("rank") or "")
        name = card.get("name") or ""
        letters = QFont(self.font())
        letters.setPixelSize(max(6, round(12 * unit)))
        letters.setBold(True)
        painter.setFont(letters)
        painter.setPen(QColor(theme.TOKENS["ink"]))
        top = 25.0 * unit
        for start in range(0, len(name), 2):
            painter.drawText(QRectF(4.5 * unit, top, 32 * unit, 13.5 * unit), Qt.AlignLeft | Qt.AlignVCenter,
                             name[start:start + 2])
            top += 13.5 * unit

    def _paint_slot(self, painter: QPainter, face: QRectF, unit: float) -> None:
        pen = QPen(QColor(theme.TOKENS["border"]), 1.2 * unit)
        pen.setStyle(Qt.DotLine)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 10)))
        painter.drawRoundedRect(face, 7 * unit, 7 * unit)
        if self._slot:
            word = QFont(self.font())
            word.setPixelSize(max(6, round(9.5 * unit)))
            painter.setFont(word)
            painter.setPen(QColor(theme.TOKENS["muted"]))
            painter.drawText(face, Qt.AlignCenter, self._slot)

    # -- the mouse --------------------------------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.LeftButton:
            self._pressed = True
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        pressed, self._pressed = self._pressed, False
        if pressed and self._card is not None and self.rect().contains(event.pos()):
            self.clicked.emit(self._card["id"])
            event.accept()

    def enterEvent(self, _event) -> None:
        self._under_mouse = True
        self.update()

    def leaveEvent(self, _event) -> None:
        self._under_mouse = False
        self.update()


def card_pixmap(card: dict, width: int = 39):
    """A card's face as a pixmap to set on a button, ``width`` pixels wide on the screen.

    Needs a ``QApplication``.  Returns ``QPixmap``; declared without an annotation because PyQt5's type is not
    there when the package is read without Qt.
    """
    if QApplication.instance() is None:
        raise RuntimeError("card_pixmap needs a QApplication")
    ratio = 2.0                                  # drawn at twice the size, so that it stays sharp
    height = round(width * SIZES["hand"][1] / SIZES["hand"][0])
    face = CardFace("hand")
    face.setFixedSize(round(width * ratio), round(height * ratio))
    face.set_card(card)
    pixmap = face.grab()
    face.deleteLater()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap

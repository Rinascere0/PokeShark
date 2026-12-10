"""The table: the other seats around the middle where the action being shown stands, and the two piles.

Where a seat is put follows the order of play.  Seen from my seat (under the table, in the strip of my hand),
the seat after mine is at my left, the one after it above it, the one before mine at my right: the seats stand in
a column on each side of the stage, packed and centred.  One other seat stands over the middle; two stand one on
each side; and on a table too short for two seats over each other they stand in a row along the top, with the piles
at the right end of that row.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QWidget

from . import theme
from .card import SIZES, CardFace
from .seat import HEIGHT, WIDTH, SeatPlate

GAP = 8
TWO_ROWS = 2 * HEIGHT + GAP
"""A table at least this tall has the seats in two columns, one seat over the other; a shorter one has them in a row."""
PILES = QSize(118, 94)
ROOM_FOR_PILES = 134
WIDE_STAGE = 470
SHORT = 150
"""A stage shorter than this cannot have the sentence over its cards and the targets under them: the sentence and the
targets stand at its left and the cards at its right."""
NO_CUE = "对局开始"


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


class Stage(QWidget):
    """The middle of the table: the action being shown -- a sentence, the cards of it, whom it is for.  An
    action without cards of its own (how an answer came out) leaves the cards of the one before standing."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._text = ""
        self._targets = ""
        self._damage = False
        self._cards: list[dict] = []
        self._faces = [CardFace("stage", self) for _ in range(3)]
        for face in self._faces:
            face.hide()

    def set_stage(self, stage: dict, names: dict) -> None:
        if stage["cards"]:
            self._cards = list(stage["cards"])[:len(self._faces)]
        elif stage["kind"] is None:
            self._cards = []                           # a game that has shown nothing yet: not the cards of the one before
        self._text = stage["text"] or ""
        self._damage = bool(stage["damage"])
        targets = [names.get(target, target) for target in stage["targets"]]
        if self._damage:
            self._targets = "\u3000".join(targets + [self._text]).strip()
        else:
            self._targets = "→ " + "、".join(targets) if targets else ""
        for face, card in zip(self._faces, self._cards + [None] * len(self._faces)):
            face.set_card(card)
        self._place()
        self.update()

    def short(self) -> bool:
        """Whether the stage is too short to have the sentence over its cards and the targets under them: the sentence
        and the targets stand at its left, the cards at its right."""
        return self.height() < SHORT

    def content(self) -> QRect:
        """Where the sentence, the cards and the targets go: the stage, less the corner the piles stand in when it is
        not wide enough to keep them clear of what it shows."""
        if self.short():
            return QRect(0, 0, max(self.width(), 40), self.height())
        width = self.width() - (ROOM_FOR_PILES if self.width() < WIDE_STAGE else 0)
        return QRect(0, 0, max(width, 40), self.height())

    def _size(self) -> tuple[int, int]:
        """The size of a card on the stage, by the room there is."""
        zone = self.content()
        names = ("wide", "stage", "mid", "hand") if zone.height() >= 270 else ("stage", "mid", "hand")
        if self.short():
            names = ("mini",)
        for name in names:
            if zone.width() >= SIZES[name][0] + 30 and zone.height() >= SIZES[name][1] + (4 if self.short() else 90):
                return SIZES[name]
        return SIZES["mini"]

    def _cards_rect(self) -> QRect:
        """Where the cards of the stage go together (where one would go when there is none)."""
        width, height = self._size()
        count = max(len(self._cards), 1)
        across = count * width + (count - 1) * 6
        zone = self.content()
        if self.short():                               # at the right, and the sentence has the rest to itself
            return QRect(zone.right() - 8 - across + 1, zone.center().y() - height // 2, across, height)
        return QRect(zone.center().x() - across // 2, zone.center().y() - height // 2 + 8, across, height)

    def _place(self) -> None:
        cards = self._cards_rect()
        width, height = self._size()
        fits = not self.short() or cards.height() <= self.height()
        for index, (face, card) in enumerate(zip(self._faces, self._cards + [None] * len(self._faces))):
            face.setFixedSize(width, height)
            face.move(cards.left() + index * (width + 6), cards.top())
            face.setVisible(card is not None and fits)

    def resizeEvent(self, _event) -> None:
        self._place()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setPen(QPen(_colour("border"), 1))
        painter.setBrush(_colour("table"))
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 26, 26)
        zone = self.content()
        cards = self._cards_rect()
        if self.short():
            words = QRect(6, 2, max(40, cards.left() - 12), self.height() - 4)
            sentence = QRect(words.left(), words.top(), words.width(), max(20, words.height() * 3 // 5))
            targets = QRect(words.left(), sentence.bottom() + 1, words.width(), max(0, words.height() - sentence.height() - 1))
        else:
            sentence = QRect(zone.left() + 6, max(8, cards.top() - 96), zone.width() - 12, max(20, min(90, cards.top() - 14)))
            targets = QRect(zone.left() + 6, cards.bottom() + 9, zone.width() - 12, 96)
        font = QFont(self.font())
        font.setPixelSize(13 if sentence.width() < 150 else 15)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(_colour("text"))
        painter.drawText(sentence, Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, self._text or NO_CUE)
        if self._targets:
            font.setPixelSize(14)
            font.setBold(self._damage)
            painter.setFont(font)
            painter.setPen(_colour("danger") if self._damage else _colour("muted"))
            painter.drawText(targets, Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self._targets)


class Piles(QWidget):
    """The draw pile, as a stack with how many cards are left in it, and the top of the discard pile."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(PILES)
        self._deck = 0
        self._count = 0
        self._face = CardFace("mini", self)
        self._face.move(62, 0)

    def set_piles(self, table: dict) -> None:
        self._deck = table["deck"]
        self._count = table["discard_count"]
        self._face.set_card(table["discard_top"])
        self.setToolTip(f"牌堆还剩 {self._deck} 张；弃牌堆 {self._count} 张")
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        back, edge = QColor("#223c60"), QColor("#6f8fc4")
        for step in (4, 2):
            painter.setPen(QPen(edge, 1))
            painter.setBrush(back)
            painter.drawRoundedRect(QRectF(0.5 + step, 4.5 - step, 52, 74), 5, 5)
        painter.setPen(QPen(edge, 1.2))
        painter.setBrush(back)
        painter.drawRoundedRect(QRectF(0.5, 4.5, 52, 74), 5, 5)
        painter.setPen(Qt.NoPen)
        painter.setBrush(_colour("accent"))
        middle = QPointF(26.5, 41.5)
        painter.drawPolygon([middle + QPoint(0, -11), middle + QPoint(9, 0), middle + QPoint(0, 11),
                             middle + QPoint(-9, 0)])
        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(_colour("muted"))
        painter.drawText(QRect(0, 80, 58, 14), Qt.AlignHCenter | Qt.AlignVCenter, f"牌堆 {self._deck}")
        painter.drawText(QRect(58, 80, 60, 14), Qt.AlignHCenter | Qt.AlignVCenter, f"弃牌 {self._count}")


class TableView(QWidget):
    """The seats besides mine, the stage and the piles.  ``set_model`` shows a model of ``presenter.game_view``;
    ``set_choosing`` says which seats can be clicked for what is chosen.  ``clicked`` carries the id of a seat whose
    plate was clicked."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plates: list[SeatPlate] = []
        self._stage = Stage(self)
        self._piles = Piles(self)
        self.setMinimumSize(240, 220)

    def plates(self) -> list[SeatPlate]:
        """The plates on the table, in the order of play."""
        return [plate for plate in self._plates if not plate.isHidden()]

    def plate(self, seat_id: str) -> SeatPlate | None:
        """The plate of the seat ``seat_id``, or None when there is none."""
        for plate in self.plates():
            if plate.seat() is not None and plate.seat()["id"] == seat_id:
                return plate
        return None

    def set_choosing(self, targetable: list[str], targeted: list[str] = ()) -> None:
        """``targetable``: the seats that can be clicked for what is chosen now; ``targeted``: those that are chosen."""
        for plate in self._plates:
            plate.set_choosing(plate.seat() is not None and plate.seat()["id"] in targetable,
                               plate.seat() is not None and plate.seat()["id"] in targeted)

    def two_rows(self) -> bool:
        """Whether three seats or more stand in two columns (the table is tall enough) or in a row along the top."""
        return self.height() >= TWO_ROWS

    def set_model(self, model: dict) -> None:
        others = sorted((seat for seat in model["seats"] if not seat["me"]), key=lambda seat: seat["order"])
        while len(self._plates) < len(others):
            plate = SeatPlate(self)
            plate.clicked.connect(self.clicked)
            self._plates.append(plate)
        for plate in self._plates[len(others):]:
            plate.hide()
        for plate, seat in zip(self._plates, others):
            plate.show()
            plate.set_seat(seat, model["identities"])
        names = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
        self._stage.set_stage(model["stage"], names)
        self._piles.set_piles(model["table"])
        if model["stage"]["damage"]:
            for seat_id in model["stage"]["targets"]:
                plate = self.plate(seat_id)
                if plate is not None:
                    plate.hit(model["stage"]["text"])
        self._relayout()

    def _relayout(self) -> None:
        width, height = self.width(), self.height()
        if width <= 1 or height <= 1:
            return                                     # not laid out yet: resizeEvent will come
        plates = self.plates()
        count = len(plates)
        across = WIDTH + GAP
        if count == 1:
            places = [QPoint((width - WIDTH) // 2, 0)]
        elif count == 2:
            middle = (height - HEIGHT) // 2           # one on each side, in the middle of the table's height
            places = [QPoint(0, middle), QPoint(width - WIDTH, middle)]
        elif height >= TWO_ROWS:
            # two columns, each packed and centred: the seats after mine on the left, the first of them at the bottom;
            # those before mine on the right, from the top down
            after_me = (count + 1) // 2
            left_top = (height - (after_me * HEIGHT + (after_me - 1) * GAP)) // 2
            right_top = (height - ((count - after_me) * HEIGHT + (count - after_me - 1) * GAP)) // 2
            places = []
            for index in range(count):
                if index < after_me:
                    places.append(QPoint(0, left_top + (after_me - 1 - index) * (HEIGHT + GAP)))
                else:
                    places.append(QPoint(width - WIDTH, right_top + (index - after_me) * (HEIGHT + GAP)))
        else:
            # a table too short for two seats over each other: a row along the top from the left, the piles at the
            # right end of it, and the stage under them
            places = [QPoint(index * across, 0) for index in range(count)]
        for plate, place in zip(plates, places):
            plate.move(place)
        # the stage is what is left of the table once the seats stand where they do: between the two sides, or
        # under the seat over the middle or the row along the top
        between = count == 2 or (count >= 3 and height >= TWO_ROWS)
        under = 0 if between else HEIGHT + GAP
        stage = QRect(across if between else 0, under, width - (2 * across if between else 0), height - under)
        self._stage.setGeometry(stage)
        if under and count * across - GAP + GAP + PILES.width() <= width:
            self._piles.move(width - PILES.width() - 8, (HEIGHT - PILES.height()) // 2)   # the right end of the row
        else:
            self._piles.move(max(stage.left(), stage.right() - PILES.width() - 8),
                             max(stage.top(), stage.bottom() - PILES.height() - 8))

    def resizeEvent(self, _event) -> None:
        self._relayout()

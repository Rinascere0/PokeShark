"""The table: the other seats around the middle where the action being shown stands, and the two piles.

Where a seat is put follows the order of play.  Seen from my seat (under the table, in the strip of my hand),
the seat after mine is at my left, the one after it at the top left, the one before mine at my right.  The four
corners fit only on a wide table; otherwise the seats stand in a column on each side.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QWidget

from . import theme
from .card import SIZES, CardFace
from .seat import BOTTOM, FULL_WIDTH, HEAD, ROW, SeatPlate

GAP = 8
STAGE_LEAST = 300
"""The least width of the stage between seats that stand in the four corners."""
COMPACT_BELOW = 2 * FULL_WIDTH + 240 + 2 * GAP
"""A table narrower than this has compact seats: narrower, and one row of chips at the most, so that the stage
between them keeps its room."""
CHIPS_BELOW = 2 * (HEAD + BOTTOM + ROW) + GAP + 160
"""A compact table shorter than this (about 326) has seats without chips, so that the stage keeps its room."""
PILES = QSize(118, 94)
ROOM_FOR_PILES = 134
WIDE_STAGE = 470
NARROW = 300
"""A stage narrower than this cannot have the piles beside what it shows: they stand in a strip under it."""
SENTENCE_HEIGHT = 40
"""How much room the sentence of a narrow stage has over its card (two lines)."""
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
            face.setVisible(card is not None)
        self._place()
        self.update()

    def stacked(self) -> bool:
        """Whether the stage is too narrow to have the piles beside what it shows: they stand in a strip under it,
        and the sentence, the card and the targets go across its whole width, one under the other."""
        return self.width() < NARROW

    def content(self) -> QRect:
        """Where the sentence, the cards and the targets go: the stage, less the strip the piles stand in when it is
        narrow, and less the corner they stand in when it is a little wider than that but not wide."""
        if self.stacked():
            return QRect(0, 0, max(self.width(), 40), max(self.height() - PILES.height() - 8, 40))
        width = self.width() - (ROOM_FOR_PILES if self.width() < WIDE_STAGE else 0)
        return QRect(0, 0, max(width, 40), self.height())

    def _size(self) -> tuple[int, int]:
        """The size of a card on the stage, by the room there is."""
        zone = self.content()
        names = ("wide", "stage", "mid", "hand") if zone.height() >= 270 else ("stage", "mid", "hand")
        for name in names:
            if zone.width() >= SIZES[name][0] + 30 and zone.height() >= SIZES[name][1] + (54 if self.stacked() else 90):
                return SIZES[name]
        return SIZES["mini"]

    def _top(self) -> int:
        """Where the cards of the stage begin, from the top of it."""
        if self.stacked():
            return SENTENCE_HEIGHT + 8                 # under the sentence
        card_height = self._size()[1] if self._cards else SIZES["mini"][1]
        return self.content().center().y() - card_height // 2 + 8

    def _place(self) -> None:
        if not self._cards:
            return
        card_width, card_height = self._size()
        for face in self._faces:
            face.setFixedSize(card_width, card_height)
        zone = self.content()
        left = zone.center().x() - (len(self._cards) * card_width + (len(self._cards) - 1) * 6) // 2
        for index, face in enumerate(self._faces):
            face.move(left + index * (card_width + 6), self._top())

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
        top = self._top()
        _, card_height = self._size() if self._cards else (0, SIZES["mini"][1])
        if self.stacked():
            sentence = QRect(6, 4, self.width() - 12, SENTENCE_HEIGHT)
            under = top + card_height + 6
            targets = QRect(6, under, self.width() - 12, max(20, zone.bottom() - under + 1))
        else:
            sentence = QRect(zone.left() + 6, max(8, top - 96), zone.width() - 12, max(20, min(90, top - 14)))
            targets = QRect(zone.left() + 6, top + card_height + 8, zone.width() - 12, 96)
        font = QFont(self.font())
        font.setPixelSize(13 if zone.width() < 150 else 15)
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
    """The seats besides mine, the stage and the piles.  ``set_model`` shows a model of ``presenter.game_view``."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plates: list[SeatPlate] = []
        self._stage = Stage(self)
        self._piles = Piles(self)
        self._compact = False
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

    def compact(self) -> bool:
        """Whether the seats are drawn compact (the table is narrow)."""
        return self._compact

    def set_model(self, model: dict) -> None:
        others = sorted((seat for seat in model["seats"] if not seat["me"]), key=lambda seat: seat["order"])
        while len(self._plates) < len(others):
            self._plates.append(SeatPlate(self))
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
        self._compact = width < COMPACT_BELOW
        # on a narrow table the seats are compact; on one that is also short they have no chips
        short = height < CHIPS_BELOW
        for plate in plates:
            plate.set_compact(self._compact, chips=not (self._compact and short))
        self._chips_shown = not (self._compact and short)
        plate_width = plates[0].plate_width() if plates else 0
        # every seat is as tall as the tallest, so that they stand in a grid
        plate_height = max((plate.heightForWidth(plate_width) for plate in plates), default=0)
        for plate in plates:
            plate.setFixedSize(plate_width, plate_height)
        across, down = plate_width + GAP, plate_height + GAP
        if count == 1:
            places = [QPoint((width - plate_width) // 2, 0)]
        elif count == 2:
            middle = (height - plate_height) // 2
            places = [QPoint(0, middle), QPoint(width - plate_width, middle)]
        elif count >= 3:
            # the four corners when the stage between them keeps its least width; a table too short for two
            # seats over each other has them in the corners too
            if width >= 2 * plate_width + STAGE_LEAST + 2 * GAP or height < 2 * plate_height + GAP:
                places = [QPoint(0, height - plate_height), QPoint(0, 0), QPoint(width - plate_width, 0),
                          QPoint(width - plate_width, height - plate_height)][:count]
            else:
                # two columns, each centred: the seats after mine on the left, the first of them at the bottom;
                # those before mine on the right, from the top down
                after_me = (count + 1) // 2
                top = (height - (after_me * plate_height + (after_me - 1) * GAP)) // 2
                places = []
                for index in range(count):
                    if index < after_me:
                        places.append(QPoint(0, top + (after_me - 1 - index) * (plate_height + GAP)))
                    else:
                        places.append(QPoint(width - plate_width, top + (index - after_me) * (plate_height + GAP)))
        else:
            places = []
        for plate, place in zip(plates, places):
            plate.move(place)
        at_left = any(place.x() == 0 for place in places)
        at_right = any(place.x() == width - plate_width for place in places)
        at_top = any(place.y() == 0 for place in places)
        at_bottom = any(place.y() == height - plate_height for place in places)
        # the stage is what is left of the table once the seats stand where they do
        stage = QRect(across if at_left else 0, down if at_top else 0,
                      width - (across if at_left else 0) - (across if at_right else 0),
                      height - (down if at_top else 0) - (down if at_bottom else 0))
        self._stage.setGeometry(stage)
        self._piles.move(max(stage.left(), stage.right() - PILES.width() - 8),
                         max(stage.top(), stage.bottom() - PILES.height() - 8))

    def resizeEvent(self, _event) -> None:
        self._relayout()

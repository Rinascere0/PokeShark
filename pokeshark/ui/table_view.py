"""The table: the other seats around the middle where the action being shown stands, and the two piles.

The table is open: the stage -- the sentence of an action, its cards and whom it is for -- stands on the picture of the
table with no panel round it (the user's UI review of 2026-12-11 asked for the frame to go), and the piles stand at the
left of it, at the top.  Where a seat is put follows the order of play, seen from my seat under the table
(``TableView._choose`` says which way by the room there is):

* on a table tall enough for a row of whole cards with the stage under it (``TOP_ROW``) the other seats stand in a row
  along the top, the first seat after mine at the right (the order of play reads counter-clockwise on the table, the rule
  of 2026-12-16: my next seat is the one to my right, as at a real table where play runs counter-clockwise), and the
  stage has the rest of the table under them; the piles stand at the left end of the row (``ROW``), or in the stage when
  the row leaves no room (``TOP``);
* when that row does not fit the width, three seats or more stand in two columns instead: the seats after mine at the
  right, the first of them at the bottom; those before mine at the left, from the top down -- of whole cards where the
  table is tall enough for as many of them over each other as there are, else of compact ones (``COLUMNS``);
* on a table that has not the room for the row, three seats or more stand in two columns of compact cards, or, where
  even two of those do not go over each other, in rows of compact cards along the top (``TOP``);
* one other seat stands at the right edge of a table too short for the row, and the stage has what is left of it
  (``BESIDE``); two stand one on each side, in the middle of the table's height, and the stage is between them
  (``SIDES``) -- whole cards where the table is tall enough for one, else compact ones.

The cards of a seat are ``ui/seat.py``'s.  No card is ever put outside the table: where nothing fits (more seats than
any game of the rules has, on a small table) the columns are fanned, each card as far from the next as the table allows.
"""

from __future__ import annotations

from collections.abc import Callable

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QGraphicsOpacityEffect, QWidget

from . import art, theme
from .card import SIZES, CardFace
from .fx import SETTLED, SETTLED_OPACITY, SETTLE_MS
from .seat import COMPACT, STANDARD, SeatPlate, size_of

GAP = 8
PILES = QSize(118, 94)
ROW_PILES = GAP + PILES.width()
"""The room the piles take at the left end of a row of seats."""
SHORT = 150
"""A stage shorter than this cannot have the sentence over its cards and the targets under them: the sentence and the
targets stand at its left and the cards at its right."""
NO_CUE = "对局开始"
ROW, COLUMNS, SIDES, BESIDE, TOP = "row", "columns", "sides", "beside", "top"
"""How the seats stand: in a row of whole cards along the top (the piles at its left end); in two columns; one on each
side of the stage; one at the right edge of the table; in rows along the top with the piles in the stage."""
TOP_ROW = size_of(STANDARD).height() + GAP + SHORT
"""A table at least this tall has the seats in a row of whole cards along the top, with a stage under them."""
ROOM_FOR_PILES = PILES.width() + GAP
"""How much of the left of the stage the piles take when they stand in it."""
PILES_AT = 8
"""How far the piles stand from the corner of the stage."""


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


def hit_words(model: dict, seat_id: str) -> str:
    """What is written for a moment on the card of the seat ``seat_id`` that lost vigour: what the rules said of it,
    without its own name -- the card is its own (``stage["lines"]``, 2026-12-13) --, or the word of the action where
    nothing was said (a model written before there were lines)."""
    stage = model["stage"]
    return (stage.get("lines") or {}).get(seat_id) or stage.get("line") or stage["text"]


class Stage(QWidget):
    """The middle of the table: the action being shown -- a sentence, the cards of it, whom it is for.  An
    action without cards of its own (how an answer came out) leaves the cards of the one before standing.  It paints
    its words and its cards on the table, and nothing else.  The cards of a settlement that is done stand half-seen
    (``set_stage``, 2026-12-20)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._text = ""
        self._targets = ""
        self._damage = False
        self._kind = None                   # the kind of the cue the stage shows (the draw and the discard fly)
        self._cards: list[dict] = []
        self._settled = False               # the cards on the stage are a settlement that is done
        self._opacity = 1.0                 # how seen they are now
        self._fading = None                 # the clock of their going half-seen, while they do
        self._live, self._ms = None, None   # whether anything moves on the page, and how long a motion lasts (``set_live``)
        self._inside = False                 # whether the piles stand in the stage (``set_piles_inside``)
        self._faces = [CardFace("stage", self) for _ in range(3)]
        for face in self._faces:
            face.hide()

    def set_live(self, live: Callable[[], bool], ms: Callable[[int], int]) -> None:
        """``live`` says whether anything moves on the page now, and ``ms`` how long a motion of so many milliseconds
        lasts there (``Fx.on``, ``Fx.ms``): where nothing moves, the cards of the stage change how seen they are at
        once -- a page whose pauses are not real shows its state, a test reads it."""
        self._live, self._ms = live, ms

    def set_stage(self, stage: dict, names: dict, *, playing: bool = False) -> None:
        """``playing``: the person's own play phase is waited for -- nothing is being resolved then."""
        # what the stage carries is the model's pair, all of it (2026-12-19, the user's word: the stage showed too
        # many cards): the model itself keeps what an exchange before it left -- the page takes the model's word
        self._cards = list(stage["cards"])[:len(self._faces)]
        # a settlement that is done (2026-12-20, the user's word: 结算完成的牌淡出为半透明): while the stage shows how an
        # action came out (fx.SETTLED), or the person's play phase is waited for, the cards stand half-seen -- an
        # exchange in progress (a card used, an answer to it, a damage told in the middle of it) stands whole
        self._settled = stage["kind"] in SETTLED or playing
        self._text = stage["text"] or ""
        self._damage = bool(stage["damage"])
        self._kind = stage["kind"]
        targets = [names.get(target, target) for target in stage["targets"]]
        if self._damage:
            self._targets = "　".join(targets + [self._text]).strip()
        else:
            self._targets = "→ " + "、".join(targets) if targets else ""
        for face, card in zip(self._faces, self._cards + [None] * len(self._faces)):
            face.set_card(card)
        self._settle()
        self._place()
        self.update()

    def _settle(self) -> None:
        """The cards of the stage go to the opacity of its state: fading where anything moves on the page -- the change
        is to be seen (2026-12-20) --, at once where nothing does."""
        want = SETTLED_OPACITY if self._settled else 1.0
        if self._fading is not None:
            self._fading.stop()
            self._fading.deleteLater()
            self._fading = None
        shown = any(not face.isHidden() for face in self._faces)
        if not shown or abs(self._opacity - want) < 0.001 or self._live is None or not self._live():
            self._opacity = want
            self._paint_opacity()
            return
        start = self._opacity
        clock = QVariantAnimation(self)
        clock.setStartValue(0.0)
        clock.setEndValue(1.0)
        clock.setDuration(self._ms(SETTLE_MS) if self._ms is not None else SETTLE_MS)
        clock.valueChanged.connect(lambda value: self._see(start + (want - start) * float(value)))
        clock.finished.connect(lambda: self._see(want))
        self._fading = clock
        clock.start()

    def _see(self, opacity: float) -> None:
        """The cards of the stage are ``opacity`` seen (1 whole, ``SETTLED_OPACITY`` half)."""
        self._opacity = float(opacity)
        self._paint_opacity()

    def _paint_opacity(self) -> None:
        for face in self._faces:
            effect = face.graphicsEffect()
            if not isinstance(effect, QGraphicsOpacityEffect):
                effect = QGraphicsOpacityEffect(face)
                face.setGraphicsEffect(effect)
            effect.setOpacity(self._opacity)

    def cards(self) -> list[dict]:
        """The cards the stage shows now."""
        return list(self._cards)

    def shown(self, card_id: str) -> CardFace | None:
        """The face that shows the card ``card_id`` on the stage, or None when none does."""
        return next((face for face in self._faces if face.card() is not None and face.card()["id"] == card_id), None)

    def set_piles_inside(self, inside: bool) -> None:
        """Say whether the piles stand in the stage: what it shows keeps clear of their corner then."""
        if inside != self._inside:
            self._inside = inside
            self._place()
            self.update()

    def short(self) -> bool:
        """Whether the stage is too short to have the sentence over its cards and the targets under them: the sentence
        and the targets stand at its left, the cards at its right."""
        return self.height() < SHORT

    def content(self) -> QRect:
        """Where the sentence, the cards and the targets go: the stage, less the corner the piles stand in (its top
        left, since the seats turned -- the rule of 2026-12-16)."""
        left = ROOM_FOR_PILES if self._inside else 0
        return QRect(left, 0, max(self.width() - left, 40), self.height())

    def _size(self) -> tuple[int, int]:
        """The size of a card on the stage, by the room there is."""
        zone = self.content()
        names = ("wide", "stage", "mid") if zone.height() >= 270 else ("stage", "mid")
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
        # the words stand on the table itself: a soft shadow under each keeps them readable over its picture
        painter.setPen(QColor(0, 0, 0, 170))
        painter.drawText(sentence.translated(0, 1), Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, self._text or NO_CUE)
        painter.setPen(_colour("text"))
        painter.drawText(sentence, Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, self._text or NO_CUE)
        if self._targets:
            font.setPixelSize(14)
            font.setBold(self._damage)
            painter.setFont(font)
            painter.setPen(QColor(0, 0, 0, 150))
            painter.drawText(targets.translated(0, 1), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self._targets)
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

    def deck_rect(self, host: QWidget) -> QRect:
        """Where the deck stands, in the pixels of ``host``: what a drawn card flies from (the draw phase)."""
        return QRect(self.mapTo(host, QPoint(0, 0)) + QPoint(0, 4), QSize(52, 74))

    def discard_rect(self, host: QWidget) -> QRect:
        """Where the top of the discard pile stands, in the pixels of ``host``: what a discarded card flies to."""
        return QRect(self._face.mapTo(host, QPoint(0, 0)), self._face.size())

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        pictures = art.of(self)
        back = pictures.scaled(pictures.address("card_back"), QSize(52, 74), self.devicePixelRatioF()) \
            if pictures is not None else None
        if back is not None:
            # the theme has a picture of a card back: the pile is a stack of three
            for step in (4, 2, 0):
                painter.drawPixmap(QPointF(step, 4 - step), back)       # whole pixels: a picture drawn smooth
        else:
            edge = QColor("#6f8fc4")
            painter.setPen(QPen(edge, 1))
            painter.setBrush(QColor("#223c60"))
            for step in (4, 2):
                painter.drawRoundedRect(QRectF(0.5 + step, 4.5 - step, 52, 74), 5, 5)
            painter.setPen(QPen(edge, 1.2))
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
    card was clicked.  ``layout_name`` says how the seats stand (the module says)."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plates: list[SeatPlate] = []
        self._stage = Stage(self)
        self._piles = Piles(self)
        self._how = ROW
        self.setMinimumSize(240, 220)

    def plates(self) -> list[SeatPlate]:
        """The cards on the table, in the order of play."""
        return [plate for plate in self._plates if not plate.isHidden()]

    def plate(self, seat_id: str) -> SeatPlate | None:
        """The card of the seat ``seat_id``, or None when there is none."""
        for plate in self.plates():
            if plate.seat() is not None and plate.seat()["id"] == seat_id:
                return plate
        return None

    def deck_rect(self, host: QWidget) -> QRect:
        """Where the deck stands, in the pixels of ``host``: what a drawn card flies from (the draw phase)."""
        return self._piles.deck_rect(host)

    def discard_rect(self, host: QWidget) -> QRect:
        """Where the top of the discard pile stands, in the pixels of ``host``: what a discarded card flies to."""
        return self._piles.discard_rect(host)

    def layout_name(self) -> str:
        """How the seats stand: ``ROW``, ``COLUMNS``, ``SIDES``, ``BESIDE`` or ``TOP``."""
        return self._how

    def stage(self) -> Stage:
        return self._stage

    def set_choosing(self, targetable: list[str], targeted: list[str] = ()) -> None:
        """``targetable``: the seats that can be clicked for what is chosen now; ``targeted``: those that are chosen."""
        for plate in self._plates:
            plate.set_choosing(plate.seat() is not None and plate.seat()["id"] in targetable,
                               plate.seat() is not None and plate.seat()["id"] in targeted)

    def set_live(self, live: Callable[[], bool], ms: Callable[[int], int]) -> None:
        """Whether anything moves on the page, and how long a motion lasts there: for the stage's cards going
        half-seen (``Stage.set_live``)."""
        self._stage.set_live(live, ms)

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
        self._stage.set_stage(model["stage"], names, playing=(model.get("request") or {}).get("kind") == "play")
        self._piles.set_piles(model["table"])
        if model["stage"]["damage"]:
            for seat_id in model["stage"]["targets"]:
                plate = self.plate(seat_id)
                if plate is not None:
                    plate.hit(hit_words(model, seat_id))
        self._relayout()

    @staticmethod
    def _rows(count: int, across: int, width: int) -> tuple[int, int]:
        """Rows of ``count`` cards ``across`` wide along the top of a table ``width`` wide, as many on a row as fit: how
        many rows, and how many cards on a full one."""
        per_row = max(1, (width + GAP) // (across + GAP))
        return -(-count // per_row), min(per_row, count)

    @classmethod
    def _choose(cls, count: int, width: int, height: int) -> tuple[str, str]:
        """How ``count`` seats stand on a table ``width`` by ``height``, and of which kind their cards are (``ROW`` ...
        ``TOP``; ``ui.seat.STANDARD`` or ``ui.seat.COMPACT``).  Whole cards wherever they fit: in a row along the top
        (with the piles) on a table tall enough for the stage under them, else in two columns where two or more of them go
        over each other; a table that has not the room for those has compact cards -- in two columns, or in rows along
        the top, as few as leave a stage --; and where even those do not fit (many seats on a small table: no game of
        the rules has more than four seats besides mine) two columns of compact cards, fanned so that each is seen."""
        big, small = size_of(STANDARD), size_of(COMPACT)
        row_fits = count * big.width() + (count - 1) * GAP <= width          # a row of whole cards fits the width
        if height >= TOP_ROW and row_fits:
            if count * big.width() + (count - 1) * GAP + ROW_PILES <= width:
                return ROW, STANDARD                         # ... and the piles stand at the right end of it
            return TOP, STANDARD                             # the piles stand in the stage
        if count >= 3:
            rows = (count + 1) // 2                          # two columns: as many cards over each other
            for kind, card in ((STANDARD, big), (COMPACT, small)):
                if rows * card.height() + (rows - 1) * GAP <= height:
                    return COLUMNS, kind
            if count * small.width() + (count - 1) * GAP <= width:
                return TOP, COMPACT                          # a table too short for two cards over each other
            top_rows, _per_row = cls._rows(count, small.width(), width)
            if top_rows * (small.height() + GAP) + SHORT <= height:
                return TOP, COMPACT                          # more seats than one row holds: rows along the top
            return COLUMNS, COMPACT                          # fanned: ``_relayout`` keeps each card seen
        if count == 2:
            return SIDES, STANDARD if height >= big.height() else COMPACT
        if count == 1:
            return BESIDE, STANDARD if height >= big.height() else COMPACT
        return TOP, COMPACT                                  # a table too short for two cards over each other

    def _relayout(self) -> None:
        width, height = self.width(), self.height()
        if width <= 1 or height <= 1:
            return                                     # not laid out yet: resizeEvent will come
        plates = self.plates()
        count = len(plates)
        how, kind = self._choose(count, width, height)
        card = size_of(kind)
        across, down = card.width(), card.height()
        places: list[QPoint] = []
        inside = True                                  # whether the piles stand in the stage
        if how in (ROW, TOP):
            # rows along the top -- in one row of whole cards the seats are spread over the width, less what the piles
            # take at its left end when they stand there --, the first seat after mine at the right (the order of play
            # reads counter-clockwise on the table, the rule of 2026-12-16); the stage has the rest of the table under
            # them.  (More seats than a row holds stand in as few rows as fit: no game of the rules has them, a page
            # with many seats is looked at with models made for it.)
            per_row, rows = count, 1
            if how == ROW:
                inside = count * across + (count - 1) * GAP + ROW_PILES > width
                room = width - (0 if inside else ROW_PILES)
                places = [QPoint(round((index + 0.5) * room / count - across / 2), 0) for index in range(count)]
            else:
                rows, per_row = self._rows(count, across, width)
                for index in range(count):
                    row, first = divmod(index, per_row)
                    on_row = min(per_row, count - row * per_row)
                    places.append(QPoint(round((first + 0.5) * width / on_row - across / 2), row * (down + GAP)))
            stage = QRect(0, rows * down + rows * GAP, width, height - rows * down - rows * GAP)
            if not inside:
                self._piles.move(0, 0)
        elif how == COLUMNS:
            # two columns, each packed and centred: the seats after mine on the right, the first of them at the
            # bottom; those before mine on the left, from the top down.  Where the column is taller than the table
            # the cards are fanned: as far apart as the table allows, so that each is seen
            after_me = (count + 1) // 2
            tall = down + GAP
            if after_me * down + (after_me - 1) * GAP > height:
                tall = max(1, (height - down) / max(1, after_me - 1)) if after_me > 1 else tall
            left_top = max(0, (height - (after_me * down + (after_me - 1) * GAP)) // 2)
            right_top = max(0, (height - ((count - after_me) * down + (count - after_me - 1) * GAP)) // 2)
            for index in range(count):
                if index < after_me:
                    places.append(QPoint(0, round(left_top + (after_me - 1 - index) * tall)))
                else:
                    places.append(QPoint(width - across, round(right_top + (index - after_me) * tall)))
            stage = QRect(across + GAP, 0, width - 2 * (across + GAP), height)
        elif how == SIDES:
            middle = (height - down) // 2              # one on each side, in the middle of the table's height
            places = [QPoint(0, middle), QPoint(width - across, middle)]
            stage = QRect(across + GAP, 0, width - 2 * (across + GAP), height)
        else:
            places = [QPoint(0, 0)]                    # BESIDE: at the left edge; the stage has what is right of it
            stage = QRect(across + GAP, 0, width - across - GAP, height)
        # The order of play reads counter-clockwise on the table (the rule of 2026-12-16: the seat after mine to my
        # right, as at a real table where play runs counter-clockwise): what the layouts above computed for the left
        # is mirrored here, the stage with them; the piles keep to the mirrored side (their corner in the stage is
        # its top left).
        places = [QPoint(width - across - place.x(), place.y()) for place in places]
        stage = QRect(width - (stage.x() + stage.width()), stage.y(), stage.width(), stage.height())
        for plate, place in zip(plates, places):
            plate.set_kind(kind)
            plate.move(place)
        self._how = how
        self._stage.setGeometry(stage)
        self._stage.set_piles_inside(inside)
        if inside:
            # the stage's top left corner -- and never outside the table: a stage too short for them (a long line in
            # red over the hand makes one at the least size) has them as low as the table allows
            self._piles.move(max(0, stage.x() + PILES_AT),
                             min(max(stage.top(), 0) + PILES_AT, max(0, height - PILES.height())))

    def resizeEvent(self, _event) -> None:
        self._relayout()

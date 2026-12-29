"""The table: the other seats around the middle where the action being shown stands, and the two piles.

The table is open: the stage -- the sentence of an action, its cards and whom it is for -- stands on the picture of the
table with no panel round it (the user's UI review of 2026-12-11 asked for the frame to go), and the piles stand at the
left of it, at the top.  Where a seat is put follows the order of play, seen from my seat under the table
(``TableView._choose`` says which way by the room there is):

* since 2026-12-20 (the user's UI kit, whose own cards are laid so: 角色区域使用横向信息卡片), on a table that has the
  room for the least of them, the other seats stand as BROAD cards -- the portrait square and as large as the table has
  room for, the name, the vigour and the equipment in a column beside it (``ui/seat.py``, ``broad``) -- in a horseshoe
  round the stage (``AROUND``): with the seats a game has, up to three along the top and up to two down each side, the
  first seat after mine at the bottom of the right side and the circle running counter-clockwise from there, as on the
  phone's own table -- and the stage keeps room under the top row for the card the hand draws (``stage_least``), so that
  the cards of the table and those of the hand are one size;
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

import math
from collections.abc import Callable

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import QGraphicsOpacityEffect, QWidget

from . import art, theme
from .card import SIZES, CardFace
from .fx import SETTLED, SETTLED_OPACITY, SETTLE_MS
from .seat import BROAD_FRAME, COMPACT, PAD, STANDARD, SeatPlate, broad, size_of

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
AROUND = "around"
"""How the seats stand on a table that has the room (since 2026-12-20, the user's UI kit, whose reference lays its cards so:
角色区域使用横向信息卡片): each as a broad card -- its portrait square and as large as the table has room for, its name,
vigour and equipment in a column beside it (``ui.seat.broad``) -- round the stage, as the tall phone's own table has stood
since 2026-12-18: a row along the top, a column at the right and one at the left (``around_split``).  The order of play
reads counter-clockwise, from my right hand: the first seat after mine at the bottom of the right side, that side filling
upwards, then the top row from the right to the left, then the left side from the top down.  The piles stand in the stage's
corner, at the top left (where the kit's own reference puts them)."""
BROAD_LEAST = 64
"""The least portrait a broad card is drawn with: on a table that has not the room for that, the seats stand as they stood
before (a row, columns, rows of compact cards)."""
BROAD_MOST = 176
"""The largest portrait a broad card is drawn with (a card 332 x 188): a third of a table 1044 wide, and more than the kit's
own demo draws (its opponent's portrait is 85 to 122)."""
BROAD_ROOM, BROAD_DOWN = BROAD_FRAME + 2 * PAD, 12 + 2 * PAD
"""What the widget of a broad card is wider and taller than its portrait: the card's own frame (``ui.seat.BROAD_FRAME``)
and its room round it."""
STAGE_SIDE = 300
"""The least width of the stage between the two sides of the horseshoe: the piles stand in its corner (126) and what it
shows has the rest -- a card of the stage (104) with room round it."""
BROAD_STEP = 16
"""By how much the portrait of a broad card has to grow for the horseshoe to give up the tall phone's own way for another
(``around_split``): the sizes are compared in steps of this, so that a card a few pixels larger does not put the seats
another way on one table than on the next."""
PILL = 12
"""What the pill of the stage's sentence (``Stage.paintEvent``) takes over its bare words: the least the horseshoe leaves
the stage under its cards is ``SHORT`` and this (``stage_least``)."""
PILL_SIDE, PILL_TOP = 16, PILL // 2
"""From the words to the edge of the pill: at its sides, and over and under them (the kit's own notice)."""
STAGE_ROOM = 90
"""What the stage keeps over a card it draws and under it: its sentence over the cards and the targets under them (the
rule of ``Stage._size``)."""
STAGE_WIDE = SIZES["wide"][1] + STAGE_ROOM
"""How tall the stage has to be to draw the wide card (270).  On a page tall enough for the wide card (``hand.WIDE_LEAST``)
the horseshoe leaves the stage this much (``stage_least``), so that the stage's card and the hand's are one size wherever
the hand's is the wide card (2026-12-20, the user's word: 和牌桌上的对齐)."""
STAGE_HAND = SIZES["stage"][1] + STAGE_ROOM
"""How tall it has to be to draw the hand's own card (104 x 146): on any other page the horseshoe leaves the stage this
much, for the same reason; where that would leave less than the least broad card, ``SIZES["mid"]`` and ``STAGE_ROOM`` (the
stage's middle card, 84 x 118); where even that would (the least size of the page), ``SHORT`` and ``PILL`` -- there the
stage draws the mini card (``stage_least``)."""
UP_SIDE = 2
"""How many seats a side of the horseshoe holds at the most."""
PHONE_SPLIT = {1: (1, 0, 0), 2: (2, 0, 0), 3: (2, 1, 0), 4: (3, 1, 0), 5: (3, 1, 1), 6: (3, 2, 1)}
"""Where the tall phone's table puts the seats, by the count of foes (``SEAT_CELLS`` of shark.js): the top row, the right
side and the left.  From seven on the top row takes the rest, two on each side."""


def phone_split(count: int) -> tuple[int, int, int]:
    """Where ``count`` seats stand on the tall phone's table (``PHONE_SPLIT``): the top row, the right side and the left."""
    return (count - 2 * UP_SIDE, UP_SIDE, UP_SIDE) if count > 6 else PHONE_SPLIT[count]


def horseshoes(count: int) -> list[tuple[int, int, int]]:
    """Every way ``count`` seats can stand round the stage: how many on the top row, at the right and at the left -- up to
    ``UP_SIDE`` on a side, and the right side never behind the left (a way and its mirror are one)."""
    return [(count - right - left, right, left)
            for right in range(UP_SIDE + 1) for left in range(right + 1) if count - right - left >= 1]


def stage_least(height: int, wide: bool) -> int:
    """How much of a table ``height`` tall the horseshoe leaves the stage under its top row: room for the card the hand
    draws on that page -- the wide one on a page tall enough for it (``wide``: ``STAGE_WIDE``), else the hand's own
    (``STAGE_HAND``) --, so that the cards of the table and those of the hand are one size (2026-12-20, the user's word:
    和牌桌上的对齐); where that would leave less than the least broad card, room for the middle card, and where even that
    would, ``SHORT`` and ``PILL`` (the least size of the page).  (``stageLeast`` of shark.js.)"""
    for name in (("wide",) if wide else ()) + ("stage", "mid"):
        room = SIZES[name][1] + STAGE_ROOM
        if height - GAP - room - BROAD_DOWN >= BROAD_LEAST:
            return room
    return SHORT + PILL


def _room_of(top: int, right: int, left: int, width: int, height: int, wide: bool = False) -> float:
    """The portrait a broad card has on a table ``width`` by ``height`` with the seats standing ``top`` on the top row,
    ``right`` and ``left`` on its sides: the largest that leaves every card on its place -- the top row across the width,
    with a stage of ``stage_least`` under it; a side's cards over each other from under the top row to the foot of the
    table, the taller side saying how many rows that is; and a stage of ``STAGE_SIDE`` between the sides.  (``shark.js``
    computes the same numbers in the same order: the tests compare what the two say for every room.)"""
    sides = max(right, left)
    across = (width - (top - 1) * GAP) / top - BROAD_ROOM
    under_top = height - GAP - stage_least(height, wide) - BROAD_DOWN              # the top row, with the stage under it
    column = (height - sides * GAP) / (sides + 1) - BROAD_DOWN      # a side: its cards over each other, under the top row
    between = (width - STAGE_SIDE) / max(1, bool(right) + bool(left)) - BROAD_ROOM - GAP
    return min(across, under_top, column, between)


def around_split(count: int, width: int, height: int, wide: bool = False) -> tuple[int, int, int]:
    """Where ``count`` seats stand round the stage on a table ``width`` by ``height`` (one of ``horseshoes``): the way that
    leaves the largest portrait for every card (``_room_of``); where more than one way leaves the same, the tall phone's
    own way (``phone_split``), then the one whose sides hold as many as each other, then the one with the most on its top
    row, and the sizes are compared no larger than ``BROAD_MOST`` and in steps of ``BROAD_STEP``.  So the seats stand as on
    the phone wherever that leaves a card as large as any other way would within a step, and three in a row, or two over
    one, only where the table is too wide and short, or too narrow, for that."""
    phone = phone_split(count)
    return min(horseshoes(count), key=lambda way: (-math.floor(min(_room_of(*way, width, height, wide), BROAD_MOST) / BROAD_STEP),
                                                  way != phone, abs(way[1] - way[2]), -way[0]))


def broad_portrait(count: int, width: int, height: int, wide: bool = False) -> int:
    """How large the portrait of a broad card is for ``count`` seats on a table ``width`` by ``height``: the largest that
    the best horseshoe (``around_split``) leaves whole.  What is left under ``BROAD_LEAST`` says that the table has not
    the room (the caller compares)."""
    return math.floor(_room_of(*around_split(count, width, height, wide), width, height, wide))


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


DROP_CAN, DROP_OVER = "can", "over"
"""What the stage says of the card of the hand being dragged (``Stage.set_drop``, 2026-12-25): ``""`` nothing -- the card names a seat
to choose, and the table takes it nowhere --; ``can`` the card can be let go on the table (the stage outlined, what it does written over
the outline); ``over`` the card is over the stage now (the outline lit, and the words say 松开)."""
DROP_INSET = 4
"""How far inside the stage its outline of a place to let a card go stands."""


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
        self._wide = False                   # whether the page is tall enough for the wide card (``set_wide``)
        self._drop, self._drop_words = "", ""    # what the dragged card says of the stage, and what letting it go there does (``set_drop``)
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

    def set_drop(self, state: str, words: str = "") -> None:
        """What the card of the hand being dragged says of the stage (the module says): ``""``, ``DROP_CAN`` or ``DROP_OVER``; ``words``
        is what letting it go on the table does (the words of its action), written over the outline."""
        if state not in ("", DROP_CAN, DROP_OVER):
            raise ValueError(f"no such state of the stage under a dragged card: {state!r}")
        if (state, words) != (self._drop, self._drop_words):
            self._drop, self._drop_words = state, words
            self.update()

    def drop(self) -> str:
        """What the card of the hand being dragged says of the stage now (``set_drop``)."""
        return self._drop

    def drop_zone(self) -> QRect:
        """Where the stage is outlined while a card can be let go on the table."""
        return self.content().adjusted(DROP_INSET, DROP_INSET, -DROP_INSET, -DROP_INSET)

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

    def piles_inside(self) -> bool:
        """Whether the piles stand in the stage -- in the middle of the table, where a card dragged to where it is used can be let go
        (``SharkPage.drag_place``)."""
        return self._inside

    def short(self) -> bool:
        """Whether the stage is too short to have the sentence over its cards and the targets under them: the sentence
        and the targets stand at its left, the cards at its right."""
        return self.height() < SHORT

    def set_wide(self, wide: bool) -> None:
        """Whether the page is tall enough for the wide card (``hand.WIDE_LEAST``: the page says so): then the stage
        draws it where it has the room, as the hand does -- on a page the cards of the table and those of the hand are
        one size (2026-12-20, the user's word: 和牌桌上的对齐).  Under it the stage's largest card is the hand's."""
        if wide != self._wide:
            self._wide = wide
            self._place()
            self.update()

    def content(self) -> QRect:
        """Where the sentence, the cards and the targets go: the stage, less the corner the piles stand in (its top
        left, since the seats turned -- the rule of 2026-12-16)."""
        left = ROOM_FOR_PILES if self._inside else 0
        return QRect(left, 0, max(self.width() - left, 40), self.height())

    def _size(self) -> tuple[int, int]:
        """The size of a card on the stage, by the room there is."""
        zone = self.content()
        names = ("wide", "stage", "mid") if self._wide and zone.height() >= STAGE_WIDE else ("stage", "mid")
        if self.short():
            names = ("mini",)
        for name in names:
            if zone.width() >= SIZES[name][0] + 30 and zone.height() >= SIZES[name][1] + (4 if self.short() else STAGE_ROOM):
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

    def _pill(self, painter: QPainter, sentence: QRect) -> QRect:
        """The pill round the sentence of the stage, as it is drawn in ``sentence`` with the painter's font: the words'
        own box with ``PILL_SIDE`` to either side of it and ``PILL_TOP`` over and under it, kept within the stage's
        content.  The sentence stands in it as it stood (``paintEvent``): centred over the cards, its last line as far
        from them as before, less the pill's foot."""
        ink = painter.boundingRect(sentence, Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, self._text or NO_CUE)
        pill = ink.adjusted(-PILL_SIDE, -PILL_TOP, PILL_SIDE, PILL_TOP)
        zone = self.content()
        if pill.left() < zone.left():
            pill.moveLeft(zone.left())
        if pill.right() > zone.right():
            pill.moveRight(zone.right())
        return pill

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
        font.setPixelSize(13 if sentence.width() < 150 else 14)
        font.setBold(True)
        painter.setFont(font)
        said = self._text or NO_CUE
        pill = None if self.short() else self._pill(painter, sentence)
        if pill is not None:
            # the sentence in a pill (2026-12-20, the user's UI kit: 结算提示做成胶囊): as wide as the words, the table's own
            # green with a thin edge of gold over its picture -- as the kit's own notice; the web page draws the same
            # (``.sk-stage-text`` of shark.css)
            painter.setPen(QPen(QColor(0x98, 0x7c, 0x4d, 0x95), 1))
            painter.setBrush(QColor(0x11, 0x2e, 0x26, 0xde))
            painter.drawRoundedRect(QRectF(pill), 20, 20)
            painter.setPen(_colour("text"))
            painter.drawText(sentence, Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, said)
        else:
            # the words stand on the table itself: a soft shadow under each keeps them readable over its picture
            painter.setPen(QColor(0, 0, 0, 170))
            painter.drawText(sentence.translated(0, 1), Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, said)
            painter.setPen(_colour("text"))
            painter.drawText(sentence, Qt.AlignHCenter | Qt.AlignBottom | Qt.TextWordWrap, said)
        if self._targets:
            font.setPixelSize(14)
            font.setBold(self._damage)
            painter.setFont(font)
            painter.setPen(QColor(0, 0, 0, 150))
            painter.drawText(targets.translated(0, 1), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self._targets)
            painter.setPen(_colour("danger") if self._damage else _colour("muted"))
            painter.drawText(targets, Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self._targets)
        self._paint_drop(painter)

    def _paint_drop(self, painter: QPainter) -> None:
        """A card of the hand is dragged that the table takes (``set_drop``): the stage outlined, dashed in the colour of what can be
        chosen; lit, in the colour of action, while the card is over it.  What letting it go there does is written over the middle of the
        outline's top by ``DropWords``, a widget of the page (since 2026-12-26: painted here it stood under the copy of the card that
        follows the mouse, which covered it)."""
        if not self._drop:
            return
        zone, lit = QRectF(self.drop_zone()), self._drop == DROP_OVER
        colour = _colour("accent" if lit else "target")
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor(colour.red(), colour.green(), colour.blue(), 30 if lit else 12))
        pen = QPen(colour, 2.2 if lit else 1.4)
        if not lit:
            pen.setStyle(Qt.DashLine)
            pen.setDashPattern([3, 2])
        painter.setPen(pen)
        painter.drawRoundedRect(zone, 10, 10)

    def words(self) -> str:
        """What letting the dragged card go on the table does, as ``set_drop`` was given it (``DropWords`` of the page writes it)."""
        return self._drop_words


def drop_pill(zone: QRectF, words: str, font: QFont) -> tuple[QRectF, str, QFont]:
    """What letting a dragged card go on the table does (``words``: ``Stage.words``), written in a pill over the middle of the top of the
    stage's outline ``zone`` (the stage's own pixels): where the pill stands, the words as they fit in it and the letter they are written
    in.  An empty pill where there are no words or the stage is too short for them."""
    if not words or zone.height() < 40:
        return QRectF(), "", font
    font = QFont(font)
    font.setPixelSize(13)
    font.setBold(True)
    metrics = QFontMetrics(font)
    shown = metrics.elidedText(words, Qt.ElideRight, max(0, int(zone.width()) - 44))
    pill = QRectF(metrics.boundingRect(shown)).adjusted(-12.0, -5.0, 12.0, 5.0)
    pill.moveCenter(QPointF(zone.center().x(), zone.top() + 3.0 + pill.height() / 2))
    return pill, shown, font


def paint_drop_pill(painter: QPainter, pill: QRectF, words: str, font: QFont, lit: bool) -> None:
    """The pill of ``drop_pill``: the table's own dark, the words in it -- in the colour of the words of the page while the dragged card is
    over the stage (``lit``), else in the muted one."""
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(8, 26, 22, 225 if lit else 185))
    painter.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
    painter.setFont(font)
    painter.setPen(_colour("text") if lit else _colour("muted"))
    painter.drawText(pill, Qt.AlignCenter, words)


class DropWords(QWidget):
    """The pill of ``drop_pill`` as a widget of its own (``SharkPage._say_drag``): over the top of the stage's outline while a card of the
    hand is dragged that the table takes, and ABOVE the copy of the card that follows the mouse -- the stage painted it below that copy,
    which covered it where the mouse held the copy under it (2026-12-26).  It takes nothing of the mouse."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)        # it paints the pill and nothing else
        self._words, self._font, self._lit, self._shift = "", QFont(), False, QPointF()

    def set_words(self, words: str, font: QFont, lit: bool, shift: QPointF = QPointF()) -> None:
        """The words (as ``drop_pill`` cut them to fit), their letter, whether the dragged card is over the stage, and by how much the
        pill's place in the widget is off its corner at the top left (``SharkPage._say_drag``)."""
        self._words, self._font, self._lit, self._shift = words, QFont(font), lit, QPointF(shift)
        self.update()

    def words(self) -> str:
        return self._words

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        paint_drop_pill(painter, QRectF(self._shift, QSizeF(self.width(), self.height())), self._words, self._font, self._lit)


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
        back = pictures.rounded(pictures.address("card_back"), QSize(52, 74), self.devicePixelRatioF()) \
            if pictures is not None else None
        if back is not None:
            # the theme has a picture of a card back: the pile is a stack of three
            for step in (4, 2, 0):
                painter.drawPixmap(QPointF(step, 4 - step), back)       # whole pixels: a picture drawn smooth
        else:
            edge = _colour("border")
            painter.setPen(QPen(edge, 1))
            painter.setBrush(_colour("card"))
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
    card was clicked; ``role_clicked`` the id of one whose label of role -- the picker of the marks, where the player marks
    the identities by hand (2026-12-29) -- was clicked.  ``layout_name`` says how the seats stand (the module says)."""

    clicked = pyqtSignal(str)
    role_clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._plates: list[SeatPlate] = []
        self._stage = Stage(self)
        self._piles = Piles(self)
        self._how = ROW
        self._wide = False                   # whether the page is tall enough for the wide card (``set_wide``)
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

    def piles(self) -> QWidget:
        """The piles on the table: the deck and the discard pile, part of the middle of the table where a dragged card is let go."""
        return self._piles

    def layout_name(self) -> str:
        """How the seats stand: ``AROUND``, ``ROW``, ``COLUMNS``, ``SIDES``, ``BESIDE`` or ``TOP``."""
        return self._how

    def stage(self) -> Stage:
        return self._stage

    def set_wide(self, wide: bool) -> None:
        """Whether the page is tall enough for the wide card (``hand.WIDE_LEAST``: the page says so).  Then the stage draws
        it where it has the room (``Stage.set_wide``) and the horseshoe leaves the stage that room (``stage_least``): on a
        page the cards of the table and those of the hand are one size (2026-12-20, the user's word: 和牌桌上的对齐)."""
        self._stage.set_wide(wide)
        if wide != self._wide:
            self._wide = wide
            self._relayout()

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
            plate.role_clicked.connect(self.role_clicked)
            self._plates.append(plate)
        for plate in self._plates[len(others):]:
            plate.hide()
        self.set_seats(model)
        names = {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}
        self._stage.set_stage(model["stage"], names, playing=(model.get("request") or {}).get("kind") == "play")
        self._piles.set_piles(model["table"])
        if model["stage"]["damage"]:
            for seat_id in model["stage"]["targets"]:
                plate = self.plate(seat_id)
                if plate is not None:
                    plate.hit(hit_words(model, seat_id))
        self._relayout()

    def set_seats(self, model: dict) -> None:
        """Show every other seat's card of the ``model`` again -- its role, its marks of identity, its vigour -- and nothing else:
        not the stage, not the piles, not what a seat lost.  For a model made again because the marks of identity were set
        (``SharkPage.set_mark``): nothing moved in the game."""
        others = sorted((seat for seat in model["seats"] if not seat["me"]), key=lambda seat: seat["order"])
        for plate, seat in zip(self._plates, others):
            plate.show()
            plate.set_seat(seat, model["identities"], model.get("marks"))

    @staticmethod
    def _rows(count: int, across: int, width: int) -> tuple[int, int]:
        """Rows of ``count`` cards ``across`` wide along the top of a table ``width`` wide, as many on a row as fit: how
        many rows, and how many cards on a full one."""
        per_row = max(1, (width + GAP) // (across + GAP))
        return -(-count // per_row), min(per_row, count)

    @classmethod
    def _choose(cls, count: int, width: int, height: int, wide: bool = False) -> tuple[str, object]:
        """How ``count`` seats stand on a table ``width`` by ``height``, and of which kind their cards are.  On a table
        that has the room for the least broad card (``broad_portrait``) the seats stand in the horseshoe (``AROUND``), each
        as a broad card as large as the table has room for (the measures of the card are what comes back for its kind).
        Else as before the UI kit: whole cards wherever they fit -- in a row along the top (with the piles) on a table
        tall enough for the stage under them, else in two columns where two or more of them go over each other; a table
        that has not the room for those has compact cards -- in two columns, or in rows along the top, as few as leave a
        stage --; and where even those do not fit (many seats on a small table: no game of the rules has more than four
        seats besides mine) two columns of compact cards, fanned so that each is seen."""
        if count:
            portrait = broad_portrait(count, width, height, wide)
            if portrait >= BROAD_LEAST:
                return AROUND, broad(min(portrait, BROAD_MOST))
        return cls._choose_small(count, width, height)

    @classmethod
    def _choose_small(cls, count: int, width: int, height: int) -> tuple[str, str]:
        """How the seats stand on a table that has not the room for broad cards (``ROW`` ... ``TOP``; ``ui.seat.STANDARD``
        or ``ui.seat.COMPACT``)."""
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
        how, kind = self._choose(count, width, height, self._wide)
        card = size_of(kind)
        across, down = card.width(), card.height()
        places: list[QPoint] = []
        inside = True                                  # whether the piles stand in the stage
        if how == AROUND:
            # the horseshoe (the module says): in its final place from the first, for it is the same rule the phone's
            # table reads by -- the first seat after mine at the bottom of my right, up that side, over the top from the
            # right to the left, and down my left.  The top row is spread whole over the width, each card in the middle of
            # its share (the place is cut the same way by shark.js, that the two pages put a card on the same pixel)
            top, right, left = around_split(count, width, height, self._wide)
            for index in range(count):
                if index < right:
                    places.append(QPoint(width - across, height - down - index * (down + GAP)))
                elif index < right + top:
                    place = top - 1 - (index - right)            # on the row, counted from the left
                    places.append(QPoint(math.floor((2 * place + 1) * width / (2 * top) - across / 2 + 0.5), 0))
                else:
                    places.append(QPoint(0, down + GAP + (index - right - top) * (down + GAP)))
            side = (across + GAP) * (bool(left) + bool(right))
            stage = QRect((across + GAP) if left else 0, down + GAP, width - side, height - down - GAP)
        elif how in (ROW, TOP):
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
        if how != AROUND:                             # the horseshoe was laid out in its places from the first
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

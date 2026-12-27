"""My hand: the cards in a row along the bottom of the table.

The cards stand side by side, whole, with a little room between them, as long as they fit (the user's UI review of
2026-12-11 asked for that: until then the hand was always overlapped) -- at the full size where they fit so, else at
one of the smaller sizes of ``WHOLE`` where the whole hand fits at it (92 or 84 wide), in proportion to the room and to
how many there are.  A hand too long for the room at any of them is overlapped at the full size,
each card under the one after it, and every card is told how much of it is seen (``CardFace.set_reveal``): where
enough of a card shows it is drawn as a whole one with its name at the left of what is seen, and where little shows
as a strip (``card.CardFace``); the strips grow narrower when the hand is long.  The row is centred and never wider
than the room there is.

A card that is chosen stands raised out of the row, where it is; a card the mouse rests on, and that can be clicked,
stands a little out of it and over the cards beside it, and shows its whole face while the mouse is on it.

With the left button down on a card that can be clicked, where the mouse goes and where it comes up are told on
(2026-12-25, the user's word: 手牌使用拖动法使用): the page drags the card to where it is used (``ui/page.py``,
``SharkPage._card_dragged``), and while it is dragged the card stands half-seen in its place (``set_dragging``).

While a prompt is answered in the hand whose answers are the person's own cards and some of them are not in the hand
(``presenter.loans_of``: a card the seat has equipped, one lying in its judgement area, one of its piles), those stand
in the row too, on loan: after the cards of the hand, a wider gap before them and a whole card apart, each whole and
marked with where it lies (``CardFace.set_from``).  They are the last cards of ``set_hand``'s list (2026-12-12, the user's
sixth list).  Where more of them are offered than the room holds whole -- seven at the least size of the page, even with
the hand at the mini card (``_measure`` gives up there) -- they stand as close together as a long hand does, each telling
how much of it is seen, as the cards of the hand do.

On a page at least ``WIDE_LEAST`` (760) tall the widest card of the hand stands first among the whole sizes (2026-12-20, the
user's word: the suit and the rank of a card of the hand were too small to read; the UI kit draws a card of the hand a
fifth of the page's height): the row is as tall as that card needs (``row_height``), and the page says its least size
again when the row changes (``row_changed``).
"""

from __future__ import annotations

from PyQt5.QtCore import QEvent, QPoint, QSize, pyqtSignal
from PyQt5.QtWidgets import QWidget

from . import fx
from .card import SIZES, CardFace

HEIGHT = 176
"""How tall the row of the hand is where its cards are drawn at the size ``hand`` (``row_height``)."""
WIDE = "wide"
WIDE_LEAST = 760
"""The widest card of the hand (``card.SIZES``: 128 x 180), first among the whole sizes on a page at least ``WIDE_LEAST``
tall -- and the widest card of the stage too, which the page tells the table (``ui/table_view.py``, ``TableView.set_wide``):
on a page the cards of the hand and those of the stage are one size, the wide card from this height on and the ``hand`` /
``stage`` card under it.  (2026-12-20, the user's word on the preview -- 牌桌上的牌，花色和点数大小合适，但己方手牌中的则明显偏小，
和牌桌上的对齐: until the afternoon the stage drew the wide card wherever it was 270 tall and the hand only from 900.)  The UI
kit draws a card of the hand a fifth of the page's height, 215 px at most: the wide card is that on a page of 900, and from
760 (1366 x 768, 1240 x 820 and the lobby's 1136 x 772) it leaves the table what the cards of the seats need -- under it the
table has not the height for that card and the row at once.  The script of the web page says the same (``WIDE`` and
``WIDE_LEAST`` there)."""
RAISED = 24          # how far a chosen card stands out of the row
HOIST = 8            # how far one the mouse rests on stands out of it
BOTTOM = 6
SIDE = 6
GAP = 0              # between two whole cards: none (2026-12-19, the user's word -- the cards need no air between them)
LEAST = 4            # the same step between two cards when the hand is too long for the row
READABLE = 30
"""With cards of mine on loan in the row too (``loans_of`` of the presenter): the least the cards of the hand show of themselves
for the hand to be drawn at a size -- each a strip one can read, the first letters of its name, as in a hand of twelve at the
least size of the page.  Where no size leaves them that much beside the cards on loan, they are drawn as a long hand is, down
to ``LEAST``."""
WHOLE = ("hand", "small", "mid")
"""The sizes a card of the hand is drawn in while its cards stand side by side, the largest first (``card.SIZES``; ``WIDE``
before them on a page at least ``WIDE_LEAST`` tall): the largest at which the whole hand fits the room is the one drawn --
the review of 2026-12-11 asked that the cards be scaled by the room and by how many there are --, and where none fits the
hand is overlapped at the largest; and since 2026-12-20 the hand keeps the first of them, overlapped, wherever a smaller
one would have stood side by side, as long as each card can be read (``_measure``)."""
SHRUNK = WHOLE + ("mini",)
"""With cards of mine on loan in the row too (``loans_of`` of the presenter): where they leave the hand no room even with its
cards as narrow as ``LEAST``, the hand is drawn at the largest of these at which it fits -- down to the mini card."""
LOAN_GAP = 16
"""Between the cards of the hand and the first of the cards on loan (``GAP`` between two of those)."""


WIDE_HEIGHT = SIZES[WIDE][1] + RAISED + BOTTOM
"""How tall the row of the hand is where its cards are the wide card: the card, how far a chosen one stands out of it
and the margin at its foot, as ``HEIGHT`` is for the ``hand`` card."""
WIDE_READABLE = round(READABLE * SIZES[WIDE][0] / SIZES["hand"][0])
"""What each card of a hand that is too long for the wide card still shows of itself at the wide card, its cards one
under the next (``READABLE`` of the ``hand`` card, as much of the wide one: 37)."""


def row_height(name: str) -> int:
    """How tall the row of the hand is where its cards are drawn at the size ``name``: ``WIDE_HEIGHT`` for the wide card
    and ``HEIGHT`` for every other -- a smaller card stands in the same row, at its foot."""
    return WIDE_HEIGHT if name == WIDE else HEIGHT


class HandView(QWidget):
    """My hand.  ``set_hand`` takes the ``hand`` of a model (``presenter.game_view``), the ``mode``: ``play``,
    ``prompt`` or ``idle``, and what ``presenter.plan`` says for what is chosen now: ``chosen``, the ids of the cards
    that are down (more than one in the play phase when an action uses two cards, in a prompt that takes several
    answers); ``clickable``, the ids of the cards that can be clicked now, and ``dim``, those of the cards nothing can
    be done with now.  Without the last two the cards a play can use are the ones that can be clicked, and the others
    are dim."""

    clicked = pyqtSignal(str)
    dragged = pyqtSignal(str, QPoint)
    dropped = pyqtSignal(str, QPoint)
    """The mouse went on with the left button down on a card of the hand that can be clicked, further than a drag begins, and where it
    came up (``CardFace``): the card, and where the mouse is, in the pixels of the screen."""
    row_changed = pyqtSignal()
    """Said when the hand was made another height for the size its cards are drawn at (``_say_row``): the page it is on
    says its least size again (``SharkPage._keep_least``)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._faces: dict[str, CardFace] = {}
        self._ids: list[str] = []
        self._chosen: list[str] = []
        self._loans: list[str] = []                   # the cards on loan: the last of the row, each whole
        self._hover: str | None = None
        self.setFixedHeight(HEIGHT)

    def cards(self) -> list[dict]:
        """The cards of the hand, from left to right."""
        return [self._faces[card_id].card() for card_id in self._ids]

    def face(self, card_id: str) -> CardFace | None:
        return self._faces.get(card_id)

    def set_dragging(self, card_id: str | None) -> None:
        """The card ``card_id`` of the hand is dragged to where it is used (None: none is): it stands half-seen in its place meanwhile
        (``CardFace.set_dragging``)."""
        for other, face in self._faces.items():
            face.set_dragging(other == card_id)

    def chosen(self) -> list[str]:
        """The ids of the cards that are down."""
        return list(self._chosen)

    def hovered(self) -> str | None:
        """The id of the card the mouse rests on, or None."""
        return self._hover

    def whole(self) -> bool:
        """Whether the cards stand side by side, whole, at the width the hand has now."""
        return self.step() >= SIZES[self.size_name()][0]

    def size_name(self) -> str:
        """The size the cards are drawn at (a name of ``card.SIZES``; ``WHOLE`` says which it can be)."""
        return self._measure(len(self._ids), self.width(), len(self._loans), self._page_height())[0]

    def set_hand(self, hand: list[dict], mode: str, chosen=(), clickable=None, dim=None) -> None:
        """``hand``: the cards of the hand and, last, the cards of mine on loan in the row (those with ``from``, the word
        that says where each lies)."""
        ids = [card["id"] for card in hand]
        self._loans = [card["id"] for card in hand if card.get("from")]
        for card_id in self._ids:
            if card_id not in ids:                      # a card that is gone goes now, not when the event loop comes
                face = self._faces.pop(card_id)
                face.hide()
                face.setParent(None)
                face.deleteLater()
        self._chosen = [card_id for card_id in chosen if card_id in ids]
        if self._hover not in ids:
            self._hover = None
        for card in hand:
            face = self._faces.get(card["id"])
            if face is None:
                face = CardFace("hand", self, strip=True)
                face.clicked.connect(self.clicked)
                face.dragged.connect(self.dragged)
                face.dropped.connect(self.dropped)
                face.installEventFilter(self)            # the mouse coming onto a card and leaving it
                self._faces[card["id"]] = face
            offered = bool(card.get("option"))
            face.set_card(card)
            face.set_from(card.get("from"))
            face.set_last(card["id"] == ids[-1] or card["id"] in self._loans)     # a card on loan is never a strip
            if clickable is None:
                may = (mode == "play" and card["usable"]) or (mode == "prompt" and offered)
                dark = mode == "play" and not card["usable"]
            else:
                may, dark = card["id"] in clickable, card["id"] in dim
            face.set_clickable(may)
            face.set_state(dim=dark, chosen=card["id"] in self._chosen, offered=mode == "prompt" and offered)
        self._ids = ids
        self._relayout()

    def step(self) -> float:
        """How far one card stands from the next at the width the hand has now."""
        return self._measure(len(self._ids), max(self.width(), 200), len(self._loans), self._page_height())[1]

    def _page_height(self) -> int:
        """How tall the page is that the hand is on (0 where there is none): from ``WIDE_LEAST`` on, the wide card stands
        first among the whole sizes.  The page keeps the hand as its ``hand`` (``SharkPage``)."""
        node = self.parentWidget()
        while node is not None:
            if getattr(node, "hand", None) is self:
                return node.height()
            node = node.parentWidget()
        return 0

    def _say_row(self, height: int) -> None:
        """The hand is exactly ``height`` tall (``row_height`` of the size its cards are drawn at); where that is new, the
        layout above is told, and the page says its least size again."""
        if (self.minimumHeight(), self.maximumHeight()) != (height, height):
            self.setFixedHeight(height)
            self.row_changed.emit()

    @classmethod
    def _measure(cls, count: int, width: int, kept: int = 0, tall: int = 0) -> tuple[str, float]:
        """For ``count`` cards in a hand ``width`` wide, the last ``kept`` of them standing whole at the right end, a whole
        card apart (the cards on loan): the size they are drawn at (``WHOLE``, the largest whose cards all fit side by side
        in the room; the largest where none does) and how far one of the others stands from the next -- a whole card and
        the room between two while they fit, less when they do not (each card shows the first ``step`` pixels of it),
        never less than ``LEAST``.  The cards kept whole take their room first; where they leave no room for the hand even so,
        the hand goes down to the next size (``SHRUNK``) -- as long as it would show less of its cards than ``READABLE``, and
        where no size leaves it that much, down to the least they can show.  ``tall`` is the height of the page the hand
        is on: from ``WIDE_LEAST`` on, ``WIDE`` stands first among the whole sizes.  The hand keeps that first card where it
        is too long to stand side by side at it, its cards one under the next, as long as each shows ``least`` of itself
        (``WIDE_READABLE``, else ``READABLE``): on a page the largest card of the hand is the size of a card of the table
        (2026-12-20, the user's word: 牌桌上的牌 … 大小合适，但己方手牌中的则明显偏小，和牌桌上的对齐; ``ui/table_view.py``,
        ``stage_least``).  Only where even that leaves less, the hand has the size it always had at that width."""
        room = max(width, 200) - 2 * SIDE
        whole = (WIDE,) + WHOLE if tall >= WIDE_LEAST else WHOLE

        def side(size: str) -> int:                  # what the cards kept whole take, the gap before them included
            return kept * SIZES[size][0] + max(kept - 1, 0) * GAP + (LOAN_GAP if kept else 0)

        def side_by_side(size: str) -> bool:         # the cards of the hand whole, and the cards on loan after them
            return plain <= 1 and not kept or plain * SIZES[size][0] <= room - side(size)

        def as_strips(size: str) -> bool:            # ... or each showing ``LEAST``, and the cards on loan after them
            span = (plain - 1) * LEAST + SIZES[size][0] if plain else -LOAN_GAP
            return span + side(size) <= room

        def readable(size: str, least: int = READABLE) -> bool:   # ... or each of the hand showing ``least``, and the cards on loan after them
            span = (plain - 1) * least + SIZES[size][0] if plain > 1 else (-LOAN_GAP if not plain else SIZES[size][0])
            return span + side(size) <= room

        plain = count - kept
        name = next((size for size in whole if side_by_side(size)), None)
        keep, least = whole[0], WIDE_READABLE if whole[0] == WIDE else READABLE
        if name != keep and readable(keep, least):
            # the hand keeps the largest card of its page, one card under the next, where they do not all stand side by side
            # at it: a card of the hand is as large as a card of the table (``ui/table_view.py``, ``stage_least``) -- the
            # wide card on a page that has it, the hand card on any other
            name = keep
        if name is None and kept:                    # the hand goes down a size for the cards on loan: as long as it can be read
            name = next((size for size in SHRUNK if readable(size)), None)
        if name is None:                             # overlapped at the largest -- save where cards on loan need the room
            name = next((size for size in SHRUNK if as_strips(size)), SHRUNK[-1]) if kept else whole[0]
        card_width = SIZES[name][0]
        if plain <= 1:
            return name, float(card_width + GAP)
        return name, min(float(card_width + GAP), max(float(LEAST), (room - side(name) - card_width) / (plain - 1)))

    @staticmethod
    def _loan_step(kept: int, width: int, before: float, card_width: int) -> float:
        """How far one card on loan stands from the next (``loanStep`` of the page's script): ``kept`` of them in a hand ``width``
        wide, after the cards of the hand and the gap before them, which take ``before`` (nothing where the hand is empty), their
        cards ``card_width`` wide.  A whole card and ``GAP`` while they all fit the room after the others; less -- never under
        ``LEAST`` -- where more are on loan than the room holds, even at the least size ``_measure`` goes down to, and then each
        tells how much of it the next leaves seen."""
        if kept <= 1:
            return float(card_width + GAP)
        return min(float(card_width + GAP), max(float(LEAST), (max(width, 200) - 2 * SIDE - before - card_width) / (kept - 1)))

    def _lift(self, card_id: str) -> int:
        """How far the card ``card_id`` stands out of the row: a chosen one, or one the mouse rests on that can be
        clicked."""
        face = self._faces[card_id]
        if card_id in self._chosen:
            return RAISED
        if card_id == self._hover and face.clickable() and not face.dim():
            return HOIST
        return 0

    def _relayout(self) -> None:
        count, width, kept = len(self._ids), max(self.width(), 200), len(self._loans)
        plain = count - kept
        name, step = self._measure(count, width, kept, self._page_height())
        row = row_height(name)                       # how tall the hand is for this size (the wide card's row where it stands)
        self._say_row(row)
        card_width, card_height = SIZES[name]
        # the cards of the hand, then -- a wider gap after the last of them -- the cards on loan, a whole card apart.  Where more
        # are on loan than the room holds whole (``_measure`` had no size left to go down to), they stand closer together, as a
        # long hand does: never nearer than ``LEAST``
        plain_span = (plain - 1) * step + card_width if plain else 0
        before = plain_span + LOAN_GAP if plain else 0      # what stands before the first of them
        loan_step = self._loan_step(kept, width, before, card_width)         # how far one of them stands from the next, as ``step``
        span = before + card_width + (kept - 1) * loan_step if kept else plain_span
        left = round((width - span) / 2)
        lefts = [max(SIDE, left + round(index * step)) for index in range(plain)]
        lefts += [left + round(before + loan * loan_step) for loan in range(kept)]
        hovered = None
        for index, card_id in enumerate(self._ids):
            face = self._faces[card_id]
            face.set_size(name)                          # the size all are drawn at now, where it changed
            # a card that changed how far it stands out of the row glides there where the page moves (ui/fx.py)
            mover = fx.of(face)
            where = QPoint(lefts[index], row - BOTTOM - card_height - self._lift(card_id))
            mover.move(face, where) if mover is not None else face.move(where)
            # how much of the card the next one leaves seen where that one lies over it -- a card that stands whole
            # shows its whole face, and so does one the mouse rests on --: it is drawn to fit in that (ui/card.py,
            # ``place``)
            seen = lefts[index + 1] - lefts[index] if index + 1 < count else 0.0
            face.set_reveal(seen if seen < card_width and card_id != self._hover else 0.0)     # a loan that fits whole shows all
            face.show()
            face.raise_()                              # each card lies over the one before it
            if card_id == self._hover and face.clickable() and not face.dim():
                hovered = face
        if hovered is not None:
            hovered.raise_()                           # ... save the one the mouse rests on: it lies over all

    def resizeEvent(self, _event) -> None:
        self._relayout()

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Enter:
            self._resting(next((card_id for card_id, face in self._faces.items() if face is watched), None))
        elif event.type() == QEvent.Leave:
            self._resting(None)
        return super().eventFilter(watched, event)

    def _resting(self, card_id: str | None) -> None:
        """The mouse came onto the card ``card_id``, or left the one it was on: that card stands a little out of the
        row while the mouse is on it."""
        if card_id != self._hover:
            self._hover = card_id
            self._relayout()

    def leaveEvent(self, _event) -> None:
        self._resting(None)

    def sizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 6, HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 2 + 2 * SIDE, HEIGHT)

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
"""

from __future__ import annotations

from PyQt5.QtCore import QEvent, QPoint, QSize, pyqtSignal
from PyQt5.QtWidgets import QWidget

from . import fx
from .card import SIZES, CardFace

HEIGHT = 176
RAISED = 24          # how far a chosen card stands out of the row
HOIST = 8            # how far one the mouse rests on stands out of it
BOTTOM = 6
SIDE = 6
GAP = 8              # between two whole cards
LEAST = 4            # the same step between two cards when the hand is too long for the row
WHOLE = ("hand", "small", "mid")
"""The sizes a card of the hand is drawn in while its cards stand side by side, the largest first (``card.SIZES``): the
largest at which the whole hand fits the room is the one drawn -- the review of 2026-12-11 asked that the cards be scaled
by the room and by how many there are --, and where none fits the hand is overlapped at the largest."""


class HandView(QWidget):
    """My hand.  ``set_hand`` takes the ``hand`` of a model (``presenter.game_view``), the ``mode``: ``play``,
    ``prompt`` or ``idle``, and what ``presenter.plan`` says for what is chosen now: ``chosen``, the ids of the cards
    that are down (more than one in the play phase when an action uses two cards, in a prompt that takes several
    answers); ``clickable``, the ids of the cards that can be clicked now, and ``dim``, those of the cards nothing can
    be done with now.  Without the last two the cards a play can use are the ones that can be clicked, and the others
    are dim."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._faces: dict[str, CardFace] = {}
        self._ids: list[str] = []
        self._chosen: list[str] = []
        self._hover: str | None = None
        self.setFixedHeight(HEIGHT)

    def cards(self) -> list[dict]:
        """The cards of the hand, from left to right."""
        return [self._faces[card_id].card() for card_id in self._ids]

    def face(self, card_id: str) -> CardFace | None:
        return self._faces.get(card_id)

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
        return self._measure(len(self._ids), self.width())[0]

    def set_hand(self, hand: list[dict], mode: str, chosen=(), clickable=None, dim=None) -> None:
        ids = [card["id"] for card in hand]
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
                face.installEventFilter(self)            # the mouse coming onto a card and leaving it
                self._faces[card["id"]] = face
            offered = bool(card.get("option"))
            face.set_card(card)
            face.set_last(card["id"] == ids[-1])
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
        return self._measure(len(self._ids), max(self.width(), 200))[1]

    @classmethod
    def _measure(cls, count: int, width: int) -> tuple[str, float]:
        """For ``count`` cards in a hand ``width`` wide: the size they are drawn at (``WHOLE``, the largest whose cards
        all fit side by side in the room; the largest where none does) and how far one stands from the next -- a whole
        card and the room between two while they fit, less when they do not (each card shows the first ``step`` pixels
        of it), never less than ``LEAST``."""
        room = max(width, 200) - 2 * SIDE
        name = next((size for size in WHOLE if count <= 1 or count * SIZES[size][0] <= room), WHOLE[0])
        card_width = SIZES[name][0]
        if count <= 1:
            return name, float(card_width + GAP)
        return name, min(float(card_width + GAP), max(float(LEAST), (room - card_width) / (count - 1)))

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
        count, width = len(self._ids), max(self.width(), 200)
        name, step = self._measure(count, width)
        card_width, card_height = SIZES[name]
        left = round((width - (card_width + step * (count - 1))) / 2)
        lefts = [max(SIDE, left + round(index * step)) for index in range(count)]
        hovered = None
        for index, card_id in enumerate(self._ids):
            face = self._faces[card_id]
            face.set_size(name)                          # the size all are drawn at now, where it changed
            # a card that changed how far it stands out of the row glides there where the page moves (ui/fx.py)
            mover = fx.of(face)
            where = QPoint(lefts[index], HEIGHT - BOTTOM - card_height - self._lift(card_id))
            mover.move(face, where) if mover is not None else face.move(where)
            # how much of the card the next one leaves seen where that one lies over it -- a card that stands whole
            # shows its whole face, and so does one the mouse rests on --: it is drawn to fit in that (ui/card.py,
            # ``place``)
            seen = lefts[index + 1] - lefts[index] if index + 1 < count else 0.0
            face.set_reveal(seen if seen < card_width and card_id != self._hover else 0.0)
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

"""My hand: the cards in a row along the bottom of the table, one mostly under the next.

Except the last, each card lies under the one after it: what shows of it is the strip at its left, with its suit and
rank and its name (``card.CardFace`` drawn ``strip``); the last card lies under none and shows its whole face.
The cards that are chosen stand raised out of the row, each where it is, so that every strip stays readable.  The
row is centred and never wider than the room there is: the strips grow narrower when the hand is long.
"""

from __future__ import annotations

from PyQt5.QtCore import QSize, pyqtSignal
from PyQt5.QtWidgets import QWidget

from .card import SIZES, STRIP, CardFace

HEIGHT = 128
RAISED = 12          # how far a chosen card stands out of the row
BOTTOM = 6
SIDE = 6
LEAST = 4            # the same step between two cards when the hand is too long for the row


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
        self.setFixedHeight(HEIGHT)

    def cards(self) -> list[dict]:
        """The cards of the hand, from left to right."""
        return [self._faces[card_id].card() for card_id in self._ids]

    def face(self, card_id: str) -> CardFace | None:
        return self._faces.get(card_id)

    def chosen(self) -> list[str]:
        """The ids of the cards that are down."""
        return list(self._chosen)

    def set_hand(self, hand: list[dict], mode: str, chosen=(), clickable=None, dim=None) -> None:
        ids = [card["id"] for card in hand]
        for card_id in self._ids:
            if card_id not in ids:                      # a card that is gone goes now, not when the event loop comes
                face = self._faces.pop(card_id)
                face.hide()
                face.setParent(None)
                face.deleteLater()
        self._chosen = [card_id for card_id in chosen if card_id in ids]
        for card in hand:
            face = self._faces.get(card["id"])
            if face is None:
                face = CardFace("hand", self, strip=True)
                face.clicked.connect(self.clicked)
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
        return self._step(len(self._ids), max(self.width(), 200))

    @staticmethod
    def _step(count: int, width: int) -> float:
        card_width = SIZES["hand"][0]
        if count <= 1:
            return float(STRIP)
        return min(float(STRIP), max(float(LEAST), (width - 2 * SIDE - card_width) / (count - 1)))

    def _relayout(self) -> None:
        count, width = len(self._ids), max(self.width(), 200)
        card_width, card_height = SIZES["hand"]
        step = self._step(count, width)
        left = round((width - (card_width + step * (count - 1))) / 2)
        for index, card_id in enumerate(self._ids):
            face = self._faces[card_id]
            raised = RAISED if card_id in self._chosen else 0
            face.setGeometry(max(SIDE, left + round(index * step)), HEIGHT - BOTTOM - card_height - raised,
                             card_width, card_height)
            face.show()
            face.raise_()                              # each card lies over the one before it

    def resizeEvent(self, _event) -> None:
        self._relayout()

    def sizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 6, HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 2 + 2 * SIDE, HEIGHT)

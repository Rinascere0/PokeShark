"""My hand: the cards in a row along the bottom of the table.

They stand side by side with a card's width between them when there is room, and closer when there is not, so
that the rank and the suit in the corner of each stay readable.  The card that is chosen stands raised out of
the row.
"""

from __future__ import annotations

from PyQt5.QtCore import QSize, pyqtSignal
from PyQt5.QtWidgets import QWidget

from .card import SIZES, CardFace

HEIGHT = 138
RAISED = 16          # how far the chosen card stands out of the row
SPACING = 70         # how far one card stands from the next when there is room (a name of four letters stays whole)
LEAST = 25           # the same when the hand is too wide for the row
BOTTOM = 12
SIDE = 8


class HandView(QWidget):
    """My hand.  ``set_hand`` takes the ``hand`` of a model (``presenter.game_view``) and the ``mode``: ``play``
    (a card that can be used may be clicked and the others are dim), ``prompt`` (the cards that answer the prompt
    are marked and may be clicked) or ``idle`` (nothing may be clicked)."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._faces: dict[str, CardFace] = {}
        self._ids: list[str] = []
        self._selected: str | None = None
        self.setFixedHeight(HEIGHT)

    def cards(self) -> list[dict]:
        """The cards of the hand, from left to right."""
        return [self._faces[card_id].card() for card_id in self._ids]

    def face(self, card_id: str) -> CardFace | None:
        return self._faces.get(card_id)

    def set_hand(self, hand: list[dict], mode: str, selected: str | None = None) -> None:
        ids = [card["id"] for card in hand]
        for card_id in self._ids:
            if card_id not in ids:                      # a card that is gone goes now, not when the event loop comes
                face = self._faces.pop(card_id)
                face.hide()
                face.setParent(None)
                face.deleteLater()
        for card in hand:
            face = self._faces.get(card["id"])
            if face is None:
                face = CardFace("hand", self)
                face.clicked.connect(self.clicked)
                self._faces[card["id"]] = face
            offered = bool(card.get("option"))
            face.set_card(card)
            face.set_clickable((mode == "play" and card["usable"]) or (mode == "prompt" and offered))
            face.set_state(dim=mode == "play" and not card["usable"], chosen=card["id"] == selected,
                           offered=mode == "prompt" and offered)
        self._ids = ids
        self._selected = selected
        self._relayout()

    def _relayout(self) -> None:
        count, width = len(self._ids), max(self.width(), 200)
        card_width, card_height = SIZES["hand"]
        step = SPACING if count <= 1 else min(SPACING, max(LEAST, (width - 2 * SIDE - card_width) / (count - 1)))
        left = round((width - (card_width + step * (count - 1))) / 2)
        for index, card_id in enumerate(self._ids):
            face = self._faces[card_id]
            raised = RAISED if card_id == self._selected else 0
            face.setGeometry(max(SIDE, left + round(index * step)), HEIGHT - BOTTOM - card_height - raised,
                             card_width, card_height)
            face.show()
            face.raise_()

    def resizeEvent(self, _event) -> None:
        self._relayout()

    def sizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 6, HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(SIZES["hand"][0] * 3 + 2 * SIDE, HEIGHT)

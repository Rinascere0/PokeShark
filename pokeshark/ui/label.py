"""A label whose words wrap and which says how tall they are at the width it has."""

from __future__ import annotations

import math

from PyQt5.QtCore import QEvent, QSize, Qt
from PyQt5.QtGui import QTextDocument
from PyQt5.QtWidgets import QLabel


class WrappedLabel(QLabel):
    """A label with word wrap that is never given less height than its words need at the width it has.

    Qt has a way to lay out a wrapped label by asking it how tall its words are at a given width
    (``heightForWidth``).  It goes wrong here: the height is asked of a label that was never painted or is
    remembered from a width the label no longer has, a panel a layout centres is given its least height and no
    more, and an explicit least height stands in place of what the layout would read from the label.  So this
    label keeps out of that: it is laid out like any other widget, by its size hint and its least size, and it
    measures its words itself, with a document of its own, once the layout has said how wide it is.

    ``least`` is how tall the label is at the very least, so that what stands under it does not jump when short
    words come in place of long ones.
    """

    _measure: QTextDocument | None = None    # what the words take at a given width (None until the label is built)
    _need = 0                                # what they take at the width the label has
    _least = 0
    _placed = False                          # whether a layout has said how wide the label is

    def __init__(self, text: str = "", parent=None, *, least: int = 0) -> None:
        super().__init__(text, parent)
        self.setWordWrap(True)
        self._least = max(int(least), 0)
        self._measure = QTextDocument(self)
        self._own_height()

    def setText(self, text: str) -> None:
        super().setText(text)
        self._own_height()
        self._fit()

    def setWordWrap(self, on: bool) -> None:
        super().setWordWrap(on)
        self._own_height()

    def _own_height(self) -> None:
        """Say that the label is laid out by its hints.  A QLabel asks to be laid out by ``heightForWidth``
        whenever its text or its word wrap is set, and again when its font or its style changes, so this is said
        again after each of those (``changeEvent`` says it for the last three)."""
        policy = self.sizePolicy()
        if policy.hasHeightForWidth():
            policy.setHeightForWidth(False)
            self.setSizePolicy(policy)

    def taken(self, width: int) -> int:
        """How many pixels tall the words are when ``width`` pixels wide (nothing when there are none)."""
        text = self.text()
        if not text or width <= 0 or self._measure is None:
            return 0
        self._measure.setDefaultFont(self.font())
        if Qt.mightBeRichText(text):
            self._measure.setHtml(text)
        else:
            self._measure.setPlainText(text)
        self._measure.setTextWidth(width)
        return math.ceil(self._measure.size().height())

    def sizeHint(self) -> QSize:
        size = super().sizeHint()
        return QSize(size.width(), max(self._need, self._least)) if self._placed else size

    def minimumSizeHint(self) -> QSize:
        size = super().minimumSizeHint()
        return QSize(size.width(), max(size.height(), self._need, self._least))

    def heightForWidth(self, width: int) -> int:
        return max(super().heightForWidth(width), self.taken(width))

    def _fit(self) -> None:
        """Measure the words at the width the label has, and tell the layout when that is not what it was told."""
        need = self.taken(self.width()) if self._placed else 0
        if need != self._need:
            self._need = need
            self.updateGeometry()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._placed = True
        self._fit()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange, QEvent.ApplicationFontChange):
            # a QLabel asks again to be laid out by ``heightForWidth`` whenever its font or its style changes -- the
            # first style the widget is given included, which is after its words were set when a page is made with
            # them in it: so that was how the words of a hero kept from the last game came out cut on the set-up
            # (2026-12-15, seen in pictures made for the row of the packs)
            self._own_height()
            self._fit()

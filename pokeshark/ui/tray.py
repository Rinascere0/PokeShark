"""The tray: the box over the table in which a prompt about cards is answered.

When a prompt is about cards -- 弃牌, a cost, a response, 五谷丰登, 观星, 过河拆桥 -- the page shows them here, in full,
over the table.  What it holds is ``presenter.plan(...)["tray"]`` (``presenter.tray_of``): the zones and their items.
A click on an item is told to the page with its zone and its place there, and the page asks the presenter what it
comes to (``presenter.click_tray``); a click on the clear part of a row of the tray that arranges likewise
(``presenter.click_tray_row``).  The keys that confirm and cancel are those beside the hand, where they always are.
Where the tray stands on the table is the page's to say (``SharkPage._place_tray``: over the stage, or at the bottom
of the table over the feet of the seats' cards).

Three layouts.  ``pick``: zones of cards -- my hand with the cards that answer lit and the rest dimmed, my equipment,
cards shown.  ``order`` (观星): two rows, 牌堆顶 and 牌堆底; a click marks a card, a click on another swaps the two, a
click on the clear part of a row sends the marked card to the end of that row.  ``areas`` (过河拆桥, 顺手牵羊, 寒冰剑):
the slots of a seat -- 手牌, 武器, 防具, the two horses and the judgement area -- with what each holds; an empty one is
dimmed and is not to be chosen.  Every slot of that tray has its name over it and all are of one height (2026-12-12,
the user's sixth list: until then a filled slot and the hand had their names over them and stood lower than an empty
one, which had its name inside).

A prompt every card of which is the person's own has no tray: it is answered in the hand (``presenter.tray_of``).

Where the tray would be taller than the table with whole cards (观星 at the least size of the page), the page has
it show mini cards (``Tray.card_size``), as the stage does when it is short; what is taller even then scrolls.  A
tray of one row with its cards whole is as tall as the stage the lobby's page has at 1366 × 768 (2026-12-12: its
margin went from 14 to 12, for under the Chinese font of the page it was one pixel taller than that stage and its
cards came out mini at a size where they were whole at 1440 × 900).

Nothing here decides anything: the page says what the tray shows and the presenter says what a click means.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from pokeshark import presenter

from . import art
from .card import SIZES, CardFace
from .label import WrappedLabel
from . import theme

MARGIN = 12
"""Between the edge of the tray and what it holds: 14 until 2026-12-12 (the module says why not any more)."""
LABEL = 26
"""The column at the left of a zone where its name stands, a character under a character."""
GAP = 8
"""Between two cards, and between a zone and the next."""
PAD = 8
"""Over the cards of a zone and under them."""
SMALL_PAD = 4
"""The same where the cards are mini: the tray has to fit the table then."""
BAR = 10
"""Room left at the right for the scrollbar of the tray."""
PANEL = QColor(18, 24, 31, 252)
STRIP = QColor(255, 255, 255, 16)


class TrayItem(QWidget):
    """One thing the tray shows: a card whole, a hand seen from outside (the back of the theme's cards and how many
    there are), or a slot that holds nothing.  ``item`` is one of ``presenter.tray_of``; ``caption`` names the slot
    over the card where the layout has slots.  A click is told with ``index``, its place in its zone."""

    clicked = pyqtSignal(int)

    LIFT = 8            # the room a marked card is raised into
    CAPTION = 16        # the band over a card that names its slot

    def __init__(self, zone_id: str, index: int, item: dict, caption: str | None, theme_: presenter.Theme,
                 parent=None, size: str = "hand", lift: bool = True) -> None:
        super().__init__(parent)
        self.zone_id, self.index, self.item, self.caption = zone_id, index, item, caption
        self._lift = bool(lift)                          # whether room is left over the card for raising it (not in ``areas``)
        self.card_size = size                                # the size of its card (``card.SIZES``), as the tray's
        self.slot_name: str | None = item.get("label")         # the name of the slot the item stands for, where it has one
        self._theme = theme_
        self._hover = False
        card = item.get("card")
        count = item.get("count")
        self._hidden = card is None and bool(count)            # a hand seen from outside
        width, height = SIZES[size]
        self.setFixedSize(width, height + (self.LIFT if lift else 0) + (self.CAPTION if caption else 0))
        self.face: CardFace | None = None
        if card is not None or not self._hidden:
            self.face = CardFace(size, self)
            if card is None:
                # an empty slot: its name stands over it where it has a caption, inside it otherwise
                self.face.set_card(None, "" if caption else item.get("label") or "")
            else:
                self.face.set_card(card)
                self.setToolTip(presenter.card_tip(card))
            # as a card of the hand is: dimmed where it is not to be chosen, lit where it is chosen or marked
            self.face.set_state(dim=item["off"] or item["locked"], chosen=item["on"] or item["mark"])
        self.may_click = not item["off"] and not item["locked"]
        self.setCursor(Qt.PointingHandCursor if self.may_click else Qt.ArrowCursor)
        self._place()

    def set_item(self, item: dict) -> None:
        """Show the same thing in another state: chosen, marked, or to be clicked or not."""
        self.item = item
        if self.caption is not None:
            self.update()                                   # the name of the slot is bold where the slot is chosen
        if self.face is None:
            self.update()
            return
        self.face.set_state(dim=item["off"] or item["locked"], chosen=item["on"] or item["mark"])
        self.may_click = not item["off"] and not item["locked"]
        self.setCursor(Qt.PointingHandCursor if self.may_click else Qt.ArrowCursor)
        self._place()

    def dim(self) -> bool:
        """Whether the card is greyed: not to be chosen (a hand seen from outside never is)."""
        return self.face._dim if self.face is not None else False

    def chosen(self) -> bool:
        """Whether the card is lit: chosen, or marked in the tray that arranges (a hand seen from outside: chosen)."""
        return self.face._chosen if self.face is not None else bool(self.item["on"])

    def _top(self) -> int:
        """Where the card stands from the top of the item: a marked one is raised; in the tray of a seat's slots the cards
        all stand at the same height."""
        return (self.CAPTION if self.caption else 0) + (self.LIFT if self._lift and not self.item["mark"] else 0)

    def _place(self) -> None:
        if self.face is not None:
            width, height = SIZES[self.card_size]
            self.face.setGeometry(0, self._top(), width, height)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        width, height = SIZES[self.card_size]
        tokens = theme.TOKENS
        top = self._top()
        if self.caption:
            caption = QFont(self.font())
            caption.setPixelSize(12)
            caption.setBold(self.item["on"])
            painter.setFont(caption)
            painter.setPen(QColor(tokens["accent"] if self.item["on"] else tokens["muted"]))
            band = QRectF(0, 0, width, self.CAPTION)
            painter.drawText(band, Qt.AlignHCenter | Qt.AlignVCenter, self.caption)
        box = QRectF(0.75, top + 0.75, width - 1.5, height - 1.5)
        if self._hidden:
            # the back of the theme's cards, and how many there are
            pictures = art.of(self)
            picture = pictures.scaled(self._theme.art["card_back"], QSize(width, height), self.devicePixelRatioF()) if pictures else None
            if picture is not None:
                painter.drawPixmap(QPoint(0, top), picture)
            else:
                painter.setPen(QPen(QColor(tokens["border"]), 1.2))
                painter.setBrush(QColor(tokens["surface"]))
                painter.drawRoundedRect(box, 7, 7)
            if self.item["on"]:                                # the hand is chosen as a whole: its edge is lit
                painter.setPen(QPen(QColor(tokens["accent"]), 2.6))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(box.adjusted(1.3, 1.3, -1.3, -1.3), 6, 6)
            badge = QRectF(width - 34, top + height - 20, 32, 18)      # how many cards: small enough for the least size of a card
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(18, 24, 31, 215))
            painter.drawRoundedRect(badge, 5, 5)
            count = QFont(self.font())
            count.setPixelSize(12)
            count.setBold(True)
            painter.setFont(count)
            painter.setPen(QColor(tokens["text"]))
            painter.drawText(badge, Qt.AlignHCenter | Qt.AlignVCenter, "×" + str(self.item["count"]))
        if self._hover and self.may_click:
            painter.setPen(QPen(QColor(255, 255, 255, 150), 1.4))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(box.adjusted(-1.4, -1.4, 1.4, 1.4), 9, 9)

    def mouseReleaseEvent(self, event) -> None:
        if self.may_click and event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self.index)
            event.accept()

    def enterEvent(self, _event) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, _event) -> None:
        self._hover = False
        self.update()


class _Body(QWidget):
    """What the tray holds, laid out by the tray: a column of zones, each a flow of items after a column where its
    name stands.  A click on the clear part of a zone is told, for the tray that arranges."""

    row_clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._zones: list[tuple[str, QRect]] = []
        self._arranging = False
        self.setStyleSheet("background: transparent;")

    def set_zones(self, zones: list[tuple[str, QRect]], arranging: bool) -> None:
        self._zones, self._arranging = zones, arranging
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        tokens = theme.TOKENS
        name = QFont(self.font())
        name.setPixelSize(12)
        name.setBold(True)
        painter.setFont(name)
        for zone_id, rect in self._zones:
            named = ZONE_LABELS.get(zone_id, "")
            start = LABEL if named else 0                         # a zone without a name has no column for one
            if self._arranging:
                painter.setPen(Qt.NoPen)
                painter.setBrush(STRIP)
                painter.drawRoundedRect(QRectF(start, rect.top(), max(0, rect.width() - start - 2), rect.height()), 8, 8)
            if named:
                painter.setPen(QColor(tokens["accent"]))
                # the name of the zone, a character under a character, upright, about the middle of the zone
                cell = 15
                top = rect.top() + (rect.height() - cell * len(named)) / 2
                for number, letter in enumerate(named):
                    painter.drawText(QRectF(0, top + number * cell, LABEL, cell), Qt.AlignHCenter | Qt.AlignVCenter, letter)
            if (zone_id, rect) != self._zones[-1]:
                painter.setPen(QPen(QColor(tokens["border"]), 1))
                painter.drawLine(start, rect.bottom(), rect.width() - 2, rect.bottom())

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._arranging:
            for zone_id, rect in self._zones:
                if rect.contains(event.pos()) and event.pos().x() >= LABEL:
                    self.row_clicked.emit(zone_id)
                    event.accept()
                    return


ZONE_LABELS = dict(presenter.TRAY_LABELS, areas="", **presenter.PILE_LABELS)


def _layout(spec: list[tuple[str, list[bool], bool]], width: int, size: str, arranging: bool):
    """Where every item of a tray goes in a content ``width`` wide with cards of ``size``: ``spec`` says of each zone
    its id, which of its items carry a caption, and whether room is left over its cards to raise them.  Returns where
    each item stands -- its zone, its place there, x and y --, the rectangle of every zone and how tall it all is.
    Nothing here looks at a widget, so the height a tray needs is known before its items are made, for either size of
    card."""
    card_width, card_height = SIZES[size]
    pad = PAD if size == "hand" else SMALL_PAD
    x, y, bottom = 0, pad, pad
    placed, rects = [], []
    for number, (zone_id, captioned, lift) in enumerate(spec):
        top, bottom = y, y
        x = left = (LABEL + GAP if ZONE_LABELS.get(zone_id) else PAD)       # a zone without a name has no column for one
        for index, has_caption in enumerate(captioned):
            item_width, item_height = card_width, card_height + (TrayItem.LIFT if lift else 0) + (TrayItem.CAPTION if has_caption else 0)
            if x + item_width > width and x > left:
                x, y = left, bottom + GAP
            placed.append((number, index, x, y))
            x, bottom = x + item_width + GAP, max(bottom, y + item_height)
        if arranging and not captioned:                  # a row with nothing in it is still a place to send a card to
            bottom = max(bottom, top + pad + TrayItem.LIFT + card_height)
        y = bottom + 2 * pad
        rects.append((zone_id, QRect(0, top, width, bottom - top + PAD)))
    return placed, rects, y


class Tray(QFrame):
    """The tray.  ``show_tray`` says what it holds -- the ``tray`` of a plan, or None to go away; the page then places
    it over the table (``needed_height`` says how tall it has to be for what it holds at a width)."""

    clicked = pyqtSignal(str, int)
    row_clicked = pyqtSignal(str)

    WIDTH = 620
    """How wide the tray is when the table under it is that wide (as wide as the table otherwise)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Tray")
        self._theme: presenter.Theme | None = None
        self._view: dict | None = None
        self._structure: tuple | None = None                 # what it holds (presenter.tray_structure), to know a new state from a new tray
        self._spec: list[tuple[str, list[bool]]] = []      # of each zone its id and which of its items carry a caption (``_layout``)
        self._zones: list[tuple[str, list[TrayItem]]] = []
        self.card_size = "hand"
        """The size of the cards it shows: ``hand``, or ``mini`` where the table is too short for the tray with them."""
        box = QVBoxLayout(self)
        box.setContentsMargins(MARGIN, MARGIN, MARGIN, MARGIN)
        box.setSpacing(6)
        self.title = WrappedLabel("", self)                 # the name of what is asked, in the colour of the accent
        self.title.setStyleSheet("color: %s; font-size: 15px; font-weight: 600;" % theme.TOKENS["accent"])
        box.addWidget(self.title)
        self.message = WrappedLabel("", self)
        self.message.setObjectName("Hint")
        box.addWidget(self.message)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent;")
        self.scroll.viewport().setStyleSheet("background: transparent;")
        self.body = _Body()
        self.scroll.setWidget(self.body)
        box.addWidget(self.scroll, 1)
        self.body.row_clicked.connect(self.row_clicked)
        self.hide()

    # -- what it shows -----------------------------------------------------------------------------------------

    def view(self) -> dict | None:
        """What the tray holds now (the ``tray`` of a plan); None while it is away."""
        return self._view

    def items(self) -> list[TrayItem]:
        """Its items, zone by zone, each from left to right and top to bottom."""
        return [item for _, members in self._zones for item in members]

    def zones(self) -> list[tuple[str, list[TrayItem]]]:
        """Its zones as they are shown: each the id the plan gave it and its items from left to right."""
        return list(self._zones)

    def show_tray(self, tray: dict | None, theme_: presenter.Theme | None = None, size: str | None = None) -> None:
        """Show the ``tray`` of a plan, or go away (None).  ``size`` is the size of its cards (``card_size``; None keeps
        the one it has).  A tray of the structure of the one shown only changes the state of its items."""
        if theme_ is not None:
            self._theme = theme_
        self._view = tray
        self.card_size = size if size is not None else ("hand" if tray is None else self.card_size)
        structure = (presenter.tray_structure(tray), self.card_size if tray is not None else None)
        if tray is not None and structure == self._structure and self.isVisible():
            for (_, members), zone in zip(self._zones, tray["zones"]):     # another state of what it holds: the cards stay
                for widget, entry in zip(members, zone["items"]):
                    widget.set_item(entry)
            return
        self._structure = structure
        for item in self.items():
            item.hide()
            item.setParent(None)
            item.deleteLater()
        self._zones, self._spec = [], []
        if tray is None:
            self.hide()
            return
        self.title.setText(tray["title"])
        self.message.setText(tray["message"])
        slots = tray["layout"] == "areas"
        for zone in tray["zones"]:
            members, captioned = [], []
            for index, item in enumerate(zone["items"]):
                # in the tray of a seat's slots every slot is named over what it holds and over nothing alike
                caption = item.get("label") if slots else None
                widget = TrayItem(zone["id"], index, item, caption, self._theme, self.body, size=self.card_size, lift=not slots)
                widget.clicked.connect(self._item_clicked)
                widget.show()
                members.append(widget)
                captioned.append(caption is not None)
            self._zones.append((zone["id"], members))
            self._spec.append((zone["id"], captioned, not slots))
        self.body.set_zones([], tray["layout"] == "order")
        self._relayout()
        self.show()
        self.raise_()

    def _item_clicked(self, index: int) -> None:
        sender = self.sender()
        if isinstance(sender, TrayItem):
            self.clicked.emit(sender.zone_id, index)

    def needed_height(self, width: int, size: str | None = None) -> int:
        """How tall the tray has to be at ``width`` for what it holds now, with cards of ``size`` (its own by default)."""
        if self._view is None:
            return 0
        inner = width - 2 * MARGIN
        height = 2 * MARGIN + self.title.sizeHint().height()
        if self.message.text():
            height += 6 + self.message.taken(inner)
        _, _, content = _layout(self._spec, max(inner - BAR, 120), size if size is not None else self.card_size, self._view["layout"] == "order")
        return height + 6 + content

    # -- where everything goes -------------------------------------------------------------------------------

    def _content_width(self) -> int:
        outer = self.width() if self.width() > 2 * MARGIN + 240 else self.WIDTH
        return max(outer - 2 * MARGIN - BAR, 120)

    def _relayout(self) -> None:
        if self._view is None:
            return
        width = self._content_width()
        placed, rects, height = _layout(self._spec, width, self.card_size, self._view["layout"] == "order")
        for number, index, x, y in placed:
            self._zones[number][1][index].move(x, y)
        self.body.set_zones(rects, self._view["layout"] == "order")
        self.body.setMinimumSize(width, height)
        self.body.resize(width, max(height, self.scroll.viewport().height()))

    def resizeEvent(self, _event) -> None:
        self._relayout()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        frame = QRectF(0.7, 0.7, self.width() - 1.4, self.height() - 1.4)
        painter.setPen(QPen(QColor(theme.TOKENS["accent_dim"]), 1.4))
        painter.setBrush(PANEL)
        painter.drawRoundedRect(frame, 12, 12)


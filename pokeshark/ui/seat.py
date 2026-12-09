"""One seat of the table as it is drawn.

Its hero, kingdom and role on the first line; its vigour, how many cards it holds and how far it is on the
second; under them a chip for each card it has equipped and each card lying in its judgement area.  A seat that
has fallen is dimmed and stamped; the seat whose turn it is has a golden edge; when it loses vigour, the number
lost stands where its distance was, for a moment.
"""

from __future__ import annotations

from html import escape

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QLabel, QWidget

from . import theme

FULL_WIDTH = 280
COMPACT_WIDTH = 216
HEAD = 52                 # the two lines
BOTTOM = 8                # the room under the last row of chips
SIDE = 12                 # the room left and right
CHIP_HEIGHT = 22
CHIP_GAP = 6
ROW = CHIP_HEIGHT + 5     # a row of chips, with the gap under it
ROOM = 24                 # a chip's padding and border, around its text


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


def card_words(card: dict) -> str:
    """A card in a sentence: its name, its suit and rank in brackets, then what it does."""
    suit = f"{card.get('suit_name') or ''} {card.get('rank') or ''}".strip()
    words = f"{card['name']}" + (f"（{suit}）" if suit else "")
    return words + (f"：{card['text']}" if card.get("text") else "")


def tooltip_of(seat: dict) -> str:
    """What the seat says when the mouse rests on it, as rich text."""
    hero = seat["hero"]
    lines = [f"<b>{escape(hero['name'])}</b>\u3000{escape(hero['kingdom_name'])}"
             + (f"\u3000{escape(seat['role_name'])}" if seat["role_name"] else ""),
             f"体力 {seat['hp']}/{seat['max_hp']}\u3000手牌 {seat['hand']}"
             + (f"\u3000距离 {seat['distance']}" if not seat["me"] and seat["distance"] is not None else "")]
    skills = [f"【{escape(skill['name'])}】{'主公技，' if skill['lord'] else ''}{escape(skill['text'])}"
              for skill in hero["skills"]]
    if skills:
        lines.append("<br/>".join(skills))
    for where, cards in (("装备", seat["equips"]), ("判定区", seat["judge"])):
        if cards:
            lines.append("<br/>".join(f"{where}：{escape(card_words(card))}" for card in cards))
    return "<br/><br/>".join(lines)


class SeatPlate(QWidget):
    """One seat.  ``set_seat`` shows a seat's dictionary of the model (``presenter.game_view``); ``hit`` puts a
    number on the plate for a moment.  ``heightForWidth`` says how tall it is: its chips wrap."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._seat: dict | None = None
        self._identities = True
        self._compact = False
        self._chips_shown = True
        self._bubble = ""
        self._chips: list[QLabel] = []
        self._rows = 0
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self._bubble_gone)
        self.setFixedHeight(HEAD + BOTTOM)

    # -- what is shown ----------------------------------------------------------------------------------------

    def seat(self) -> dict | None:
        return self._seat

    def set_seat(self, seat: dict, identities: bool = True) -> None:
        """Show ``seat``.  ``identities``: the mode has hidden roles, so a seat whose role is not known shows a
        question mark where its role would be."""
        self._seat = seat
        self._identities = identities
        cards = list(seat["equips"]) + list(seat["judge"])
        if [chip.property("card") for chip in self._chips] != [card["id"] for card in cards]:
            for chip in self._chips:                  # gone now, not when the event loop gets to it
                chip.hide()
                chip.setParent(None)
                chip.deleteLater()
            self._chips = []
            for number, card in enumerate(cards):
                chip = QLabel(self)
                chip.setObjectName("Chip")
                chip.setProperty("judge", "true" if number >= len(seat["equips"]) else "false")
                chip.setProperty("card", card["id"])
                chip.setFixedHeight(CHIP_HEIGHT)
                self._chips.append(chip)
        for number, (chip, card) in enumerate(zip(self._chips, cards)):
            chip.setText(card["name"])
            chip.setProperty("name", card["name"])
            chip.setFixedWidth(chip.fontMetrics().horizontalAdvance(card["name"]) + ROOM)
            chip.setToolTip(("判定区：" if number >= len(seat["equips"]) else "装备：") + card_words(card))
        self.setToolTip(tooltip_of(seat))
        self._relayout()
        self.updateGeometry()
        self.update()

    def set_compact(self, compact: bool, chips: bool = True) -> None:
        """Compact: narrower, and one row of chips at the most (those that do not fit are counted).  ``chips``
        False: no chips at all, on a table too short to have them (the tool tip still lists the cards)."""
        compact, chips = bool(compact), bool(chips)
        if compact != self._compact or chips != self._chips_shown:
            self._compact, self._chips_shown = compact, chips
            self._relayout()
            self.updateGeometry()

    def chips_shown(self) -> bool:
        return self._chips_shown

    def hit(self, text: str, ms: int = 900) -> None:
        """Show ``text`` on the plate for ``ms`` milliseconds (how much vigour the seat lost)."""
        self._bubble = text
        self._bubble_timer.start(ms)
        self.update()

    def _bubble_gone(self) -> None:
        self._bubble = ""
        self.update()

    # -- how much room it takes -------------------------------------------------------------------------------

    def plate_width(self) -> int:
        return COMPACT_WIDTH if self._compact else FULL_WIDTH

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        rows = len(self._rows_for(width)) if self._chips and self._chips_shown else 0
        return HEAD + BOTTOM + ROW * rows

    def sizeHint(self) -> QSize:
        return QSize(self.plate_width(), self.heightForWidth(self.plate_width()))

    def minimumSizeHint(self) -> QSize:
        return QSize(self.plate_width(), HEAD + BOTTOM)

    def _rows_for(self, width: int) -> list[list]:
        """Which chips go on which row when the plate is ``width`` wide.  A compact plate has one row: the chips
        that fit, then ``[n]`` for the ``n`` that do not."""
        rows: list[list] = [[]]
        x = SIDE
        for number, chip in enumerate(self._chips):
            if rows[-1] and x + chip.width() > width - SIDE:
                if self._compact:
                    return [rows[-1][:-1] + [[len(self._chips) - len(rows[-1]) + 1]]]
                rows.append([])
                x = SIDE
            rows[-1].append(number)
            x += chip.width() + CHIP_GAP
        return rows

    def _relayout(self) -> None:
        width = self.width() if self.width() > 1 else self.plate_width()
        rows = self._rows_for(width) if self._chips_shown else []
        self._rows = len(rows) if self._chips else 0
        for chip in self._chips:
            chip.hide()
        y = HEAD
        for row in rows:
            x = SIDE
            for item in row:
                if isinstance(item, list):                  # [how many chips are not shown]: the last chip counts them
                    chip = self._chips[-1]
                    text = f"+{item[0]}"
                    chip.setToolTip(f"还有 {item[0]} 张，这里放不下")
                else:
                    chip = self._chips[item]
                    text = chip.property("name")             # back from counting, when it did
                if chip.text() != text:
                    chip.setText(text)
                    chip.setFixedWidth(chip.fontMetrics().horizontalAdvance(text) + ROOM)
                chip.show()
                chip.move(x, y)
                x += chip.width() + CHIP_GAP
            y += ROW
        self.setFixedHeight(HEAD + BOTTOM + ROW * self._rows)

    def resizeEvent(self, _event) -> None:
        self._relayout()

    # -- painting ---------------------------------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        seat = self._seat
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        if seat is None:
            return
        width = self.width()
        alive = seat["alive"]
        if not alive:
            painter.setOpacity(0.5)
        painter.setBrush(_colour("surface"))
        painter.setPen(QPen(_colour("accent") if seat["current"] else _colour("border"), 2 if seat["current"] else 1))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, HEAD - 1), 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(seat["hero"]["colour"]))
        painter.drawRoundedRect(QRectF(0.5, 0.5, 5, HEAD - 1), 2, 2)

        font = QFont(self.font())
        font.setPixelSize(16)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(_colour("danger") if alive and seat["hp"] <= 0 else _colour("text"))
        painter.drawText(QRectF(SIDE + 3, 4, 170, 24), Qt.AlignLeft | Qt.AlignVCenter, seat["hero"]["name"])
        x = SIDE + 3 + painter.fontMetrics().horizontalAdvance(seat["hero"]["name"]) + 8

        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(seat["hero"]["colour"]))
        painter.drawRoundedRect(QRectF(x, 9, 20, 18), 4, 4)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(x, 9, 20, 18), Qt.AlignCenter, seat["hero"]["kingdom_name"])
        x += 27
        if seat["me"]:
            painter.setPen(Qt.NoPen)
            painter.setBrush(_colour("accent"))
            painter.drawRoundedRect(QRectF(x, 10.5, 22, 15), 3, 3)
            painter.setPen(QColor("#1c1c1c"))
            painter.drawText(QRectF(x, 10.5, 22, 15), Qt.AlignCenter, "你")

        # the role on the right: named when it is known, a question mark when the mode hides it
        role = seat["role_name"]
        if role is None and self._identities and not seat["me"]:
            role, fill, ink, outline = "？", None, _colour("muted"), _colour("muted")
        elif role is None:
            role = ""
        else:
            fill = QColor(seat["role_colour"] or theme.TOKENS["muted"])
            fill.setAlpha(215)
            ink, outline = QColor("#ffffff"), None
        if role:
            role_width = painter.fontMetrics().horizontalAdvance(role) + 16
            box = QRectF(width - SIDE + 4 - role_width, 9.5, role_width, 17)
            painter.setPen(QPen(outline, 1) if outline else Qt.NoPen)
            painter.setBrush(fill if fill else Qt.NoBrush)
            painter.drawRoundedRect(box, 8, 8)
            painter.setPen(ink)
            painter.drawText(box, Qt.AlignCenter, role)

        # the second line: vigour, the cards in hand, and how far the seat is
        painter.setPen(QPen(_colour("danger"), 1.2))
        painter.setBrush(QColor(35, 43, 56))
        for index in range(seat["max_hp"]):
            painter.drawEllipse(QPointF(SIDE + 3 + 6 + index * 16, 38), 5.4, 5.4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(_colour("success"))
        for index in range(max(seat["hp"], 0)):
            painter.drawEllipse(QPointF(SIDE + 3 + 6 + index * 16, 38), 4.4, 4.4)
        x = SIDE + 3 + max(seat["max_hp"], 2) * 16 + 6
        painter.drawRoundedRect(QRectF(x, 31.5, 9, 13), 2, 2)
        painter.setPen(_colour("text"))
        painter.drawText(QRectF(x + 13, 28, 60, 20), Qt.AlignLeft | Qt.AlignVCenter, str(seat["hand"]))
        if self._bubble:
            right, colour, bold = self._bubble, _colour("danger"), True
        elif not alive:
            right, colour, bold = "阵亡", _colour("danger"), True
        elif not seat["me"] and seat["distance"] is not None:
            right, colour, bold = f"距离 {seat['distance']}", _colour("muted"), False
        else:
            right = ""
        if right:
            font.setBold(bold)
            if self._bubble:
                font.setPixelSize(15)
            painter.setFont(font)
            painter.setPen(colour)
            painter.drawText(QRectF(width - SIDE - 100, 27, 102, 22), Qt.AlignRight | Qt.AlignVCenter, right)

"""One seat of the table as it is drawn: a plate taller than it is wide.

Its kingdom and its hero's name on the first line, with its role at the right of that line.  Under them four rows on
each side: its vigour in a column at the left -- a dot for every point it has at most, and ``x/y`` once that is more
than four -- and its four slots for equipment in a column at the right, each with the card in it or with the word of
the slot.  Under those, how many cards it holds, one letter for every card lying in its judgement area, and how far
the seat is.  A seat that has fallen is dimmed and stamped 阵亡; the seat whose turn it is has a golden edge; when it
loses vigour, the number lost stands where its distance was, for a moment.  While a card or a skill is chosen that can
be for a seat, the seats it can be for are outlined and may be clicked (``set_choosing``, ``clicked``).
"""

from __future__ import annotations

from html import escape

from PyQt5.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import QToolTip, QWidget

from pokeshark import presenter

from . import theme

WIDTH = 116
HEIGHT = 124
EDGE = 5                 # the kingdom's colour along the left of the plate
HEAD = 24                # the first line
ROW = 19                 # one of the four rows under it
ROWS = len(presenter.EQUIP_SLOTS)
FOOT = HEIGHT - HEAD - ROW * ROWS     # the line under them
LEFT = EDGE + 4          # where the columns begin
HP_RIGHT = 41            # the vigour stands between LEFT and this; the slots from this to the right edge
ROOM = WIDTH - 6         # the right edge of what is written
JUDGE_SIDE = 16
JUDGE_SHOWN = 2          # how many judgement cards have a letter of their own
JUDGE_COLOUR = "#9a6bbf"


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


def card_words(card: dict) -> str:
    """A card in a sentence: its name, its suit and rank in brackets, then what it does."""
    suit = f"{card.get('suit_name') or ''} {card.get('rank') or ''}".strip()
    words = f"{card['name']}" + (f"（{suit}）" if suit else "")
    return words + (f"：{card['text']}" if card.get("text") else "")


def judge_letters(seat: dict) -> list[str]:
    """What stands for the cards in the judgement area of ``seat``: the first letter of each; when there are more
    than ``JUDGE_SHOWN``, the last one counts those that have no letter."""
    letters = [card["name"][:1] for card in seat["judge"]]
    if len(letters) > JUDGE_SHOWN:
        letters = letters[:JUDGE_SHOWN - 1] + [f"+{len(letters) - JUDGE_SHOWN + 1}"]
    return letters


def tooltip_of(seat: dict) -> str:
    """What the seat says when the mouse rests on it, as rich text."""
    hero = seat["hero"]
    lines = [f"<b>{escape(hero['name'])}</b>　{escape(hero['kingdom_name'])}"
             + (f"　{escape(seat['role_name'])}" if seat["role_name"] else ""),
             f"体力 {seat['hp']}/{seat['max_hp']}　手牌 {seat['hand']}"
             + (f"　距离 {seat['distance']}" if not seat["me"] and seat["distance"] is not None else "")]
    skills = [f"【{escape(skill['name'])}】{'主公技，' if skill['lord'] else ''}{escape(skill['text'])}"
              for skill in hero["skills"]]
    if skills:
        lines.append("<br/>".join(skills))
    for where, cards in (("装备", seat["equips"]), ("判定区", seat["judge"])):
        if cards:
            lines.append("<br/>".join(f"{where}：{escape(card_words(card))}" for card in cards))
    return "<br/><br/>".join(lines)


class SeatPlate(QWidget):
    """One seat, ``WIDTH`` by ``HEIGHT``.  ``set_seat`` shows a seat's dictionary of the model (``presenter.game_view``);
    ``set_choosing`` says whether the seat can be clicked for what is chosen and whether it is chosen; ``hit`` puts a
    number on the plate for a moment.  ``clicked`` carries the id of the seat."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._seat: dict | None = None
        self._identities = True
        self._targetable = self._targeted = False
        self._under_mouse = self._pressed = False
        self._bubble = ""
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self._bubble_gone)
        self.setFixedSize(WIDTH, HEIGHT)

    # -- what is shown ----------------------------------------------------------------------------------------

    def seat(self) -> dict | None:
        return self._seat

    def set_seat(self, seat: dict, identities: bool = True) -> None:
        """Show ``seat``.  ``identities``: the mode has hidden roles, so a seat whose role is not known shows a
        question mark where its role would be."""
        self._seat = seat
        self._identities = identities
        self.setToolTip(tooltip_of(seat))
        self.update()

    def set_choosing(self, targetable: bool, targeted: bool = False) -> None:
        """``targetable``: the seat can be clicked for what is chosen now; ``targeted``: it is chosen."""
        targetable, targeted = bool(targetable), bool(targetable and targeted)
        if (targetable, targeted) != (self._targetable, self._targeted):
            self._targetable, self._targeted = targetable, targeted
            self.setCursor(Qt.PointingHandCursor if targetable else Qt.ArrowCursor)
            self.update()

    def targetable(self) -> bool:
        """Whether a click on the plate is told (``clicked``) now."""
        return self._targetable

    def targeted(self) -> bool:
        return self._targeted

    def hit(self, text: str, ms: int = 900) -> None:
        """Show ``text`` on the plate for ``ms`` milliseconds (how much vigour the seat lost)."""
        self._bubble = text
        self._bubble_timer.start(ms)
        self.update()

    def _bubble_gone(self) -> None:
        self._bubble = ""
        self.update()

    def _right(self) -> tuple[str, bool, str]:
        """What stands at the right of the last line: the words, whether they are a warning, and their colour."""
        seat = self._seat
        if self._bubble:
            return self._bubble, True, "danger"
        if not seat["alive"]:
            return "阵亡", True, "danger"
        if not seat["me"] and seat["distance"] is not None:
            return f"距离 {seat['distance']}", False, "muted"
        return "", False, ""

    # -- painting ---------------------------------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        seat = self._seat
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        if seat is None:
            return
        width = self.width()
        if not seat["alive"]:
            painter.setOpacity(0.5)

        # the plate: its kingdom's colour along the left, and the edge (golden on the seat whose turn it is, red on a
        # seat that is chosen)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(seat["hero"]["colour"]))
        painter.drawRoundedRect(QRectF(0.5, 0.5, width - 1, HEIGHT - 1), 10, 10)
        painter.setBrush(_colour("surface"))
        painter.drawRoundedRect(QRectF(EDGE, 0.5, width - EDGE - 0.5, HEIGHT - 1), 8, 8)
        if self._targetable and self._under_mouse:
            painter.setBrush(QColor(255, 255, 255, 16))
            painter.drawRoundedRect(QRectF(EDGE, 0.5, width - EDGE - 0.5, HEIGHT - 1), 8, 8)
        edge = 2 if (seat["current"] or self._targeted) else 1
        painter.setPen(QPen(_colour("danger") if self._targeted else _colour("accent" if seat["current"] else "border"), edge))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(edge / 2, edge / 2, width - edge, HEIGHT - edge), 10, 10)
        if self._targetable:
            pen = QPen(_colour("accent_dim"), 1.2)
            pen.setStyle(Qt.DashLine)
            pen.setDashPattern([3, 2])
            painter.setPen(pen)
            painter.drawRoundedRect(QRectF(3.5, 3.5, width - 7, HEIGHT - 7), 7, 7)

        font = QFont(self.font())

        # the first line: the kingdom, the name, and the role at the right (named when it is known, a question mark
        # when the mode hides it)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(seat["hero"]["colour"]))
        painter.drawRoundedRect(QRectF(LEFT, 4, 16, 16), 3, 3)
        font.setPixelSize(11)
        font.setBold(False)
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(QRectF(LEFT, 4, 16, 16), Qt.AlignCenter, seat["hero"]["kingdom_name"])
        role, known = seat["role_name"], True
        if role is None and self._identities and not seat["me"]:
            role, known = "？", False
        elif role is None:
            role = ""
        role_left = ROOM
        if role:
            role_width = metrics.horizontalAdvance(role) + (12 if known else 8)
            box = QRectF(ROOM - role_width, 4.5, role_width, 15)
            role_left = box.left() - 4
            fill = QColor(seat["role_colour"] or theme.TOKENS["muted"])
            fill.setAlpha(215)
            painter.setPen(Qt.NoPen if known else QPen(_colour("muted"), 1))
            painter.setBrush(fill if known else Qt.NoBrush)
            painter.drawRoundedRect(box, 7.5, 7.5)
            painter.setPen(QColor("#ffffff") if known else _colour("muted"))
            painter.drawText(box, Qt.AlignCenter, role)
        font.setPixelSize(14)
        font.setBold(True)
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(_colour("danger") if seat["alive"] and seat["hp"] <= 0 else _colour("text"))
        name_left, name_room = LEFT + 20, max(0, int(role_left) - LEFT - 20)
        painter.drawText(QRectF(name_left, 3, name_room, 18), Qt.AlignLeft | Qt.AlignVCenter,
                         metrics.elidedText(seat["hero"]["name"], Qt.ElideRight, name_room))

        # under it, four rows: the vigour in a column at the left
        if seat["max_hp"] > ROWS:                       # more than four points: x/y, one over the other when side by
            now, most = str(seat["hp"]), f"/{seat['max_hp']}"     # side they would be wider than the column
            font.setPixelSize(16)
            font.setBold(True)
            big, tall = QFontMetrics(font), 18
            painter.setFont(font)
            small = QFont(font)
            small.setPixelSize(12)
            thin = QFontMetrics(small)
            side_by_side = big.horizontalAdvance(now) + thin.horizontalAdvance(most) <= HP_RIGHT - LEFT
            middle = HEAD + ROW * ROWS / 2
            top = middle - (9 if side_by_side else 19)
            left = LEFT + max(0, (HP_RIGHT - LEFT - big.horizontalAdvance(now) - thin.horizontalAdvance(most)) // 2)
            painter.setPen(_colour("danger") if seat["hp"] <= 0 else _colour("success"))
            painter.drawText(QRectF(left, top, big.horizontalAdvance(now) + 2, tall), Qt.AlignLeft | Qt.AlignVCenter, now)
            painter.setFont(small)
            painter.setPen(_colour("muted"))
            where = QRectF(left + big.horizontalAdvance(now), top, thin.horizontalAdvance(most) + 2, tall) if side_by_side \
                else QRectF(LEFT, middle + 1, HP_RIGHT - LEFT, 16)
            painter.drawText(where, Qt.AlignLeft | Qt.AlignVCenter, most)
        else:
            for index in range(seat["max_hp"]):
                middle = QPoint(LEFT + 16, round(HEAD + ROW * index + ROW / 2))
                if index < max(seat["hp"], 0):
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(_colour("success"))
                    painter.drawEllipse(middle, 5, 5)
                else:
                    painter.setPen(QPen(_colour("danger"), 1.2))
                    painter.setBrush(QColor(35, 43, 56))
                    painter.drawEllipse(middle, 5, 5)

        # and the four slots for equipment in a column at the right: the card in the slot, or the word of the slot
        font.setBold(False)
        for index, slot in enumerate(seat["slots"]):
            font.setPixelSize(12 if slot["card"] else 11)
            metrics = QFontMetrics(font)
            painter.setFont(font)
            painter.setPen(_colour("text") if slot["card"] else _colour("disabled"))
            room = ROOM - HP_RIGHT
            word = metrics.elidedText(slot["card"]["name"] if slot["card"] else slot["name"], Qt.ElideRight, room)
            painter.drawText(QRectF(HP_RIGHT, HEAD + ROW * index, room, ROW), Qt.AlignLeft | Qt.AlignVCenter, word)

        # the last line: the cards in hand, the judgement area, and how far the seat is
        top = HEAD + ROW * ROWS
        painter.setPen(Qt.NoPen)
        painter.setBrush(_colour("text"))
        painter.drawRoundedRect(QRectF(LEFT, top + 5.5, 9, 13), 2, 2)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(_colour("text"))
        painter.drawText(QRectF(LEFT + 12, top, 24, FOOT), Qt.AlignLeft | Qt.AlignVCenter, str(seat["hand"]))
        font.setPixelSize(10)
        painter.setFont(font)
        x = HP_RIGHT
        for letter in judge_letters(seat):
            painter.setPen(QPen(QColor(JUDGE_COLOUR), 1))
            painter.setBrush(_colour("card"))
            painter.drawRoundedRect(QRectF(x, top + 4, JUDGE_SIDE, JUDGE_SIDE), 3, 3)
            painter.setPen(_colour("text"))
            painter.drawText(QRectF(x, top + 4, JUDGE_SIDE, JUDGE_SIDE), Qt.AlignCenter, letter)
            x += JUDGE_SIDE + 2
        right, danger, colour = self._right()
        if right:
            font.setPixelSize(13 if self._bubble else (12 if danger else 11))
            font.setBold(danger)
            painter.setFont(font)
            painter.setPen(_colour(colour))
            painter.drawText(QRectF(ROOM - 60, top, 60, FOOT), Qt.AlignRight | Qt.AlignVCenter, right)

    # -- the mouse --------------------------------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._targetable and event.button() == Qt.LeftButton:
            self._pressed = True
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        pressed, self._pressed = self._pressed, False
        if pressed and self._seat is not None and self.rect().contains(event.pos()):
            self.clicked.emit(self._seat["id"])
            event.accept()

    def enterEvent(self, _event) -> None:
        self._under_mouse = True
        if self._targetable:
            self.update()

    def leaveEvent(self, _event) -> None:
        self._under_mouse = False
        if self._targetable:
            self.update()

    def event(self, event) -> bool:
        """What a card on the plate says when the mouse rests on that line: an equipment slot or a judgement card."""
        if event.type() == QEvent.ToolTip and self._seat is not None:
            words = self._tip_at(event.pos())
            if words:
                QToolTip.showText(event.globalPos(), words)
                return True
        return super().event(event)

    def _tip_at(self, position: QPoint) -> str:
        seat = self._seat
        top = HEAD + ROW * ROWS
        if HEAD <= position.y() < top and position.x() >= HP_RIGHT:
            slot = seat["slots"][min(ROWS - 1, (position.y() - HEAD) // ROW)]
            return "装备：" + card_words(slot["card"]) if slot["card"] else slot["name"]
        step = JUDGE_SIDE + 2
        if position.y() >= top and HP_RIGHT <= position.x() < HP_RIGHT + JUDGE_SHOWN * step:
            index = min(len(seat["judge"]) - 1, (position.x() - HP_RIGHT) // step)
            if index >= 0:
                return "判定区：" + card_words(seat["judge"][index])
        return ""

    def sizeHint(self) -> QSize:
        return QSize(WIDTH, HEIGHT)

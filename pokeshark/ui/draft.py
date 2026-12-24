"""The screen of the pick of heroes (选将, 2026-12-25, ``engine/draft.py``): the candidates of the seat the person
plays, drawn as the heroes they are; the picks already made, each with the seat as a line of the log names it; and
the keys that answer -- a candidate is clicked (again), then 确定 sends it.

The model is the draft's (``presenter.draft_model``): every candidate carries the whole ``hero_view``, so the card
is drawn from it as a seat's card is -- the portrait of the hero (or the host's sprite of it; a hero of neither is
drawn as its name in the window, as every piece of the page draws without a picture), its kingdom as a badge over a
corner, its name, its vigour, and the names of its skills (what each does is the card's tool tip).  A candidate
another seat's pick has taken (the lord's, before the others choose) is drawn dim and is not clickable."""

from __future__ import annotations

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from . import art as art_module
from . import theme as theme_module
from .art import Art
from .label import WrappedLabel
from .seat import sprite_address

CARD_W, CARD_H = 168, 236
"""The size of a card of a candidate: a portrait of 96, its name, its vigour and two rows of the names of its skills."""
PORTRAIT = 96


class CandidateCard(QWidget):
    """One candidate, drawn as a seat's card is drawn; clicked, it is the one the key that confirms sends."""

    clicked = pyqtSignal(str)

    def __init__(self, hero: dict, pictures: Art | None, parent=None) -> None:
        super().__init__(parent)
        self._hero = hero
        self._pictures = pictures
        self._picked = False
        self._dim = False
        self.setFixedSize(QSize(CARD_W, CARD_H))
        skills = "\n".join(f"【{skill['name']}】{'（主公技）' if skill['lord'] else ''}{skill['text']}"
                           .replace("\n", " ") for skill in hero["skills"])
        heart = "+ ½" if hero["half_heart"] else ""
        self.setToolTip(f"{hero['kingdom_name']}\u3000{hero['name']}\u3000{hero['hp']} 点体力{heart}\n{skills}")
        address = hero["art"] or sprite_address(hero)
        self._portrait = (art_module.scaled(pictures, address, QSize(PORTRAIT - 2, PORTRAIT - 2))
                          if address else None)

    def set_picked(self, picked: bool) -> None:
        if picked != self._picked:
            self._picked = picked
            self.update()

    def set_dim(self, dim: bool) -> None:
        """A candidate another seat's pick has taken: drawn dim, never clickable."""
        if dim != self._dim:
            self._dim = dim
            self.update()

    def mousePressEvent(self, event) -> None:
        if not self._dim:
            self.clicked.emit(self._hero["id"])

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        tokens = theme_module.TOKENS
        width, height = self.width(), self.height()
        card = QRectF(0.5, 0.5, width - 1, height - 1)
        painter.setPen(QPen(QColor(tokens["border"]), 1))
        painter.setBrush(QColor(tokens["card"]))
        painter.drawRoundedRect(card, 8, 8)
        edge = QColor(tokens["highlight"] if self._picked else tokens["edge_dim"])
        painter.setPen(QPen(edge, 2 if self._picked else 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(card.adjusted(1, 1, -1, -1), 8, 8)
        # the portrait, a window of PORTRAIT at the top, the kingdom over its left corner
        window = QRectF((width - PORTRAIT) / 2, 10, PORTRAIT, PORTRAIT)
        painter.setPen(QPen(QColor(tokens["edge_dim"]), 1))
        painter.setBrush(QColor(tokens["surface"]))
        painter.drawRoundedRect(window, 6, 6)
        if self._portrait is not None:
            painter.drawPixmap(window.toRect().adjusted(1, 1, -1, -1), self._portrait)
        else:
            painter.setPen(QColor(tokens["muted"]))
            painter.setFont(art_module.font(self._pictures, self.font(), 15, bold=True))
            painter.drawText(window.adjusted(4, 0, -4, 0), Qt.AlignCenter | Qt.TextWordWrap, self._hero["name"])
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self._hero["colour"]))
        badge = QRectF(window.left(), window.top(), 36, 17)
        painter.drawRoundedRect(badge, 4, 4)
        painter.setPen(QColor(tokens["on_primary"]))
        painter.setFont(art_module.font(self._pictures, self.font(), 11, bold=True))
        painter.drawText(badge, Qt.AlignCenter, self._hero["kingdom_name"])
        # the name, then the vigour, then the names of the skills
        painter.setPen(QColor(tokens["text"]))
        painter.setFont(art_module.font(self._pictures, self.font(), 15, bold=True))
        name = QFontMetrics(painter.font()).elidedText(self._hero["name"], Qt.ElideRight, width - 12)
        painter.drawText(QRectF(0, window.bottom() + 3, width, 20), Qt.AlignCenter, name)
        painter.setPen(QColor(tokens["muted"]))
        painter.setFont(art_module.font(self._pictures, self.font(), 11))
        vigour = f"{self._hero['hp']} 点体力" + ("+ ½" if self._hero["half_heart"] else "")
        painter.drawText(QRectF(0, window.bottom() + 24, width, 15), Qt.AlignCenter, vigour)
        painter.setPen(QColor(tokens["text"]))
        painter.setFont(art_module.font(self._pictures, self.font(), 11, bold=True))
        row = window.bottom() + 44
        names = [skill["name"] for skill in self._hero["skills"]]
        for line in (names[:2], names[2:4]):
            if not line:
                break
            painter.drawText(QRectF(8, row, width - 16, 16), Qt.AlignCenter, "　".join(line))
            row += 17
        if len(names) > 4:
            painter.setPen(QColor(tokens["muted"]))
            painter.drawText(QRectF(8, row, width - 16, 14), Qt.AlignCenter, f"等 {len(names)} 个技能")
        if self._dim:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(13, 37, 31, 190))
            painter.drawRoundedRect(card, 8, 8)
            painter.setPen(QColor(tokens["muted"]))
            painter.setFont(art_module.font(self._pictures, self.font(), 13, bold=True))
            painter.drawText(card, Qt.AlignCenter, "已被选")


class DraftPanel(QFrame):
    """The whole screen: a panel as the set-up's is, what the request says at its head, the picks already made, the
    candidates, and the keys -- 离开 at the left, 确定 at the right."""

    confirmed = pyqtSignal(str)
    """The key that confirms was pressed: the hero picked (``picked``) goes to the table."""
    leave_clicked = pyqtSignal()
    """The key that leaves a game that has not begun: back at the set-up."""

    def __init__(self, pictures: Art | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("DraftScreen")
        self._pictures = pictures
        self._picked: str | None = None
        self._cards: dict[str, CandidateCard] = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setMaximumWidth(1000)
        outer.addWidget(panel, 0, Qt.AlignHCenter)
        outer.addStretch(1)
        column = QVBoxLayout(panel)
        column.setContentsMargins(22, 16, 22, 16)
        column.setSpacing(8)
        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("Turn")
        column.addWidget(self.lbl_title)
        self.lbl_message = WrappedLabel()
        self.lbl_message.setObjectName("Hint")
        column.addWidget(self.lbl_message)
        self.taken_row = QWidget()
        self.taken_layout = QHBoxLayout(self.taken_row)
        self.taken_layout.setContentsMargins(0, 0, 0, 0)
        self.taken_layout.setSpacing(8)
        column.addWidget(self.taken_row)
        self._scroll = QScrollArea()
        self._scroll.setObjectName("DraftScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        holder = QWidget()
        holder.setObjectName("DraftHolder")
        self.grid = QHBoxLayout(holder)
        self.grid.setContentsMargins(0, 4, 0, 4)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self._scroll.setWidget(holder)
        self._scroll.setMinimumHeight(CARD_H + 30)   # the row of the candidates: one card tall, more where it scrolls
        column.addWidget(self._scroll, 1)
        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.btn_leave = QPushButton("离开")
        self.btn_leave.setToolTip("离开这一局；还没有开始的一局不记录")
        self.btn_leave.clicked.connect(self.leave_clicked)
        foot.addWidget(self.btn_leave)
        foot.addStretch(1)
        self.btn_confirm = QPushButton("确定")
        self.btn_confirm.setObjectName("Primary")
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.clicked.connect(self._confirm)
        foot.addWidget(self.btn_confirm)
        column.addLayout(foot)

    # -- what is shown -----------------------------------------------------------------------------------------

    def present(self, model: dict, pictures: Art | None = None) -> None:
        """Draw the draft of ``model`` (``presenter.draft_model``).  A request that is not the pick's is not one
        this screen answers: it keeps what it showed."""
        draft = model.get("draft")
        if draft is None:
            return
        self._pictures = pictures if pictures is not None else self._pictures
        self.lbl_title.setText(draft["title"])
        self.lbl_message.setText(draft["message"])
        for seat in range(self.taken_layout.count() - 1, -1, -1):
            item = self.taken_layout.takeAt(seat)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()
        for entry in draft["taken"]:
            chip = QLabel(f"{entry['word']}\u3000【{entry['hero']['name']}】")
            chip.setObjectName("Detail")
            chip.setToolTip(entry["hero"]["name"])
            self.taken_layout.addWidget(chip)
        self.taken_layout.addStretch(1)
        self.taken_row.setVisible(bool(draft["taken"]))
        self._picked = None
        for card in self._cards.values():
            card.hide()
            card.deleteLater()
        self._cards = {}
        while self.grid.count() > 0:                 # the cards, then the stretch that keeps them centred
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for hero in draft["candidates"]:
            card = CandidateCard(hero, self._pictures)
            card.clicked.connect(self._pick)
            self.grid.addWidget(card)
            self._cards[hero["id"]] = card
        for hero in draft["unavailable"]:
            card = CandidateCard(hero, self._pictures)
            card.set_dim(True)
            self.grid.addWidget(card)
            self._cards[hero["id"]] = card
        self.grid.addStretch(1)
        # the row of the candidates is as wide as the cards take (to the panel's most): a QScrollArea asks for no
        # width of what it holds, and would leave the panel narrow
        count = len(self._cards)
        self._scroll.setMinimumWidth(min(956, count * CARD_W + (count - 1) * 10 + 12))
        self.btn_confirm.setEnabled(False)

    def picked(self) -> str | None:
        """The hero the person clicked, and the key that confirms would send; None where none is."""
        return self._picked

    # -- inside ------------------------------------------------------------------------------------------------

    def _pick(self, hero_id: str) -> None:
        self._picked = hero_id
        for other_id, card in self._cards.items():
            card.set_picked(other_id == hero_id and not card._dim)
        self.btn_confirm.setEnabled(True)

    def _confirm(self) -> None:
        if self._picked is not None:
            self.confirmed.emit(self._picked)

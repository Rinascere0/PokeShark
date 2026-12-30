"""The screen of the pick of heroes (选将, 2026-12-25, ``engine/draft.py``): the candidates of the seat the person
plays, drawn as the heroes they are; the picks already made, each with the seat as a line of the log names it; and
the keys that answer -- a candidate is clicked (again), then 确定 sends it.

The model is the draft's (``presenter.draft_model``): every candidate carries the whole ``hero_view``, so the card
is drawn from it as a seat's card is -- the portrait of the hero (or the host's sprite of it; a hero of neither is
drawn as its name in the window, as every piece of the page draws without a picture), its kingdom as a badge over a
corner, its name, its vigour, and the names of its skills (what each does is the card's tool tip).  A candidate
another seat's pick has taken (the lord's, before the others choose) is drawn dim and is not clickable."""

from __future__ import annotations

from PyQt5.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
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
        self._order_no: int | None = None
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

    def set_order_no(self, no: int | None) -> None:
        """The place of the mounting order the hero stands in (擂台's order phase), None where it stands in none."""
        if no != self._order_no:
            self._order_no = no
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
            painter.setPen(QColor(tokens["on_primary"]))
            painter.setFont(art_module.font(self._pictures, self.font(), 40, bold=True))
            painter.drawText(card, Qt.AlignCenter, "×")
        if self._order_no is not None:
            # the place of the mounting order, over the top right corner (the user's word of 2026-12-30)
            mark = QRectF(width - 26, 4, 22, 22)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(tokens["highlight"]))
            painter.drawEllipse(mark)
            painter.setPen(QColor(tokens["on_primary"]))
            painter.setFont(art_module.font(self._pictures, self.font(), 12, bold=True))
            painter.drawText(mark, Qt.AlignCenter, str(self._order_no))


class DarkCard(QWidget):
    """A dark card of the arena's draft (擂台，2026-12-30): a card the size of any candidate whose whole face is
    the back of a card (the user's word of that day: it says no word); clicked, it is the place ``pick_id``
    (hidden:N) the key that confirms sends.  A card another side's pick has taken is dim and marked ×, who took it
    is the tool tip; never clickable.  ``back`` is the address of the card back the model's art carries."""

    clicked = pyqtSignal(str)

    def __init__(self, pick_id: str | None, taken_word: str | None, back: str | None,
                 pictures: Art | None, parent=None) -> None:
        super().__init__(parent)
        self._pick_id = pick_id
        self._taken_word = taken_word
        self._pictures = pictures
        self._picked = False
        self._dim = taken_word is not None
        self._back = art_module.scaled(pictures, back, QSize(CARD_W - 12, CARD_H - 12))
        if taken_word:
            self.setToolTip(f"{taken_word}已取")
        self.setFixedSize(QSize(CARD_W, CARD_H))

    def set_picked(self, picked: bool) -> None:
        if picked != self._picked:
            self._picked = picked
            self.update()

    def mousePressEvent(self, event) -> None:
        if self._pick_id is not None:
            self.clicked.emit(self._pick_id)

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
        window = card.adjusted(5.5, 5.5, -5.5, -5.5)
        painter.setPen(QPen(QColor(tokens["edge_dim"]), 1))
        painter.setBrush(QColor(tokens["surface"]))
        painter.drawRoundedRect(window, 6, 6)
        if self._back is not None:
            painter.drawPixmap(window.toRect().adjusted(1, 1, -1, -1), self._back)
        if self._taken_word is not None:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(13, 37, 31, 190))
            painter.drawRoundedRect(card, 8, 8)
            painter.setPen(QColor(tokens["on_primary"]))
            painter.setFont(art_module.font(self._pictures, self.font(), 40, bold=True))
            painter.drawText(card, Qt.AlignCenter, "×")


def model_art_back(art: dict | None) -> str | None:
    """The address of the card back the model's art carries (the arena's dark cards draw it), None where none."""
    return (art or {}).get("card_back")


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
        self._model_art: dict | None = None
        self._picked: str | None = None
        self._cards: dict[str, CandidateCard] = {}
        # the arena's order phase (2026-12-30, the user's word): the heroes staged for the mounting order but not
        # confirmed yet -- a click puts one in the first free slot, another takes it out; and the rest of a
        # confirmed order, which the panel answers itself as their requests come
        # three places, each a hero id or None: a click fills the FIRST FREE place, another empties THAT place
        # alone (2026-12-31, the user's word -- none of the later heroes steps forward)
        self._staged: list[str | None] = [None, None, None]
        self._pending: list[str] = []
        self._draft: dict = {}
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
        # the arena's own rows (擂台，2026-12-30): the word of the roles, the cards the player holds, and the three
        # slots of the mounting order -- hidden in every other draft
        self.lbl_role = QLabel()
        self.lbl_role.setObjectName("Detail")
        self.lbl_role.setVisible(False)
        column.addWidget(self.lbl_role)
        self.mine_row = QWidget()
        self.mine_layout = QHBoxLayout(self.mine_row)
        self.mine_layout.setContentsMargins(0, 0, 0, 0)
        self.mine_layout.setSpacing(6)
        self.mine_row.setVisible(False)
        column.addWidget(self.mine_row)
        self.order_row = QWidget()
        self.order_layout = QHBoxLayout(self.order_row)
        self.order_layout.setContentsMargins(0, 0, 0, 0)
        self.order_layout.setSpacing(10)
        self.order_row.setVisible(False)
        column.addWidget(self.order_row)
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
        self._model_art = model.get("art")
        self.lbl_title.setText(draft["title"])
        self.lbl_message.setText(draft["message"])
        if draft.get("kind") == "arena":
            return self._present_arena(draft)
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
        self._staged = [None, None, None]
        self._pending = []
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

    # -- the arena's draft -------------------------------------------------------------------------------------

    def _clear_row(self, layout: QHBoxLayout) -> None:
        for at in range(layout.count() - 1, -1, -1):
            item = layout.takeAt(at)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()

    def _present_arena(self, draft: dict) -> None:
        """The ten cards five face up and five dark (擂台，2026-12-30): the word of the roles, the chips of what
        has been taken, the cards the player holds, and -- once the cards have run out -- the three slots of the
        mounting order above the cards left to place.  What answering with takes each card is its ``pick_id``."""
        back = (model_art_back(self._model_art) if self._model_art else None)
        self.lbl_role.setText(f"你是{draft['role_word']}" + (f"　轮到{draft['turn_word']}选牌" if draft.get("turn_word") else ""))
        self.lbl_role.setVisible(True)
        self._clear_row(self.taken_layout)
        for chip in draft["taken_chips"]:
            word = (f"{chip['word']}\u3000暗牌" if chip["dark"]
                    else f"{chip['word']}\u3000【{chip['hero']['name']}】")
            label = QLabel(word)
            label.setObjectName("Detail")
            self.taken_layout.addWidget(label)
        self.taken_layout.addStretch(1)
        self.taken_row.setVisible(bool(draft["taken_chips"]))
        self._clear_row(self.mine_layout)
        for hero in draft["my_cards"]:
            chip = QLabel(hero["name"])
            chip.setObjectName("Detail")
            chip.setStyleSheet(f"#Detail {{ border-left: 4px solid {hero['colour']}; padding-left: 6px; }}")
            chip.setToolTip(hero["kingdom_name"] + "\u3000" + hero["name"] + "\u3000" + str(hero["hp"]) + " 点体力")
            self.mine_layout.addWidget(chip)
        self.mine_layout.addStretch(1)
        self.mine_row.setVisible(bool(draft["my_cards"]))
        self._clear_row(self.order_layout)
        order = draft.get("order") or {}
        # a new order of the mounting: staged heroes of a request that is gone stand again only while the phase
        # goes on; any other draft (a new game among them) starts with nothing staged and nothing to answer
        if draft["phase"] == "order":
            self._draft = draft
            # the places behind the server's placed ones stand as they were; a place the server has taken
            # (a hero of a former request, sent by the panel itself) empties here
            placed_len = len((draft.get("order") or {}).get("mine", []))
            for at in range(min(placed_len, 3)):
                self._staged[at] = None
        else:
            self._staged = [None, None, None]
            self._pending = []
            self._draft = {}
        self._fill_slots(draft)
        self.order_row.setVisible(draft["phase"] == "order")
        self._picked = None
        for card in self._cards.values():
            card.hide()
            card.deleteLater()
        self._cards = {}
        while self.grid.count() > 0:
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        if draft["phase"] == "order":
            for hero in order.get("left", []):
                card = CandidateCard(hero, self._pictures)
                card.clicked.connect(self._pick)
                self.grid.addWidget(card)
                self._cards[hero["id"]] = card
            self._stamp_order(draft)
        else:
            for card_dict in draft["cards"]:
                if card_dict["pick_id"] is not None and not str(card_dict["pick_id"]).startswith("hidden:"):
                    card = CandidateCard(card_dict["hero"], self._pictures)
                    if card_dict["taken_word"]:
                        card.set_dim(True)
                    card.clicked.connect(self._pick)
                elif card_dict["pick_id"] is not None:
                    card = DarkCard(card_dict["pick_id"], None, back, self._pictures)
                    card.clicked.connect(self._pick)
                elif card_dict["hero"] is not None:
                    # the player's own dark pick, drawn as the hero it is (the model says it to them alone)
                    card = CandidateCard(card_dict["hero"], self._pictures)
                    card.clicked.connect(self._pick)
                else:
                    card = DarkCard(None, card_dict["taken_word"], back, self._pictures)
                self.grid.addWidget(card)
                self._cards[card_dict["pick_id"] or card_dict["taken_word"] or id(card_dict)] = card
        self.grid.addStretch(1)
        count = len(self._cards)
        self._scroll.setMinimumWidth(min(956, count * CARD_W + (count - 1) * 10 + 12))
        placed = len(order.get("mine", []))
        if draft["phase"] == "order":
            filled = sum(1 for one in self._staged if one is not None)
            self.btn_confirm.setEnabled(filled > 0 and filled + placed >= 3)
        else:
            self.btn_confirm.setEnabled(False)
        # the rest of an order once confirmed answers itself (the user's word of 2026-12-30, as the web page's
        # ``gotTable`` does): one hero for each request that comes, drawn out a turn of the event loop later, so
        # that this drawing stands before the answer that replaces it
        if draft["phase"] == "order" and self._pending:
            hero_id = self._pending.pop(0)
            if hero_id in self._staged:
                self._staged[self._staged.index(hero_id)] = None
                self._stamp_order(draft)
                self._fill_slots(draft)
            QTimer.singleShot(0, lambda: self.confirmed.emit(hero_id))

    def _fill_slots(self, draft: dict) -> None:
        """The three slots of the mounting order: the server's placed ones first, then the staged ones at their
        OWN places -- a click fills the first free one, another click empties that place alone."""
        self._clear_row(self.order_layout)
        order = draft.get("order") or {}
        placed = list(order.get("mine", []))
        left = {hero["id"]: hero for hero in order.get("left", [])}
        for at in range(3):
            hero = placed[at] if at < len(placed) else left.get(self._staged[at] or "")
            slot = QLabel(f"{at + 1}. {hero['name'] if hero else '（空）'}")
            slot.setObjectName("Detail")
            slot.setMinimumWidth(120)
            self.order_layout.addWidget(slot)

    def _stamp_order(self, draft: dict) -> None:
        """The number of the mounting order over the corner of every staged card -- the ABSOLUTE place (a hole
        behind it stays a hole), none on the others."""
        for card in self._cards.values():
            card.set_order_no(None)
        for at, hero_id in enumerate(self._staged):
            if hero_id is not None:
                card = self._cards.get(hero_id)
                if card is not None:
                    card.set_order_no(at + 1)

    # -- inside ------------------------------------------------------------------------------------------------

    def _pick(self, hero_id: str) -> None:
        draft = self._draft or {}
        if draft.get("phase") == "order":
            placed = len((draft.get("order") or {}).get("mine", []))
            filled = sum(1 for one in self._staged if one is not None)
            if hero_id in self._staged:
                self._staged[self._staged.index(hero_id)] = None
            elif filled + placed < 3:
                for at in range(placed, 3):
                    if self._staged[at] is None:
                        self._staged[at] = hero_id
                        break
            self._stamp_order(draft)
            self._fill_slots(draft)
            filled = sum(1 for one in self._staged if one is not None)
            self.btn_confirm.setEnabled(filled > 0 and filled + placed >= 3)
            return
        self._picked = hero_id
        for other_id, card in self._cards.items():
            card.set_picked(other_id == hero_id and not card._dim)
        self.btn_confirm.setEnabled(True)

    def _confirm(self) -> None:
        draft = self._draft or {}
        if draft.get("phase") == "order":
            # the order goes out one hero at a time, from the first filled place; the rest go as their requests
            # come (``_present_arena``); the key answers only once the three of the order stand in it
            placed = len((draft.get("order") or {}).get("mine", []))
            filled = sum(1 for one in self._staged if one is not None)
            if filled == 0 or filled + placed < 3:
                return
            for at in range(placed, 3):
                if self._staged[at] is not None:
                    hero_id = self._staged[at]
                    self._staged[at] = None
                    break
            self._pending = [one for one in self._staged[placed:] if one is not None]
            self.btn_confirm.setEnabled(False)
            self._stamp_order(draft)
            self._fill_slots(draft)
            self.confirmed.emit(hero_id)
            return
        if self._picked is not None:
            self.confirmed.emit(self._picked)

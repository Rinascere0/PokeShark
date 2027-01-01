"""The codex (图鉴): the reference the set-up page opens beside its key.

What the user asked for on 2026-12-17: a place where every hero's skills can be looked up, and where how the game is
played -- and where a beginner begins -- is written down.  The desktop page of it is here; ``pokeshark/web/shark.js``
has the other.  Both draw one model, ``presenter.codex_view``: three tabs (武将, 牌, 玩法), each of groups of entries, and
every word in it is the theme's or the data's.

At the left stand the groups of the tab on their keys -- a pack of the heroes named after Pokémon, a kind of cards --,
what the group is about, and an entry on a key for each hero or card in it, with the colour of its kingdom along its left.
At the right stands the entry: its portrait or its card, its name in the font of the theme and its facts, and under them
its lines -- a skill with what it is and what it does, a phase of a turn, a lead word and its sentence.  A line may name
another entry (a hero recommended to a beginner): its name is a way there.

The tabs are remembered while the page lives: the codex opens where it was left.  ``back_clicked`` says that the key that
goes back was pressed, or Escape.
"""

from __future__ import annotations

import html
from typing import Any, Mapping

from PyQt5.QtCore import QUrl, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                             QTextBrowser, QVBoxLayout, QWidget)

from pokeshark import presenter

from . import art, theme
from .action_bar import FlowLayout
from .card import CardFace
from .label import WrappedLabel
from .seat import SeatPlate, _rounded

PORTRAIT = QSize(96, 132)
"""The window of a hero's portrait: the proportion of the theme's portraits (232 x 320), so that one stands whole in it."""
NAME = 18
"""The pixel size a hero's or a card's name is written at."""
NAV = 300
"""How wide the column of the groups and the entries is."""
PANEL = 960
"""The most the codex is wide: the lines of an entry are read at a length the eye can follow."""
ADDRESS = "{} {}/{}"
"""How a line names the entry it goes to (a tab, a group in it and an entry in that), as the link of the codex's text
carries it."""
RULE = "QPushButton#CodexEntry { border-left: 3px solid %s; }"
"""The colour of a hero's kingdom along the left of its key."""


class Portrait(QWidget):
    """The portrait of a hero as the codex shows it: the picture of the theme over the whole window, or -- for a hero the
    theme has no portrait of -- a sprite of the host's standing whole in the middle, over a ground in the colour of the
    kingdom (as a seat's card has it, ``ui/seat.py``, without the badges and the marks)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._entry: dict | None = None
        self.setFixedSize(PORTRAIT)

    def set_entry(self, entry: dict | None) -> None:
        """Show the hero of ``entry`` (its ``art``, its colour and its ``id``); None shows a plain ground."""
        self._entry = entry
        self.update()

    def paintEvent(self, _event) -> None:
        window = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        kingdom = QColor((self._entry or {}).get("colour") or "#9a9a9a")
        ground = QLinearGradient(window.topLeft(), window.bottomLeft())
        ground.setColorAt(0.0, kingdom.darker(260))
        ground.setColorAt(1.0, QColor(theme.TOKENS["surface"]))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(ground))
        painter.drawRoundedRect(window, 8, 8)
        # the picture as a seat's card draws it for the same hero (ui/seat.py, ``_portrait``)
        picture, spread = SeatPlate._portrait({"hero": self._entry or {}}, art.of(self), window) if self._entry else (None, False)
        if picture is not None:
            painter.save()
            painter.setClipPath(_rounded(window, 8))
            if spread:
                art.in_window(painter, picture, window, 8,
                              QPointF(round(window.center().x() - picture.width() / (2 * picture.devicePixelRatio())),
                                      round(window.top())))
            else:
                painter.drawPixmap(QPointF(window.center().x() - picture.width() / 2,
                                           window.center().y() - picture.height() / 2), picture)
            painter.restore()
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(theme.TOKENS["border"]), 1))
        painter.drawRoundedRect(window, 8, 8)


def clear(layout) -> None:
    """Take every widget out of ``layout``: hidden and without a parent at once, and gone at the next turn of the loop (a
    widget taken out with ``deleteLater`` alone stays drawn until then)."""
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()


def paragraphs(entry: Mapping[str, Any]) -> str:
    """The lines of ``entry`` as the codex's text shows them, one paragraph each.  A line with a name opens with it -- a
    skill, a phase, a mode --, in the colour of the accent, with what stands beside it (锁定技, how many players) in the
    muted colour after it, and its text under it; where the line is ``inline`` (a lead word and its sentence: 出牌, 使用,
    难度) the text follows the name on the same line.  The name of a line that goes to another entry is a link there, in the
    colour of what can be clicked.  A line with text alone is a paragraph.  Every word is escaped: a name or a sentence is
    never markup."""
    colours = theme.TOKENS
    out = []
    for line in entry.get("lines", ()):
        text = html.escape(str(line.get("text") or ""))
        head = ""
        if line.get("name"):
            word = html.escape("【" + line["name"] + "】")
            if line.get("to"):
                where = ADDRESS.format(*(html.escape(str(line["to"].get(key, "")), quote=True) for key in ("tab", "group", "entry")))
                head = f'<a href="{where}" style="color:{colours["target"]};">{word}</a>'
            else:
                head = f'<b style="color:{colours["accent"]};">{word}</b>'
            if line.get("tag"):
                head += f' <span style="color:{colours["muted"]};">{html.escape(line["tag"])}</span>'
        if head and text and not line.get("inline"):
            head += "<br/>"                      # the name (and what it is) on a line of its own, what it does under it
        out.append(f'<p style="margin-top:0px; margin-bottom:10px;">{head}{text}</p>')
    return "".join(out)


def facts_of(entry: Mapping[str, Any]) -> str:
    """The facts of ``entry`` as one line of rich text, each in its colour."""
    return presenter.GAP.join(
        f'<span style="color:{fact.get("colour") or theme.TOKENS["muted"]};">{html.escape(str(fact.get("text", "")))}</span>'
        for fact in entry.get("facts", ()) if fact.get("text"))


class CodexPage(QWidget):
    """The codex as one control (the module says what it shows).

    ``go_to`` shows a tab, a group in it and an entry in that, and the first there is wherever one of them is not there;
    ``shown`` says which are shown.  ``back_clicked`` is said by the key that goes back, and by Escape.
    """

    back_clicked = pyqtSignal()

    def __init__(self, codex: Mapping[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CodexPage")
        self._codex = codex
        self._tabs = [tab for tab in codex.get("tabs", ()) if any(group.get("entries") for group in tab.get("groups", ()))]
        """The tabs that have an entry, as the model lists them."""
        self._shown: tuple[str, str, str] | None = None        # the tab, the group and the entry shown, by their ids
        self._drawn: tuple[str, str] | None = None             # the tab whose keys and the group whose entries stand on the page
        self._entry_shown: str | None = None                  # the entry whose head and lines were put on the page last
        self._drawing = False                                # while the page itself sets a key on: its signal is not its own to answer
        self._build()
        if self._tabs:
            self.go_to(self._tabs[0]["id"])

    def _build(self) -> None:
        codex = self._codex
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setMaximumWidth(PANEL)
        outer.addWidget(panel)
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        # the head: the name of the codex, a key for each tab, and at the right the key that goes back to the set-up
        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel(str(codex.get("title", "")))
        title.setObjectName("Title")
        head.addWidget(title)
        self._tab_keys = QButtonGroup(self)
        self._tab_keys.setExclusive(True)
        for index, tab in enumerate(self._tabs):
            button = QPushButton(tab["name"])
            button.setObjectName("CodexTab")
            button.setCheckable(True)
            button.setProperty("id", tab["id"])
            self._tab_keys.addButton(button, index)
            head.addWidget(button)
        self._tab_keys.buttonToggled[QAbstractButton, bool].connect(self._tab_toggled)
        head.addStretch(1)
        self.btn_back = QPushButton(str(codex.get("back", "")))
        self.btn_back.clicked.connect(self.back_clicked)
        head.addWidget(self.btn_back)
        box.addLayout(head)
        # the body: at the left the groups of the tab and the entries of the group, at the right the entry
        body = QHBoxLayout()
        body.setSpacing(14)
        box.addLayout(body, 1)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFixedWidth(NAV)
        self.scroll.setStyleSheet("background: transparent;")
        self.scroll.viewport().setStyleSheet("background: transparent;")
        self.nav = QWidget()
        column = QVBoxLayout(self.nav)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.group_keys = FlowLayout(spacing=6)
        column.addLayout(self.group_keys)
        self.lbl_note = WrappedLabel()
        self.lbl_note.setObjectName("Hint")
        column.addWidget(self.lbl_note)
        self.chips = FlowLayout(spacing=6)
        column.addLayout(self.chips)
        column.addStretch(1)
        self.scroll.setWidget(self.nav)
        body.addWidget(self.scroll)
        self._group_key_group = QButtonGroup(self)
        self._group_key_group.setExclusive(True)
        self._group_key_group.buttonClicked[QAbstractButton].connect(self._group_clicked)
        self._chip_group = QButtonGroup(self)
        self._chip_group.setExclusive(True)
        self._chip_group.buttonClicked[QAbstractButton].connect(self._entry_clicked)
        detail = QWidget()
        column = QVBoxLayout(detail)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        body.addWidget(detail, 1)
        self.entry_head = QHBoxLayout()
        self.entry_head.setSpacing(14)
        self.portrait = Portrait()
        self.entry_head.addWidget(self.portrait, 0, Qt.AlignTop)
        self.face = CardFace("hand", reference=True)      # the codex says what a card looks like: its picture
                                                          # stands while the page draws 简易 (PENDING 149)
        self.entry_head.addWidget(self.face, 0, Qt.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(2)
        self.lbl_name = QLabel()
        self.lbl_name.setObjectName("CodexName")
        words.addWidget(self.lbl_name)
        self.lbl_facts = WrappedLabel()
        self.lbl_facts.setObjectName("Hint")
        words.addWidget(self.lbl_facts)
        words.addStretch(1)
        self.entry_head.addLayout(words, 1)
        column.addLayout(self.entry_head)
        self.lines = QTextBrowser()
        self.lines.setObjectName("Codex")
        self.lines.setOpenLinks(False)
        self.lines.setOpenExternalLinks(False)
        self.lines.anchorClicked.connect(self._followed)
        column.addWidget(self.lines, 1)

    # -- what is shown ----------------------------------------------------------------------------------------

    def title(self) -> str:
        """What the codex is called -- the word of the key on the set-up that opens it; empty where the model has none."""
        return str(self._codex.get("title", ""))

    def shown(self) -> dict | None:
        """The tab, the group and the entry shown, by their ids; None where the model has no tab with an entry."""
        if self._shown is None:
            return None
        return dict(zip(("tab", "group", "entry"), self._shown))

    def entry(self) -> dict | None:
        """The entry shown."""
        return self._find(self._shown) if self._shown is not None else None

    def reading(self) -> dict | None:
        """What the codex shows now, as its tests read it and compare it with what the web page reads (``readCodex`` of
        ``shark.js`` -- the same fields, by the same names; the web page's ``sprite`` is its own to add): the tabs, the
        groups and the entries on their keys, each with whether its key is on, and the entry with its facts and its lines."""
        if self._shown is None:
            return None
        tab, group, entry = self._find(self._shown, whole=True)
        groups = [item for item in tab["groups"] if item.get("entries")]
        return {
            "title": str(self._codex.get("title", "")), "back": str(self._codex.get("back", "")),
            "toList": str(self._codex.get("to_list", "")),
            "tab": tab["id"], "group": group["id"], "entry": entry["id"],
            "tabs": [[item["id"], item["name"], item["id"] == tab["id"]] for item in self._tabs],
            "groups": [[item["id"], item["name"], item["id"] == group["id"], item.get("note") or ""] for item in groups],
            "entries": [[item["id"], item["name"], item["id"] == entry["id"], item.get("colour") or ""] for item in group["entries"]],
            "oneGroup": len(groups) == 1, "note": group.get("note") or "",
            "name": entry["name"],
            "facts": [[fact.get("text", ""), fact.get("colour") or ""] for fact in entry.get("facts", ())],
            "head": "art" in entry and "hero" or "card" in entry and "card" or None,
            "art": entry.get("art"), "colour": entry.get("colour") or None, "card": entry.get("card"),
            "lines": [[line.get("name"), line.get("tag") or "", line.get("text") or "",
                       dict(line["to"]) if line.get("to") else None, bool(line.get("inline"))]
                      for line in entry.get("lines", ())],
        }

    def _find(self, shown: tuple[str, ...], whole: bool = False):
        """The tab, the group and the entry of ``shown``, by their ids."""
        tab = next(item for item in self._tabs if item["id"] == shown[0])
        group = next(item for item in tab["groups"] if item["id"] == shown[1])
        entry = next(item for item in group["entries"] if item["id"] == shown[2])
        return (tab, group, entry) if whole else entry

    def go_to(self, tab_id: str, group_id: str | None = None, entry_id: str | None = None) -> None:
        """Show the tab ``tab_id``, its group ``group_id`` and the entry ``entry_id`` of that group -- the first there is
        wherever one of them is not in the model."""
        if not self._tabs:
            return
        tab = next((item for item in self._tabs if item["id"] == tab_id), self._tabs[0])
        groups = [item for item in tab["groups"] if item.get("entries")]
        group = next((item for item in groups if item["id"] == group_id), groups[0])
        entry = next((item for item in group["entries"] if item["id"] == entry_id), group["entries"][0])
        self._shown = (tab["id"], group["id"], entry["id"])
        self._draw()

    def _draw(self) -> None:
        self._drawing = True
        try:
            self._put()
        finally:
            self._drawing = False

    def _put(self) -> None:
        tab, group, entry = self._find(self._shown, whole=True)
        # the key of the tab, without asking it again: its own change of state would go to the first group of the tab.  The
        # button's signals are not stopped for that -- a key still tells its group that it was toggled (Qt 5.15) --, the page
        # keeps out instead while it draws (``_drawing``)
        key = self._tab_keys.checkedButton()
        if key is None or key.property("id") != tab["id"]:
            for button in self._tab_keys.buttons():
                button.setChecked(button.property("id") == tab["id"])
        if self._drawn != (tab["id"], group["id"]):
            groups = [item for item in tab["groups"] if item.get("entries")]
            # the groups on their keys -- none where the tab has one group --, in the look of the set-up's keys of the packs
            clear(self.group_keys)
            for button in self._group_key_group.buttons():
                self._group_key_group.removeButton(button)
            for item in groups if len(groups) > 1 else ():
                button = QPushButton(item["name"])
                button.setObjectName("Pack")
                button.setCheckable(True)
                button.setProperty("id", item["id"])
                button.setToolTip(item.get("note") or "")
                self._group_key_group.addButton(button)
                self.group_keys.addWidget(button)
            # the entries of the group on their keys, the colour of a hero's kingdom along the left of each
            clear(self.chips)
            for button in self._chip_group.buttons():
                self._chip_group.removeButton(button)
            for item in group["entries"]:
                button = QPushButton(item["name"])
                button.setObjectName("CodexEntry")
                button.setCheckable(True)
                button.setProperty("id", item["id"])
                button.setToolTip(item["name"])
                if item.get("colour"):
                    button.setStyleSheet(RULE % QColor(item["colour"]).name())
                self._chip_group.addButton(button)
                self.chips.addWidget(button)
            self._drawn = (tab["id"], group["id"])
        self._check(self._group_key_group, group["id"])
        self._check(self._chip_group, entry["id"])
        self.lbl_note.setText(group.get("note") or "")
        self.portrait.set_entry(entry)
        self.portrait.setVisible("art" in entry)
        self.face.set_card(entry.get("card"))
        self.face.setVisible("card" in entry)
        self.lbl_name.setFont(art.font(art.of(self), self.font(), NAME, True))
        self.lbl_name.setText(entry["name"])
        self.lbl_facts.setText(facts_of(entry))
        self.lbl_facts.setVisible(bool(entry.get("facts")))
        # the key of the entry is kept in view: a group of many entries scrolls the column
        key = self._chip_group.checkedButton()
        if key is not None:
            self.scroll.ensureWidgetVisible(key)
        # another entry: its text starts at its head, not where the one before was scrolled to
        if self._entry_shown != entry["id"]:
            self.lines.verticalScrollBar().setValue(0)
        self._entry_shown = entry["id"]
        self.lines.setHtml(paragraphs(entry))

    @staticmethod
    def _check(group: QButtonGroup, wanted: str) -> None:
        """The key of ``wanted`` on in ``group`` and the others off, as the page sets them: a key set so is not clicked
        (``buttonClicked`` says a click alone)."""
        for button in group.buttons():
            on = button.property("id") == wanted
            if button.isChecked() != on:
                button.setChecked(on)

    # -- what the player clicks -------------------------------------------------------------------------------

    def _tab_toggled(self, button, on: bool) -> None:
        if on and not self._drawing:
            self.go_to(button.property("id"))

    def _group_clicked(self, button) -> None:
        self.go_to(self._shown[0], button.property("id"))

    def _entry_clicked(self, button) -> None:
        self.go_to(self._shown[0], self._shown[1], button.property("id"))

    def _followed(self, where: QUrl) -> None:
        """A name that is a way to another entry was pressed."""
        parts = where.toString().split("/")
        if len(parts) == 3:
            self.go_to(*parts)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.back_clicked.emit()
            return
        super().keyPressEvent(event)

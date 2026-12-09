"""Before a game: what is to be played -- the mode, the difficulty, the hero, the role -- and the start button.

The words of the modes, the difficulties, the heroes and the roles come from the model of the set-up form
(``presenter.setup_form``); the words of the page itself (the labels and the buttons) are written here.
"""

from __future__ import annotations

import hashlib

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIntValidator
from PyQt5.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                             QWidget)

from .label import WrappedLabel

DRAWN = "随机"
LEAVE = "返回大厅"


class SetupPanel(QFrame):
    """The set-up of a game.  ``start_clicked`` carries what was chosen: ``mode``, ``difficulty``, ``hero`` (empty:
    drawn), ``identity`` (empty: drawn) and ``seed`` (a number or None).  ``leave_clicked``: back to the lobby."""

    start_clicked = pyqtSignal(dict)
    leave_clicked = pyqtSignal()

    def __init__(self, form: dict, *, title: str, embedded: bool = False, chosen: dict | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("SetupPanel")
        self._form = form
        self._heroes = {hero["id"]: hero for hero in form["heroes"]}
        self._modes = {mode["id"]: mode for mode in form["modes"]}
        chosen = chosen or {}
        # A widget is shown only once it has its parent -- once its layout is in the page, not merely made: shown
        # without a parent, a widget is a window of its own for a moment, one that takes the focus from the window
        # the page is on (in the lobby, the row that is on then draws without its focus ring).
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setMaximumWidth(720)
        outer.addWidget(panel, 0, Qt.AlignHCenter)
        outer.addStretch(1)
        box = QVBoxLayout(panel)
        box.setContentsMargins(32, 26, 32, 26)
        box.setSpacing(12)
        name = QLabel("PokeShark")
        name.setObjectName("Title")
        box.addWidget(name)
        name.setVisible(not embedded)                  # on a page of the lobby the head of the page names it
        subtitle = QLabel(title)
        subtitle.setObjectName("Subtitle")
        box.addWidget(subtitle)

        self._mode_buttons = QButtonGroup(self)
        self._mode_buttons.setExclusive(True)
        mode_row = self._row(box, "模式")
        for mode in form["modes"]:
            button = QPushButton(mode["name"])
            button.setCheckable(True)
            button.setProperty("id", mode["id"])
            button.setMinimumHeight(34)
            self._mode_buttons.addButton(button, self._id(mode["id"]))
            mode_row.addWidget(button)
            button.toggled.connect(lambda _on=False: self._mode_changed())
        self.lbl_note = WrappedLabel()                 # the words wrap: the label says how tall they are
        self.lbl_note.setObjectName("Hint")
        box.addWidget(self.lbl_note)

        self._difficulty_buttons = QButtonGroup(self)
        self._difficulty_buttons.setExclusive(True)
        difficulty_row = self._row(box, "难度")
        for difficulty in form["difficulties"]:
            button = QPushButton(difficulty["name"])
            button.setCheckable(True)
            button.setProperty("id", difficulty["id"])
            button.setMinimumHeight(34)
            self._difficulty_buttons.addButton(button, self._id(difficulty["id"]))
            difficulty_row.addWidget(button)

        hero_row = self._row(box, "武将")
        self.heroes = QComboBox()
        self.heroes.addItem(f"{DRAWN}武将", "")
        for hero in form["heroes"]:
            self.heroes.addItem(f"{hero['kingdom_name']}\u3000{hero['name']}（{hero['hp']}）", hero["id"])
        self.heroes.setMinimumWidth(300)
        hero_row.addWidget(self.heroes, 1)
        self.lbl_hero = WrappedLabel(least=58)
        self.lbl_hero.setObjectName("Hint")
        box.addWidget(self.lbl_hero)

        role_row = self._row(box, "身份")
        self.roles = QComboBox()
        self.roles.addItem(f"{DRAWN}身份", "")
        for role in form["roles"]:
            self.roles.addItem(role["name"], role["id"])
        role_row.addWidget(self.roles, 1)
        seed_row = self._row(box, "种子")
        self.seed = QLineEdit()
        self.seed.setPlaceholderText("留空就每局不同")
        self.seed.setValidator(QIntValidator(0, 10 ** 9 - 1, self))   # a validator's range is a 32-bit number
        self.seed.setMaximumWidth(260)
        seed_row.addWidget(self.seed, 1)

        self.lbl_warn = WrappedLabel()
        self.lbl_warn.setObjectName("Note")
        self.lbl_warn.hide()
        box.addWidget(self.lbl_warn)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.btn_leave = QPushButton(LEAVE)
        buttons.addWidget(self.btn_leave)
        buttons.addStretch(1)
        self.btn_start = QPushButton("开始对局")
        self.btn_start.setObjectName("Primary")
        buttons.addWidget(self.btn_start)
        box.addLayout(buttons)
        self.btn_leave.setVisible(bool(embedded))
        self.lbl_stats = QLabel()
        self.lbl_stats.setObjectName("Hint")
        box.addWidget(self.lbl_stats)

        self.heroes.currentIndexChanged.connect(lambda _index: self._hero_changed())
        self.btn_start.clicked.connect(self._start)
        self.btn_leave.clicked.connect(self.leave_clicked)
        self.select(chosen)

    @staticmethod
    def _id(words: str) -> int:
        """A button group knows its buttons by a number: this is the number of an id (a digest cut short)."""
        return int(hashlib.sha256(words.encode("utf-8")).hexdigest()[:7], 16) or 1

    def _row(self, box: QVBoxLayout, words: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)      # a layout of its own on a holder would keep a style's margin round it
        row.setSpacing(8)
        label = QLabel(words)
        label.setFixedWidth(44)
        row.addWidget(label)
        holder = QWidget()
        holder.setLayout(row)
        box.addWidget(holder)
        return row

    # -- what is chosen ---------------------------------------------------------------------------------------

    def select(self, chosen: dict) -> None:
        """Show a choice already made (what was played last time); ids that are not there any more are ignored."""
        mode = self._mode_buttons.button(self._id(chosen.get("mode", "")))
        difficulty = self._difficulty_buttons.button(self._id(chosen.get("difficulty", "")))
        (mode or self._mode_buttons.buttons()[0]).setChecked(True)
        (difficulty or self._difficulty_buttons.buttons()[0]).setChecked(True)
        index = self.heroes.findData(chosen.get("hero", ""))
        self.heroes.setCurrentIndex(max(index, 0))
        index = self.roles.findData(chosen.get("identity", ""))
        self.roles.setCurrentIndex(max(index, 0))
        self.seed.setText("")
        self._mode_changed()
        self._hero_changed()

    def chosen(self) -> dict:
        return {"mode": self._chosen(self._mode_buttons), "difficulty": self._chosen(self._difficulty_buttons),
                "hero": self.heroes.currentData(), "identity": self.roles.currentData()}

    def _chosen(self, group: QButtonGroup) -> str:
        return group.checkedButton().property("id") if group.checkedButton() is not None else ""

    def setup(self) -> dict:
        """What was chosen, with the seed as a number or None (a seed that is not a number is left out)."""
        seed = self.seed.text().strip()
        return dict(self.chosen(), seed=int(seed) if seed.isdigit() else None)

    def _mode_changed(self) -> None:
        mode = self._modes[self._chosen(self._mode_buttons)]
        self.lbl_note.setText(mode["note"])
        self.roles.setEnabled(bool(mode["identities"]))
        if not mode["identities"]:
            self.roles.setCurrentIndex(0)

    def _hero_changed(self) -> None:
        hero = self._heroes.get(self.heroes.currentData())
        if hero is None:
            self.lbl_hero.setText(f"每局从 {len(self._heroes)} 个武将里抽一个。")
            return
        skills = "<br/>".join(
            f"<b>【{skill['name']}】</b>{'主公技，' if skill['lord'] else ''}{skill['text']}" for skill in hero["skills"])
        self.lbl_hero.setText(f"<div>{hero['kingdom_name']}\u3000{hero['name']}\u3000{hero['hp']} 点体力<br/>{skills}</div>")

    def _start(self) -> None:
        self.start_clicked.emit(self.setup())

    # -- what the page is told ---------------------------------------------------------------------------------

    def set_stats(self, stats: dict | None) -> None:
        """How many games were kept and how they came out; nothing when none were (or they could not be read)."""
        if not stats or not stats["games"]:
            self.lbl_stats.setText("")
            return
        self.lbl_stats.setText(f"已记录 {stats['games']} 局：胜 {stats['win']}\u3000负 {stats['loss']}\u3000"
                               f"平 {stats['draw']}\u3000未打完 {stats['unfinished']}")

    def warn(self, text: str) -> None:
        """Why a game could not be started from what was chosen."""
        self.lbl_warn.setText(text)
        self.lbl_warn.setVisible(bool(text))

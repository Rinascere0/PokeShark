"""Before a game: what is to be played -- the mode, the difficulty, the pool of heroes (and, for the heroes named after
Pokémon, the packs of the wild kingdom), the hero, the role -- and the start button.

The words of the modes, the difficulties, the heroes and the roles come from the model of the set-up form
(``presenter.setup_form``); the words of the page itself (the labels and the buttons) are written here.
"""

from __future__ import annotations

import hashlib

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIntValidator
from PyQt5.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                             QWidget)

from .. import presenter
from .label import WrappedLabel

DRAWN = "随机"
LEAVE = "返回大厅"
PACKS = "扩展包"
CODEX = "图鉴"
PICK = "选将"
"""The key that turns the pick of heroes on (2026-12-25, ``engine/draft.py``): the heroes are not drawn -- the game
asks its modes' candidates and the person (and, for the computer seats, the seed) chooses one each.  Off where
nothing was kept: a game that does not ask for the pick is laid out as it always was."""
MARKS = "标记"
"""The word before the keys of the marks of identity on the row of the role (2026-12-29, the user's word: 标记身份，可选自动 或
手动): a key for each way, named and explained by the form (``presenter.AUTO`` and ``MANUAL``).  Which is on is the page's to
keep (``SharkPage``), as the speed is -- it is not a part of the set-up a game is laid out from."""


class SetupPanel(QFrame):
    """The set-up of a game.  ``start_clicked`` carries what was chosen: ``mode``, ``difficulty``, ``pool`` (which
    heroes are drawn from: the first pool of the form where none is chosen -- for the wild kingdom written with the
    packs that are on, ``wild+B00+E01``), ``hero`` (empty: drawn), ``identity`` (empty: drawn) and ``seed`` (a number
    or None).  ``leave_clicked``: back to the lobby.  How the page marks the identities it cannot see (``marks``,
    ``set_marks``; ``marks_changed`` when a key is pressed) is kept apart from it: it is the page's, not the game's."""

    start_clicked = pyqtSignal(dict)
    leave_clicked = pyqtSignal()
    codex_clicked = pyqtSignal()
    """The key that opens the codex (图鉴, ``ui/codex.py``) was pressed; on the page only where the codex has a name
    (``set_codex``)."""
    marks_changed = pyqtSignal(str)
    """A key of the marks of identity (``mark_buttons``) was pressed: which way is on now (``presenter.AUTO`` or ``MANUAL``).
    The page keeps it for the games to come (``SharkPage._marks_chosen``)."""

    def __init__(self, form: dict, *, title: str, embedded: bool = False, chosen: dict | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("SetupPanel")
        self._form = form
        self._heroes = {hero["id"]: hero for hero in form["heroes"]}
        self._modes = {mode["id"]: mode for mode in form["modes"]}
        self._pools = {pool["id"]: pool for pool in form.get("pools", ())}
        """The pools of heroes the form names, in the form's order (2026-12-11: the heroes named after Pokémon, then those
        of the Three Kingdoms; the first is chosen where nothing is); none in a form that has no ``pools``: then every
        hero is offered and no pool is sent."""
        self._packs = tuple(form.get("packs", ()))
        """The packs the form names, in the form's order (2026-12-15): those of the wild kingdom's heroes, and a pack of
        cards (万象天境, 2026-12-23); none in a form that has no ``packs``: then the pool is every hero of the pool
        chosen, as before there were packs."""
        self._hero_packs = tuple(pack["id"] for pack in self._packs if pack["heroes"])
        """The packs of heroes: theirs is the wild kingdom's pool, one at least stays on, and the list of heroes is theirs."""
        self._card_packs = tuple(pack["id"] for pack in self._packs if not pack["heroes"])
        """The packs of cards: beside any pool of heroes, on or off as the player pleases, and no hero is drawn from them."""
        first = next((pack for pack in self._packs if pack["heroes"]), None)
        self._packs_pool = next((pool_id for pool_id, pool in self._pools.items()
                                 if first and first["heroes"][0] in pool["heroes"]), "")
        """The pool the packs belong to (the heroes named after Pokémon); empty where there are no packs."""
        self._packs_kept: list[str] = []
        """The packs that were on last while the pool they belong to was chosen: what is on again when the player comes
        back to that pool (the base pack where there were none)."""
        self._offered = len(self._heroes)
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
        # eight pixels between the rows, twelve until the line of the packs came (2026-12-15): with twelve the set-up
        # stood taller than the page's least size (900 x 560) wherever a hero was chosen (578, and 606 with the hero
        # of the longest text); with eight it is as tall as it was before the line (517 where nothing was chosen and
        # 566 with that hero; 520 and 569 before)
        box.setSpacing(8)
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

        # the packs of the wild kingdom (2026-12-15, the draft's section 6): a line of keys under the row of the heroes,
        # shown while the heroes named after Pokémon are drawn from -- a checkable key for each pack, on where the pack
        # is in the pool.  The base pack is on where nothing was chosen, and one pack at least stays on.  It is a line
        # of the row of the heroes, six pixels under it -- it says which heroes that row draws from --, and not a row
        # of its own (which would be two pixels taller still).
        self._packs_line = QWidget()
        packs_row = QHBoxLayout(self._packs_line)
        packs_row.setContentsMargins(0, 0, 0, 0)
        packs_row.setSpacing(8)
        packs_label = QLabel(PACKS)
        packs_label.setFixedWidth(44)
        packs_row.addWidget(packs_label)
        self._pack_buttons = QButtonGroup(self)
        self._pack_buttons.setExclusive(False)
        for pack in self._packs:
            button = QPushButton(pack["name"])
            button.setObjectName("Pack")
            button.setCheckable(True)
            button.setProperty("id", pack["id"])
            button.setToolTip(pack["note"])
            self._pack_buttons.addButton(button, self._id("pack:" + pack["id"]))
            packs_row.addWidget(button)
        self._packs_line.setVisible(False)
        hero_row = self._row(box, "角色", under=self._packs_line)
        self._pool_buttons = QButtonGroup(self)
        # which heroes are drawn from: a key for each pool the form names, before the list of heroes, for the list is
        # the pool's (2026-12-11, what the user asked for: 宝可梦 or 三国 -- until then three keys, 标准 / 野 / 全部,
        # stood on the row of the difficulties after the word 武将池, where they were not seen).  A form that names no
        # pool has no keys and offers every hero.
        for pool in self._pools.values():
            button = QPushButton(pool["name"])
            button.setCheckable(True)
            button.setProperty("id", pool["id"])
            button.setMinimumHeight(34)
            button.setToolTip(pool["note"])
            self._pool_buttons.addButton(button, self._id(pool["id"]))
            hero_row.addWidget(button)
        self.heroes = QComboBox()
        self.heroes.setMinimumWidth(300)
        hero_row.addWidget(self.heroes, 1)
        # the pick of heroes (选将, 2026-12-25): the list of heroes names the hero drawn for the person, and is
        # not asked of a game of the pick -- its screen (``ui/draft.py``) asks the candidates instead.  Off where
        # nothing was kept: a game that does not ask for the pick is laid out as it always was (the corpus, the
        # records); the key is kept once it is pressed.
        self.btn_pick = QPushButton(PICK)
        self.btn_pick.setCheckable(True)
        self.btn_pick.setChecked(False)
        self.btn_pick.setMinimumHeight(34)
        self.btn_pick.setToolTip("选将：开局先抽各模式的候选武将，你和电脑各选一名（不勾就按这个列表抽武将）")
        self.btn_pick.toggled.connect(lambda _on=False: self._pick_changed())
        hero_row.addWidget(self.btn_pick)
        self.lbl_hero = WrappedLabel(least=58)
        self.lbl_hero.setObjectName("Hint")
        box.addWidget(self.lbl_hero)

        role_row = self._row(box, "身份")
        self.roles = QComboBox()
        self.roles.addItem(f"{DRAWN}身份", "")
        for role in form["roles"]:
            self.roles.addItem(role["name"], role["id"])
        role_row.addWidget(self.roles, 1)
        # the marks of identity (2026-12-29, the user's word: 标记身份，可选自动 或 手动): two keys at the right of the list of
        # the roles -- 自动 (what is inferred of a hidden seat from what was done in public) and 手动 (the player's own marks) --,
        # as the key of the pick stands at the right of the heroes.  On the row of the role, so that the page grows no line: a game
        # of identities alone has hidden identities to mark, and off with the list where the mode has none
        self.lbl_marks = QLabel(MARKS)
        self.lbl_marks.setObjectName("MarksWord")
        role_row.addWidget(self.lbl_marks)
        self._mark_buttons = QButtonGroup(self)
        self._mark_buttons.setExclusive(True)
        for way in form.get("marks", ()):
            button = QPushButton(way["name"])
            button.setCheckable(True)
            button.setProperty("id", way["id"])
            button.setMinimumHeight(34)
            button.setToolTip(way.get("note", ""))
            self._mark_buttons.addButton(button, self._id("marks:" + way["id"]))
            role_row.addWidget(button)
            button.toggled.connect(lambda _on=False: self._marks_changed())
        self.set_marks(presenter.AUTO)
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
        self.btn_codex = QPushButton(CODEX)
        self.btn_codex.clicked.connect(self.codex_clicked)
        self.btn_codex.setVisible(False)         # on the page once the page said the codex's name (``set_codex``)
        buttons.addWidget(self.btn_codex)
        self.btn_start = QPushButton("开始对局")
        self.btn_start.setObjectName("Primary")
        buttons.addWidget(self.btn_start)
        box.addLayout(buttons)
        self.btn_leave.setVisible(bool(embedded))
        self.lbl_stats = QLabel()
        self.lbl_stats.setObjectName("Hint")
        box.addWidget(self.lbl_stats)

        self.heroes.currentIndexChanged.connect(lambda _index: self._hero_changed())
        if self._pools:
            self._pool_buttons.buttonToggled.connect(lambda _on=False: self._pool_changed())
        if self._packs:
            # the group's signal names the button that was toggled first (``buttonToggled(button, on)``)
            self._pack_buttons.buttonToggled.connect(lambda button, _on=False: self._packs_changed(button))
        self.btn_start.clicked.connect(self._start)
        self.btn_leave.clicked.connect(self.leave_clicked)
        self._fill_heroes("")
        self.select(chosen)

    @staticmethod
    def _id(words: str) -> int:
        """A button group knows its buttons by a number: this is the number of an id (a digest cut short)."""
        return int(hashlib.sha256(words.encode("utf-8")).hexdigest()[:7], 16) or 1

    def _row(self, box: QVBoxLayout, words: str, under: QWidget | None = None) -> QHBoxLayout:
        """A row of the panel: its word in a column forty-four wide, then what the row holds.  ``under`` is a line
        more under what the row holds, six pixels below it, laid out by the caller (shown and hidden by the caller too)."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)      # a layout of its own on a holder would keep a style's margin round it
        row.setSpacing(8)
        label = QLabel(words)
        label.setFixedWidth(44)
        row.addWidget(label)
        holder = QWidget()
        if under is None:
            holder.setLayout(row)
        else:
            column = QVBoxLayout()
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(6)
            column.addLayout(row)
            column.addWidget(under)
            holder.setLayout(column)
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
        # the pick of heroes: off where nothing was kept (the key is off as it is made)
        self.btn_pick.setChecked(bool(chosen.get("pick", False)))
        if self._pools:
            pool, packs = (presenter.pool_chosen(str(chosen.get("pool", ""))) if self._packs
                           else (str(chosen.get("pool", "")), ()))
            button = self._pool_buttons.button(self._id(pool))
            self._set_packs(packs)                   # before the pool's change refills the list of heroes
            (button or self._pool_buttons.buttons()[0]).setChecked(True)     # tells _pool_changed, unless it is checked already
            self._pool_changed(chosen.get("hero", ""))
        self._mode_changed()
        self._hero_changed()

    def chosen(self) -> dict:
        chosen = {"mode": self._chosen(self._mode_buttons), "difficulty": self._chosen(self._difficulty_buttons),
                  "hero": self.heroes.currentData(), "identity": self.roles.currentData(),
                  "pick": self.btn_pick.isChecked()}
        if self._pools:
            chosen["pool"] = self.pool_written()
        return chosen

    def _pick_changed(self) -> None:
        """The pick of heroes came on or went off: the list of heroes answers only a game of the drawn heroes,
        and the line under the row says what the game will ask instead."""
        self.heroes.setEnabled(not self.btn_pick.isChecked())
        self._hero_changed()

    def pool(self) -> str:
        """The pool of heroes chosen (the first where none is); empty where the form names none."""
        return (self._chosen(self._pool_buttons) or next(iter(self._pools))) if self._pools else ""

    def packs(self) -> tuple[str, ...]:
        """The packs of the wild kingdom that are on, in the form's order; none where the form names no pack."""
        return tuple(pack["id"] for pack in self._packs if self._pack_buttons.button(self._id("pack:" + pack["id"])).isChecked())

    def pool_written(self) -> str:
        """The pool as a set-up writes it: the pool chosen, with the packs that are on where it is the wild kingdom's
        (``wild+B00+E01``); empty where the form names no pool."""
        if not self._pools:
            return ""
        return presenter.pool_written(self.pool(), self.packs()) if self._packs else self.pool()

    def _offered_ids(self) -> tuple[str, ...]:
        """The heroes the list offers: those of the pool chosen, as the form lists them -- for the wild kingdom those
        of the packs that are on."""
        return presenter.heroes_offered(self._form, self.pool(), self.packs())

    def _set_packs(self, packs, *, only=None) -> None:
        """The packs that are on; nothing is asked of the list of heroes on the way (the caller refills it).
        ``only``: the ids of the packs whose keys are set (the heroes' alone, where a pack of cards keeps its own)."""
        if packs:
            self._packs_kept = [pack_id for pack_id in packs if pack_id in self._hero_packs]
        for pack in self._packs:
            if only is not None and pack["id"] not in only:
                continue
            button = self._pack_buttons.button(self._id("pack:" + pack["id"]))
            button.blockSignals(True)
            button.setChecked(pack["id"] in set(packs))
            button.blockSignals(False)

    def _pool_changed(self, keep: str | None = None) -> None:
        """Another pool of heroes is chosen: the line of the packs is shown while it is the one they belong to, the
        list of heroes is the pool's, and the hero chosen stays chosen where it is in this pool (else one is drawn
        again)."""
        if self._hero_packs and self.pool() == self._packs_pool:
            # coming to the pool of the packs with none of the heroes on: those that were on last, else the base pack
            # (the draft has the base pack on by default); a pool has heroes
            on = [pack_id for pack_id in self.packs() if pack_id in self._hero_packs]
            self._set_packs(on or self._packs_kept or [next(pack["id"] for pack in self._packs if pack["base"])],
                            only=self._hero_packs)
        self._show_packs()
        was = self.heroes.currentData() if keep is None else keep
        self._fill_heroes(was if was in self._offered_ids() else "")
        self._hero_changed()                     # the list is blocked while it is filled: the line under it is written here

    def _show_packs(self) -> None:
        """Which keys of the packs are on the page: those of the cards always, those of the heroes while it is their pool
        that is drawn from (a pack of cards stands beside any pool)."""
        theirs = bool(self._packs_pool) and self.pool() == self._packs_pool
        for pack in self._packs:
            self._pack_buttons.button(self._id("pack:" + pack["id"])).setVisible(pack["id"] in self._card_packs or theirs)
        self._packs_line.setVisible(bool(self._packs) and (theirs or bool(self._card_packs)))

    def _packs_changed(self, button) -> None:
        """A pack is switched on or off: the list of heroes is that of the packs that are on, and the hero chosen stays
        chosen where it is among them (else one is drawn again).  The last pack of heroes on stays on: a pool has heroes;
        a pack of cards may be off."""
        pack_id = button.property("id")
        if pack_id not in self._hero_packs:
            self._pool_changed()               # the row is shown as the pool has it; no hero is drawn from the pack
            return
        if not any(other.isChecked() for other in self._pack_buttons.buttons()
                   if other.property("id") in self._hero_packs):
            button.blockSignals(True)
            button.setChecked(True)
            button.blockSignals(False)
            return
        self._packs_kept = [pack_id_ for pack_id_ in self.packs() if pack_id_ in self._hero_packs]
        self._pool_changed()

    def _fill_heroes(self, hero_id: str) -> None:
        """The list of heroes offers those of the pool chosen, a drawn one first; ``hero_id`` is chosen where it is
        among them."""
        heroes = self._heroes
        if self._pools:
            offered = set(self._offered_ids())
            heroes = {hero_id_: hero for hero_id_, hero in heroes.items() if hero_id_ in offered}
        self.heroes.blockSignals(True)
        self.heroes.clear()
        self.heroes.addItem(f"{DRAWN}武将", "")
        for hero in heroes.values():
            self.heroes.addItem(f"{hero['kingdom_name']}\u3000{hero['name']}（{hero['hp']}{'+' if hero['half_heart'] else ''}{'½' if hero['half_heart'] else ''}）", hero["id"])
        index = self.heroes.findData(hero_id or "")
        self.heroes.setCurrentIndex(max(index, 0))
        self.heroes.blockSignals(False)
        self._offered = len(heroes)

    def _chosen(self, group: QButtonGroup) -> str:
        return group.checkedButton().property("id") if group.checkedButton() is not None else ""

    def setup(self) -> dict:
        """What was chosen, with the seed as a number or None (a seed that is not a number is left out)."""
        seed = self.seed.text().strip()
        return dict(self.chosen(), seed=int(seed) if seed.isdigit() else None)

    def _mode_changed(self) -> None:
        mode = self._modes[self._chosen(self._mode_buttons)]
        self.lbl_note.setText(mode["note"])
        identities = bool(mode["identities"])
        self.roles.setEnabled(identities)
        if not identities:
            self.roles.setCurrentIndex(0)
        # the keys of the marks of identity belong to the row: a mode without hidden identities has nothing to mark
        for button in self._mark_buttons.buttons():
            button.setEnabled(identities)

    # -- the marks of identity -------------------------------------------------------------------------------

    def marks(self) -> str:
        """How the page will mark the identities it cannot see: the way whose key is on (``presenter.AUTO`` where none is,
        in a form that names no way)."""
        return self._chosen(self._mark_buttons) or presenter.AUTO

    def set_marks(self, way: str) -> None:
        """Show the way ``way`` as the one chosen (what was kept from the game before)."""
        button = self._mark_buttons.button(self._id("marks:" + way))
        if button is not None:
            button.setChecked(True)

    def mark_buttons(self) -> list[QPushButton]:
        """The keys of the two ways, in the form's order."""
        return list(self._mark_buttons.buttons())

    def _marks_changed(self) -> None:
        self.marks_changed.emit(self.marks())

    def _hero_changed(self) -> None:
        hero = self._heroes.get(self.heroes.currentData())
        if self.btn_pick.isChecked():
            self.lbl_hero.setText("选将开启：开局按模式抽候选武将——斗将和地主5选1、农民3选1；欢乐成双你和队友共用10个；"
                                  "身份局先抽身份再5选1，主公额外抽3个传说宝可梦、先选。")
            return
        if hero is None:
            self.lbl_hero.setText(f"每局从 {self._offered} 个武将里抽一个。")
            return
        skills = "<br/>".join(
            f"<b>【{skill['name']}】</b>{'主公技，' if skill['lord'] else ''}{skill['text']}" for skill in hero["skills"])
        heart = "+ ½" if hero["half_heart"] else ""
        region = f"\u3000{hero['region']}" if hero["region"] else ""
        said = f"{hero['kingdom_name']}{region}\u3000{hero['name']}\u3000{hero['hp']} 点体力{heart}"
        if hero["half_heart"]:
            said += "<br/>半心：开局选择一项——获得1点护甲，或增加1点体力上限；选择后半心消失。"
        self.lbl_hero.setText(f"<div>{said}<br/>{skills}</div>")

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

    def set_codex(self, word: str) -> None:
        """The key that opens the codex says ``word`` (the codex's own name, from the model); where there is none -- a theme
        without a codex -- the key is not on the page."""
        self.btn_codex.setText(word)
        self.btn_codex.setVisible(bool(word))

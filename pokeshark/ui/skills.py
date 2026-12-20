"""The region of my skills: the skills of my hero as they stand now, beside my plate.

A skill the player never chooses is a tag: one that is always in effect (a locked skill), or a lord skill while I am
not the lord.  Any other is a button: it can be clicked when it can be used now, and stands pressed down while it is
being used -- chosen in the play phase, or waited with, when its own prompt is the one on the table.  What the mouse
resting on it says is the skill's own text, and then what there is left to click.  ``presenter.plan`` says which is
which (``skills``); ``show_skills`` shows it and keeps no state of its own.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from .seat import STANDARD, size_of

WIDTH = 104
CARD_HEIGHT = size_of(STANDARD).height()
"""The region is as tall as the card of my seat beside it (``ui/seat.py``)."""
ENTRY = 28            # of one skill; four fit under each other, with ``GAP`` between them
GAP = 4
LEAST_ENTRY = 18      # a skill's least height: more than six skills (gained from other heroes) do not all fit, then


class SkillsPanel(QWidget):
    """The region of my skills.  ``skill_clicked`` carries the id of a skill whose button was clicked."""

    skill_clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Skills")
        self._shown: list[tuple[QWidget, str, str, str]] = []       # widget, id, kind, tag
        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(GAP)
        self._box.setAlignment(Qt.AlignTop)
        self.setFixedSize(WIDTH, CARD_HEIGHT)

    def entries(self) -> list[tuple[str, str, bool, bool]]:
        """(id, kind, on, active) of each skill the region shows, from top to bottom, as its widgets have it."""
        found = []
        for shown in self._shown:
            widget, skill_id, kind = shown[0], shown[1], shown[2]
            button = widget if isinstance(widget, QPushButton) else None
            found.append((skill_id, kind, button is not None and button.isEnabled(),
                          button is not None and button.isChecked()))
        return found

    def button(self, skill_id: str) -> QPushButton | None:
        """The button of the skill ``skill_id``; None when it is a tag or is not shown."""
        for shown in self._shown:
            if shown[1] == skill_id and shown[2] == "button":
                return shown[0]
        return None

    def show_skills(self, skills: list[dict]) -> None:
        """Show ``plan["skills"]``."""
        if ([(entry["id"], entry["kind"], entry.get("tag", "")) for entry in skills]
                != [(shown[1], shown[2], shown[3]) for shown in self._shown]):
            self._clear()
            # a skill has its height by how many there are: four have ``ENTRY`` each, more share the region (down to
            # ``LEAST_ENTRY``), a hero having gained the skills of others
            height = max(LEAST_ENTRY, (self.height() - GAP * (len(skills) - 1)) // len(skills)) if len(skills) > 4 else ENTRY
            for entry in skills:
                self._add(entry, height)
        for shown in self._shown:
            entry = next(item for item in skills if item["id"] == shown[1])
            if isinstance(shown[0], QPushButton):
                shown[0].setEnabled(entry["on"])
                shown[0].setChecked(entry["active"])
            shown[0].setToolTip(entry["tip"])

    @staticmethod
    def words(entry: dict) -> str:
        """What a skill says on the region: its name, and after it the word that says what it is (锁定技, 已用,
        限定技, 觉醒技, 获得; ``tag`` of the entry) where there is one."""
        return entry["name"] + (f" {entry['tag']}" if entry.get("tag") else "")

    def _add(self, entry: dict, height: int = ENTRY) -> None:
        """One skill: a tag, or a button that is pressed down while the skill is being used."""
        if entry["kind"] == "tag":
            widget = QLabel(self.words(entry), self)
            widget.setObjectName("SkillTag")
            widget.setAlignment(Qt.AlignCenter)
        else:
            widget = QPushButton(self.words(entry), self)
            widget.setObjectName("Skill")
            widget.setCheckable(True)
            widget.setAttribute(Qt.WA_AlwaysShowToolTips)   # what a skill does is read while it cannot be used too
            widget.clicked.connect(lambda _checked=False, skill_id=entry["id"]: self.skill_clicked.emit(skill_id))
        widget.setFixedHeight(height)
        self._box.addWidget(widget)
        self._shown.append((widget, entry["id"], entry["kind"], entry.get("tag", ""), entry))

    def _clear(self) -> None:
        """Take the skills off the region now: a deferred delete alone would leave them drawn until the event loop
        got to them, under the ones that come after them."""
        while self._box.count():
            widget = self._box.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._shown = []

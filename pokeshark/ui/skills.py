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

from .seat import HEIGHT

WIDTH = 104
ENTRY = 28            # of one skill; four fit under each other, with ``GAP`` between them
GAP = 4


class SkillsPanel(QWidget):
    """The region of my skills.  ``skill_clicked`` carries the id of a skill whose button was clicked."""

    skill_clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Skills")
        self._shown: list[tuple[QWidget, str, str]] = []
        self._box = QVBoxLayout(self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(GAP)
        self._box.setAlignment(Qt.AlignTop)
        self.setFixedSize(WIDTH, HEIGHT)

    def entries(self) -> list[tuple[str, str, bool, bool]]:
        """(id, kind, on, active) of each skill the region shows, from top to bottom, as its widgets have it."""
        found = []
        for widget, skill_id, kind in self._shown:
            button = widget if isinstance(widget, QPushButton) else None
            found.append((skill_id, kind, button is not None and button.isEnabled(),
                          button is not None and button.isChecked()))
        return found

    def button(self, skill_id: str) -> QPushButton | None:
        """The button of the skill ``skill_id``; None when it is a tag or is not shown."""
        for widget, shown, kind in self._shown:
            if shown == skill_id and kind == "button":
                return widget
        return None

    def show_skills(self, skills: list[dict]) -> None:
        """Show ``plan["skills"]``."""
        if [(entry["id"], entry["kind"]) for entry in skills] != [(shown, kind) for _, shown, kind in self._shown]:
            self._clear()
            for entry in skills:
                self._add(entry)
        for widget, skill_id, _ in self._shown:
            entry = next(item for item in skills if item["id"] == skill_id)
            if isinstance(widget, QPushButton):
                widget.setEnabled(entry["on"])
                widget.setChecked(entry["active"])
            widget.setToolTip(entry["tip"])

    def _add(self, entry: dict) -> None:
        """One skill: a tag, or a button that is pressed down while the skill is being used."""
        if entry["kind"] == "tag":
            widget = QLabel(entry["name"], self)
            widget.setObjectName("SkillTag")
            widget.setAlignment(Qt.AlignCenter)
        else:
            widget = QPushButton(entry["name"], self)
            widget.setObjectName("Skill")
            widget.setCheckable(True)
            widget.setAttribute(Qt.WA_AlwaysShowToolTips)   # what a skill does is read while it cannot be used too
            widget.clicked.connect(lambda _checked=False, skill_id=entry["id"]: self.skill_clicked.emit(skill_id))
        widget.setFixedHeight(ENTRY)
        self._box.addWidget(widget)
        self._shown.append((widget, entry["id"], entry["kind"]))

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

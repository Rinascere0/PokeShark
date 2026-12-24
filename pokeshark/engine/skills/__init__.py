"""The skills: what one is (``base``), what the engine keeps, asks and does for them (``rules``, with the words of
their language in ``kit``), and the skills of the fifty heroes of the wild kingdom (``heroes/``).  ``docs/SKILLS.md``
says how a skill is written.

The twenty-five standard heroes' skills are written in the turn engine itself, as they were taken over; they are
not here, and a game with none but them never reaches this package's code paths (nothing is asked of a skill where
no skill on the table acts there)."""

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills.base import QUERIES, SKILLS, TIMINGS, AnyGenerator, Event, Skill, active, handlers_of, register
from pokeshark.engine.skills.rules import (
    CARD_OF_DAMAGE, DAMAGE_CARDS, NATURES, RESPONSES, SkillRules, is_damage_card, run_skill_method,
)

__all__ = ["AnyGenerator", "CARD_OF_DAMAGE", "DAMAGE_CARDS", "Declined", "NATURES", "QUERIES", "RESPONSES", "SKILLS",
           "TIMINGS", "Event", "Skill", "SkillRules", "Slot", "active", "handlers_of", "is_damage_card", "register",
           "run_skill_method"]

# Last: a hero's module takes its words from this package, which has to know them by then.
from pokeshark.engine.skills import heroes  # noqa: E402, F401 - imported for what it registers

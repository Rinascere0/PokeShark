"""What a skill is, as far as the rules are concerned: a name, what sort of skill it is, and the moments it acts at.

A skill of the wild kingdom (``heroes/``) is an object of a class derived from ``Skill``.  It says nothing about
where in the turn engine it is to be called: it names the moments it acts at, and the engine calls every skill
that names the moment it has come to.

- A **trigger** is a method ``on_<timing>``: a generator, called when the timing comes (``TIMINGS``).  What happened
  is in the ``Event`` it is given.
- A **query** is a method ``mod_<query>`` (it is given a value and returns the value as that skill would have it) or
  ``is_<query>`` (it says whether something is so).  Nothing is asked of anyone in a query: the answer is a fact
  (``QUERIES``).
- An **active skill** is one with a ``use``: what it does when its button is pressed in the play phase.  It asks
  for whatever it needs by prompts (cards, seats, a choice), so that a page answers it in its tray, on the plates
  or on the line under the hand, never by a rule of its own.
- A **response** is a card a skill lets its owner play for another (``as_response`` / ``respond``): 杂耍 plays any
  card of its areas for a 杀 or a 闪.

A skill keeps no state of its own: all of it is in the game (``rules.SkillRules``: what a hero has used, the
piles over its card, whether it is turned over), so a skill is one object for every game and every hero that has it.

The names of timings and queries are the vocabulary the skills and the engine share: a method whose name is not
one of them is a mistake, and ``tests/test_skills_registry.py`` says so.
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

AnyGenerator = Generator[Any, Any, Any]
"""What every rule of the engine is: a generator that stops wherever a person is needed."""

TIMINGS = (
    # the game (called once the engine is made; nothing is asked of anyone there: what acts at it is a plain function)
    "game_started",
    # the turn and the round
    "turn_started", "preparation", "draw_phase", "play_started", "play_ended", "discard_phase", "turn_ended",
    "round_started",
    # cards
    "card_committed", "card_targeted", "kill_aimed", "card_dodged", "card_hit", "card_resolved", "cards_obtained",
    "card_left", "before_discard", "equipped",
    # harm
    "before_damage", "damaged", "dealt_damage", "dying", "recovered",
    # the four the pack L00's legendaries read (2026-12-23): the armour a damage took off a seat, the damage a
    # seat of the table took, another seat's dying, and the hand a seat threw away in its discard phase -- fired
    # to the whole table (no only=), for the per-seat `damaged` and `dying` carry their seat alone
    "armour_lost", "regional_damage", "any_dying", "hand_lost",
    # judgement
    "before_judgement", "judgement_shown",
)
"""The moments the engine stops at to call the skills that act there (``fire``); what each carries is in
``docs/SKILLS.md``."""

QUERIES = (
    "distance", "kill_ignores_distance", "kill_limit", "hand_limit", "untargetable", "unavoidable",
    "damage_amount", "damage_fixed", "damage_floor", "damage_prevented", "damage_nature", "skip_draw",
    "response_count", "extra_discard", "kill_reach", "can_use_card", "kill_unanswerable", "card_is",
    "card_unanswerable", "heal_amount",
)
"""The facts the engine asks the skills about as it goes (``modify`` and ``so_is``)."""


class Event:
    """What happened when a timing comes.  ``who`` is the hero whose skill is being asked and ``skill`` that skill;
    the rest is what the timing carries.  In a query ``value`` is what is being asked about: a ``mod_`` method
    returns it as its skill would have it."""

    KEPT = {"void": False, "taken": None, "by": None, "card": None, "cards": (), "kind": None, "source": None,
            "target": None, "nature": "normal", "amount": 0}
    """What an event says where no timing or query carries it: ``void`` and ``taken`` are what a skill may change
    for the engine to read back (the card made void as it was used, 分析; who took a card before it was thrown
    away, 拾荒); the rest is what a skill may read of any event (``by``: the skill a card or a damage came by)."""

    def __init__(self, **fields: Any) -> None:
        self.__dict__.update(fields)
        for name, default in self.KEPT.items():
            self.__dict__.setdefault(name, default)

    def __repr__(self) -> str:
        inner = ", ".join(f"{key}={value!r}" for key, value in self.__dict__.items() if key not in ("skill",))
        return f"Event({inner})"


class Skill:
    """A skill.  ``id`` is the name the rules know it by (the short name of the data), ``kind`` what the data says it
    is (common, locked, limited or awaken), ``limit`` in what scope a use of an active skill counts (``phase``,
    ``stage``, ``turn``, ``round``: nothing for as often as its owner likes; a limited skill once in a game) and
    ``limit_times`` how often there.  The name and the text are the data's and are filled in when the skill is
    registered."""

    id: str = ""
    kind: str = "common"
    limit: str = ""
    """What scope a use of the skill counts in (``play`` -- one play phase, the draft's 出牌阶段限一次 --,
    ``phase``/``stage``, ``turn``, ``round``: nothing for as often as its owner likes; a limited skill once in a game).
    Declared, the engine counts the use in ``run_skill`` and keeps the button off in ``may_use``: ``ready`` is not
    where it is asked (``docs/SKILLS.md`` section 9 keeps the text's words against this)."""
    limit_times: int = 1
    """How often the skill may be used in its scope (the draft's 每轮限两次 is ``limit="round"``,
    ``limit_times=2``)."""
    label: str = ""
    """What the button of an active skill says in the play phase; the skill's name when nothing is said."""
    ai_value: int = 0
    """What the computer thinks starting this skill is worth in the play phase (as a 杀 is 80 and a 桃 110); 0: it
    never starts it on its own."""
    unanswerable = False
    """Whether a card the skill uses cannot be answered: neither by 闪 nor by 无懈可击 (技师)."""
    offensive = False
    """Whether the skill harms: what a player did with one is evidence of whose side it is on."""
    ai_feature: str = ""
    """How the computer weighs the skill among the actions of its play phase: what card it is like (``kill``,
    ``duel``, ``peach``, ``draw``, ...); empty: nothing in particular."""
    order: int = 0
    """Where the skill comes among its hero's skills where both act at the same moment of the turn: the lower first
    (the default keeps the order of the hero's skills)."""
    opens = False
    """The skill's button only opens it for the person: its first 段 asks for what it takes -- the card and the seats
    alike, in the order the text puts them (``g.ask_segment``; ``engine/segments.py``) --, and no seat is named
    with the button.  Where it is False (the default) a skill that names a seat when it is started keeps that
    seat on its button for everybody: the person names it in the play phase, then 确定.  A skill that says so
    asks a 段 first of all (``tests/test_segments.py`` keeps the two together)."""

    name: str = ""
    text: str = ""

    # -- the play phase ------------------------------------------------------------------------------------------

    def ready(self, g, player_id: str) -> bool:
        """Whether the skill may be started now, by what is on the table (a card to pay, a target to choose).  How
        often it was used is not asked here: the engine knows."""
        return True

    def uses_as(self, g, player_id: str, card_id: str) -> tuple[str, ...]:
        """The other kinds of card the player may use ``card_id`` as in its play phase, where the skill lets it
        (技师: a 杀 as a 决斗).  Each is offered as the card itself is, under that name; a card used so is the
        skill's doing (``by``)."""
        return ()

    """A skill whose cards cannot be answered writes ``is_card_unanswerable = Skill.is_card_unanswerable``; one
    that says so case by case overrides the method."""

    def is_card_unanswerable(self, g, ev) -> bool:
        """Whether the card used by the skill cannot be answered: not by 闪, not by 杀, not by 无懈可击."""
        return self.unanswerable and ev.by == self.id

    def targets(self, g, player_id: str) -> tuple[str, ...] | None:
        """The seats the skill names when it is started, where it names one then (a 杀 of 杂耍 at a player, 英勇):
        one action is offered for each, so that a page names the seat on its plates and the computer weighs whom.
        None where the skill names no seat when it is started (it asks for what it needs itself)."""
        return None

    def most_targets(self, g, player_id: str) -> int:
        """How many seats a use of this skill names in all, the action's own included (1: the skill names one and
        asks for none more).  Where a skill asks for seats more after the first (升拳: 至多再指定几名), the page
        names them all from the first click (2026-12-17, the user's word); the skill reads them in ``use_seats``."""
        return 1

    def use_seats(self, g, player_id: str, target_ids: tuple[str, ...]) -> AnyGenerator:
        """What the skill does where the answer named the seats: by default the first, through ``use`` -- a skill
        that would have asked for seats more overrides this and takes the whole tuple."""
        first = target_ids[0] if target_ids else None
        return self.use(g, player_id, first)

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """What the skill does when its button is pressed (``target_id``: the seat the action named).  Only a skill
        that overrides this is a button."""
        return None
        yield  # noqa: RUF029 - a generator so that a skill's may say ``yield from``

    def ai_want(self, view) -> bool:
        """Whether the computer starts the skill now, by what it can see; ``ai_value`` says what it is worth then."""
        return True

    # -- responses -----------------------------------------------------------------------------------------------

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        """The cards of the hero's areas (with what the option that plays one says) the skill lets it play for a
        card of the kind ``kind`` when it has to answer with one: ``shan``, ``sha``, ``negate``, ``tao``."""
        return ()

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        """What the skill does before ``card_id`` is played for a ``kind`` as ``as_response`` offered it.  The engine
        pays the card (it goes where a card played goes, and the skills hear that it left) and says whose skill it
        was: nothing of that is done here.  A card played by a skill is the answer, as a real one would be.
        ``card_id`` is the skill's own id where ``as_response`` offered no card of its own (猛攻): what the skill
        then returns is the card that stands for the answer -- None where there is none, and nothing was played."""
        return card_id
        yield  # noqa: RUF029

    # -- rescues -------------------------------------------------------------------------------------------------

    def rescue_option(self, g, dying_id: str, player_id: str) -> tuple[str, str] | None:
        """What the skill offers its holder ``player_id`` where ``dying_id`` is dying and the holder is asked for a
        rescue (治愈): the option's id and what it says, or None where it offers nothing this time."""
        return None

    def rescue_apply(self, g, dying_id: str, player_id: str) -> AnyGenerator:
        """What the skill does where its ``rescue_option`` was taken: it brings the dying player back, as a 桃
        would.  The engine asks it on the rescuer ``player_id``'s own answer."""
        return
        yield  # noqa: RUF029

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        for name in dir(cls):
            if name.startswith(("on_", "mod_", "is_")):
                what = name.partition("_")[2]
                if what not in TIMINGS and what not in QUERIES:
                    raise TypeError(f"{cls.__name__}.{name}: {what!r} is neither a timing nor a query")


def handlers_of(skill: Skill) -> tuple[tuple[str, str], ...]:
    """What a skill does, as ``(how, name)``: ``on`` a timing, ``mod`` a query's value, or say whether ``is`` a
    query is so -- only what the skill's class says, in the order the names sort."""
    found = set()
    for cls in type(skill).__mro__:
        if cls in (object, Skill):
            continue            # what every skill has is not what this one says
        for name, value in vars(cls).items():
            if not name.startswith(("on_", "mod_", "is_")) or not callable(value):
                continue
            how, _, what = name.partition("_")
            if what:
                found.add((how, what))
    return tuple(sorted(found))


SKILLS: dict[str, Skill] = {}
"""Every skill the rules know, by the name the rules know it by."""


def register(skill: type[Skill] | Skill) -> Skill:
    """Make the skill the one the rules ask for by its id; its name and text are taken from the data.  It is written
    above a class (``@register``): the one object of that class is made here."""
    from pokeshark.data.heroes import SKILL_BY_NAME

    if isinstance(skill, type):
        skill = skill()
    if not skill.id:
        raise ValueError(f"{type(skill).__name__}: a skill has to say its id")
    if skill.id in SKILLS:
        raise ValueError(f"two skills named {skill.id}: {type(SKILLS[skill.id]).__name__} and {type(skill).__name__}")
    definition = SKILL_BY_NAME.get(skill.id)
    if definition is None:
        raise ValueError(f"{type(skill).__name__}: the data has no skill named {skill.id}")
    skill.name, skill.text = definition.name, definition.description
    if definition.kind != skill.kind:
        raise TypeError(f"{skill.id}: the rules say it is {skill.kind} and the data {definition.kind}")
    if definition.kind == "limited" and skill.limit not in ("", "game"):
        raise TypeError(f"{skill.id}: a limited skill is once in a game, not {skill.limit!r}")
    if definition.kind in ("locked", "awaken", "mission") and type(skill).use is not Skill.use:
        raise TypeError(f"{skill.id}: a {definition.kind} skill has no button")
    if type(skill).use is not Skill.use and not skill.label:
        skill.label = definition.name
    SKILLS[skill.id] = skill
    return skill


def active(skill: Skill) -> bool:
    """Whether the skill is a button in the play phase."""
    return type(skill).use is not Skill.use and skill.kind in ("common", "limited")

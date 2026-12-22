"""A 段: what a person chooses between two effects, asked in one question.

The user's rule of 2026-12-21 (the 分水岭): a skill is a chain of choosing and doing -- 选 → 做 → 选 → 做 -- and
everything that is chosen between two effects is one 段.  In a 段 the choices come in the order the skill's text
says (a card first where it says 弃一张牌，然后对一名角色…), nothing is done until ONE 确定, and 取消 is the
whole 段 not used.  Until that day a skill asked each choice as a question of its own, with a 确定 after each.

A skill writes a 段 as places (``Slot``): ``g.ask_segment(self, player, Slot.cards(...), Slot.seats(...))``.  A
place is cards (``Slot.cards``), seats (``Slot.seats``) or one of several things (``Slot.one``).  What
is done with them is in ``rules.ask_segment``:

- for the person's seat the engine asks the whole 段 as ONE question, whose context (``segment``) tells the page
  its places in order and, for each, what may be chosen in it after each way the places before it were chosen
  (``after``).  The page lights one place at a time, and the key that confirms is on when the last is satisfied.
- for a computer seat -- and wherever the seat named its seats with the button, as a computer does -- the places
  are asked one after the other, each exactly as the skill asked it before that day: the same questions, in the
  same order, so no recorded game and no test of a hero changes.

Nothing here reads a word of a language.  The page's copy of how a 段 is read is in ``presenter.py`` and
``shark.js``; ``tests/test_shark_client_js.py`` holds them together.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import Any

from pokeshark.engine.actions import ChoiceOption, DecisionRequest

BRANCH_MOST = 512
"""How many ways the places before one may be filled at the most for its candidates to be told apart one by one
(20 cards are 20; a place that takes several of them is the sum of its ways).  A 段 with more is a mistake of
its skill: the place is then to offer the same whatever was chosen before."""

PASS = ChoiceOption("pass", "取消", "pass")
"""The way out of a 段: it stands for 取消, which a page has as a key and never draws as an option."""

CARDS, SEATS, ONE = "cards", "seats", "one"
"""The sorts of place: cards chosen in the hand (and what stands in its row on loan), seats chosen on their
plates, and one of several things chosen on its buttons (``ask_one``'s choices)."""


class Declined(Exception):
    """取消 was taken in a 段, or at the first question of a skill its button opened: the skill is not used.  It
    ends the skill's method where it stands (``run_skill`` takes it): nothing was done and nothing is counted."""


class NotAnAnswer(ValueError):
    """What was chosen is not an answer of a 段.  ``reason`` is what the table says of a refused answer
    (``not_offered``, ``bad_count``)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class Question:
    """One question as the rules ask it: what ``rules.ask`` takes, and what comes back for its answer.  ``options``
    carry the card or the seat each stands for (``ChoiceOption.value``)."""

    kind: str
    title: str
    message: str
    options: tuple[ChoiceOption, ...]
    least: int = 1
    most: int = 1
    context: dict[str, Any] | None = None
    ai: dict[str, Any] | None = None

    def request(self, player_id: str) -> DecisionRequest:
        """The question as it is put to a seat (what ``GameEngine._ask`` makes of the same words)."""
        return DecisionRequest(self.kind, player_id, self.title, self.message, self.options, min_choices=self.least,
                               max_choices=self.most, context=tuple((self.context or {}).items()))

    def answered(self, answer: str | tuple[str, ...]) -> tuple[Any, ...]:
        """What the skill gets back for the answer: what the options it names stand for that are not the way out,
        in the order they were offered; none where it names none.  An option that carries nothing stands for its
        own id -- the id is what a place of one-of-several (``Slot.one``) gives back, as ``ask_one`` returned it."""
        said = (answer,) if isinstance(answer, str) else tuple(answer or ())
        return tuple(self.standing(option) for option in self.options
                     if option.category != "pass" and option.choice_id in said)

    @staticmethod
    def standing(option: ChoiceOption) -> Any:
        """What an option stands for: what it carries, or its own id where it carries nothing."""
        return option.value if option.value is not None else option.choice_id

    def stands_for(self, option_id: str) -> Any:
        return next(self.standing(option) for option in self.options if option.choice_id == option_id)


@dataclass(frozen=True)
class Slot:
    """One place of a 段: the cards or the seats chosen there.

    ``items`` are the cards or the seats offered, or a function of ``(before, seats)`` that gives them -- ``before``
    is what was chosen in the places before (each what its question gives back), ``seats`` the seats the button of
    the skill named where it named any (a computer's way; none for the person) --, or None where the place is not on
    that way of the 段 (a 锦囊 that names nobody).  ``message`` may be such a function too.  ``kind`` is the rules'
    name of the question (``英勇:card``), ``least`` to ``most`` how many are chosen there (``most`` not said: as
    many as ``least`` for cards, one for seats).

    ``holds``: the place the seats named with the button stand for.  ``more``: ``(kind, message, optional)``, how
    what is left of the place is asked where the button named its first seat and more may be named -- the question
    the skill asked before there were 段 (升拳's 至多再指定几名).  The person is not asked it: the place is theirs
    whole, after the places the skill's text puts before it.

    ``asked``: how the place is asked one after the other (a computer's way) where that differs from how the whole
    段 offers it -- the way to choose nothing among its options (``ask_cards``'s ``optional``), which the whole 段
    has as 取消.  ``out``: the same for a place of one-of-several whose question carried an option of declining
    where it was asked alone (净化's 不再选择).  ``pick`` may be a function of ``(before, seats)`` where what the
    computer goes by differs by the way (恶作: 决斗's targets are gone at by another word than the rest's).

    ``context`` rides on the place's question beside what it asks (the seat whose areas 过河拆桥 asks of, which
    the computer's rule for that kind reads); ``hint`` False asks the place as the engine asked it, with no word
    of its own for the computer -- what it goes by is the rule of the kind (the two cards' settlement).
    """

    sort: str
    kind: str
    title: str
    message: Any
    items: Any
    least: int = 1
    most: int | None = None
    category: str = "discard"
    pick: Any = "least"
    holds: bool = False
    more: tuple[str, str, bool] | None = None
    asked: dict[str, Any] | None = None
    out: tuple[str, str, str] | None = None
    prefix: str = "target:"
    context: dict[str, Any] | None = None
    hint: bool = True

    @classmethod
    def cards(cls, kind: str, title: str, message: Any, cards: Any, *, least: int = 1, most: int | None = None,
              category: str = "discard", pick: str = "least", asked: dict[str, Any] | None = None,
              context: dict[str, Any] | None = None, hint: bool = True) -> Slot:
        """A place where cards are chosen (``rules.ask_cards`` says what ``category`` and ``pick`` are).
        ``asked``: how the place is asked where the places are asked one after the other -- a computer's way --,
        where that differs from how the whole 段 offers it: ``optional`` and ``word`` put the way to choose
        nothing FIRST (as ``ask_cards`` put it), ``want`` says what the computer thinks of it.  The whole 段 has
        取消 in the place of such an option."""
        return cls(CARDS, kind, title, message, cards, least, most, category, pick, asked=asked, context=context,
                   hint=hint)

    @classmethod
    def seats(cls, kind: str, title: str, message: Any, seats: Any, *, least: int = 1, most: int = 1,
              pick: str = "enemy", holds: bool = False, more: tuple[str, str, bool] | None = None,
              asked: dict[str, Any] | None = None, prefix: str = "target:",
              context: dict[str, Any] | None = None, hint: bool = True) -> Slot:
        """A place where seats are chosen.  ``prefix``: what its options are named by, where two places of one 段
        both name seats (``rules.seats_question``)."""
        return cls(SEATS, kind, title, message, seats, least, most, "target", pick, holds, more, asked, None,
                   prefix, context, hint)

    @classmethod
    def one(cls, kind: str, title: str, message: Any, choices: Any, *, pick: str = "first",
            out: tuple[str, str, str] | None = None, asked: dict[str, Any] | None = None,
            context: dict[str, Any] | None = None, hint: bool = True) -> Slot:
        """A place where one of several things is chosen: ``ask_one``'s tuples of (id, what it says, its
        category, and at the fourth place what it says at length).  ``out``: an option of declining that is
        offered where the places are asked one after the other -- a computer's way, the question as the skill
        asked it before there were 段 --, and stands for 取消 where the whole 段 is one question (the way out
        of a 段 is its 取消, never a button of its own).  ``asked``: what the computer is told of the question
        where the places are asked one after the other (``ask_one``'s ``optional`` and ``want``); nothing of it
        reaches the whole 段, whose way out is its 取消."""
        return cls(ONE, kind, title, message, choices, 1, 1, "choose", pick, asked=asked, out=out,
                   context=context, hint=hint)

    def offered(self, before: tuple[Any, ...], seats: tuple[str, ...]) -> tuple | None:
        """What the place offers given what was chosen before it and the seats the button named."""
        items = self.items(before, seats) if callable(self.items) else self.items
        return None if items is None else tuple(items)

    def question(self, g, player_id: str, before: tuple[Any, ...], seats: tuple[str, ...] = (), *,
                 one_by_one: bool = False) -> Question | None:
        """The question of the place as the rules ask it (``rules.cards_question``, ``rules.seats_question``):
        None where the place is not on that way of the 段, and where the rules make no question of what it offers
        there (no seat, fewer cards than it takes once the cards marked 切裂 are left out).  ``one_by_one``: the
        question as the places are asked one after the other -- the way out of the place, where the place has one
        (``asked``, ``out``), is among its options then, and is 取消 where the whole 段 is one question."""
        items = self.offered(before, seats)
        return None if items is None else self.made(g, player_id, before, seats, items, one_by_one=one_by_one)

    def made(self, g, player_id: str, before: tuple[Any, ...], seats: tuple[str, ...], items: tuple, *,
             one_by_one: bool = False) -> Question | None:
        """The question of the place for ``items``, what it offers (``offered``; asked once, for asking the rules
        is not free: 破格 draws a card each time its question is put, PENDING 73)."""
        said = self.message(before, seats) if callable(self.message) else self.message
        pick = self.pick(before, seats) if callable(self.pick) else self.pick
        most = self.most if self.most is not None else (self.least if self.sort == CARDS else 1)
        if self.sort == ONE:
            options = tuple(ChoiceOption(*choice[:3], None, choice[3]) if len(choice) == 4 else ChoiceOption(*choice[:3])
                            for choice in items)
            if not options:
                return None
            extra = (self.asked or {}) if one_by_one else {}
            if one_by_one and self.out is not None:
                options = (ChoiceOption(*self.out),) + options
            return Question(self.kind, self.title, said, options, least=1, most=1, context=self.context,
                            ai=g._hint({"pick": pick, "optional": bool(extra.get("optional"))}, extra.get("want"), 1)
                            if self.hint else None)
        asked = self.asked or {}
        extra = asked if one_by_one else {}
        if self.sort == CARDS:
            return g.cards_question(player_id, self.kind, self.title, said, items, least=self.least, most=most,
                                    category=self.category, pick=pick, optional=extra.get("optional", False),
                                    word=extra.get("word", "不选择"), want=extra.get("want"), context=self.context,
                                    hint=self.hint)
        return g.seats_question(self.kind, self.title, said, items, least=self.least, most=most, pick=pick,
                                optional=extra.get("optional", False), word=extra.get("word", "不选择"),
                                want=extra.get("want"), prefix=self.prefix, context=self.context, hint=self.hint)


@dataclass
class Laid:
    """A 段 as it is put to the person: ``told`` is what its context says (the places, ``lay``), ``options`` those
    of its question -- the way out first --, and ``stands`` per place what each option stands for."""

    told: list[dict[str, Any]]
    options: tuple[ChoiceOption, ...]
    stands: list[dict[str, Any]]

    def places(self, answer: tuple[str, ...]) -> list[tuple[str, ...]]:
        """The ids of ``answer`` place by place (``segment_split``)."""
        return segment_split(answer, self.told)

    def values(self, places: list[tuple[str, ...]]) -> tuple[tuple[Any, ...], ...]:
        """What each place gives back, in the order its ids were chosen."""
        return tuple(tuple(self.stands[at][option_id] for option_id in ids) for at, ids in enumerate(places))


_ABSENT = object()
"""Of a way through the 段: nothing more is chosen on it (the last place, or one that is not on that way)."""
_DEAD = object()
"""Of a way through the 段: a place asks for something and offers nothing -- no seat is left to be named there, no
card that can be paid.  The choice that led there is not offered."""


@dataclass
class _Node:
    """A place as it stands on one way through the 段: its question, and for each way of filling it (the ids chosen
    in it) what comes after it."""

    at: int
    question: Question
    later: dict[tuple[str, ...], Any] = field(default_factory=dict)


def _walk(g, player_id: str, slots: tuple[Slot, ...], at: int, before: tuple[Any, ...], *,
          way: tuple[str, ...] = (), skips: list[tuple[int, str]] | None = None) -> Any:
    """The 段 from place ``at`` on for what was chosen before it: a ``_Node``, ``_ABSENT`` or ``_DEAD``.  A choice
    after which a place that asks for something offers nothing is left out.  ``way`` is what the places before were
    answered by, as their options name them; ``skips`` collects the places a way runs past without asking (``skips``:
    the place, the way as its ``after`` names it) -- what ``lay`` says of the ways a place is not on."""
    if at == len(slots):
        return _ABSENT
    items = slots[at].offered(before, ())
    if items is None:
        # the place is not on that way of the 段: it is skipped, and the places after it are asked as if it
        # were not there (a price of 弃置一张牌 whose card is asked between the price and the target)
        if skips is not None:
            skips.append((at, " ".join(sorted(way)) or "*"))
        return _walk(g, player_id, slots, at + 1, before, way=way, skips=skips)
    question = slots[at].made(g, player_id, before, (), items)
    if question is None or not question.options:
        # the place is on that way, but the rules make no question of it (no seat to name, fewer cards than it
        # takes): a way that leads nowhere, where something is to be chosen there
        if skips is not None:
            skips.append((at, " ".join(sorted(way)) or "*"))
        return _DEAD if slots[at].least > 0 else _ABSENT
    node = _Node(at, question)
    if at + 1 == len(slots):
        return node
    options = [option.choice_id for option in question.options]
    count_of = 1 if question.most == 1 else sum(math.comb(len(options), count) for count in range(question.least, question.most + 1))
    if count_of > BRANCH_MOST:
        raise ValueError(f"{question.kind}: {count_of} ways to fill this place of the 段 before the next one; "
                         "the next is not to be told apart by it")
    ways = [(option_id,) for option_id in options] if question.most == 1 else [
        tuple(sorted(ids)) for count in range(question.least, question.most + 1) for ids in combinations(options, count)]
    dead: list[tuple[str, ...]] = []
    for ids in ways:
        after = _walk(g, player_id, slots, at + 1, (*before, tuple(question.stands_for(option_id) for option_id in ids)),
                      way=(*way, *ids), skips=skips)
        if after is _DEAD:
            dead.append(ids)
        else:
            node.later[ids] = after
    if dead:
        # what leads nowhere is not offered: an option alone, and with it every way that has it in it
        gone = {option_id for ids in dead if len(ids) == 1 for option_id in ids}
        if any(not set(ids) & gone for ids in dead):
            raise ValueError(f"{question.kind}: after some of what this place of the 段 takes nothing can be chosen "
                             "in the next: it is to offer only what can be completed")
        node.later = {ids: after for ids, after in node.later.items() if not set(ids) & gone}
    kept = [option for option in question.options if any(option.choice_id in ids for ids in node.later)]
    if not kept:
        return _DEAD if question.least > 0 else _ABSENT
    if len(kept) != len(question.options):
        question = replace(question, options=tuple(kept), most=min(question.most, len(kept)))
        if question.least > question.most:
            return _DEAD
        node.question = question
    return node


def lay(g, player_id: str, slots: tuple[Slot, ...], *, cancel: bool = True) -> Laid | None:
    """The 段 as the person is told it, or None where nothing is to be chosen in it.  Each place is told by its
    ``kind``, ``title``, ``message``, ``least`` and ``most``, and by ``after``: what may be chosen in it after each
    way the places before were filled -- the ids chosen before, sorted and joined by a blank; ``*`` where it is the
    same whatever was chosen; nothing (None) where the place is not on that way.  What this asks the rules while it
    finds out is not kept (``rules.ask_segment`` says why).  ``cancel``: whether 取消 is offered -- the way out that
    is the whole 段 not used.  A 段 that nothing can be got out of (迟钝's what to do with the cards it drew, the
    settlement of a card that was used and must resolve) has none: every way fills every place on it, and what the
    person's own key would have sent is nowhere among the options."""
    skips: list[tuple[int, str]] = []
    root = _walk(g, player_id, slots, 0, (), skips=skips)
    if not isinstance(root, _Node):
        return None
    told: list[dict[str, Any]] = []
    options: dict[str, tuple[int, ChoiceOption]] = {}
    stands: list[dict[str, Any]] = []

    def tell(node: _Node, prefix: tuple[str, ...]) -> None:
        while len(told) <= node.at:
            at = len(told)
            if at == node.at:
                told.append({"at": at, "kind": node.question.kind, "title": node.question.title,
                             "message": node.question.message, "least": node.question.least,
                             "most": node.question.most, "sort": slots[at].sort, "after": {}, "says": {}})
            else:
                # a place the walk skipped on every way that reaches this one: it is on no way here, and its
                # entry only keeps the places in their order
                slot = slots[at]
                told.append({"at": at, "kind": slot.kind, "title": slot.title, "message": "", "least": slot.least,
                             "most": slot.most if slot.most is not None else slot.least, "sort": slot.sort,
                             "after": {}, "says": {}})
            stands.append({})
        key = " ".join(sorted(prefix)) or "*"
        told[node.at]["after"][key] = [option.choice_id for option in node.question.options]
        told[node.at]["says"][key] = node.question.message
        for option in node.question.options:
            stands[node.at][option.choice_id] = Question.standing(option)
            if options.setdefault(option.choice_id, (node.at, option))[0] != node.at:
                raise ValueError(f"{option.choice_id!r} is offered in two places of the 段")
        for ids, after in node.later.items():
            if isinstance(after, _Node):
                tell(after, (*prefix, *ids))

    tell(root, ())
    for at, key in skips:
        # a way a place is not on (a 锦囊 that names nobody, an extra that has nobody left, a way that runs past
        # it to the places after) is said so; what the place really offers on a way it is on has been told already
        # and wins
        if at < len(told):
            told[at]["after"].setdefault(key, None)
    for place in told:
        offered = list(place["after"].values())
        if offered and all(way == offered[0] for way in offered):
            place["after"] = {"*": offered[0]}
        said = list(place["says"].values())
        if not said or all(way == said[0] for way in said):
            # what it says is the same however the places before were filled: the message carries it
            if said:
                place["message"] = said[0]
            place["says"] = {}
    return Laid(told, (*((PASS,) if cancel else ()), *(option for _, option in options.values())), stands)


def segment_split(chosen: tuple[str, ...], told: list[dict[str, Any]]) -> list[tuple[str, ...]]:
    """The ids chosen in each place of a 段, in its order, from one answer (the way out is not among them).
    ``NotAnAnswer`` where an id is offered by no place of the 段 or is chosen twice (``not_offered``, ``bad_count``),
    or where on the way the answer went a place got fewer or more than it takes (``bad_count``).  The same reading on
    both sides of the table: the engine and ``table._check``."""
    if len(set(chosen)) != len(chosen):
        raise NotAnAnswer("bad_count", f"{next(option_id for at, option_id in enumerate(chosen) if option_id in chosen[:at])!r} "
                                      "is chosen twice")
    nowhere = [option_id for option_id in chosen
               if not any(way and option_id in way for place in told for way in place["after"].values())]
    if nowhere:
        raise NotAnAnswer("not_offered", f"{nowhere[0]!r} is not offered")
    rest = list(chosen)
    taken: list[tuple[str, ...]] = []
    for place in told:
        key = " ".join(sorted(option_id for ids in taken for option_id in ids)) or "*"
        offered = place["after"].get(key, place["after"].get("*"))
        if offered is None:
            taken.append(())            # the place is not on that way of the 段: nothing is chosen in it
            continue
        here = tuple(option_id for option_id in rest if option_id in offered)
        if not place["least"] <= len(here) <= place["most"]:
            raise NotAnAnswer("bad_count", f"{len(here)} chosen for {place['kind']}; between {place['least']} and {place['most']}")
        taken.append(here)
        rest = [option_id for option_id in rest if option_id not in here]
    if rest:
        raise NotAnAnswer("not_offered", f"{rest[0]!r} is not offered")
    return taken

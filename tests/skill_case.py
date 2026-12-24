"""Scenes for the tests of the skills of the wild kingdom: a small game where the test plays every seat.

    engine = scene(("mudsdale", "caocao"))          # P1 is 重泥挽马, AI1 is 曹操; it is P1's play phase
    give(engine, "P1", "sha", "tao"); top(engine, "shan", "sha")
    drive(engine, engine._damage("AI1", "P1", 1, None, damage_kind=DamageKind.SKILL),
          Router({"naili": "yes", "naili:put": FIRST}))
    self.assertEqual(kinds(engine, "P1"), ["sha", "tao"])      -- or whatever the skill came to

``scene`` lays a game out and stops it where the test wants it: every seat is played by the test, a prompt comes to
the ``Router`` the test gives (what each kind of prompt is answered; a pass where nothing is said), and the engine's
own generators are run by ``drive``.  Nothing here is a test.
"""
from __future__ import annotations

import unittest
from collections.abc import Callable
from typing import Any

from pokeshark.data.cards import CARD_BY_ID, CARD_KIND_BY_ID
from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.actions import DecisionRequest
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.engine.skills import Skill
from pokeshark.engine.state import ControlType, GamePhase, Visibility, assert_card_zone_invariant

SEATS = ("P1", "AI1", "AI2", "AI3", "AI4")
"""The seats, P1 the one the test plays by hand."""

Answer = str | tuple[str, ...]
Rule = Answer | Callable[[DecisionRequest], Answer | None]


class Router:
    """What each prompt is answered.  By kind (``{"naili": "yes"}``) or by seat and kind (``{"AI1:duel_kill": …}``),
    and by what a rule reads of the request (a callable: it returns the answer, or None to leave it to what comes
    next).  A prompt nothing is said of is passed where it can be, else its first option is taken.  A rule by kind
    comes before one by seat and kind: where both are given, the one by seat is never reached (say the seat alone)."""

    def __init__(self, answers: dict[str, Rule] | None = None, default: Answer | None = None) -> None:
        self.answers = dict(answers or {})
        self.default = default
        self.asked: list[DecisionRequest] = []

    def __call__(self, request: DecisionRequest) -> Answer:
        self.asked.append(request)
        rule = self.answers.get(request.kind, self.answers.get(f"{request.player_id}:{request.kind}"))
        if rule is not None:
            answer = rule(request) if callable(rule) else WORDS[rule](request) if rule in WORDS else rule
            if answer is not None:
                return answer
        if self.default is not None:
            answer = WORDS[self.default](request) if self.default in WORDS else self.default
            if answer is not None:
                return answer
        passed = next((option.choice_id for option in request.options if option.category == "pass"), None)
        if passed is not None and request.min_choices <= 1:
            return passed
        if not request.options:
            return ()
        count = max(request.min_choices, 1)
        # where more than one is asked for, what is taken is cards or seats, never the way to pass among them
        offered = [option.choice_id for option in request.options if option.category != "pass"]
        ids = offered[:count] if len(offered) >= count else [option.choice_id for option in request.options[:count]]
        return ids[0] if len(ids) == 1 and request.max_choices == 1 else tuple(ids)


FIRST = "first"
YES = "yes"
PASS = "pass"
LAST = "last"
LEAST = "least"


def first(request: DecisionRequest) -> Answer:
    """The first option that is not a pass."""
    return next(option.choice_id for option in request.options if option.category != "pass")


def last(request: DecisionRequest) -> Answer:
    return [option.choice_id for option in request.options if option.category != "pass"][-1]


def passed(request: DecisionRequest) -> Answer:
    """The pass option; None where the prompt has none (what comes next decides then)."""
    return next((option.choice_id for option in request.options if option.category == "pass"), None)


def least_needed(request: DecisionRequest) -> Answer:
    """As many as the prompt takes at the least, the first that are not a pass: a cost of exactly two (冰魄, 突袭)."""
    found = [option.choice_id for option in request.options if option.category != "pass"]
    return found[:max(request.min_choices, 1)] if found else None


WORDS = {FIRST: first, YES: lambda _request: "yes", PASS: passed, LAST: last, LEAST: least_needed}
"""What a rule may say in a word: the first or the last option, yes, a pass, or as many as the prompt takes at the least."""


def option(request: DecisionRequest, category: str | None = None, value: Any = None, *, words: str | None = None,
           nth: int = 0) -> Answer | None:
    """The option of the category whose value is ``value`` (or whose label says ``words``), the ``nth`` such."""
    found = [item for item in request.options
             if (category is None or item.category == category)
             and (value is None or item.value == value or item.choice_id.endswith(f":{value}"))
             and (words is None or words in item.label)]
    if len(found) <= nth:
        return None
    return found[nth].choice_id


class Passive:
    """The computer's play of a seat the test does not play by hand: it ends its play phase at once."""

    def choose_action(self, _view, _actions):
        return None

    def choose_option(self, view, request):
        return next((item.choice_id for item in request.options if item.category == "pass"), request.options[0].choice_id)


def scene(heroes: tuple[str, ...], *, mode: str | None = None, seed: int = 20261211, turn: int = 3,
          environments: bool = False) -> GameEngine:
    """A game of ``heroes`` (P1's first: two seats play a duel, more play the game of five), laid out from ``seed``,
    stopped in P1's play phase of turn ``turn`` with the hands it was dealt.  Every seat is the test's to play.
    The heroes not named are drawn from the pool, and what only the layout can give stays as it was dealt (索罗亚克
    as P1 keeps the disguise the layout gave it under ``hero_pool="all"``).  ``environments``: laid out with the pack
    万象天境 (C01), its twenty cards in the deck and its rules on."""
    mode = mode or ("duel" if len(heroes) <= 2 else "five_player_identity")
    roster = resolve_roster(mode_id=mode, player_hero_id=heroes[0], seed=seed,
                            hero_pool="all+C01" if environments else "all")
    state = create_match(roster, human_player_ids=frozenset({"P1"}))
    by_id = {player.player_id: player for player in state.players}
    for seat, hero_id in zip(SEATS, heroes, strict=False):
        player = by_id[seat]
        player.hero_id = hero_id
        player.max_hp = HERO_BY_ID[hero_id].base_hp
        player.hp = player.max_hp
    for player in state.players:
        player.control = ControlType.HUMAN
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = turn
    engine = GameEngine(state, ai=Passive(), ai_by_player={player.player_id: Passive() for player in state.players})
    engine._play_serial += 1
    return engine


def seated(engine: GameEngine) -> GameEngine:
    """The scene's other seats are the computer's and P1 is the person's, with 段 asked of it (as a table seats the
    game): what a skill asks at a timing is then one 段 for the person, answered by the ids of its options."""
    for player in engine.state.players:
        player.control = ControlType.HUMAN if player.player_id == "P1" else ControlType.AI
    engine.segments = True
    return engine


def drive(engine: GameEngine, generator, route: Router | None = None) -> Any:
    """Run one of the engine's generators to its end, answering what it asks by ``route``; what the generator returned
    (None where it did not end: the engine stopped on something that is no prompt)."""
    route = route if route is not None else Router()
    returned: list[Any] = []

    def kept():
        returned.append((yield from generator))       # noqa: RUF029 - a generator: it gives the other's return back

    engine._drive(kept())
    answer_what_is_asked(engine, route)
    return returned[0] if returned else None


def run(engine: GameEngine, route: Router | None = None, *, most: int = 400) -> None:
    """Play the game on from where it is until it stops asking anything or is over (the play phases of the other
    seats are the computer's: ``Passive`` unless the engine was given else).  From a scene that stands in the
    human's own play phase this does not end that turn: the engine begins the same seat's turn anew, and the end
    of the turn it was in never comes.  It is right after ``it_is_the_turn_of(engine, "AI1")`` or in an extra
    turn; for the hero's next turn from its own play phase, ``finish_turn`` is the way."""
    route = route if route is not None else Router()
    engine.start()
    while not engine.finished and engine.pending_request is not None:
        engine.answer_prompt(route(engine.pending_request))
        if len(route.asked) > most:
            raise AssertionError("the game went on asking: " + ", ".join(r.kind for r in route.asked[-6:]))
    assert_card_zone_invariant(engine.state)


def _take(engine: GameEngine, kind: str, suit: str | None) -> str:
    """A card of the kind (of the suit where it is said), from the draw pile where one is there."""
    found = [card_id for card_id, card in engine.state.cards.items()
             if card.zone_id == "draw_pile" and _kind(engine, card_id) == kind and (suit is None or CARD_BY_ID[_definition(card_id)].suit.value == suit)]
    if not found:
        found = [card_id for card_id, card in engine.state.cards.items()
                 if _kind(engine, card_id) == kind and (suit is None or CARD_BY_ID[_definition(card_id)].suit.value == suit)]
    return found[0]


def _definition(card_id: str) -> str:
    return card_id.removeprefix("card:")


def _kind(engine: GameEngine, card_id: str) -> str:
    return CARD_BY_ID[_definition(card_id)].kind_id


def give(engine: GameEngine, player_id: str, *kinds: str, suit: str | None = None) -> list[str]:
    """Cards of these kinds go to the player's hand; their ids."""
    player = engine._player(player_id)
    given = []
    for kind in kinds:
        card_id = _take(engine, kind, suit)
        engine._move(card_id, player.hand_zone_id, owner_id=player_id, controller_id=player_id, visibility=Visibility.OWNER_ONLY)
        given.append(card_id)
    return given


def equip(engine: GameEngine, player_id: str, *kinds: str, suit: str | None = None) -> list[str]:
    player = engine._player(player_id)
    given = []
    for kind in kinds:
        card_id = _take(engine, kind, suit)
        engine._move(card_id, player.equipment_zone_id, owner_id=player_id, controller_id=player_id, visibility=Visibility.PUBLIC)
        given.append(card_id)
    return given


def top(engine: GameEngine, *kinds: str, suit: str | None = None) -> list[str]:
    """These kinds (of the suit where it is said) are the top of the draw pile, the first drawn first."""
    draw = engine._zone("draw_pile")
    for kind in reversed(kinds):
        card_id = _take(engine, kind, suit)
        if card_id in draw.card_ids:
            draw.card_ids.remove(card_id)
        draw.card_ids.insert(0, card_id)
    return [draw.card_ids[index] for index in range(len(kinds))]


def find(engine: GameEngine, kind: str, suit: str | None = None) -> str:
    """A card of the kind (of the suit) that lies in a pile or a hand; its id."""
    return _take(engine, kind, suit)


def put_top(engine: GameEngine, *card_ids: str) -> None:
    """These cards are the top of the draw pile, the first drawn first, from wherever they lie."""
    draw = engine._zone("draw_pile")
    for card_id in reversed(card_ids):
        engine._move(card_id, draw.zone_id, owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
        draw.card_ids.remove(card_id)
        draw.card_ids.insert(0, card_id)


def clear_hand(engine: GameEngine, *player_ids: str) -> None:
    """The players' hands go back under the draw pile."""
    draw = engine._zone("draw_pile")
    for player_id in player_ids or [player.player_id for player in engine.state.players]:
        hand = engine._player(player_id).hand_zone_id
        for card_id in tuple(engine._zone(hand).card_ids):
            engine._move(card_id, "draw_pile", owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
            draw.card_ids.remove(card_id)
            draw.card_ids.append(card_id)


def cards(engine: GameEngine, player_id: str, *, equipment: bool = False) -> list[str]:
    player = engine._player(player_id)
    ids = list(engine._zone(player.hand_zone_id).card_ids)
    if equipment:
        ids += list(engine._zone(player.equipment_zone_id).card_ids)
    return ids


def kinds(engine: GameEngine, player_id: str, *, equipment: bool = False) -> list[str]:
    return [_kind(engine, card_id) for card_id in cards(engine, player_id, equipment=equipment)]


def hp(engine: GameEngine, player_id: str) -> int:
    return engine._player(player_id).hp


def texts(engine: GameEngine) -> list[str]:
    return [log.text for log in engine.logs]


def said(engine: GameEngine, *words: str) -> int:
    """How many lines of the log say each of ``words``."""
    return sum(1 for text in texts(engine) if all(word in text for word in words))


def zone(engine: GameEngine, card_id: str) -> str:
    return engine.state.cards[card_id].zone_id


def pile_kinds(engine: GameEngine, player_id: str, pile: str) -> list[str]:
    return [_kind(engine, card_id) for card_id in engine.pile(player_id, pile)]


def name_of(kind: str) -> str:
    return CARD_KIND_BY_ID[kind].name


def harm(engine: GameEngine, source_id: str | None, target_id: str, amount: int, route: Router | None = None, *,
         kind: DamageKind = DamageKind.SKILL, card_id: str | None = None, skill: Skill | None = None,
         nature: str | None = None) -> bool:
    """Damage is dealt as a skill deals it (the same way as any damage, and the skills hear of it); whether the
    target lived."""
    drive(engine, engine.damage(source_id, target_id, amount, card_id=card_id, kind=kind, skill=skill, nature=nature), route)
    return engine._player(target_id).alive


def play(engine: GameEngine, prefix: str, route: Router | None = None, *, seat: str = "P1") -> bool:
    """The seat plays the first of its actions whose id begins with ``prefix`` (``play:kill``, ``equip:``,
    ``skill:nali``, ...); what the engine asked on the way was answered by ``route``.  False where there is no
    such action (nothing was played)."""
    action = next((item for item in engine.available_actions(seat) if item.action_id.startswith(prefix)), None)
    if action is None:
        return False
    engine._generator = engine._resolve_intent(action.intent)
    engine._drive(engine._generator)
    answer_what_is_asked(engine, route)
    assert_card_zone_invariant(engine.state)
    return True


def answer_what_is_asked(engine: GameEngine, route: Router | None) -> Router:
    """Every prompt the engine has put so far is answered by ``route``, until it has none."""
    route = route if route is not None else Router()
    while engine.pending_request:
        engine.answer_prompt(route(engine.pending_request))
    return route


def finish_turn(engine: GameEngine, route: Router | None = None) -> None:
    """The seat whose turn it is ends its play phase (as the end of the phase is chosen on a page), and the game
    goes on -- the discard phase, the end of the turn, the other seats' turns (the computer's) -- until the turn
    comes to where somebody has to act (an extra play phase of the same seat, its next turn, a prompt)."""
    drive(engine, engine._finish_human_turn(), route)


def fired(engine: GameEngine, timing: str, player_id: str, route: Router | None = None, **fields: Any) -> Any:
    """The engine comes to a moment of the turn for ``player_id`` where it does not come by itself in a scene
    laid out by ``scene`` (the preparation, the end of a turn, the start of another's).  It fires the timing
    with ``player=`` and never ``only=``: the engine itself fires the preparation, the draw phase, the start and
    the end of the play phase and the discard phase for the one seat alone and without ``player`` -- a trigger
    that reads ``ev.player`` at one of those passes here and fails in play."""
    return drive(engine, engine.fire(timing, player=player_id, **fields), route)


def hand_count(engine: GameEngine, player_id: str) -> int:
    return len(engine.hand(player_id))


def it_is_the_turn_of(engine: GameEngine, seat: str) -> None:
    """The scene starts in P1's play phase: this makes it ``seat``'s."""
    engine.state.current_player_id = seat


def suit_of(engine: GameEngine, card_id: str) -> str:
    """The suit of the card: ``spades``, ``hearts``, ``clubs`` or ``diamonds``."""
    return CARD_BY_ID[card_id.removeprefix("card:")].suit.value


def give_of_suit(engine: GameEngine, player_id: str, suit: str) -> str:
    """Any card of the suit (the first that lies in the draw pile) goes to the player's hand; its id.  The deck
    has not every kind in every suit: 桃 are hearts and diamonds, 闪 are red, 无懈可击 is black."""
    card_id = next(item for item, card in engine.state.cards.items()
                   if card.zone_id == "draw_pile" and suit_of(engine, item) == suit)
    engine._move(card_id, engine._player(player_id).hand_zone_id, owner_id=player_id, controller_id=player_id,
                 visibility=Visibility.OWNER_ONLY)
    return card_id


def laid(hero_id: str, *, mode: str = "duel", seed: int = 20261211, hero_pool: str = "all") -> GameEngine:
    """A game as a match lays it out for ``hero_id`` (P1's) from its seed, its heroes not set by hand as ``scene``
    does -- what only the layout can give is had this way (索罗亚克's disguise).  It stops in P1's play phase of
    turn 3, every seat the test's."""
    roster = resolve_roster(mode_id=mode, player_hero_id=hero_id, seed=seed, hero_pool=hero_pool)
    state = create_match(roster, human_player_ids=frozenset({"P1"}))
    for player in state.players:
        player.control = ControlType.HUMAN
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = 3
    engine = GameEngine(state, ai=Passive(), ai_by_player={player.player_id: Passive() for player in state.players})
    engine._play_serial += 1
    return engine


def asked(route: Router) -> list[tuple[str, str]]:
    """What a route was asked, as (seat, kind of prompt), in order."""
    return [(request.player_id, request.kind) for request in route.asked]


class SkillCase(unittest.TestCase):
    """What the test of one skill is written with: the words of this module as methods (``self.scene``,
    ``self.give``, ``self.drive`` ...), and a way to read what came of a scene.

        mark = len(self.texts(engine))                   # the log is read from here
        self.harm(engine, "AI1", "P1", 1, Router({"naili": YES, "naili:put": FIRST}))
        self.assertEqual(self.pile_kinds(engine, "P1", "mud"), ["renwang_shield"])
        self.told(engine, mark, "发动耐力", "称为【泥】", "获得【坚岩】")

    A scene is small and every seat is the test's: nothing happens that the test did not answer.
    """

    scene = staticmethod(scene)
    drive = staticmethod(drive)
    play_on = staticmethod(run)            # not ``run``: that is the test's own
    give = staticmethod(give)
    equip = staticmethod(equip)
    top = staticmethod(top)
    find = staticmethod(find)
    put_top = staticmethod(put_top)
    clear_hand = staticmethod(clear_hand)
    cards = staticmethod(cards)
    kinds = staticmethod(kinds)
    hp = staticmethod(hp)
    texts = staticmethod(texts)
    said = staticmethod(said)
    zone = staticmethod(zone)
    pile_kinds = staticmethod(pile_kinds)
    name_of = staticmethod(name_of)
    harm = staticmethod(harm)
    play = staticmethod(play)
    fired = staticmethod(fired)
    finish_turn = staticmethod(finish_turn)
    hand_count = staticmethod(hand_count)
    it_is_the_turn_of = staticmethod(it_is_the_turn_of)
    suit_of = staticmethod(suit_of)
    give_of_suit = staticmethod(give_of_suit)
    laid = staticmethod(laid)
    asked = staticmethod(asked)

    def pile(self, engine: GameEngine, player_id: str, pile_id: str) -> tuple[str, ...]:
        """The cards of the player's pile (``engine.pile``)."""
        return engine.pile(player_id, pile_id)

    def lines(self, engine: GameEngine, mark: int) -> list[str]:
        """The lines of the log written since ``mark`` was taken (``mark = len(self.texts(engine))``)."""
        return texts(engine)[mark:]

    def told(self, engine: GameEngine, mark: int, *phrases: str) -> None:
        """The log written since ``mark`` says each of the ``phrases``, each in one line, in this order (a line may
        say more than one of them)."""
        lines = self.lines(engine, mark)
        at = 0
        for phrase in phrases:
            found = next((index for index in range(at, len(lines)) if phrase in lines[index]), None)
            self.assertIsNotNone(found, f"the log since the mark does not say {phrase!r}; it says: {lines}")
            at = found

    def acted(self, engine: GameEngine, prefix: str, route: Router | None = None, *, seat: str = "P1") -> None:
        """``play``, and it is said where the action was not there (with what the seat could do)."""
        self.assertTrue(play(engine, prefix, route, seat=seat),
                        f"{seat} could not {prefix!r}; it could do: "
                        + ", ".join(sorted({item.action_id.split(":card:")[0] for item in engine.available_actions(seat)})))

    def action_ids(self, engine: GameEngine, seat: str = "P1") -> list[str]:
        return [item.action_id for item in engine.available_actions(seat)]

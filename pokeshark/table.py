"""The table of one game: what it waits for, who may answer, what each seat sees, and the record to play it again.

The engine underneath plays the computer seats itself and stops wherever a person is needed.  A
table turns those stops into numbered requests and is the only thing a page or a server talks to::

    table = Table(TableSetup(mode="duel", difficulty="medium", hero="guanyu", seed=20261207))
    transition = table.start()
    while transition.request is not None:
        answer = decide(transition.request)            # a page asks its player; a script decides
        transition = table.step(transition.request.id, answer)
    transition.result

An answer is an object with a ``type``:

============  =========================================================
request       answers
============  =========================================================
``play``      ``{"type": "action", "id": <one of request.actions>}``, ``{"type": "end"}``
``prompt``    ``{"type": "choice", "ids": [<one or more of request.options>]}``
``present``   ``{"type": "presented"}``: the action was shown long enough
``spectate``  ``{"type": "next"}`` (one more turn), ``{"type": "skip"}`` (to the end), ``{"type": "leave"}`
any           ``{"type": "resign"}`` (during a pause: the pauses up to the next request pass, and it answers that one)
============  =========================================================

An answer is checked as a whole before anything moves.  Not the request being waited for, not the
seat asked, not one of the offered choices, the wrong number of them: ``Refused``, and the game,
its random numbers and its log are exactly as they were.  ``view(seat)`` and ``events(seat)`` give one
seat what it may see: another seat's hand is a count, a hidden identity is null, a request is shown to
the seat asked.  ``record`` is the version, the seed, the setup and the answers that decided
something; ``Table.replay`` plays it again and has to come to the same end.

Pauses for showing an action are the table's ``present`` requests, so that the rules do not depend on
a clock: the same answers with ``presentation`` off play the same game without them.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import secrets
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any

import pokeshark
from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.data.modes import Difficulty, Identity, MODE_BY_ID, heroes_of_pool
from pokeshark.engine.actions import DecisionRequest
from pokeshark.engine.ai import make_ai_policies
from pokeshark.engine.draft import AUTO_SALT, ArenaDraft, Draft
from pokeshark.engine.gameplay import GameEngine, PresentationEvent
from pokeshark.engine.match import HERO_IDS, create_match, resolve_roster
from pokeshark.engine.observation import ObservationView
from pokeshark.engine.random_stream import FixedSeedRandom
from pokeshark.engine.segments import NotAnAnswer, segment_split
from pokeshark.engine.state import snapshot_game_state

PLAY, PROMPT, PRESENT, SPECTATE, PICK = "play", "prompt", "present", "spectate", "pick"
HUMAN = "P1"                     # the engine seats one person; everything here is already per seat
TURN_LIMIT = 300                 # a game that gets this far ends as unfinished
RECORD_VERSION = 1
HERO_DRAW_SALT = 0x6B8B4567      # a hero drawn from the seed comes from the seed with this mixed in

# the answers each kind of request takes, and the keys of each answer
ANSWERS: dict[str, dict[str, tuple[str, ...]]] = {
    PLAY: {"action": ("type", "id", "targets"), "end": ("type",), "resign": ("type",)},
    # ``targets``: the seats the click named, the whole ordered list (2026-12-17, the user's word) -- said
    # where they are named at all; an answer of type and id alone is as it always was
    PROMPT: {"choice": ("type", "ids"), "resign": ("type",)},
    PRESENT: {"presented": ("type",), "resign": ("type",)},
    SPECTATE: {"next": ("type",), "skip": ("type",), "leave": ("type",), "resign": ("type",)},
    PICK: {"pick": ("type", "hero")},
    # the pick of heroes (``engine/draft.py``): no resign in a game that has not begun -- the page leaves it
}


class Computed(dict):
    """An answer the table's ``computer_answer`` made.  ``step`` knows it by this: the computer plays the person's
    seat then (托管), and an active skill is started as a computer starts it -- no 段 is opened for a person to
    choose by (``GameEngine.segments``).  The step it leaves in the record says so (``computed``), and ``replay``
    makes it the computer's again: a record is played again to the same game, questions and all."""


class Refused(Exception):
    """An answer the table would not take.  Nothing has moved: not the game, not its random numbers, not its log."""

    def __init__(self, request_id: int | None, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.request_id = request_id
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True, slots=True)
class TableSetup:
    """How a game is laid out.  ``hero``, ``identity`` and ``seed`` left empty are drawn, and kept in the record.
    ``pick`` on (2026-12-25): the heroes are not drawn -- the pick of heroes chooses them
    (``engine/draft.py``), the person's own by its answer."""

    mode: str = "duel"
    difficulty: str = "medium"
    hero: str | None = None          # None: drawn from the seed
    identity: str | None = None      # five_player_identity only; None: drawn
    seed: int | None = None          # None: drawn now
    hero_pool: str = "standard"      # which heroes are drawn from: standard (the 25), wild (the 50) or all
    pick: bool = False               # the pick of heroes (选将) instead of the drawn ones


@dataclass(frozen=True, slots=True)
class Request:
    """What the table waits for.  ``id`` only grows: an answer that names another id moves nothing."""

    id: int
    kind: str                        # play, prompt, present or spectate
    seat: str | None                 # who answers; None when it is everyone's (a present request)
    prompt: str = ""                 # a prompt: what the rules call it (discard, duel_kill, ...)
    title: str = ""
    message: str = ""
    options: tuple[dict, ...] = ()   # a prompt: id, label, category, the card when the option is one, the seat when it is
    min_choices: int = 1
    max_choices: int = 1
    context: dict[str, Any] = field(default_factory=dict)
    actions: tuple[dict, ...] = ()   # a play: id, label and the intent (card, skill, targets, cost, choice)
    present: dict[str, Any] | None = None   # a present: the action to show
    ms: int = 0                      # a present: how long to hold it at speed 1

    def data(self) -> dict:
        """The request as data JSON can carry (copies; the table's own is not handed out)."""
        return {
            "id": self.id, "kind": self.kind, "seat": self.seat, "prompt": self.prompt,
            "title": self.title, "message": self.message,
            "options": [dict(option) for option in self.options],
            "min": self.min_choices, "max": self.max_choices,
            "context": _plain(self.context),
            "actions": [dict(action) for action in self.actions],
            "present": dict(self.present) if self.present is not None else None,
            "ms": self.ms,
        }


@dataclass(frozen=True, slots=True)
class Result:
    """How the game ended.  ``outcome`` is the human seat's: win, loss, draw or unfinished."""

    outcome: str
    result: str                      # which side the rules say won (player_side_win, rebel_side_win, ...)
    end_reason: str                  # normal, resigned, exit_to_menu, ai_simulation_turn_limit, ...
    turns: int

    def data(self) -> dict:
        return {"outcome": self.outcome, "result": self.result, "end_reason": self.end_reason, "turns": self.turns}


@dataclass(frozen=True, slots=True)
class Transition:
    """What one step told everyone (``events``), what is waited for now, and the result once there is one."""

    events: tuple[dict, ...]
    request: Request | None
    result: Result | None


def _plain(value: Any) -> Any:
    """``value`` as data JSON can carry: containers copied, dataclasses by their fields, anything else as its text."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {item.name: _plain(getattr(value, item.name)) for item in dataclasses.fields(value)}
    if isinstance(value, Enum):
        return _plain(value.value)
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return repr(value)


class Table:
    """One game, pushed forward one answered request at a time."""

    def __init__(self, setup: TableSetup | None = None, *, presentation: bool = False,
                 pace: Callable[[str | None], int] | None = None) -> None:
        setup = setup or TableSetup()
        if setup.mode not in MODE_BY_ID:
            raise ValueError(f"unknown mode: {setup.mode}")
        difficulty = Difficulty(setup.difficulty)
        identity = None
        if setup.identity is not None:
            if not MODE_BY_ID[setup.mode].identity_counts:
                raise ValueError("an identity is chosen in an identity game only")
            identity = Identity(setup.identity)
        heroes = heroes_of_pool(setup.hero_pool)         # raises as before for a pool that is not one: an unknown pack too
        if setup.hero is not None and setup.hero not in HERO_IDS:
            raise ValueError(f"unknown hero: {setup.hero}")
        if setup.hero is not None and setup.hero not in heroes:
            raise ValueError(f"the hero is not in this pool of heroes: {setup.hero}")
        seed = secrets.randbelow(1 << 62) if setup.seed is None else setup.seed
        if setup.pick or setup.mode == "arena":
            # the pick of heroes (``engine/draft.py``); the arena is played through its draft alone.  No hero is
            # drawn -- the draft's own stream (the seed with its salt) deals the candidates and answers for the
            # computer seats; the engine begins once the pick is made (``_begin_game``)
            hero = None
            if setup.mode == "arena":
                self._draft: Draft | ArenaDraft | None = ArenaDraft(setup.mode, seed, setup.hero_pool, identity)
            else:
                self._draft = Draft(setup.mode, seed, setup.hero_pool, identity)
        else:
            hero = setup.hero or FixedSeedRandom(seed ^ HERO_DRAW_SALT).choice(heroes)
            self._draft = None
        self.setup = TableSetup(setup.mode, difficulty.value, hero,
                                identity.value if identity is not None else None, seed, setup.hero_pool,
                                setup.pick or setup.mode == "arena")
        self.presentation = presentation
        self._pace = pace or (lambda cue: 0)
        self._engine: GameEngine | None = None
        if self._draft is None:
            self._begin_drawn(hero, identity, difficulty)
        self.seats = (self._draft.seats if self._draft is not None
                      else tuple(player.player_id for player in sorted(
                          self._engine.state.players, key=lambda item: item.seat_index)))
        self._started = False
        self._ids = 0               # the number of the last request made
        self._seq = 0               # the number of the last event told
        self._request: Request | None = None
        self._result: Result | None = None
        self._events: list[dict] = []
        self._steps: list[dict] = []
        self._asked: list[Request] = []
        self._log_mark: object = None
        self._cue_serial = 0
        self._sound_serial = 0
        self._draft_said = 0        # how many of the draft's lines have been told
        self._said_lines: list[str] = []   # the lines of a draft that is done (the game it chose is on)

    def _begin_drawn(self, hero: str, identity: Identity | None, difficulty: Difficulty) -> None:
        """Lay the game out the drawn way (no pick): the roster from the seed, the engine over it."""
        roster = resolve_roster(mode_id=self.setup.mode, player_hero_id=hero, seed=self.setup.seed,
                                player_identity=identity, difficulty=difficulty, hero_pool=self.setup.hero_pool)
        self._begin_engine(roster)

    def _begin_game(self) -> None:
        """The pick is made: lay the game out from what was chosen (``engine/draft.py``) and start the engine.
        The game's own draws do not move: ``create_match`` seats and shuffles from the seed as it always did."""
        draft = self._draft
        roster = resolve_roster(mode_id=self.setup.mode, player_hero_id=None, seed=self.setup.seed,
                                player_identity=draft.player_identity, difficulty=Difficulty(self.setup.difficulty),
                                hero_pool=self.setup.hero_pool, hero_ids=draft.hero_ids,
                                identities=draft.identity_by_player,
                                opening_seat=getattr(draft, "lord", None))
        self._said_lines = draft.lines              # the draft's lines are told though the draft itself is done
        self._draft = None
        self._begin_engine(roster)
        self.setup = replace(self.setup, hero=roster.hero_ids[0])
        self._engine.start()

    def _begin_engine(self, roster) -> None:
        difficulty = Difficulty(self.setup.difficulty)
        state = create_match(roster, human_player_ids=frozenset({HUMAN}))
        self._engine = GameEngine(
            state, ai_by_player=make_ai_policies(state.players, seed=self.setup.seed, difficulty=difficulty),
            auto_turn_limit=TURN_LIMIT, display_pacing_enabled=self.presentation, presentation_enabled=self.presentation,
            segments=True,
        )

    # -- pushing the game -------------------------------------------------------------------------------------

    @property
    def pending(self) -> Request | None:
        """The request being waited for; None before the start and once the game is over."""
        return self._request

    @property
    def result(self) -> Result | None:
        """How the game ended; None while it goes on."""
        return self._result

    def start(self) -> Transition:
        """Lay out the game and play up to the first stop.  Called again, it tells that same stop again.  A game
        of the pick begins at its draft: the request is the person's choice of hero (``engine/draft.py``)."""
        if not self._started:
            self._started = True
            if self._engine is None:
                return self._settle()
            self._engine.start()
            return self._settle()
        return Transition((), self._request, self._result)

    def step(self, request_id: int, answer: Mapping[str, Any], *, seat: str | None = None) -> Transition:
        """Answer the request ``request_id`` and play up to the next stop.

        ``seat`` is who claims to answer, when the caller knows: it has to be the seat asked.
        Anything wrong with the answer raises ``Refused`` and leaves the game as it was.
        """
        request = self._request
        if request is None:
            raise Refused(request_id if type(request_id) is int else None, "no_request",
                          "the game has not begun or is over")
        if type(request_id) is not int or request_id != request.id:
            raise Refused(request_id if type(request_id) is int else None, "stale_request",
                          f"waiting for {request.id}, not {request_id!r}")
        if seat is not None:
            if seat not in self.seats:
                raise Refused(request.id, "unknown_seat", f"{seat!r} is not at this table")
            if request.seat is not None and seat != request.seat:
                raise Refused(request.id, "other_seat", f"request {request.id} is {request.seat}'s to answer")
        stored = _check(answer, request)
        by_computer = isinstance(answer, Computed)
        passed = ()
        if stored["type"] == "resign" and request.kind == PRESENT:
            # a pause is not a place the rules know, so the record cannot name it: the pauses up to the next
            # request pass first (a pause touches no rule state) and the resign answers that request
            reached = self._pass_pauses()
            passed = reached.events
            request = reached.request
            if request is None:
                return reached                 # the game had ended by itself: nothing was left to resign
        self._apply(request, stored, by_computer=by_computer)
        if stored["type"] != "presented":
            step = {"kind": request.kind, "answer": stored}
            if by_computer:
                step["computed"] = True          # the computer answered for the person's seat: its replay does the same
            self._steps.append(step)
        transition = self._settle()
        return transition if not passed else Transition(passed + transition.events, transition.request, transition.result)

    def computer_answer(self, request: Request | None = None) -> dict:
        """What the computer would answer in the seat asked, chosen from what the request offers and from what
        that seat can see: its policy of the game's difficulty for a play or a prompt, a pause acknowledged,
        a spectator watching on.  It is an answer like any other: ``step`` checks it too -- and knows it for the
        computer's (``Computed``): where it is the person's seat, nothing is opened for a person to choose by 段."""
        request = request if request is not None else self._request
        if request is None or request is not self._request:
            raise ValueError("the answer is for the request the table waits with")
        if request.kind == PRESENT:
            return Computed({"type": "presented"})
        if request.kind == SPECTATE:
            return Computed({"type": "next"})
        if request.kind == PICK:
            # the pick of heroes: one of the candidates, from the seed with the pick's own salt (a draw of its
            # own, so that a call now and a call after read the same)
            offered = [option["id"] for option in request.options]
            return Computed({"type": "pick", "hero": FixedSeedRandom(self.setup.seed ^ AUTO_SALT).choice(offered)})
        engine = self._engine
        policy = engine.ai_by_player.get(request.seat, engine.ai)
        view = engine.observation_for(request.seat)
        if request.kind == PLAY:
            # what a computer weighs (a skill that names a seat when it is started: one action for each seat); the
            # person's own list has the button alone for such a skill, whose 段 asks for the seats
            actions = engine.available_actions(request.seat, person=False)
            action = policy.choose_action(view, actions)
            if action is None or action not in actions:
                return Computed({"type": "end"})
            offered = {item["id"] for item in request.actions}
            if action.action_id in offered:
                return Computed({"type": "action", "id": action.action_id})
            # the seats are named with the button (as a page names them with an action): the engine takes that as
            # a computer's way of starting the skill, and asks each choice as it always asked a computer
            return Computed(_check({"type": "action", "id": f"skill:{action.intent.skill_id}",
                                    "targets": list(action.intent.target_ids)}, request))
        if engine.segment_pending:
            # a 段 the person's seat was asked (``engine/segments.py``): each place of it as a computer is asked it
            return Computed(_check({"type": "choice", "ids": list(engine.segment_choice())}, request))
        chosen = policy.choose_option(view, engine.pending_request)
        ids = [chosen] if isinstance(chosen, str) else list(chosen)
        try:
            return Computed(_check({"type": "choice", "ids": ids}, request))
        except Refused:
            # the policy named what the request does not offer (it never did in the corpus): pass, or take what is first
            passing = [option["id"] for option in request.options if option["category"] == "pass"]
            offered = [option["id"] for option in request.options if option["category"] != "pass"]
            count = max(request.min_choices, 0 if not request.options else 1)
            # where more than one is asked for, what is taken is cards or seats, never the way to pass among them
            ids = passing[:1] if passing and request.min_choices <= 1 else (
                offered[:count] if len(offered) >= count else [option["id"] for option in request.options[:count]])
            return Computed(_check({"type": "choice", "ids": ids}, request))

    # -- what a seat sees -------------------------------------------------------------------------------------

    def observation(self, seat: str) -> ObservationView | None:
        """What ``seat`` may see now, as the computer's policies read it (``engine.observation_for``): what a page
        marks the hidden identities by (``presenter.game_view``, 2026-12-29).  None while the pick of heroes waits,
        for there is no game yet."""
        if seat not in self.seats:
            raise ValueError(f"unknown seat: {seat}")
        return self._engine.observation_for(seat) if self._engine is not None else None

    def view(self, seat: str) -> dict:
        """What ``seat`` can see now: the seats (its own hand whole, the others as counts), the piles, the request
        when it is this seat's or everyone's, the result.  Data JSON can carry.  While the pick of heroes waits,
        there is no game yet: the view carries the draft (``engine/draft.py``) and the request alone."""
        if seat not in self.seats:
            raise ValueError(f"unknown seat: {seat}")
        if self._engine is None:
            request = self._request
            return {
                "me": seat, "mode": self.setup.mode, "turn": 0, "phase": "pick", "current": None,
                "seats": [], "deck": 0, "discard": [], "card_packs": [], "environment": [],
                "request": request.data() if request is not None and request.seat in (None, seat) else None,
                "result": None,
                "draft": self._draft.view(),
                "seq": self._seq,
            }
        engine = self._engine
        observation = engine.observation_for(seat)
        distances = dict(observation.distances_from_viewer)
        request = self._request
        view = {
            "me": seat,
            "mode": observation.mode_id,
            "turn": observation.turn_number,
            "phase": observation.phase.value,
            "current": observation.current_player_id,
            "seats": [{
                "id": player.player_id, "index": player.seat_index, "control": player.control,
                "hero": player.hero_id, "identity": player.identity, "hp": player.hp, "max_hp": player.max_hp,
                "alive": player.alive, "hand": player.hand_count, "armour": player.armour,
                "cards": list(player.own_hand_card_ids) if player.own_hand_card_ids is not None else None,
                "equips": list(player.equipment_card_ids), "judge": list(player.judgment_card_ids),
                "marks": list(player.public_marks), "distance": distances.get(player.player_id),
                # what the skills of the wild kingdom leave on the table (a page shows it on the plate)
                "skills": list(player.skills), "gained": list(player.gained), "lost": list(player.lost),
                "used": list(player.used),
                "piles": [[pile.pile_id, list(pile.card_ids), pile.hidden] for pile in player.piles],
                "states": list(player.states), "turned": player.turned_over, "cut": player.cut_card_id,
            } for player in observation.players],
            "deck": observation.draw_pile_count,
            "discard": list(observation.discard_card_ids),
            # the environments that stand (the pack 万象天境), each as its slot, its kind, its card, who set it, whom it
            # stands over and how many turns it has left (``engine.environment.environments_view``); none without the pack
            "environment": [[item.slot, item.kind_id, item.card_id, item.setter_id, item.target_id, item.remaining]
                            for item in observation.environments],
            # the packs of cards the deck was laid out from (the environment pack 万象天境): a page shows the zone that
            # stands over the whole table only while there is one
            "card_packs": list(self._engine.state.card_packs),
            "request": request.data() if request is not None and request.seat in (None, seat) else None,
            "result": self._result.data() if self._result is not None else None,
            "seq": self._seq,
        }
        mine = next((player for player in engine.state.players if player.player_id == seat), None)
        if mine is not None and mine.bench_hero_ids:
            # the arena: the heroes that wait to mount the viewer's seat, in the order they mount (its own
            # knowledge alone -- the observation of a seat never names any bench)
            view["bench"] = list(mine.bench_hero_ids)
        return view

    def events(self, seat: str | None = None, after: int = 0) -> tuple[dict, ...]:
        """What was told after event ``after``: to ``seat`` (its own private lines included), to everyone with
        ``seat`` None.  A line is ``{"seq", "kind": "log", "turn", "text", "private", "cards"}`` (``cards``: the ids of
        the cards the line names in brackets, in that order); an action to show is ``{"seq", "kind": "present", ...}``;
        a sound cue ``{"seq", "kind": "sound", "name"}``."""
        if seat is not None and seat not in self.seats:
            raise ValueError(f"unknown seat: {seat}")
        return tuple({key: value for key, value in event.items() if key != "to"}
                     for event in self._events
                     if event["seq"] > after and (not event.get("to") or seat in event["to"]))

    # -- the record -------------------------------------------------------------------------------------------

    @property
    def record(self) -> dict:
        """The game as seed, setup and the answers that decided something (not the acknowledgements of pauses).  A
        step the computer made for the person's seat (托管) says so (``computed``); a record written before 2026-12-21
        has no such step and plays as it did."""
        return {
            "version": RECORD_VERSION,
            "rules": pokeshark.RULES_VERSION,
            "engine": pokeshark.__version__,
            "data": pokeshark.DATA_SCHEMA_VERSION,
            "seed": self.setup.seed,
            "setup": {"mode": self.setup.mode, "difficulty": self.setup.difficulty,
                      "hero": self.setup.hero, "identity": self.setup.identity,
                      # absent in a record written before there was more than one pool: standard
                      "pool": self.setup.hero_pool,
                      # absent where the heroes were drawn (the games of before the pick): the pick says its
                      # answer in the steps
                      **({"pick": True} if self.setup.pick else {})},
            "steps": [{"kind": step["kind"], "answer": dict(step["answer"]), **({"computed": True} if step.get("computed") else {})}
                      for step in self._steps],
            "outcome": self._result.data() if self._result is not None else None,
        }

    @classmethod
    def replay(cls, record: Mapping[str, Any]) -> Table:
        """The game of ``record`` played again from its seed and answers.

        A record of another version of the record, the rules or the data, an answer that does not fit the
        request of its moment, an outcome the answers do not play to: ``ValueError``, nothing is guessed.
        """
        if (record.get("version") != RECORD_VERSION or record.get("rules") != pokeshark.RULES_VERSION
                or record.get("data") != pokeshark.DATA_SCHEMA_VERSION):
            raise ValueError("the record is of another version of the record, the rules or the data: "
                             f"{record.get('version')!r}, {record.get('rules')!r}, {record.get('data')!r}; "
                             f"this engine plays {RECORD_VERSION!r}, {pokeshark.RULES_VERSION!r}, "
                             f"{pokeshark.DATA_SCHEMA_VERSION!r}")
        setup = record["setup"]
        table = cls(TableSetup(mode=setup["mode"], difficulty=setup["difficulty"], hero=setup["hero"],
                               identity=setup["identity"], seed=record["seed"],
                               hero_pool=setup.get("pool", "standard"), pick=setup.get("pick", False)))
        table.start()
        for number, step in enumerate(record["steps"], start=1):
            request = table._request
            if request is None:
                raise ValueError(f"step {number}: the game was already over")
            if step["kind"] != request.kind and step["answer"].get("type") != "resign":
                raise ValueError(f"step {number}: an answer to a {step['kind']} request, "
                                 f"but the table asks {request.kind}")
            try:
                table.step(request.id, Computed(dict(step["answer"])) if step.get("computed") else step["answer"])
            except Refused as error:
                raise ValueError(f"step {number}: {error}") from error
        outcome = table._result.data() if table._result is not None else None
        if outcome != record.get("outcome"):
            raise ValueError(f"the record's outcome is {record.get('outcome')!r}; its answers play to {outcome!r}")
        return table

    # -- inside ------------------------------------------------------------------------------------------------

    def _settle(self) -> Transition:
        """Take in what the draft and the engine told, then name the stop it made."""
        engine = self._engine
        events = self._take_draft_lines()
        if engine is not None:
            events.extend(self._collect())
        self._events.extend(events)
        self._request = self._result = None
        if engine is None:
            # the pick of heroes waits: what is asked is the person's choice, one of the options still offered
            draft = self._draft
            options = (draft.options() if isinstance(draft, ArenaDraft) else
                       tuple({"id": hero_id, "label": HERO_BY_ID[hero_id].name, "category": "hero"}
                             for hero_id in draft.offer))
            self._ids += 1
            self._request = Request(
                self._ids, PICK, HUMAN, prompt="hero_pick", title=draft.title(), message=draft.message(),
                options=options,
            )
            self._asked.append(self._request)
            return Transition(tuple(event for event in events if not event.get("to")), self._request, None)
        if engine.finished:
            state = engine.state
            self._result = Result(engine.player_outcome or "unfinished", str(state.result),
                                  str(state.end_reason), state.turn_number)
        else:
            self._ids += 1
            kind = _stop_kind(engine)
            if kind == PROMPT:
                self._request = self._prompt_request(engine.pending_request)
            elif kind == PRESENT:
                cue = engine.presentation_event
                self._request = Request(self._ids, PRESENT, None, present=_cue_data(cue),
                                        ms=self._pace(cue.kind if cue is not None else None))
            elif kind == SPECTATE:
                self._request = Request(self._ids, SPECTATE, HUMAN)
            else:
                seat = engine.state.current_player_id
                self._request = Request(self._ids, PLAY, seat, actions=tuple(
                    {"id": action.action_id, "label": action.label, "card": action.intent.card_id,
                     "skill": action.intent.skill_id, "targets": list(action.intent.target_ids),
                     "cost": list(action.intent.cost_card_ids), "choice": action.intent.choice,
                     "most": engine.action_most(seat, action)}
                    for action in engine.available_actions(seat)))
            if kind != PRESENT:
                self._asked.append(self._request)
        return Transition(tuple({key: value for key, value in event.items() if key != "to"}
                                for event in events if not event.get("to")), self._request, self._result)

    def _prompt_request(self, pending: DecisionRequest) -> Request:
        cards = self._engine.state.cards
        # a 段 (``engine/segments.py``): which place of it each option is chosen in (from 0); the way out is in none
        places = {option_id: at for at, place in enumerate(dict(pending.context).get("segment", ()))
                  for offered in place["after"].values() if offered for option_id in offered}
        return Request(
            self._ids, PROMPT, pending.player_id, prompt=pending.kind, title=pending.title, message=pending.message,
            options=tuple({"id": option.choice_id, "label": option.label, "category": option.category,
                           "card": option.value if isinstance(option.value, str) and option.value in cards else None,
                           # an answer that is a seat (突袭: 一至两名角色; 遗计: 交给一名角色): the seat it names,
                           # for a page on which the player clicks the seat's plate
                           "seat": option.value if option.category == "target" and option.value in self.seats else None,
                           # what a button says at length where its label is a keyword (背水); said only where it has one,
                           # that the model of every other prompt stay what it was
                           **({"tip": option.tip} if option.tip else {}),
                           **({"slot": places[option.choice_id]} if option.choice_id in places else {})}
                          for option in pending.options),
            min_choices=pending.min_choices, max_choices=pending.max_choices,
            context=_plain(dict(pending.context)),
        )

    def _take_draft_lines(self) -> list[dict]:
        """The lines the pick of heroes said since the last stop (before the game began, there is no engine to
        collect from): one event a line, as a line of the log.  A line of the arena's draft may be private to
        the seat it names (a dark card's name is its holder's alone): a dict line carries ``to``, a str one is
        for everyone, as every line of the older draft is."""
        lines = self._draft.lines if self._draft is not None else self._said_lines
        events = []
        for line in lines[self._draft_said:]:
            text, to = ((line, ()) if isinstance(line, str) else (line["text"], tuple(line.get("to", ()))))
            self._seq += 1
            events.append({"seq": self._seq, "kind": "log", "turn": 0, "text": text,
                           "private": bool(to), "to": to, "cards": ()})
        self._draft_said = len(lines)
        return events

    def _apply(self, request: Request, answer: Mapping[str, Any], *, by_computer: bool = False) -> None:
        """Hand a checked answer to the engine.  ``by_computer``: the computer made it for the person's seat."""
        engine = self._engine
        kind = answer["type"]
        mark = None if engine is None else (snapshot_game_state(engine.state), len(engine.logs))
        try:
            if kind == "resign":
                engine.resign()
            elif request.kind == PRESENT:
                engine.resume_display()
            elif kind == "end":
                engine.end_play_phase()
            elif kind == "action":
                action = next(item for item in engine.available_actions(request.seat) if item.action_id == answer["id"])
                intent = action.intent
                named = answer.get("targets")
                if named is not None:
                    # the seats came named with the click (2026-12-17, the user's word): the page sends the whole
                    # ordered list; what the seats may be is the engine's to refuse (``submit_action``)
                    if (not isinstance(named, list) or not named
                            or not all(isinstance(seat, str) for seat in named)
                            or len(set(named)) != len(named)):
                        raise ValueError("the seats named with the action are not a list of seats")
                    intent = replace(intent, target_ids=tuple(named), named_targets=True)
                engine.submit_action(intent, played=by_computer)
            elif kind == "choice":
                ids = answer["ids"]
                engine.answer_prompt(ids[0] if len(ids) == 1 else tuple(ids))
            elif kind == "leave":
                engine.exit_unfinished()
            elif request.kind == PICK:
                # the person's hero (``engine/draft.py``): the picks after theirs resolve, and the game begins
                self._draft.pick(answer["hero"])
                if self._draft.complete:
                    self._begin_game()
            else:
                engine.continue_spectator(fast_forward=kind == "skip")
        except ValueError as error:
            # the engine's own check refused too; if it moved anything first, that is a bug and not a refusal
            if engine is not None and (snapshot_game_state(engine.state), len(engine.logs)) != mark:
                raise
            raise Refused(request.id, "bad_answer", str(error)) from error

    def _pass_pauses(self) -> Transition:
        """Let the pauses run out up to the next request (or the end) and settle there."""
        engine = self._engine
        while engine.display_waiting and not engine.finished:
            engine.resume_display()
        return self._settle()

    def _collect(self) -> list[dict]:
        """What the engine told since the last stop, in order: lines, the action to show, sound cues.

        The engine keeps only its last 400 lines, so the table keeps its own copy and finds the new ones
        after the last one it took (the engine only ever drops the oldest).
        """
        engine, events = self._engine, []
        logs = getattr(engine, "logs_told", None) or engine.logs
        first = 0
        if self._log_mark is not None:
            first = next((index for index, log in enumerate(logs) if log is self._log_mark), -1) + 1
        for log in logs[first:]:
            self._seq += 1
            events.append({"seq": self._seq, "kind": "log", "turn": log.turn_number, "text": log.text,
                           "private": bool(log.private_to), "to": tuple(log.private_to), "cards": tuple(log.cards)})
        if logs:
            self._log_mark = logs[-1]
        cue = engine.presentation_event
        if engine.display_waiting and cue is not None and cue.serial != self._cue_serial:
            self._cue_serial = cue.serial
            self._seq += 1
            events.append({"seq": self._seq, "kind": "present", **_cue_data(cue)})
        for serial, name in engine.audio_events:
            if serial > self._sound_serial:
                self._sound_serial = serial
                self._seq += 1
                events.append({"seq": self._seq, "kind": "sound", "name": name})
        return events


def _stop_kind(engine: GameEngine) -> str:
    """What the stopped engine waits for, it being not over."""
    if engine.pending_request is not None:
        return PROMPT
    if engine.display_waiting:
        return PRESENT
    if engine.spectator_waiting:
        return SPECTATE
    if engine.is_human_turn:
        return PLAY
    raise RuntimeError("the engine stopped without asking anything")


def _cue_data(cue: PresentationEvent | None) -> dict[str, Any] | None:
    """An action to show, as data.  The engine gives only cards everyone may see."""
    if cue is None:
        return None
    return {
        "serial": cue.serial, "event": cue.kind, "actor": cue.actor_id, "cards": list(cue.card_ids),
        "targets": list(cue.target_ids), "label": cue.label, "name": cue.effective_name,
        "reference": cue.reference_card_id, "origin": cue.origin_actor_id, "about": list(cue.about),
    }


def _check(answer: Any, request: Request) -> dict[str, Any]:
    """``answer`` in the form the record keeps, or ``Refused``.  Nothing of the game is read here."""
    if not isinstance(answer, Mapping):
        raise Refused(request.id, "bad_answer", "an answer is an object with a type")
    kind = answer.get("type")
    if not isinstance(kind, str) or kind not in ANSWERS[request.kind]:
        raise Refused(request.id, "not_allowed",
                      f"a {request.kind} request takes {', '.join(ANSWERS[request.kind])}, not {kind!r}")
    if kind == "action":
        # type and id, and where the seats came named with the click, targets: the branch below says which
        if not set(answer) <= set(ANSWERS[request.kind][kind]):
            raise Refused(request.id, "bad_answer", "an action answer has the keys type, id and, where the seats are named, targets")
    elif set(answer) != set(ANSWERS[request.kind][kind]):
        raise Refused(request.id, "bad_answer", f"a {kind} answer has the keys {', '.join(ANSWERS[request.kind][kind])}")
    if kind == "action":
        action_id = answer.get("id")
        keys = set(answer)
        if "id" in keys and (not isinstance(action_id, str)
                             or action_id not in {action["id"] for action in request.actions}):
            raise Refused(request.id, "not_offered", f"{action_id!r} is not one of the actions offered")
        if keys == {"type", "id"}:
            return {"type": kind, "id": action_id}
        targets = answer.get("targets")
        if (keys != {"type", "id", "targets"} or not isinstance(targets, list) or not targets
                or not all(isinstance(seat, str) for seat in targets) or len(set(targets)) != len(targets)):
            raise Refused(request.id, "bad_answer", "the seats named with an action are a list of seats")
        return {"type": kind, "id": action_id, "targets": list(targets)}
    if kind == "choice":
        ids = answer["ids"]
        if not isinstance(ids, (list, tuple)) or not all(isinstance(item, str) for item in ids):
            raise Refused(request.id, "bad_answer", "ids is a list of option ids")
        offered = {option["id"] for option in request.options}
        if any(item not in offered for item in ids):
            raise Refused(request.id, "not_offered", f"{next(item for item in ids if item not in offered)!r} is not offered")
        if len(set(ids)) != len(ids):
            raise Refused(request.id, "bad_count", "an option is not chosen twice")
        # the way to choose nothing is a whole answer whatever the least is, and is chosen alone (an optional prompt for
        # exactly two, 2026-12-20: beside a card it would let one card pay for two)
        passes = {option["id"] for option in request.options if option.get("category") == "pass"}
        passing = len(ids) == 1 and ids[0] in passes
        if set(ids) & passes and not passing:
            raise Refused(request.id, "bad_count", "the way to choose nothing is chosen alone")
        if not passing and not request.min_choices <= len(ids) <= request.max_choices:
            raise Refused(request.id, "bad_count",
                          f"{len(ids)} chosen; between {request.min_choices} and {request.max_choices}")
        told = request.context.get("segment")
        if not passing and told is not None:
            # a 段 (``engine/segments.py``): each place gets what it takes, after the way the places before it was
            # filled -- the same reading the engine makes of it (``answer_prompt``)
            try:
                segment_split(tuple(ids), told)
            except NotAnAnswer as error:
                raise Refused(request.id, error.reason, error.detail) from error
        return {"type": kind, "ids": list(ids)}
    if kind == "pick":
        # the pick of heroes: one of the candidates the request offers
        hero = answer.get("hero")
        if not isinstance(hero, str) or hero not in {option["id"] for option in request.options}:
            raise Refused(request.id, "not_offered", f"{hero!r} is not offered")
        return {"type": kind, "hero": hero}
    return {"type": kind}


def fingerprint(table: Table) -> str:
    """One digest of the whole game as the table knows it: the final state, every line the engine said and to
    whom, the public actions, every question the seats were asked (not the pauses), and the result.  Two tables
    with one fingerprint played out the same, pauses or not."""
    engine = table._engine
    material = {
        "state": snapshot_game_state(engine.state),
        "lines": [[event["turn"], event["text"], list(event["to"])] for event in table._events if event["kind"] == "log"],
        "actions": engine.public_action_history,
        "asked": [[request.kind, request.seat, request.prompt, request.title, request.message,
                   request.min_choices, request.max_choices,
                   [option["id"] for option in request.options], [action["id"] for action in request.actions]]
                  for request in table._asked],
        "outcome": table._result,
    }
    text = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=_plain)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

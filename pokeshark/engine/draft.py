"""The pick of heroes (选将, 2026-12-25): which heroes each seat may choose one of, and in which order.

A set-up that asks for the pick (``TableSetup.pick``) lays its heroes out by a draft instead of drawing them: every
seat is dealt candidates and chooses one of them, in the order its mode says, and the heroes on the table are what
was chosen.  The whole draft comes from the game's seed (``FixedSeedRandom`` on the seed with ``PICK_SALT`` mixed in,
a stream of its own that touches no draw of the game itself), so a record of it plays again the same: the one
answer a person gives -- the hero of the seat it plays -- is in the record's steps, the computer's picks are the
seed's to say again.

The order is the mode's:

* 斗将 (``duel``): both seats draw 5 and choose one, at once -- the person is asked, the computer's pick resolves
  with the answer and is seen then.
* 斗地主 (``two_heroes``): the roles are drawn first (as they are without the pick), then the landlord draws 5 and
  each peasant 3; everyone chooses at once.
* 欢乐成双 (``happy_pair``): each of the two teams shares one pool of 10; on the person's team the person chooses
  first (the game seats one person, ``P1``) and the team-mate chooses one of the 9 left, then the other team's two
  seats choose, one after another.
* the identity games (``five_player_identity``, ``eight_player_identity``): the identities are drawn first (as they
  are without the pick), every seat draws 5, and the lord draws 3 legendary heroes of the wild kingdom's 传说包
  (``L00``) beside them; the lord chooses first and its hero is seen, then the others choose at once.

Candidates of different seats may name the same hero (each seat draws on its own); a hero once chosen on the table
is no one's to choose again, and a seat whose candidates are all taken draws fresh ones from the heroes that are
left -- the person's own list is asked for before any seat but the lord has chosen, so what the person is offered
is never empty.  Nothing here reads a word of a language: the sentences it builds are the words the rules say to
the players (a line of the log, the title and the message of the request).
"""

from __future__ import annotations

from typing import Any

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.data.modes import Identity, MODE_BY_ID, heroes_of_pool
from pokeshark.data.packs import PACK_BY_ID
from pokeshark.engine.random_stream import FixedSeedRandom

PICK_SALT = 0x5EED1A11          # the draft's stream is the seed with this mixed in
AUTO_SALT = 0x0DD5EED5          # the pick the computer makes for the person (托管) is the seed with this mixed in
ARENA_SALT = 0xA8E4A100         # the arena's draft is the seed with this mixed in
POOL_COUNT = 5                  # the candidates a seat draws
LORD_LEGENDARY_COUNT = 3        # the lord's extra draw, out of the legends of L00
LEGENDARY_PACK = "L00"
LANDLORD_COUNT = 5              # 斗地主: the landlord's candidates
PEASANT_COUNT = 3               # 斗地主: a peasant's candidates
TEAM_POOL_SIZE = 10             # 欢乐成双: the heroes a team shares
LANDLORD_ROLE = "landlord"      # 斗地主's own word for its first seat (the identity games use ``Identity.LORD``)

ARENA_POOL_SIZE = 10            # 擂台: the cards both sides choose from
ARENA_FACEUP = 5                # 擂台: how many of them lie face up
ARENA_FIELD = 3                 # 擂台: the heroes each side sends on the stage, in the order it locks
ARENA_TURNS = (1, 2, 2, 2, 2)   # 擂台: the first picker's 1, then the two sides alternating 2 a turn
ARENA_HIDDEN_MARK = "hidden"    # 擂台: the id of a face-down card is ``hidden:<its place among the dark ones>``
TRAITOR_WORD = "traitor"        # 擂台: the first picker's word (内奸), the lord's being ``Identity.LORD.value``

LEGENDARIES = PACK_BY_ID[LEGENDARY_PACK].heroes
"""The legendary heroes the lord may draw beside its five: the thirteen of 七域传说, whatever packs are on."""


def _name(hero_id: str) -> str:
    return HERO_BY_ID[hero_id].name


class Draft:
    """The draft of one game: the identities, the candidates of every seat, and the picks.

    Built from the set-up, it is decided up to the person's own pick: the candidates are dealt, the seat that
    chooses before the person (the lord of an identity game that is not the person's) has chosen, and the lines
    said so far are said.  ``pick`` takes the person's choice, resolves the picks that follow theirs, and leaves
    ``complete`` -- ``hero_ids`` and ``identities`` then say the game the roster is laid out from.
    """

    def __init__(self, mode_id: str, seed: int, hero_pool: str = "standard",
                 player_identity: Identity | str | None = None) -> None:
        if mode_id not in MODE_BY_ID:
            raise ValueError(f"unknown mode: {mode_id}")
        heroes = heroes_of_pool(hero_pool)               # raises for a pool that is not one, as the table does
        if len(heroes) < TEAM_POOL_SIZE:
            raise ValueError("a pool of fewer than ten heroes cannot deal the pick")
        self.mode_id = mode_id
        self.mode = MODE_BY_ID[mode_id]
        if player_identity is not None and not MODE_BY_ID[mode_id].identity_counts:
            raise ValueError("an identity is chosen in an identity game only")
        self.seats = tuple(["P1", *(f"AI{index}" for index in range(1, self.mode.ai_count + 1))])
        """The seats of the draft, as the roster names them: the person first."""
        self._pool = tuple(heroes)
        self._rng = FixedSeedRandom(seed ^ PICK_SALT)
        wanted = None
        if player_identity is not None:
            wanted = Identity(player_identity)
        self.player_identity: Identity | None = wanted
        self.identity_by_player = self._identities()
        self._candidates = self._deal()
        self.lord = self._lord_seat()
        self.lord_extra = self.lord is not None and self.identity_by_player["P1"] == Identity.LORD.value
        """Whether the person's own list holds the lord's legendary draw (the person is the lord)."""
        self.teammate = self._teammate_seat()
        self.lines: list[str] = []
        if (opening := self._opening()):
            self.lines.append(opening)                   # the one line said before anyone chooses
        self._taken: dict[str, str] = {}                 # seat -> hero, in the order the picks resolved
        if (before := self._order_before_person()) is not None:
            self._pick_hero(before)                      # the lord that is not the person: its hero is seen first

    # -- what the table asks -----------------------------------------------------------------------------------

    @property
    def complete(self) -> bool:
        """Whether every seat has chosen; the game the draft chose is then ``hero_ids`` and ``identities``."""
        return len(self._taken) == len(self.seats)

    @property
    def offer(self) -> tuple[str, ...]:
        """The heroes the person may choose one of now: the candidates of its seat that no one has taken."""
        return self._available("P1")

    @property
    def taken(self) -> tuple[tuple[str, str], ...]:
        """The picks made so far, in the order they were made."""
        return tuple(self._taken.items())

    @property
    def hero_ids(self) -> tuple[str, ...]:
        """The hero of every seat, in the order the roster names them (the person, then the computer's seats)."""
        return tuple(self._taken[seat] for seat in self.seats)

    def title(self) -> str:
        return "选择武将"

    def message(self) -> str:
        """What the request says under its title: what the seat is choosing from, and when."""
        lord_hero = next((hero for seat, hero in self._taken.items() if seat == self.lord), None)
        if self.mode.identity_counts and self.lord_extra:
            return (f"你是主公，先选武将：{POOL_COUNT}名候选之外，还额外抽了{LORD_LEGENDARY_COUNT}名传说宝可梦。")
        if self.mode.identity_counts and lord_hero is not None:
            return f"主公已选{_name(lord_hero)}，请从你的{POOL_COUNT}名候选中选一名。"
        if self.mode.identity_counts:
            return f"请从你的{POOL_COUNT}名候选中选一名武将。"
        if self.mode_id == "two_heroes":
            if self.identity_by_player["P1"] == LANDLORD_ROLE:
                return f"你是地主，从{LANDLORD_COUNT}名候选中选一名武将。"
            return f"你是农民，从{PEASANT_COUNT}名候选中选一名武将。"
        if self.mode_id == "happy_pair":
            return (f"你和队友共用{TEAM_POOL_SIZE}名候选：你先选一名，"
                    f"队友再从剩下的{TEAM_POOL_SIZE - 1}名里选。")
        return f"从你的{POOL_COUNT}名候选中选一名武将。"

    def pick(self, hero_id: str) -> None:
        """The person's choice.  A hero that is not offered is a ``ValueError`` -- the table turns it into a
        refusal, and the draft is as it was.  The picks that follow the person's resolve here."""
        if self.complete:
            raise ValueError("the pick is already made")
        if hero_id not in self.offer:
            raise ValueError(f"the hero is not one of the candidates: {hero_id!r}")
        self._choose("P1", hero_id)
        for seat in self._order_after_person():
            self._pick_hero(seat)

    # -- the view ----------------------------------------------------------------------------------------------

    def view(self) -> dict[str, Any]:
        """What a page may see of the draft while it waits for the person: the candidates of the person's seat
        (still offered and taken), the picks already made, and who chooses when."""
        mine = self._candidates["P1"]
        offered = set(self.offer)
        return {
            "candidates": [hero_id for hero_id in mine if hero_id in offered],
            "unavailable": [hero_id for hero_id in mine if hero_id not in offered],
            "taken": [[seat, hero_id] for seat, hero_id in self._taken.items()],
            "seat_words": {seat: self._seat_word(seat) for seat in self.seats},
            "lord": self.lord,
            "lord_extra": self.lord_extra,
            "teammate": self.teammate,
        }

    # -- inside ------------------------------------------------------------------------------------------------

    def _identities(self) -> dict[str, str]:
        """Whose identity each seat has, drawn as the roster draws them (``engine/match.py``), on the draft's own
        stream: the identities are known before anyone chooses, for the lord chooses first."""
        mode, ids = self.mode, self.seats
        if mode.identity_counts:
            roles = [identity for identity, count in mode.identity_counts for _ in range(count)]
            if self.player_identity is not None:
                if self.player_identity not in roles:
                    raise ValueError("identity is not available in this mode")
                roles.remove(self.player_identity)
                self._rng.shuffle(roles)
                by_seat = {"P1": self.player_identity.value}
                by_seat.update(zip(ids[1:], (str(role.value) for role in roles), strict=True))
                return by_seat
            self._rng.shuffle(roles)
            return dict(zip(ids, (str(role.value) for role in roles), strict=True))
        if mode.seat_sides:
            return dict(zip(ids, mode.seat_sides, strict=True))
        if self.mode_id == "two_heroes":
            roles = [LANDLORD_ROLE, "peasant", "peasant"]
            self._rng.shuffle(roles)
            return dict(zip(ids, roles, strict=True))
        return {seat: "opposing_side" for seat in ids}

    def _draw(self, source: Any, count: int) -> tuple[str, ...]:
        bag = list(source)
        self._rng.shuffle(bag)
        return tuple(bag[:count])

    def _deal(self) -> dict[str, tuple[str, ...]]:
        """The candidates of every seat.  A seat draws on its own, so two seats may name one hero; a hero chosen
        is no one's to choose again (``_available``).  欢乐成双's teams share one pool each instead."""
        if self.mode_id == "happy_pair":
            mine, theirs = self._teams()
            my_pool = self._draw(self._pool, TEAM_POOL_SIZE)
            their_pool = self._draw(self._pool, TEAM_POOL_SIZE)
            return {seat: my_pool for seat in mine} | {seat: their_pool for seat in theirs}
        candidates: dict[str, tuple[str, ...]] = {}
        for seat in self.seats:
            identity = self.identity_by_player[seat]
            if self.mode_id == "two_heroes":
                count = LANDLORD_COUNT if identity == LANDLORD_ROLE else PEASANT_COUNT
            else:
                count = POOL_COUNT
            drawn = self._draw(self._pool, count)
            if identity == Identity.LORD.value:
                # the lord's extra draw, out of the legends: none of them twice on one list, so a hero the five
                # already named is drawn past (there are ten legends and more beside the five drawn from a pool
                # that holds them, and thirteen where it holds none)
                drawn += tuple(hero for hero in self._draw(LEGENDARIES, LORD_LEGENDARY_COUNT + len(drawn))
                               if hero not in drawn)[:LORD_LEGENDARY_COUNT]
            candidates[seat] = drawn
        return candidates

    def _teams(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        mine = tuple(seat for seat in self.seats if self.identity_by_player[seat] == "player_side")
        theirs = tuple(seat for seat in self.seats if seat not in mine)
        return mine, theirs

    def _lord_seat(self) -> str | None:
        wanted = Identity.LORD.value
        if self.mode.identity_counts:
            return next(seat for seat in self.seats if self.identity_by_player[seat] == wanted)
        if self.mode_id == "two_heroes":
            return next(seat for seat in self.seats if self.identity_by_player[seat] == LANDLORD_ROLE)
        return None

    def _teammate_seat(self) -> str | None:
        if self.mode_id != "happy_pair":
            return None
        mine, _ = self._teams()
        return next((seat for seat in mine if seat != "P1"), None)

    def _available(self, seat: str) -> tuple[str, ...]:
        taken = set(self._taken.values())
        return tuple(hero_id for hero_id in self._candidates[seat] if hero_id not in taken)

    def _seat_word(self, seat: str) -> str:
        """The seat as a line of the log names it: 你 for the person's own; the lord and 斗地主's landlord by
        their role, the rest by their place (the person is the first)."""
        if seat == "P1":
            return "你"
        place = self.seats.index(seat) + 1
        role = self.identity_by_player[seat]
        if role == Identity.LORD.value:
            return f"主公（{place}号位）"
        if role == LANDLORD_ROLE:
            return f"地主（{place}号位）"
        return f"{place}号位"

    def _opening(self) -> str:
        """The one line the draft says before anyone chooses: who holds which role, what the lord drew."""
        if self.mode.identity_counts:
            place = self.seats.index(self.lord) + 1
            who = "你" if self.lord == "P1" else f"{place}号位"
            return f"主公是{who}，额外抽{LORD_LEGENDARY_COUNT}名传说宝可梦。"
        if self.mode_id == "two_heroes":
            lord = next(seat for seat in self.seats if self.identity_by_player[seat] == LANDLORD_ROLE)
            peasants = ["你" if seat == "P1" else f"{self.seats.index(seat) + 1}号位" for seat in self.seats
                        if self.identity_by_player[seat] != LANDLORD_ROLE]
            return f"地主是{'你' if lord == 'P1' else f'{self.seats.index(lord) + 1}号位'}，农民是{'、'.join(peasants)}。"
        if self.mode_id == "happy_pair":
            return f"你的队友是{self._seat_word(self.teammate)}。" if self.teammate else ""
        return ""

    def _choose(self, seat: str, hero_id: str) -> None:
        self._taken[seat] = hero_id
        self.lines.append(f"{self._seat_word(seat)}选择了武将【{_name(hero_id)}】。")

    def _pick_hero(self, seat: str) -> None:
        """A computer seat chooses: one of its candidates that no one has taken.  A seat whose candidates are all
        taken draws fresh ones from the heroes that are left."""
        offered = self._available(seat)
        if not offered:
            taken = set(self._taken.values())
            offered = self._draw([hero_id for hero_id in self._pool if hero_id not in taken], POOL_COUNT)
        self._choose(seat, self._rng.choice(offered))

    def _order_before_person(self) -> str | None:
        """The seat that chooses before the person is asked: the lord of an identity game that is not the person's
        (its hero is seen while the others choose, as a lord's is)."""
        if self.lord is not None and self.lord != "P1" and self.mode.identity_counts:
            return self.lord
        return None

    def _order_after_person(self) -> tuple[str, ...]:
        """The seats that choose once the person has, in the order they resolve: on the person's team first
        (欢乐成双: the team-mate chooses from what the person left), then the rest by their place -- without the
        seats that chose before the person (the lord), whose pick is already made."""
        seats = [seat for seat in self.seats if seat != "P1" and seat not in self._taken]
        if self.teammate is not None:
            seats.remove(self.teammate)
            seats.insert(0, self.teammate)
        return tuple(seats)


class ArenaDraft:
    """The arena's draft (擂台：1v1, 2026-12-30): ten cards both sides choose from, five face up and five face
    down, and then the order the chosen heroes mount the stage in.

    The first picker is drawn (内奸), the other is the lord (主公): words of the draft alone, unrelated to any
    identity -- both seats' identity is ``opposing_side``, as in 斗将.  The first picker takes one card, then the
    sides alternate two a turn, and the card left over is the lord's (the user's word of 2026-12-30:
    1x-2y-2x-2y-2x-1y) -- each side holds five.  A face-up card is taken by its
    hero; a face-down one by the place it holds among the dark ones (``hidden:0`` …), its hero known from then
    on to the side that took it alone.  The picks are public as they are made -- a dark pick is said without
    its name --, so each side knows which face-up cards the other holds and how many dark ones, and nothing
    more.

    Once the ten cards are dealt out, each side locks the order three of its heroes mount the stage in: the
    person is asked for its three one after another, the computer's order is the seed's to say again, and
    neither side sees the other's.  ``hero_ids`` then says the whole game: the person's three in order, then
    the computer's three in order -- the heroes on the seats, and those that wait on each bench.
    """

    def __init__(self, mode_id: str, seed: int, hero_pool: str = "standard",
                 player_identity: Identity | str | None = None) -> None:
        if mode_id != "arena":
            raise ValueError(f"the arena's draft is the arena's alone: {mode_id}")
        if player_identity is not None:
            raise ValueError("an identity is chosen in an identity game only")
        heroes = heroes_of_pool(hero_pool)               # raises for a pool that is not one, as the table does
        if len(heroes) < ARENA_POOL_SIZE:
            raise ValueError("a pool of fewer than ten heroes cannot deal the pick")
        self.mode_id = mode_id
        self.seats = ("P1", "AI1")
        self._pool = tuple(heroes)
        self._rng = FixedSeedRandom(seed ^ ARENA_SALT)
        self._cards = self._draw(self._pool, ARENA_POOL_SIZE)
        marks = [True] * ARENA_FACEUP + [False] * (ARENA_POOL_SIZE - ARENA_FACEUP)
        self._rng.shuffle(marks)
        self._faceup = tuple(marks)
        self._dark = tuple(index for index in range(ARENA_POOL_SIZE) if not self._faceup[index])
        self.first_picker = self._rng.choice(self.seats)
        """The seat that picks first (内奸)."""
        self.lord = self.seats[1 - self.seats.index(self.first_picker)]
        """The seat that picks second (主公): the side that opens the battle."""
        self.identity_by_player = {seat: "opposing_side" for seat in self.seats}
        self.player_identity = None
        self._turns = [self.first_picker if at % 2 == 0 else self.lord
                       for at, count in enumerate(ARENA_TURNS) for _ in range(count)]
        """The nine takes in order, one seat a take: the first picker's 1, then the sides alternating two."""
        self._at = 0                                     # where the turn sequence stands
        self._hands: dict[str, list[int]] = {seat: [] for seat in self.seats}
        self.lines: list = []
        self.phase = "pick"
        """``pick`` while the cards are being taken, ``order`` while the mounting order is locked."""
        self._order: dict[str, list[int]] = {seat: [] for seat in self.seats}
        self.lines.append("擂台选将：明牌5张、暗牌5张。")
        self.lines.append(f"内奸是{self._seat_word(self.first_picker)}，先选1张；主公是{self._seat_word(self.lord)}，"
                          f"之后轮流各选2张，剩下的最后一张归主公——两边各得5张。")
        self._run_until_person()

    # -- what the table asks -----------------------------------------------------------------------------------

    @property
    def complete(self) -> bool:
        """Whether both sides have locked their order; ``hero_ids`` then says the game."""
        return len(self._order["P1"]) == ARENA_FIELD and len(self._order["AI1"]) == ARENA_FIELD

    @property
    def offer(self) -> tuple[str, ...]:
        """The ids the person may answer with now: while the cards are taken, the face-up cards still there and
        the places of the dark ones still there; once the order is being locked, its own heroes left to place."""
        if self.phase == "order":
            return tuple(self._cards[index] for index in self._unordered("P1"))
        if self._turns[self._at] != "P1":
            return ()
        return self._offer_of("P1")

    def options(self) -> tuple[dict, ...]:
        """The request's options for what ``offer`` offers: a hero by its name, a dark place as 暗牌."""
        return tuple({"id": hero_id,
                      "label": "暗牌" if hero_id.startswith(ARENA_HIDDEN_MARK) else _name(hero_id),
                      "category": "hero"}
                     for hero_id in self.offer)

    @property
    def hero_ids(self) -> tuple[str, ...]:
        """The six heroes of the game, in the order the roster lays them out: the person's three in the order
        they mount, then the computer's three."""
        return tuple(self._cards[index] for seat in self.seats for index in self._order[seat])

    @property
    def lord_extra(self) -> bool:
        return False                                    # the shape the table's view names; the arena has no lord's draw

    @property
    def teammate(self) -> str | None:
        return None

    def title(self) -> str:
        return "安排上阵" if self.phase == "order" else "擂台选将"

    def message(self) -> str:
        if self.phase == "order":
            left = ARENA_FIELD - len(self._order["P1"])
            return f"从你的角色中选{left}名，按上擂台的顺序：先选的最先上场，上了擂台对方才看得见是谁。"
        seat, whole, left = self._turn_run()
        if seat == "P1":
            role = "你是内奸，" if self.first_picker == "P1" else "你是主公，"
            rest = f"你这一轮共选{whole}张。" if whole > 1 else ""
            return f"{role}请从场上选1张角色卡。{rest}"
        return f"对方正在选牌，一次{'1' if whole == 1 else whole}张。"

    def _turn_run(self) -> tuple[str, int, int]:
        """The take ``self._at`` stands in: its seat, how many takes that side has in the run, how many of them
        are still to come (the runs are the 1 and the 2s of the mode's words)."""
        seat = self._turns[self._at]
        start = self._at
        while start > 0 and self._turns[start - 1] == seat:
            start -= 1
        end = self._at
        while end < len(self._turns) and self._turns[end] == seat:
            end += 1
        return seat, end - start, end - self._at

    def pick(self, choice: str) -> None:
        """The person's answer: a card of the field (its hero, or ``hidden:N`` for a dark one) while the cards
        are taken, one of its own heroes while the order is locked.  Anything else is a ``ValueError`` -- the
        table turns it into a refusal.  What follows (the other side's picks, the card left over, the order
        once the person's three are placed) resolves here."""
        if self.complete:
            raise ValueError("the draft is already made")
        if choice not in self.offer:
            raise ValueError(f"the choice is not one of the offer: {choice!r}")
        if self.phase == "order":
            self._place("P1", choice)
            if len(self._order["P1"]) == ARENA_FIELD:
                for _ in range(ARENA_FIELD):
                    left = self._unordered("AI1")
                    self._place("AI1", self._cards[self._rng.choice(left)])
            return
        self._take("P1", choice)
        self._run_until_person()

    # -- the view ----------------------------------------------------------------------------------------------

    def view(self) -> dict[str, Any]:
        """What a page may see while it waits for the person, as the person knows it: the ten cards (a dark
        card's hero is None unless the person holds it), what each side has taken, whose turn it is, and, once
        the order is being locked, the person's own order so far."""
        mine = set(self._hands["P1"])
        cards = []
        for index, hero_id in enumerate(self._cards):
            holder = next((seat for seat in self.seats if index in self._hands[seat]), None)
            cards.append({
                "hero": hero_id if (self._faceup[index] or index in mine) else None,
                "faceup": self._faceup[index],
                "taken_by": holder,
            })
        view = {
            "kind": "arena",
            "cards": cards,
            "phase": self.phase,
            "first": self.first_picker,
            "lord": self.lord,
            "my_cards": [self._cards[index] for index in self._hands["P1"]],
            "turn": self._turns[self._at] if self.phase == "pick" else None,
        }
        if self.phase == "order":
            view["order"] = {
                "mine": [self._cards[index] for index in self._order["P1"]],
                "left": [self._cards[index] for index in self._unordered("P1")],
            }
        return view

    # -- inside ------------------------------------------------------------------------------------------------

    def _draw(self, source: Any, count: int) -> tuple[str, ...]:
        bag = list(source)
        self._rng.shuffle(bag)
        return tuple(bag[:count])

    def _seat_word(self, seat: str) -> str:
        return "你" if seat == "P1" else "对方"

    def _faceup_left(self) -> tuple[str, ...]:
        taken = {index for hand in self._hands.values() for index in hand}
        return tuple(self._cards[index] for index in range(ARENA_POOL_SIZE)
                     if self._faceup[index] and index not in taken)

    def _dark_left(self) -> tuple[int, ...]:
        taken = {index for hand in self._hands.values() for index in hand}
        return tuple(index for index in self._dark if index not in taken)

    def _offer_of(self, seat: str) -> tuple[str, ...]:
        """What ``seat`` may take now: the face-up cards still there, then the places of the dark ones still
        there (``hidden:0`` being the first of the dark ones, whatever they still are)."""
        return self._faceup_left() + tuple(f"{ARENA_HIDDEN_MARK}:{place}" for place in range(len(self._dark_left())))

    def _take(self, seat: str, choice: str) -> None:
        """``seat`` takes what it answered with, and the turn sequence goes on; the card left over at the end
        is the first picker's, and then the order is locked."""
        if choice.startswith(f"{ARENA_HIDDEN_MARK}:"):
            place = int(choice.removeprefix(f"{ARENA_HIDDEN_MARK}:"))
            index = self._dark_left()[place]
            dark = True
        else:
            index = self._cards.index(choice)
            dark = not self._faceup[index]
        self._hands[seat].append(index)
        if dark:
            self.lines.append(f"{self._seat_word(seat)}取走了一张暗牌。")
            if seat == "P1":
                self.lines.append({"text": f"你暗取了【{_name(self._cards[index])}】。", "to": ("P1",)})
        else:
            self.lines.append(f"{self._seat_word(seat)}选了明牌【{_name(self._cards[index])}】。")
        self._at += 1
        if self._at >= len(self._turns):
            left = self._dark_left() + tuple(index for index in range(ARENA_POOL_SIZE)
                                             if self._faceup[index] and not any(
                                                 index in hand for hand in self._hands.values()))
            if left:
                # the card left over is the lord's (the user's word of 2026-12-30: 1x-2y-2x-2y-2x-1y, each side five)
                index = left[0]
                self._hands[self.lord].append(index)
                if self._faceup[index]:
                    self.lines.append(f"{self._seat_word(self.lord)}拿到了最后一张明牌"
                                      f"【{_name(self._cards[index])}】。")
                else:
                    self.lines.append(f"{self._seat_word(self.lord)}拿到了最后一张暗牌。")
                    if self.lord == "P1":
                        self.lines.append({"text": f"最后一张暗牌是【{_name(self._cards[index])}】。", "to": ("P1",)})
            self.phase = "order"
            self.lines.append("请双方各自定下上擂台的顺序：选3名，先选的最先上场。")

    def _run_until_person(self) -> None:
        """Resolve the takes that are not the person's (the computer's picks, the seed's to say again) until it
        is asked again or the cards have run out."""
        while self.phase == "pick" and self._at < len(self._turns) and self._turns[self._at] != "P1":
            seat = self._turns[self._at]
            self._take(seat, self._rng.choice(self._offer_of(seat)))

    def _unordered(self, seat: str) -> tuple[int, ...]:
        """The places in ``seat``'s hand it has not ordered yet, in the order it took them."""
        return tuple(index for index in self._hands[seat] if index not in self._order[seat])

    def _place(self, seat: str, hero_id: str) -> None:
        """``seat`` places one of its own heroes in its mounting order."""
        left = self._unordered(seat)
        index = left[tuple(self._cards[item] for item in left).index(hero_id)]
        self._order[seat].append(index)
        if seat == "P1":
            self.lines.append({"text": f"你把【{_name(hero_id)}】排进了上阵顺序。", "to": ("P1",)})

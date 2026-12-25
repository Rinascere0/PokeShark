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
POOL_COUNT = 5                  # the candidates a seat draws
LORD_LEGENDARY_COUNT = 3        # the lord's extra draw, out of the legends of L00
LEGENDARY_PACK = "L00"
LANDLORD_COUNT = 5              # 斗地主: the landlord's candidates
PEASANT_COUNT = 3               # 斗地主: a peasant's candidates
TEAM_POOL_SIZE = 10             # 欢乐成双: the heroes a team shares
LANDLORD_ROLE = "landlord"      # 斗地主's own word for its first seat (the identity games use ``Identity.LORD``)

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

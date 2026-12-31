"""What the engine has for the skills of the wild kingdom.  ``GameEngine`` inherits this: it is the one place where
the engine and the skills meet.

- **Calling**: ``fire`` calls, at a timing, every skill on the table that acts at it; ``modify`` and ``so_is`` ask
  the skills about a fact.  Nothing happens and nothing is asked where no skill on the table acts there, so a game
  of the twenty-five standard heroes is played exactly as it was.
- **Keeping**: what a hero has used and when (``times_used``, ``count_use``), the skills it gained and lost
  (``gain``, ``lose``), what is true of it (``flag``), whether its card is turned over, the piles over its card.
- **Asking**: prompts by which a skill asks its owner -- and others -- for a card, a seat, a yes or one of several
  (``ask_yes``, ``ask_cards``, ``ask_seats``, ``ask_one``).  Each says in its context what the choice is for
  (``ai``), so that the computer can make it without knowing the skill.  A trigger whose using it is one choice of
  its owner's asks that choice and no 是否发动 before it: the cost, the seat or the option is the question, and
  choosing none of them is not using the skill (``optional`` with ``want``; 2026-12-20, the user's word).
- **段**: what a person chooses between two effects of an active skill, asked in ONE question with ONE 确定 and
  取消 for the whole (``ask_segment``; ``engine/segments.py``), the choices in the order the skill's text puts them.
  A computer seat is asked each choice as it always was.  For the person a skill's button only opens it: nothing is
  counted or done until its first 段 is confirmed or its first question is answered (``run_skill``).
- **Doing**: draw, obtain, discard, lose vigour, heal, deal damage, judge, turn over, an extra turn or play phase
  (``draw``, ``obtain``, ``discard``, ``lose_hp``, ``heal``, ``damage``, ``judge``, ...).  A skill never moves a card
  or changes a number by itself: through these the other skills hear of it.

Nothing here reads a word of a language: skills are asked by their id, and the Chinese in this module is what the
rules say in their log.
"""

from __future__ import annotations

import copy
from collections.abc import Generator
from dataclasses import dataclass, replace
from typing import Any

from pokeshark.data.cards import CARD_KIND_BY_ID, KILL_NATURE, is_kill_kind
from pokeshark.data.heroes import HERO_BY_ID, SKILL_BY_ID, SKILL_BY_NAME
from pokeshark.data.marks import STATES
from pokeshark.data.words import damage_kind_label
from pokeshark.engine.actions import ActionIntent, ChoiceOption, DecisionRequest, GameAction
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.skills.base import SKILLS, AnyGenerator, Event, Skill, active, handlers_of
from pokeshark.engine.skills.kit import SkillKit
from pokeshark.engine.segments import SEATS, Declined, Question, Slot, lay, segment_split
from pokeshark.engine.state import ControlType, GamePhase, Visibility, ZoneKind, ZoneState, pile_zones, skills_of

RESPONSES = {"shan": "flash", "sha": "kill", "negate": "negate", "tao": "peach"}
"""A card a player is asked to answer with, and the category of the options that answer it."""

CARD_OF_DAMAGE = {
    DamageKind.KILL: "sha", DamageKind.AXE: "sha", DamageKind.DUEL: "duel", DamageKind.BARBARIANS: "barbarians",
    DamageKind.ARROWS: "arrows", DamageKind.LIGHTNING: "lightning", DamageKind.FIRE_ATTACK: "fire_attack",
}
"""The card that deals a damage of a kind (None: a skill or no card)."""

NATURES = {"fire": "火属性", "thunder": "雷属性"}
"""What a damage is besides ordinary, as the log writes it."""

DAMAGE_HOOKS = frozenset({"before_damage", "damaged", "dealt_damage", "dying", "after_death", "recovered",
                          "damage_amount", "damage_fixed", "damage_floor", "damage_prevented", "damage_nature"})
DAMAGE_CARDS = frozenset({"sha", "duel", "barbarians", "arrows", "fire_attack"})
"""The cards that deal damage by themselves (狙击, 专爱: a 伤害牌): the plain 杀 by its own name, and 火攻 since
2026-12-24 (PENDING 125).  Whether a card is one is asked of ``is_damage_card``, which counts every kind of 杀."""


def is_damage_card(kind_id: str) -> bool:
    """Whether a card of the kind ``kind_id`` is a 伤害牌: a 杀 of any of its kinds -- a use is committed and
    resolved under the card's own kind (``sha_fire``, ``sha_thunder``), where 全力, 影球 and 无防 read it --, 决斗,
    南蛮入侵, 万箭齐发 or 火攻 (2026-12-24, PENDING 125)."""
    return is_kill_kind(kind_id) or kind_id in DAMAGE_CARDS
DAMAGE_AMOUNTS = frozenset({"damage_amount", "damage_fixed"})
"""The two queries by which a skill says how much the damage is (黑雾 keeps a character's own skill from raising what
it deals and from lowering what it takes: ``environment.environment_keeps``)."""


@dataclass(frozen=True)
class Started:
    """An active skill the person's button opened, nothing done of it yet (``SkillRules.run_skill``): its use is
    counted and it is among the public actions when it is first answered a question, its first 段 is confirmed, or
    it does something -- ``mark`` is what was standing when it was opened, to tell whether it did."""

    skill: Skill
    player_id: str
    scopes: tuple[str, ...]
    intent: ActionIntent
    mark: tuple


class SkillRules(SkillKit):
    """Mixed into ``GameEngine``.  Everything here is written ``self``-less of the skills: a skill is given the
    engine (``g``) and uses what is under *doing* and *asking*; the engine uses what is under *calling* and
    *keeping*."""

    # -- keeping: what there is ---------------------------------------------------------------------------------

    def _init_skills(self) -> None:
        self._table: dict[tuple[str, str], list[tuple[Skill, str]]] = {}
        self._query_said: set[tuple[str, str]] = set()
        """For each timing and query, the skills on the table that act at it, with whose they are, in turn order."""
        self._timings: frozenset[str] = frozenset()
        self._queries: frozenset[str] = frozenset()
        self._responders: frozenset[str] = frozenset()
        """Whose skills can answer for another card (``as_response``)."""
        self._users: frozenset[str] = frozenset()
        """Whose skills let a card of theirs be used as another kind in the play phase (``uses_as``)."""
        self._skills_dirty = True
        self._running: set[tuple[str, str]] = set()
        """The (skill, hero) being asked now: a skill does not hear of what it does itself."""
        self._skill_owners: list[str] = []
        """Whose skill is running, the innermost last (``fire``, ``run_skill``, ``rescue_by_option``): the one whose
        doing a move of a card is, as 白雾 asks (``environment._environment_mist_keeps``)."""
        self._opened: Started | None = None
        """The active skill the person's button opened and nothing is done of yet (``run_skill``).  Not the
        engine's ``_started``, which says that the game was."""
        self._segment: tuple[str, tuple[Slot, ...]] | None = None
        """Whose 段 is put and the places of it, while the person is asked it (``ask_segment``)."""

        self._by_computer = False
        """Whether the seat the skill runs for is the person's, answered by the computer (托管, and the recorded
        games): its questions go one after the other as any computer's do -- the 段 is not put to the person who
        is not answering (``ask_segment``)."""
        self._depth = 0
        self._pending: list[tuple[str, tuple[Any, ...]]] = []
        self._lent: dict[str, str] = {}
        """Whose 杀 is resolved with another's weapon as if it were its own (欺诈)."""
        """What could not be done where it was decided (a card drawn in a query, where nobody may be asked)."""
        self._extra_turns: list[str] = []
        self._extra_plays: dict[str, int] = {}
        self._extra_play_first = False     # the play going on is a turn-start extra one (换挡): the turn's own phases follow it
        self._turn_ending = False
        self._play_serial = 0
        self._phase_serial = 0
        self._next_turn_extra = False
        """Whether the turn about to start is an extra one (忍气, 猛火): it does not advance the round."""
        self._round_anchor: int | None = None
        """The seat index the game's first normal turn began at: the seat the cycle of a round comes back to
        (``gameplay``, where the round advances).  None until the game's first turn begins."""
        self._last_end_serial = -1
        """The phase serial the last end phase closed at: what a skill saw "自上个结束阶段结束以来" is what it
        stamped after this (marks from before the game's first end phase count -- the first window runs from the
        game's start; -1 keeps that true in a scene laid out directly at its play phase, too)."""

    def open_game(self) -> None:
        """The game is laid out (the engine was made): every skill that does something at the game's start does it
        here (``game_started``).  Nobody can be asked at it -- what acts there is a plain function, and one that
        gives work back (a generator that would ask) is a mistake of that skill."""
        if self._skills_dirty:
            self._refresh_listeners()
        for skill, owner_id in self._table.get(("on", "game_started"), ()):
            work = skill.on_game_started(self, Event(timing="game_started", who=owner_id, skill=skill))
            if work is not None:
                raise TypeError(f"{skill.id}: the game's start is not asked of anyone")

    def _refresh_listeners(self) -> None:
        table: dict[tuple[str, str], list[tuple[Skill, str]]] = {}
        timings: set[str] = set()
        queries: set[str] = set()
        responders: set[str] = set()
        users: set[str] = set()
        start = self.state.current_player_id or self.state.players[0].player_id
        for player in self._clockwise_order(start):
            had = [SKILLS[skill_id] for skill_id in skills_of(player) if skill_id in SKILLS]
            for skill in sorted(had, key=lambda item: item.order):
                if type(skill).as_response is not Skill.as_response:
                    responders.add(player.player_id)
                if type(skill).uses_as is not Skill.uses_as:
                    users.add(player.player_id)
                for how, what in handlers_of(skill):
                    table.setdefault((how, what), []).append((skill, player.player_id))
                    if how == "on":
                        timings.add(what)
                    else:
                        queries.add(what)
        self._table, self._timings, self._queries = table, frozenset(timings), frozenset(queries)
        self._responders, self._users = frozenset(responders), frozenset(users)
        self._skills_dirty = False

    def hooked(self, *names: str) -> bool:
        """Whether any skill on the table acts at a timing or is asked about a query of ``names``."""
        if self._skills_dirty:
            self._refresh_listeners()
        return any(name in self._timings or name in self._queries for name in names)

    def let_use_as(self, player_id: str) -> bool:
        """Whether a skill of the player lets a card of its hand be used as another kind."""
        if self._skills_dirty:
            self._refresh_listeners()
        return player_id in self._users

    def rescue_offers(self, rescuer_id: str, dying_id: str) -> tuple[tuple[str, str, Skill], ...]:
        """What the rescuer's skills offer where ``dying_id`` is dying (治愈): each an option id, what it says and
        the skill that stands behind it."""
        offers: list[tuple[str, str, Skill]] = []
        for skill_id in self.skills_of(rescuer_id):
            if skill_id not in SKILLS:
                continue
            skill = SKILLS[skill_id]
            if type(skill).rescue_option is Skill.rescue_option:
                continue
            offer = skill.rescue_option(self, dying_id, rescuer_id)
            if offer is not None:
                offers.append((offer[0], offer[1], skill))
        return tuple(offers)

    def rescue_by_option(self, rescuer_id: str, dying_id: str, option_id: str) -> AnyGenerator:
        """The skill does what its ``rescue_option`` of ``option_id`` said (治愈): it brings the dying player
        back."""
        for skill_id in self.skills_of(rescuer_id):
            if skill_id not in SKILLS:
                continue
            skill = SKILLS[skill_id]
            if type(skill).rescue_option is Skill.rescue_option:
                continue
            offer = skill.rescue_option(self, dying_id, rescuer_id)
            if offer is not None and offer[0] == option_id:
                self._skill_owners.append(rescuer_id)
                self._running.add((skill, rescuer_id))
                try:
                    yield from run_skill_method(skill.rescue_apply(self, dying_id, rescuer_id))
                finally:
                    self._running.discard((skill, rescuer_id))
                    self._skill_owners.pop()
                return

    # -- keeping: skills had, gained and lost ----------------------------------------------------------------------

    def skills_of(self, player_id: str) -> tuple[str, ...]:
        """The skills the player has now, by the names the rules know them by."""
        return skills_of(self._player(player_id))

    def designate_leader(self, seat: str) -> None:
        """The seat is designated its region's leader (the draft's 1.7): its legendary skills are enabled from
        then on.  Who designates is the table's to say (a set-up, a mode); the engine only keeps it."""
        if seat not in self.state.leaders:
            self.state.leaders = (*self.state.leaders, seat)

    def leads(self, seat: str) -> bool:
        """Whether the legendary skills of ``seat`` are enabled (the draft's 1.7, 2026-12-23): the seat is alive,
        its hero carries one, and it is the lord or was designated its region's leader.  A legendary skill asks
        here at its every door, so a non-leader's 传说技 stands written but never acts."""
        player = self._player(seat)
        if not player.alive or not (player.identity == "lord" or seat in self.state.leaders):
            return False
        return any(SKILL_BY_ID[skill_id].kind == "legendary" for skill_id in HERO_BY_ID[player.hero_id].skill_ids)

    def legendary_skills(self, seat: str) -> tuple[str, ...]:
        """The legendary skills of ``seat``'s hero, whether they are enabled or not (a page shows them; the
        region of skills says what each is)."""
        return tuple(full.rsplit(".", 1)[-1] for full in HERO_BY_ID[self._player(seat).hero_id].skill_ids
                     if SKILL_BY_ID[full].kind == "legendary")

    def has(self, player_id: str, skill_id: str) -> bool:
        return skill_id in self.skills_of(player_id)

    def others_with(self, player_id: str, skill_id: str) -> tuple[str, ...]:
        """The other players alive that have the skill."""
        return tuple(player.player_id for player in self.live_players()
                     if player.player_id != player_id and skill_id in skills_of(player))

    def gain(self, player_id: str, skill_ids: str | tuple[str, ...], *, until: Any = None, quiet: bool = False) -> None:
        """The player gains the skills, for good or ``until`` a scope is over: ``("turn", number)``, ``("play", key)``
        or ``("resolution",)``.  One the player has already is not gained again.  ``quiet``: nothing is said of it in
        the log (幻影 takes the skills of its disguise unseen)."""
        ids = (skill_ids,) if isinstance(skill_ids, str) else tuple(skill_ids)
        player = self._player(player_id)
        change = player.flags.setdefault("skills", {"gained": {}, "lost": []})
        kept = list(until) if isinstance(until, tuple) else until
        for skill_id in ids:
            skill = SKILLS.get(skill_id)
            if skill is None:
                raise ValueError(f"the rules do not know the skill {skill_id}")
            if skill_id in change.get("lost", []):
                change["lost"].remove(skill_id)
            elif skill_id in skills_of(player):
                continue
            else:
                change.setdefault("gained", {})[skill_id] = kept
            if not quiet:
                self._append_log(f"{self._hero_name(player)}获得【{skill.name}】。")
        self._skills_dirty = True

    def lose(self, player_id: str, skill_ids: str | tuple[str, ...]) -> None:
        """The player loses the skills: a gained one goes, one of its hero's is lost for the rest of the game."""
        ids = (skill_ids,) if isinstance(skill_ids, str) else tuple(skill_ids)
        player = self._player(player_id)
        # nothing is kept of a player that lost nothing (a skill it never had): no empty ``skills`` flags
        had = [skill_id for skill_id in ids if skill_id in player.flags.get("skills", {}).get("gained", {})
               or skill_id in skills_of(player)]
        if not had:
            return
        change = player.flags.setdefault("skills", {"gained": {}, "lost": []})
        lost = False
        for skill_id in ids:
            skill = SKILLS.get(skill_id)
            if skill_id in change.get("gained", {}):
                del change["gained"][skill_id]
            elif skill_id in skills_of(player):
                change.setdefault("lost", []).append(skill_id)
            else:
                continue
            lost = True
            # a skill of the data that has no handler here (the standard heroes') is named as the data names it
            name = skill.name if skill is not None else SKILL_BY_NAME[skill_id].name if skill_id in SKILL_BY_NAME else None
            if name is not None:
                self._append_log(f"{self._hero_name(player)}失去【{name}】。")
        if lost:
            self._skills_dirty = True

    def _expire(self, scope_name: str) -> None:
        """The skills gained ``until`` this scope was over are gone (a skill of the data has no handler: it still
        goes, and is not named), and so is what was kept true of a player ``until`` then (``set_flag``)."""
        for player in self.state.players:
            change = player.flags.get("skills")
            if change:
                gone = [skill_id for skill_id, until in change.get("gained", {}).items() if until and until[0] == scope_name]
                for skill_id in gone:
                    del change["gained"][skill_id]
                    name = SKILLS[skill_id].name if skill_id in SKILLS else SKILL_BY_NAME[skill_id].name
                    self._append_log(f"{self._hero_name(player)}不再拥有【{name}】。")
                if gone:
                    self._skills_dirty = True
            expiring = player.flags.get("expiring")
            if expiring:
                for key in [key for key, scope in expiring.items() if scope == scope_name]:
                    expiring.pop(key)
                    player.flags.pop(key, None)
                if not expiring:
                    player.flags.pop("expiring", None)

    # -- keeping: how often, what is true of a hero ----------------------------------------------------------------

    def _scope_key(self, scope: str) -> Any:
        if scope == "turn":
            return self.state.turn_number
        if scope == "round":
            return self.state.round_number
        if scope == "play":
            return [self.state.turn_number, self._play_serial]
        if scope in ("phase", "stage"):
            return self._phase_serial
        raise ValueError(f"not a scope a skill is used in: {scope}")

    def times_used(self, player_id: str, skill_id: str, scope: str) -> int:
        """How often the player used the skill in the scope: the game, the turn, the round, its play phase or the
        phase."""
        entry = self._player(player_id).flags.get("uses", {}).get(skill_id)
        if not entry:
            return 0
        if scope == "game":
            return entry["game"]
        key, count = entry.get(scope, (None, 0))
        return count if key == self._scope_key(scope) else 0

    def count_use(self, player_id: str, skill_id: str, *scopes: str) -> None:
        """The player used the skill: once more in the game and in each of the scopes."""
        entry = self._player(player_id).flags.setdefault("uses", {}).setdefault(skill_id, {"game": 0})
        entry["game"] += 1
        for scope in scopes:
            if scope == "game":
                continue
            key = self._scope_key(scope)
            kept, count = entry.get(scope, (None, 0))
            entry[scope] = [key, count + 1 if kept == key else 1]

    def scope_of(self, skill: Skill) -> str:
        """Where a use of the skill counts: the game for a limited skill, else what the skill says, else nowhere."""
        return "game" if skill.kind == "limited" else skill.limit

    def may_use(self, player_id: str, skill: Skill) -> bool:
        """Whether the skill may be started now: not used up in its scope (``limit_times`` a scope allows), and
        there is what it takes."""
        scope = self.scope_of(skill)
        if scope and self.times_used(player_id, skill.id, scope) >= skill.limit_times:
            return False
        return skill.ready(self, player_id)

    def reset_use(self, player_id: str, skill_id: str) -> None:
        """The skill is as unused again (飞弹: its target died), where it was used at all."""
        if self._player(player_id).flags.get("uses", {}).pop(skill_id, None) is not None:
            self._append_log(f"{self._hero_name(self._player(player_id))}重置{SKILLS[skill_id].name}。")

    def spent(self, player_id: str, skill_id: str) -> bool:
        """Whether a limited skill was used or an awaken skill happened in this game."""
        return self.times_used(player_id, skill_id, "game") > 0

    def awaken(self, player_id: str, skill: Skill) -> None:
        """The awaken skill happened: it is counted, as a limited skill's use is."""
        self.count_use(player_id, skill.id, "game")

    def flag(self, player_id: str, key: str, default: Any = None) -> Any:
        return self._player(player_id).flags.get(key, default)

    def set_flag(self, player_id: str, key: str, value: Any, until: str | None = None) -> None:
        """What is true of the player under ``key``; nothing (None, False, empty) and it is no longer kept.
        ``until``: the scope at whose end it is no longer kept -- ``turn``, ``play`` (the play phase), ``phase`` or
        ``resolution`` (the card or skill being resolved)."""
        player = self._player(player_id)
        flags = player.flags
        if not value:
            flags.pop(key, None)
            if flags.get("expiring"):
                flags["expiring"].pop(key, None)
                if not flags["expiring"]:
                    flags.pop("expiring", None)
            return
        flags[key] = value
        if until:
            flags.setdefault("expiring", {})[key] = until
        elif flags.get("expiring"):
            flags["expiring"].pop(key, None)

    def set_state(self, player_id: str, state_id: str, on: bool = True) -> None:
        """The player is (or is no longer) in a state a page shows beside its piles (沙隐, 专爱, ...)."""
        if state_id not in STATES:
            raise ValueError(f"not a state the data knows: {state_id}")
        flags = self._player(player_id).flags
        states = flags.setdefault("states", [])
        if on and state_id not in states:
            states.append(state_id)
        if not on and state_id in states:
            states.remove(state_id)
        if not states:
            flags.pop("states", None)

    def in_state(self, player_id: str, state_id: str) -> bool:
        return state_id in self._player(player_id).flags.get("states", ())

    def is_turned_over(self, player_id: str) -> bool:
        return bool(self.flag(player_id, "turned_over"))

    def turn_over(self, player_id: str) -> None:
        """The player's card is turned over: its next turn is skipped, and then it is face up again."""
        player = self._player(player_id)
        if not player.alive:
            return
        self.set_flag(player_id, "turned_over", not self.is_turned_over(player_id))
        self._append_log(f"{self._hero_name(player)}的武将牌{'翻面' if self.is_turned_over(player_id) else '翻回正面'}。")

    # -- keeping: piles ------------------------------------------------------------------------------------------

    def pile_zone(self, player_id: str, pile_id: str) -> ZoneState:
        zone_id = f"{player_id}.{pile_id}"
        zone = self.state.zones.get(zone_id)
        if zone is None:
            zone = ZoneState(zone_id, ZoneKind.PILE, owner_id=player_id)
            self.state.zones[zone_id] = zone
        return zone

    def pile(self, player_id: str, pile_id: str) -> tuple[str, ...]:
        zone = self.state.zones.get(f"{player_id}.{pile_id}")
        return tuple(zone.card_ids) if zone is not None else ()

    def piles_of(self, player_id: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """The piles over the player's card: the id of each and its cards."""
        return tuple((zone.zone_id.split(".", 1)[1], tuple(zone.card_ids)) for zone in pile_zones(self.state, self._player(player_id)))

    def with_pile(self, pile_id: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """Every player alive holding the pile, with its cards, in seat order."""
        return tuple((player.player_id, self.pile(player.player_id, pile_id)) for player in self.live_players()
                     if self.pile(player.player_id, pile_id))

    def to_pile(self, player_id: str, pile_id: str, card_ids: str | tuple[str, ...], *, face_down: bool = False,
                seen_by: str | None = None) -> AnyGenerator:
        """Cards are laid over the player's card as the pile: face up, or face down where only ``seen_by`` (or
        nobody) may look at them."""
        ids = (card_ids,) if isinstance(card_ids, str) else tuple(card_ids)
        zone = self.pile_zone(player_id, pile_id)
        for card_id in ids:
            if card_id not in self.state.cards or card_id in zone.card_ids:
                continue
            visibility = Visibility.PUBLIC if not face_down else (Visibility.OWNER_ONLY if seen_by else Visibility.HIDDEN)
            yield from self._move_with_loss_triggers(card_id, zone.zone_id, owner_id=seen_by if face_down else player_id,
                                                     controller_id=player_id, visibility=visibility)
        return len(ids)

    # -- calling -------------------------------------------------------------------------------------------------

    def fire(self, timing: str, *, only: str | None = None, **fields: Any) -> AnyGenerator:
        """Call every skill on the table that acts at the timing, in turn order from whose turn it is (only the
        player ``only``'s when it is said), with what happened in an ``Event`` -- which is returned, as the skills
        left it."""
        if self._skills_dirty:
            self._refresh_listeners()
        event = Event(timing=timing, **fields)
        if timing not in self._timings:
            return event
        heard = set()
        """The (skill, hero) asked already: each is asked once, and one that was running when its turn came
        (a skill gained by a skill at this very timing, 轻羽 after 蝶舞) is asked after it."""
        while True:
            waiting = [(skill, owner_id) for skill, owner_id in self._table.get(("on", timing), ())
                       if (skill.id, owner_id) not in heard]
            if not waiting:
                break
            for skill, owner_id in waiting:
                heard.add((skill.id, owner_id))
                if only is not None and owner_id != only:
                    continue
                if (skill.id, owner_id) in self._running or not self._player(owner_id).alive:
                    continue
                event.who, event.skill = owner_id, skill
                # under 黑雾 the skill of the one dealt to or dealing the damage raises and lowers nothing (万象天境)
                amount = event.amount if timing == "before_damage" and self._environments else None
                self._skill_owners.append(owner_id)
                self._running.add((skill.id, owner_id))
                self._depth += 1
                try:
                    yield from run_skill_method(getattr(skill, "on_" + timing)(self, event))
                finally:
                    self._depth -= 1
                    self._running.discard((skill.id, owner_id))
                    self._skill_owners.pop()
                if amount is not None:
                    event.amount = self.environment_keeps(timing, event, amount)
                if self._pending and not self.finished:
                    # what a skill decided where nobody could be asked (a card 破格 earns for a skill it ignored) is
                    # done at once, not at the next place the engine settles
                    yield from self.settle()
                if self._skills_dirty:
                    self._refresh_listeners()      # what was gained at this timing is on the table from now on
        return event

    def modify(self, query: str, value: Any, **fields: Any) -> Any:
        """``value`` as every skill asked about the query would have it, one after the other."""
        value, _ = self.modify_told(query, value, **fields)
        return value

    def modify_told(self, query: str, value: Any, **fields: Any) -> tuple[Any, list[tuple[Skill, str, Any, Any]]]:
        """``modify``, and it says WHO moved the value: the skills whose own say left it other than it found it,
        in the order they spoke, each with the value it found and the one it left (PENDING 142: the damage gate
        says whose query-side cut landed).  Speculative asks take ``modify`` and say nothing."""
        if self._skills_dirty:
            self._refresh_listeners()
        if query not in self._queries:
            return value, []
        event = Event(query=query, value=value, original=value, **fields)
        movers: list[tuple[Skill, str, Any, Any]] = []
        for skill, owner_id in self._table.get(("mod", query), ()):
            if (skill.id, owner_id) in self._running or not self._player(owner_id).alive:
                continue
            event.who, event.skill = owner_id, skill
            before = event.value
            event.value = getattr(skill, "mod_" + query)(self, event)
            if query in DAMAGE_AMOUNTS and self._environments:
                event.value = self.environment_keeps("mod_" + query, event, before)
            if event.value != before:
                movers.append((skill, owner_id, before, event.value))
        return event.value, movers

    def so_is(self, query: str, **fields: Any) -> tuple[Skill, str] | None:
        """The first skill on the table that says the query is so, with whose it is; None when none does."""
        if self._skills_dirty:
            self._refresh_listeners()
        if query not in self._queries:
            return None
        for skill, owner_id in self._table.get(("is", query), ()):
            if (skill.id, owner_id) in self._running or not self._player(owner_id).alive:
                continue
            if getattr(skill, "is_" + query)(self, Event(who=owner_id, skill=skill, **fields)):
                return skill, owner_id
        return None

    def ignored(self, skill: Skill | None, owner_id: str, target_id: str) -> bool:
        """Whether 破格 (龙头地鼠) leaves what a *locked* skill of ``owner_id`` would do to ``target_id`` out -- asked
        without anything done about it (``applies`` says the line and queues the card).  A skill asks it where it has
        to know afterwards whether its effect reached (舍身: the cost follows the damage only where it was raised)."""
        return skill is not None and skill.kind == "locked" and target_id not in (None, owner_id) and "poge" in self.skills_of(target_id)

    def applies(self, skill: Skill | None, owner_id: str, target_id: str) -> bool:
        """Whether what a *locked* skill of ``owner_id`` does to ``target_id`` reaches it: 龙头地鼠's 破格 ignores the
        locked skills of others, and draws a card for it (drawn as soon as the engine runs on: ``settle``)."""
        if not self.ignored(skill, owner_id, target_id):
            return True
        self._pending.append(("draw", (target_id,)))
        self._append_log(f"{self._hero_name(self._player(target_id))}发动破格，无视{self._hero_name(self._player(owner_id))}的【{skill.name}】，摸一张牌。")
        return False

    def _hooked_damage(self) -> bool:
        """Whether any skill on the table has a say where damage is dealt."""
        return self.hooked(*DAMAGE_HOOKS)

    def damage_gate(self, source_id: str | None, target_id: str, amount: int, card_id: str | None,
                    damage_kind: DamageKind, nature: str, skill_id: str | None,
                    cards: tuple[str, ...] = ()) -> AnyGenerator:
        """The skills have their say before damage is dealt: what it is (``damage_nature``), how much
        (``damage_amount``, then ``damage_fixed``), whether it is prevented outright (``damage_prevented``), and
        then what the ones that act before damage do (``before_damage``: they may change who deals it, to whom, how
        much and of what nature, or prevent it).  Returns the damage as it is dealt -- whose, to whom, how much, of
        what nature -- or None where it is not dealt."""
        cards = (card_id,) if card_id else tuple(cards)
        # ``start``: how much the damage was before any skill had a say (what 净体's may not be lowered below)
        said = dict(source=source_id, target=target_id, amount=amount, start=amount, cards=cards,
                    kind=CARD_OF_DAMAGE.get(damage_kind), damage_kind=damage_kind, by=skill_id)
        if self.environment_prevents(source_id, target_id):
            return None                                 # 精神场地: nothing is modified, asked or heard of it further
        nature = self.modify("damage_nature", nature, **said)
        said["nature"] = nature
        # whose query-side cut landed (PENDING 142): the skills that LOWERED the amount have it said here, once the
        # floor has had its say -- what a floor held back (净体: the damage it deals cannot be lowered) is said by
        # nobody, for it never came to be.  A skill that raises says as it always did (or not: its own way).
        cuts: list[tuple[Skill, str, int]] = []
        self._query_said.clear()          # a skill that speaks for itself in the queries is not named again
        value, movers = self.modify_told("damage_amount", amount, **said)
        for skill, owner_id, before, after in movers:
            if int(after) < int(before):
                cuts.append((skill, owner_id, int(before) - int(after)))
        amount = max(0, int(value))
        value, movers = self.modify_told("damage_fixed", amount, **said)
        for skill, owner_id, before, after in movers:
            if int(after) < int(before):
                cuts.append((skill, owner_id, int(before) - int(after)))
        amount = max(0, int(value))
        # what the environments take off (薄雾场地) comes after the skills said how much and before the least any skill
        # holds it to, so that 净体 holds of it too (the draft: 环境减伤优先于最终防止，净体额外抵抗环境减伤)
        was = amount
        amount = self.environment_cuts(source_id, target_id, amount, card_id, damage_kind)
        cut = amount
        amount = max(amount, max(0, int(self.modify("damage_floor", 0, **said))))
        left = max(0, int(said["start"]) - amount)   # every lowering together, what the floor and the environments left of it
        for skill, owner_id, lowered in cuts:
            if (skill.id, owner_id) in self._query_said:
                continue                          # it said its own line in the queries (天然's cap, 纸御's say)
            said_i = min(lowered, left)
            if said_i <= 0:
                continue                          # the floor held it back: the cut never came to be
            left -= said_i
            self.say(skill, owner_id, f"本次伤害-{said_i}")
        self.environment_cut_told(target_id, was, cut, amount)
        if amount <= 0:
            self._append_log(f"对{self._hero_name(self._player(target_id))}的伤害被防止。")
            return None
        said["amount"] = amount
        kept = self.so_is("damage_prevented", **said)
        if kept is not None:
            self._append_log(f"{self._hero_name(self._player(kept[1]))}的【{kept[0].name}】防止了这次伤害。")
            return None
        event = yield from self.fire("before_damage", prevented=False, **said)
        if self.finished:
            return None
        if not event.prevented and int(event.amount) < said["amount"]:
            # a trigger lowered it after the floor was asked (盾姿's less by one): asked once more, so that 净体's
            # "the damage it deals is not lowered" holds of what the triggers do too
            now = dict(said, source=event.source, target=event.target, amount=int(event.amount), nature=event.nature)
            floor = max(0, int(self.modify("damage_floor", 0, **now)))
            if floor > int(event.amount):
                event.amount = floor
        if int(event.amount) <= 0:                # brought to nothing before it was dealt (盾姿's less by one)
            self._append_log(f"对{self._hero_name(self._player(target_id))}的伤害被抵消。")
            return None
        if event.prevented or self.finished:
            return None
        return event.source, event.target, max(0, int(event.amount)), event.nature

    # -- what the environments say (万象天境; ``engine/environment.py`` has the say itself) -----------------------------

    def environment_cuts(self, source_id: str | None, target_id: str, amount: int, card_id: str | None,
                         damage_kind: DamageKind) -> int:
        """``amount`` as the environments would have it where damage is dealt: the rules alone have no environments, and
        it is what came."""
        return amount

    def environment_prevents(self, source_id: str | None, target_id: str) -> bool:
        """Whether the environments prevent this damage outright, asked before anything else has a say: the rules
        alone never do."""
        return False

    def environment_cut_told(self, target_id: str, before: int, after_cut: int, after_floor: int) -> None:
        """The line of what ``environment_cuts`` took off: the rules alone have nothing to say."""
        return None

    def environment_keeps(self, timing: str, event: Event, before: Any) -> Any:
        """What a skill's answer is kept at by the environments: the rules alone keep it at what the skill said."""
        return event.amount if timing == "before_damage" else event.value

    def _skill_target_most(self, skill: Skill, player_id: str) -> int:
        """How many seats a use of the skill names in all."""
        return max(1, skill.most_targets(self, player_id))

    def settle(self) -> AnyGenerator:
        """Do what was decided where nobody could be asked (``applies``)."""
        while self._pending:
            what, args = self._pending.pop(0)
            if what == "draw":
                yield from self.draw(args[0], 1, "破格")

    # -- asking --------------------------------------------------------------------------------------------------

    def ask(self, player_id: str, kind: str, title: str, message: str, options: tuple[ChoiceOption, ...], *,
            least: int = 1, most: int | None = None, context: dict[str, Any] | None = None,
            ai: dict[str, Any] | None = None) -> AnyGenerator:
        """Ask as the rules do (``_ask``), saying in the context what the choice is for (``ai``).  As many answers as
        ``most`` says -- one where nothing is said, as a question has one answer (``ask_cards`` and ``ask_seats``
        say how many cards or seats may be chosen)."""
        said = dict(context or {})
        if ai is not None:
            said["ai"] = ai
        # the first question of a skill the person's button opened, before anything is done of it (a skill not
        # written in 段 yet asks its choices one by one): 取消 is offered where the question has no way out, and the
        # skill is used from its answer on -- 取消 ends it there, nothing done and nothing counted (2026-12-21: until
        # that day a skill its button started could not be got out of, which the plan of the 段 set right)
        started = self._opened
        if started is not None and started.player_id == player_id and kind.partition(":")[0] == started.skill.id:
            way_out = self._standing() == started.mark
            if way_out and not any(option.category == "pass" for option in options):
                options, least = (ChoiceOption("pass", "取消", "pass"),) + tuple(options), 0
            answer = yield from self._ask(player_id, kind, title, message, tuple(options), min_choices=least,
                                          max_choices=most if most is not None else least, context=said)
            if self._opened is started:
                if way_out and answer == "pass":
                    raise Declined()
                self._commit()              # answered: the skill is used from here on, however the rest comes out
            return answer
        return (yield from self._ask(player_id, kind, title, message, tuple(options), min_choices=least,
                                     max_choices=most if most is not None else least, context=said))

    def ask_yes(self, skill: Skill, player_id: str, message: str, *, want: bool = True,
                context: dict[str, Any] | None = None, as_other: bool = False) -> AnyGenerator:
        """Whether the player uses the skill now: the prompt that carries the skill's own name, so that a page
        answers it by the skill's button.  ``want`` says what the computer thinks of it.  ``as_other``: the player
        is not the skill's owner (it chooses because of another's skill): the prompt is named so that no page takes
        it for one of its own skills.

        For a question and nothing more: where yes leads straight to what the skill does.  A trigger whose using it
        is one choice of the player's own -- a card to throw away, a seat, one of several things to do -- asks that
        choice and nothing before it (``optional`` of ``ask_cards``, ``ask_seats`` and ``ask_one``): choosing is
        using the skill and 取消 is not, one confirmation and not two (2026-12-20, the user's word: 先问是否发动、
        再问弃哪张牌 is one confirmation too many, as the 贯石斧 never asked)."""
        if not self._player(player_id).alive:
            return False
        answer = yield from self.ask(player_id, self.prompt_of(skill, player_id, as_other), skill.name, message, (
            ChoiceOption("yes", f"发动{skill.name}", "yes"), ChoiceOption("pass", "不发动", "pass")),
            context=context, ai={"want": want})
        return answer == "yes"

    def prompt_of(self, skill: Skill, player_id: str, as_other: bool = False, step: str = "") -> str:
        """What a prompt of a skill's is named for a player: the skill's name and the step where the player has the
        skill (a page answers it by the skill's button); ``ask:`` before it where the player has it not, so that no
        page takes the prompt for one of its own skills."""
        own = not as_other and skill.id in self.skills_of(player_id)
        return f"{'' if own else 'ask:'}{skill.id}{':' + step if step else ''}"

    @staticmethod
    def _hint(hint: dict[str, Any], want: bool | None, least: int = 1) -> dict[str, Any]:
        """The hint of a prompt with what the computer thinks of using the skill (``want``), said as ``use`` -- never as
        ``want``, which alone is a question -- and with ``count``, how many answers using it takes (the least as the
        prompt carries it; zero where the skill asked for none).  A computer that knows no ``use`` (the frozen one the
        page tests play their games by) still goes by ``pick`` and by that count, and chooses what it chose when the
        cost was a prompt of its own; one that knows it chooses nothing where ``use`` is False."""
        if want is None:
            return hint
        # ``count`` is the least as the prompt carries it -- zero where the skill asked for none (威吓's seats: the
        # computer named none while its yes stood before it, and names none now)
        return dict(hint, use=want, count=least)

    def cards_question(self, player_id: str, kind: str, title: str, message: str, cards: tuple[str, ...], *,
                       least: int = 1, most: int | None = None, category: str = "discard", pick: str = "least",
                       optional: bool = False, word: str = "不选择", context: dict[str, Any] | None = None,
                       want: bool | None = None, hint: bool = True) -> Question | None:
        """The question ``ask_cards`` asks, made before it is put: its options (the way out first where
        ``optional``), how many it takes and what the computer is told of it.  None where nothing is to be chosen
        -- no card, or fewer than it takes once the cards marked 切裂 are left out -- as ``ask_cards`` then chooses
        nothing.  ``hint`` False asks it as the engine's own questions are asked: no word of its own for the
        computer, which goes by the rule of the kind."""
        offered = tuple(cards)
        cards = tuple(card_id for card_id in offered if not self._is_cut(player_id, card_id))
        wanted = min(least, most if most is not None else least)
        if not cards or (len(cards) != len(offered) and len(cards) < wanted):
            return None
        most = min(most if most is not None else least, len(cards))
        options = tuple(ChoiceOption(f"{category}:{card_id}", self._card_label(card_id), category, card_id) for card_id in cards)
        if optional:
            options = (ChoiceOption("pass", word, "pass"),) + options
        return Question(kind, title, message, options, least=0 if optional and least <= 1 else min(least, most), most=most,
                        context=dict(context) if context else None,
                        ai=self._hint({"pick": pick, "categories": [category], "optional": optional}, want, min(least, most))
                        if hint else None)

    def ask_question(self, player_id: str, question: Question) -> AnyGenerator:
        """Put a question that was made apart (``cards_question``, ``seats_question``): as ``ask`` puts it."""
        return (yield from self.ask(player_id, question.kind, question.title, question.message, question.options,
                                    least=question.least, most=question.most, context=question.context, ai=question.ai))

    def ask_cards(self, player_id: str, kind: str, title: str, message: str, cards: tuple[str, ...], *, least: int = 1,
                  most: int | None = None, category: str = "discard", pick: str = "least", optional: bool = False,
                  word: str = "不选择", context: dict[str, Any] | None = None, want: bool | None = None) -> AnyGenerator:
        """Cards the player chooses from ``cards`` (their ids); few when the player is not there to choose.  The
        options carry the card, so a page shows them in its tray.  ``category`` is what is done with them (弃置,
        取得, ...), ``pick`` what the computer goes by: the cards of the least or the most worth.

        ``optional``: a way to choose nothing comes first (``word``).  With ``want`` it is the skill's whole
        question -- the cost is what is asked (``ask_yes``); the hint says it as ``use`` (``_hint``).  A seat or
        a card the skill acts on is asked the same way (the third batch of 2026-12-20: 战姿, 置羽, 加速, 变身, 替代,
        不屈, 变幻, 神剑, 威吓, 爆裂, 悲雷, 节拍, 聚宝, 磨砺, 下载, 豁命, 发光, 预知, 幻影), and one of several things by
        ``ask_one`` with ``optional``.

        How many: ``least`` to ``most``, and ``most`` not said is ``least`` -- a card asked for alone is chosen
        alone, as ``ask`` takes one answer where it says no more (2026-12-20).  ``optional`` for one card asks for
        none or one; for more than one it keeps its least: exactly that many, or the way to choose nothing (a lone
        option of the category ``pass`` is a whole answer whatever the least is -- the table and the engine take it),
        so that the key that confirms is dark for one card of two.  Until then nothing said meant every
        card offered: 弃置一张牌 let a player put down the whole hand and throw it away, in 59 of the 70 places a
        skill asks for cards.  The computer chose one by its hint, so no recorded game and no test showed it; it
        was seen in 剑刃, whose cost is the question (the user's word of that day).

        A card of the player's own marked 切裂 is not among them: it is kept while the holder lives and is not
        paid, thrown away or given.  Where taking it out leaves fewer than were needed, nothing is chosen (as
        where the player says no): the skill does not get its cards for fewer."""
        question = self.cards_question(player_id, kind, title, message, cards, least=least, most=most, category=category,
                                       pick=pick, optional=optional, word=word, context=context, want=want)
        if question is None:
            return ()
        answer = yield from self.ask_question(player_id, question)
        return question.answered(answer)

    def seats_question(self, kind: str, title: str, message: str, seats: tuple[str, ...], *, least: int = 1,
                       most: int = 1, pick: str = "enemy", optional: bool = False, word: str = "不选择",
                       context: dict[str, Any] | None = None, want: bool | None = None,
                       prefix: str = "target:", hint: bool = True) -> Question | None:
        """The question ``ask_seats`` asks, made before it is put; None where no seat is offered.  ``prefix``: what
        the options are named by (``target:``) -- another where two places of one 段 both name seats, whose options
        must not share an id (恶作's 借刀杀人: the wielder, then whom its 【杀】 is for).  ``hint`` False asks it
        as the engine's own questions are asked: no word of its own for the computer."""
        seats = tuple(seats)
        if not seats:
            return None
        options = tuple(ChoiceOption(f"{prefix}{seat}", self._hero_name(self._player(seat)), "target", seat) for seat in seats)
        if optional:
            options = (ChoiceOption("pass", word, "pass"),) + options
        return Question(kind, title, message, options, least=0 if optional and least <= 1 else min(least, len(seats)),
                        most=min(most, len(seats)), context=dict(context) if context else None,
                        ai=self._hint({"pick": pick, "optional": optional}, want, min(least, len(seats))) if hint else None)

    def ask_seats(self, player_id: str, kind: str, title: str, message: str, seats: tuple[str, ...], *, least: int = 1,
                  most: int = 1, pick: str = "enemy", optional: bool = False, word: str = "不选择",
                  context: dict[str, Any] | None = None, want: bool | None = None) -> AnyGenerator:
        """Seats the player chooses from ``seats`` (their ids); the options are seats, so a page answers by the
        plates.  ``pick``: enemy (who the player is least likely to be with), ally, self.  ``optional`` and ``want``
        as ``ask_cards`` says: the seats are the skill's whole question, and choosing none is not using it."""
        question = self.seats_question(kind, title, message, seats, least=least, most=most, pick=pick, optional=optional,
                                       word=word, context=context, want=want)
        if question is None:
            return ()
        answer = yield from self.ask_question(player_id, question)
        return question.answered(answer)

    def ask_one(self, player_id: str, kind: str, title: str, message: str,
                choices: tuple[tuple[str, str, str] | tuple[str, str, str, str], ...], *, pick: str = "first",
                optional: bool = False, word: str = "不发动", context: dict[str, Any] | None = None,
                want: bool | None = None) -> AnyGenerator:
        """One of several things to do (each an id, what the option says and its category, and at the fourth place
        what it says at length where the label is a keyword -- 背水); the first when the player is not there to
        choose.  What an option says is the option itself: the draft's ① and ② are not written on a button (2026-12-20,
        the user's word).

        ``optional`` (2026-12-20, the third batch of the cost being the question): the way to choose nothing
        (``word``) comes LAST and None comes back where it was taken -- the choices are then the skill's whole
        question, and ``want`` says what the computer thinks of using it, as ``ask_cards`` does.  Last and not first:
        a computer that goes by ``pick="first"`` takes the first of the choices as it did after its yes, and a page
        never draws that option (取消 is the way to decline, wherever it stands)."""
        if not choices:
            return None
        options = tuple(ChoiceOption(*choice[:3], None, choice[3]) if len(choice) == 4 else ChoiceOption(*choice[:3])
                        for choice in choices)
        if optional:
            options += (ChoiceOption("pass", word, "pass"),)
        answer = yield from self.ask(player_id, kind, title, message, options, least=0 if optional else 1, most=1,
                                     context=context, ai=self._hint({"pick": pick, "optional": optional}, want, 1))
        if answer in {choice[0] for choice in choices}:
            return answer
        return None if optional else choices[0][0]

    # -- doing ---------------------------------------------------------------------------------------------------

    def say(self, skill: Skill, player_id: str, rest: str, cards: tuple[str, ...] = (), *,
            private: bool = False) -> None:
        """The line of a skill being used: whose, the skill's name, and what else there is to say.  ``private``: said
        to the hero alone (what it says is of a card others do not know)."""
        self._query_said.add((skill.id, player_id))    # the gate names only the skills that said nothing (PENDING 142)
        self._append_log(f"{self._hero_name(self._player(player_id))}发动{skill.name}，{rest}。", cards=cards,
                         private_to=(player_id,) if private else ())

    def note(self, text: str) -> None:
        """A line of the rules that is no skill's and no card's (what the players are told)."""
        self._append_log(text)

    def draw(self, player_id: str, count: int, reason: str) -> AnyGenerator:
        """The player draws to its hand; the cards are returned (fewer, or none, where the game ended).  The skills
        hear that cards were obtained."""
        player = self._player(player_id)
        drawn = self._draw_cards(count, reason)
        if not drawn:
            return []
        for card_id in drawn:
            self._move(card_id, player.hand_zone_id, owner_id=player_id, controller_id=player_id, visibility=Visibility.OWNER_ONLY)
        self._append_log(f"{self._hero_name(player)}摸{len(drawn)}张牌。", private_to=(player_id,))
        yield from self.fire("cards_obtained", only=player_id, cards=tuple(drawn), how="skill")
        return drawn

    def obtain(self, player_id: str, card_ids: str | tuple[str, ...], how: str | None = None) -> AnyGenerator:
        """Cards go to the player's hand from wherever they are; the one who had them loses them (as obtained, where
        another player takes them), and both hear of it."""
        ids = (card_ids,) if isinstance(card_ids, str) else tuple(card_ids)
        player = self._player(player_id)
        for card_id in ids:
            if card_id not in self.state.cards or card_id in self._zone(player.hand_zone_id).card_ids:
                continue
            yield from self._move_with_loss_triggers(card_id, player.hand_zone_id, owner_id=player_id, controller_id=player_id,
                                                     visibility=Visibility.OWNER_ONLY, how=how)
        return len(ids)

    def discard(self, card_ids: str | tuple[str, ...], reason: str = "") -> AnyGenerator:
        """Cards are discarded from wherever they are; whoever had them loses them.  Every card that goes is named in
        the log, by whose it was (2026-12-13, the user's seventh list: a discarded card is public, hidden no more) --
        one line for each who lost cards; a card a skill took before it was thrown away (拾荒) is not named."""
        ids = (card_ids,) if isinstance(card_ids, str) else tuple(card_ids)
        lost = []
        for card_id in ids:
            card = self.state.cards.get(card_id)
            lost.append((card.owner_id if card is not None else None, card_id))
            yield from self._discard_with_loss_triggers(card_id)
        by_owner: dict[str | None, list[str]] = {}
        for owner, card_id in lost:
            card = self.state.cards.get(card_id)
            if card is None or card.zone_id != "discard_pile":
                continue                    # not thrown away in the end: it is not named
            by_owner.setdefault(owner, []).append(card_id)
        for owner, thrown in by_owner.items():
            who = f"{self._hero_name(self._player(owner))}" if owner else "有人"
            self._append_log(f"{who}弃置：{'、'.join('【' + self._definition(item).name + '】' for item in thrown)}。", cards=tuple(thrown))
        return len(ids)

    def discard_of(self, player_id: str, card_ids: str | tuple[str, ...], skill: Skill | None = None) -> AnyGenerator:
        """Cards of the player's own areas are discarded (what a skill costs); said so, and the skills hear of it.
        A skill's own line names the cards (as it always has); where no skill is named, the discard's line does."""
        ids = (card_ids,) if isinstance(card_ids, str) else tuple(card_ids)
        ids = tuple(card_id for card_id in ids if card_id in self.state.cards)
        if not ids:
            return ()
        if skill is not None:
            for card_id in ids:
                yield from self._discard_with_loss_triggers(card_id)
            self.say(skill, player_id, "弃置" + "、".join(f"【{self._definition(card_id).name}】" for card_id in ids), cards=ids)
        else:
            yield from self.discard(ids)
        return ids

    def lose_hp(self, player_id: str, count: int, reason: str = "") -> AnyGenerator:
        """The player loses vigour: not damage, so nothing that is asked of a damage is asked.  It may be dying after."""
        player = self._player(player_id)
        if not player.alive or count <= 0:
            return False
        player.hp -= count
        self._append_log(f"{self._hero_name(player)}失去{count}点体力（当前{player.hp}）。")
        yield from self._present_action("damage", player_id, target_ids=(player_id,), label=f"−{count}")
        if player.hp <= 0:
            rescued = yield from self._rescue(player_id)
            if not rescued:
                yield from self._player_dies(player_id, None)
            return False
        return True

    def heal(self, player_id: str, amount: int, *, reason: str | None = None,
             source_id: str | None = None) -> AnyGenerator:
        """The player recovers vigour, as a 桃 does; the skills hear of it (by the point recovered).
        ``reason``: what heals (``tao``: a 桃 of the hand or a rescue with one -- the skills gate on it).
        ``source_id``: who brought the heal (a 桃's user; the skills gate on that too)."""
        before = self._player(player_id).hp
        said = dict(player=player_id, amount=amount, reason=reason, source=source_id)
        amount = max(0, int(self.modify("heal_amount", amount, **said)))
        self._recover(player_id, amount)
        gained = self._player(player_id).hp - before
        for _ in range(gained):
            yield from self.fire("recovered", player=player_id)
        return gained

    def damage(self, source_id: str | None, target_id: str, amount: int, *, card_id: str | None = None,
               kind: DamageKind = DamageKind.SKILL, nature: str | None = None, skill: Skill | None = None) -> AnyGenerator:
        """Damage is dealt as a skill deals it: the same rules as any damage, and the skills hear of it.  ``source_id``
        None: nobody's damage."""
        yield from self._damage(source_id, target_id, amount, card_id, damage_kind=kind, nature=nature,
                                skill=skill.id if skill is not None else None)
        return self._player(target_id).alive

    def judge(self, player_id: str, reason: str) -> AnyGenerator:
        """A judgement for the player; the card that came up (None where the game ended before)."""
        return (yield from self._judge(player_id, reason))

    def reduce_max_hp(self, player_id: str, count: int = 1) -> None:
        """The player's most vigour is lower by ``count``, and its vigour with it where it was above."""
        player = self._player(player_id)
        player.max_hp = max(1, player.max_hp - count)
        player.hp = min(player.hp, player.max_hp)
        self._append_log(f"{self._hero_name(player)}减{count}点体力上限（当前{player.hp}/{player.max_hp}）。")

    def spare_kill(self, player_id: str) -> None:
        """The 杀 the player just used in its play phase does not take the phase's one (剑刃's ②).  The count has
        run by the time the skills hear of the card, so this takes its cost back -- below zero too, where the
        phase's 杀 was spent already (the draft: 次数用尽亦可)."""
        self._kill_uses[player_id] = self._kill_uses.get(player_id, 0) - 1
        self._played_kill_this_turn.discard(player_id)

    def grow_max_hp(self, player_id: str, count: int = 1) -> None:
        """The player's most vigour is higher by ``count`` (牵绊's awakening), the vigour itself unchanged."""
        player = self._player(player_id)
        player.max_hp += count
        self._append_log(f"{self._hero_name(player)}加{count}点体力上限（当前{player.hp}/{player.max_hp}）。")

    def extra_turn(self, player_id: str) -> None:
        """The player takes a turn after the one going on, before the next player's."""
        if self._player(player_id).alive:
            self._extra_turns.append(player_id)

    def extra_play_phase(self, player_id: str) -> None:
        """The player has a play phase more: after the one going on (轻身), or, queued at the turn's start
        (换挡), before the judgement -- the draft's 准备阶段 is the turn's beginning.  2026-12-18, the user's
        word: a queue made at the preparation was silently dropped (the guard read PLAY only) and 换挡's extra
        play never came; the engine consumes it before the judgement now."""
        if (self._player(player_id).alive
                and self.state.phase in (GamePhase.PLAY, GamePhase.PREPARATION)):
            self._extra_plays[player_id] = self._extra_plays.get(player_id, 0) + 1

    def end_turn_now(self) -> None:
        """The turn going on ends where it is: the phases left are skipped, the end of the turn's skills too."""
        self._turn_ending = True

    def own(self, player_id: str, card_id: str) -> bool:
        """Whether the card is in the player's hand or equipment area."""
        player = self._player(player_id)
        return card_id in self._zone(player.hand_zone_id).card_ids or card_id in self._zone(player.equipment_zone_id).card_ids

    def areas(self, player_id: str, *, hand: bool = True, equipment: bool = True, judgement: bool = False) -> tuple[str, ...]:
        """The cards of the player's areas, the hand's first -- but a card marked 切裂 (it stays with its holder
        and is offered nowhere: as ``hand`` and ``equipment`` say)."""
        player = self._player(player_id)
        cards = self._free_hand(player_id) if hand else ()
        if equipment:
            cards += self._free_equipment(player_id)
        if judgement:
            cards += tuple(self._zone(player.judgment_zone_id).card_ids)
        return cards

    def color(self, card_id: str | None) -> str | None:
        return self._color(card_id)

    def weapon(self, player_id: str) -> str | None:
        """The kind of the player's weapon, or None (a weapon marked 切裂 is none: it does nothing)."""
        return next((self._definition(card_id).kind_id for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids
                     if CARD_KIND_BY_ID[self._definition(card_id).kind_id].subtype == "weapon"
                     and not self.is_cut(player_id, card_id)), None)

    # -- active skills in the play phase ---------------------------------------------------------------------------

    def skill_actions(self, player_id: str, *, person: bool = False) -> tuple[GameAction, ...]:
        """What the skills of the player offer in the play phase: one action for each that may be started now.  An
        action takes no card: the skill asks for it itself once started.  A skill that names a seat when it is
        started offers one action for each seat (the computer weighs whom, and the person names it in the play
        phase) -- unless the skill opens by a 段 (``Skill.opens``) and it is the person's list: the button alone is
        offered then, and the 段 asks for the card and the seats in the order the skill's text puts them
        (2026-12-21, the user's word)."""
        if self._skills_dirty:
            self._refresh_listeners()
        actions = []
        for skill_id in self.skills_of(player_id):
            skill = SKILLS.get(skill_id)
            if skill is None or not active(skill) or not self.may_use(player_id, skill):
                continue
            seats = skill.targets(self, player_id)
            if seats is None or (person and skill.opens and seats):
                actions.append(self._action(f"skill:{skill.id}", skill.label, ActionIntent(player_id, skill_id=skill.id)))
            elif seats:
                # the skill names a seat when it is started: an action for each (the computer weighs whom)
                actions.extend(self._action(f"skill:{skill.id}:{seat}", f"{skill.label}→{self._hero_name(self._player(seat))}",
                                            ActionIntent(player_id, skill_id=skill.id, target_ids=(seat,))) for seat in seats)
        return tuple(actions)

    def skill_named(self, skill_id: str | None) -> Skill | None:
        """The skill the rules know by ``skill_id``, where it is one that has a handler (None for the hero-skill ids
        the old rules write and for anything else)."""
        return SKILLS.get(skill_id) if isinstance(skill_id, str) else None

    def skill_action_legal(self, skill: Skill, player_id: str) -> bool:
        return (active(skill) and player_id == self.state.current_player_id and self.state.phase is GamePhase.PLAY
                and self._player(player_id).alive and not self.finished and self.may_use(player_id, skill))

    def skill_intent_ok(self, skill: Skill, intent: ActionIntent) -> bool:
        """Whether what the action names is what the skill takes: no card, and the seats it names -- one, or as
        many as the skill takes in all where the answer named them (2026-12-17, the user's word: the seats are
        named from the first click) --; or, for the person where 段 are asked, no seat at all where the skill
        names one when it is started (the button opens it and its 段 asks)."""
        if intent.card_id is not None or intent.cost_card_ids:
            return False
        seats = skill.targets(self, intent.actor_id)
        if seats is None:
            return not intent.target_ids
        if not intent.target_ids:
            # the person's button alone opens a skill that opens by a 段: the 段 asks for the seats.  Seats named
            # with it all the same stand, as they do for a computer (the table's ``computer_answer``, where the
            # seat is played for the person)
            return skill.opens and self._opens_for(intent.actor_id) and bool(seats)
        if not seats or len(set(intent.target_ids)) != len(intent.target_ids):
            return False
        if not (1 <= len(intent.target_ids) <= self._skill_target_most(skill, intent.actor_id)):
            return False               # 黏黏网 keeps a skill to one seat under it (万象天境)
        return all(seat in seats for seat in intent.target_ids)

    def run_skill(self, skill: Skill, player_id: str, target_id: str | None = None,
                  target_ids: tuple[str, ...] | None = None, intent: ActionIntent | None = None) -> AnyGenerator:
        """An active skill is started: it counts where it is limited to, and does what it does.  ``target_ids``:
        the seats the answer named (2026-12-17, the user's word) -- more than one goes through ``use_seats``.

        ``intent`` is given by the engine where the person's button started the skill (not the computer playing
        the person's seat): the use is not counted and the skill is not among the public actions until it is
        answered its first question, its first 段 is confirmed, or it does something without asking -- 取消
        before any of these and the skill was not used (2026-12-21: the rule of a 段 -- before 确定 nothing is
        done --, and a use is not spent on a skill that was got out of).  Returns whether it was used."""
        ids = tuple(target_ids) if target_ids else ()
        scopes = tuple({self.scope_of(skill)} - {""})
        opened = intent is not None and self._opens_for(player_id)
        outer, self._opened = self._opened, None
        if opened:
            self._opened = Started(skill, player_id, scopes, intent, self._standing())
        else:
            self.count_use(player_id, skill.id, *scopes)
            if intent is not None:
                self._record_public_action(intent)
        # the person's seat answered by the computer (托管, the recorded games): its questions as a computer's,
        # the 段 not put to a person who is not answering (``ask_segment``)
        by_computer = not opened and self._opens_for(player_id)
        outer_by, self._by_computer = self._by_computer, by_computer
        used = not opened
        self._skill_owners.append(player_id)
        try:
            if len(ids) > 1:
                yield from run_skill_method(skill.use_seats(self, player_id, ids))
            else:
                yield from run_skill_method(skill.use(self, player_id, target_id))
        except Declined:
            pass
        finally:
            self._skill_owners.pop()
            self._by_computer = outer_by
            started, self._opened = self._opened, outer
            if started is not None:
                if self._standing() != started.mark:        # it did something without being asked anything
                    self._count_started(started)
                    used = True
            elif opened:
                used = True                                 # counted along the way: its first question answered, its first 段 confirmed
        return used

    def _opens_for(self, player_id: str) -> bool:
        """Whether the seat is the person's and 段 are asked of it (``GameEngine.segments``): a button opens a
        skill, and nothing is done of it before 确定."""
        return self.segments and self._player(player_id).control is ControlType.HUMAN

    def opens_for(self, player_id: str) -> bool:
        """Whether the person is answering this seat itself, so its 段 may be asked whole: the seat is the
        person's with 段 on (``_opens_for``) and the answer is not the computer's for it (托管, the recorded
        games -- ``_by_computer``, which ``run_skill`` sets for its own skills).  A skill asked at a timing is
        not inside ``run_skill``, so it asks this itself where its two questions are not one 段's places for a
        computer: what the computer answers stays the questions it always was asked, in the order it always was
        asked them (2026-12-22, the third step of the 分水岭)."""
        return self._opens_for(player_id) and not self._by_computer

    def _commit(self, targets: tuple[str, ...] = ()) -> None:
        """The skill the person's button opened is used from here on: it counts, and it is among the public
        actions -- naming the seats its 段 chose, as the button of a computer names them."""
        started, self._opened = self._opened, None
        if started is not None:
            self._count_started(started, targets)

    def _count_started(self, started: Started, targets: tuple[str, ...] = ()) -> None:
        self.count_use(started.player_id, started.skill.id, *started.scopes)
        self._record_public_action(replace(started.intent, target_ids=targets, named_targets=True) if targets else started.intent)

    def _standing(self) -> tuple:
        """What a skill changes when it does something: what is kept of every seat (what it used, what is true of
        it), its vigour, where every card lies, and how many lines were said.  Compared with an earlier one it
        says whether anything was done."""
        state = self.state
        return (tuple((player.player_id, copy.deepcopy(player.flags), player.hp, player.max_hp, player.alive) for player in state.players),
                tuple((card_id, card.zone_id) for card_id, card in sorted(state.cards.items())),
                len(self.logs))

    # -- asking by 段 ------------------------------------------------------------------------------------------

    def ask_segment(self, skill: Skill, player_id: str, *slots: Slot, seats: tuple[str, ...] = (),
                    cancel: bool = True) -> AnyGenerator:
        """One 段 of an active skill: what was chosen in each of its places, in their order, as what the place's
        question gives back (the cards, the seats; nothing where nothing was chosen there) -- ``engine/segments.py``
        says what a 段 is and how a skill writes its places.

        For the person the whole 段 is one question, and 取消 comes back as ``Declined``, which ends the skill's
        method where it stands.  ``cancel=False`` asks a 段 that nothing can be got out of -- the skill has already
        run what came before (迟钝's draw, the settlement of a used card): 取消 is not among what is offered, and
        what comes back fills every place the way taken runs through.  For a computer seat -- and wherever the
        button named the seats (``seats``, a computer's way) -- each place is asked as the skill asked it before
        there were 段: the same questions in the same order.  The person's seat answered by the computer (托管, the
        recorded games) is asked the same way: the 段 is put to the person who is answering, not to the one whose
        answers come from the computer."""
        if seats or not self._opens_for(player_id) or self._by_computer:
            return (yield from self._asked_one_by_one(player_id, slots, tuple(seats)))
        return (yield from self._asked_whole(skill.name, player_id, slots, cancel=cancel))

    def ask_segment_of(self, title: str, player_id: str, *slots: Slot, cancel: bool = True,
                       context: dict[str, Any] | None = None) -> AnyGenerator:
        """One 段 asked where no skill stands behind it -- the settlement of a used card (过河拆桥: which area,
        then which of its cards): as ``ask_segment``, with the title given (the card's name) instead of a skill's.
        ``context`` rides on the request beside the 段's places (the seat the areas are of, which a page's tray
        reads); it says nothing to the rules."""
        if not self._opens_for(player_id) or self._by_computer:
            return (yield from self._asked_one_by_one(player_id, slots, ()))
        return (yield from self._asked_whole(title, player_id, slots, cancel=cancel, context=context))

    def _asked_one_by_one(self, player_id: str, slots: tuple[Slot, ...], seats: tuple[str, ...]) -> AnyGenerator:
        """The places of a 段 asked one after the other, as a computer seat is asked them.  Where the button named
        seats they stand for the place that ``holds`` them, all of them; where it named the first alone and more
        may be named, the rest of the place is asked as the place's ``more`` says.  A place whose question has no
        options on the way taken (a price of 翻面 that asks for no card, 净化's 不再选择) is not asked: nothing
        comes back for it."""
        found: list[tuple[Any, ...]] = []
        for slot in slots:
            if seats and slot.holds:
                taken = tuple(seats)
                if slot.more is not None and len(taken) == 1:
                    question = slot.question(self, player_id, tuple(found), seats, one_by_one=True)
                    if question is not None and len(taken) < question.most:
                        rest = tuple(seat for seat in (slot.offered(tuple(found), seats) or ()) if seat not in taken)
                        more = self.seats_question(slot.more[0], slot.title, slot.more[1], rest, least=0,
                                                   most=question.most - len(taken), pick=slot.pick, optional=slot.more[2])
                        if more is not None:
                            answer = yield from self.ask_question(player_id, more)
                            taken += more.answered(answer)
                found.append(taken)
                continue
            question = slot.question(self, player_id, tuple(found), seats, one_by_one=True)
            if question is None or not question.options:
                found.append(())
                continue
            answer = yield from self.ask_question(player_id, question)
            found.append(question.answered(answer))
        return tuple(found)

    def _asked_whole(self, title: str, player_id: str, slots: tuple[Slot, ...], *, cancel: bool = True,
                     context: dict[str, Any] | None = None) -> AnyGenerator:
        """The 段 as the person is asked it: one question, 取消 included where the 段 can be got out of
        (``engine/segments.lay`` says what it tells).  Nothing is done until it is answered.  ``title`` is what
        the request is of (the skill's name, or the card's where no skill stands behind it); ``context`` rides on
        the request beside the 段's places."""
        if not self._player(player_id).alive:
            return tuple(() for _ in slots)
        kept = len(self._pending), len(self.logs)
        try:
            laid = lay(self, player_id, slots, cancel=cancel)
        finally:
            # what the rules were asked while finding out what each place offers after each choice is not kept:
            # 破格 draws a card each time its question is put (PENDING 73), and a card is not earned by lighting
            # a page
            del self._pending[kept[0]:]
            del self.logs[kept[1]:]
        if laid is None:
            return tuple(() for _ in slots)
        told = laid.told
        request = DecisionRequest(told[0]["kind"], player_id, title, told[0]["message"], laid.options,
                                  min_choices=0 if cancel else 1,
                                  max_choices=sum(place["most"] for place in told),
                                  context=(("segment", told), *[(key, value) for key, value in (context or {}).items()]))
        self._segment = (player_id, slots)
        try:
            answer = yield request
        finally:
            self._segment = None
        if answer == "pass":
            raise Declined()
        # one answer comes back as the id alone (``answer_prompt`` sends it so): the places are read from the ids
        # as a whole, never from a string of them
        places = segment_split((answer,) if isinstance(answer, str) else answer, told)
        values = laid.values(places)
        # a place the 段 skips on the way the answer went has no entry of its own in ``told``: what each place of
        # the skill's 段 chose is read by the place's own index (``at``, what ``lay`` wrote)
        self._commit(tuple(seat for place, value in zip(told, values, strict=True) if slots[place["at"]].sort == SEATS
                           for seat in value))
        return values

    def segment_choice(self) -> tuple[str, ...]:
        """What the computer answers in the 段 the person's seat was asked (the seat is played for the person):
        each place of it as a computer seat is asked it, one after the other -- the ids, as an answer names them.
        A place whose one-by-one question carries an option of declining (``Slot.one``'s ``out``) and was answered
        by it comes back as 取消: the whole 段 not used, what the person's own key would have sent."""
        player_id, slots = self._segment
        view = self.observation_for(player_id)
        asked = self._asked_one_by_one(player_id, slots, ())
        # asked as a computer seat would be, while the skill stands as opened as it was: nothing is committed and
        # nothing declined here -- the person's own answer to the 段 says that (``_asked_whole``)
        opened, self._opened = self._opened, None
        ids: list[str] = []
        answer: Any = None
        found: tuple[tuple[Any, ...], ...] = ()
        try:
            while True:
                try:
                    request = asked.send(answer)
                except StopIteration as done:
                    found = done.value or ()
                    break
                answer = self._choose_ai_option(view, request)
                ids.extend((answer,) if isinstance(answer, str) else answer)
        finally:
            self._opened = opened
        if any(slot.out is not None and value and value[0] == slot.out[0] for slot, value in zip(slots, found)):
            return ("pass",)
        return tuple(ids)

    # -- answering for another card with a skill -------------------------------------------------------------------

    def response_offers(self, player_id: str, kind: str) -> tuple[tuple[Skill, str, str], ...]:
        """What the skills of the player let it answer with for a ``kind`` of card: the skill, a card of its areas
        and what the option says."""
        if self._skills_dirty:
            self._refresh_listeners()
        if player_id not in self._responders:
            return ()
        found = []
        for skill_id in self.skills_of(player_id):
            skill = SKILLS.get(skill_id)
            if skill is None or type(skill).as_response is Skill.as_response:
                continue
            for card_id, words in skill.as_response(self, player_id, kind):
                if card_id in self.state.cards and self.is_cut(player_id, card_id):
                    continue            # marked 切裂 (利刃): it is not played
                found.append((skill, card_id, f"{skill.name}：{words}"))
        return tuple(found)

    def response_options(self, player_id: str, kind: str) -> tuple[ChoiceOption, ...]:
        """The options by which a skill answers: of the kind's category, so that a page offers them where it offers
        the cards; the option carries the card where one stands for the answer (a page shows it in its tray)."""
        return tuple(ChoiceOption(f"{skill.id}:{card_id}", words, RESPONSES[kind],
                                  card_id if card_id in self.state.cards else None)
                     for skill, card_id, words in self.response_offers(player_id, kind))

    def skill_response(self, answer: str) -> tuple[Skill, str] | None:
        """The skill and the card an answer names, where it is one a skill offered."""
        if not isinstance(answer, str) or ":" not in answer:
            return None
        skill = SKILLS.get(answer.split(":", 1)[0])
        if skill is None or type(skill).as_response is Skill.as_response:
            return None
        return skill, answer.split(":", 1)[1]

    # -- using cards as others -------------------------------------------------------------------------------------

    def use_as(self, player_id: str, kind_id: str, materials: str | tuple[str, ...], targets: tuple[str, ...] = (), *,
               skill: Skill | None = None, response: bool = False, said: bool = True,
               nature: str | None = None, counted: bool = True) -> AnyGenerator:
        """The player uses -- or, answering, plays -- ``materials`` as a card of the kind ``kind_id``: they go where
        a card used goes and the card does what it does for whoever used it, as a card of the hand would.
        ``targets``: whom it names, in turn order where it names several; no materials: a card is only deemed used
        (视为使用).  ``skill``: whose doing it is (the skills are asked of it as that).  ``said``: the line names the
        skill -- not where another player is made to use a card by it (大喊's revenge, 恶作's).  ``nature``: the nature of the damage a
        deemed 杀 deals (a deemed use has no card to take it from, and the skills of its user are not asked of it --
        the use being their own doing, they do not hear of it), and of a 杀 made of a card where the skill names
        it (雷击's thunder; nothing said: the card's own).  ``counted``: whether the use counts toward the
        once-per-phase limit of its kind; a 杀 whose text says 不计次数 is ``False`` -- of a 杀 made of a card too
        (until 2026-12-24 the two reached the settlement of a deemed use alone: 升拳's 杀 took the phase's one
        while its text and ``docs/SKILLS.md`` said it did not).  Returns whether it took effect."""
        ids = (materials,) if isinstance(materials, str) else tuple(materials)
        if not ids and response:
            return False
        player = self._player(player_id)
        for card_id in ids:
            if self.own(player_id, card_id):
                yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=player_id, controller_id=player_id,
                                                         visibility=Visibility.PUBLIC)
        if self.finished:
            for card_id in ids:
                if card_id in self._zone("resolving").card_ids:
                    self._discard_card(card_id)
            return False
        name = CARD_KIND_BY_ID[kind_id].name
        by = skill.id if skill is not None else None
        self._used_any.add(player_id)
        named = f"发动{skill.name}，" if skill is not None and said else ""
        if response:
            self._append_log(f"{self._hero_name(player)}{named}打出【{name}】。", cards=ids[:1])
            yield from self._present_action("response", player_id, card_ids=ids,
                                            label=f"{self._hero_name(player)}打出【{name}】", effective_name=name)
            yield from self.fire("card_committed", player=player_id, kind=kind_id, cards=tuple(ids), targets=(),
                                 how="respond", by=by)
        elif not ids:
            self._append_log(f"{self._hero_name(player)}{named}视为使用【{name}】"
                             f"{'对' + '、'.join(self._hero_name(self._player(seat)) for seat in targets) if targets else ''}。")
            yield from self._use_resolving_card(player, None, (), tuple(targets), display_kind=kind_id, by=by,
                                                nature=nature, counted=counted)
        else:
            self._append_log(f"{self._hero_name(player)}{named}使用【{name}】。", cards=ids[:1])
            yield from self._present_action("play", player_id, card_ids=ids, target_ids=tuple(targets),
                                            label=f"{self._hero_name(player)}使用【{name}】", effective_name=name)
            yield from self._use_resolving_card(player, ids[0], tuple(ids), tuple(targets), display_kind=kind_id, by=by,
                                                card_color_override=self._combined_card_color(ids) if len(ids) > 1 else None,
                                                virtual_card=len(ids) > 1, nature=nature, counted=counted)
        if self.finished:
            for card_id in ids:
                if card_id in self._zone("resolving").card_ids:
                    self._discard_card(card_id)
            return False
        for card_id in ids:
            if card_id in self._zone("resolving").card_ids:
                self._discard_card(card_id)
        return True

    def use_card(self, player_id: str, card_id: str, targets: tuple[str, ...] = (), *, skill: Skill | None = None,
                 as_kind: str | None = None, response: bool = False, said: bool = True) -> AnyGenerator:
        """The player uses -- or, answering, plays -- the card ``card_id``, from wherever it lies, as what it is or
        as a card of the kind ``as_kind``.  Returns whether it took effect."""
        if card_id not in self.state.cards:
            return False
        player = self._player(player_id)
        kind_id = as_kind or self.card_kind(card_id)
        if self.state.cards[card_id].zone_id != "resolving":
            yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=player_id, controller_id=player_id,
                                                     visibility=Visibility.PUBLIC)
        return (yield from self.use_as(player_id, kind_id, (card_id,), targets, skill=skill, response=response, said=said))

    def re_resolve(self, kind_id: str, source_id: str, target_id: str, *, cards: tuple[str, ...] = (),
                   skill: Skill | None = None) -> AnyGenerator:
        """The card of the kind ``kind_id`` is settled once more against the one ``target_id`` (节拍's extra
        settlement, 2026-12-15, stage 4): the slice a settlement gives one target goes again -- a 杀's dodge and
        damage (of every kind of 杀: a 火杀 or a 雷杀 as the fire or the thunder it is, 2026-12-24), a 决斗's answer, a 过河拆桥 or a 顺手牵羊 against the one, one seat's slice of a 南蛮入侵 or a
        万箭齐发, since 2026-12-17 a 桃's heal to its user (the user's word: the 桃 heals twice), and since 2026-12-24 a
        火攻 against the one (PENDING 125), and a 铁索连环, whose seat the extra settlement unties (2026-12-24,
        the user's word: 发动).  ``cards``:
        the cards the first settlement used (the 杀 that is settled again says so).  The card itself lies wherever
        its first settlement left it; nothing is committed again -- the skills hear of the settlement's moments
        (card_targeted, card_dodged, the damage) as they would of the card's own."""
        card_id = cards[0] if cards else None
        by = skill.id if skill is not None else None
        self._append_log(f"【{CARD_KIND_BY_ID[kind_id].name}】对{self._hero_name(self._player(target_id))}额外结算一次。",
                         cards=(card_id,) if card_id else ())
        if kind_id == "sha" or is_kill_kind(kind_id):
            # a 火杀 or a 雷杀 is settled again as the fire or the thunder it is (2026-12-24, PENDING 125)
            yield from self._resolve_kill(source_id, target_id, card_id, active_play=False, by=by,
                                          nature=KILL_NATURE.get(kind_id))
        elif kind_id == "duel":
            yield from self._resolve_duel(source_id, target_id, card_id)
        elif kind_id == "dismantle":
            yield from self._resolve_dismantle(source_id, target_id, None, card_id)
        elif kind_id == "steal":
            yield from self._resolve_steal(source_id, target_id, None, card_id)
        elif kind_id == "barbarians":
            yield from self._barbarians_on(source_id, target_id, card_id, by=by)
        elif kind_id == "arrows":
            yield from self._arrows_on(source_id, target_id, card_id, by=by)
        elif kind_id == "tao":
            yield from self.heal(source_id, 1, reason="tao", source_id=source_id)
        elif kind_id == "fire_attack":
            yield from self._resolve_fire_attack(source_id, target_id, card_id)     # the seat shows a card once more
        elif kind_id == "iron_chain":
            # settled once more, the chain unties the one it tied (2026-12-24, the user's word: 发动)
            on = not self.in_state(target_id, "chained")
            self.set_state(target_id, "chained", on)
            self._append_log(f"{self._hero_name(self._player(target_id))}{'横置' if on else '重置'}武将牌，"
                             f"{'进入' if on else '脱离'}连环状态。")


def run_skill_method(work: Any) -> AnyGenerator:
    """What a skill's method gave: run where it is a rule of the engine (a generator), nothing where the skill
    answered at once (a method that only returns)."""
    if work is not None and hasattr(work, "__next__"):
        return (yield from work)
    return work

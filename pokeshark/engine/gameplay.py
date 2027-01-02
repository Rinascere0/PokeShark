"""Turn engine for the formal 25-hero ruleset (the 108 cards as they were taken over, the 军争 52 since 2026-12-23) and
Stage 1 fixtures."""

from __future__ import annotations

from dataclasses import dataclass, field
from collections import deque
from itertools import combinations
from collections.abc import Mapping
from typing import Any, Generator

from pokeshark.engine.actions import ActionIntent, ChoiceOption, DecisionRequest, GameAction
from pokeshark.engine.environment import LOCAL_KINDS, LOCAL, SINGLE_TRICKS, SUBSTITUTE, TRICKS_OF_THE_PACK, EnvironmentRules
from pokeshark.engine.ai import SimpleAI
from pokeshark.engine.kinds import DamageKind, KillReason
from pokeshark.engine.observation import ObservationView, PublicActionRecord, make_observation
from pokeshark.engine.segments import NotAnAnswer, Slot, segment_split
from pokeshark.engine.skills import CARD_OF_DAMAGE, NATURES, SKILLS, Skill, SkillRules, run_skill_method
from pokeshark.engine.state import (
    ControlType, EventFrame, GamePhase, GameState, PlayerState, Visibility,
    ZoneKind, assert_card_zone_invariant, pile_zones,
)
from pokeshark.data.cards import (CARD_BY_ID, CARD_DEFINITIONS, CARD_KIND_BY_ID, CardCategory, Suit,
                                  is_kill_kind, KILL_NATURE)
from pokeshark.data.heroes import Faction, Gender, HERO_BY_ID
from pokeshark.data.modes import Identity, MODE_BY_ID
from pokeshark.data.words import damage_kind_label, kill_reason_label


@dataclass(frozen=True, slots=True)
class EventLog:
    turn_number: int
    text: str
    private_to: tuple[str, ...] = ()
    # The cards the line names in brackets, in that order (【杀】 in "张飞使用【杀】。"), that a page may write their suit
    # and rank beside the name; empty where the line speaks of no card in particular.  Added on 2026-12-11, after the
    # corpus was recorded: it says of a game nothing the text beside it does not, so the corpus's digest never holds it
    # (``digest="never"``) and every recorded game keeps the digest it had.
    cards: tuple[str, ...] = field(default=(), metadata={"digest": "never"})


@dataclass(frozen=True, slots=True)
class AIExecutionIssue:
    player_id: str
    turn_number: int
    stage: str
    selected: tuple[str, ...]
    reason: str


_NO_ANSWER = object()
_DISPLAY_PAUSE = object()
SHAPED_PROMPTS = frozenset({"axe_payment", "ganglie", "environment_aqua_ring"})
"""The prompts answered by the way out ALONE or by exactly two different cards, whatever the least says (the 贯石斧
and the 刚烈; 水流环 since 2027-01-03): the shape of an answer is looked at by name here, for the person's and for
the computer's alike."""


@dataclass(frozen=True, slots=True)
class PresentationEvent:
    """Public, already committed action evidence for the optional display layer."""

    serial: int
    kind: str
    actor_id: str | None
    card_ids: tuple[str, ...] = ()
    target_ids: tuple[str, ...] = ()
    label: str = ""
    effective_name: str | None = None
    reference_card_id: str | None = None
    origin_actor_id: str | None = None
    about: tuple[str, ...] = ()
    """The seats the action is ABOUT, beside its targets: the seat a 无懈可击's battle is about, and the two
    seats of a 决斗 that is being resolved -- what a page that came in the middle of it cannot know but from
    this (PENDING 159, 176)."""



SUIT_SIGNS = {Suit.SPADES: "黑桃♠", Suit.HEARTS: "红桃♥", Suit.DIAMONDS: "方块♦", Suit.CLUBS: "梅花♣"}
"""The word and sign of a suit, for prompts that must name one (火攻, 2026-12-23)."""


class GameEngine(EnvironmentRules, SkillRules):
    """Authoritative mutable game state; the UI and AI only submit intents.

    What it has for the skills of the wild kingdom (``engine/skills/rules.py``) is mixed in: at each place where the
    rules come to a moment a skill may act at, the engine calls the skills (``fire``) and asks them about the facts
    (``modify``, ``so_is``).  Where no skill on the table acts there nothing is called and nothing is asked."""

    def __init__(
        self,
        state: GameState,
        ai: SimpleAI | None = None,
        *,
        ai_by_player: Mapping[str, Any] | None = None,
        auto_turn_limit: int | None = None,
        display_pacing_enabled: bool = False,
        presentation_enabled: bool = False,
        segments: bool = False,
    ) -> None:
        self.state = state
        self.ai = ai or SimpleAI()
        self.ai_by_player = dict(ai_by_player or {})
        self.auto_turn_limit = auto_turn_limit
        self.display_pacing_enabled = display_pacing_enabled
        self.presentation_enabled = presentation_enabled
        self.presentation_event: PresentationEvent | None = None
        self._presentation_serial = 0
        self.audio_events: deque[tuple[int, str]] = deque(maxlen=128)
        self._audio_serial = 0
        self.public_action_history: list[PublicActionRecord] = []
        self.ai_issues: list[AIExecutionIssue] = []
        self.logs: list[EventLog] = []
        self.logs_told: list[EventLog] = []       # every line of the game: the table copies from here, since a drive
        # can run more turns than the cap of `logs` holds (直接看结局, 2026-12-23)
        self.pending_request: DecisionRequest | None = None
        self._generator: Generator[Any, Any, Any] | None = None
        self.display_waiting = False
        self._started = False
        self._initialised = False              # the opening asks (半心) ran once the drive began
        self._fast_forward = False
        self.spectator_waiting = False
        self.spectator_reveal_identities = False
        self.spectator_reveal_hands = False
        self._event_serial = 0
        self._turn_counts: dict[str, int] = {}
        self._kill_uses: dict[str, int] = {}
        self._skip_play: set[str] = set()
        self._skip_draw: set[str] = set()
        """The seats whose draw phase a 兵粮寸断 skips (its judgement set it, the draw phase consumes it)."""
        self._drunk: set[str] = set()
        """Whose next 杀 this turn deals one more (the 酒 they drank)."""
        self._jiu_used: dict[str, int] = {}
        """Who used the 酒, by the serial of the play phase it was used in (once a play phase)."""
        self._used_skill_this_play: set[tuple[str, str]] = set()
        self._rende_given: dict[str, int] = {}
        self._rende_heal_used: set[str] = set()
        self._played_kill_this_turn: set[str] = set()
        self._luoyi_bonus: set[str] = set()
        self._delayed_as: dict[str, str] = {}
        """The kind a card lying in a judgement zone is there as, where a skill lent it that kind (国色: a diamond
        card as a 乐不思蜀): card id -> kind id.  It is what the card is answered, judged and counted as there
        (``_delayed_kind``), and it is forgotten when the card leaves the judgement zones (``_move``)."""
        self._shown_from_hand: dict[str, str] = {}
        """Cards a skill showed out of their holder's hand: card id -> who showed it.  Showing a hand card does
        not lose it (it may be taken back), so its loss triggers wait till it leaves for good, and fire then
        (远视 hears the discard of the card 特攻 showed, not the show)."""
        self._response_extra_materials: dict[str, tuple[str, ...]] = {}
        self._response_virtual_colors: dict[str, str | None] = {}
        self._played_flash: str | None = None      # the card the last 闪 answered with was (none: 八卦阵 or 护驾 gave it)
        self._answer_to: str | None = None         # the card a player is answering now (for a skill that plays by its suit)
        self._play_ending = False                  # a skill (突袭) ends the play phase where it is: the discard still comes
        # 段 are asked of the person's seat (``engine/segments.py``): the button of an active skill of the wild kingdom
        # opens it, its choices come in ONE question, and nothing is done until 确定.  Off, every seat is asked each
        # choice as it always was
        self.segments = segments
        self._played = False                       # the action being resolved was the computer's for the person's seat
        self._init_skills()
        self._init_environments()                   # the environments of 万象天境: nothing where the pack is off
        self._used_any: set[str] = set()            # who used or played a card in the turn going on (蓄气)
        if state.card_packs:
            self._append_log(f"正式对局已建立，使用{len(CARD_DEFINITIONS)}张牌组和{len(state.cards) - len(CARD_DEFINITIONS)}张环境牌包牌（万象天境）。")
        else:
            self._append_log(
                f"正式对局已建立，使用{len(state.cards)}张牌组。" if len(state.cards) > 32
                else "阶段1固定场景已建立，使用其专用测试牌组。"
            )
        self.open_game()

    @property
    def finished(self) -> bool:
        return self.state.result is not None

    @property
    def current_player(self) -> PlayerState | None:
        return self._player(self.state.current_player_id) if self.state.current_player_id else None

    @property
    def is_human_turn(self) -> bool:
        player = self.current_player
        return bool(player and player.alive and player.control is ControlType.HUMAN
                    and self.state.phase is GamePhase.PLAY and not self.pending_request
                    and self._generator is None and not self.finished)

    @property
    def player_outcome(self) -> str | None:
        if not self.finished:
            return None
        if self.state.result in {"draw", "unfinished"}:
            return self.state.result
        if self.state.mode_id in {"duel", "arena"}:
            return "win" if self.state.result == "player_side_win" else "loss"
        if self.state.mode_id == "two_heroes":
            won = {"landlord": "landlord_side_win", "peasant": "peasant_side_win"}.get(self._player("P1").identity)
            return "win" if won and self.state.result == won else "loss"
        if self.state.mode_id == "happy_pair":
            won = {"player_side": "player_side_win", "ai_side": "ai_side_win"}.get(self._player("P1").identity)
            return "win" if won and self.state.result == won else "loss"
        player = self._player("P1")
        winning_identities = {
            "lord_side_win": {Identity.LORD.value, Identity.LOYALIST.value},
            "rebel_side_win": {Identity.REBEL.value},
            "turncoat_side_win": {Identity.TURNCOAT.value},
        }.get(self.state.result, set())
        return "win" if player and player.identity in winning_identities else "loss"

    def observation_for(self, player_id: str) -> ObservationView:
        distances = ()
        if self._player(player_id).alive:
            distances = tuple(
                (player.player_id, self.distance(player_id, player.player_id))
                for player in self.state.players
                if player.alive
            )
        return make_observation(
            self.state,
            player_id,
            public_actions=tuple(self.public_action_history),
            distances_from_viewer=distances,
            delayed_as=self._delayed_as,
            environments=self.environments_view(),
        )

    def _ai_for(self, player_id: str) -> Any:
        return self.ai_by_player.get(player_id, self.ai)

    def public_logs(self) -> tuple[EventLog, ...]:
        return tuple(log for log in self.logs if not log.private_to)

    def private_logs_for(self, player_id: str) -> tuple[EventLog, ...]:
        return tuple(log for log in self.logs if not log.private_to or player_id in log.private_to)

    def start(self) -> None:
        if self._started or self.finished:
            return
        self._started = True
        self._drive(self._continue_until_human())

    def answer_prompt(self, choice: str | tuple[str, ...]) -> None:
        request = self.pending_request
        if request is None or self._generator is None:
            raise ValueError("there is no pending choice")
        chosen = (choice,) if isinstance(choice, str) else tuple(choice)
        allowed = {option.choice_id for option in request.options}
        if any(item not in allowed for item in chosen):
            raise ValueError("choice is not available in the current prompt")
        # the way to choose nothing is a whole answer whatever the least is, and is chosen alone (an optional prompt for
        # exactly two, 2026-12-20: beside a card it would let one card pay for two)
        passes = {option.choice_id for option in request.options if option.category == "pass"}
        passing = len(chosen) == 1 and chosen[0] in passes
        if set(chosen) & passes and not passing:
            raise ValueError("the way to choose nothing is chosen alone")
        if not passing and not request.min_choices <= len(chosen) <= request.max_choices:
            raise ValueError("incorrect number of choices")
        told = dict(request.context).get("segment")
        if not passing and told is not None:
            # a 段: each place gets what it takes, after the way the places before it were filled
            try:
                segment_split(chosen, told)
            except NotAnAnswer as error:
                raise ValueError(error.detail) from error
        if request.kind in SHAPED_PROMPTS:
            allowed_shape = chosen == ("pass",) or chosen == ("damage",) or (
                len(chosen) == 2 and all(item.startswith("discard:") for item in chosen)
                and chosen[0] != chosen[1]
            )
            if not allowed_shape:
                raise ValueError("choose pass/damage or exactly two different discard cards")
        self.pending_request = None
        self._drive(self._generator, chosen[0] if len(chosen) == 1 else chosen)
        self._resume_after_dead_actor()

    def submit_action(self, intent: ActionIntent, *, played: bool = False) -> None:
        """The person plays ``intent``.  ``played``: the answer was the computer's for the person's seat (托管: the
        table's ``computer_answer``) -- an active skill is then started as a computer starts it, by its seats, and
        no 段 is opened for a person to choose by."""
        if not self.is_human_turn or intent.actor_id != self.state.current_player_id:
            raise ValueError("the actor cannot act now")
        if not self.is_legal_intent(intent):
            raise ValueError("this action is not legal in the current state")
        self._played = played
        self._drive(self._event("player_action", intent.actor_id, self._resolve_intent(intent)))
        self._resume_after_dead_actor()

    @property
    def segment_pending(self) -> bool:
        """Whether the person's seat is asked a 段 (``engine/segments.py``); what the computer answers in its place
        is ``rules.segment_choice``."""
        return self._segment is not None

    def end_play_phase(self) -> None:
        if not self.is_human_turn:
            raise ValueError("the player cannot end the play phase now")
        self._drive(self._finish_human_turn())

    def resign(self, *, end_reason: str = "resigned") -> None:
        if not self.finished:
            self._finish("player_side_loss", end_reason, "玩家认输。")

    def exit_unfinished(self) -> None:
        if not self.finished:
            self._finish("unfinished", "exit_to_menu", "玩家退出对局，未计胜负。")

    def continue_spectator(self, *, fast_forward: bool = False) -> None:
        if not self.spectator_waiting or self.finished:
            return
        self.spectator_waiting = False
        self._fast_forward = fast_forward
        self._drive(self._continue_until_human())
        self._fast_forward = False

    def resume_display(self) -> None:
        """Resume a UI-only AI presentation pause without changing the rules state."""
        if not self.display_waiting or self._generator is None or self.finished:
            return
        generator = self._generator
        self.display_waiting = False
        self._drive(generator)
        self._resume_after_dead_actor()

    def _resume_after_dead_actor(self) -> None:
        """A player who dies in their own play phase does not hold the table: the turn ends and the next begins.
        Without this the engine sat there with nothing pending once the human died this way and the game went on."""
        player = self.current_player
        if (self._generator is None and not self.finished and player is not None and not player.alive
                and self.state.phase is GamePhase.PLAY and player.control is ControlType.HUMAN):
            self._drive(self._finish_human_turn())

    def reveal_identities_for_spectator(self) -> None:
        self.spectator_reveal_identities = True

    def reveal_hands_for_spectator(self) -> None:
        self.spectator_reveal_hands = True

    def live_players(self) -> tuple[PlayerState, ...]:
        return tuple(sorted((player for player in self.state.players if player.alive), key=lambda item: item.seat_index))

    def distance(self, source_id: str, target_id: str, *, ignore_range_modifiers: bool = False) -> int:
        source = self._player(source_id)
        target = self._player(target_id)
        if source is target:
            return 0
        alive = self.live_players()
        count = len(alive)
        if count < 2:
            return 0
        source_index = next(i for i, player in enumerate(alive) if player.player_id == source_id)
        target_index = next(i for i, player in enumerate(alive) if player.player_id == target_id)
        distance = min((source_index - target_index) % count, (target_index - source_index) % count)
        if not ignore_range_modifiers:
            if self._has_skill(source_id, "mashu"):
                distance -= 1
            if self._has_horse(source_id, "horse_minus_one"):
                distance -= 1
            if self._has_horse(target_id, "horse_plus_one"):
                distance += 1
            if self._environments and self._environment_widens(source_id):
                distance += 1                 # 黏黏网 over the one who measures (万象天境)
        if not ignore_range_modifiers and self.hooked("distance"):
            # (where the horses are left out, ``kill_targets`` asks the skills itself, after it has counted them)
            distance = self.modify("distance", distance, source=source_id, target=target_id)
        return max(1, distance)

    def attack_range(self, player_id: str) -> int:
        for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids:
            if self._is_cut(player_id, card_id):
                continue                # marked 切裂 (利刃): the weapon does nothing
            definition = self._definition(card_id)
            ranges = {
                "crossbow": 1, "double_swords": 2, "qinggang_sword": 2,
                "frost_sword": 2, "qinglong_blade": 3, "serpent_spear": 3,
                "axe": 3, "halberd": 4, "kirin_bow": 5,
                "guzhu_dao": 2, "zhuque_fan": 4,          # the 军争 weapons (2026-12-23)
            }
            if definition.kind_id in ranges:
                return ranges[definition.kind_id]
        return 1

    def kill_targets(self, player_id: str, *, cost_card_ids: tuple[str, ...] = (), locked_followup: bool = False) -> tuple[str, ...]:
        excluded_equipment = set(cost_card_ids)
        targets = []
        for target in self.live_players():
            if target.player_id == player_id:
                continue
            if self._has_skill(target.player_id, "kongcheng") and not self._zone(target.hand_zone_id).card_ids:
                continue
            if locked_followup:
                targets.append(target.player_id)
                continue
            distance = self.distance(player_id, target.player_id, ignore_range_modifiers=True)
            source_horse_removed = any(
                card_id in excluded_equipment
                and CARD_KIND_BY_ID[self._definition(card_id).kind_id].subtype == "horse_minus_one"
                for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids
            )
            if self._has_horse(player_id, "horse_minus_one") and not source_horse_removed:
                distance -= 1
            if self._has_skill(player_id, "mashu"):
                distance -= 1
            if self._has_horse(target.player_id, "horse_plus_one"):
                distance += 1
            distance = max(1, distance)
            if self._environments and self._environment_widens(player_id):
                distance += 1                 # 黏黏网 over the one whose 杀 it is (万象天境)
            if self.hooked("distance", "kill_ignores_distance"):
                distance = max(1, self.modify("distance", distance, source=player_id, target=target.player_id))
            attack_range = self.attack_range(player_id)
            if self.hooked("kill_reach"):
                attack_range = self.modify("kill_reach", attack_range, player=player_id,
                                           card=cost_card_ids[0] if len(cost_card_ids) == 1 else None)
            for card_id in excluded_equipment:
                if self._equipment_slot_by_id(card_id) == "weapon":
                    attack_range = 1
            if distance <= attack_range or (self.hooked("kill_ignores_distance") and self.so_is(
                    "kill_ignores_distance", player=player_id,
                    card=cost_card_ids[0] if len(cost_card_ids) == 1 else None) is not None):
                targets.append(target.player_id)
        if self.hooked("untargetable"):
            # a skill says who cannot be named by a card (浮游)
            targets = [target_id for target_id in targets if self.so_is(
                "untargetable", source=player_id, target=target_id, kind="sha",
                card=cost_card_ids[0] if len(cost_card_ids) == 1 else None) is None]
        return tuple(targets)

    def available_actions(self, actor_id: str, *, person: bool | None = None) -> tuple[GameAction, ...]:
        """What the player may do in its play phase.  ``person``: whether the list is the person's to click in,
        where 段 are asked (the default says so for a seat of the person's control; ``False``: what a computer
        weighs, as the table's ``computer_answer`` asks for)."""
        if self.finished or actor_id != self.state.current_player_id or self.state.phase is not GamePhase.PLAY:
            return ()
        player = self._player(actor_id)
        if not player.alive:
            return ()
        actions: list[GameAction] = []
        hand = self._free_hand(actor_id)       # without the card marked 切裂: it is not played, nor paid for a skill
        for card_id in hand:
            definition = self._definition(card_id)
            kind_id = self.card_is(actor_id, card_id) if self.hooked("card_is") else definition.kind_id
            if not self.modify("can_use_card", True, player=actor_id, card_id=card_id,
                               category=CARD_BY_ID[definition.definition_id].category.value):
                continue            # a skill (掌声) keeps the player to one category of cards this turn
            actions.extend(self._actions_of_card(actor_id, card_id, kind_id, definition.name))
        if self.let_use_as(actor_id):
            # a skill lets a card be used as another kind (技师: a 杀 as a 决斗): offered as that kind is offered
            for card_id in hand:
                for as_kind, skill in self.card_uses_as(actor_id, card_id):
                    actions.extend(self._actions_of_card(actor_id, card_id, as_kind, CARD_KIND_BY_ID[as_kind].name, by=skill))

        if self._has_skill(actor_id, "wusheng") and self._can_use_kill(actor_id):
            for card_id in self._red_sources(actor_id):
                for target_id in self.kill_targets(actor_id, cost_card_ids=(card_id,)):
                    actions.append(self._action(f"skill:wusheng:{card_id}:{target_id}", "武圣：当杀使用", ActionIntent(actor_id, skill_id="wusheng", cost_card_ids=(card_id,), target_ids=(target_id,))))
        if self._has_skill(actor_id, "longdan") and self._can_use_kill(actor_id):
            for card_id in hand:
                if self._definition(card_id).kind_id != "shan":
                    continue
                for target_id in self.kill_targets(actor_id):
                    actions.append(self._action(f"skill:longdan:{card_id}:{target_id}", "龙胆：当杀使用", ActionIntent(actor_id, skill_id="longdan", cost_card_ids=(card_id,), target_ids=(target_id,))))
        if (self._has_equipment(actor_id, "serpent_spear") and self._can_use_kill(actor_id)
                and len(hand) >= 2):
            for cost_ids in combinations(hand, 2):
                for target_id in self.kill_targets(actor_id):
                    actions.append(self._action(
                        f"skill:serpent_spear:{cost_ids[0]}:{cost_ids[1]}:{target_id}",
                        "丈八蛇矛：两张手牌当杀",
                        ActionIntent(actor_id, skill_id="serpent_spear", cost_card_ids=cost_ids,
                                     target_ids=(target_id,))))
        if self._has_skill(actor_id, "qixi"):
            for card_id in self._black_sources(actor_id):
                for target in self.live_players():
                    # 替身 (2027-01-03): the 过河拆桥 the skill makes is void on the one that has the mark, and is not offered at it
                    if (target.player_id != actor_id and self._has_interactable_card(target.player_id, environment=True)
                            and not self.substitute_voids(target.player_id, "dismantle")):
                        actions.append(self._action(f"skill:qixi:{card_id}:{target.player_id}", "奇袭：当过河拆桥使用", ActionIntent(actor_id, skill_id="qixi", cost_card_ids=(card_id,), target_ids=(target.player_id,))))
        if self._has_skill(actor_id, "guose"):
            for card_id in self._red_sources(actor_id):
                if self._definition(card_id).suit is not Suit.DIAMONDS:
                    continue
                for target_id in self.legal_targets_for_card(actor_id, card_id, "guose", (card_id,)):
                    actions.append(self._action(f"skill:guose:{card_id}:{target_id}", "国色：当乐不思蜀使用", ActionIntent(actor_id, skill_id="guose", cost_card_ids=(card_id,), target_ids=(target_id,))))
        if self._has_skill(actor_id, "rende"):
            for target in self.live_players():
                if target.player_id != actor_id and hand:
                    actions.append(self._action(f"skill:rende:{target.player_id}", "仁德：选择手牌交给角色", ActionIntent(actor_id, skill_id="rende", choice="choose", target_ids=(target.player_id,))))
        if self._has_skill(actor_id, "zhiheng") and (actor_id, "zhiheng") not in self._used_skill_this_play:
            candidates = (*hand, *self._free_equipment(actor_id))
            if candidates:
                actions.append(self._action("skill:zhiheng:choose", "制衡：选择要弃置的牌", ActionIntent(actor_id, skill_id="zhiheng", choice="choose")))
        if self._has_skill(actor_id, "fanjian") and (actor_id, "fanjian") not in self._used_skill_this_play and hand:
            for target in self.live_players():
                if target.player_id != actor_id:
                    actions.append(self._action(f"skill:fanjian:{target.player_id}", "反间", ActionIntent(actor_id, skill_id="fanjian", target_ids=(target.player_id,))))
        if self._has_skill(actor_id, "qingnang") and (actor_id, "qingnang") not in self._used_skill_this_play and hand:
            for target in self.live_players():
                if target.hp < target.max_hp:
                    actions.append(self._action(f"skill:qingnang:{target.player_id}", "青囊：弃手牌治疗", ActionIntent(actor_id, skill_id="qingnang", choice="choose", target_ids=(target.player_id,))))
        if self._has_skill(actor_id, "kurou"):
            actions.append(self._action("skill:kurou", "苦肉：失去1点体力摸两张", ActionIntent(actor_id, skill_id="kurou")))
        if self._has_skill(actor_id, "jieyin") and (actor_id, "jieyin") not in self._used_skill_this_play and len(hand) >= 2:
            for target in self.live_players():
                if (target.player_id != actor_id and target.hp < target.max_hp
                        and HERO_BY_ID[target.hero_id].gender is Gender.MALE):
                    actions.append(self._action(f"skill:jieyin:{target.player_id}", "结姻：弃两张手牌治疗", ActionIntent(actor_id, skill_id="jieyin", choice="choose", target_ids=(target.player_id,))))
        if self._has_skill(actor_id, "lijian") and (actor_id, "lijian") not in self._used_skill_this_play:
            costs = (*hand, *self._free_equipment(actor_id))
            male_ids = tuple(item.player_id for item in self.live_players()
                             if item.player_id != actor_id and HERO_BY_ID[item.hero_id].gender is Gender.MALE)
            for card_id in costs:
                for first, second in combinations(male_ids, 2):
                    actions.append(self._action(f"skill:lijian:{card_id}:{first}:{second}", "离间：弃牌并令两名男性决斗", ActionIntent(actor_id, skill_id="lijian", cost_card_ids=(card_id,), target_ids=(first, second))))
        # The call is the lord's to make: it is offered without looking at what the other seats hold in
        # their hands (that is hidden from the lord), and not again in a play phase where nobody answered it.
        if (self._is_lord(actor_id) and self._has_skill(actor_id, "jijiang") and self._can_use_kill(actor_id)
                and (actor_id, "jijiang") not in self._used_skill_this_play):
            for target_id in self.kill_targets(actor_id):
                actions.append(self._action(f"skill:jijiang:{target_id}", "激将：请蜀将提供杀", ActionIntent(actor_id, skill_id="jijiang", target_ids=(target_id,))))
        actions.extend(self.skill_actions(actor_id, person=self._opens_for(actor_id) if person is None else person))
        return tuple(actions)

    def action_most(self, actor_id: str, action: GameAction) -> int:
        """How many seats the answer to ``action`` may name in all, its own included (1 where the seat named is
        all there is).  The user's word of 2026-12-17: every multi-target scene names its seats from the first
        click -- 方天画戟's last-card 杀 takes up to three, and a skill that would ask for seats more takes as
        many as it says (升拳's Y).  The request a page reads carries it on each action."""
        intent = action.intent
        named = self.skill_named(intent.skill_id) if intent.skill_id else None
        if named is not None:
            return self._skill_target_most(named, actor_id)
        if (intent.skill_id is None and intent.card_id is not None and intent.choice is None
                and intent.card_id in self._zone(self._player(actor_id).hand_zone_id).card_ids
                and is_kill_kind(self._definition(intent.card_id).kind_id)
                and len(self._zone(self._player(actor_id).hand_zone_id).card_ids) == 1
                and self._has_equipment(actor_id, "halberd")
                and not (self._environments and self._environment_widens(actor_id))):    # 黏黏网: one target at the most
            return 3
        return 1

    def _actions_of_card(self, actor_id: str, card_id: str, kind_id: str, name: str, *,
                         by: Skill | None = None) -> list[GameAction]:
        """What the player may do with the card in its play phase, as a card of the kind ``kind_id``: an action for
        each way and each target.  ``by``: the skill that lets the card be used as that kind (the action is then
        the skill's doing, and says which kind)."""
        player = self._player(actor_id)

        def intent(targets: tuple[str, ...] = ()) -> ActionIntent:
            if by is not None:
                return ActionIntent(actor_id, card_id, skill_id=by.id, choice=kind_id, target_ids=targets)
            return ActionIntent(actor_id, card_id, target_ids=targets)

        def whom(*, borrow: bool = False) -> tuple[str, ...]:
            """Whom the card may name as this kind."""
            if by is None:
                return tuple()
            return tuple(target.player_id for target in self.live_players() if self._may_name(actor_id, target.player_id, kind_id, card_id))

        found: list[GameAction] = []
        if is_kill_kind(kind_id) and self._can_use_kill(actor_id):
            for target_id in (self.kill_targets(actor_id, cost_card_ids=(card_id,)) if by is None and kind_id == self._definition(card_id).kind_id
                              else self.card_targets(actor_id, "sha", card_id)):
                found.append(self._action(f"play:kill:{card_id}:{target_id}", f"使用【{name}】", intent((target_id,))))
        elif kind_id == "tao" and player.hp < player.max_hp:
            found.append(self._action(f"play:tao:{card_id}", f"使用【{name}】", intent()))
        elif kind_id in {"duel", "dismantle", "steal"}:
            for target_id in (self.legal_targets_for_card(actor_id, card_id) if by is None
                              else self.card_targets(actor_id, kind_id, card_id)):
                found.append(self._action(f"play:{kind_id}:{card_id}:{target_id}", f"使用【{name}】", intent((target_id,))))
        elif kind_id == "draw_two":
            found.append(self._action(f"play:draw_two:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "barbarians":
            found.append(self._action(f"play:barbarians:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "arrows":
            found.append(self._action(f"play:arrows:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "peach_garden":
            found.append(self._action(f"play:peach_garden:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "harvest":
            found.append(self._action(f"play:harvest:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "borrow_sword":
            # the trick names two seats, in this order: who is asked (it holds a weapon), and whom its 杀 is aimed at --
            # anyone in its reach but itself, the user of the trick among them.  Both are named when the card is used
            # (the card says so), so one action for each pair; until 2026-12-11 the action named the first alone and the
            # rules asked for the second when the trick was resolved.
            # Whom a wielder can hit is asked once for each wielder, and only then whom a skill lets the card name, as it
            # was asked before that day: asking is not free -- a query put to a locked skill lets 龙头地鼠's 破格 draw
            # a card each time it is put (``rules.applies``), so one ask more changed seven games of the corpus
            for asked in self.live_players():
                # 替身: used as itself the trick is void on a wielder that has the mark, and is not offered at one
                if (asked.player_id == actor_id or not self._weapon_ids(asked.player_id)
                        or (by is None and self.substitute_voids(asked.player_id, "borrow_sword"))):
                    continue
                aimed = self._borrow_sword_targets(asked.player_id, actor_id)
                if aimed and (by is None or asked.player_id in whom()):
                    for aimed_id in aimed:
                        found.append(self._action(f"play:borrow_sword:{card_id}:{asked.player_id}:{aimed_id}", f"使用【{name}】",
                                                  intent((asked.player_id, aimed_id))))
        elif kind_id == "indulgence":
            for target in self.live_players():
                if (target.player_id != actor_id
                        and (by is not None or not self._has_skill(target.player_id, "qianxun"))
                        and not self._has_same_delayed(target.player_id, "indulgence")
                        and not self.substitute_voids(target.player_id, kind_id)     # 替身 (2027-01-03)
                        and (by is None or target.player_id in whom())):
                    found.append(self._action(f"play:indulgence:{card_id}:{target.player_id}", f"使用【{name}】", intent((target.player_id,))))
        elif kind_id == "jiu" and not self._jiu_spent(player.player_id):
            found.append(self._action(f"play:jiu:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "bingliang":
            for target in self.live_players():
                if (target.player_id != actor_id
                        and (by is not None or (not self._has_skill(target.player_id, "qianxun")
                                                and (self._has_skill(actor_id, "qicai")
                                                     or self.distance(actor_id, target.player_id) <= 1)))
                        and not self._has_same_delayed(target.player_id, "bingliang")
                        and not self.substitute_voids(target.player_id, kind_id)     # 替身 (2027-01-03)
                        and (by is None or target.player_id in whom())):
                    found.append(self._action(f"play:bingliang:{card_id}:{target.player_id}", f"使用【{name}】", intent((target.player_id,))))
        elif kind_id == "fire_attack":
            for target in self.live_players():
                if (target.player_id != actor_id and self._free_hand(target.player_id)
                        # used as itself: whom the card may name (替身 keeps the one that has the mark out of it, as everywhere
                        # a trick that names one character alone is offered: an action offered is one the table takes)
                        and (by is not None or target.player_id in self.legal_targets_for_card(actor_id, card_id))
                        and (by is None or target.player_id in whom())):
                    found.append(self._action(f"play:fire_attack:{card_id}:{target.player_id}", f"使用【{name}】", intent((target.player_id,))))
        elif kind_id == "iron_chain":
            seats = whom() if by is not None else tuple(item.player_id for item in self.live_players())
            for seat_id in seats:
                if self.substitute_voids(seat_id, kind_id, 1):
                    continue        # 替身: the chain that named this character alone would be void on it
                found.append(self._action(f"play:iron_chain:{card_id}:{seat_id}", f"使用【{name}】", intent((seat_id,))))
            for first, second in combinations(seats, 2):
                found.append(self._action(f"play:iron_chain:{card_id}:{first}:{second}", f"使用【{name}】", intent((first, second))))
            if by is None:
                found.append(self._action(f"recast:{card_id}", "重铸【铁索连环】",
                                          ActionIntent(actor_id, card_id, choice="recast")))
        elif kind_id == "lightning" and not self._has_same_delayed(actor_id, "lightning"):
            found.append(self._action(f"play:lightning:{card_id}", f"使用【{name}】", intent()))
        elif by is None and self._definition(card_id).category is CardCategory.EQUIPMENT:
            found.append(self._action(f"equip:{kind_id}:{card_id}", f"装备【{name}】", intent()))
        elif CARD_KIND_BY_ID[kind_id].category is CardCategory.ENVIRONMENT:
            # an environment card (万象天境): the weather and the terrain name nobody, a hazard and an aura one character
            seats = self.environment_targets(actor_id, kind_id)
            for target_id in seats or ():
                found.append(self._action(f"play:{kind_id}:{card_id}:{target_id}", f"使用【{name}】", intent((target_id,))))
            if seats == ():
                found.append(self._action(f"play:{kind_id}:{card_id}", f"使用【{name}】", intent()))
            if by is None:
                # 重铸 (2026-12-27, the user's word: 所有环境牌均可重铸): the card goes for a fresh one, as the
                # 铁索连环's does -- not using the card, and never where a skill has it used at once
                found.append(self._action(f"recast:{card_id}", f"重铸【{name}】",
                                          ActionIntent(actor_id, card_id, choice="recast")))
        elif by is None and kind_id == "rapid_spin" and self.environment_cleared_by_spin(actor_id):
            # 若你有钉子 (2027-01-03): the use names nobody -- whom its damage goes at is asked as it resolves
            found.append(self._action(f"play:rapid_spin:{card_id}", f"使用【{name}】", intent()))
        elif by is None and kind_id == "defog" and self.environment_defog_clears(actor_id):
            # the weather and the terrain, and the local environments of the user and of the characters within the
            # distance of one of it: named by nobody (2027-01-03)
            found.append(self._action(f"play:defog:{card_id}", f"使用【{name}】", intent()))
        elif kind_id == "heal_bell":
            # 治愈铃声, a trick since 2027-01-03: at the characters it would take something off
            for target_id in (self.environment_bell_targets(actor_id) if by is None
                              else self.card_targets(actor_id, kind_id, card_id)):
                found.append(self._action(f"play:heal_bell:{card_id}:{target_id}", f"使用【{name}】", intent((target_id,))))
        elif by is None and kind_id == "substitute" and self.environment_may_substitute(actor_id):
            found.append(self._action(f"play:substitute:{card_id}", f"使用【{name}】", intent()))
        if by is None and kind_id in TRICKS_OF_THE_PACK:
            # 可重铸 is on each trick of the pack (2027-01-03): as the 铁索连环's -- not using the card, and never
            # where a skill has it used at once
            found.append(self._action(f"recast:{card_id}", f"重铸【{name}】",
                                      ActionIntent(actor_id, card_id, choice="recast")))
        if by is not None:
            # the skill's use of the card names the skill and the kind in its id: a 杀-kind conversion (王牌's
            # 火杀 or 杀) would otherwise share the plain use's id, and an answer could not tell them apart
            # (2026-12-23).  The plain head (play:kill:… or play:{kind}:…) is cut away whole
            fixed = []
            for action in found:
                parts = action.action_id.split(":")
                if parts[0] == "play" and (parts[1] == "kill" or parts[1] == kind_id):
                    parts = parts[2:]
                fixed.append(self._action(f"skill:{by.id}:{kind_id}:" + ":".join(parts), action.label, action.intent))
            found = fixed
        return found

    def _may_name(self, source_id: str, target_id: str, kind_id: str, card_id: str | None) -> bool:
        """Whether a card of the kind may name the player now (浮游: not by 过河拆桥, not by 顺手牵羊 in 沙隐)."""
        return not (self.hooked("untargetable") and self.so_is(
            "untargetable", source=source_id, target=target_id, kind=kind_id, card=card_id) is not None)

    def legal_targets_for_card(self, actor_id: str, card_id: str, skill_id: str | None = None, cost_card_ids: tuple[str, ...] = ()) -> tuple[str, ...]:
        """Whom the player may name with the card; never whom a skill says cannot be named by it (浮游)."""
        seats = self._legal_targets_for_card(actor_id, card_id, skill_id, cost_card_ids)
        kind_id = "sha" if skill_id in ("wusheng", "longdan") or is_kill_kind(self._definition(card_id).kind_id) else (
            "dismantle" if skill_id == "qixi" else "indulgence" if skill_id == "guose" else self._definition(card_id).kind_id)
        if self.hooked("untargetable"):
            seats = tuple(seat for seat in seats if self._may_name(actor_id, seat, kind_id, card_id))
        if kind_id in SINGLE_TRICKS and seats:
            # 替身: a trick that names one character alone does not reach the one that has the mark (2027-01-03);
            # what is used there all the same is void as it resolves (``_voided_by_substitute``)
            seats = tuple(seat for seat in seats if not self.in_state(seat, SUBSTITUTE))
        return seats

    def _legal_targets_for_card(self, actor_id: str, card_id: str, skill_id: str | None = None, cost_card_ids: tuple[str, ...] = ()) -> tuple[str, ...]:
        definition = self._definition(card_id)
        if skill_id == "guose":
            return tuple(player.player_id for player in self.live_players()
                         if player.player_id != actor_id
                         and not self._has_skill(player.player_id, "qianxun")
                         and not self._has_same_delayed(player.player_id, "indulgence"))
        if skill_id == "qixi":
            return tuple(player.player_id for player in self.live_players()
                         if player.player_id != actor_id and self._has_interactable_card(player.player_id, environment=True))
        if is_kill_kind(definition.kind_id) or skill_id == "wusheng":
            return self.kill_targets(actor_id, cost_card_ids=cost_card_ids)
        if definition.category is CardCategory.ENVIRONMENT:
            return self.environment_targets(actor_id, definition.kind_id) or ()
        if definition.kind_id == "heal_bell":
            return self.environment_bell_targets(actor_id)
        if definition.kind_id == "duel":
            return tuple(player.player_id for player in self.live_players()
                         if player.player_id != actor_id
                         and not (self._has_skill(player.player_id, "kongcheng")
                                  and not self._zone(player.hand_zone_id).card_ids))
        if definition.kind_id in {"dismantle", "steal"} or skill_id == "qixi":
            if definition.kind_id == "steal" and skill_id is None:
                return tuple(player.player_id for player in self.live_players()
                             if player.player_id != actor_id
                             and (self._has_skill(actor_id, "qicai") or self.distance(actor_id, player.player_id) == 1)
                             and not self._has_skill(player.player_id, "qianxun")
                             and self._has_interactable_card(player.player_id))
            return tuple(player.player_id for player in self.live_players()
                         if player.player_id != actor_id
                         and self._has_interactable_card(player.player_id, environment=definition.kind_id == "dismantle"))
        if definition.kind_id == "indulgence":
            return tuple(player.player_id for player in self.live_players() if player.player_id != actor_id
                         and not self._has_skill(player.player_id, "qianxun")
                         and not self._has_same_delayed(player.player_id, "indulgence"))
        if definition.kind_id == "bingliang":
            # a seat within the distance of one (the 军争 rules): one further is not named -- 奇才 lifts it as it
            # lifts 顺手牵羊's (a trick's distance)
            return tuple(player.player_id for player in self.live_players() if player.player_id != actor_id
                         and not self._has_skill(player.player_id, "qianxun")
                         and not self._has_same_delayed(player.player_id, "bingliang")
                         and (self._has_skill(actor_id, "qicai") or self.distance(actor_id, player.player_id) <= 1))
        if definition.kind_id == "fire_attack":
            return tuple(player.player_id for player in self.live_players()
                         if player.player_id != actor_id and self._free_hand(player.player_id))
        if definition.kind_id == "iron_chain":
            return tuple(player.player_id for player in self.live_players())
        return ()

    def card_as_legal(self, skill: Skill, intent: ActionIntent) -> bool:
        """Whether the action uses a card as another kind as the skill lets it: a card of the hand, as a kind the
        skill allows, naming whom that kind may name (and no one where it names none)."""
        if intent.cost_card_ids or not intent.choice or intent.card_id not in self._zone(self._player(intent.actor_id).hand_zone_id).card_ids:
            return False
        if intent.choice not in {kind for kind, had in self.card_uses_as(intent.actor_id, intent.card_id) if had.id == skill.id}:
            return False
        return self.card_kind_legal(intent.actor_id, intent.card_id, intent.choice, intent)

    def card_kind_legal(self, actor_id: str, card_id: str, kind_id: str, intent: ActionIntent) -> bool:
        """Whether the action uses the card as a card of the kind ``kind_id``: whom it names is whom that kind may
        name, one or none as the kind takes, and a 杀 only while the player may use one."""
        seats = self.card_targets(actor_id, kind_id, card_id)
        if CARD_KIND_BY_ID[kind_id].category is CardCategory.ENVIRONMENT:
            # an environment a skill lets a card be used as: set where it may be set (a hazard and an aura at one character)
            if seats is None:
                return False
            if kind_id in LOCAL_KINDS:
                return len(intent.target_ids) == 1 and intent.target_ids[0] in seats
            return not intent.target_ids
        if kind_id in {"duel", "dismantle", "steal", "indulgence", "borrow_sword", "heal_bell"}:
            return len(intent.target_ids) == 1 and intent.target_ids[0] in seats
        if is_kill_kind(kind_id):
            return len(intent.target_ids) == 1 and self._can_use_kill(actor_id) and intent.target_ids[0] in seats
        return (not intent.target_ids
                and (kind_id != "tao" or self._player(actor_id).hp < self._player(actor_id).max_hp)
                and (kind_id != "jiu" or not self._jiu_spent(actor_id)))

    def is_legal_intent(self, intent: ActionIntent) -> bool:
        actor = self._player(intent.actor_id)
        if not actor.alive or self.state.current_player_id != intent.actor_id or self.state.phase is not GamePhase.PLAY:
            return False
        if intent.skill_id:
            if any(self._is_cut(intent.actor_id, card_id) for card_id in intent.cost_card_ids):
                return False         # a card marked 切裂 is not paid for a skill
            skill = intent.skill_id
            named = self.skill_named(skill)
            if named is not None:
                if intent.card_id is None:
                    return self.skill_action_legal(named, intent.actor_id) and self.skill_intent_ok(named, intent)
                return self.card_as_legal(named, intent)
            if skill == "wusheng":
                return (self._has_skill(intent.actor_id, skill) and len(intent.cost_card_ids) == 1
                        and intent.cost_card_ids[0] in self._red_sources(intent.actor_id)
                        and len(intent.target_ids) == 1 and intent.target_ids[0] in self.kill_targets(intent.actor_id, cost_card_ids=intent.cost_card_ids)
                        and self._can_use_kill(intent.actor_id))
            if skill == "longdan":
                return (self._has_skill(intent.actor_id, skill) and self._can_use_kill(intent.actor_id)
                        and len(intent.cost_card_ids) == 1
                        and intent.cost_card_ids[0] in self._zone(actor.hand_zone_id).card_ids
                        and self._definition(intent.cost_card_ids[0]).kind_id == "shan"
                        and len(intent.target_ids) == 1
                        and intent.target_ids[0] in self.kill_targets(intent.actor_id))
            if skill == "serpent_spear":
                return (self._has_equipment(intent.actor_id, "serpent_spear")
                        and self._can_use_kill(intent.actor_id)
                        and len(intent.cost_card_ids) == 2
                        and len(set(intent.cost_card_ids)) == 2
                        and set(intent.cost_card_ids) <= set(self._zone(actor.hand_zone_id).card_ids)
                        and len(intent.target_ids) == 1
                        and intent.target_ids[0] in self.kill_targets(intent.actor_id))
            if skill == "qixi":
                if not self._has_skill(intent.actor_id, skill) or len(intent.cost_card_ids) != 1 or len(intent.target_ids) != 1:
                    return False
                return (intent.cost_card_ids[0] in self._black_sources(intent.actor_id)
                        and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.cost_card_ids[0], skill, intent.cost_card_ids))
            if skill == "guose":
                allowed = set(self._zone(actor.hand_zone_id).card_ids) | set(self._zone(actor.equipment_zone_id).card_ids)
                return (self._has_skill(intent.actor_id, skill)
                        and len(intent.cost_card_ids) == 1 and intent.cost_card_ids[0] in allowed
                        and self._definition(intent.cost_card_ids[0]).suit is Suit.DIAMONDS
                        and len(intent.target_ids) == 1
                        and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.cost_card_ids[0], skill, intent.cost_card_ids))
            if skill == "rende":
                allowed_hand = set(self._zone(actor.hand_zone_id).card_ids)
                costs_valid = (
                    intent.choice == "choose" and not intent.cost_card_ids and bool(allowed_hand)
                ) or (
                    bool(intent.cost_card_ids) and len(set(intent.cost_card_ids)) == len(intent.cost_card_ids)
                    and set(intent.cost_card_ids) <= allowed_hand
                )
                return (self._has_skill(intent.actor_id, skill) and costs_valid
                        and len(intent.target_ids) == 1 and intent.target_ids[0] != intent.actor_id
                        and self._player(intent.target_ids[0]).alive)
            if skill == "zhiheng":
                allowed = set(self._zone(actor.hand_zone_id).card_ids) | set(self._zone(actor.equipment_zone_id).card_ids)
                costs_valid = (
                    intent.choice == "choose" and not intent.cost_card_ids and bool(allowed)
                ) or (
                    bool(intent.cost_card_ids) and len(set(intent.cost_card_ids)) == len(intent.cost_card_ids)
                    and set(intent.cost_card_ids) <= allowed
                )
                return (self._has_skill(intent.actor_id, skill) and (intent.actor_id, skill) not in self._used_skill_this_play
                        and costs_valid)
            if skill == "fanjian":
                return (self._has_skill(intent.actor_id, skill) and (intent.actor_id, skill) not in self._used_skill_this_play
                        and bool(self._zone(actor.hand_zone_id).card_ids) and len(intent.target_ids) == 1
                        and intent.target_ids[0] != intent.actor_id and self._player(intent.target_ids[0]).alive)
            if skill == "qingnang":
                return (self._has_skill(intent.actor_id, skill)
                        and (intent.actor_id, skill) not in self._used_skill_this_play
                        and intent.choice == "choose" and not intent.cost_card_ids
                        and len(intent.target_ids) == 1 and self._player(intent.target_ids[0]).alive
                        and self._player(intent.target_ids[0]).hp < self._player(intent.target_ids[0]).max_hp
                        and bool(self._zone(actor.hand_zone_id).card_ids))
            if skill == "kurou":
                return self._has_skill(intent.actor_id, skill) and not intent.cost_card_ids and not intent.target_ids
            if skill == "jieyin":
                allowed_hand = set(self._zone(actor.hand_zone_id).card_ids)
                target = self._player(intent.target_ids[0]) if len(intent.target_ids) == 1 else None
                costs_valid = (intent.choice == "choose" and not intent.cost_card_ids
                               or len(intent.cost_card_ids) == 2
                               and len(set(intent.cost_card_ids)) == 2
                               and set(intent.cost_card_ids) <= allowed_hand)
                return (self._has_skill(intent.actor_id, skill)
                        and (intent.actor_id, skill) not in self._used_skill_this_play
                        and costs_valid and target is not None and target.player_id != intent.actor_id
                        and target.alive and target.hp < target.max_hp
                        and HERO_BY_ID[target.hero_id].gender is Gender.MALE)
            if skill == "lijian":
                allowed = set(self._zone(actor.hand_zone_id).card_ids) | set(self._zone(actor.equipment_zone_id).card_ids)
                if (not self._has_skill(intent.actor_id, skill)
                        or (intent.actor_id, skill) in self._used_skill_this_play
                        or len(intent.cost_card_ids) != 1 or intent.cost_card_ids[0] not in allowed
                        or len(intent.target_ids) != 2 or intent.target_ids[0] == intent.target_ids[1]):
                    return False
                if not all(self._player(target_id).alive
                           and HERO_BY_ID[self._player(target_id).hero_id].gender is Gender.MALE
                           for target_id in intent.target_ids):
                    return False
                return any(
                    not (self._has_skill(other_id, "kongcheng")
                         and not self._zone(self._player(other_id).hand_zone_id).card_ids)
                    for initiator_id in intent.target_ids
                    for other_id in intent.target_ids
                    if initiator_id != other_id
                )
            if skill == "jijiang":
                return (self._is_lord(intent.actor_id) and self._has_skill(intent.actor_id, skill)
                        and self._can_use_kill(intent.actor_id) and len(intent.target_ids) == 1
                        and intent.target_ids[0] in self.kill_targets(intent.actor_id)
                        and (intent.actor_id, skill) not in self._used_skill_this_play)
            return False

        if (intent.card_id is None or intent.card_id not in self._zone(actor.hand_zone_id).card_ids
                or self._is_cut(intent.actor_id, intent.card_id)):
            return False
        definition = self._definition(intent.card_id)
        played_as = self.card_is(intent.actor_id, intent.card_id) if self.hooked("card_is") else definition.kind_id
        if played_as != definition.kind_id:
            # a skill makes every such card of the hand another kind (全力: a card that deals damage is a 杀)
            return self.card_kind_legal(intent.actor_id, intent.card_id, played_as, intent)
        if definition.category is CardCategory.ENVIRONMENT or definition.kind_id in TRICKS_OF_THE_PACK:
            if intent.choice == "recast":
                return not intent.target_ids   # the recast is offered unconditionally (2026-12-27); it names nobody
            if definition.category is CardCategory.ENVIRONMENT:
                return self._environment_intent_ok(intent.actor_id, definition.kind_id, intent.target_ids)
        if definition.kind_id == "rapid_spin":
            return not intent.target_ids and self.environment_cleared_by_spin(intent.actor_id)
        if definition.kind_id == "defog":
            return not intent.target_ids and self.environment_defog_clears(intent.actor_id)
        if definition.kind_id == "heal_bell":
            return (len(intent.target_ids) == 1 and intent.target_ids[0] in self.environment_bell_targets(intent.actor_id)
                    and self._may_name(intent.actor_id, intent.target_ids[0], "heal_bell", intent.card_id))
        if definition.kind_id == "substitute":
            return not intent.target_ids and self.environment_may_substitute(intent.actor_id)
        if is_kill_kind(definition.kind_id):
            seats = intent.target_ids
            if not seats or len(set(seats)) != len(seats):
                return False
            reachable = self.kill_targets(intent.actor_id, cost_card_ids=(intent.card_id,))
            if len(seats) == 1:
                return self._can_use_kill(intent.actor_id) and seats[0] in reachable
            # 方天画戟: the last hand card's 杀 names up to three seats (2026-12-17, the user's word: the
            # targets are named from the first click; the seats the resolution locks are these)
            return (self._can_use_kill(intent.actor_id) and len(seats) <= 3
                    and self._has_equipment(intent.actor_id, "halberd")
                    and len(self._zone(actor.hand_zone_id).card_ids) == 1
                    and (len(seats) == 1 or not (self._environments and self._environment_widens(intent.actor_id)))    # 黏黏网
                    and set(seats) <= set(reachable))
        if definition.kind_id == "tao":
            return not intent.target_ids and actor.hp < actor.max_hp
        if definition.kind_id == "jiu":
            return not intent.target_ids and not self._jiu_spent(intent.actor_id)
        if definition.kind_id == "duel":
            return len(intent.target_ids) == 1 and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.card_id)
        if definition.kind_id in {"dismantle", "steal"}:
            return len(intent.target_ids) == 1 and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.card_id)
        if definition.kind_id == "borrow_sword":
            # the seat that holds a weapon and whom its 杀 is aimed at, each as the card allows (``_actions_of_card``)
            return (len(intent.target_ids) == 2 and intent.target_ids[0] in self._borrow_sword_wielders(intent.actor_id)
                    and intent.target_ids[1] in self._borrow_sword_targets(intent.target_ids[0], intent.actor_id))
        if definition.kind_id == "draw_two":
            return not intent.target_ids
        if definition.kind_id in {"barbarians", "arrows", "peach_garden", "harvest"}:
            return not intent.target_ids
        if definition.kind_id == "indulgence":
            return len(intent.target_ids) == 1 and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.card_id)
        if definition.kind_id == "bingliang":
            return len(intent.target_ids) == 1 and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.card_id)
        if definition.kind_id == "fire_attack":
            return len(intent.target_ids) == 1 and intent.target_ids[0] in self.legal_targets_for_card(intent.actor_id, intent.card_id)
        if definition.kind_id == "iron_chain":
            if intent.choice == "recast":
                return not intent.target_ids
            seats = tuple(item.player_id for item in self.live_players())
            return (1 <= len(intent.target_ids) <= 2 and len(set(intent.target_ids)) == len(intent.target_ids)
                    and set(intent.target_ids) <= set(seats))
        if definition.kind_id == "lightning":
            return not intent.target_ids and not self._has_same_delayed(intent.actor_id, "lightning")
        if definition.category is CardCategory.EQUIPMENT:
            return not intent.target_ids
        return False

    def _action(self, action_id: str, label: str, intent: ActionIntent) -> GameAction:
        return GameAction(action_id, label, intent)

    def _drive(self, generator: Generator[Any, Any, Any], answer: Any = _NO_ANSWER) -> None:
        self._generator = generator
        self.pending_request = None
        self.display_waiting = False
        self.presentation_event = None
        while True:
            try:
                yielded = next(generator) if answer is _NO_ANSWER else generator.send(answer)
                answer = _NO_ANSWER
            except StopIteration:
                self._generator = None
                self.pending_request = None
                self.display_waiting = False
                self._assert_invariants()
                # a skill ended the turn of the person in the person's play phase: what is left of the turn is
                # played here, or nobody would be asked for anything
                if (self._turn_ending and not self.finished and self.state.phase is GamePhase.PLAY
                        and self.is_human_current_player()):
                    self._drive(self._finish_human_turn())
                return
            if yielded is _DISPLAY_PAUSE:
                self.display_waiting = True
                return
            if not isinstance(yielded, DecisionRequest):
                raise RuntimeError(f"engine yielded unexpected value: {yielded!r}")
            self.pending_request = yielded
            return

    def _present_action(self, kind: str, actor_id: str | None, *,
                        card_ids: tuple[str, ...] = (), target_ids: tuple[str, ...] = (),
                        label: str = "", effective_name: str | None = None,
                        reference_card_id: str | None = None,
                        origin_actor_id: str | None = None,
                        about: tuple[str, ...] = ()) -> Generator[Any, Any, None]:
        # No rule result or random draw occurs here. Disabled for headless consumers.
        if not self.presentation_enabled or self._fast_forward or self.finished:
            return
        public_cards = tuple(card_id for card_id in card_ids
                             if self.state.cards[card_id].visibility is Visibility.PUBLIC)
        self._presentation_serial += 1
        self.presentation_event = PresentationEvent(
            self._presentation_serial, kind, actor_id, public_cards, target_ids,
            label, effective_name, reference_card_id, origin_actor_id, about,
        )
        yield _DISPLAY_PAUSE

    def _settle_half_hearts(self) -> Generator[Any, Any, None]:
        """The design draft's 半心 (v0.8.3, rule 1.3): every hero that carries one chooses -- one armour, or one
        more of vigour上限 -- in seat order, before the first turn.  The draft would have it before the initial
        hands are dealt; here the hands are dealt in ``match.build_state`` before the engine exists, so the choice
        is the first thing the drive does instead: no skill of today's tables reads armour or vigour between the
        deal and this point, and the game-start skills fired in ``__init__`` touch neither.  The choice is gone
        once made (``flags``), public by what the pages show (the armour, the upper bound); a revived, transformed
        or copied hero never gains one.  A seat answered for a spectator takes the table's default, the armour."""
        for player in self._clockwise_order(self.state.current_player_id):
            hero = HERO_BY_ID[player.hero_id]
            if not hero.half_heart or player.flags.get("half_heart_choice"):
                continue
            name = self._hero_name(player)
            answer = yield from self._ask(
                player.player_id, "half_heart", "半心",
                f"{name}的半心：选择一项，选择后半心消失。",
                (ChoiceOption("armor", "获得1点护甲", "yes"), ChoiceOption("max_hp", "增加1点体力上限", "yes")),
            )
            if answer not in ("armor", "max_hp"):
                answer = "armor"
            if answer == "max_hp":
                player.max_hp += 1
                self._append_log(f"半心：{name} 增加1点体力上限（体力 {player.hp}/{player.max_hp}）。")
            else:
                player.armour = min(player.armour + 1, 5)      # the draft's cap of armour
                self._append_log(f"半心：{name} 获得1点护甲（护甲 {player.armour}）。")
            player.flags["half_heart_choice"] = answer

    def _continue_until_human(self) -> Generator[Any, Any, None]:
        if not self._initialised:
            self._initialised = True
            yield from self._settle_half_hearts()
        while not self.finished:
            if (self.auto_turn_limit is not None
                    and self.state.turn_number >= self.auto_turn_limit):
                self._finish("unfinished", "ai_simulation_turn_limit", "自动模拟达到回合上限。")
                return
            if self.spectator_waiting:
                return
            player = self.current_player
            if player is None or not player.alive:
                self._advance_current_player()
                continue
            yield from self.settle()
            cut = yield from self._start_turn(player)
            if self.finished:
                return
            # Only an actual play phase hands control back to the action UI.
            # A skipped human play phase must continue to discard/end here.
            if (self.is_human_current_player() and self.state.phase is GamePhase.PLAY
                    and not self._play_ending):
                return
            if cut:
                # the turn is over where it was (the card was turned over, or a skill ended it): no discard phase
                # and no skills of the end of the turn
                self._advance_current_player()
                if self._is_spectating() and not self._fast_forward:
                    self.spectator_waiting = True
                    return
                continue
            if self.state.phase is GamePhase.PLAY:
                yield from self._run_ai_play(player)
                # a skill may grant a play phase more (轻身): it is played here, the same
                while (not self.finished and player.alive and not self._turn_ending
                       and self._extra_plays.get(player.player_id, 0)):
                    self._extra_plays[player.player_id] -= 1
                    self._append_log(f"{self._hero_name(player)}执行一个额外的出牌阶段。")
                    self._play_serial += 1
                    self._phase_serial += 1
                    yield from self.fire("play_started", only=player.player_id)
                    yield from self._run_ai_play(player)
                yield from self.fire("play_ended", only=player.player_id)
                self._expire("play")
            if self.finished:
                return
            if self._turn_ending:
                self._turn_ending = False
                self._append_log(f"{self._hero_name(player)}的回合立即结束。")
                self._end_turn(player)
                self._advance_current_player()
                if self._is_spectating() and not self._fast_forward:
                    self.spectator_waiting = True
                    return
                continue
            yield from self._discard_phase(player)
            if self.finished:
                return
            yield from self._resolve_end_skills(player)
            if self.finished:
                return
            self._end_turn(player)
            # The turn passes on before a dead player is asked whether to watch the next one.  Upstream asked
            # first, and the player whose turn had just ended then took the next one as well, turn after turn.
            self._advance_current_player()
            if self._is_spectating() and not self._fast_forward:
                self.spectator_waiting = True
                return
    def _start_turn(self, player: PlayerState) -> Generator[Any, Any, bool]:
        """The turn of ``player`` up to its play phase.  Returns True when the turn is over already -- the card was
        turned over (the turn is skipped), or a skill ended it at once -- and False when the turn goes on."""
        if self.finished or not player.alive:
            return False
        if self.is_turned_over(player.player_id):
            self.set_flag(player.player_id, "turned_over", None)
            self.state.current_player_id = player.player_id
            self.state.phase = GamePhase.END
            self._append_log(f"{self._hero_name(player)}的武将牌翻回正面，跳过这个回合。")
            self._environment_turn_skipped(player)    # a normal turn skipped: what lasts by turns is one shorter
            return True
        self.state.current_player_id = player.player_id
        self.state.turn_number += 1
        # the round (the draft's 1.1: one cycle of the fixed seating; an extra turn does not advance it): it
        # advances where a normal turn begins for the seat the cycle has come back to among the living, however
        # many seats have died.  The cycle's seat is the one the game's first normal turn began at -- the rules
        # read the head of the row, which is the opening seat's only where the game opens with it; a game whose
        # first turn is another seat's (斗地主's landlord, 欢乐成双's first of the pair, an identity lord seated
        # elsewhere) counted its opening in a round before the first (2026-12-26, the user's report: 深鳞 fired
        # in the landlord's opening turn and 气旋 of the next turn did not see it, the first round having begun
        # between them)
        if not self._next_turn_extra:
            if self._round_anchor is None:
                self._round_anchor = player.seat_index
            boundary = min((item for item in self.live_players()),
                           key=lambda item: (item.seat_index - self._round_anchor) % len(self.state.players),
                           default=player)
            if player is boundary:
                self.state.round_number += 1
                yield from self.fire("round_started")          # 神速: the round opens before its first turn does
        self._environment_turn_begins()             # what each character may do once a turn (万象天境)
        self._next_turn_extra = False
        self._turn_counts[player.player_id] = self._turn_counts.get(player.player_id, 0) + 1
        self._kill_uses[player.player_id] = 0
        self._played_kill_this_turn.discard(player.player_id)
        self._jiu_used.pop(player.player_id, None)
        self._drunk.discard(player.player_id)
        self._luoyi_bonus.discard(player.player_id)
        self._used_skill_this_play = {item for item in self._used_skill_this_play if item[0] != player.player_id}
        self._rende_given[player.player_id] = 0
        self._rende_heal_used.discard(player.player_id)
        self._used_any.discard(player.player_id)
        self.state.phase = GamePhase.PREPARATION
        self._append_log(f"{self._hero_name(player)}的回合开始。")
        self._phase_serial += 1
        yield from self.fire("turn_started", player=player.player_id)
        if self.finished:
            return False
        if (yield from self._run_preparation(player)):
            return False
        if self._turn_ending:
            return self._cut_turn(player)
        if self.finished or not player.alive:
            return False
        # a skill queued an extra play at the turn's start (换挡): it is played NOW, before the judgement,
        # and the turn's own judgement, draw and play follow it (2026-12-18, the user's word: 先摸1牌，然后
        # 额外的出牌阶段，然后正式的判定、摸牌、出牌).  A queue made during a play phase (轻身) is still
        # consumed where that phase ends.
        while (not self.finished and player.alive and not self._turn_ending
               and self._extra_plays.get(player.player_id, 0)):
            self._extra_plays[player.player_id] -= 1
            self._append_log(f"{self._hero_name(player)}执行一个额外的出牌阶段。")
            self.state.phase = GamePhase.PLAY
            self._play_serial += 1
            self._phase_serial += 1
            yield from self.fire("play_started", only=player.player_id)
            if self.finished or not player.alive or self._turn_ending:
                break
            if self.is_human_current_player() and not self._play_ending:
                self._extra_play_first = True      # the turn's own phases follow this play
                return False                       # the extra play is the person's to play
            yield from self._run_ai_play(player)
            yield from self.fire("play_ended", only=player.player_id)
            self._expire("play")
        if self._turn_ending:
            return self._cut_turn(player)
        if self.finished or not player.alive:
            return False
        return (yield from self._turn_phases(player))

    def _run_preparation(self, player: PlayerState) -> Generator[Any, Any, bool]:
        """The preparation phase itself: the skills of the preparation, the moment, the environments (True: the
        game ended or the player died).  时光 runs it a second time where it turns the judgement into it."""
        yield from self._preparation_skills(player)
        if self.finished or not player.alive:
            return True
        yield from self.fire("preparation", only=player.player_id)
        yield from self._environment_preparation(player)
        return bool(self.finished or not player.alive)

    def _turn_phases(self, player: PlayerState) -> Generator[Any, Any, bool]:
        """The turn's own phases after its start: judgement, draw, and the handoff to the play phase (True:
        the turn was cut on the way; False: the play phase is the player's, or was skipped to the discard).
        帝牙卢卡's 时光 (the pack L00) may turn the phase that is coming into the one before it, once a round;
        the tail of the turn (弃牌←出牌) is not among its boundaries (``docs/CHANGELOG.md``)."""
        replaced_judgment = False
        if (self._has_skill(player.player_id, "shiguang")
                and not self.times_used(player.player_id, "shiguang", "round")):
            answer = yield from self._ask(player.player_id, "shiguang", "时光",
                                          "可将改为执行其上一个阶段（准备阶段）。",
                                          (ChoiceOption("yes", "改为执行准备阶段", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                self.count_use(player.player_id, "shiguang", "round")
                self._append_log(f"{self._hero_name(player)}发动时光，改为执行准备阶段。")
                replaced_judgment = True
                if (yield from self._run_preparation(player)):
                    return False
                if self._turn_ending:
                    return self._cut_turn(player)
        if not replaced_judgment:
            self.state.phase = GamePhase.JUDGMENT
            yield from self._resolve_judgment_zone(player)
            if self.finished or not player.alive:
                return False
            if self._turn_ending:
                return self._cut_turn(player)
        self.state.phase = GamePhase.DRAW
        skip_the_draw = False
        if (self._has_skill(player.player_id, "shiguang")
                and not self.times_used(player.player_id, "shiguang", "round")):
            answer = yield from self._ask(player.player_id, "shiguang", "时光",
                                          "可将改为执行其上一个阶段（判定阶段）。",
                                          (ChoiceOption("yes", "改为执行判定阶段", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                self.count_use(player.player_id, "shiguang", "round")
                self._append_log(f"{self._hero_name(player)}发动时光，改为执行判定阶段。")
                self.state.phase = GamePhase.JUDGMENT
                yield from self._resolve_judgment_zone(player)
                if self.finished or not player.alive:
                    return False
                if self._turn_ending:
                    return self._cut_turn(player)
                skip_the_draw = True
        if not skip_the_draw and self.flag(player.player_id, "huisu_skip_draw"):
            # 回溯 (帝牙卢卡, the pack L00): the -1 was taken where the damage came; the draw is what is skipped
            self.set_flag(player.player_id, "huisu_skip_draw", None)
            self._append_log(f"{self._hero_name(player)}发动回溯，跳过摸牌阶段。")
            skip_the_draw = True
        if skip_the_draw:
            pass                        # the phase was turned (时光) or skipped (回溯): no cards are drawn
        elif (yield from self._draw_phase_body(player)):
            return
        if self._turn_ending:
            return self._cut_turn(player)
        turned_to_draw = False
        if (player.player_id not in self._skip_play
                and self._has_skill(player.player_id, "shiguang")
                and not self.times_used(player.player_id, "shiguang", "round")):
            answer = yield from self._ask(player.player_id, "shiguang", "时光",
                                          "可将改为执行其上一个阶段（摸牌阶段）。",
                                          (ChoiceOption("yes", "改为执行摸牌阶段", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                self.count_use(player.player_id, "shiguang", "round")
                self._append_log(f"{self._hero_name(player)}发动时光，改为执行摸牌阶段。")
                if (yield from self._draw_phase_body(player)):
                    return
                turned_to_draw = True
        if player.player_id in self._skip_play:
            self._skip_play.discard(player.player_id)
            # the card itself was judged and thrown away before this: the line names the effect, not a card
            self._append_log(f"{self._hero_name(player)}因【乐不思蜀】跳过出牌阶段。")
            self.state.phase = GamePhase.DISCARD
        elif turned_to_draw:
            self.state.phase = GamePhase.DISCARD
        else:
            self.state.phase = GamePhase.PLAY
            self._play_serial += 1
            self._phase_serial += 1
            yield from self.fire("play_started", only=player.player_id)
        return False

    def _draw_phase_body(self, player: PlayerState) -> Generator[Any, Any, bool]:
        """The draw phase itself: what the skills make of it (远视, 突袭, 裸衣, 英姿), then the cards.  True where
        the turn stops here: the game ended or the deck ran out."""
        first_turn_draw = MODE_BY_ID[self.state.mode_id].first_turn_draw_count
        draw_count = (first_turn_draw if first_turn_draw is not None and self.state.turn_number == 1 else 2)
        replaced_draw = False
        if player.player_id in self._skip_draw:
            self._skip_draw.discard(player.player_id)
            self._append_log(f"兵粮寸断使{self._hero_name(player)}跳过本回合摸牌阶段。")
            if self._turn_ending:
                return self._cut_turn(player)
            # the handoff to the play phase is the caller's, as it is after any draw: 时光's question comes first
            # there and a 乐不思蜀 judged for this same turn is heard.  (On master, from the day the deck 军争 joined
            # until 2026-12-24, this branch began the play phase itself: a seat whose indulgence was judged for the
            # same turn played all the same, and skipped its play phase a turn late.)
            return False
        if self.hooked("draw_phase", "skip_draw"):
            # the skills of the player have their say on its draw phase: how many cards, or none (远视)
            self._phase_serial += 1
            said = yield from self.fire("draw_phase", only=player.player_id, count=draw_count, skip=False)
            draw_count, replaced_draw = max(0, int(said.count)), bool(said.skip)
            skipping = self.so_is("skip_draw", player=player.player_id) if self.hooked("skip_draw") else None
            if skipping is not None and not replaced_draw:
                # a skill says the player draws nothing this turn (远视)
                draw_count, replaced_draw = 0, True
                self._append_log(f"{self._hero_name(player)}发动{skipping[0].name}，跳过摸牌阶段。")
        if not replaced_draw and self._has_skill(player.player_id, "tuxi"):
            targets = tuple(item for item in self.live_players()
                            if item.player_id != player.player_id and self._free_hand(item.player_id))
            if targets:
                answer = yield from self._ask(player.player_id, "tuxi", "突袭",
                                              "可放弃本阶段正常摸牌，改为从一至两名有手牌的角色处各随机获得一张。",
                                              (ChoiceOption("yes", "发动突袭", "yes"),
                                               ChoiceOption("pass", "不发动", "pass")))
                if answer == "yes":
                    target_options = tuple(ChoiceOption(f"target:{item.player_id}", self._hero_name(item), "target", item.player_id)
                                           for item in targets)
                    chosen = yield from self._ask(player.player_id, "tuxi_targets", "突袭",
                                                  "先选择一至两名目标，再依次随机取得其手牌。",
                                                  target_options, min_choices=1, max_choices=min(2, len(target_options)))
                    selected_ids = (chosen,) if isinstance(chosen, str) else chosen
                    selected_targets = tuple(option.value for option in target_options if option.choice_id in selected_ids)
                    for target_id in selected_targets:
                        hand_cards = self._free_hand(target_id)          # not a card marked 切裂
                        if not hand_cards:
                            continue
                        card_id = self.state.random_stream.choice(hand_cards)
                        yield from self._move_with_loss_triggers(card_id, player.hand_zone_id,
                                                                owner_id=player.player_id,
                                                                controller_id=player.player_id,
                                                                visibility=Visibility.OWNER_ONLY)
                        self._append_log(f"张辽发动突袭，从{self._hero_name(self._player(target_id))}处随机获得一张手牌。",
                                         private_to=(player.player_id,))
                        if self.finished:
                            return True
                    replaced_draw = True
        if not replaced_draw and self._has_skill(player.player_id, "luoyi"):
            answer = yield from self._ask(player.player_id, "luoyi", "裸衣",
                                          "可令本摸牌阶段少摸一张；本回合出牌阶段杀和自己造成的决斗伤害+1。",
                                          (ChoiceOption("yes", "发动裸衣", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                draw_count = max(0, draw_count - 1)
                self._luoyi_bonus.add(player.player_id)
                self._append_log("许褚发动裸衣，本摸牌阶段少摸一张。")
        if not replaced_draw and self._has_skill(player.player_id, "yingzi"):
            choices = (
                ChoiceOption("yes", "发动英姿，额外摸一张", "yes"),
                ChoiceOption("no", "不发动", "pass"),
            )
            answer = yield from self._ask(player.player_id, "yingzi", "英姿", "摸牌阶段可额外摸一张牌。", choices)
            if answer == "yes":
                draw_count += 1
                self._append_log(f"{self._hero_name(player)}发动英姿。")
        if not replaced_draw:
            drawn = self._draw_cards(draw_count, f"{self._hero_name(player)}摸牌阶段")
            if drawn is None:
                return True
            for card_id in drawn:
                self._move(card_id, player.hand_zone_id, owner_id=player.player_id,
                           controller_id=player.player_id, visibility=Visibility.OWNER_ONLY)
            self._append_log(f"{self._hero_name(player)}摸了{draw_count}张牌。", private_to=(player.player_id,))
            if drawn:
                # the draw phase is shown: the backs of the drawn cards fly from the deck to the seat (2026-12-18,
                # the user's word, the page's word for the count is the stage's).  The cards themselves are private,
                # so the cue carries none -- the pages fly backs, and my own page reads the faces off my hand.
                yield from self._present_action("draw", player.player_id, label=f"摸了{draw_count}张牌")
            yield from self.fire("cards_obtained", only=player.player_id, cards=tuple(drawn), how="draw_phase")
        return False

    def _cut_turn(self, player: PlayerState) -> bool:
        """A skill ended the turn where it is: the phases left are not played."""
        self._turn_ending = False
        self.state.phase = GamePhase.END
        self._append_log(f"{self._hero_name(player)}的回合立即结束。")
        return True

    def _preparation_skills(self, player: PlayerState) -> Generator[Any, Any, None]:
        player_id = player.player_id
        if (self.state.mode_id == "happy_pair" and player.seat_index == 3
                and self.state.round_number == 1 and "feiyang" not in self.skills_of(player_id)):
            # 欢乐成双: the fourth seat holds 飞扬 for the first round.  It is granted here, at its first
            # preparation, and expires when the turn ends: a judgement comes only in one's own turn, so holding it
            # for the turn is holding it for the round (the mode's skills are of the data, not the rules' registry)
            gained = player.flags.setdefault("skills", {"gained": {}}).setdefault("gained", {})
            if "feiyang" not in gained:
                gained["feiyang"] = ("turn",)
                self._append_log(f"{self._hero_name(player)}获得【飞扬】（首轮）。")
                self._skills_dirty = True
        if "bahu" in self.skills_of(player_id):        # granted by the mode: the hero's own list does not name it
            drawn = self._draw_cards(1, "跋扈")
            for card_id in drawn or ():
                self._move(card_id, player.hand_zone_id, owner_id=player.player_id,
                           controller_id=player.player_id, visibility=Visibility.OWNER_ONLY)
            if drawn:
                self._append_log(f"{self._hero_name(player)}【跋扈】额外摸一张牌。", cards=tuple(drawn))
        if self._has_skill(player_id, "guanxing"):
            answer = yield from self._ask(player_id, "guanxing", "观星",
                                          "可查看牌堆顶至多五张牌，并选择牌堆顶顺序。",
                                          (ChoiceOption("yes", "发动观星", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                yield from self._resolve_guanxing(player_id)
                if self.finished:
                    return
        if self._has_skill(player_id, "luoshen"):
            answer = yield from self._ask(player_id, "luoshen", "洛神",
                                          "可进行判定；黑色获得判定牌并可继续，红色或主动停止时结束。",
                                          (ChoiceOption("yes", "发动洛神", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            while answer == "yes" and not self.finished and player.alive:
                result = yield from self._judge(player_id, "洛神")
                if result is None or self.finished:
                    return
                if self._color(result) == "black":
                    if result in self._zone("resolving").card_ids:
                        self._move(result, player.hand_zone_id, owner_id=player_id,
                                   controller_id=player_id, visibility=Visibility.OWNER_ONLY)
                    self._append_log("甄姬发动洛神，获得黑色最终判定牌。", private_to=(player_id,))
                    yield from self.fire("cards_obtained", only=player_id, cards=(result,), how="skill")
                    answer = yield from self._ask(player_id, "luoshen", "洛神",
                                                  "本次最终判定为黑色；可继续判定或停止。",
                                                  (ChoiceOption("yes", "继续洛神判定", "yes"),
                                                   ChoiceOption("pass", "停止", "pass")))
                else:
                    self._append_log("洛神最终判定为红色，判定牌不被获得。")
                    yield from self._settle_judgment(player_id, result)
                    break

    def _resolve_guanxing(self, player_id: str) -> Generator[Any, Any, None]:
        count = min(len(self.live_players()), 5)
        revealed = self._draw_cards(count, "诸葛亮观星查看牌")
        if revealed is None:
            return
        for card_id in revealed:
            self.state.cards[card_id].visibility = Visibility.OWNER_ONLY
        self._append_log("诸葛亮观星查看：" + "、".join(self._card_label(item) for item in revealed) + "。",
                         private_to=(player_id,))
        remaining = list(revealed)
        top_order: list[str] = []
        while remaining and not self.finished:
            options = (ChoiceOption("done", "将剩余牌按原顺序置于牌堆底", "done"),) + tuple(
                ChoiceOption(f"top:{card_id}", f"下一张牌堆顶：{self._card_label(card_id)}", "top", card_id)
                for card_id in remaining
            )
            # the context says what was looked at and what is on top already: a page's tray shows the whole of it
            answer = yield from self._ask(player_id, "guanxing_order", "观星排序",
                                          "逐张选择要置于牌堆顶的顺序；完成后剩余牌按原顺序置底。", options,
                                          context={"pool": tuple(revealed), "top": tuple(top_order)})
            if answer == "done":
                break
            card_id = answer.removeprefix("top:")
            if card_id in remaining:
                top_order.append(card_id)
                remaining.remove(card_id)
        bottom_order: list[str] = []
        while remaining and not self.finished:
            options = tuple(
                ChoiceOption(f"bottom:{card_id}", f"下一张牌堆底：{self._card_label(card_id)}", "bottom", card_id)
                for card_id in remaining
            )
            answer = yield from self._ask(player_id, "guanxing_bottom_order", "观星排序",
                                          "选择剩余牌依次置于牌堆底的顺序。", options,
                                          context={"pool": tuple(revealed), "top": tuple(top_order)})
            card_id = answer.removeprefix("bottom:")
            if card_id in remaining:
                bottom_order.append(card_id)
                remaining.remove(card_id)
        if self.finished:
            for card_id in revealed:
                if card_id in self._zone("resolving").card_ids:
                    self._discard_card(card_id)
            return
        draw = self._zone("draw_pile")
        for card_id in reversed(top_order):
            self._move(card_id, draw.zone_id, owner_id=None, controller_id=None,
                       visibility=Visibility.HIDDEN)
            draw.card_ids.remove(card_id)
            draw.card_ids.insert(0, card_id)
        for card_id in bottom_order:
            self._move(card_id, draw.zone_id, owner_id=None, controller_id=None,
                       visibility=Visibility.HIDDEN)
        self._append_log(f"观星将{len(top_order)}张按指定顺序置于牌堆顶，其余{len(bottom_order)}张置于牌堆底。",
                         private_to=(player_id,))

    def _resolve_end_skills(self, player: PlayerState) -> Generator[Any, Any, None]:
        self.state.phase = GamePhase.END
        if player.alive and self._has_skill(player.player_id, "biyue"):
            answer = yield from self._ask(player.player_id, "biyue", "闭月",
                                          "结束阶段可摸一张牌。",
                                          (ChoiceOption("yes", "发动闭月", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes" and not self.finished:
                drawn = self._draw_cards(1, "貂蝉闭月")
                if drawn is None:
                    return
                self._move(drawn[0], player.hand_zone_id, owner_id=player.player_id,
                           controller_id=player.player_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("貂蝉发动闭月，摸一张牌。", private_to=(player.player_id,))
                yield from self.fire("cards_obtained", only=player.player_id, cards=tuple(drawn), how="skill")
        if player.alive:
            self._phase_serial += 1
            yield from self.fire("turn_ended", player=player.player_id)
            self._last_end_serial = self._phase_serial      # the end phase is closed: what a skill saw after this
            # is "自上个结束阶段结束以来" (the draft's windows), what it saw before is not
            yield from self._environment_end(player)         # the environments of the end of the turn (万象天境)

    def _run_ai_play(self, player: PlayerState) -> Generator[Any, Any, None]:
        iterations = 0
        while (not self.finished and player.alive and self.state.phase is GamePhase.PLAY
               and not self._turn_ending and not self._play_ending):
            yield from self.settle()
            actions = self.available_actions(player.player_id)
            policy = self._ai_for(player.player_id)
            action = policy.choose_action(self.observation_for(player.player_id), actions)
            offered_ids = {candidate.action_id for candidate in actions}
            valid = bool(action and action.action_id in offered_ids
                         and action.intent.actor_id == player.player_id
                         and self.is_legal_intent(action.intent))
            if action is not None and not valid:
                self.ai_issues.append(AIExecutionIssue(
                    player.player_id, self.state.turn_number, "play",
                    (action.action_id,), "selected_action_not_in_legal_action_set",
                ))
                action = next((candidate for candidate in actions
                               if candidate.intent.actor_id == player.player_id
                               and self.is_legal_intent(candidate.intent)), None)
            if action is None:
                break
            yield from self._event("ai_action", player.player_id, self._resolve_intent(action.intent))
            iterations += 1
            if self.display_pacing_enabled and not self._fast_forward and not self.finished:
                yield _DISPLAY_PAUSE
            if iterations >= 12:
                self._append_log("AI本回合操作达到安全上限，进入弃牌阶段。")
                break

    def _finish_human_turn(self) -> Generator[Any, Any, None]:
        player = self.current_player
        if player is None:
            return
        if player.alive:
            yield from self.fire("play_ended", only=player.player_id)
        self._play_ending = False                  # the phase is over: the flag was a skill's one-shot (突袭)
        self._expire("play")
        if not self.finished and player.alive and not self._turn_ending and self._extra_plays.get(player.player_id, 0):
            # a skill granted a play phase more (轻身): the person is in the play phase again
            self._extra_plays[player.player_id] -= 1
            self._append_log(f"{self._hero_name(player)}执行一个额外的出牌阶段。")
            self.state.phase = GamePhase.PLAY
            self._play_serial += 1
            self._phase_serial += 1
            yield from self.fire("play_started", only=player.player_id)
            if not self._turn_ending:
                return
        if self._turn_ending:
            # a skill ended the turn in the person's play phase: no discard phase and no skills of the end
            self._turn_ending = False
            self._append_log(f"{self._hero_name(player)}的回合立即结束。")
            self._end_turn(player)
            self._advance_current_player()
            yield from self._continue_until_human()
            return
        if self._extra_play_first:
            # the play that just ended was a turn-start extra one (换挡): the turn's own judgement, draw and
            # play follow it (2026-12-18, the user's word)
            self._extra_play_first = False          # cleared whatever stands: a stale one would hijack a later turn
            if not self.finished and player.alive:
                cut = yield from self._turn_phases(player)
                if not cut and self.state.phase is GamePhase.PLAY:
                    return                          # the play of the turn itself is the person's to play
                if cut:
                    # a card turned the turn over on the way: no discard phase and no skills of the end
                    self._end_turn(player)
                    self._advance_current_player()
                    yield from self._continue_until_human()
                    return
                # the play was skipped (乐不思蜀): what follows is the turn's own tail, as the lines below run it
        self.state.phase = GamePhase.DISCARD
        yield from self._discard_phase(player)
        if self.finished:
            return
        yield from self._resolve_end_skills(player)
        if self.finished:
            return
        self._end_turn(player)
        self._advance_current_player()
        yield from self._continue_until_human()
    def _discard_phase(self, player: PlayerState) -> Generator[Any, Any, None]:
        if self.finished or not player.alive:
            return
        self.state.phase = GamePhase.DISCARD
        # what may be thrown away: not a card marked 切裂 (利刃), which is not lost and so is not counted
        hand = tuple(card_id for card_id in self._zone(player.hand_zone_id).card_ids
                     if not self._is_cut(player.player_id, card_id))
        limit = player.hp
        if self.hooked("hand_limit", "extra_discard", "discard_phase"):
            # the skills say how many cards the player may keep, and may have their say on its discard phase
            self._phase_serial += 1
            excess = max(0, len(hand) - self.modify("hand_limit", player.hp, player=player.player_id)) \
                + self.modify("extra_discard", 0, player=player.player_id)
            said = yield from self.fire("discard_phase", only=player.player_id, excess=excess, cancel=False)
            if said.cancel:
                self._append_log(f"{self._hero_name(player)}的弃牌阶段被取消。")
                return
            excess = max(0, int(said.excess))
        else:
            excess = max(0, len(hand) - limit)
        excess = min(excess, len(hand))         # no more than there is to throw away (静电 may owe what is not there)
        if excess == 0:
            return
        if (self._has_skill(player.player_id, "keji")
                and player.player_id not in self._played_kill_this_turn):
            answer = yield from self._ask(player.player_id, "keji", "克己",
                                          "本回合出牌阶段没有使用或打出过杀；可跳过弃牌阶段。",
                                          (ChoiceOption("yes", "发动克己，跳过弃牌阶段", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                self._append_log("吕蒙发动克己，跳过弃牌阶段。")
                return
        options = tuple(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id) for card_id in hand)
        if player.control is ControlType.HUMAN and player.player_id == "P1" and player.alive:
            choices = yield from self._ask(player.player_id, "discard", "弃牌阶段", f"手牌上限{limit}张；当前{len(hand)}张，还需弃置{excess}张。", options, min_choices=excess, max_choices=excess)
        else:
            view = self.observation_for(player.player_id)
            request = DecisionRequest("discard", player.player_id, "弃牌", "", options, excess, excess)
            choices = self._choose_ai_option(view, request)
            if isinstance(choices, str):
                choices = (choices,)
        if isinstance(choices, str):
            choices = (choices,)
        discarded = []
        for choice in choices:
            card_id = next(option.value for option in options if option.choice_id == choice)
            discarded.append(card_id)
            yield from self._discard_with_loss_triggers(card_id)
        # 每一张被弃置的牌都在战报里（2026-12-13，用户的第七份清单）：它是什么，不再只是几张
        self._append_log(f"{self._hero_name(player)}弃置{excess}张牌：{'、'.join('【' + self._definition(item).name + '】' for item in discarded)}。",
                         cards=tuple(discarded))
        # the discard phase is shown: the discarded cards fly from their seat to the pile (2026-12-18, the user's
        # word).  They are public in the pile, so the cue carries them and the stage shows them
        if discarded:
            yield from self._present_action("discard", player.player_id, card_ids=tuple(discarded),
                                            label=f"弃置{len(discarded)}张牌")
        if discarded and not self.finished:
            # the news every table hears (no only=): the legendary skills of the pack L00 read the hand another
            # seat threw away (地控's third choice); the costs a seat paid and the cards others took from it are
            # not here -- its window is the discard phase alone (``docs/CHANGELOG.md``)
            yield from self.fire("hand_lost", player=player.player_id, count=len(discarded))

    def _end_turn(self, player: PlayerState) -> None:
        if self.finished:
            return
        self._expire("turn")
        self._drunk.discard(player.player_id)          # the 酒 strengthens the 杀 of its own turn alone
        self.state.phase = GamePhase.END
        self._append_log(f"{self._hero_name(player)}的回合结束。")
        self._environment_turn_ends(player.player_id)        # counted by turns, after the effects of the end

    def _advance_current_player(self) -> None:
        living = self.live_players()
        if not living:
            self._finish("draw", "no_survivors", "没有存活角色，对局平局。")
            return
        while self._extra_turns:
            # a skill granted a turn to a player (忍气, 猛火): it is taken before the next player's, and it
            # does not advance the round (the draft's 1.1: an extra turn is counted on its own)
            extra = self._extra_turns.pop(0)
            if self._player(extra).alive:
                self.state.current_player_id = extra
                self.state.phase = GamePhase.PREPARATION
                self._next_turn_extra = True
                return
        self._next_turn_extra = False
        if self.state.current_player_id not in {player.player_id for player in living}:
            self.state.current_player_id = living[0].player_id
            return
        index = next(i for i, player in enumerate(living) if player.player_id == self.state.current_player_id)
        self.state.current_player_id = living[(index + 1) % len(living)].player_id
        self.state.phase = GamePhase.PREPARATION

    def _resolve_intent(self, intent: ActionIntent) -> Generator[Any, Any, None]:
        yield from self._event("resolve_action", intent.actor_id, self._resolve_intent_inner(intent))
        if self._depth == 0:
            self._expire("resolution")           # what was gained until this was over (替代) is gone

    def _resolve_intent_inner(self, intent: ActionIntent) -> Generator[Any, Any, None]:
        if not self.is_legal_intent(intent):
            self._append_log("所选操作在确认时已不合法，未支付代价。")
            return
        played, self._played = self._played, False
        actor = self._player(intent.actor_id)
        skill = intent.skill_id
        named = self.skill_named(skill)
        # the person's button started a skill of the wild kingdom (a 段 is to be asked, or the skill's own first
        # question): it counts and it is among the public actions when it is first answered something or its first 段
        # is confirmed, not before -- 取消, and it was not used (``rules.run_skill``).  The computer's answer for the
        # person's seat starts it as any computer's does
        opened = named is not None and intent.card_id is None and not played
        if not opened:
            self._record_public_action(intent)
        if named is not None and intent.card_id is None:
            # a skill of the wild kingdom: it asks for what it needs itself (``engine/skills``)
            used = yield from self.run_skill(named, actor.player_id,
                                             intent.target_ids[0] if intent.target_ids else None,
                                             target_ids=intent.target_ids or None, intent=intent if opened else None)
            if used and not self.finished:
                final_log = next((log.text for log in reversed(self.logs) if not log.private_to), "")
                yield from self._present_action("result", actor.player_id, label=final_log)
            return
        if skill == "rende":
            selected_cards = intent.cost_card_ids
            if intent.choice == "choose":
                options = tuple(ChoiceOption(f"rende:{card_id}", self._card_label(card_id), "give", card_id)
                                for card_id in self._free_hand(actor.player_id))
                answer = yield from self._ask(actor.player_id, "rende_cards", "仁德", "选择任意张手牌交给目标角色。", options,
                                               min_choices=1, max_choices=len(options), context={"target_id": intent.target_ids[0]})
                selected_ids = (answer,) if isinstance(answer, str) else answer
                selected_cards = tuple(option.value for option in options if option.choice_id in selected_ids)
            count = len(selected_cards)
            for card_id in selected_cards:
                yield from self._move_with_loss_triggers(
                    card_id, self._player(intent.target_ids[0]).hand_zone_id,
                    owner_id=intent.target_ids[0], controller_id=intent.target_ids[0],
                    visibility=Visibility.OWNER_ONLY)
            self._rende_given[actor.player_id] = self._rende_given.get(actor.player_id, 0) + count
            self._append_log(f"{self._hero_name(actor)}发动仁德，交给{self._hero_name(self._player(intent.target_ids[0]))}{count}张手牌。")
            if self._rende_given[actor.player_id] >= 2 and actor.player_id not in self._rende_heal_used:
                self._rende_heal_used.add(actor.player_id)
                yield from self.heal(actor.player_id, 1)
            return
        if skill == "zhiheng":
            self._used_skill_this_play.add((actor.player_id, skill))
            selected_cards = intent.cost_card_ids
            if intent.choice == "choose":
                candidates = (*self._free_hand(actor.player_id), *self._free_equipment(actor.player_id))
                options = tuple(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id)
                                for card_id in candidates)
                answer = yield from self._ask(actor.player_id, "zhiheng_cards", "制衡", "选择一张或多张手牌与／或装备弃置。", options,
                                               min_choices=1, max_choices=len(options))
                selected_ids = (answer,) if isinstance(answer, str) else answer
                selected_cards = tuple(option.value for option in options if option.choice_id in selected_ids)
            count = len(selected_cards)
            yield from self._discard_many_with_loss_triggers(tuple(selected_cards))
            if self.finished:
                return
            self._append_log(f"{self._hero_name(actor)}发动制衡，弃置{count}张牌（{'、'.join('【' + self._definition(item).name + '】' for item in selected_cards)}）并摸牌。",
                             cards=tuple(selected_cards))
            drawn = self._draw_cards(count, "孙权制衡")
            if drawn is None:
                return
            for card_id in drawn:
                self._move(card_id, actor.hand_zone_id, owner_id=actor.player_id,
                           controller_id=actor.player_id, visibility=Visibility.OWNER_ONLY)
            yield from self.fire("cards_obtained", only=actor.player_id, cards=tuple(drawn), how="skill")
            return
        if skill == "fanjian":
            self._used_skill_this_play.add((actor.player_id, skill))
            yield from self._resolve_fanjian(actor.player_id, intent.target_ids[0])
            return
        if skill == "qingnang":
            self._used_skill_this_play.add((actor.player_id, skill))
            options = tuple(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id)
                            for card_id in self._free_hand(actor.player_id))
            choice = yield from self._ask(actor.player_id, "qingnang_cost", "青囊",
                                          "弃置一张手牌并令一名受伤角色回复1点体力。", options)
            cost_id = choice.removeprefix("discard:")
            yield from self._discard_with_loss_triggers(cost_id)
            if not self.finished and self._player(intent.target_ids[0]).alive:
                yield from self.heal(intent.target_ids[0], 1)
                self._append_log(f"华佗发动青囊，{self._hero_name(self._player(intent.target_ids[0]))}回复1点体力。")
            return
        if skill == "kurou":
            actor.hp -= 1
            self._append_log(f"黄盖发动苦肉，失去1点体力（当前{actor.hp}）。")
            if actor.hp <= 0:
                rescued = yield from self._rescue(actor.player_id)
                if not rescued:
                    yield from self._player_dies(actor.player_id, None)
            if self.finished or not actor.alive:
                return
            drawn = self._draw_cards(2, "黄盖苦肉")
            if drawn is None:
                return
            for card_id in drawn:
                self._move(card_id, actor.hand_zone_id, owner_id=actor.player_id,
                           controller_id=actor.player_id, visibility=Visibility.OWNER_ONLY)
            self._append_log("黄盖苦肉存活，摸两张牌。", private_to=(actor.player_id,))
            yield from self.fire("cards_obtained", only=actor.player_id, cards=tuple(drawn), how="skill")
            return
        if skill == "jieyin":
            self._used_skill_this_play.add((actor.player_id, skill))
            selected_cards = intent.cost_card_ids
            if intent.choice == "choose":
                options = tuple(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id)
                                for card_id in self._free_hand(actor.player_id))
                answer = yield from self._ask(actor.player_id, "jieyin_cost", "结姻",
                                              "选择两张手牌弃置。", options, min_choices=2, max_choices=2)
                selected = (answer,) if isinstance(answer, str) else answer
                selected_cards = tuple(option.value for option in options if option.choice_id in selected)
            yield from self._discard_many_with_loss_triggers(tuple(selected_cards))
            if self.finished:
                return
            target = self._player(intent.target_ids[0])
            yield from self.heal(actor.player_id, 1)
            if target.alive:
                yield from self.heal(target.player_id, 1)
            self._append_log(f"孙尚香发动结姻，自己与{self._hero_name(target)}各回复1点体力。")
            return
        if skill == "lijian":
            self._used_skill_this_play.add((actor.player_id, skill))
            yield from self._discard_with_loss_triggers(intent.cost_card_ids[0])
            if self.finished:
                return
            other_by_initiator = {
                target_id: next(item for item in intent.target_ids if item != target_id)
                for target_id in intent.target_ids
            }
            initiator_options = tuple(
                ChoiceOption(f"initiator:{target_id}", f"由{self._hero_name(self._player(target_id))}发起决斗", "target", target_id)
                for target_id in intent.target_ids
                if not (self._has_skill(other_by_initiator[target_id], "kongcheng")
                        and not self._zone(self._player(
                            other_by_initiator[target_id]).hand_zone_id).card_ids)
            )
            initiator_choice = yield from self._ask(actor.player_id, "lijian_initiator", "离间",
                                                    "选择其中一名男性角色作为决斗发起方。", initiator_options)
            initiator = initiator_choice.removeprefix("initiator:")
            other = next(target_id for target_id in intent.target_ids if target_id != initiator)
            self._append_log(f"貂蝉发动离间，由{self._hero_name(self._player(initiator))}对{self._hero_name(self._player(other))}进行决斗。")
            # a duel no card makes: the skills hear of its target here (a card's duel is heard of where the card is used)
            yield from self.fire("card_targeted", source=initiator, target=other, kind="duel", cards=(), by="lijian")
            yield from self._resolve_duel(initiator, other, None)
            return
        if skill == "jijiang":
            provided = yield from self._resolve_jijiang_kill(
                actor.player_id, intent.target_ids[0], response=False)
            if provided:
                self._kill_uses[actor.player_id] = self._kill_uses.get(actor.player_id, 0) + 1
            elif not self.finished:
                self._used_skill_this_play.add((actor.player_id, "jijiang"))
            return

        is_wusheng = skill == "wusheng"
        is_longdan = skill == "longdan"
        is_spear = skill == "serpent_spear"
        is_qixi = skill == "qixi"
        is_guose = skill == "guose"
        card_id = intent.cost_card_ids[0] if (is_wusheng or is_longdan or is_spear or is_qixi or is_guose) else intent.card_id
        if (skill is None and intent.choice == "recast"
                and (self._definition(card_id).kind_id in ("iron_chain", *TRICKS_OF_THE_PACK)
                     or self._definition(card_id).category is CardCategory.ENVIRONMENT)):
            yield from self._resolve_recast(actor, card_id)
            return
        material_ids = intent.cost_card_ids if is_spear else (card_id,)
        definition = self._definition(card_id)
        kill_target_ids = intent.target_ids
        if (skill is None and is_kill_kind(definition.kind_id)
                and len(self._zone(actor.hand_zone_id).card_ids) == 1
                and self._has_equipment(actor.player_id, "halberd") and not intent.named_targets):
            # the seats came named with the answer (the page's play): these are all of them
            if len(intent.target_ids) > 1:
                locked = set(intent.target_ids)
                kill_target_ids = tuple(item.player_id for item in self._clockwise_order(actor.player_id)
                                         if item.player_id in locked)
                self._append_log(f"方天画戟锁定{len(kill_target_ids)}名目标，按行动顺序结算。")
        if (skill is None and is_kill_kind(definition.kind_id)
                and len(self._zone(actor.hand_zone_id).card_ids) == 1
                and self._has_equipment(actor.player_id, "halberd") and not intent.named_targets):
            extra_candidates = tuple(target_id for target_id in self.kill_targets(actor.player_id)
                                     if target_id != intent.target_ids[0])
            if extra_candidates:
                options = tuple(ChoiceOption(f"target:{target_id}", self._hero_name(self._player(target_id)), "target", target_id)
                                for target_id in extra_candidates)
                chosen = yield from self._ask(actor.player_id, "halberd_targets", "方天画戟",
                                              "此杀是最后一张手牌，可再选择至多两名合法目标；不选则只结算原目标。",
                                              options, min_choices=0, max_choices=min(2, len(options)))
                selected = (chosen,) if isinstance(chosen, str) else chosen
                extras = tuple(option.value for option in options if option.choice_id in selected)
                locked = set((*kill_target_ids, *extras))
                kill_target_ids = tuple(item.player_id for item in self._clockwise_order(actor.player_id)
                                         if item.player_id in locked)
                self._append_log(f"方天画戟锁定{len(kill_target_ids)}名目标，按行动顺序结算。")
        if is_spear:
            for material_id in material_ids:
                if material_id in self._zone(actor.hand_zone_id).card_ids:
                    yield from self._move_with_loss_triggers(material_id, "resolving", owner_id=actor.player_id,
                                                            controller_id=actor.player_id, visibility=Visibility.PUBLIC)
        elif card_id in self._zone(actor.equipment_zone_id).card_ids or card_id in self._zone(actor.hand_zone_id).card_ids:
            yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=actor.player_id,
                                                    controller_id=actor.player_id, visibility=Visibility.PUBLIC)
        if self.finished:
            for material_id in material_ids:
                if self._zone("resolving").card_ids.count(material_id):
                    self._discard_card(material_id)
            return
        # as what a skill of the wild kingdom lets the card be used (技师: a 杀 as a 决斗), or as what every such
        # card of the hand is for one (全力: a card that deals damage is a 杀)
        as_kind = intent.choice if named is not None else None
        own_kind = self.card_is(actor.player_id, card_id) if self.hooked("card_is") else definition.kind_id
        display_kind = ("sha" if (is_wusheng or is_longdan or is_spear) else "dismantle" if is_qixi
                        else "indulgence" if is_guose else as_kind or own_kind)
        display_name = CARD_KIND_BY_ID[display_kind].name
        skill_label = ("武圣" if is_wusheng else "龙胆" if is_longdan else "丈八蛇矛" if is_spear else "奇袭" if is_qixi
                       else "国色" if is_guose else named.name if named is not None else None)
        if named is not None:
            # a card used as another kind by a skill of the wild kingdom (技师: a 杀 as a 决斗)
            self._append_log(f"{self._hero_name(actor)}发动{skill_label}，使用【{display_name}】。", cards=(card_id,))
        else:
            self._append_log(f"{self._hero_name(actor)}{'发动' + skill_label + '，' if skill_label else '使用'}【{display_name}】。",
                             cards=(card_id,))

        virtual_color = self._combined_card_color(intent.cost_card_ids) if is_spear else None
        yield from self._use_resolving_card(actor, card_id, tuple(material_ids), kill_target_ids, display_kind=display_kind,
                                            by=named.id if named is not None else skill, card_color_override=virtual_color,
                                            virtual_card=is_spear, area_choice=None if named is not None else intent.choice)

        final_log = next((log.text for log in reversed(self.logs) if not log.private_to), "")
        yield from self._present_action("result", actor.player_id, label=final_log)
        if self.state.event_stack:
            self._assert_invariants()
        for material_id in material_ids:
            if self._zone("resolving").card_ids.count(material_id):
                self._discard_card(material_id)

    def _use_resolving_card(self, actor: PlayerState, card_id: str, material_ids: tuple[str, ...], targets: tuple[str, ...], *,
                            display_kind: str, by: str | None = None, card_color_override: str | None = None,
                            virtual_card: bool = False, area_choice: str | None = None,
                            nature: str | None = None, counted: bool = True) -> Generator[Any, Any, None]:
        """What a card does once it has been used.  电气场地 draws for the third card used in a play phase once it is
        settled (``_environment_card_resolved``); 精神场地 has its say where the damage is dealt
        (``environment_prevents``), not where the card is used.  Where the pack is off it is the settling alone."""
        yield from self._settle_resolving_card(actor, card_id, material_ids, targets, display_kind=display_kind,
                                               by=by, card_color_override=card_color_override,
                                               virtual_card=virtual_card, area_choice=area_choice,
                                               nature=nature, counted=counted)
        if not self.finished:
            yield from self._environment_card_resolved(actor.player_id, display_kind)

    def _settle_resolving_card(self, actor: PlayerState, card_id: str, material_ids: tuple[str, ...], targets: tuple[str, ...], *,
                               display_kind: str, by: str | None = None, card_color_override: str | None = None,
                               virtual_card: bool = False, area_choice: str | None = None,
                               nature: str | None = None, counted: bool = True) -> Generator[Any, Any, None]:
        """What a card does once it has been used.  The card lies where a used card lies, with the other cards that
        stand for the same one (``material_ids``; a 杀 made of two cards); ``display_kind`` is what it is used as,
        ``targets`` whom it names (a 杀 may name several, answered in turn order), ``by`` the skill it was used by,
        ``area_choice`` the area of the target a 过河拆桥 or a 顺手牵羊 was aimed at where that was said already.
        ``nature``: the nature of the damage a deemed 杀 deals (no card to take it from); ``counted``: whether the
        use counts toward the once-per-phase limit of the 杀."""
        display_name = CARD_KIND_BY_ID[display_kind].name
        if nature is None and not virtual_card:
            nature = KILL_NATURE.get(display_kind)     # a real 火杀/雷杀 deals its own nature (2026-12-23)
        kill_target_ids = targets
        display_targets = kill_target_ids
        if display_kind in {"barbarians", "arrows", "harvest", "peach_garden"}:
            display_targets = tuple(player.player_id for player in self._clockwise_order(
                actor.player_id, include_start=display_kind in {"harvest", "peach_garden"}) if player.alive)
        elif display_kind in {"tao", "draw_two", "lightning", "substitute"}:
            display_targets = (actor.player_id,)
        elif display_kind == "borrow_sword":
            display_targets = kill_target_ids[:1]     # the trick is aimed at who holds the weapon; whom its 杀 is aimed at is not its target
        said = yield from self.fire("card_committed", player=actor.player_id, kind=display_kind, cards=tuple(material_ids),
                                   targets=display_targets, how="use", by=by)
        if self.finished or said.void:
            # a skill made the card void where it was used (分析)
            if said.void and not self.finished:
                self._append_log(f"【{display_name}】失效。")
                yield from self.fire("card_resolved", player=actor.player_id, kind=display_kind, cards=tuple(material_ids),
                                     targets=display_targets, how="use", by=by)
            for material_id in material_ids:
                if self._zone("resolving").card_ids.count(material_id):
                    self._discard_card(material_id)
            return
        self._used_any.add(actor.player_id)
        if CARD_KIND_BY_ID[display_kind].category is CardCategory.EQUIPMENT:
            # the card goes to a slot of its wielder the moment after (``_equip_card``): that cue shows the same card
            # and says the whole of it (装备【X】), so a stop for the using itself would only double the wait (the
            # user's seventh list, 2026-12-13: an equipment took two stops, 使用 then 装备, ~1.7 s at speed 1)
            pass
        else:
            yield from self._present_action("play", actor.player_id, card_ids=tuple(material_ids),
                                            target_ids=display_targets,
                                            label=f"{self._hero_name(actor)}使用【{display_name}】",
                                            effective_name=display_name)
        effective_kind = CARD_KIND_BY_ID.get(display_kind)
        if self._has_skill(actor.player_id, "jizhi") and effective_kind and effective_kind.subtype == "immediate":
            answer = yield from self._ask(actor.player_id, "jizhi", "集智",
                                          "使用非延时锦囊开始结算前，可摸一张牌。",
                                          (ChoiceOption("yes", "发动集智", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                drawn = self._draw_cards(1, "黄月英集智")
                if drawn is None:
                    if self._zone("resolving").card_ids.count(card_id):
                        self._discard_card(card_id)
                    return
                self._move(drawn[0], actor.hand_zone_id, owner_id=actor.player_id,
                           controller_id=actor.player_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("黄月英发动集智，摸一张牌。", private_to=(actor.player_id,))
                yield from self.fire("cards_obtained", only=actor.player_id, cards=tuple(drawn), how="skill")
        if is_kill_kind(display_kind):
            if display_kind == "sha" and nature is None and self._has_equipment(actor.player_id, "zhuque_fan"):
                answer = yield from self._ask(actor.player_id, "zhuque_fan", "朱雀羽扇",
                                              "可将这张普通【杀】当火【杀】使用。",
                                              (ChoiceOption("yes", "当火【杀】使用", "yes"),
                                               ChoiceOption("pass", "不发动", "pass")))
                if answer == "yes":
                    nature = "fire"
                    self._append_log("朱雀羽扇将普通【杀】当火【杀】使用。")
            # the 酒 drunk this turn is spent on THIS 杀, the next one used: landed or dodged, and on every seat
            # the one 杀 names (the 军争 rules)
            drunk = actor.player_id in self._drunk
            if drunk:
                self._drunk.discard(actor.player_id)
                self._append_log(f"{self._hero_name(actor)}喝过的【酒】发作，此【杀】伤害+1。")
            # a skill may add one more seat to the seats the 杀 is answered by (波动), before anybody is asked
            aimed = yield from self.fire("kill_aimed", player=actor.player_id, cards=tuple(material_ids),
                                         targets=kill_target_ids)
            if (getattr(aimed, "extra", None) and aimed.extra not in kill_target_ids
                    and not self.finished and self._player(aimed.extra).alive
                    and not (self._environments and self._environment_widens(actor.player_id))):   # 黏黏网 (2027-01-03)
                kill_target_ids = tuple(kill_target_ids) + (aimed.extra,)
            if counted:
                self._kill_uses[actor.player_id] = self._kill_uses.get(actor.player_id, 0) + 1
                self._played_kill_this_turn.add(actor.player_id)
            liuli_resolved = len(kill_target_ids) > 1
            if liuli_resolved:
                redirected_targets = []
                for target_id in kill_target_ids:
                    if self.finished:
                        break
                    redirected_targets.append(
                        (yield from self._try_liuli_redirect(actor.player_id, target_id)))
                order = {player.player_id: index for index, player in enumerate(
                    self._clockwise_order(actor.player_id, include_start=False))}
                kill_target_ids = tuple(sorted(redirected_targets, key=order.__getitem__))
            for target_id in kill_target_ids:
                if self.finished:
                    break
                yield from self._resolve_kill(actor.player_id, target_id,
                                              None if virtual_card else card_id,
                                              active_play=counted,
                                              liuli_resolved=liuli_resolved,
                                              card_color_override=card_color_override, by=by,
                                              virtual_card=virtual_card, nature=nature, drunk=drunk,
                                              virtual_cards=tuple(material_ids) if virtual_card else ())
        elif CARD_KIND_BY_ID[display_kind].category is CardCategory.ENVIRONMENT:
            # an environment card (万象天境): no judgement and no window of 无懈可击; a hazard and an aura are heard of
            # as naming their character (掌声), and the card is set in its slot
            if targets:
                yield from self.fire("card_targeted", source=actor.player_id, target=targets[0], kind=display_kind,
                                     cards=tuple(material_ids), by=by)
            if self.finished or (targets and not self._player(targets[0]).alive):
                for material_id in material_ids:
                    if self._zone("resolving").card_ids.count(material_id):
                        self._discard_card(material_id)
                return
            yield from self._environment_use(actor, card_id, display_kind, targets[0] if targets else None)
        elif display_kind == "rapid_spin":
            if not (yield from self._nullification_window(actor.player_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._environment_spin(actor, card_id)
        elif display_kind == "defog":
            if not (yield from self._nullification_window(actor.player_id, card_id,
                                                          trick_kind_id=display_kind, source_id=actor.player_id, by=by)):
                self._environment_defog(actor)
        elif display_kind == "heal_bell":
            # 治愈铃声 (2027-01-03): the judgement area and the hazard of the character named
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            if not self._voided_by_substitute(target_id, display_kind, tuple(material_ids)) and not (
                    yield from self._nullification_window(target_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                self._environment_bell(target_id)
        elif display_kind == "substitute":
            # 替身 (2027-01-03): its user loses a vigour, then has the mark
            if not (yield from self._nullification_window(actor.player_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._environment_substitute(actor)
        elif display_kind == "tao":
            yield from self.heal(actor.player_id, 1, reason="tao", source_id=actor.player_id)
        elif display_kind == "duel":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind="duel",
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身: void on its target, and no window is opened (as the armours have it)
            elif not (yield from self._nullification_window(target_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._resolve_duel(actor.player_id, target_id, card_id)
        elif display_kind == "dismantle":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身 (2027-01-03)
            elif not (yield from self._nullification_window(target_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._resolve_dismantle(actor.player_id, target_id, area_choice, card_id)
        elif display_kind == "steal":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身 (2027-01-03)
            elif not (yield from self._nullification_window(target_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._resolve_steal(actor.player_id, target_id, area_choice, card_id)
        elif display_kind == "borrow_sword":
            # the trick's own target is who holds the weapon; whom its 杀 is aimed at is what it then does with it
            # (both were named when the card was used).  A skill that used a card as this trick names neither seat
            # (kit.ask_card_targets knows none for it): PENDING 72
            asked_id, aimed_id = targets[0], targets[1]
            if self._voided_by_substitute(asked_id, display_kind, tuple(material_ids)):
                pass                            # 替身: the trick's own target is who holds the weapon
            elif not (yield from self._nullification_window(asked_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._resolve_borrow_sword(actor.player_id, asked_id, aimed_id)
        elif display_kind == "draw_two":
            if not (yield from self._nullification_window(actor.player_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                drawn = self._draw_cards(2, "无中生有")
                if drawn is not None:
                    for item in drawn:
                        self._move(item, actor.hand_zone_id, owner_id=actor.player_id,
                                   controller_id=actor.player_id, visibility=Visibility.OWNER_ONLY)
                    yield from self.fire("cards_obtained", only=actor.player_id, cards=tuple(drawn), how="skill")
        elif display_kind == "barbarians":
            yield from self._resolve_barbarians(actor.player_id, card_id, by=by)
        elif display_kind == "arrows":
            yield from self._resolve_arrows(actor.player_id, card_id, by=by)
        elif display_kind == "peach_garden":
            yield from self._resolve_peach_garden(actor.player_id, card_id, by=by)
        elif display_kind == "harvest":
            yield from self._resolve_harvest(actor.player_id, card_id, by=by)
        elif display_kind == "indulgence":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            # A delayed trick takes effect in the judgement phase of its target, and 无懈可击 is asked for it there alone,
            # before its judgement (``_resolve_judgment_zone``).  Until 2026-12-12 the window was opened here as well, as
            # the card was used, and one 乐不思蜀 could be answered twice (the user's sixth list, item 1).
            # What it is there as is what it was used as: the card's own kind where it is a delayed trick, the kind a
            # skill lent it where it is not (国色) -- until 2026-12-16 the judgement phase read the card's own kind
            # there, and a diamond card used as a 乐不思蜀 was judged as a 杀, never took effect, never left
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身 (2027-01-03): it never comes to the judgement area
            else:
                self._delayed_as[card_id] = display_kind
                self._move(card_id, self._player(target_id).judgment_zone_id,
                           owner_id=target_id, controller_id=target_id, visibility=Visibility.PUBLIC)
        elif display_kind == "jiu":
            self._jiu_used[actor.player_id] = self._play_serial
            self._drunk.add(actor.player_id)
            self._append_log(f"{self._hero_name(actor)}使用【酒】，本回合下一张【杀】伤害+1。", cards=tuple(material_ids))
        elif display_kind == "lightning":
            if self._voided_by_substitute(actor.player_id, display_kind, tuple(material_ids)):
                pass                            # 替身: a trick the character names itself with alone
            else:
                self._delayed_as[card_id] = display_kind
                self._move(card_id, actor.judgment_zone_id, owner_id=actor.player_id,
                           controller_id=actor.player_id, visibility=Visibility.PUBLIC)
        elif display_kind == "fire_attack":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id     # a skill turned it to another (魔装)
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身 (2027-01-03)
            elif not (yield from self._nullification_window(target_id, card_id, trick_kind_id=display_kind,
                                                          source_id=actor.player_id, by=by)):
                yield from self._resolve_fire_attack(actor.player_id, target_id, card_id)
        elif display_kind == "bingliang":
            target_id = targets[0]
            said = yield from self.fire("card_targeted", source=actor.player_id, target=target_id, kind=display_kind,
                                        cards=tuple(material_ids), by=by)
            target_id = said.target if said.target is not None else target_id
            if self._voided_by_substitute(target_id, display_kind, tuple(material_ids)):
                pass                            # 替身 (2027-01-03): it never comes to the judgement area
            else:
                # a delayed trick: the 无懈 window is asked before its judgement alone (as the 乐不思蜀, 2026-12-12)
                self._delayed_as[card_id] = display_kind
                self._move(card_id, self._player(target_id).judgment_zone_id,
                           owner_id=target_id, controller_id=target_id, visibility=Visibility.PUBLIC)
        elif display_kind == "iron_chain":
            # the chain names its seats (2026-12-24, the user's word: 铁索应该有目标): one event each, and what the
            # whole use named rides along (魔装 turns a chain that names one seat, never one that names two)
            for seat_id in targets:
                said = yield from self.fire("card_targeted", source=actor.player_id, target=seat_id, kind=display_kind,
                                            cards=tuple(material_ids), by=by, targets=tuple(targets))
                seat_id = said.target if said.target is not None else seat_id
                if self.substitute_voids(seat_id, display_kind, len(targets)):
                    # 替身 (2027-01-03): the chain that named this character alone is void on it
                    self._voided_by_substitute(seat_id, display_kind)
                    continue
                on = not self.in_state(seat_id, "chained")
                self.set_state(seat_id, "chained", on)
                self._append_log(f"{self._hero_name(self._player(seat_id))}{'横置' if on else '重置'}武将牌，"
                                 f"{'进入' if on else '脱离'}连环状态。")
        elif self.card_category(card_id) == "equipment":
            yield from self._equip_card(actor.player_id, card_id)
        if not self.finished:
            yield from self.fire("card_resolved", player=actor.player_id, kind=display_kind, cards=tuple(material_ids),
                                 targets=display_targets, how="use", by=by)

    def _resolve_kill(self, source_id: str, target_id: str, card_id: str | None, *, active_play: bool,
                      locked_followup: bool = False, card_color_override: str | None = None,
                      virtual_card: bool = False, liuli_resolved: bool = False,
                      by: str | None = None, nature: str | None = None, drunk: bool = False,
                      virtual_cards: tuple[str, ...] = ()) -> Generator[Any, Any, None]:
        """A 杀 is used on a target.  ``drunk``: the 酒 its user drank strengthens this one (one more of damage).  ``by``: the skill the 杀 was used by (None: a card of the hand).
        ``nature``: the nature of its damage where a skill deemed the 杀 and said it (None: as the card says).
        ``virtual_cards``: the cards a virtual 杀 (丈八蛇矛's two) stands for -- they are what its damage is told
        to have been dealt by, so a skill can tell that 杀 apart (2026-12-31, the user's word on 全力)."""
        if self.finished or not self._player(target_id).alive:
            return
        if active_play and source_id == self.state.current_player_id and self.state.phase is GamePhase.PLAY:
            self._played_kill_this_turn.add(source_id)
        actual_target_id = (target_id if liuli_resolved
                            else (yield from self._try_liuli_redirect(source_id, target_id)))
        target = self._player(actual_target_id)
        if self.finished or not target.alive:
            return
        card_color = card_color_override if virtual_card else (self._color(card_id) if card_id else None)
        cards = (card_id,) if card_id else ()
        # the skills that act where a 杀 names its target come first: one may lend its user a weapon (欺诈), and a lent
        # 青釭剑 ignores the armour as the sword itself does
        said = yield from self.fire("card_targeted", source=source_id, target=actual_target_id, kind="sha", cards=cards, by=by)
        if said.target is not None and said.target != actual_target_id and self._player(said.target).alive:
            # a skill turned it to another (亚空, the pack L00), as the tricks' fires above read 魔装's
            actual_target_id = said.target
            target = self._player(actual_target_id)
        if self.finished or not target.alive:
            return
        ignore_armor = (self._has_equipment(source_id, "qinggang_sword")
                        or self._lent.get(source_id) == "qinggang_sword"
                        or self.flag(source_id, "shanchong_ignore") == actual_target_id)
        if self._has_equipment(actual_target_id, "renwang_shield") and card_color == "black" and not ignore_armor:
            self._append_log(f"仁王盾使黑色【杀】对{self._hero_name(target)}无效。", cards=(card_id,) if card_id else ())
            return
        self._append_log(f"【杀】已锁定{self._hero_name(target)}为实际目标。", cards=(card_id,) if card_id else ())
        if (self._has_equipment(source_id, "double_swords")
                and HERO_BY_ID[self._player(source_id).hero_id].gender
                is not HERO_BY_ID[target.hero_id].gender):
            yield from self._resolve_double_swords(source_id, actual_target_id)
            if self.finished:
                return
        forbidden_flash = False
        if self._has_skill(source_id, "tieji"):
            answer = yield from self._ask(source_id, "tieji", "铁骑",
                                          f"可令{self._hero_name(target)}判定；若为红色，此杀不能以闪响应。",
                                          (ChoiceOption("yes", "发动铁骑", "yes"),
                                           ChoiceOption("pass", "不发动", "pass")))
            if answer == "yes":
                result = yield from self._judge(actual_target_id, "铁骑")
                if result is None or self.finished:
                    return
                forbidden_flash = self._color(result) == "red"
                # 铁骑的判定由马超发起并归马超所有；目标只承受该判定结果。
                yield from self._settle_judgment(source_id, result)
                if forbidden_flash:
                    self._append_log("铁骑最终判定为红色，该目标不能以闪响应此杀。")
        if self.hooked("unavoidable", "card_unanswerable"):
            # a skill may make this 杀 one that cannot be answered (不可被闪避)
            forbidden_flash = forbidden_flash or self.so_is(
                "unavoidable", source=source_id, target=actual_target_id, kind="sha", cards=cards, by=by) is not None
            forbidden_flash = forbidden_flash or self.so_is(
                "card_unanswerable", source=source_id, target=actual_target_id, kind="sha", cards=cards,
                card=cards[0] if cards else None, by=by) is not None
        if (nature in (None, "normal") and self._has_equipment(actual_target_id, "tengjia") and not ignore_armor):
            self._append_log(f"藤甲使普通【杀】对{self._hero_name(target)}无效。", cards=(card_id,) if card_id else ())
            return
        dodged = False if forbidden_flash else (yield from self._ask_flash(
            actual_target_id, source_id, card_id,
            allow_bagua=not ignore_armor,
            required_count=2 if self._has_skill(source_id, "wushuang") else 1))
        if self.finished:
            return
        if dodged:
            yield from self.fire("card_dodged", source=source_id, target=actual_target_id, kind="sha", cards=cards, by=by)
        hit = None
        if not dodged:
            hit = yield from self.fire("card_hit", source=source_id, target=actual_target_id, kind="sha", cards=cards, by=by, bonus=0)
            if self.finished or not target.alive:
                return
        if not dodged:
            if (self._has_equipment(source_id, "frost_sword")
                    and (self._pickable(actual_target_id, "hand") or self._pickable(actual_target_id, "equipment"))):
                options = (ChoiceOption("yes", "发动寒冰剑，防止伤害并弃牌", "yes"),
                           ChoiceOption("pass", "不发动寒冰剑", "pass"))
                answer = yield from self._ask(source_id, "frost_sword", "寒冰剑",
                                              "杀即将造成伤害；可防止伤害，改为弃置目标两张手牌或装备；不足两张则弃至无牌。",
                                              options)
                if answer == "yes":
                    # 两张独立依次弃置，必须两张，弃光为止（2026-12-27，用户的话：第一张、第二张各自点击即弃置）
                    count = 0
                    thrown = []
                    while count < 2:
                        candidates = (*self._pickable(actual_target_id, "hand"), *self._pickable(actual_target_id, "equipment"))
                        if not candidates:
                            break
                        title = f"寒冰剑（{'第一' if count == 0 else '第二'}张）"
                        selected, _area = yield from self._choose_target_card(source_id, actual_target_id,
                                                                             "hand" if not self._pickable(actual_target_id, "equipment") else None,
                                                                             "card_choice", title, areas=("hand", "equipment"))
                        if not selected:
                            break
                        thrown.append(selected)
                        yield from self._discard_with_loss_triggers(selected)
                        count += 1
                        if self.finished:
                            return
                    self._append_log(f"寒冰剑防止本次伤害，按顺序弃置：{'、'.join('【' + self._definition(item).name + '】' for item in thrown)}。",
                                     cards=tuple(thrown))
                    return
            amount = 1 + int(hit.bonus) + int(drunk)     # the 酒 was spent on the use, not on the hit
            if not self._free_hand(actual_target_id) and self._has_equipment(source_id, "guzhu_dao"):
                amount += 1
                self._append_log(f"古锭刀：{self._hero_name(target)}没有手牌，伤害+1。")
            yield from self._damage(source_id, actual_target_id, amount,
                                    None if virtual_card else card_id, damage_kind=DamageKind.KILL, skill=by,
                                    nature=nature, harm_cards=virtual_cards)
            return

        axe_id = self._equipment_id(source_id, "axe")
        # another's axe used as its own (欺诈): there is no card of its own to leave out of the cost
        if axe_id or self._lent.get(source_id) == "axe":
            costs = self._axe_cost_options(source_id, axe_id or "")
            if len(costs) >= 2:
                choice_options = tuple(ChoiceOption(f"discard:{item}", self._card_label(item), "discard", item) for item in costs)
                options = (ChoiceOption("pass", "不发动贯石斧", "pass"), *choice_options)
                answer = yield from self._ask(source_id, "axe_payment", "贯石斧", "【杀】已被闪抵消。可同时弃置两张其他牌使原杀继续生效。", options, min_choices=1, max_choices=2)
                if answer and answer != "pass":
                    selected = answer if isinstance(answer, tuple) else (answer,)
                    if len(selected) == 2:
                        thrown = tuple(item.removeprefix("discard:") for item in selected)
                        yield from self._discard_many_with_loss_triggers(thrown)
                        if self.finished:
                            return
                        self._append_log(f"贯石斧同时弃置两张牌：{'、'.join('【' + self._definition(item).name + '】' for item in thrown)}；原杀不重新检查距离。",
                                         cards=thrown)
                        yield from self._damage(source_id, actual_target_id, 1,
                                                None if virtual_card else card_id,
                                                damage_kind=DamageKind.AXE)
                        return

        if (self._has_equipment(source_id, "qinglong_blade")
                and actual_target_id in self.kill_targets(source_id, locked_followup=True)):
            available = self._kill_response_sources(source_id)
            has_spear_payment = (self._has_equipment(source_id, "serpent_spear")
                                 and len(self._free_hand(source_id)) >= 2)
            if available or has_spear_payment:
                options = (ChoiceOption("stop", "停止追杀", "pass"),) + tuple(
                    ChoiceOption(f"continue:{item}", f"再使用【杀】（{self._card_label(item)}）", "continue", item)
                    for item in available
                )
                if has_spear_payment:
                    options += (ChoiceOption("continue:serpent_spear", "丈八蛇矛：两张手牌当【杀】", "continue"),)
                answer = yield from self._ask(source_id, "qinglong_followup", "青龙偃月刀", "刚才的杀被闪抵消，可对同一实际目标继续追杀。", options)
                if answer == "continue:serpent_spear":
                    hand = self._free_hand(source_id)
                    costs = tuple(ChoiceOption(f"cost:{item}", self._card_label(item), "discard", item) for item in hand)
                    selected = yield from self._ask(source_id, "serpent_spear_cost", "丈八蛇矛",
                                                    "同时选择两张手牌作为一张【杀】。",
                                                    costs, min_choices=2, max_choices=2)
                    selected_ids = (selected,) if isinstance(selected, str) else selected
                    materials = tuple(option.value for option in costs if option.choice_id in selected_ids)
                    if len(materials) != 2:
                        return
                    for material in materials:
                        yield from self._move_with_loss_triggers(material, "resolving", owner_id=source_id,
                                                                controller_id=source_id, visibility=Visibility.PUBLIC)
                        if self.finished:
                            for item in materials:
                                if item in self._zone("resolving").card_ids:
                                    self._discard_card(item)
                            return
                    first, *extras = materials
                    self._response_extra_materials[first] = tuple(extras)
                    self._response_virtual_colors[first] = self._combined_card_color(materials)
                    self._append_log(f"青龙刀对{self._hero_name(target)}以丈八蛇矛继续使用【杀】。")
                    self._kill_uses[source_id] = self._kill_uses.get(source_id, 0) + (1 if active_play else 0)
                    yield from self._resolve_kill(source_id, actual_target_id, first,
                                                  active_play=active_play, locked_followup=True,
                                                  card_color_override=self._response_virtual_colors[first],
                                                  virtual_card=True, virtual_cards=materials)
                    self._discard_response_materials(first)
                elif answer and answer.startswith("continue:"):
                    follow_card = answer.split(":", 1)[1]
                    yield from self._move_with_loss_triggers(follow_card, "resolving", owner_id=source_id,
                                                            controller_id=source_id, visibility=Visibility.PUBLIC)
                    if self.finished:
                        if follow_card in self._zone("resolving").card_ids:
                            self._discard_card(follow_card)
                        return
                    self._append_log(f"青龙刀对{self._hero_name(target)}继续使用【杀】；此为同一追杀链。", cards=(follow_card,))
                    self._kill_uses[source_id] = self._kill_uses.get(source_id, 0) + (1 if active_play else 0)
                    yield from self._resolve_kill(source_id, actual_target_id, follow_card, active_play=active_play, locked_followup=True)
                    if self._zone("resolving").card_ids.count(follow_card):
                        self._discard_card(follow_card)

    def _try_liuli_redirect(self, source_id: str, target_id: str) -> Generator[Any, Any, str]:
        target = self._player(target_id)
        if not target.alive or not self._has_skill(target_id, "liuli"):
            return target_id
        candidates = (*self._free_hand(target_id), *self._free_equipment(target_id))
        eligible: dict[str, tuple[str, ...]] = {}
        for card_id in candidates:
            legal = tuple(item for item in self.kill_targets(target_id, cost_card_ids=(card_id,))
                          if item not in {source_id, target_id})
            if legal:
                eligible[card_id] = legal
        if not eligible:
            return target_id
        options = (ChoiceOption("pass", "不发动流离", "pass"),) + tuple(
            ChoiceOption(f"discard:{card_id}", f"弃置一张牌（{self._card_label(card_id)}）并转移杀", "discard", card_id)
            for card_id in eligible
        )
        answer = yield from self._ask(target_id, "liuli", "流离",
                                      "可弃置一张手牌或装备，将此杀转移给另一名攻击范围内的合法角色。",
                                      options, context={"source_id": source_id, "original_target_id": target_id})
        if not answer or answer == "pass":
            return target_id
        cost_id = answer.removeprefix("discard:")
        legal = eligible.get(cost_id, ())
        if not legal:
            return target_id
        yield from self._discard_with_loss_triggers(cost_id)
        if self.finished:
            return target_id
        choices = tuple(ChoiceOption(f"target:{candidate}", self._hero_name(self._player(candidate)), "target", candidate)
                        for candidate in legal if self._player(candidate).alive)
        if not choices:
            return target_id
        chosen = yield from self._ask(target_id, "liuli_target", "流离",
                                      "选择流离后的杀目标；此选择按弃牌后的攻击范围检查。", choices,
                                      context={"source_id": source_id})
        actual = chosen.removeprefix("target:")
        self._append_log(f"大乔发动流离，杀转移至{self._hero_name(self._player(actual))}。")
        yield from self._present_action("retarget", source_id, target_ids=(actual,),
                                        label=f"流离：杀转移至{self._hero_name(self._player(actual))}")
        return actual

    def _resolve_double_swords(self, source_id: str, target_id: str) -> Generator[Any, Any, None]:
        source = self._player(source_id)
        target = self._player(target_id)
        options = (ChoiceOption("yes", "发动雌雄双股剑", "yes"),
                   ChoiceOption("pass", "不发动", "pass"))
        answer = yield from self._ask(source_id, "double_swords", "雌雄双股剑",
                                      "以杀指定异性后，可令目标弃一张手牌或令自己摸一张牌。", options)
        if answer != "yes":
            return
        hand = self._free_hand(target_id)
        if not hand:
            selected = "draw"
        else:
            choices = (ChoiceOption("draw", f"令{self._hero_name(source)}摸一张牌", "draw"),) + tuple(
                ChoiceOption(f"discard:{card_id}", f"弃置手牌（{self._card_label(card_id)}）", "discard", card_id)
                for card_id in hand
            )
            selected = yield from self._ask(target_id, "double_swords_target", "雌雄双股剑",
                                            "选择弃置一张手牌，或令攻击者摸一张牌。", choices)
        if selected.startswith("discard:"):
            card_id = selected.removeprefix("discard:")
            if card_id in self._zone(target.hand_zone_id).card_ids:
                yield from self._discard_with_loss_triggers(card_id)
        else:
            drawn = self._draw_cards(1, "雌雄双股剑")
            if drawn is None:
                return
            self._move(drawn[0], source.hand_zone_id, owner_id=source_id,
                       controller_id=source_id, visibility=Visibility.OWNER_ONLY)
            yield from self.fire("cards_obtained", only=source_id, cards=tuple(drawn), how="card")

    def _settle_judgment(self, owner_id: str, card_id: str) -> Generator[Any, Any, None]:
        player = self._player(owner_id)
        if card_id not in self._zone("resolving").card_ids:
            return
        if player.alive and self._has_skill(owner_id, "tiandu"):
            choices = (ChoiceOption("yes", "发动天妒，获得最终判定牌", "yes"),
                       ChoiceOption("pass", "不发动", "pass"))
            answer = yield from self._ask(owner_id, "tiandu", "天妒",
                                          "自己的判定牌最终生效后，可获得该牌。", choices)
            if answer == "yes" and card_id in self._zone("resolving").card_ids:
                self._move(card_id, player.hand_zone_id, owner_id=owner_id,
                           controller_id=owner_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("郭嘉发动天妒，获得最终判定牌。", private_to=(owner_id,))
                yield from self.fire("cards_obtained", only=owner_id, cards=(card_id,), how="skill")
                return
        if card_id in self._zone("resolving").card_ids:
            self._discard_card(card_id)

    def _ask_flash(self, target_id: str, source_id: str, source_card_id: str | None, *,
                   allow_bagua: bool = True, allow_hujia: bool = True,
                   required_count: int = 1) -> Generator[Any, Any, bool]:
        target = self._player(target_id)
        self._played_flash = None
        self._answer_to = source_card_id          # the card answered (a skill may play a card of a suit like its)
        if self.flag(target_id, "shenjian_mark"):
            # 凯鲁迪欧的神剑 made this target answer a 杀 rather than a 闪 (2026-12-15, stage 4): the mark answers
            # this 杀 alone, and where no 杀 comes the card is not dodged
            self.set_flag(target_id, "shenjian_mark", None)
            self._append_log(f"神剑令{self._hero_name(target)}改以【杀】响应此【杀】。")
            response = yield from self._ask_kill_response(target_id, KillReason.SACRED_SWORD, source_id, source_card_id)
            if response is not None:
                used_card, used_by = response
                virtual = used_card in self._response_extra_materials
                self._discard_response_materials(used_card)
                self._append_log(f"{self._hero_name(target)}为神剑打出【杀】。",
                                 cards=() if virtual else (used_card,))
                self._used_any.add(target_id)
                return True
            return False
        for _ in range(required_count):
            bagua_used = False
            hujia_used = False
            if allow_bagua and self._has_equipment(target_id, "bagua_formation") and self.opens_for(target_id):
                # the person is asked of the 八卦阵 alone, before any 闪 of the hand (2026-12-22, the user's word: 发动
                # 八卦阵判定是优先于出闪的次序——先取消，才能闪，取消前不能选手牌).  What the computer is asked stays
                # the one question it always was, the judgement among the options of the 闪 (the way of the 段:
                # ``opens_for``), so no recorded game changes
                bagua_used = True
                answer = yield from self._ask(target_id, "flash", "八卦阵",
                                              f"{self._hero_name(target)}需要打出【闪】；可发动八卦阵判定，若为红色视为打出一张【闪】。",
                                              (ChoiceOption("bagua", "发动八卦阵判定", "bagua"),
                                               ChoiceOption("pass", "不发动", "pass")),
                                              context={"target_id": target_id, "source_id": source_id})
                if self.finished:
                    return False
                if answer == "bagua":
                    judged = yield from self._judge_bagua(target_id)
                    if judged is None:
                        return False
                    if judged:
                        continue            # this required 闪 is answered: the next of 无双's two is asked after
            while True:
                choices: list[ChoiceOption] = [ChoiceOption("pass", "放弃响应", "pass")]
                hand = self._free_hand(target_id)
                choices.extend(self.response_options(target_id, "shan"))
                forbidden = tuple(self.flag(target_id, "forbidden_response", ()) or ())
                for card_id in hand:
                    if card_id in forbidden:
                        # 青焰/真理 (the pack L00): the cards they chose are not this 杀's to be answered by,
                        # a card turned into a 闪 by a skill with them
                        continue
                    kind_id = self._definition(card_id).kind_id
                    if kind_id == "shan":
                        choices.append(ChoiceOption(f"flash:{card_id}", f"打出【闪】（{self._card_point_label(card_id)}）", "flash", card_id))
                    if self._has_skill(target_id, "qingguo") and self._color(card_id) == "black":
                        choices.append(ChoiceOption(f"qingguo:{card_id}", f"倾国：黑色手牌当【闪】（{self._card_point_label(card_id)}）", "flash", card_id))
                    if self._has_skill(target_id, "longdan") and is_kill_kind(kind_id):
                        choices.append(ChoiceOption(f"longdan:{card_id}", f"龙胆：手牌【杀】当【闪】（{self._card_point_label(card_id)}）", "flash", card_id))
                if allow_bagua and not bagua_used and self._has_equipment(target_id, "bagua_formation"):
                    choices.append(ChoiceOption("bagua", "发动八卦阵判定", "bagua"))
                if allow_hujia and not hujia_used and self._can_hujia(target_id):
                    choices.append(ChoiceOption("hujia", "发动护驾", "hujia"))      # offered without looking at hidden hands
                if len(choices) == 1:
                    return False
                answer = yield from self._ask(target_id, "flash", "闪响应",
                                              f"{self._hero_name(target)}需要为【杀】打出第{_ + 1}张【闪】。",
                                              tuple(choices), context={"target_id": target_id, "source_id": source_id})
                if answer == "pass":
                    return False
                offered = self.skill_response(answer)
                if offered is not None or answer.startswith(("flash:", "qingguo:", "longdan:")):
                    # a 闪 of the hand, or a card a skill lets stand for one (杂耍, 王牌, ...)
                    skill, card_id = offered if offered is not None else (None, answer.split(":", 1)[1])
                    if skill is not None:
                        card_id = yield from run_skill_method(skill.respond(self, target_id, "shan", card_id))
                        if self.finished:
                            return False
                        if card_id is None:
                            continue            # the skill found nothing to play (猛攻): the player is asked again
                    self._played_flash = card_id
                    yield from self._discard_with_loss_triggers(card_id, how="played")
                    line = (f"{self._hero_name(target)}发动【{skill.name}】，以此牌当【闪】打出。" if skill is not None
                            else f"{self._hero_name(target)}打出或视为打出【闪】。")
                    self._append_log(line, cards=(card_id,))
                    self._used_any.add(target_id)
                    said = yield from self.fire("card_committed", player=target_id, kind="shan", cards=(card_id,), targets=(), how="respond")
                    yield from self._present_action("response", target_id, card_ids=(card_id,),
                                                    label=f"{self._hero_name(target)}打出【闪】",
                                                    effective_name="闪")
                    if self.finished:
                        return False
                    yield from self.fire("card_resolved", player=target_id, kind="shan", cards=(card_id,), targets=(), how="respond")
                    if said.void:
                        self._append_log(f"【闪】失效。")      # a skill made the card void as it was played (分析)
                        continue
                    break
                if answer == "hujia":
                    hujia_used = True
                    if (yield from self._resolve_hujia(target_id)):
                        self._played_flash = None               # the 闪 is the lord's, not a card the target gave
                        break
                    continue
                if answer == "bagua":
                    bagua_used = True
                    judged = yield from self._judge_bagua(target_id)
                    if judged is None:
                        return False
                    if judged:
                        break
                    continue
                return False
        return True

    def _judge_bagua(self, target_id: str) -> Generator[Any, Any, bool | None]:
        """The judgement of the 八卦阵: True where it stood for the 闪 that was asked for, False where it did not,
        None where the game ended meanwhile."""
        result = yield from self._judge(target_id, "八卦阵")
        if self.finished:
            return None
        if result and self._color(result) == "red":
            self._played_flash = None
            self._append_log("八卦阵判定为红色，视为打出一张无色闪。")
            yield from self._settle_judgment(target_id, result)
            return True
        self._append_log("八卦阵判定未能提供闪。")
        if result:
            yield from self._settle_judgment(target_id, result)
        return False

    def _resolve_recast(self, actor: PlayerState, card_id: str) -> Generator[Any, Any, None]:
        """Recast (重铸): the card is thrown away and one card is drawn (the 军争 rules, 2026-12-23; the environment
        cards of 万象天境 recast too, 2026-12-27, the user's word)."""
        name = self._definition(card_id).name
        self._append_log(f"{self._hero_name(actor)}重铸【{name}】，摸一张牌。", cards=(card_id,))
        yield from self._discard_with_loss_triggers(card_id)
        # the card thrown away stands on the stage as a discard's does: a result with no cards of its own keeps
        # what stood before it, and that was the action before
        yield from self._present_action("discard", actor.player_id, card_ids=(card_id,), label=f"重铸【{name}】")
        drawn = self._draw_cards(1, "重铸")
        if drawn is not None:
            for item in drawn:
                self._move(item, actor.hand_zone_id, owner_id=actor.player_id,
                           controller_id=actor.player_id, visibility=Visibility.OWNER_ONLY)
            yield from self.fire("cards_obtained", only=actor.player_id, cards=tuple(drawn), how="skill")
        yield from self._present_action("result", actor.player_id, label=f"重铸【{name}】")

    def _resolve_fire_attack(self, source_id: str, target_id: str, card_id: str) -> Generator[Any, Any, None]:
        """火攻: the target shows one card of its hand, and the user may throw one hand card of the suit it showed
        away for one fire damage -- without that, nothing (2026-12-25, the user's word: the flow read the trick's
        own suit and asked no discard)."""
        target = self._player(target_id)
        source = self._player(source_id)
        hand = self._free_hand(target_id)
        if not hand:
            self._append_log(f"{self._hero_name(target)}没有手牌，【火攻】没有效果。", cards=(card_id,))
            return
        options = tuple(ChoiceOption(f"show:{item}", f"展示【{self._definition(item).name}】", "show", item)
                        for item in hand)
        answer = yield from self._ask(target_id, "fire_attack_show", "火攻",
                                      "请展示一张手牌，其后使用【火攻】的角色可弃置同花色手牌对你造成1点火焰伤害。",
                                      options, context={"source_id": source_id})
        if self.finished or not str(answer or "").startswith("show:"):
            return
        shown = answer.removeprefix("show:")
        shown_name = self._definition(shown).name
        # the card is shown to all where it lies (as the kit's ``show_hand`` shows a hand): public while the stage
        # shows it beside the 火攻 -- the card the trick acted on stands on the right, the trick kept (2026-12-19) --,
        # face down in the hand again after.  The engine gives a cue only cards everyone may see
        self.state.cards[shown].visibility = Visibility.PUBLIC
        self._append_log(f"{self._hero_name(target)}展示【{shown_name}】。", cards=(shown,))
        yield from self._present_action("effect", target_id, card_ids=(shown,),
                                        label=f"{self._hero_name(target)}展示【{shown_name}】")
        self.state.cards[shown].visibility = Visibility.OWNER_ONLY
        suit = self._definition(shown).suit
        suit_word = SUIT_SIGNS.get(suit, "")
        paying = [item for item in self._free_hand(source_id) if self._definition(item).suit is suit]
        if not paying:
            self._append_log(f"{self._hero_name(source)}没有{suit_word}的手牌，【火攻】没有效果。")
            return
        pay_options = (ChoiceOption("pass", "不弃置", "pass"),) + tuple(
            ChoiceOption(f"discard:{item}", f"弃置【{self._definition(item).name}】（{self._card_point_label(item)}）",
                         "discard", item)
            for item in paying)
        answer = yield from self._ask(source_id, "fire_attack_discard", "火攻",
                                      f"展示的牌是{suit_word}；你可以弃置一张{suit_word}手牌，对{self._hero_name(target)}造成1点火焰伤害。",
                                      pay_options, context={"target_id": target_id, "suit": suit.value})
        if self.finished or not str(answer or "").startswith("discard:"):
            self._append_log(f"{self._hero_name(source)}没有弃置{suit_word}的手牌，【火攻】没有效果。")
            return
        paid = answer.removeprefix("discard:")
        yield from self._discard_with_loss_triggers(paid)
        self._append_log(f"{self._hero_name(source)}弃置【{self._definition(paid).name}】，{self._hero_name(target)}受到1点火焰伤害。",
                         cards=(paid,))
        yield from self._present_action("discard", source_id, card_ids=(paid,),
                                        label=f"{self._hero_name(source)}弃置【{self._definition(paid).name}】")
        # FIRE (the user's word: 火杀和火攻造成火焰伤害): the vine armour takes one more of it, the chain carries it
        yield from self._damage(source_id, target_id, 1, card_id, damage_kind=DamageKind.FIRE_ATTACK,
                                nature="fire")

    def _resolve_hujia(self, lord_id: str) -> Generator[Any, Any, bool]:
        for provider in self._hujia_providers(lord_id):
            flashes = [card_id for card_id in self._free_hand(provider.player_id) if self._definition(card_id).kind_id == "shan"]
            if not flashes:
                continue
            options = (ChoiceOption("pass", "不提供【闪】", "pass"),) + tuple(
                ChoiceOption(f"flash:{card_id}", f"提供【闪】（{self._card_point_label(card_id)}）", "flash", card_id)
                for card_id in flashes
            )
            answer = yield from self._ask(provider.player_id, "hujia", "护驾", f"曹操请求提供【闪】；{self._hero_name(provider)}可以响应。", options, context={"target_id": lord_id})
            if answer and answer.startswith("flash:"):
                card_id = answer.split(":", 1)[1]
                yield from self._discard_with_loss_triggers(card_id)
                self._append_log(f"{self._hero_name(provider)}提供【闪】；该闪视为曹操使用或打出。", cards=(card_id,))
                yield from self._present_action("response", provider.player_id, card_ids=(card_id,),
                                                label=f"{self._hero_name(provider)}提供【闪】", effective_name="闪")
                return True
        self._append_log("护驾无人提供【闪】。")
        return False

    def _resolve_duel(self, source_id: str, target_id: str, card_id: str) -> Generator[Any, Any, None]:
        if self.finished or not self._player(target_id).alive or not self._player(source_id).alive:
            return
        responder_id = target_id
        prior_id = source_id
        while not self.finished and self._player(responder_id).alive and self._player(prior_id).alive:
            required = 2 if self._has_skill(prior_id, "wushuang") else 1
            failed = False
            for response_index in range(required):
                response = yield from self._ask_kill_response(responder_id, KillReason.DUEL, prior_id, card_id)
                if response is None:
                    failed = True
                    break
                used_card, _used_by = response
                virtual = used_card in self._response_extra_materials       # two cards as one: it has no suit of its own
                self._discard_response_materials(used_card)
                self._append_log(f"{self._hero_name(self._player(responder_id))}为决斗打出第{response_index + 1}张【杀】。",
                                 cards=() if virtual else (used_card,))
                self._used_any.add(responder_id)
            if failed:
                self._append_log(f"{self._hero_name(self._player(responder_id))}未能打出【杀】，受到{self._hero_name(self._player(prior_id))}造成的1点伤害。")
                yield from self._damage(prior_id, responder_id, 1, card_id, damage_kind=DamageKind.DUEL)
                return
            prior_id, responder_id = responder_id, prior_id

    def _ask_kill_response(self, player_id: str, reason: KillReason, opponent_id: str,
                           card_id: str | None = None) -> Generator[Any, Any, tuple[str | None, str] | None]:
        """The player plays a 杀 for a 决斗, a 南蛮入侵 or a 借刀杀人 (None where it does not).  The skills say first
        whether the player may answer at all, and hear of the card where one was played."""
        player = self._player(player_id)
        if self.hooked("kill_unanswerable", "card_unanswerable") and (
                self.so_is("kill_unanswerable", source=opponent_id, target=player_id, card=card_id) is not None
                or self.so_is("kill_unanswerable", source=opponent_id, target=player_id, card=card_id) is not None):
            # a skill made the card one this player may not answer (狙击, 专爱)
            self._append_log(f"{self._hero_name(player)}不可响应此牌，未能打出【杀】。")
            return None
        answer = yield from self._ask_kill_response_of_hand(player_id, reason, opponent_id, card_id)
        if answer is None:
            return None
        used_card, _ = answer
        said = yield from self.fire("card_committed", player=player_id, kind="sha",
                                    cards=() if used_card in self._response_extra_materials else (used_card,),
                                    targets=(opponent_id,), how="use" if reason is KillReason.BORROW_SWORD else "respond")
        yield from self.fire("card_resolved", player=player_id, kind="sha",
                             cards=() if used_card in self._response_extra_materials else (used_card,),
                             targets=(opponent_id,), how="use" if reason is KillReason.BORROW_SWORD else "respond")
        if said.void:
            self._append_log(f"{self._hero_name(player)}打出的【杀】失效。")   # a skill made the card void (分析)
            return None
        return answer

    def _ask_kill_response_of_hand(self, player_id: str, reason: KillReason, opponent_id: str,
                                   card_id: str | None = None) -> Generator[Any, Any, tuple[str | None, str] | None]:
        player = self._player(player_id)
        self._answer_to = card_id                    # the card answered (南蛮入侵), for a skill that plays by its suit
        choices: list[ChoiceOption] = [ChoiceOption("pass", "放弃响应", "pass")]
        choices.extend(self.response_options(player_id, "sha"))     # before the cards of the hand: the computer keeps those
        for card_id in self._free_hand(player_id):
            kind_id = self._definition(card_id).kind_id
            if is_kill_kind(kind_id):
                choices.append(ChoiceOption(f"kill:{card_id}", f"打出【杀】（{self._card_point_label(card_id)}）", "kill", card_id))
            if self._has_skill(player_id, "longdan") and kind_id == "shan":
                choices.append(ChoiceOption(f"longdan:{card_id}", f"龙胆：手牌【闪】当【杀】（{self._card_point_label(card_id)}）", "kill", card_id))
        if self._has_skill(player_id, "wusheng"):
            for card_id in self._red_sources(player_id):
                if (reason is KillReason.BORROW_SWORD
                        and card_id in self._zone(player.equipment_zone_id).card_ids
                        and opponent_id not in self.kill_targets(
                            player_id, cost_card_ids=(card_id,))):
                    continue
                choices.append(ChoiceOption(f"wusheng:{card_id}", f"武圣当【杀】（{self._card_point_label(card_id)}）", "kill", card_id))
        if self._is_lord(player_id) and self._has_skill(player_id, "jijiang"):
            choices.append(ChoiceOption("jijiang", "发动激将", "jijiang"))    # offered without looking at hidden hands
        if self._has_equipment(player_id, "serpent_spear") and len(self._free_hand(player_id)) >= 2:
            choices.append(ChoiceOption("serpent_spear", "丈八蛇矛：两张手牌当【杀】", "kill"))
        if len(choices) == 1:
            return None
        answer = yield from self._ask(player_id, "duel_kill", kill_reason_label(reason), f"请为【{kill_reason_label(reason)}】打出【杀】。", tuple(choices), context={"target_id": opponent_id})
        if not answer or answer == "pass":
            return None
        if answer == "jijiang":
            provided = yield from self._resolve_jijiang_kill(player_id, opponent_id, response=True)
            if provided and player_id == self.state.current_player_id and self.state.phase is GamePhase.PLAY:
                self._played_kill_this_turn.add(player_id)
            return provided
        if answer == "serpent_spear":
            cards = self._free_hand(player_id)
            options = tuple(ChoiceOption(f"cost:{card_id}", self._card_label(card_id), "discard", card_id)
                            for card_id in cards)
            selected = yield from self._ask(player_id, "serpent_spear_cost", "丈八蛇矛",
                                            "同时选择两张手牌作为一张【杀】。",
                                            options, min_choices=2, max_choices=2)
            selected_ids = (selected,) if isinstance(selected, str) else selected
            materials = tuple(option.value for option in options if option.choice_id in selected_ids)
            if len(materials) != 2:
                return None
            for card_id in materials:
                yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=player_id,
                                                        controller_id=player_id, visibility=Visibility.PUBLIC)
                if self.finished:
                    for item in materials:
                        if item in self._zone("resolving").card_ids:
                            self._discard_card(item)
                    return None
            first, *extras = materials
            self._response_extra_materials[first] = tuple(extras)
            self._response_virtual_colors[first] = self._combined_card_color(materials)
            yield from self._present_action("response", player_id, card_ids=tuple(materials),
                                            label=f"{self._hero_name(player)}打出【杀】", effective_name="杀",
                                            about=(opponent_id, player_id) if reason is KillReason.DUEL else ())
            if player_id == self.state.current_player_id and self.state.phase is GamePhase.PLAY:
                self._played_kill_this_turn.add(player_id)
            return first, player_id
        prefix, card_id = answer.split(":", 1)
        offered = self.skill_response(answer)
        if offered is not None:
            # a skill lets this card stand for a 杀 (杂耍, 技师, 猛攻, ...)
            card_id = yield from run_skill_method(offered[0].respond(self, player_id, "sha", card_id))
            if card_id is None:
                return (yield from self._ask_kill_response_of_hand(player_id, reason, opponent_id, self._answer_to))
        if self.state.cards[card_id].zone_id != "resolving":
            yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=player_id,
                                                    controller_id=player_id, visibility=Visibility.PUBLIC)
        yield from self._present_action("response", player_id, card_ids=(card_id,),
                                        label=f"{self._hero_name(player)}打出【杀】", effective_name="杀",
                                        about=(opponent_id, player_id) if reason is KillReason.DUEL else ())
        if offered is not None:
            self._append_log(f"{self._hero_name(player)}发动【{offered[0].name}】，以此牌当【杀】打出。", cards=(card_id,))
        if player_id == self.state.current_player_id and self.state.phase is GamePhase.PLAY:
            self._played_kill_this_turn.add(player_id)
        return card_id, player_id

    def _discard_response_materials(self, card_id: str | None) -> None:
        if not card_id:
            return
        extra = self._response_extra_materials.pop(card_id, ())
        for item in (card_id, *extra):
            if item in self._zone("resolving").card_ids:
                self._discard_card(item)
        self._response_virtual_colors.pop(card_id, None)

    def _resolve_jijiang_kill(self, lord_id: str, target_id: str, *, response: bool) -> Generator[Any, Any, tuple[str | None, str] | None]:
        for provider in self._jijiang_providers(lord_id):
            options = self._jijiang_options(provider.player_id)
            if not options:
                continue
            choices = (ChoiceOption("pass", "不提供【杀】", "pass"),) + tuple(
                ChoiceOption(f"provide:{kind}:{card_id}", label, "kill", (kind, card_id))
                for kind, card_id, label in options
            )
            answer = yield from self._ask(provider.player_id, "jijiang", "激将", f"刘备请求提供【杀】；{self._hero_name(provider)}可以响应。", choices, context={"target_id": target_id})
            if answer and answer.startswith("provide:"):
                _, kind, card_id = answer.split(":", 2)
                materials = tuple(card_id.split("|")) if kind == "serpent_spear" else (card_id,)
                for material in materials:
                    yield from self._move_with_loss_triggers(material, "resolving", owner_id=provider.player_id,
                                                            controller_id=provider.player_id, visibility=Visibility.PUBLIC)
                    if self.finished:
                        for item in materials:
                            if item in self._zone("resolving").card_ids:
                                self._discard_card(item)
                        return None
                used_card = materials[0]
                virtual = kind == "serpent_spear"
                if virtual:
                    self._response_extra_materials[used_card] = materials[1:]
                    self._response_virtual_colors[used_card] = self._combined_card_color(materials)
                self._append_log(f"{self._hero_name(provider)}提供【杀】；由刘备使用，伤害来源和奖惩归刘备。",
                                 cards=() if virtual else materials)
                yield from self._present_action("response" if response else "play", provider.player_id if response else lord_id,
                                                card_ids=materials, target_ids=() if response else (target_id,),
                                                label=f"{self._hero_name(provider)}为刘备提供【杀】", effective_name="杀",
                                                origin_actor_id=provider.player_id)
                if not response:
                    yield from self._resolve_kill(lord_id, target_id, used_card, active_play=True,
                                                  card_color_override=self._response_virtual_colors.get(used_card),
                                                  virtual_card=virtual, virtual_cards=materials if virtual else ())
                    self._discard_response_materials(used_card)
                    return used_card, provider.player_id
                return used_card, provider.player_id
        self._append_log("激将无人提供【杀】。")
        return None

    def _jijiang_options(self, provider_id: str) -> tuple[tuple[str, str, str], ...]:
        provider = self._player(provider_id)
        if HERO_BY_ID[provider.hero_id].faction is not Faction.SHU:
            return ()
        result = []
        for card_id in self._free_hand(provider_id):
            if is_kill_kind(self._definition(card_id).kind_id):
                result.append(("card", card_id, f"提供手牌【杀】（{self._card_point_label(card_id)}）"))
            elif self._has_skill(provider_id, "longdan") and self._definition(card_id).kind_id == "shan":
                result.append(("longdan", card_id, f"龙胆：提供手牌【闪】当杀（{self._card_point_label(card_id)}）"))
        if self._has_skill(provider_id, "wusheng"):
            for card_id in self._red_sources(provider_id):
                if is_kill_kind(self._definition(card_id).kind_id):
                    continue
                result.append(("wusheng", card_id, f"武圣提供【杀】（{self._card_point_label(card_id)}）"))
        hand = self._free_hand(provider_id)
        if self._has_equipment(provider_id, "serpent_spear"):
            for pair in combinations(hand, 2):
                result.append(("serpent_spear", "|".join(pair),
                               f"丈八蛇矛：两张手牌当杀（{self._card_label(pair[0])}、{self._card_label(pair[1])}）"))
        return tuple(result)

    def _jijiang_providers(self, lord_id: str) -> tuple[PlayerState, ...]:
        return tuple(player for player in self._clockwise_order(lord_id, include_start=False)
                     if HERO_BY_ID[player.hero_id].faction is Faction.SHU and self._jijiang_options(player.player_id))

    def _nullification_window(self, target_id: str, trick_card_id: str | None, *,
                              trick_kind_id: str | None = None, source_id: str | None = None,
                              skill: Skill | None = None, by: str | None = None) -> Generator[Any, Any, bool]:
        """Whether the trick was answered.  ``trick_card_id``: the card, or None where the trick is one a skill made
        with no card (视为使用).  ``source_id``: who used it, ``skill``/``by`` the skill it was used by -- one may
        make its trick one that 无懈可击 cannot answer."""
        kind_id = trick_kind_id or (self._definition(trick_card_id).kind_id if trick_card_id is not None else None)
        by = by or (skill.id if skill is not None else None)
        if ((skill is not None and skill.unanswerable) or self.hooked("card_unanswerable") and self.so_is(
                "card_unanswerable", source=source_id, target=target_id, kind=kind_id, card=trick_card_id, by=by) is not None):
            self._append_log(f"【{CARD_KIND_BY_ID[kind_id].name}】不可被【无懈可击】响应。")
            return False
        self._answer_to = trick_card_id
        cancelled = False
        responders = self._clockwise_order(self.state.current_player_id or target_id)
        if not responders:
            return False
        cursor = 0
        consecutive_passes = 0
        while consecutive_passes < len(responders) and not self.finished:
            player = responders[cursor % len(responders)]
            cursor += 1
            negates = [card_id for card_id in self._free_hand(player.player_id) if self._definition(card_id).kind_id == "negate"]
            offered = self.response_options(player.player_id, "negate")
            if not negates and not offered:
                consecutive_passes += 1
                continue
            options = (ChoiceOption("pass", "不使用无懈", "pass"),) + tuple(
                ChoiceOption(f"negate:{card_id}", f"使用【无懈可击】（{self._card_point_label(card_id)}）", "negate", card_id)
                for card_id in negates
            ) + offered
            effective_kind = kind_id
            trick_name = CARD_KIND_BY_ID[effective_kind].name
            answer = yield from self._ask(player.player_id, "nullification", "无懈窗口", f"【{trick_name}】对{self._hero_name(self._player(target_id))}的效果。", options, context={"target_id": target_id, "trick_card_id": trick_card_id, "trick_kind_id": effective_kind, "cancelled": cancelled})
            offered = self.skill_response(answer)
            if offered is not None or (answer and answer.startswith("negate:")):
                # a 无懈可击 of the hand, or a card a skill lets stand for one (杂耍, 王牌, ...)
                skill, counter_id = offered if offered is not None else (None, answer.split(":", 1)[1])
                if skill is not None:
                    counter_id = yield from run_skill_method(skill.respond(self, player.player_id, "negate", counter_id))
                    if self.finished:
                        break
                    if counter_id is None:
                        consecutive_passes += 1     # the skill found nothing to play
                        continue
                yield from self._discard_with_loss_triggers(counter_id, how="used")
                if self.finished:
                    break
                cancelled = not cancelled
                consecutive_passes = 0
                line = (f"{self._hero_name(player)}发动【{skill.name}】，以此牌当【无懈可击】使用；" if skill is not None
                        else f"{self._hero_name(player)}使用【无懈可击】；")
                self._append_log(line + f"响应链当前{'抵消' if cancelled else '恢复'}原效果。", cards=(counter_id,))
                self._used_any.add(player.player_id)
                said = yield from self.fire("card_committed", player=player.player_id, kind="negate", cards=(counter_id,), targets=(), how="respond")
                yield from self._present_action("negate", player.player_id, card_ids=(counter_id,),
                                                label=f"无懈可击：{'抵消' if cancelled else '恢复'}原效果",
                                                effective_name="无懈可击", reference_card_id=trick_card_id,
                                                about=(target_id,))
                if said.void:
                    self._append_log("【无懈可击】失效。")     # a skill made the card void as it was played (分析)
                    cancelled = not cancelled
                elif self.hooked("card_unanswerable") and self.so_is(
                        "card_unanswerable", source=player.player_id, kind="negate", card=counter_id,
                        by=offered[0].id if offered is not None else None) is not None:
                    self._append_log("此【无懈可击】不可被响应，响应链结束。")
                    yield from self.fire("card_resolved", player=player.player_id, kind="negate", cards=(counter_id,), targets=(), how="respond")
                    break
                else:
                    yield from self.fire("card_resolved", player=player.player_id, kind="negate", cards=(counter_id,), targets=(), how="respond")
            else:
                consecutive_passes += 1
        self._answer_to = None
        if self.finished:
            return True
        self._append_log(f"无懈响应链结束，当前目标的锦囊效果{'被抵消' if cancelled else '生效'}。")
        if cancelled:
            # a trick that 无懈可击 cancelled is a card its target did not let work: said as one that was answered (狙击)
            yield from self.fire("card_dodged", source=source_id, target=target_id, kind=kind_id,
                                 cards=(trick_card_id,) if trick_card_id is not None else (), by=by)
        return cancelled

    def _resolve_barbarians(self, source_id: str, card_id: str, *, by: str | None = None) -> Generator[Any, Any, None]:
        for target in self._clockwise_order(source_id, include_start=False):
            if self.finished or not target.alive:
                continue
            yield from self._barbarians_on(source_id, target.player_id, card_id, by=by)

    def _barbarians_on(self, source_id: str, target_id: str, card_id: str, *,
                       by: str | None = None) -> Generator[Any, Any, None]:
        """One seat's slice of a 南蛮入侵 (the whole resolution loops it; 节拍's extra settlement calls it alone)."""
        if self._has_equipment(target_id, "tengjia"):
            self._append_log(f"藤甲使【南蛮入侵】对{self._hero_name(self._player(target_id))}无效。", cards=(card_id,))
            return                       # the armour voids the trick: no window, no 杀 asked
        if (yield from self._nullification_window(target_id, card_id, trick_kind_id="barbarians", source_id=source_id,
                                                   by=by)):
            return
        response = yield from self._ask_kill_response(target_id, KillReason.BARBARIANS, source_id, card_id)
        if response:
            used_card, used_by = response
            virtual = used_card in self._response_extra_materials
            self._discard_response_materials(used_card)
            self._append_log(f"{self._hero_name(self._player(target_id))}为南蛮入侵打出【杀】。", cards=() if virtual else (used_card,))
            self._used_any.add(target_id)
            yield from self.fire("card_dodged", source=source_id, target=target_id, kind="barbarians", cards=(card_id,))
        else:
            yield from self._damage(source_id, target_id, 1, card_id, damage_kind=DamageKind.BARBARIANS)

    def _resolve_arrows(self, source_id: str, card_id: str, *, by: str | None = None) -> Generator[Any, Any, None]:
        for target in self._clockwise_order(source_id, include_start=False):
            if self.finished or not target.alive:
                continue
            yield from self._arrows_on(source_id, target.player_id, card_id, by=by)

    def _arrows_on(self, source_id: str, target_id: str, card_id: str, *,
                   by: str | None = None) -> Generator[Any, Any, None]:
        """One seat's slice of a 万箭齐发."""
        if self._has_equipment(target_id, "tengjia"):
            self._append_log(f"藤甲使【万箭齐发】对{self._hero_name(self._player(target_id))}无效。", cards=(card_id,))
            return                       # the armour voids the trick: no window, no 闪 asked
        if (yield from self._nullification_window(target_id, card_id, trick_kind_id="arrows", source_id=source_id,
                                                   by=by)):
            return
        dodged = yield from self._ask_flash(target_id, source_id, card_id)
        if dodged:
            self._append_log(f"{self._hero_name(self._player(target_id))}为万箭齐发打出【闪】。",
                             cards=(self._played_flash,) if self._played_flash else ())
            yield from self.fire("card_dodged", source=source_id, target=target_id, kind="arrows", cards=(card_id,))
        else:
            yield from self._damage(source_id, target_id, 1, card_id, damage_kind=DamageKind.ARROWS)

    def _resolve_peach_garden(self, source_id: str, card_id: str, *, by: str | None = None) -> Generator[Any, Any, None]:
        for target in self._clockwise_order(source_id):
            if self.finished:
                return
            if not target.alive or target.hp >= target.max_hp:
                continue
            if (yield from self._nullification_window(target.player_id, card_id, trick_kind_id="peach_garden",
                                                       source_id=source_id, by=by)):
                continue
            yield from self.heal(target.player_id, 1)
            self._append_log(f"桃园结义令{self._hero_name(target)}回复1点体力。")

    def _resolve_borrow_sword(self, source_id: str, wielder_id: str, target_id: str) -> Generator[Any, Any, None]:
        """What a 借刀杀人 does once it was not answered: the one who holds the weapon (``wielder_id``) is asked for a 杀 at
        ``target_id`` -- whom the user of the trick named when the card was used, as the card says (被要求者攻击范围内的
        一名角色, the user of the trick among them, the wielder never; ``_actions_of_card``).  The wielder decides whether it
        uses a 杀 at that target; where it does not, the weapon is the user's.  Nothing comes of it where the wielder
        holds no weapon now, or where the one it is aimed at is no longer in its reach (it fell, or moved out of reach,
        while the trick waited to be answered) -- as where nobody could be named.

        Until 2026-12-11 the play of the card named the wielder alone and the rules asked for the other seat here --
        upstream asked the wielder, and for a few hours the user of the trick --, so the person at the table chose one
        seat, saw the key that confirms come on, and was asked for the second after the card was played.  The user asked
        for both to be chosen before the card is played."""
        weapons = self._weapon_ids(wielder_id)
        if not weapons or not self._player(wielder_id).alive:
            return
        if target_id not in self._borrow_sword_targets(wielder_id, source_id):
            return
        response = yield from self._ask_kill_response(wielder_id, KillReason.BORROW_SWORD, target_id)
        if response:
            used_card, _provider_id = response
            self._append_log(f"{self._hero_name(self._player(wielder_id))}以借刀杀人的效果对{self._hero_name(self._player(target_id))}使用【杀】。",
                             cards=() if used_card in self._response_virtual_colors else (used_card,))
            yield from self._present_action("play", wielder_id, card_ids=(used_card,), target_ids=(target_id,),
                                            label=f"借刀杀人：{self._hero_name(self._player(wielder_id))}使用【杀】",
                                            effective_name="杀")
            virtual = used_card in self._response_virtual_colors
            yield from self._resolve_kill(wielder_id, target_id, used_card, active_play=False,
                                          card_color_override=self._response_virtual_colors.get(used_card),
                                          virtual_card=virtual,
                                          virtual_cards=(used_card, *self._response_extra_materials.get(used_card, ())) if virtual else ())
            self._discard_response_materials(used_card)
            return
        weapon_id = weapons[0]
        if self._player(source_id).alive and self._zone(self._player(wielder_id).equipment_zone_id).card_ids.count(weapon_id):
            yield from self._move_with_loss_triggers(
                weapon_id, self._player(source_id).hand_zone_id, owner_id=source_id,
                controller_id=source_id, visibility=Visibility.OWNER_ONLY)
            self._append_log(f"{self._hero_name(self._player(source_id))}因借刀杀人取得{self._hero_name(self._player(wielder_id))}的武器；武器收入手牌。")
        elif self._zone(self._player(wielder_id).equipment_zone_id).card_ids.count(weapon_id):
            self._discard_card(weapon_id)

    def _resolve_harvest(self, source_id: str, card_id: str, *, by: str | None = None) -> Generator[Any, Any, None]:
        count = len(self.live_players())
        revealed = self._draw_cards(count, "五谷丰登展示牌")
        if revealed is None:
            return
        for item in revealed:
            self.state.cards[item].visibility = Visibility.PUBLIC
        self._append_log("五谷丰登展示：" + "、".join(self._card_label(item) for item in revealed) + "。")
        # the cards are shown before anybody is asked (2026-12-19, the user's word: the window of the harvest stood
        # before no eyes when the question of 无懈可击 came): the stage keeps them through the windows and the picks
        # after this, and a 无懈可击 played takes the stage (its own cue) -- the interruption the player expects
        yield from self._present_action("harvest", source_id, card_ids=tuple(revealed), label="五谷丰登")
        remaining = list(revealed)
        for target in self._clockwise_order(source_id):
            if self.finished or not target.alive or not remaining:
                continue
            cancelled = yield from self._nullification_window(target.player_id, card_id, trick_kind_id="harvest",
                                                              source_id=source_id, by=by)
            if self.finished:
                break
            if cancelled:
                self._append_log(f"{self._hero_name(target)}的五谷目标被无懈，跳过取牌。")
                continue
            options = tuple(ChoiceOption(f"take:{item}", self._card_label(item), "take", item) for item in remaining)
            # the context says everything that was revealed, in the order it was: a page shows the whole of it and the
            # cards taken already dimmed (2026-12-11, the user asked for it).  It says nothing to the rules
            choice = yield from self._ask(target.player_id, "harvest_pick", "五谷丰登", "请选择一张展示牌；此效果不能主动放弃。", options,
                                          context={"pool": tuple(revealed)})
            selected = next(option.value for option in options if option.choice_id == choice)
            remaining.remove(selected)
            self._move(selected, target.hand_zone_id, owner_id=target.player_id,
                       controller_id=target.player_id, visibility=Visibility.OWNER_ONLY)
            self._append_log(f"{self._hero_name(target)}从五谷丰登中取得一张牌。", private_to=(target.player_id,))
            yield from self.fire("cards_obtained", only=target.player_id, cards=(selected,), how="card")
        for item in tuple(remaining):
            if self._zone("resolving").card_ids.count(item):
                self._discard_card(item)

    def _resolve_dismantle(self, source_id: str, target_id: str, area_choice: str | None, card_id: str) -> Generator[Any, Any, None]:
        if not self._may_name(source_id, target_id, "dismantle", card_id):
            self._append_log(f"{self._hero_name(self._player(target_id))}不能成为【过河拆桥】的目标。")
            return
        selected, area = yield from self._choose_target_card(source_id, target_id, area_choice, "dismantle", "过河拆桥")
        if selected and area == "environment":
            # an environment of the character's area (万象天境): it goes with its card, and nobody loses a card by it
            self._environment_dismantled(target_id, selected)
            yield from self._present_action("effect", source_id, card_ids=(selected,),
                                            label=f"移除【{self._definition(selected).name}】")
            return
        if selected:
            yield from self._discard_with_loss_triggers(selected)
            # 一张被弃置的牌是谁的哪张，战报里说它（2026-12-13，用户的第七份清单）：从隐藏手牌里随机弃置的那张
            # 也是——弃置是给所有人看的，牌进了弃牌堆，不再是隐藏的
            self._append_log(f"过河拆桥弃置{self._hero_name(self._player(target_id))}的【{self._definition(selected).name}】。",
                             cards=(selected,))
            # the card the trick acted on stands beside it on the stage (2026-12-19, the user's word: the right card is
            # the one that took effect by it -- 过河拆桥被弃的那张), the trick itself staying on the left
            yield from self._present_action("effect", source_id, card_ids=(selected,),
                                            label=f"弃置【{self._definition(selected).name}】")

    def _resolve_steal(self, source_id: str, target_id: str, area_choice: str | None, card_id: str) -> Generator[Any, Any, None]:
        if (self._has_skill(target_id, "qianxun")
                or (not self._has_skill(source_id, "qicai") and self.distance(source_id, target_id) != 1)
                or not self._may_name(source_id, target_id, "steal", card_id)):
            return
        selected, area = yield from self._choose_target_card(source_id, target_id, area_choice, "steal", "顺手牵羊")
        if selected:
            # the card the trick acted on stands beside it on the stage (2026-12-19, as 过河拆桥's): shown while it is
            # still public, before it moves into a hand
            yield from self._present_action("effect", source_id, card_ids=(selected,),
                                            label=f"取得【{self._definition(selected).name}】")
            actor = self._player(source_id)
            yield from self._move_with_loss_triggers(selected, actor.hand_zone_id, owner_id=source_id,
                                                    controller_id=source_id, visibility=Visibility.OWNER_ONLY)
            label = "隐藏手牌" if area == "hand" else "明置牌"
            self._append_log(f"顺手牵羊取得{self._hero_name(self._player(target_id))}的一张{label}。",
                             private_to=(source_id,))

    def _choose_target_card(self, source_id: str, target_id: str, area_choice: str | None,
                            prompt_key: str, title: str, *, areas: tuple[str, ...] | None = None
                            ) -> Generator[Any, Any, tuple[str | None, str | None]]:
        # 过河拆桥 may name an environment of the character's area, 顺手牵羊 may not (the draft's 1.8)
        clears = prompt_key != "steal"
        if not self._player(target_id).alive or not self._has_interactable_card(target_id, environment=clears):
            return None, None
        found = dict(self._interactable_areas(target_id, environment=clears))
        if areas is not None:
            # only the areas the card's own words name (2027-01-01, the user's word for PENDING 93: 判定区的牌不是
            # 角色（拥有）的牌 -- a card of a character's HAND or EQUIPMENT is the card's own words; the judgment
            # area is a character's only where a rule says an AREA, as 过河拆桥's and 顺手牵羊's do)
            found = {name: label for name, label in found.items() if name in areas}
        areas = found
        if self.opens_for(source_id):
            # the person: which area, and which of its visible cards, is one 段 with no 取消 -- the card is used
            # and its settlement must choose (取消 would mean nothing: the trick is already on the table).  A
            # computer seat is asked as it was: the two questions, the hidden hand drawn by lot between them, an
            # area of one card taken without a question -- so the places are asked with no word of their own for
            # the computer (hint=False: its rule for the kind reads the seat named in the context).
            asked = area_choice is None or area_choice not in areas
            here = None if asked else area_choice
            slots = []
            if asked:
                slots.append(Slot.one(f"{prompt_key}_area", title,
                                      f"选择{self._hero_name(self._player(target_id))}的一个有牌区域。",
                                      tuple((area, label.replace("弃置", "取得") if prompt_key == "steal" else label, area)
                                            for area, label in areas.items()),
                                      context={"target_id": target_id}, hint=False))

            def visible(before, named):
                zone = before[0][0] if before else here
                if zone is None or zone == "hand":
                    return None                             # the hidden hand is drawn by lot
                pickable = self._pickable(target_id, zone)
                return pickable if len(pickable) > 1 else None    # an area of one card is taken without a question

            slots.append(Slot.cards(f"{prompt_key}_visible_card", title, "选择一张明置牌。", visible,
                                    category="card", context={"target_id": target_id}, hint=False))
            taken = yield from self.ask_segment_of(title, source_id, *slots, cancel=False,
                                                   context={"target_id": target_id})
            if asked:
                zone = taken[0][0] if taken and taken[0] else None
                picked = tuple(taken[1]) if len(taken) > 1 else ()
            else:
                zone, picked = here, (tuple(taken[0]) if taken and taken[0] else ())
            if zone is None:
                return None, None
            pickable = self._pickable(target_id, zone)
            if not pickable:
                return None, zone
            if zone == "hand":
                return self.state.random_stream.choice(pickable), zone
            if picked:
                return picked[0], zone
            return pickable[0], zone                        # the area offered one card: it is taken without a question
        if area_choice is None or area_choice not in areas:
            options = tuple(ChoiceOption(area, label.replace("弃置", "取得") if prompt_key == "steal" else label, area)
                            for area, label in areas.items())
            # the seat is named in the context: a page's tray shows its slots (not the rules' concern)
            area_choice = yield from self._ask(source_id, f"{prompt_key}_area", title,
                                               f"选择{self._hero_name(self._player(target_id))}的一个有牌区域。", options,
                                               context={"target_id": target_id})
        cards = self._pickable(target_id, area_choice)
        if not cards:
            return None, area_choice
        if area_choice == "hand":
            return self.state.random_stream.choice(cards), area_choice
        if len(cards) == 1:
            return cards[0], area_choice
        options = tuple(ChoiceOption(f"card:{item}", self._card_label(item), "card", item)
                        for item in cards)
        selected = yield from self._ask(source_id, f"{prompt_key}_visible_card", title,
                                        "选择一张明置牌。", options, context={"target_id": target_id})
        return selected.removeprefix("card:"), area_choice

    def _resolve_fanjian(self, source_id: str, target_id: str) -> Generator[Any, Any, None]:
        source = self._player(source_id)
        target = self._player(target_id)
        hand = self._free_hand(source_id)
        if not hand or not target.alive:
            return
        choices = tuple(ChoiceOption(suit.value, label, suit.value) for suit, label in (
            (Suit.SPADES, "黑桃"), (Suit.HEARTS, "红桃"),
            (Suit.CLUBS, "梅花"), (Suit.DIAMONDS, "方块"),
        ))
        guess = yield from self._ask(target_id, "fan_jian_suit", "反间猜花色", "选择一种花色，再展示周瑜随机一张手牌。", choices)
        card_id = self.state.random_stream.choice(tuple(hand))
        self.state.cards[card_id].temporary_marks.add("fanjian_pending")
        yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=source_id,
                                                controller_id=source_id, visibility=Visibility.PUBLIC)
        actual_suit = self._definition(card_id).suit.value
        self._append_log(f"周瑜反间展示【{self._definition(card_id).name}】（{actual_suit}）。")
        if guess != actual_suit:
            self._append_log(f"猜错花色，{self._hero_name(target)}受到周瑜造成的1点伤害；展示牌处于隔离区，不能用于自救。")
            yield from self._damage(source_id, target_id, 1, None, damage_kind=DamageKind.FANJIAN)
            if self.finished:
                if card_id in self._zone("resolving").card_ids:
                    if target.alive:
                        self._move(card_id, target.hand_zone_id, owner_id=target_id,
                                   controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                    else:
                        self._move(card_id, source.hand_zone_id, owner_id=source_id,
                                   controller_id=source_id, visibility=Visibility.OWNER_ONLY)
                    self.state.cards[card_id].temporary_marks.discard("fanjian_pending")
                return
        if self._zone("resolving").card_ids.count(card_id):
            if target.alive:
                self._move(card_id, target.hand_zone_id, owner_id=target_id,
                           controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                self.state.cards[card_id].temporary_marks.discard("fanjian_pending")
                self._append_log(f"{self._hero_name(target)}存活，获得反间展示牌。")
                yield from self.fire("cards_obtained", only=target_id, cards=(card_id,), how="skill")
            else:
                self._move(card_id, source.hand_zone_id, owner_id=source_id,
                           controller_id=source_id, visibility=Visibility.OWNER_ONLY)
                self.state.cards[card_id].temporary_marks.discard("fanjian_pending")
                self._append_log("反间目标死亡，展示牌退回周瑜手中。")
                yield from self.fire("cards_obtained", only=source_id, cards=(card_id,), how="skill")

    def _damage(self, source_id: str | None, target_id: str, amount: int, card_id: str | None, *, damage_kind: DamageKind,
                nature: str | None = None, skill: str | None = None, _transmitted: bool = False,
                harm_cards: tuple[str, ...] = ()) -> Generator[Any, Any, None]:
        """Damage is dealt.  ``nature``: ordinary (None), fire or thunder; 闪电 is thunder.  ``skill``: the skill that
        dealt it.  ``_transmitted``: a blow the chain carried, which carries no further.  ``harm_cards``: the cards
        the blow stands for where it is not one card (a 丈八蛇矛's 杀 of two)."""
        if self.finished:
            return
        target = self._player(target_id)
        if not target.alive:
            return
        if self.in_state(target_id, SUBSTITUTE) and self._environment_keeps_the_blow(target_id):
            return                  # 替身 (万象天境): the blow is cancelled outright, before any skill has a say
        if (source_id and source_id == self.state.current_player_id
                and self.state.phase is GamePhase.PLAY
                and source_id in self._luoyi_bonus
                and damage_kind in {DamageKind.KILL, DamageKind.AXE, DamageKind.DUEL}):
            amount += 1
            self._append_log(f"许褚发动裸衣，本次{damage_kind_label(damage_kind)}伤害+1。")
        if nature is None:
            nature = "thunder" if damage_kind is DamageKind.LIGHTNING else "normal"
        yield from self._event("damage", source_id, self._damage_inner(source_id, target_id, amount, card_id, damage_kind,
                                                                      nature, skill, _transmitted=_transmitted,
                                                                      harm_cards=harm_cards))

    def _damage_inner(self, source_id: str | None, target_id: str, amount: int, card_id: str | None, damage_kind: DamageKind,
                      nature: str = "normal", skill: str | None = None, *, _transmitted: bool = False,
                      harm_cards: tuple[str, ...] = ()) -> Generator[Any, Any, None]:
        target = self._player(target_id)
        source = self._player(source_id) if source_id else None
        harm = card_id                          # what dealt the damage (``card_id`` is a loop's name further down)
        cards = (harm,) if harm else tuple(harm_cards)
        if self._hooked_damage():
            # the skills have their say before the damage is dealt: it may be more, less, of another nature, dealt
            # to another player, or not at all
            yield from self.settle()
            outcome = yield from self.damage_gate(source_id, target_id, amount, harm, damage_kind, nature, skill,
                                                  cards=cards)
            if outcome is None or self.finished or not self._player(target_id).alive:
                return
            source_id, target_id, amount, nature = outcome
            target = self._player(target_id)
            source = self._player(source_id) if source_id else None
            yield from self.settle()                  # what 破格 earned by a locked skill it ignored
        elif self._environments:
            # no skill has a say where damage is dealt; the environments may (薄雾场地, asked inside the gate otherwise):
            # no skill's least is asked after it here, so what it cut is what the blow is
            was = amount
            amount = self.environment_cuts(source_id, target_id, amount, harm, damage_kind)
            self.environment_cut_told(target_id, was, amount, amount)
        if self._environments:
            nature = self._environment_nature_told(nature)       # 大晴天, 雨天: every damage of one nature (万象天境)
        if (source and damage_kind in {DamageKind.KILL, DamageKind.AXE}
                and self._has_equipment(source_id, "kirin_bow")):
            mounts = tuple(card_id for card_id in self._free_equipment(target_id)
                           if CARD_KIND_BY_ID[self._definition(card_id).kind_id].subtype
                           in {"horse_plus_one", "horse_minus_one"})
            if mounts:
                choices = (ChoiceOption("pass", "不发动麒麟弓", "pass"),) + tuple(
                    ChoiceOption(f"mount:{card_id}", f"弃置坐骑【{self._definition(card_id).name}】", "mount", card_id)
                    for card_id in mounts
                )
                answer = yield from self._ask(source_id, "kirin_bow", "麒麟弓",
                                              "杀将造成伤害；可先弃置目标装备区的一匹坐骑。", choices)
                if answer and answer.startswith("mount:"):
                    mount_id = answer.removeprefix("mount:")
                    if mount_id in self._zone(target.equipment_zone_id).card_ids:
                        yield from self._discard_with_loss_triggers(mount_id)
                    if self.finished:
                        return
        sword_ignores = (damage_kind in {DamageKind.KILL, DamageKind.AXE} and source_id is not None
                         and (self._has_equipment(source_id, "qinggang_sword") or self._lent.get(source_id) == "qinggang_sword"))
        if nature == "fire" and self._has_equipment(target_id, "tengjia") and not sword_ignores:
            amount += 1
            self._append_log(f"藤甲使{self._hero_name(target)}受到的火焰伤害+1。")
        if amount > 1 and self._has_equipment(target_id, "baiyin_lion") and not sword_ignores:
            self._append_log(f"白银狮子防止了{amount - 1}点多余的伤害。")
            amount = 1
        dealt = NATURES.get(nature, "") + damage_kind_label(damage_kind) if nature != "normal" else damage_kind_label(damage_kind)
        chained = self.in_state(target_id, "chained")    # read before the blow lands: a seat that dies of it is unchained by its death, and the chain carries on all the same
        absorbed = min(target.armour, amount)      # the armour takes the damage first (the draft's 护甲: even a
        if absorbed:                               # full absorb is still this damage: the lines and the timings run)
            target.armour -= absorbed
            yield from self.fire("armour_lost", only=target_id, lost=absorbed)
        lost = amount - absorbed
        target.hp -= lost
        if absorbed:
            self._append_log(f"{self._hero_name(target)}受到{self._hero_name(source) if source else '无来源'}造成的{amount}点{dealt}伤害，"
                             f"护甲抵挡{absorbed}点，体力降至{target.hp}。")
        else:
            self._append_log(f"{self._hero_name(target)}受到{self._hero_name(source) if source else '无来源'}造成的{amount}点{dealt}伤害，体力降至{target.hp}。")
        yield from self._present_action("damage", source_id, target_ids=(target_id,), label=f"−{lost}")
        if target.hp <= 0:
            rescued = yield from self._rescue(target_id)
            if not rescued:
                yield from self._player_dies(target_id, source_id)
                if self.finished:
                    return
            elif target.hp > 0:
                self._append_log(f"{self._hero_name(target)}脱离濒死。")
        if self._environments and not self.finished:
            yield from self._environment_after_damage(source_id, target_id)      # 大晴天, 雨天 draw (万象天境)
        said = dict(amount=amount, cards=cards, kind=CARD_OF_DAMAGE.get(damage_kind), damage_kind=damage_kind, nature=nature, by=skill)
        if source_id and source_id != target_id and not self.finished:
            # whose damage it was hears that it dealt it (贪婪, 迷雾, ...), the dead target no less
            if self._environments:
                self._environment_dealt.add(source_id)        # 青草场地 asks who dealt damage in the turn
            yield from self.fire("dealt_damage", only=source_id, target=target_id, source=source_id, **said)
        if not target.alive or self.finished:
            # the seat died of the blow: the chain carries it on all the same, before anything else -- an attribute
            # blow only, and NOT one the chain itself carried (a carried blow carries no further: the living path
            # below asks the same of _transmitted; the dying path did not, and a chained seat that died OF a carried
            # blow carried it on again -- the seats of the chain took the same blow twice, PENDING 171.  The gate's
            # suite drew a game where a chained seat died of a plain 杀 and the engine came apart here, 2026-12-24:
            # the live path asked the nature, this one did not)
            if chained and not _transmitted and nature in {"fire", "thunder"} and not self.finished:
                yield from self._carry_the_chain(source_id, target_id, amount, harm, damage_kind, nature, skill)
            return
        yield from self.fire("damaged", only=target_id, source=source_id, **said)
        if not self.finished:
            # the news every table hears (no only=): the legendary skills of the pack L00 read the damage done to
            # OTHER seats of their region (逆袭), which the per-seat `damaged` (only=) does not carry
            yield from self.fire("regional_damage", target=target_id, source=source_id, **said)
        if not target.alive or self.finished:
            return
        if self._has_skill(target_id, "jianxiong") and card_id and self._zone("resolving").card_ids.count(card_id):
            choices = (ChoiceOption("take", f"取得伤害牌【{self._definition(card_id).name}】", "take", card_id),
                       ChoiceOption("pass", "不发动奸雄", "pass"))
            answer = yield from self._ask(target_id, "jianxiong", "奸雄", "牌造成伤害且曹操存活，可取得仍在结算中的伤害牌。", choices)
            if answer == "take" and self._zone("resolving").card_ids.count(card_id):
                self._move(card_id, target.hand_zone_id, owner_id=target_id,
                           controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("曹操发动奸雄，取得造成伤害的牌。")
                yield from self.fire("cards_obtained", only=target_id, cards=(card_id,), how="skill")
        if self._has_skill(target_id, "fankui") and source and source.alive:
            worn, in_hand = self._free_equipment(source_id), self._free_hand(source_id)    # a card marked 切裂 is not taken
            if worn or in_hand:
                options = [ChoiceOption("pass", "不发动反馈", "pass")]
                options += [ChoiceOption(f"take:{item}", f"取得装备【{self._definition(item).name}】", "take_public", item) for item in worn]
                if in_hand:
                    options.append(ChoiceOption("take_random_hand", "随机取得一张隐藏手牌", "take_hidden"))
                answer = yield from self._ask(target_id, "fankui", "反馈", "受到一次伤害并存活后，可获得伤害来源的一张手牌或装备。", tuple(options))
                if answer == "take_random_hand":
                    item = self.state.random_stream.choice(in_hand)
                    yield from self._move_with_loss_triggers(
                        item, target.hand_zone_id, owner_id=target_id,
                        controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                    if self.finished:
                        return
                    self._append_log(f"司马懿发动反馈，随机取得{self._hero_name(source)}一张隐藏手牌。")
                elif answer and answer.startswith("take:"):
                    item = answer.split(":", 1)[1]
                    yield from self._move_with_loss_triggers(
                        item, target.hand_zone_id, owner_id=target_id,
                        controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                    if self.finished:
                        return
                    self._append_log(f"司马懿发动反馈，取得{self._hero_name(source)}一件装备。")
        if self._has_skill(target_id, "ganglie"):
            trigger = yield from self._ask(
                target_id, "ganglie_trigger", "刚烈",
                "受到伤害后，可发动刚烈进行判定。",
                (ChoiceOption("yes", "发动刚烈", "trigger"),
                 ChoiceOption("pass", "不发动刚烈", "pass")),
            )
            if trigger == "yes":
                result = yield from self._judge(target_id, "刚烈")
                if self.finished:
                    return
                if result:
                    yield from self._settle_judgment(target_id, result)
                    if self.finished:
                        return
                if result and self._definition(result).suit is not Suit.HEARTS:
                    if source and source.alive:
                        hand = self._free_hand(source_id)
                        if len(hand) >= 2:
                            options = (ChoiceOption("damage", "受到夏侯惇造成的1点伤害", "damage"),) + tuple(
                                ChoiceOption(f"discard:{item}", self._card_label(item), "discard", item)
                                for item in hand
                            )
                            answer = yield from self._ask(source_id, "ganglie", "刚烈", "选择同时弃置两张手牌，或受到夏侯惇造成的1点伤害。", options, min_choices=1, max_choices=2, context={"target_id": target_id})
                            if isinstance(answer, tuple) and len(answer) == 2:
                                thrown = tuple(choice.removeprefix("discard:") for choice in answer)
                                yield from self._discard_many_with_loss_triggers(thrown)
                                self._append_log(f"{self._hero_name(source)}为刚烈同时弃置两张手牌：{'、'.join('【' + self._definition(item).name + '】' for item in thrown)}。",
                                                 cards=thrown)
                            elif answer == "damage":
                                yield from self._damage(target_id, source_id, 1, None, damage_kind=DamageKind.GANG_LIE)
                        else:
                            self._append_log(f"{self._hero_name(source)}手牌不足两张，受到刚烈伤害。")
                            yield from self._damage(target_id, source_id, 1, None, damage_kind=DamageKind.GANG_LIE)
                    else:
                        self._append_log("刚烈伤害没有来源，无法执行来源的弃牌或受伤选择。")
            else:
                self._append_log("夏侯惇不发动刚烈。")
        if self._has_skill(target_id, "yiji"):
            for damage_index in range(amount):
                if self.finished or not target.alive:
                    return
                drawn = self._draw_cards(2, "郭嘉遗计")
                if drawn is None:
                    return
                for card_id in drawn:
                    self._move(card_id, target.hand_zone_id, owner_id=target_id,
                               controller_id=target_id, visibility=Visibility.OWNER_ONLY)
                self._append_log(f"郭嘉因第{damage_index + 1}点伤害发动遗计，摸两张牌。",
                                 private_to=(target_id,))
                yield from self.fire("cards_obtained", only=target_id, cards=tuple(drawn), how="skill")
                for card_id in drawn:
                    choices = (ChoiceOption("keep", "自己保留", "keep"),) + tuple(
                        ChoiceOption(f"give:{player.player_id}", f"交给{self._hero_name(player)}", "target", player.player_id)
                        for player in self.live_players()
                    )
                    choice = yield from self._ask(target_id, "yiji_give", "遗计",
                                                  "选择自己保留这张牌，或交给一名角色。", choices)
                    if choice.startswith("give:"):
                        recipient_id = choice.removeprefix("give:")
                        if self._player(recipient_id).alive and card_id in self._zone(target.hand_zone_id).card_ids:
                            yield from self._move_with_loss_triggers(
                                card_id, self._player(recipient_id).hand_zone_id,
                                owner_id=recipient_id, controller_id=recipient_id,
                                visibility=Visibility.OWNER_ONLY)
        if not _transmitted and nature in {"fire", "thunder"} and not self.finished and chained:
            # the chain: a carried blow carries no further (_transmitted)
            yield from self._carry_the_chain(source_id, target_id, amount, harm, damage_kind, nature, skill)

    def _carry_the_chain(self, source_id: str | None, target_id: str, amount: int, harm: str | None,
                         damage_kind: DamageKind, nature: str, skill: str | None) -> Generator[Any, Any, None]:
        """The chain (the 军争 rules): the attribute damage a chained seat took is carried, with what dealt it, to
        every other seat in the chain, in the order of the seats from the first; then every one of them, the seat
        struck first included, is unchained -- a seat chained alone is unchained by the blow too.  A carried blow
        carries no further."""
        target = self._player(target_id)
        others = tuple(seat for seat in self.live_players()
                       if seat.player_id != target_id and self.in_state(seat.player_id, "chained"))
        if others:
            names = "、".join(self._hero_name(seat) for seat in others)
            self._append_log(f"连环状态传导此{NATURES.get(nature, "")[0]}伤害至{names}。")
            for seat in others:
                if self.finished:
                    return
                yield from self._damage(source_id, seat.player_id, amount, harm,
                                        damage_kind=damage_kind, nature=nature, skill=skill, _transmitted=True)
            unchained = f"{names}与{self._hero_name(target)}" if target.alive else names
        else:
            unchained = self._hero_name(target)
        reset = tuple(seat for seat in (*others, target) if seat.alive and self.in_state(seat.player_id, "chained"))
        for seat in reset:
            self.set_state(seat.player_id, "chained", False)
        if reset:
            self._append_log(f"{unchained}解除连环状态。")

    def _rescue(self, dying_id: str) -> Generator[Any, Any, bool]:
        order = self._clockwise_order(self.state.current_player_id or dying_id)
        yield from self.settle()
        said = yield from self.fire("dying", only=dying_id, doomed=False)
        if not self.finished:
            # the news every table hears (no only=): the legendary skills of the pack L00 read another seat's
            # dying (地控's 桃), which the per-seat `dying` (only=) does not carry
            yield from self.fire("any_dying", seat=dying_id)
        if self.finished:
            return self._player(dying_id).hp > 0
        if self._player(dying_id).hp > 0:
            return True                     # a skill brought it back before anyone was asked for a 桃
        if said.doomed:
            return False                    # a skill does what it does, and the player dies all the same
        full_round_passed = 0
        cursor = 0
        while not self.finished and self._player(dying_id).hp <= 0 and full_round_passed < len(order):
            rescuer = order[cursor % len(order)]
            cursor += 1
            peaches = [card_id for card_id in self._free_hand(rescuer.player_id) if self._definition(card_id).kind_id == "tao"]
            jiu_cards: tuple[str, ...] = ()
            if rescuer.player_id == dying_id:
                jiu_cards = tuple(card_id for card_id in self._free_hand(dying_id)
                                  if self._definition(card_id).kind_id == "jiu")
            jijiu_cards: tuple[str, ...] = ()
            if rescuer.player_id != self.state.current_player_id and self._has_skill(rescuer.player_id, "jijiu"):
                sources = (*self._free_hand(rescuer.player_id), *self._free_equipment(rescuer.player_id))
                jijiu_cards = tuple(card_id for card_id in sources
                                    if self._color(card_id) == "red"
                                    and self._definition(card_id).kind_id != "tao")
            offered = self.response_options(rescuer.player_id, "tao")
            skill_offers = self.rescue_offers(rescuer.player_id, dying_id)
            if not peaches and not jiu_cards and not jijiu_cards and not offered and not skill_offers:
                full_round_passed += 1
                continue
            dying = self._player(dying_id)
            extra = (
                self.state.mode_id == "five_player_identity"
                and self._has_skill(dying_id, "jiuyuan")
                and dying.identity == Identity.LORD.value
                and rescuer.player_id != dying_id
                and HERO_BY_ID[rescuer.hero_id].faction is Faction.WU
            )
            options = ((ChoiceOption("pass", "放弃本次救援机会", "pass", {"target_id": dying_id}),) + tuple(
                ChoiceOption(option_id, label, "skill", {"target_id": dying_id})
                for option_id, label, _skill in skill_offers
            ) + tuple(
                ChoiceOption(f"peach:{card_id}", f"使用【桃】（{self._card_point_label(card_id)}）", "peach", card_id)
                for card_id in peaches
            ) + tuple(ChoiceOption(f"jijiu:{card_id}", f"急救：以红色牌当【桃】（{self._card_label(card_id)}）", "peach", card_id)
                     for card_id in jijiu_cards)
            + tuple(ChoiceOption(f"jiu:{card_id}", f"对自己使用【酒】（{self._card_point_label(card_id)}）", "peach", card_id)
                    for card_id in jiu_cards) + offered)
            answer = yield from self._ask(rescuer.player_id, "rescue", "濒死救援", f"{self._hero_name(self._player(dying_id))}体力为{self._player(dying_id).hp}，需回复至正数。", options, context={"target_id": dying_id})
            if answer and any(answer == option_id for option_id, _label, _skill in skill_offers):
                yield from self.rescue_by_option(rescuer.player_id, dying_id, answer)
                continue
            if answer and answer.startswith("peach:"):
                card_id = answer.split(":", 1)[1]
                yield from self._discard_with_loss_triggers(card_id, how="used")
                yield from self._present_action("rescue", rescuer.player_id, card_ids=(card_id,),
                                                target_ids=(dying_id,), label=f"{self._hero_name(rescuer)}使用桃救援",
                                                effective_name="桃")
                amount = 1 + (1 if extra else 0)
                yield from self.heal(dying_id, amount, reason="tao", source_id=rescuer.player_id)
                self._append_log(f"{self._hero_name(rescuer)}使用桃救援{self._hero_name(self._player(dying_id))}。")
                full_round_passed = 0
                cursor = max(0, cursor - 1)
                if self._player(dying_id).hp > 0:
                    return True
            elif answer and answer.startswith("jijiu:"):
                card_id = answer.split(":", 1)[1]
                yield from self._discard_with_loss_triggers(card_id, how="used")
                yield from self._present_action("rescue", rescuer.player_id, card_ids=(card_id,),
                                                target_ids=(dying_id,), label=f"{self._hero_name(rescuer)}发动急救",
                                                effective_name="桃")
                amount = 1 + (1 if extra else 0)
                yield from self.heal(dying_id, amount, reason="tao", source_id=rescuer.player_id)
                self._append_log(f"{self._hero_name(rescuer)}发动急救，红色牌当桃救援{self._hero_name(self._player(dying_id))}。")
                full_round_passed = 0
                # C-03: ask this same rescuer again if the dying player is still at 0 or less.
                cursor = max(0, cursor - 1)
                if self._player(dying_id).hp > 0:
                    return True
            elif answer and answer.startswith("jiu:"):
                card_id = answer.split(":", 1)[1]
                yield from self._discard_with_loss_triggers(card_id, how="used")
                yield from self._present_action("rescue", rescuer.player_id, card_ids=(card_id,),
                                                target_ids=(dying_id,), label=f"{self._hero_name(rescuer)}使用【酒】",
                                                effective_name="桃")
                yield from self.heal(dying_id, 1, reason="tao", source_id=rescuer.player_id)
                self._append_log(f"{self._hero_name(rescuer)}对自己使用【酒】，当作【桃】脱离濒死。", cards=(card_id,))
                full_round_passed = 0
                cursor = max(0, cursor - 1)
                if self._player(dying_id).hp > 0:
                    return True
            elif self.skill_response(answer) is not None:
                # a skill lets this card stand for a 桃 (王牌)
                skill, card_id = self.skill_response(answer)
                yield from skill.respond(self, rescuer.player_id, "tao", card_id)
                if self.finished:
                    break
                yield from self._discard_with_loss_triggers(card_id, how="used")
                yield from self._present_action("rescue", rescuer.player_id, card_ids=(card_id,),
                                                target_ids=(dying_id,), label=f"{self._hero_name(rescuer)}以此牌当【桃】救援",
                                                effective_name="桃")
                yield from self.heal(dying_id, 1 + (1 if extra else 0))
                self._append_log(f"{self._hero_name(rescuer)}发动{skill.name}，以此牌当【桃】救援{self._hero_name(self._player(dying_id))}。")
                full_round_passed = 0
                cursor = max(0, cursor - 1)
                if self._player(dying_id).hp > 0:
                    return True
            else:
                full_round_passed += 1
        return self._player(dying_id).hp > 0

    def _mount_next(self, player_id: str) -> None:
        """擂台: the next hero of the seat's bench takes the fallen one's place.  What the fallen one wears and
        what lay over it is discarded, the hand is discarded with the fallen one and dealt anew at four cards
        (2027-01-03, the user's word for PENDING 180: 手牌重摸到4张), the new one enters at its own full vigour,
        and the skills it had are gone with it (the flags the skills keep are the new hero's to begin anew).
        A hero of the bench that hides behind another's face (索罗亚克's 幻影) hides as it mounts: which hero
        was decided when the roster was laid out (``engine/match.py``)."""
        player = self._player(player_id)
        fallen = self._hero_name(player)
        for zone_id in (player.equipment_zone_id, player.judgment_zone_id):
            for card_id in tuple(self._zone(zone_id).card_ids):
                self._discard_card(card_id)
        for card_id in tuple(self._zone(player.hand_zone_id).card_ids):
            self._discard_card(card_id)
        for zone in pile_zones(self.state, player):       # what skills laid over its card goes too
            for card_id in tuple(zone.card_ids):
                self._discard_card(card_id)
        if self.in_state(player_id, "chained"):           # the fallen leave the chain (the chain carries on all the same)
            self.set_state(player_id, "chained", False)
        self._environment_player_dies(player_id)          # its environments go too, and the weather and terrain it set
        hero_id = player.bench_hero_ids[0]
        hero = HERO_BY_ID[hero_id]
        player.hero_id = hero_id
        player.max_hp = hero.base_hp
        player.hp = hero.base_hp
        player.armour = hero.armour
        player.flags = {}
        player.bench_hero_ids = player.bench_hero_ids[1:]
        if disguise := self.state.disguise_by_hero.get(hero_id):
            player.flags["disguise"] = disguise
        self._skills_dirty = True        # the seat's skills are another hero's now: the listeners stand until told again
        drawn = self._draw_cards(4, "替其上场")
        for item in drawn or ():
            self._move(item, player.hand_zone_id, owner_id=player_id, controller_id=player_id,
                       visibility=Visibility.OWNER_ONLY)
        if drawn:
            self._append_log(f"{fallen}被击败！{self._hero_name(player)}替其上场，重摸4张手牌。", cards=tuple(drawn))
        else:
            self._append_log(f"{fallen}被击败！{self._hero_name(player)}替其上场。")

    def _player_dies(self, player_id: str, killer_id: str | None) -> Generator[Any, Any, None]:
        """A player dies, and what its killer got for it is obtained as any cards are (the skills hear of it); in
        斗地主 the peasant who is left picks how it is made whole, in 欢乐成双 the partner of the pair draws one."""
        if killer_id:
            before = len(self._zone(self._player(killer_id).hand_zone_id).card_ids)
            self._kill_player(player_id, killer_id)
            gained = tuple(self._zone(self._player(killer_id).hand_zone_id).card_ids)[before:]
            if gained:
                yield from self.fire("cards_obtained", only=killer_id, cards=gained, how="skill")
        else:
            self._kill_player(player_id, killer_id)
        yield from self._peasant_aid(player_id)
        self._pair_draw(player_id)

    def _pair_draw(self, dead_id: str) -> None:
        """欢乐成双: when one of a pair dies, the other draws one card (the teams are public, so the survivor knows
        why).  No one is asked, so this is no coroutine."""
        if self.finished or self.state.mode_id != "happy_pair":
            return
        side = self._player(dead_id).identity
        partner = next((item for item in self.live_players() if item.identity == side), None)
        if partner is None:
            return
        drawn = self._draw_cards(1, "欢乐成双")
        for item in drawn or ():
            self._move(item, partner.hand_zone_id, owner_id=partner.player_id,
                       controller_id=partner.player_id, visibility=Visibility.OWNER_ONLY)
        if drawn:
            self._append_log(f"【欢乐成双】{self._hero_name(partner)}的队友阵亡，摸一张牌。", cards=tuple(drawn))

    def _peasant_aid(self, dead_id: str) -> Generator[Any, Any, None]:
        """斗地主: when one peasant dies, the other may regain one vigour or draw two cards (the dead one's side is
        public, so the survivor knows it was helped)."""
        if self.finished or self.state.mode_id != "two_heroes":
            return
        if self._player(dead_id).identity != "peasant":
            return
        survivor = next((item for item in self.live_players() if item.identity == "peasant"), None)
        if survivor is None:
            return
        answer = yield from self._ask(
            survivor.player_id, "peasant_aid", "补偿",
            "另一名农民阵亡。你可以回复1点体力，或摸两张牌。",
            (ChoiceOption("heal", "回复1点体力", "heal"), ChoiceOption("draw", "摸两张牌", "draw")))
        if answer == "heal":
            self._recover(survivor.player_id, 1)
        elif answer == "draw":
            drawn = self._draw_cards(2, "补偿")
            for item in drawn or ():
                self._move(item, survivor.hand_zone_id, owner_id=survivor.player_id,
                           controller_id=survivor.player_id, visibility=Visibility.OWNER_ONLY)
            if drawn:
                self._append_log(f"{self._hero_name(survivor)}摸两张牌。", cards=tuple(drawn))

    def _kill_player(self, player_id: str, killer_id: str | None) -> None:
        player = self._player(player_id)
        if not player.alive:
            return
        if self.state.mode_id == "arena" and player.bench_hero_ids:
            # 擂台: the fallen hero's side sends the next of its bench at once, and the turn in progress goes on:
            # the seat never leaves the table (the mount is synchronous, no one observes between), so nothing of
            # the turn engine has to know of it.  The side whose bench has run out dies the normal way below.
            self._mount_next(player_id)
            return
        player.alive = False
        player.identity_public = True
        self._append_log(f"{self._hero_name(player)}阵亡，身份公开。")
        for zone_id in (player.hand_zone_id, player.equipment_zone_id, player.judgment_zone_id):
            for card_id in tuple(self._zone(zone_id).card_ids):
                self._discard_card(card_id)
        for zone in pile_zones(self.state, player):       # what skills laid over its card goes too
            for card_id in tuple(zone.card_ids):
                self._discard_card(card_id)
        if self.in_state(player_id, "chained"):           # the dead leave the chain (the chain carries on all the same)
            self.set_state(player_id, "chained", False)
        self._environment_player_dies(player_id)          # its environments go too, and the weather and terrain it set
        terminal = self._check_victory()
        if terminal:
            self._finish(terminal, "normal", f"对局结束：{self._winner_label(terminal)}。")
            return
        if killer_id:
            killer = self._player(killer_id)
            identity_game = bool(MODE_BY_ID[self.state.mode_id].identity_counts)
            if identity_game and player.identity == Identity.REBEL.value:
                drawn = self._draw_cards(3, "击杀反贼奖励")
                if drawn is None:
                    return
                for item in drawn:
                    self._move(item, killer.hand_zone_id, owner_id=killer_id,
                               controller_id=killer_id, visibility=Visibility.OWNER_ONLY)
                self._append_log(f"{self._hero_name(killer)}击杀反贼，摸三张牌。")
            if identity_game and killer.identity == Identity.LORD.value and player.identity == Identity.LOYALIST.value:
                thrown = []
                for zone_id in (killer.hand_zone_id, killer.equipment_zone_id):
                    for card_id in tuple(self._zone(zone_id).card_ids):
                        thrown.append(card_id)
                        self._discard_card(card_id)
                self._append_log(f"主公误杀忠臣，弃置其全部手牌和装备：{'、'.join('【' + self._definition(item).name + '】' for item in thrown)}；判定区保留。",
                                 cards=tuple(thrown))
            terminal = self._check_victory()
            if terminal:
                self._finish(terminal, "normal", f"对局结束：{self._winner_label(terminal)}。")

    def _check_victory(self) -> str | None:
        alive = self.live_players()
        if self.state.mode_id == "duel":
            if len(alive) <= 1:
                return "player_side_win" if alive and alive[0].player_id == "P1" else "opposing_side_win"
        elif self.state.mode_id == "arena":
            # 擂台: a seat here only reaches this check with its bench run out (the engine mounts the next hero
            # otherwise): the side that has no hero left to send has lost
            if len(alive) <= 1:
                return "player_side_win" if alive and alive[0].player_id == "P1" else "opposing_side_win"
        elif self.state.mode_id == "two_heroes":
            if not any(player.identity == "landlord" for player in alive):
                return "peasant_side_win"
            if not any(player.identity == "peasant" for player in alive):
                return "landlord_side_win"          # both peasants are gone
        elif self.state.mode_id == "happy_pair":
            if not any(player.identity == "player_side" for player in alive):
                return "ai_side_win"                # the person's pair is gone
            if not any(player.identity == "ai_side" for player in alive):
                return "player_side_win"
        else:
            lord_alive = any(player.identity == Identity.LORD.value for player in alive)
            turncoat = [player for player in alive if player.identity == Identity.TURNCOAT.value]
            rebels = [player for player in alive if player.identity == Identity.REBEL.value]
            if lord_alive and not turncoat and not rebels:
                return "lord_side_win"
            if not lord_alive:
                if len(alive) == 1 and turncoat:
                    return "turncoat_side_win"
                return "rebel_side_win"
        return None

    def _resolve_judgment_zone(self, player: PlayerState) -> Generator[Any, Any, None]:
        zone = self._zone(player.judgment_zone_id)
        if (zone.card_ids and not self.finished and player.alive
                and "feiyang" in self.skills_of(player.player_id)
                and len(self._free_hand(player.player_id)) >= 2):
            # 飞扬: the landlord may pay two cards of the hand to clear its judgment area before any of it judges
            costs = self._free_hand(player.player_id)
            choice_options = tuple(ChoiceOption(f"discard:{item}", self._card_label(item), "discard", item)
                                   for item in costs)
            options = (ChoiceOption("pass", "不发动飞扬", "pass"), *choice_options)
            answer = yield from self._ask(player.player_id, "feiyang", "飞扬",
                                          "判定区里有牌。可弃置两张手牌，弃掉判定区里的所有牌。",
                                          options, min_choices=1, max_choices=2)
            if answer and answer != "pass":
                selected = answer if isinstance(answer, tuple) else (answer,)
                if len(selected) == 2:
                    thrown = tuple(item.removeprefix("discard:") for item in selected)
                    yield from self._discard_many_with_loss_triggers(thrown)
                    if self.finished:
                        return
                    cleared = tuple(zone.card_ids)
                    for card_id in cleared:
                        self._discard_card(card_id)
                    names = "、".join(f"【{self._definition(item).name}】" for item in cleared)
                    self._append_log(f"{self._hero_name(player)}发动【飞扬】，弃置两张手牌，"
                                     f"弃掉判定区里的所有牌：{names}。", cards=thrown + cleared)
        for delayed_id in tuple(reversed(zone.card_ids)):
            if self.finished or not player.alive or delayed_id not in zone.card_ids:
                continue
            kind_id = self._delayed_kind(delayed_id)      # what it is there as: its own kind, or the kind a skill lent it
            if self.substitute_voids(player.player_id, kind_id):
                # 替身 (2027-01-03): the delayed trick that lay there before the mark is void as it is judged, and
                # goes where a spent card goes -- the 闪电 is not passed on
                self._voided_by_substitute(player.player_id, kind_id, (delayed_id,))
                self._discard_card(delayed_id)
                continue
            if self._environments and (yield from self._environment_safeguard(player, delayed_id)):
                continue                                     # 神秘守护: thrown out before it is judged (万象天境)
            cancelled = yield from self._nullification_window(player.player_id, delayed_id, trick_kind_id=kind_id)
            if self.finished:
                return
            if cancelled:
                if kind_id in {"indulgence", "bingliang"}:
                    self._discard_card(delayed_id)
                else:
                    self._pass_lightning(player.player_id, delayed_id)
                continue
            result = yield from self._judge(player.player_id, CARD_KIND_BY_ID[kind_id].name)
            if result is None or self.finished:
                return
            if kind_id == "indulgence":
                if self._definition(result).suit is not Suit.HEARTS:
                    self._skip_play.add(player.player_id)
                    self._append_log(f"乐不思蜀判定非红桃，{self._hero_name(player)}跳过本回合出牌阶段。")
                else:
                    self._append_log("乐不思蜀判定为红桃，不跳过出牌阶段。")
                self._discard_card(delayed_id)
                yield from self._settle_judgment(player.player_id, result)
            elif kind_id == "bingliang":
                # not a CLUB (the 军争 rules; the heart is the 乐不思蜀's)
                if self._definition(result).suit is not Suit.CLUBS:
                    self._skip_draw.add(player.player_id)
                    self._append_log(f"兵粮寸断判定非梅花，{self._hero_name(player)}跳过该回合摸牌阶段。")
                else:
                    self._append_log("兵粮寸断判定为梅花，不跳过摸牌阶段。")
                self._discard_card(delayed_id)
                yield from self._settle_judgment(player.player_id, result)
            elif kind_id == "lightning":
                judgment = self._definition(result)
                if judgment.suit is Suit.SPADES and 2 <= judgment.point <= 9:
                    self._append_log("闪电判定为黑桃2至9，造成3点无来源伤害。")
                    self._move(delayed_id, "resolving", owner_id=player.player_id,
                               controller_id=player.player_id, visibility=Visibility.PUBLIC)
                    yield from self._damage(None, player.player_id, 3, delayed_id, damage_kind=DamageKind.LIGHTNING)
                    if delayed_id in self._zone("resolving").card_ids:
                        self._discard_card(delayed_id)
                else:
                    self._pass_lightning(player.player_id, delayed_id)
                if result in self._zone("resolving").card_ids:
                    if not self.finished:
                        yield from self._settle_judgment(player.player_id, result)
                    else:
                        self._discard_card(result)

    def _pass_lightning(self, source_id: str, card_id: str) -> None:
        alive = self.live_players()
        if len(alive) <= 1:
            self._discard_card(card_id)
            self._append_log("没有下一名合法角色，闪电进入弃牌堆。")
            return
        order = self._clockwise_order(source_id, include_start=False)
        target = next((player for player in order if not self._has_same_delayed(player.player_id, "lightning")), None)
        if target is None:
            self._discard_card(card_id)
            self._append_log("没有可接收闪电的角色，闪电进入弃牌堆。")
        else:
            self._move(card_id, target.judgment_zone_id, owner_id=target.player_id,
                       controller_id=target.player_id, visibility=Visibility.PUBLIC)
            self._append_log(f"闪电传给{self._hero_name(target)}。")

    def _judge(self, target_id: str, reason: str) -> Generator[Any, Any, str | None]:
        said = yield from self.fire("before_judgement", only=target_id, reason=reason, card=None)
        original = said.card if said.card is not None and self._zone("resolving").card_ids.count(said.card) else None
        if original is None:
            drawn = self._draw_cards(1, f"{reason}判定", judgment=True)
            if drawn is None:
                return None
            original = drawn[0]
        self._sound_event("judgement")
        self.state.cards[original].visibility = Visibility.PUBLIC
        yield from self._present_action("judgement", target_id, card_ids=(original,),
                                        label=f"{self._hero_name(self._player(target_id))} · {reason}判定")
        self._append_log(f"{self._hero_name(self._player(target_id))}进行{reason}判定，翻开【{self._definition(original).name}】（{self._card_point_label(original)}）。")
        shown = yield from self.fire("judgement_shown", owner=target_id, card=original, reason=reason)
        if self.finished:
            if original in self._zone("resolving").card_ids:
                self._discard_card(original)
            return None
        current = shown.card if shown.card is not None and self._zone("resolving").card_ids.count(shown.card) else original
        simayi = next((player for player in self._clockwise_order(self.state.current_player_id or target_id)
                       if player.alive and self._has_skill(player.player_id, "guicai")
                       and self._free_hand(player.player_id)), None)
        if simayi:
            choices = (ChoiceOption("pass", "不发动鬼才", "pass"),) + tuple(
                ChoiceOption(f"replace:{item}", f"替换为手牌（{self._card_point_label(item)}）", "replace", item)
                for item in self._free_hand(simayi.player_id)
            )
            answer = yield from self._ask(simayi.player_id, "guicai", "鬼才改判", "判定牌最终生效前，司马懿可用一张手牌替换。", choices)
            if answer and answer.startswith("replace:"):
                replacement = answer.split(":", 1)[1]
                self._discard_card(original)
                yield from self._move_with_loss_triggers(replacement, "resolving", owner_id=simayi.player_id,
                                                        controller_id=simayi.player_id, visibility=Visibility.PUBLIC)
                current = replacement
                self._append_log(f"司马懿发动鬼才，最终判定牌为【{self._definition(current).name}】（{self._card_point_label(current)}）。")
                yield from self._present_action("judgement_replace", target_id, card_ids=(current,),
                                                label="鬼才改判 · 最终判定牌")
        self._move(current, "resolving", owner_id=None, controller_id=None, visibility=Visibility.PUBLIC)
        self._expire("resolution")
        return current

    def _equip_card(self, player_id: str, card_id: str) -> Generator[Any, Any, None]:
        definition = self._definition(card_id)
        target_slot = self._equipment_slot(definition.kind_id)
        if target_slot is None:
            return
        player = self._player(player_id)
        zone = self._zone(player.equipment_zone_id)
        replaced = [item for item in zone.card_ids if self._equipment_slot(self._definition(item).kind_id) == target_slot]
        for item in replaced:
            yield from self._discard_with_loss_triggers(item)
            if self.finished or not player.alive:
                return
        yield from self._present_action("equip", player_id, card_ids=(card_id,),
                                        label=f"{self._hero_name(player)}装备【{definition.name}】")
        self._move(card_id, zone.zone_id, owner_id=player_id,
                   controller_id=player_id, visibility=Visibility.PUBLIC)
        self._append_log(f"{self._hero_name(player)}装备【{definition.name}】。", cards=(card_id,))
        yield from self.fire("equipped", only=player_id, cards=(card_id,), card=card_id)
        if False:
            yield

    def _draw_cards(self, count: int, reason: str, *, judgment: bool = False) -> list[str] | None:
        if count <= 0 or self.finished:
            return []
        draw = self._zone("draw_pile")
        discard = self._zone("discard_pile")
        if len(draw.card_ids) < count and discard.card_ids:
            recycled = tuple(discard.card_ids)
            discard.card_ids.clear()
            draw.card_ids.extend(recycled)
            for card_id in recycled:
                card = self.state.cards[card_id]
                card.zone_id = draw.zone_id
                card.owner_id = None
                card.controller_id = None
                card.visibility = Visibility.HIDDEN
            self.state.random_stream.shuffle(draw.card_ids)
            self._append_log("牌堆不足，弃牌堆洗回牌堆后重新检查。")
        if len(draw.card_ids) < count:
            self._finish("draw", "C-04_insufficient_cards", f"{reason}需要完整执行{count}张牌，但牌堆与弃牌堆合计不足；按C-04平局结束。")
            return None
        picked = [draw.card_ids.pop(0) for _ in range(count)]
        if picked and not judgment:        # a judgment card is turned over where everyone can see, not drawn
            self._sound_event("card_draw")
        resolving = self._zone("resolving")
        for card_id in picked:
            card = self.state.cards[card_id]
            card.zone_id = resolving.zone_id
            card.owner_id = None
            card.controller_id = None
            card.visibility = Visibility.HIDDEN
            resolving.card_ids.append(card_id)
        return picked

    def _recover(self, player_id: str, amount: int) -> None:
        player = self._player(player_id)
        before = player.hp
        player.hp = min(player.max_hp, player.hp + amount)
        if player.hp > before:
            self._sound_event("heal")
        self._append_log(f"{self._hero_name(player)}回复{player.hp - before}点体力，当前{player.hp}/{player.max_hp}。")

    def _sound_event(self, name: str) -> None:
        """Optional presentation evidence; no card identities or rule side effects."""
        if self.presentation_enabled and not self._fast_forward:
            self._audio_serial += 1
            self.audio_events.append((self._audio_serial, name))

    def _event(self, kind: str, actor_id: str | None, generator: Generator[Any, Any, Any]) -> Generator[Any, Any, None]:
        self._event_serial += 1
        parent_event_id = self.state.event_stack[-1].event_id if self.state.event_stack else None
        frame = EventFrame(f"E{self._event_serial}", kind, actor_id=actor_id,
                           status="processing", parent_event_id=parent_event_id)
        self.state.event_stack.append(frame)
        answer = _NO_ANSWER
        try:
            while True:
                try:
                    yielded = next(generator) if answer is _NO_ANSWER else generator.send(answer)
                    answer = _NO_ANSWER
                except StopIteration as result:
                    frame.status = "completed"
                    return result.value
                frame.status = "waiting_input"
                answer = yield yielded
                frame.resume_cursor += 1
                frame.status = "processing"
        finally:
            if frame in self.state.event_stack:
                self.state.event_stack.remove(frame)

    def _ask(
        self,
        player_id: str,
        kind: str,
        title: str,
        message: str,
        options: tuple[ChoiceOption, ...],
        *,
        min_choices: int = 1,
        max_choices: int = 1,
        minimum_override: tuple[int, int] | None = None,
        context: dict[str, Any] | None = None,
    ) -> Generator[Any, Any, str | tuple[str, ...]]:
        player = self._player(player_id)
        if not player.alive:
            return "pass"
        if minimum_override:
            min_choices, max_choices = minimum_override
        request = DecisionRequest(kind, player_id, title, message, options,
                                  min_choices=min_choices, max_choices=max_choices,
                                  context=tuple((context or {}).items()))
        if player.control is ControlType.HUMAN:
            if self._is_spectating():
                return "pass"
            answer = yield request
            return answer
        view = self.observation_for(player_id)
        return self._choose_ai_option(view, request)

    def _choose_ai_option(
        self,
        view: ObservationView,
        request: DecisionRequest,
    ) -> str | tuple[str, ...]:
        raw = self._ai_for(request.player_id).choose_option(view, request)
        if raw is None:                                    # a policy that declines: the fallback answers (a fixture's
            self.ai_issues.append(AIExecutionIssue(        # pass-through stub, 2026-12-23)
                request.player_id, self.state.turn_number, request.kind,
                (), "policy_returned_no_choice",
            ))
            selected = self._fallback_ai_choice(request)
        else:
            selected = (raw,) if isinstance(raw, str) else tuple(raw)
            if not self._valid_ai_choice(request, selected):
                self.ai_issues.append(AIExecutionIssue(
                    request.player_id, self.state.turn_number, request.kind,
                    selected, "selected_choice_not_in_legal_option_set",
                ))
                selected = self._fallback_ai_choice(request)
        if len(selected) == 1:
            return selected[0]
        return selected

    @staticmethod
    def _valid_ai_choice(request: DecisionRequest, selected: tuple[str, ...]) -> bool:
        allowed = {option.choice_id for option in request.options}
        if len(set(selected)) != len(selected) or any(item not in allowed for item in selected):
            return False
        if request.kind in SHAPED_PROMPTS:
            return selected in {("pass",), ("damage",)} or (
                len(selected) == 2 and all(item.startswith("discard:") for item in selected)
            )
        return request.min_choices <= len(selected) <= request.max_choices

    @staticmethod
    def _fallback_ai_choice(request: DecisionRequest) -> tuple[str, ...]:
        options = request.options
        if request.min_choices == 0:
            return ()
        if request.kind in SHAPED_PROMPTS:
            passes = tuple(option.choice_id for option in options if option.category == "pass")
            if passes and request.min_choices <= 1 <= request.max_choices:
                return passes[:1]
            discards = tuple(option.choice_id for option in options if option.category == "discard")
            if len(discards) >= 2 and request.min_choices <= 2 <= request.max_choices:
                return discards[:2]
        selected: list[str] = []
        for option in options:
            if option.choice_id not in selected:
                selected.append(option.choice_id)
            if len(selected) == request.min_choices:
                break
        return tuple(selected)

    def _record_public_action(self, intent: ActionIntent) -> None:
        if intent.card_id:
            physical = self.state.cards.get(intent.card_id)
            definition = CARD_BY_ID.get(physical.definition_id) if physical else None
            action_kind = definition.kind_id if definition else None
        else:
            action_kind = None
        if intent.skill_id in SKILLS and intent.choice and not intent.cost_card_ids:
            action_kind = intent.choice                 # a card used as another kind by a skill
        if not action_kind:
            action_kind = intent.skill_id.rsplit(".", 1)[-1] if intent.skill_id else "action"
        self.public_action_history.append(PublicActionRecord(
            turn_number=self.state.turn_number,
            actor_id=intent.actor_id,
            kind_id=str(action_kind),
            target_ids=tuple(intent.target_ids),
        ))

    def _finish(self, result: str, end_reason: str, text: str) -> None:
        if self.finished:
            return
        self.state.result = result
        self.state.end_reason = end_reason
        self.state.phase = GamePhase.END
        self._append_log(text)
        self.pending_request = None
        self._generator = None
        self.display_waiting = False
        resolving = self._zone("resolving")
        for card_id in tuple(resolving.card_ids):
            card = self.state.cards[card_id]
            if "fanjian_pending" in card.temporary_marks:
                if end_reason not in {"resigned", "restart", "exit_to_menu"}:
                    # The active Fanjian generator resumes after a rules-driven terminal
                    # result and sends the isolated card to its confirmed destination.
                    continue
                owner_id = card.owner_id
                if owner_id and self._player(owner_id).alive:
                    self._move(card_id, self._player(owner_id).hand_zone_id,
                               owner_id=owner_id, controller_id=owner_id,
                               visibility=Visibility.OWNER_ONLY)
                else:
                    self._discard_card(card_id)
                card.temporary_marks.discard("fanjian_pending")
                continue
            self._discard_card(card_id)
        self._response_extra_materials.clear()
        self._response_virtual_colors.clear()
        self.state.event_stack.clear()
        self.spectator_waiting = False

    def _append_log(self, text: str, private_to: tuple[str, ...] = (), cards: tuple[str, ...] = ()) -> None:
        """Say a line.  ``private_to``: the seats alone that it is told to.  ``cards``: the cards the line names in
        brackets, in that order, where it names the card that is there (not a card spoken of in general) and every seat
        it is told to may know it -- a card used, played or shown, and one discarded of a hidden hand too (2026-12-13:
        a discard is public, the card lies in the discard pile for everyone) --, never one taken from a hidden hand into
        a hand in a line told to all: that card is hidden still."""
        line = EventLog(self.state.turn_number, text, private_to, tuple(cards))
        self.logs.append(line)
        self.logs_told.append(line)
        if len(self.logs) > 400:
            del self.logs[:len(self.logs) - 400]

    def _assert_invariants(self) -> None:
        assert_card_zone_invariant(self.state)
        for player in self.state.players:
            if player.hp > player.max_hp:
                raise ValueError(f"player {player.player_id} exceeds maximum HP")

    def _player(self, player_id: str | None) -> PlayerState:
        if player_id is None:
            raise ValueError("player id is required")
        return next(player for player in self.state.players if player.player_id == player_id)

    def _zone(self, zone_id: str):
        return self.state.zones[zone_id]

    def _move(self, card_id: str, destination_id: str, *, owner_id: str | None, controller_id: str | None, visibility: Visibility) -> None:
        card = self.state.cards[card_id]
        source = self._zone(card.zone_id)
        if source.kind in {ZoneKind.HAND, ZoneKind.EQUIPMENT} and source.owner_id and self.flag(source.owner_id, "cut_card") == card_id:
            # marked 切裂 (利刃): it is not lost while its holder lives, by no means but the mark's own end
            holder = self._player(source.owner_id)
            if (holder.alive and destination_id not in {holder.hand_zone_id, holder.equipment_zone_id}):
                self._append_log(f"{self._hero_name(holder)}的牌处于【切裂】状态，不能失去。")
                return
        if card_id in source.card_ids:
            source.card_ids.remove(card_id)
        destination = self._zone(destination_id)
        destination.card_ids.append(card_id)
        card.zone_id = destination_id
        card.owner_id = owner_id
        card.controller_id = controller_id
        card.visibility = visibility
        self._shown_from_hand.pop(card_id, None)     # a plain move ends the show: its loss was heard already or never was
        if destination.kind is not ZoneKind.JUDGMENT:
            self._delayed_as.pop(card_id, None)      # what the card was in a judgement zone as, it is no longer

    def _move_with_loss_triggers(self, card_id: str, destination_id: str, *, owner_id: str | None,
                                 controller_id: str | None, visibility: Visibility,
                                 how: str | None = None) -> Generator[Any, Any, None]:
        """A card moves; the player it was with is asked whether it loses anything by it (连营, 枭姬 -- and the
        skills of the wild kingdom hear that the card left).  ``how`` it left, where that is not where it goes:
        used, discarded, obtained (by another), moved.  A card a skill showed out of a hand loses it where it
        goes next, not at the show (the show can be taken back).  Under 白雾 the holder may call off a move another
        character's skill makes (``_environment_mist_keeps``): the card stays and nothing is heard."""
        if self._environments and (yield from self._environment_mist_keeps(card_id, how)):
            return
        source_zone = self._zone(self.state.cards[card_id].zone_id)
        player_id = source_zone.owner_id if source_zone.kind in {ZoneKind.HAND, ZoneKind.EQUIPMENT} else None
        lost_hand = source_zone.kind is ZoneKind.HAND
        lost_equipment = source_zone.kind is ZoneKind.EQUIPMENT
        shown_by = self._shown_from_hand.pop(card_id, None)
        self._move(card_id, destination_id, owner_id=owner_id,
                   controller_id=controller_id, visibility=visibility)
        if player_id and lost_equipment and self._definition(card_id).kind_id == "baiyin_lion":
            # 白银狮子: losing it heals its bearer one, whatever the way it left (锁定, the 军争 rules, 2026-12-23);
            # at its most a line that says so (until 2026-12-23 it said one was regained where none could be)
            bearer = self._player(player_id)
            full = bearer.hp >= bearer.max_hp
            self._append_log(f"{self._hero_name(bearer)}失去白银狮子，{'体力已满' if full else '回复1点体力'}。")
            yield from self.heal(player_id, 1, reason="baiyin_lion")
        if player_id:
            yield from self._resolve_loss_triggers(player_id, lost_hand=lost_hand,
                                                   lost_equipment=lost_equipment)
            if self.hooked("card_left"):
                yield from self.fire("card_left", only=player_id, cards=(card_id,), equip=lost_equipment,
                                     how=how or self._how_it_left(destination_id, player_id))
        elif shown_by and not (self._zone(destination_id).kind is ZoneKind.HAND
                               and self._zone(destination_id).owner_id == shown_by):
            # the card shown out of a hand leaves it for good now: its holder loses it where it goes
            yield from self._resolve_loss_triggers(shown_by, lost_hand=True, lost_equipment=False)
            if self.hooked("card_left"):
                yield from self.fire("card_left", only=shown_by, cards=(card_id,), equip=False,
                                     how=how or self._how_it_left(destination_id, shown_by))
        destination = self._zone(destination_id)
        if (destination.kind is ZoneKind.HAND and destination.owner_id and destination.owner_id != player_id
                and self.hooked("cards_obtained")):
            yield from self.fire("cards_obtained", only=destination.owner_id, cards=(card_id,),
                                 how=how or ("taken" if player_id else "given"))

    def _how_it_left(self, destination_id: str, player_id: str) -> str:
        destination = self._zone(destination_id)
        if destination_id == "resolving":
            return "used"
        if destination_id == "discard_pile":
            return "discarded"
        if destination.kind is ZoneKind.HAND and destination.owner_id != player_id:
            return "obtained"
        return "moved"

    def _discard_with_loss_triggers(self, card_id: str, how: str | None = None) -> Generator[Any, Any, None]:
        """The card goes where a spent card goes.  ``how`` says how it left its owner where that is not where it
        goes: a card played in answer is played or used, not discarded."""
        if card_id in self.state.cards and self.state.cards[card_id].zone_id != "discard_pile":
            where = self.state.cards[card_id].zone_id
            yield from self._before_discard(card_id, how)
            if self.state.cards[card_id].zone_id != where:
                return                      # a skill took it before it was thrown away (拾荒): it is not thrown away
            yield from self._move_with_loss_triggers(card_id, "discard_pile", owner_id=None,
                                                     controller_id=None, visibility=Visibility.PUBLIC, how=how)

    def _before_discard(self, card_id: str, how: str | None = None) -> Generator[Any, Any, None]:
        """The skills hear that an equipment card of a player is about to be thrown away, and one may take it first
        (拾荒).  Nothing where the card is used or played."""
        if how in ("used", "played") or not self.hooked("before_discard"):
            return
        if self.card_category(card_id) != "equipment":
            return
        zone = self.state.zones[self.state.cards[card_id].zone_id]
        if zone.kind not in {ZoneKind.HAND, ZoneKind.EQUIPMENT}:
            return
        said = yield from self.fire("before_discard", cards=(card_id,), holder=zone.owner_id)
        if said.taken and self.state.cards[card_id].zone_id == zone.zone_id:
            yield from self.obtain(said.taken, (card_id,))

    def _discard_many_with_loss_triggers(self, card_ids: tuple[str, ...]) -> Generator[Any, Any, None]:
        if self.hooked("before_discard"):
            # what a skill takes before it is thrown away (拾荒) is not thrown away
            left = []
            for card_id in card_ids:
                where = self.state.cards[card_id].zone_id if card_id in self.state.cards else None
                if self.card_category(card_id) == "equipment":
                    yield from self._before_discard(card_id)
                if card_id in self.state.cards and self.state.cards[card_id].zone_id == where:
                    left.append(card_id)
            card_ids = tuple(left)
        losses: dict[str, tuple[bool, int]] = {}
        theirs: dict[str, list[str]] = {}
        for card_id in card_ids:
            if card_id not in self.state.cards or self.state.cards[card_id].zone_id == "discard_pile":
                continue
            source_zone = self._zone(self.state.cards[card_id].zone_id)
            if source_zone.kind not in {ZoneKind.HAND, ZoneKind.EQUIPMENT} or source_zone.owner_id is None:
                shown_by = self._shown_from_hand.pop(card_id, None)
                if shown_by:
                    hand_loss, equipment_count = losses.get(shown_by, (False, 0))
                    losses[shown_by] = (True, equipment_count)
                    theirs.setdefault(shown_by, []).append(card_id)
                self._discard_card(card_id)
                continue
            player_id = source_zone.owner_id
            hand_loss, equipment_count = losses.get(player_id, (False, 0))
            losses[player_id] = (hand_loss or source_zone.kind is ZoneKind.HAND,
                                 equipment_count + (1 if source_zone.kind is ZoneKind.EQUIPMENT else 0))
            theirs.setdefault(player_id, []).append(card_id)
            self._discard_card(card_id)
        order = self._clockwise_order(self.state.current_player_id or next(iter(losses), "")) if losses else ()
        ids = [player.player_id for player in order if player.player_id in losses]
        ids.extend(player_id for player_id in losses if player_id not in ids)
        for player_id in ids:
            lost_hand, equipment_count = losses[player_id]
            yield from self._resolve_loss_triggers(player_id, lost_hand=lost_hand,
                                                   lost_equipment=bool(equipment_count),
                                                   equipment_trigger_count=equipment_count)
            if self.hooked("card_left"):
                # ``equip`` says whether equipment was among what the player lost, as the single-card paths say it
                yield from self.fire("card_left", only=player_id, cards=tuple(theirs[player_id]),
                                     equip=bool(equipment_count), how="discarded")

    def _resolve_loss_triggers(self, player_id: str, *, lost_hand: bool,
                               lost_equipment: bool, equipment_trigger_count: int = 1) -> Generator[Any, Any, None]:
        player = self._player(player_id)
        if not player.alive or self.finished:
            return
        if lost_hand and self._has_skill(player_id, "lianying") and not self._zone(player.hand_zone_id).card_ids:
            choices = (ChoiceOption("yes", "发动连营，摸一张牌", "yes"),
                       ChoiceOption("pass", "不发动", "pass"))
            answer = yield from self._ask(player_id, "lianying", "连营",
                                          "失去最后一张手牌后，可摸一张牌。", choices)
            if answer == "yes":
                drawn = self._draw_cards(1, "陆逊连营")
                if drawn is None:
                    return
                self._move(drawn[0], player.hand_zone_id, owner_id=player_id,
                           controller_id=player_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("陆逊发动连营，摸一张牌。", private_to=(player_id,))
                yield from self.fire("cards_obtained", only=player_id, cards=tuple(drawn), how="skill")
        for _ in range(equipment_trigger_count if lost_equipment else 0):
            if not player.alive or self.finished or not self._has_skill(player_id, "xiaoji"):
                return
            choices = (ChoiceOption("yes", "发动枭姬，摸两张牌", "yes"),
                       ChoiceOption("pass", "不发动", "pass"))
            answer = yield from self._ask(player_id, "xiaoji", "枭姬",
                                          "失去装备区的一张牌后，可摸两张牌。", choices)
            if answer == "yes":
                drawn = self._draw_cards(2, "孙尚香枭姬")
                if drawn is None:
                    return
                for item in drawn:
                    self._move(item, player.hand_zone_id, owner_id=player_id,
                               controller_id=player_id, visibility=Visibility.OWNER_ONLY)
                self._append_log("孙尚香发动枭姬，摸两张牌。", private_to=(player_id,))
                yield from self.fire("cards_obtained", only=player_id, cards=tuple(drawn), how="skill")

    def _discard_card(self, card_id: str) -> None:
        if card_id not in self.state.cards:
            return
        if self.state.cards[card_id].zone_id == "discard_pile":
            return
        self._move(card_id, "discard_pile", owner_id=None, controller_id=None, visibility=Visibility.PUBLIC)

    def _definition(self, card_id: str):
        try:
            return CARD_BY_ID[card_id.removeprefix("card:")]
        except KeyError as exc:
            raise KeyError(f"unknown card definition: {card_id}") from exc

    def _hero_name(self, player: PlayerState) -> str:
        disguise = player.flags.get("disguise")
        if disguise and not player.flags.get("disguise_over"):
            return HERO_BY_ID[disguise].name       # 索罗亚克 behind another hero's face (幻影)
        return HERO_BY_ID[player.hero_id].name

    def _card_label(self, card_id: str) -> str:
        definition = self._definition(card_id)
        return f"{definition.name} {self._card_point_label(card_id)}"

    def _card_point_label(self, card_id: str) -> str:
        definition = self._definition(card_id)
        return f"{definition.suit.value}:{definition.rank}"

    def _color(self, card_id: str | None) -> str | None:
        if not card_id:
            return None
        return "red" if self._definition(card_id).suit in {Suit.HEARTS, Suit.DIAMONDS} else "black"

    def _has_skill(self, player_id: str, skill_name: str) -> bool:
        return any(skill_id.endswith(f".{skill_name}") for skill_id in HERO_BY_ID[self._player(player_id).hero_id].skill_ids)

    def _is_lord(self, player_id: str) -> bool:
        return self.state.mode_id == "five_player_identity" and self._player(player_id).identity == Identity.LORD.value

    def _jiu_spent(self, player_id: str) -> bool:
        """Whether the seat used the 酒 in the play phase going on (once a play phase)."""
        return self._jiu_used.get(player_id) == self._play_serial

    def _can_use_kill(self, player_id: str) -> bool:
        player = self._player(player_id)
        unlimited = self._has_skill(player_id, "paoxiao") or self._has_equipment(player_id, "crossbow")
        limit = (self.modify("kill_limit", 1, player=player_id) + (1 if "bahu" in self.skills_of(player_id) else 0)
                 + (1 if self._environments and self.environment_kind(player_id, "aura") == "tailwind" else 0))    # 顺风
        return unlimited or self._kill_uses.get(player_id, 0) < limit

    def _voided_by_substitute(self, target_id: str, kind_id: str, cards: tuple[str, ...] = ()) -> bool:
        """替身 over the character: a trick that names it alone has no effect on it (单目标锦囊对你无效, the user's text
        of 2027-01-03; ``environment.substitute_voids``) -- said as the armours say it of theirs.  No window of
        无懈可击 is opened where it is."""
        if not self.substitute_voids(target_id, kind_id):
            return False
        self._append_log(f"替身使【{CARD_KIND_BY_ID[kind_id].name}】对{self._hero_name(self._player(target_id))}无效。", cards=cards)
        return True

    def _red_sources(self, player_id: str) -> tuple[str, ...]:
        cards = (*self._free_hand(player_id), *self._free_equipment(player_id))
        return tuple(card_id for card_id in cards if self._color(card_id) == "red")

    def _black_sources(self, player_id: str) -> tuple[str, ...]:
        cards = (*self._free_hand(player_id), *self._free_equipment(player_id))
        return tuple(card_id for card_id in cards if self._color(card_id) == "black")

    def _kill_response_sources(self, player_id: str) -> tuple[str, ...]:
        hand = self._free_hand(player_id)
        result = [card_id for card_id in hand if is_kill_kind(self._definition(card_id).kind_id)]
        if self._has_skill(player_id, "wusheng"):
            result.extend(card_id for card_id in self._red_sources(player_id)
                          if not is_kill_kind(self._definition(card_id).kind_id))
        if self._has_skill(player_id, "longdan"):
            result.extend(card_id for card_id in hand if self._definition(card_id).kind_id == "shan")
        return tuple(dict.fromkeys(result))

    def _has_equipment(self, player_id: str, kind_id: str) -> bool:
        return self._equipment_id(player_id, kind_id) is not None or self._lent.get(player_id) == kind_id

    def _is_cut(self, player_id: str, card_id: str | None) -> bool:
        """Whether the card is the one marked 切裂 of the player's (利刃, 撕裂)."""
        return card_id is not None and self.flag(player_id, "cut_card") == card_id

    def _free_hand(self, player_id: str) -> tuple[str, ...]:
        """The cards of the player's hand but the one marked 切裂, where the player would play, answer with, pay,
        throw away or give a card of its own: that one is kept (``_move`` leaves it where it is while the holder
        lives), and a card that is not lost is not offered -- it was, and a 闪 or a 桃 so marked answered for ever
        and a 无懈可击 answered the window for ever (2026-12-16)."""
        player = self._player(player_id)
        return tuple(card_id for card_id in self._zone(player.hand_zone_id).card_ids
                     if not self._is_cut(player_id, card_id))

    def _free_equipment(self, player_id: str) -> tuple[str, ...]:
        """The cards of the player's equipment but the one marked 切裂 (``_free_hand``)."""
        player = self._player(player_id)
        return tuple(card_id for card_id in self._zone(player.equipment_zone_id).card_ids
                     if not self._is_cut(player_id, card_id))

    def _combined_card_color(self, card_ids: tuple[str, ...]) -> str | None:
        colors = {self._color(card_id) for card_id in card_ids}
        return next(iter(colors)) if len(colors) == 1 else None

    def _weapon_ids(self, player_id: str) -> tuple[str, ...]:
        return tuple(card_id for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids
                     if CARD_KIND_BY_ID[self._definition(card_id).kind_id].subtype == "weapon"
                     and not self._is_cut(player_id, card_id))

    def _borrow_sword_targets(self, wielder_id: str, requester_id: str) -> tuple[str, ...]:
        return tuple(target_id for target_id in self.kill_targets(wielder_id)
                     if target_id != wielder_id and self._player(target_id).alive)

    def _borrow_sword_wielders(self, requester_id: str) -> tuple[str, ...]:
        return tuple(player.player_id for player in self.live_players()
                     if player.player_id != requester_id and self._weapon_ids(player.player_id)
                     and not self.in_state(player.player_id, SUBSTITUTE)          # 替身: the trick would be void on its wielder
                     and self._borrow_sword_targets(player.player_id, requester_id))

    def _axe_cost_options(self, player_id: str, axe_id: str) -> tuple[str, ...]:
        hand = self._free_hand(player_id)
        equipment = tuple(card_id for card_id in self._free_equipment(player_id) if card_id != axe_id)
        return hand + equipment

    def _equipment_id(self, player_id: str, kind_id: str) -> str | None:
        return next((card_id for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids
                     if self._definition(card_id).kind_id == kind_id and not self._is_cut(player_id, card_id)), None)

    def _equipment_slot(self, kind_id: str) -> str | None:
        kind = CARD_KIND_BY_ID.get(kind_id)
        if kind is None:
            return None
        if kind.subtype == "weapon":
            return "weapon"
        if kind.subtype == "armor":
            return "armor"
        if kind.subtype in {"horse_plus_one", "horse_minus_one"}:
            return kind.subtype
        return None

    def _has_interactable_card(self, player_id: str, *, environment: bool = False) -> bool:
        """``environment``: an environment of the character's area counts too (过河拆桥 may name one, 顺手牵羊 may not)."""
        return any(self._pickable(player_id, area) for area in ("hand", "equipment", "judgment", "environment")
                   if environment or area != "environment")

    def _interactable_areas(self, player_id: str, *, environment: bool = False) -> tuple[tuple[str, str], ...]:
        result = []
        if self._pickable(player_id, "hand"):
            result.append(("hand", "随机弃置一张隐藏手牌"))
        if self._pickable(player_id, "equipment"):
            result.append(("equipment", "弃置一张明置装备"))
        if self._pickable(player_id, "judgment"):
            result.append(("judgment", "弃置一张明置判定牌"))
        if environment and self._pickable(player_id, "environment"):
            result.append(("environment", "移除一项局部环境"))
        return tuple(result)

    def _pickable(self, player_id: str, area: str) -> tuple[str, ...]:
        """The cards of the player's area that another player may name to discard or take (过河拆桥, 顺手牵羊,
        寒冰剑).  A card marked 切裂 is not among them: it stays with its holder while it lives, and a card that
        is not lost is not named (until 2026-12-16 it was offered, and the engine refused to move it)."""
        if area == "hand":
            return self._free_hand(player_id)
        if area == "equipment":
            return self._free_equipment(player_id)
        if area == "environment":
            # the environment cards set over the character (万象天境): a hazard, then an aura.  Where the pack is
            # off (a virtual weather of the pack L00 stands: its slot was made as it was set) a character's local
            # slots may never have been made at all
            if not self._environments:
                return ()
            found: list[str] = []
            for subtype in LOCAL:
                zone = self.state.zones.get(f"{player_id}.{subtype}")
                if zone is not None:
                    found.extend(zone.card_ids)
            return tuple(found)
        return tuple(self._zone(self._player(player_id).judgment_zone_id).card_ids)

    def _delayed_kind(self, card_id: str) -> str:
        """What a card lying in a judgement zone is there as: the kind a skill lent it (``_delayed_as``) where one
        did, else its own."""
        return self._delayed_as.get(card_id) or self._definition(card_id).kind_id

    def _has_same_delayed(self, player_id: str, kind_id: str) -> bool:
        """Whether the seat already has a delayed trick of the kind in its judgement area -- a diamond card that 国色
        used as a 乐不思蜀 is one (until 2026-12-16 it was not counted, and they piled up there)."""
        return any(self._delayed_kind(card_id) == kind_id
                   for card_id in self._zone(self._player(player_id).judgment_zone_id).card_ids)

    def _clockwise_order(self, start_id: str, *, include_start: bool = True) -> tuple[PlayerState, ...]:
        alive = list(self.live_players())
        if not alive:
            return ()
        index = next((i for i, player in enumerate(alive) if player.player_id == start_id), 0)
        ordered = alive[index:] + alive[:index]
        return tuple(ordered if include_start else ordered[1:])

    def _has_visible_allies(self, viewer_id: str, target_id: str) -> bool:
        viewer = self._player(viewer_id)
        target = self._player(target_id)
        if self.state.mode_id == "two_heroes":
            return viewer.player_id != "P1" and target.player_id != "P1"
        if self.state.mode_id == "duel":
            return False
        if viewer.identity in {Identity.LORD.value, Identity.LOYALIST.value}:
            return target.identity_public and target.identity in {Identity.LORD.value, Identity.LOYALIST.value}
        if viewer.identity == Identity.REBEL.value:
            return target.identity_public and target.identity == Identity.REBEL.value
        return False

    def _can_hujia(self, player_id: str) -> bool:
        return self.state.mode_id == "five_player_identity" and self._is_lord(player_id) and self._has_skill(player_id, "hujia")

    def _hujia_providers(self, lord_id: str) -> tuple[PlayerState, ...]:
        return tuple(player for player in self._clockwise_order(lord_id, include_start=False)
                     if HERO_BY_ID[player.hero_id].faction is Faction.WEI
                     and any(self._definition(card_id).kind_id == "shan" for card_id in self._free_hand(player.player_id)))

    def _is_spectating(self) -> bool:
        player = next((item for item in self.state.players if item.player_id == "P1"), None)
        return bool(player and not player.alive and self.state.mode_id == "five_player_identity" and not self.finished)

    def is_human_current_player(self) -> bool:
        player = self.current_player
        return bool(player and player.alive and player.control is ControlType.HUMAN
                    and player.player_id == "P1" and not self._is_spectating())

    def _equipment_slot_by_id(self, card_id: str) -> str | None:
        return self._equipment_slot(self._definition(card_id).kind_id)

    def _has_horse(self, player_id: str, subtype: str) -> bool:
        return any(CARD_KIND_BY_ID[self._definition(card_id).kind_id].subtype == subtype
                   and not self._is_cut(player_id, card_id)
                   for card_id in self._zone(self._player(player_id).equipment_zone_id).card_ids)

    def _winner_label(self, result: str) -> str:
        return {
            "player_side_win": "玩家阵营胜利", "opposing_side_win": "对方胜利",
            "landlord_side_win": "地主胜利", "peasant_side_win": "农民胜利",
            "ai_side_win": "电脑阵营胜利", "lord_side_win": "主公与忠臣胜利",
            "rebel_side_win": "反贼阵营胜利", "turncoat_side_win": "内奸胜利",
            "draw": "平局", "unfinished": "未完成",
        }.get(result, result)

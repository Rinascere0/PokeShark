"""Observation-only AI policies with explicit difficulty and private personality.

What the policies read of the observation is in ``ai_view.py``, what they believe of hidden identities in
``ai_beliefs.py``, what playing a card is worth in ``ai_cards.py`` and what the skills of the standard heroes are
worth and how they are answered in ``ai_skills.py``; the names are imported here as they were, where the tests and
the tools know them.  Here are the pipeline itself (what is added to what at each difficulty), the skills of the
wild kingdom and the rules of the other prompts."""

from __future__ import annotations

from dataclasses import dataclass

from pokeshark.engine.actions import DecisionRequest, GameAction
from pokeshark.engine.observation import ObservationView
from pokeshark.engine.random_stream import FixedSeedRandom
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.ai_beliefs import _team_probability, infer_public_identities, role_priors
from pokeshark.engine.ai_cards import area_worth_most, card_score, worth_taking
from pokeshark.engine.ai_skills import kept_here, lent_answer, skill_option, skill_score
from pokeshark.engine.ai_view import (
    _action_feature,
    _action_material_ids,
    _attack_color,
    _card_value,
    _distance_to,
    _equipment_pressure,
    _hero_has,
    _known_allies,
    _public_equipment,
    _threat_value,
    _visible_definition,
    call_may_be_answered,
)
from pokeshark.data.ai_personalities import (
    PERSONALITIES_BY_HERO,
    Personality,
)
from pokeshark.data.modes import Difficulty


def _by_hint(view: ObservationView, request: DecisionRequest, hint) -> str | tuple[str, ...] | None:
    """What the computer chooses in a prompt of a skill of the wild kingdom, by what the skill said the choice is
    for (``ai`` in the context of the request): whether it wants what is asked (``want``), and by what it goes among
    the cards or the seats offered (``pick``: the cards of the least or the most worth; an enemy, an ally, itself).
    None where the hint says nothing it can go by: the rules of the other prompts apply then."""
    options = request.options
    if not options:
        return ()
    wanted = hint.get("want")
    if wanted is not None:
        taken = next((option.choice_id for option in options if option.category != "pass"), None)
        if wanted:
            return taken if taken is not None else options[0].choice_id
        passed = next((option.choice_id for option in options if option.category == "pass"), None)
        return passed if passed is not None else ()
    pick = hint.get("pick")
    if pick == "first":
        return options[0].choice_id
    pool = [option for option in options if option.category != "pass"]
    if not pool:
        return options[0].choice_id
    if pick in ("least", "most"):
        pool = [option for option in pool if option.category in hint.get("categories", ())] or pool
        ranked = sorted(pool, key=lambda option: (_card_value(option.value), option.choice_id))
        if pick == "most":
            ranked.reverse()
        count = request.min_choices if not hint.get("optional") else int(hint.get("count", 0 if pick == "least" else 1))
        count = max(count, request.min_choices)
        taken = tuple(option.choice_id for option in ranked[:min(count, len(ranked))])
        return taken[0] if len(taken) == 1 and request.max_choices == 1 else taken
    if pick in ("enemy", "ally", "self"):
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        beliefs = infer_public_identities(view)
        by_seat = {player.player_id: player for player in view.players}

        def rank(option) -> tuple:
            target = by_seat.get(option.value)
            if target is None:
                return (2, option.choice_id)
            with_me = _team_probability(view, own, target, beliefs)
            hurt = target.hp - (0 if pick == "ally" else target.hp)      # an enemy low in vigour, an ally that is wounded
            return (-with_me if pick == "ally" else with_me, hurt if pick == "ally" else target.hp, option.choice_id)

        ranked = sorted(pool, key=rank)
        if pick == "self":
            ranked.sort(key=lambda option: option.value != own.player_id)
        count = request.min_choices if not hint.get("optional") else int(hint.get("count", 1))
        count = max(count, request.min_choices)
        taken = tuple(option.choice_id for option in ranked[:min(count, len(ranked))])
        return taken[0] if len(taken) == 1 and request.max_choices == 1 else taken
    return None


@dataclass(frozen=True, slots=True)
class PersonalityProfile:
    hero_id: str
    primary: Personality
    secondary: Personality
    active: Personality
    roll: int


@dataclass(frozen=True, slots=True)
class AIDecisionTrace:
    player_id: str
    turn_number: int
    difficulty: Difficulty
    chosen_action_id: str | None
    reason: str
    ranked_actions: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class AIOptionTrace:
    player_id: str
    turn_number: int
    request_kind: str
    choice_ids: tuple[str, ...]
    reason: str


class SimpleAI:
    """Baseline policy retained for rule fixtures and simple-tactic comparisons."""

    def __init__(self) -> None:
        self.decisions: list[AIDecisionTrace] = []
        self.option_decisions: list[AIOptionTrace] = []

    def choose_action(self, view: ObservationView, actions: tuple[GameAction, ...]) -> GameAction | None:
        if not actions:
            return None
        scored = tuple((_simple_action_score(view, action, actions), action) for action in actions)
        ranked = sorted(scored, key=lambda item: (item[0], item[1].action_id), reverse=True)
        best_score, best = ranked[0]
        chosen = best if best_score > 0 else None
        self.decisions.append(AIDecisionTrace(
            view.viewer_id, view.turn_number, Difficulty.SIMPLE,
            chosen.action_id if chosen else None,
            "baseline_positive_score" if chosen else "no_positive_baseline_score",
            tuple((action.action_id, score) for score, action in ranked[:5]),
        ))
        return chosen

    def choose_option(
        self,
        view: ObservationView,
        request: DecisionRequest,
    ) -> str | tuple[str, ...]:
        choice, reason = _simple_option(view, request)
        choices = (choice,) if isinstance(choice, str) else tuple(choice)
        self.option_decisions.append(AIOptionTrace(
            view.viewer_id, view.turn_number, request.kind, choices, reason,
        ))
        return choice


class StrategicAI(SimpleAI):
    """A three-tier policy that only scores information present in its observation."""

    PERSONALITY_WINDOW = 8

    def __init__(
        self,
        *,
        difficulty: Difficulty,
        personality: PersonalityProfile,
    ) -> None:
        super().__init__()
        self.difficulty = difficulty
        self.personality = personality
        self._chosen_action: GameAction | None = None

    def choose_action(self, view: ObservationView, actions: tuple[GameAction, ...]) -> GameAction | None:
        if not actions:
            self._chosen_action = None
            self.decisions.append(AIDecisionTrace(
                view.viewer_id, view.turn_number, self.difficulty, None,
                "no_legal_actions", (),
            ))
            return None

        # a card is worth what ``ai_cards`` says and a skill of a standard hero what ``ai_skills`` says, by what is
        # believed of the seats that are hidden -- which for the simple computer is the identities that are public and
        # how many of each there are, and for the others what was done in public besides; a skill of the wild kingdom
        # is worth what it says of itself, and the tactical terms are added to those alone
        beliefs = infer_public_identities(view) if self.difficulty is not Difficulty.SIMPLE else role_priors(view)
        scored = {action.action_id: _scored(view, action, beliefs, actions) for action in actions}
        origins = {action_id: origin for action_id, (origin, _value) in scored.items()}
        base_scores = {action_id: value for action_id, (_origin, value) in scored.items()}
        best_base = max(base_scores.values())
        ranked_scores: list[tuple[int, GameAction, str]] = []
        for action in actions:
            score = base_scores[action.action_id]
            reasons = [origins[action.action_id]]
            if self.difficulty in {Difficulty.MEDIUM, Difficulty.HARD} and origins[action.action_id] == "baseline":
                tactical, explanation = _tactical_adjustment(view, action, beliefs)
                score += tactical
                if explanation:
                    reasons.append(explanation)
            if self.difficulty is Difficulty.HARD:
                sequence = _short_sequence_adjustment(action, actions)
                score += sequence
                if sequence:
                    reasons.append("two_action_setup")
                utility, explanation = _hard_action_utility(view, action, actions, beliefs)
                score += utility
                if explanation:
                    reasons.append(explanation)
            if best_base - base_scores[action.action_id] <= self.PERSONALITY_WINDOW:
                preference = _personality_adjustment(view, action, beliefs, self.personality.active)
                score += preference
                if preference:
                    reasons.append(f"personality_{self.personality.active.value}")
            ranked_scores.append((score, action, "+".join(reasons)))

        ranked_scores.sort(key=lambda item: (item[0], item[1].action_id), reverse=True)
        best_score, best_action, reason = ranked_scores[0]
        chosen = best_action if best_score > 0 else None
        self._chosen_action = chosen
        self.decisions.append(AIDecisionTrace(
            view.viewer_id, view.turn_number, self.difficulty,
            chosen.action_id if chosen else None,
            reason if chosen else "no_positive_policy_score",
            tuple((action.action_id, score) for score, action, _ in ranked_scores[:5]),
        ))
        return chosen

    def choose_option(
        self,
        view: ObservationView,
        request: DecisionRequest,
    ) -> str | tuple[str, ...]:
        beliefs = infer_public_identities(view) if self.difficulty is not Difficulty.SIMPLE else role_priors(view)
        selected, reason = _simple_option(view, request, beliefs)
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        context = dict(request.context)

        if request.kind == "rescue" and self.difficulty is not Difficulty.SIMPLE:
            target = next((player for player in view.players
                           if player.player_id == context.get("target_id")), None)
            if target and target.hp <= 0 and (
                target.player_id == own.player_id
                or _team_probability(view, own, target, beliefs) >= 0.5
            ):
                peach = next((option.choice_id for option in request.options
                              if option.category == "peach"), None)
                if peach:
                    selected, reason = peach, "save_self_or_likely_ally"

        if request.kind == "nullification" and self.difficulty is not Difficulty.SIMPLE:
            target = next((player for player in view.players
                           if player.player_id == context.get("target_id")), None)
            if target:
                ally_probability = _team_probability(view, own, target, beliefs)
                cancelled = bool(context.get("cancelled"))
                trick_kind = str(context.get("trick_kind_id", ""))
                harmful = trick_kind in {"duel", "dismantle", "indulgence", "barbarians"}
                beneficial = trick_kind in {"draw_two", "harvest"}
                should_cancel = (ally_probability >= 0.5) if harmful else (
                    ally_probability < 0.5 if beneficial else cancelled
                )
                if should_cancel != cancelled:
                    negate = next((option.choice_id for option in request.options
                                   if option.category == "negate"), None)
                    if negate:
                        selected, reason = negate, "public_team_probability"

        # what the discard phase throws away, what a skill gives away or pays and what answers a 闪 or a 杀 are every
        # difficulty's rule since 2026-12-16 (``ai_skills``); until then the middle and the hard computer kept the cards
        # that were worth the most by their kind alone
        if request.kind == "nullification" and self.difficulty is Difficulty.HARD:
            target = next((p for p in view.players if p.player_id == context.get("target_id")), None)
            if target:
                ally = _team_probability(view, own, target, beliefs)
                kind = str(context.get("trick_kind_id", ""))
                harmful = kind in {"duel", "dismantle", "steal", "indulgence", "barbarians", "arrows", "lightning"}
                beneficial = kind in {"draw_two", "harvest", "peach_garden"}
                # Decide both to counter and to pass: do not inherit a baseline
                # counter when the current effect already favours our side.
                should_cancel = ally >= .5 if harmful else ally < .5 if beneficial else None
                if should_cancel is not None:
                    category = "negate" if should_cancel != bool(context.get("cancelled")) else "pass"
                    option = next((o for o in request.options if o.category == category), None)
                    if option:
                        selected, reason = option.choice_id, "hard_effect_and_team_nullification"

        # which area and which card a 过河拆桥 or a 顺手牵羊 names, and which card is taken out of a 五谷丰登, every
        # difficulty decides by one rule (``_simple_option``): until 2026-12-16 the hard computer alone looked at
        # what lay open
        choices = (selected,) if isinstance(selected, str) else tuple(selected)
        self.option_decisions.append(AIOptionTrace(
            view.viewer_id, view.turn_number, request.kind, choices, reason,
        ))
        return selected


def make_personality_profile(hero_id: str, seed: int) -> PersonalityProfile:
    definition = PERSONALITIES_BY_HERO[hero_id]
    roll = FixedSeedRandom(_stable_profile_seed(hero_id, seed)).randbelow(10)
    active = definition.primary if roll < 7 else definition.secondary
    return PersonalityProfile(
        hero_id, definition.primary, definition.secondary, active, roll,
    )


def make_ai_policies(
    players: tuple[Any, ...] | list[Any],
    *,
    seed: int,
    difficulty: Difficulty,
) -> dict[str, StrategicAI]:
    """Build per-player policies; each gets a separate, private profile."""
    return {
        player.player_id: StrategicAI(
            difficulty=difficulty,
            personality=make_personality_profile(player.hero_id, seed),
        )
        for player in players
    }


def _wild_skill_score(view: ObservationView, action: GameAction) -> int | None:
    """A skill of the wild kingdom: worth what the skill says, by what it sees.  None for anything else."""
    skill = SKILLS.get(action.intent.skill_id) if action.intent.skill_id else None
    if skill is None:
        return None
    return skill.ai_value if skill.ai_want(view) else 0


def _scored(view: ObservationView, action: GameAction, beliefs, actions: tuple[GameAction, ...] = ()) -> tuple[str, int]:
    """``(where the value comes from, the value)`` of an action before anything is added for the difficulty: a card by
    ``ai_cards``, a skill of a standard hero by ``ai_skills`` (each by what is believed of the seats that are hidden),
    a skill of the wild kingdom by what it says of itself."""
    for origin, rule in (("cards", card_score), ("skill", skill_score)):
        value = rule(view, action, beliefs, actions)
        if value is not None:
            return origin, value
    return "baseline", _wild_skill_score(view, action) or 0


def _base_score(view: ObservationView, action: GameAction, beliefs, actions: tuple[GameAction, ...] = ()) -> int:
    """The value alone."""
    return _scored(view, action, beliefs, actions)[1]


def _simple_action_score(view: ObservationView, action: GameAction, actions: tuple[GameAction, ...] = ()) -> int:
    """What an action is worth to the simple computer: a card by ``ai_cards.card_score``, a skill of a standard hero
    by ``ai_skills.skill_score``, a skill of the wild kingdom by what it says of itself."""
    return _base_score(view, action, None, actions)


def _simple_option(
    view: ObservationView,
    request: DecisionRequest,
    beliefs: dict[str, dict[str, float]] | None = None,
) -> tuple[str | tuple[str, ...], str]:
    """The rules of the prompts that every difficulty keeps (``StrategicAI.choose_option`` adds to them).  ``beliefs``
    is what the computer holds of the seats it cannot see; ``None`` is the simple computer's, which goes by the
    identities that are public and by how many of each there are."""
    by_category = {option.category: option for option in request.options}
    own = next(player for player in view.players if player.player_id == view.viewer_id)
    if beliefs is None:
        beliefs = role_priors(view)
    context = dict(request.context)
    pass_id = next((option.choice_id for option in request.options if option.category == "pass"), None)
    if isinstance(context.get("ai"), dict):
        by_hint = _by_hint(view, request, context["ai"])
        if by_hint is not None:
            return by_hint, "skill_hint"
    by_skill = skill_option(view, request, beliefs)
    if by_skill is not None:
        return by_skill

    if request.kind == "rescue":
        target = next((player for player in view.players if player.player_id == context.get("target_id")), None)
        if target and target.hp <= 0 and (
            target.player_id == own.player_id or _known_allies(own.identity, target.identity)
        ):
            peach = next((option for option in request.options if option.category == "peach"), None)
            if peach:
                return peach.choice_id, "rescue_self_or_known_ally"
    elif request.kind in {"flash", "duel_kill", "hujia", "hujia_provider", "nullification", "axe_payment", "qinglong_followup"}:
        if request.kind == "nullification":
            target = next((player for player in view.players if player.player_id == context.get("target_id")), None)
            cancelled = bool(context.get("cancelled"))
            trick_kind = context.get("trick_kind_id")
            ally = bool(target and target.identity is not None and _known_allies(own.identity, target.identity))
            if trick_kind in {"duel", "dismantle", "indulgence", "barbarians"}:
                should_cancel = bool(target and target.identity is not None and ally)
            elif trick_kind in {"draw_two", "harvest"}:
                should_cancel = bool(target and target.identity is not None and not ally)
            else:
                should_cancel = False
            if target and should_cancel != cancelled:
                negate = next((option for option in request.options if option.category == "negate"), None)
                if negate:
                    return negate.choice_id, "known_identity_nullification"
        if request.kind in {"hujia", "hujia_provider"}:
            flash = next((option for option in request.options if option.category == "flash"), None)
            if flash:
                return flash.choice_id, "provide_flash"
        # the lord's calls come first while a hero of the kingdom could answer them (护驾 when a 杀 asks for a 闪,
        # 激将 when a 决斗, a 南蛮入侵 or a 借刀杀人 asks for a 杀): the lord's own card is kept for a call nobody
        # answers.  Where none could, the call is passed over and the lord's own card is played.
        if request.kind in {"flash", "duel_kill"}:
            category, skill = ("hujia", "hujia") if request.kind == "flash" else ("jijiang", "jijiang")
            call = next((option for option in request.options if option.category == category
                         and call_may_be_answered(view, skill)), None)
            if call:
                return call.choice_id, f"call_{skill}_first"
        preferred = {
            "flash": ("bagua",),                  # the judgement of 八卦阵 costs no card: it is tried first
            "qinglong_followup": ("continue",),
        }.get(request.kind, ())
        for category in preferred:
            if category in by_category:
                return by_category[category].choice_id, f"prefer_{category}"
        if request.kind in {"flash", "duel_kill"}:
            # a 闪 or a 杀 of the hand, else the cheapest of what a skill lends (龙胆, 武圣, 丈八蛇矛)
            lent = lent_answer(view, request, beliefs)
            if lent is not None:
                return lent
        if request.kind == "axe_payment":
            payments = tuple(option.choice_id for option in request.options if option.category == "discard")
            if len(payments) >= 2:
                return payments[:2], "axe_payment_for_extra_hit"
    elif request.kind in {"dismantle_area", "steal_area"}:
        # what the computer valued the card for (``ai_cards``: the armour on a seat against it, a 乐不思蜀 on one on
        # its side) is what it takes: until 2026-12-16 the simple and the middle computer took the first area offered,
        # a card of the hand at random, and only the hard one looked at what lay open
        target = next((player for player in view.players if player.player_id == context.get("target_id")), None)
        if target is not None:
            area = area_worth_most(target, {option.category: option.choice_id for option in request.options},
                                   _team_probability(view, own, target, beliefs))
            if area:
                return area, "the_area_worth_most"
    elif request.kind in {"dismantle_visible_card", "steal_visible_card", "harvest_pick"}:
        best = max((option for option in request.options if option.category in {"card", "take"}),
                   key=lambda option: (worth_taking(option.value), option.choice_id), default=None)
        if best:
            return best.choice_id, "the_card_worth_most"
    elif request.kind == "jianxiong":
        option = next((option for option in request.options if option.category == "take"), None)
        if option:
            return option.choice_id, "take_damage_card"
    elif request.kind == "jijiang":
        option = next((option for option in request.options if option.category == "kill"), None)
        if option:
            return option.choice_id, "accept_public_response_request"
    elif request.kind == "fankui":
        option = next((option for option in request.options if option.category in {"take_public", "take_hidden"}), None)
        if option:
            return option.choice_id, "take_available_card"
    elif request.kind in {
        "yingzi", "lianying", "xiaoji", "luoyi", "tuxi", "guanxing", "luoshen",
        "tieji", "double_swords", "frost_sword", "biyue", "qingnang",
    }:
        option = next((option for option in request.options if option.category == "yes"), None)
        if option:
            return option.choice_id, "use_optional_skill"
    elif request.kind == "kirin_bow":
        option = next((option for option in request.options if option.category == "mount"), None)
        if option:
            return option.choice_id, "remove_mount"
    elif request.kind == "yiji_give":
        option = next((option for option in request.options if option.category == "keep"), None)
        if option:
            return option.choice_id, "keep_card"
    elif request.kind == "fan_jian_suit" and own.hand_count <= 2:
        option = next((option for option in request.options if option.category == "spades"), None)
        if option:
            return option.choice_id, "choose_low_hand_suit"
    elif request.kind in {"discard", "cost_two"}:
        # what is thrown away is what is worth the least kept here (``ai_skills.kept_here``): a second 杀, a 借刀杀人,
        # an equipment the computer wears a better one of -- until 2026-12-16 the simple computer threw the first cards
        # the hand offered and the others went by the kind alone
        offered = sorted((option for option in request.options if option.category == "discard"),
                         key=lambda option: (kept_here(view, own, option.value, beliefs), option.choice_id))
        if len(offered) >= request.min_choices:
            taken = tuple(option.choice_id for option in offered[:request.min_choices])
            return (taken[0] if request.min_choices == 1 else taken), "the_cards_worth_least_kept"

    if pass_id is not None:
        return pass_id, "pass_optional_choice"
    if request.min_choices == 0:
        return (), "empty_optional_choice"
    if request.options:
        return request.options[0].choice_id, "first_legal_option"
    return (), "no_available_options"


def _tactical_adjustment(
    view: ObservationView,
    action: GameAction,
    beliefs: dict[str, dict[str, float]],
) -> tuple[int, str | None]:
    own = next(player for player in view.players if player.player_id == view.viewer_id)
    targets = [player for player in view.players if player.player_id in action.intent.target_ids]
    feature = _action_feature(action)
    if not targets and feature in {"barbarians", "arrows", "peach_garden"}:
        targets = [player for player in view.players if player.player_id != own.player_id and player.alive]

    score = 0
    notes: list[str] = []
    for target in targets:
        ally = _team_probability(view, own, target, beliefs)
        if feature in {"kill", "duel", "dismantle", "steal", "indulgence", "lightning", "barbarians", "arrows"}:
            if ally >= 0.5:
                score -= round(28 * ally)
                notes.append("avoid_likely_ally")
            else:
                distance = _distance_to(view, target.player_id)
                closeness = max(-2, min(3, 4 - distance)) if distance is not None else 0
                score += round((1 - ally) * (
                    _threat_value(target) + max(0, target.max_hp - target.hp) * 2 + closeness
                ))
                notes.append("prefer_public_enemy_threat")
            if feature in {"dismantle", "steal", "qixi"}:
                equipment_pressure = _equipment_pressure(target)
                if equipment_pressure:
                    score += round((1 - ally) * min(8, equipment_pressure))
                    notes.append("public_equipment_value")
        elif feature in {"peach", "peach_garden", "healing"}:
            score += round(14 * ally * max(0, target.max_hp - target.hp))
            if target.hp <= 1:
                score += round(8 * ally)
            if not ally and target.player_id != own.player_id:
                score -= 10
                notes.append("preserve_heal_for_team")
        elif feature in {"rende", "recovery", "draw"} and target.player_id != own.player_id:
            score += round(5 * ally * max(1, target.max_hp - target.hp))

    if feature == "kill" and own.hp <= 1 and own.hand_count <= 1:
        score -= 3
        notes.append("retain_survival_resource")
    if feature in {"draw_two", "harvest", "yingzi", "zhiheng"}:
        score += min(5, max(0, 4 - own.hand_count))
        if own.hand_count <= 2:
            notes.append("rebuild_hand")
    if feature.startswith("equip_"):
        own_equipment = next(player for player in view.players if player.player_id == own.player_id)
        current_pressure = _equipment_pressure(own_equipment)
        if feature == "equip_armor":
            score += 5 if own.hp <= 2 else 2
            if current_pressure >= 5:
                score -= 3
        elif feature == "equip_weapon":
            score += 2 if current_pressure < 4 else 0
        elif feature == "equip_mount":
            score += 1
        notes.append("compare_public_equipment")
    if own.hp <= 1 and feature in {"equip_armor", "equip_mount"}:
        score += 3
        notes.append("low_hp_defense")
    return score, "+".join(dict.fromkeys(notes)) if notes else None


def _short_sequence_adjustment(action: GameAction, actions: tuple[GameAction, ...]) -> int:
    feature = _action_feature(action)
    if feature not in {"dismantle", "steal", "qixi"} or not action.intent.target_ids:
        return 0
    target_id = action.intent.target_ids[0]
    if not any(
        other is not action and other.intent.target_ids == (target_id,)
        and _action_feature(other) in {"kill", "duel"}
        and not (_action_material_ids(action) & _action_material_ids(other))
        for other in actions
    ):
        return 0
    return 7


def _hard_action_utility(view, action, actions, beliefs) -> tuple[int, str | None]:
    """Bounded public-board evaluation; never accesses engine/private opponents."""
    own = next(p for p in view.players if p.player_id == view.viewer_id)
    targets = [p for p in view.players if p.player_id in action.intent.target_ids]
    feature = _action_feature(action)
    attack = feature in {"kill", "wusheng", "longdan", "serpent_spear", "jijiang", "tieji"}
    own_equipment = _public_equipment(own)
    hand = own.own_hand_card_ids or ()
    spent = _action_material_ids(action)
    remaining = [d for cid in hand if cid not in spent and (d := _visible_definition(cid))]
    score, notes = 0, []
    for target in targets:
        equipment = _public_equipment(target)
        ally = _team_probability(view, own, target, beliefs)
        if attack:
            if ("renwang_shield" in equipment and "qinggang_sword" not in own_equipment
                    and _attack_color(action) == "black"):
                return -1000, "known_ineffective_attack"
            if ally >= .65:
                score -= 110
                notes.append("avoid_team_damage")
            else:
                # Empty/few-card targets are more vulnerable, not guaranteed to
                # lack a flash. Public armour and retaliation temper the estimate.
                score += max(0, 3 - target.hand_count) * 8
                if "bagua_formation" in equipment and "qinggang_sword" not in own_equipment:
                    score -= 24
                    notes.append("armour_response_risk")
                if target.hp == 1:
                    score += 24
                    notes.append("finish_vulnerable_enemy")
                if _hero_has(target, "ganglie"):
                    score -= 45 if own.hp == 1 else 14
                    notes.append("retaliation_risk")
                if _hero_has(target, "fankui") or _hero_has(target, "yiji") or _hero_has(target, "jianxiong"):
                    score -= 12 if target.hp > 1 else 0
                    notes.append("damage_trigger_value")
        if feature == "duel":
            kills = sum(d.kind_id == "sha" or (_hero_has(own, "wusheng") and d.suit.value in {"hearts", "diamonds"})
                        or (_hero_has(own, "longdan") and d.kind_id == "shan") for d in remaining)
            score += 10 * min(2, kills) - 12 * min(3, target.hand_count)
            if own.hp <= 1 and kills == 0:
                score -= 80
            if _hero_has(target, "wushuang") and not _hero_has(own, "wushuang"):
                score -= 30
            notes.append("duel_response_budget")
        if feature in {"dismantle", "steal", "qixi"} and ally < .5:
            followups = [a for a in actions if a.intent.target_ids == (target.player_id,)
                         and _action_feature(a) in {"kill", "wusheng", "longdan", "serpent_spear"}
                         and not (spent & _action_material_ids(a))]
            if followups and equipment & {"renwang_shield", "bagua_formation"}:
                score += 48
                notes.append("remove_defence_before_attack")
        if feature == "rende":
            score += round(30 * ally) if ally >= .5 else -30
            notes.append("team_transfer_value")

    if feature in {"barbarians", "arrows", "peach_garden", "harvest"}:
        utility = 28.0 * min(1, own.max_hp - own.hp) if feature == "peach_garden" else 12.0 if feature == "harvest" else 0.0
        for target in view.players:
            if target.player_id == own.player_id or not target.alive:
                continue
            ally = _team_probability(view, own, target, beliefs)
            if feature == "peach_garden":
                utility += (2 * ally - 1) * min(1, target.max_hp - target.hp) * 28
            elif feature == "harvest":
                utility += (2 * ally - 1) * 12
            else:
                vulnerability = 30 + max(0, 3 - target.hand_count) * 8 + (25 if target.hp == 1 else 0)
                utility += (1 - 2 * ally) * vulnerability
        score += round(utility) - (65 if utility < 0 else 0)
        notes.append("whole_table_effect_value")

    if feature == "equip_weapon" and action.intent.card_id:
        definition = _visible_definition(action.intent.card_id)
        if definition and definition.kind_id == "qinggang_sword" and any(
                "renwang_shield" in _public_equipment(t) and _team_probability(view, own, t, beliefs) < .5
                for t in view.players if t.alive and t.player_id != own.player_id):
            if any(_action_feature(a) in {"kill", "longdan", "serpent_spear"} and _attack_color(a) == "black" for a in actions):
                score += 60
                notes.append("equip_armour_bypass_first")
    if feature == "draw_two":
        score += 20
        notes.append("draw_before_commit")
    if feature != "peach" and own.hp <= 2:
        used = [d for cid in spent if (d := _visible_definition(cid))]
        if any(d.kind_id == "tao" for d in used):
            score -= 65
            notes.append("preserve_recovery")
        if any(d.kind_id == "shan" for d in used) and not any(d.kind_id == "shan" for d in remaining):
            score -= 26
            notes.append("preserve_last_defence")
    if len(spent) > 1:
        score -= sum(_card_value(cid) for cid in spent)
        notes.append("multi_card_opportunity_cost")
    return score, "+".join(dict.fromkeys(notes)) if notes else None


def _personality_adjustment(
    view: ObservationView,
    action: GameAction,
    beliefs: dict[str, dict[str, float]],
    personality: Personality,
) -> int:
    own = next(player for player in view.players if player.player_id == view.viewer_id)
    targets = [player for player in view.players if player.player_id in action.intent.target_ids]
    feature = _action_feature(action)
    allies = max((_team_probability(view, own, target, beliefs) for target in targets), default=0.0)
    enemies = max((1 - _team_probability(view, own, target, beliefs) for target in targets), default=0.0)
    if personality is Personality.AGGRESSION and feature in {
        "kill", "duel", "barbarians", "arrows", "wusheng", "tieji", "fanjian",
    }:
        return 3 if enemies >= 0.5 else 1
    if personality is Personality.CAUTION and feature in {"equip_armor", "equip_mount", "draw_two", "harvest"}:
        return 3 if own.hp <= 2 or own.hand_count <= 2 else 1
    if personality is Personality.CONTROL and feature in {"dismantle", "steal", "indulgence", "qixi", "guicai"}:
        return 3 if enemies >= 0.5 else 1
    if personality is Personality.SUPPORT and (
        feature in {"peach", "peach_garden", "rende", "qingnang", "biyue"} and allies > 0
    ):
        return 4 if any(target.hp < target.max_hp for target in targets) else 2
    if personality is Personality.STOCKPILING and feature in {
        "draw_two", "harvest", "yingzi", "zhiheng", "luoshen", "biyue",
    }:
        return 3 if own.hand_count <= 3 else 1
    return 0


def _stable_profile_seed(hero_id: str, seed: int) -> int:
    value = seed & ((1 << 64) - 1)
    for byte in hero_id.encode("utf-8"):
        value = ((value ^ byte) * 0x100000001B3) & ((1 << 64) - 1)
    return value

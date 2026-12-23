"""What the computer believes of the identities it cannot see, from what was done in public.  ``_team_probability`` is
the one number every policy asks: how likely another seat is on the viewer's side; ``is_against`` says whether a seat
may be hurt at all."""

from __future__ import annotations

from pokeshark.data.modes import MODE_BY_ID
from pokeshark.engine.observation import ObservedPlayer, ObservationView
from pokeshark.engine.skills import SKILLS

_OFFENSIVE_SKILLS = frozenset(skill.id for skill in SKILLS.values() if skill.offensive)
"""The skills of the wild kingdom that harm: what a player did with one is evidence of whose side it is on."""

_HARMING = frozenset({
    "sha", "sha_fire", "sha_thunder", "duel", "dismantle", "steal", "indulgence", "bingliang", "fire_attack",
    "borrow_sword", "wusheng", "longdan", "serpent_spear", "fanjian", "qixi", "guose", "lijian",
}) | _OFFENSIVE_SKILLS
"""What a seat does to another that hurts it: cards and the skills of the standard heroes by the kind of their action
(a 火杀 and a 雷杀 as a 杀, 火攻 and 兵粮寸断 as the tricks that hurt: the 军争篇, since 2026-12-23 -- until the evening
of that day a seat that struck the lord with a 火杀 had shown nothing), the skills of the wild kingdom that say they
are offensive.  A 闪电 lies in the judgement area of the seat that played it and a 杀 asked for in answer names
nobody, so no record of either says whom the seat meant to hurt; 铁索连环 and 酒 hurt nobody by themselves."""

_HELPING = frozenset({"qingnang", "rende", "jieyin"})
"""What a seat does to another that helps it: the skills of the standard heroes that heal or give.  桃园结义, 桃 and
五谷丰登 name nobody, so they say nothing of whom the seat meant to help."""

_HARMING_ODDS = {
    "lord": {"loyalist": 0.02, "rebel": 2.8, "turncoat": 0.5},
    "loyalist": {"loyalist": 0.15, "rebel": 3.0, "turncoat": 1.5},
    "rebel": {"loyalist": 3.5, "rebel": 0.15, "turncoat": 1.2},
    "turncoat": {"loyalist": 1.0, "rebel": 1.0, "turncoat": 0.1},
}
"""Whom a seat struck (by the role of the seat struck): how much the more likely the seat that struck is of each role
that can be hidden -- a rebel strikes the lord and those who stand by him, a loyalist the rebels, a turncoat whichever
side is the stronger.  The lord is public, so his row is what a blow at him says: no loyalist's doing at all, a rebel's
nine times in ten (a turncoat of this computer lets the lord be while anybody else lives)."""

_HELPING_ODDS = {
    "lord": {"loyalist": 4.0, "rebel": 0.05, "turncoat": 1.5},
    "loyalist": {"loyalist": 2.5, "rebel": 0.1, "turncoat": 1.2},
    "rebel": {"loyalist": 0.1, "rebel": 3.0, "turncoat": 1.5},
    "turncoat": {"loyalist": 0.3, "rebel": 1.0, "turncoat": 0.1},
}
"""Whom a seat helped, the same way: a loyalist helps the lord and those who stand by him, a rebel other rebels, a
turncoat whoever suits it."""

SURELY_AGAINST = 0.15
"""How surely at least a hidden seat has to be against the computer for the computer to hurt it."""


def _identity_game(view: ObservationView) -> bool:
    """Whether the game is an identity game at all: one whose ``identity_counts`` the priors read (the five- and the
    eight-player games).  The sides of the other modes are public or nameless, so nothing is inferred there."""
    mode = MODE_BY_ID.get(view.mode_id)
    return bool(mode and mode.identity_counts)


def _roles_left(view: ObservationView) -> dict[str, int]:
    """How many of each role of the identity game are among the seats whose identity is not public: the roles the
    mode lays, less what is public and what fell."""
    mode = MODE_BY_ID.get(view.mode_id)
    counts = ({identity.value: count for identity, count in mode.identity_counts}
              if mode and mode.identity_counts else {})
    for player in view.players:
        if player.identity in counts:
            counts[player.identity] = max(0, counts[player.identity] - 1)
    return counts


def role_priors(view: ObservationView) -> dict[str, dict[str, float]]:
    """What may be said of every seat's identity before anything was done in the game: what is public, and for a
    hidden seat its share of the roles that are left (the identity games lay their roles by ``identity_counts`` --
    the five-player game one lord, one loyalist, two rebels and one turncoat -- and a seat that fell shows what it
    was)."""
    if not _identity_game(view):
        result: dict[str, dict[str, float]] = {}
        for player in view.players:
            if player.identity is not None:
                result[player.player_id] = {player.identity: 1.0}
            else:
                result[player.player_id] = {}
        return result

    role_counts = _roles_left(view)
    hidden = [player for player in view.players if player.identity is None]
    priors: dict[str, dict[str, float]] = {}
    for player in view.players:
        if player.identity is not None:
            priors[player.player_id] = {player.identity: 1.0}
        elif hidden:
            denominator = sum(role_counts.values()) or len(hidden)
            priors[player.player_id] = {
                role: count / denominator for role, count in role_counts.items() if count
            }
        else:
            priors[player.player_id] = {}
    return priors


def simple_beliefs(view: ObservationView) -> dict[str, dict[str, float]]:
    """What the simple computer believes: the priors, then the one kind of evidence it reads -- a seat that struck the
    lord."""
    return _by_evidence(view, every_kind=False)


def infer_public_identities(view: ObservationView) -> dict[str, dict[str, float]]:
    """The priors of ``role_priors``, then everything that was done in public, read in its order: a seat is the more
    likely a rebel where it struck the lord, a seat believed loyal to him, or helped one believed a rebel; the more
    likely a loyalist where it struck a seat believed a rebel, helped the lord or one believed loyal to him.  What is
    believed of the seat that was acted on decides (``_HARMING_ODDS``), so a seat that fights a seat that struck the
    lord is read differently from one that strikes the lord -- and only as surely as that seat's role is settled
    (``_settled``): what was done to a seat that has shown nothing says nothing.  The same thing done again to the
    same seat counts half (the first time told most of it)."""
    return _by_evidence(view, every_kind=True)


def _by_evidence(view: ObservationView, *, every_kind: bool) -> dict[str, dict[str, float]]:
    beliefs = role_priors(view)
    if not _identity_game(view):
        return beliefs
    beliefs = {seat: dict(distribution) for seat, distribution in beliefs.items()}
    lord = next((player.player_id for player in view.players if player.identity == "lord"), None)
    times: dict[tuple[str, str, bool], int] = {}
    for action in view.public_actions:
        actor = beliefs.get(action.actor_id)
        if actor is None or len(actor) < 2:
            continue                                 # a seat whose identity is public says nothing new of itself
        if action.kind_id in _HARMING:
            helping = False
        elif every_kind and action.kind_id in _HELPING:
            helping = True
        else:
            continue
        odds = _HELPING_ODDS if helping else _HARMING_ODDS
        for target_id in action.target_ids:
            if target_id == action.actor_id or (not every_kind and target_id != lord):
                continue
            target = beliefs.get(target_id)
            if not target:
                continue
            key = (action.actor_id, target_id, helping)
            times[key] = again = times.get(key, 0) + 1
            # every blow the table saw at the lord counts in full; a thing done to another seat the first time in full
            # and then by half, and only as much as that seat's role is settled (``_settled``): what was done to a
            # seat that might be anything says nothing of who did it
            weight = 1.0 if not helping and target_id == lord or again == 1 else 0.5
            _learn(actor, target, odds, weight * _settled(target))
    return beliefs


def _settled(target: dict[str, float]) -> float:
    """How surely the seat is of one role, from nothing (its roles are as likely as not) to all of it: twice the
    greatest of them less one."""
    return max(0.0, 2 * max(target.values(), default=0.0) - 1)


def _learn(actor: dict[str, float], target: dict[str, float], odds: dict, weight: float) -> None:
    """What a seat did to another says of the first by what the second is believed to be: the odds of each role of the
    first doing it to a seat of each role of the second, weighed by what is believed of the second -- to the power
    ``weight`` (a thing done again to the same seat, or to one whose role is not settled, tells less)."""
    if weight <= 0:
        return
    likelihood = {
        role: sum(probability * odds.get(believed, {}).get(role, 1.0) for believed, probability in target.items())
        for role in actor
    }
    weighted = {role: probability * likelihood[role] ** weight for role, probability in actor.items()}
    total = sum(weighted.values())
    if total:
        actor.update({role: value / total for role, value in weighted.items()})


def _friendly_roles(identity: str | None) -> frozenset[str]:
    """The roles of an identity game that are on the side of a seat of ``identity`` (a turncoat has none: how it
    stands to the lord is another rule, in ``_team_probability``)."""
    if identity in {"lord", "loyalist"}:
        return frozenset({"lord", "loyalist"})
    if identity == "rebel":
        return frozenset({"rebel"})
    return frozenset()


def _team_probability(
    view: ObservationView,
    own: ObservedPlayer,
    target: ObservedPlayer,
    beliefs: dict[str, dict[str, float]],
) -> float:
    """How likely the seat is on the computer's side (1 for the computer itself).  A turncoat is on nobody's side; the
    lord it is neither for nor against while anyone else lives (one half: it wins only as the last one left with him,
    and his death before that is the rebels' win -- so it spends nothing on him and lays nothing on him), and against
    once they are alone."""
    if target.player_id == own.player_id:
        return 1.0
    if own.identity in {"player_side", "ai_side", "opposing_side", "landlord", "peasant"}:
        # the sides of 斗地主 work the way the old pair modes' did: one's own side is one's own identity
        return 1.0 if own.identity == target.identity else 0.0
    if own.identity == "turncoat":
        if target.identity != "lord":
            return 0.0
        return 0.5 if any(player.alive and player.player_id not in {own.player_id, target.player_id}
                          for player in view.players) else 0.0
    friendly = _friendly_roles(own.identity)
    if not friendly:
        return 0.0
    distribution = beliefs.get(target.player_id, {})
    return sum(probability for role, probability in distribution.items() if role in friendly)


def _quiet_share(view: ObservationView, own: ObservedPlayer, friendly: frozenset[str]) -> float:
    """How likely a hidden seat that nothing was seen of is on the computer's side: its share of the roles that are
    left (``role_priors``)."""
    if not friendly:
        return 0.0
    for seat, distribution in role_priors(view).items():
        if seat != own.player_id and len(distribution) > 1:
            return sum(probability for role, probability in distribution.items() if role in friendly)
    return 0.0


def is_against(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> bool:
    """Whether the computer may hurt the seat: it has to be believed on the computer's side less surely than
    ``SURELY_AGAINST``, and -- where roles are hidden -- no more than half of what a seat that has shown nothing is.
    So a seat is not hurt for having done nothing: the lord and the rebels wait for what it did (until #31 the lord's
    side struck whatever hidden seat was the easiest to hurt, his own loyalist one time in four).  Half and not the
    whole, for two hidden seats that fight each other while the lord looks on -- his loyalist and the turncoat, once the
    rebels are gone -- are each the less loyal-looking for it, and neither is the more.  A seat believed half and half
    is never against: half is more than the threshold lets."""
    side = _team_probability(view, own, target, beliefs)
    return side < max(SURELY_AGAINST, _quiet_share(view, own, _friendly_roles(own.identity)) / 2)

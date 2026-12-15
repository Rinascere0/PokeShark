"""What the computer believes of the identities it cannot see, from what was done in public.  ``_team_probability`` is
the one number every policy asks: how likely another seat is on the viewer's side."""

from __future__ import annotations

from pokeshark.engine.observation import ObservedPlayer, ObservationView
from pokeshark.engine.skills import SKILLS


def infer_public_identities(view: ObservationView) -> dict[str, dict[str, float]]:
    """Estimate hidden roles from role counts and public direct-action history only."""
    identity_names = ("lord", "loyalist", "rebel", "turncoat")
    if view.mode_id != "five_player_identity":
        result: dict[str, dict[str, float]] = {}
        for player in view.players:
            if player.identity is not None:
                result[player.player_id] = {player.identity: 1.0}
            else:
                result[player.player_id] = {}
        return result

    role_counts = {"lord": 1, "loyalist": 1, "rebel": 2, "turncoat": 1}
    known = {player.player_id: player.identity for player in view.players if player.identity is not None}
    for identity in known.values():
        if identity in role_counts:
            role_counts[identity] = max(0, role_counts[identity] - 1)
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

    offensive = {
        "kill", "sha", "duel", "dismantle", "steal", "indulgence", "lightning",
        "wusheng", "longdan", "tieji", "serpent_spear", "fanjian",
    } | _OFFENSIVE_SKILLS
    for action in view.public_actions:
        if not any(
            target.player_id in action.target_ids and target.identity == "lord"
            for target in view.players
        ):
            continue
        # Requests that ask other characters to provide a response are not role evidence.
        if action.kind_id in {"hujia", "jijiang", "hujia_response", "jijiang_response"}:
            continue
        if action.kind_id not in offensive:
            continue
        distribution = priors.get(action.actor_id, {})
        likelihood = {"lord": 0.25, "loyalist": 0.45, "rebel": 2.8, "turncoat": 1.7}
        weighted = {role: probability * likelihood.get(role, 1.0)
                    for role, probability in distribution.items()}
        total = sum(weighted.values())
        if total:
            priors[action.actor_id] = {role: probability / total
                                       for role, probability in weighted.items()}
    return priors


def _team_probability(
    view: ObservationView,
    own: ObservedPlayer,
    target: ObservedPlayer,
    beliefs: dict[str, dict[str, float]],
) -> float:
    if target.player_id == own.player_id:
        return 1.0
    if own.identity in {"player_side", "ai_side", "opposing_side"}:
        return 1.0 if own.identity == target.identity else 0.0
    if own.identity in {"lord", "loyalist"}:
        friendly_roles = {"lord", "loyalist"}
    elif own.identity == "rebel":
        friendly_roles = {"rebel"}
    else:
        return 0.0
    distribution = beliefs.get(target.player_id, {})
    return sum(probability for role, probability in distribution.items() if role in friendly_roles)


_OFFENSIVE_SKILLS = frozenset(skill.id for skill in SKILLS.values() if skill.offensive)
"""The skills of the wild kingdom that harm: what a player did with one is evidence of whose side it is on."""

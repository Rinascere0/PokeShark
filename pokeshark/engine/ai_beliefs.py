"""What the computer believes of the identities it cannot see, from what was done in public and from what was not.
``_team_probability`` is the one number every policy asks: how likely another seat is on the viewer's side;
``is_against`` says whether a seat may be hurt at all -- by what the computer is: the rebels go for the lord, the
lord's side for the rebels and for the turncoat once no rebel is left, a turncoat for whichever side has the more
strength (``side_strength``, by ``ai_view.seat_strength``)."""

from __future__ import annotations

from pokeshark.data.modes import MODE_BY_ID
from pokeshark.engine.ai_view import seat_strength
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

_MAY_FREE_THE_LORD = frozenset({"dismantle", "steal"})
"""What a seat does to the lord that may be the contrary of a blow: a 过河拆桥 or a 顺手牵羊 on him takes something of
his -- or takes the 乐不思蜀, the 闪电 or the 兵粮寸断 off him, which is what his loyalist plays it for (``_spoil_score``
of ``ai_cards``), and the record says not which it was.  In the 1,200 games this module's numbers were read off, a
loyalist's record of one of the two named the lord 22 times, 17 of them to free him of a trick, and a rebel's 2,017
times; so the record counts against the seat that did it by how surely the seat is no loyalist already (``_by_evidence``):
at a seat believed loyal nine times in ten it is read as the rescue it nearly always is, and until 2026-12-29 it was read
as a rebel's doing, and the lord went for the loyalist that had just freed him (``v6_standard_medium:352`` of the round's
folder: 0.82 loyalist, then 0.68 turncoat, then killed)."""

SURELY_AGAINST = 0.15
"""How surely at least a hidden seat has to be against the computer for the computer to hurt it."""

QUIET = {"loyalist": 0.045, "rebel": 0.125, "turncoat": 0.39}
"""The chance that a seat of each role lets a turn of its own pass without doing anything to another seat (按兵不动)
-- read once, at the first turn a seat let pass.  A loyalist strikes whatever hidden seat may be struck and a rebel
the lord where it can reach him, so both show themselves in their first turn nearly nine times in ten; a turncoat
holds its hand until the table has shown it whom to hurt (``turncoat_hunts``: where neither side is the stronger it
has nobody), so two seats of five let that turn pass.  The numbers are what the computer's seats did in the 12,000
all-computer games of the five-player game at each of the medium and the hard difficulty on this tree (4,000 of each
pool; ``tmp/fit_quiet.py`` of the round's folder): 0.045, 0.126 and 0.396 at the medium, 0.044, 0.125 and 0.386 at
the hard.  A hidden seat of the five-player game that has let one turn pass is then believed the turncoat 0.57, a
rebel 0.36 and a loyalist 0.07, and so it was in the games.

A second quiet turn and the ones after are NOT counted, for in the games they say nothing the first did not: a seat
that was quiet lets the next turn pass 19 to 27 times in a hundred and the one after that 29 to 36 (the medium
difficulty), the roles much alike, so the reading stays within a few points of the games at every turn -- a seat
quiet twice, three and four times was the turncoat 0.50, 0.55 and 0.56 and a rebel 0.42, 0.37 and 0.33.  (The first
numbers of the day made every quiet turn tell the more for the turncoat -- 0.61, 0.64, 0.66, 0.68 -- and a loyalist
left alone from the third turn a seat the games had a rebel 0.39.)  On the computer of master a turncoat was quiet
in its first turn 33 times in a thousand: it struck at whatever was nearest from its first turn."""

REBEL_SUSPECT = 0.75
"""How surely a hidden seat has to be believed a rebel for the LORD to hurt it while a rebel lives.
Striking the lord once makes a rebel of 0.915; a seat that has shown nothing is 0.5 and is left alone; and a seat that
struck a rebel is 0.06 -- a loyalist or the turncoat, either way not the lord's enemy while a rebel lives (the user's
rule of 2026-12-29: 攻击反贼的可能是忠臣或内奸).  Until this day the lord hurt any seat believed his own less surely
than 0.15, and a seat he took for a rebel four times in ten and a turncoat five -- his own loyalist, when the two of
them had fallen out -- was struck along with the rebels."""

LOYALIST_BAR = 0.3
"""The same for a LOYALIST: a hidden seat he may hurt unless it is known not to be a rebel.  One that struck a rebel
is not (0.06); one that has shown nothing is as likely a rebel as not and may be hurt (the user's rule: a loyalist
whose table shows nothing may attack any seat but the lord); one that let its first turn pass is read the turncoat
0.57 and a rebel 0.36 -- over a loyalist's bar (it may be a rebel that found nothing to strike with) and far under
the lord's: the loyalist may strike it, and the lord waits (``QUIET``)."""

TURNCOAT_SUSPECT = 0.6
"""How surely a hidden seat has to be believed the turncoat for the lord's side to hurt it once no rebel lives: then
the hidden seats are the loyalist and the turncoat, and the lord strikes the one he is sure enough of (less surely
than this he waits: a wrong blow kills his own loyalist, and the loyalist knows the turncoat without being told)."""

HALF = 0.5
"""How surely a seat has to be of a role the turncoat goes for, for the turncoat to hurt it."""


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
    same seat counts half (the first time told most of it).  A 过河拆桥 or a 顺手牵羊 laid on the lord counts against
    the seat that did it by how surely that seat is no loyalist already (``_MAY_FREE_THE_LORD``): his loyalist plays
    it to take a trick off him.  And what was not done says of a seat too: every turn of
    its own that it let pass without striking anybody makes it the likelier a turncoat (``_by_quiet``)."""
    return _by_evidence(view, every_kind=True)


def shown_identities(view: ObservationView) -> dict[str, dict[str, float]]:
    """What a page marks the hidden seats by (the marks of identity, 2026-12-29, the user's word: 标记身份，可选自动或手动
    -- 自动: 按照默认的身份判别方式来自动标记): the beliefs of ``infer_public_identities``, and what was NOT done read
    whoever looks at the table.  The rebel computer alone leaves the quietness out (``_by_evidence``: it goes for the
    lord whatever a seat that sat still may be); a person is shown every seat as the rules of the camps read it, a
    rebel too -- a mark is a reading for the eye, and nothing is played by it.  The computer asks
    ``infer_public_identities``; this one changes no game (both corpora stay as they are)."""
    return _by_evidence(view, every_kind=True, whoever_views=True)


def _by_evidence(view: ObservationView, *, every_kind: bool, whoever_views: bool = False) -> dict[str, dict[str, float]]:
    beliefs = role_priors(view)
    if not _identity_game(view):
        return beliefs
    beliefs = {seat: dict(distribution) for seat, distribution in beliefs.items()}
    lord = next((player.player_id for player in view.players if player.identity == "lord"), None)
    times: dict[tuple[str, str, bool], int] = {}
    struck: dict[str, set[int]] = {}
    for action in view.public_actions:
        actor = beliefs.get(action.actor_id)
        if actor is None or len(actor) < 2:
            continue                                 # a seat whose identity is public says nothing new of itself
        if ((action.kind_id in _HARMING or every_kind and action.kind_id in _HELPING)
                and any(target != action.actor_id for target in action.target_ids)):
            struck.setdefault(action.actor_id, set()).add(action.turn_number)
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
            if not helping and target_id == lord and action.kind_id in _MAY_FREE_THE_LORD:
                weight *= 1.0 - actor.get("loyalist", 0.0)    # his loyalist's card freed him: ``_MAY_FREE_THE_LORD``
            _learn(actor, target, odds, weight * _settled(target))
    viewer = next((player for player in view.players if player.player_id == view.viewer_id), None)
    if every_kind and (whoever_views or viewer is None or viewer.identity != "rebel"):
        _by_quiet(view, beliefs, struck)
    return beliefs


def turns_taken(view: ObservationView, player_id: str) -> int:
    """How many turns the seat has had, as anybody at the table may count them: the lord opens and the turns go round
    the seats from his.  Where seats have fallen the turns of the living come sooner, and when that began is not told
    the view -- so the count is taken between what going round every seat gives and what going round the living ones
    gives.  The turn in progress is the current player's own and is not counted for it."""
    seat = next((player for player in view.players if player.player_id == player_id), None)
    if seat is None:
        return 0
    lord = next((player for player in view.players if player.identity == "lord"), None)
    opening = lord.seat_index if lord is not None else min(player.seat_index for player in view.players)
    done = view.turn_number - (view.current_player_id == player_id)

    def turns_of(order) -> int:
        position = next((index for index, player in enumerate(order) if player.player_id == player_id), None)
        if position is None or done - 1 < position:
            return 0
        return (done - 1 - position) // len(order) + 1

    every = sorted(view.players, key=lambda player: (player.seat_index - opening) % len(view.players))
    living = sorted((player for player in view.players if player.alive), key=lambda player: (player.seat_index - opening) % len(view.players))
    return (turns_of(every) + turns_of(living)) // 2


def _by_quiet(view: ObservationView, beliefs: dict[str, dict[str, float]], struck: dict[str, set[int]]) -> None:
    """What a seat did NOT do says of it too (the user's rule of 2026-12-29: 按兵不动的大概率是内奸): a hidden seat
    that let a turn of its own pass without doing anything to another seat is the likelier a turncoat, by ``QUIET``
    -- read at the first such turn alone, for the turns after it say nothing more (``QUIET``).  Only what it did in
    public counts (``struck``: the turns in which it struck another seat, or helped one -- a rebel that heals a fellow
    rebel in its first turn took a side as surely as one that strikes); a seat that has not yet had a turn, or whose
    identity is public, says nothing this way.

    A rebel reads nothing in it (``_by_evidence`` leaves the quietness out of a rebel's beliefs): it goes for the lord
    and for whoever shows for the lord's side, and a seat that merely sat still -- a fellow rebel that could not
    reach the lord as much as the turncoat -- is nobody it spends a card on."""
    for player in view.players:
        actor = beliefs.get(player.player_id)
        if player.identity is not None or not player.alive or actor is None or len(actor) < 2:
            continue
        if turns_taken(view, player.player_id) <= len(struck.get(player.player_id, ())):
            continue                                   # no turn of its own yet without a blow or a help in it
        weighted = {role: probability * QUIET.get(role, 1.0) for role, probability in actor.items()}
        total = sum(weighted.values())
        if total:
            actor.update({role: value / total for role, value in weighted.items()})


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


def _a_rebel_lives(view: ObservationView) -> bool:
    """Whether a rebel may still be at the table: one whose identity is public and that lives, or one that may sit
    among the seats whose identity is hidden (the roles the mode lays, less what is public and what fell)."""
    return (any(player.alive and player.identity == "rebel" for player in view.players)
            or _roles_left(view).get("rebel", 0) > 0)


def side_strength(view: ObservationView, beliefs, side: str) -> float:
    """The strength (场况) of one side of the table as the computer believes it: ``"lord side"`` is the lord and the
    loyalists, ``"rebel"`` the rebels, ``"turncoat"`` the turncoat.  A seat whose identity is public counts in full, a
    hidden one by how surely it is believed of that side."""
    total = 0.0
    for player in view.players:
        believed = beliefs.get(player.player_id, {})
        share = (believed.get("lord", 0.0) + believed.get("loyalist", 0.0)) if side == "lord side" else believed.get(side, 0.0)
        total += share * seat_strength(player)
    return total


def turncoat_hunts(view: ObservationView, beliefs) -> frozenset[str]:
    """The roles the turncoat goes for now (the user's rule of 2026-12-29: 内奸平衡场况，如果主+忠 >= 反，那就先攻击忠，
    否则攻击反): whichever side has the more strength is the one it hurts.  The lord's side at least as strong as the
    rebels, it goes for the loyalist -- the lord himself never while anybody else lives (``_team_probability``); the
    rebels the stronger, it goes for them, for the lord's fall is the turncoat's loss too, and a lord near his end
    weighs little on his own side.  Where the lord's side is the stronger and no loyalist is left to hurt (he has
    fallen, and no hidden seat can be one), the rebels are what stands between the turncoat and the lord it has to be
    alone with: it goes for them.  Until 2026-12-29 it sat still there, and the lord's side and a rebel that could
    not finish each other played to the limit of turns."""
    lord_side = side_strength(view, beliefs, "lord side")
    if lord_side < side_strength(view, beliefs, "rebel"):
        return frozenset({"rebel"})
    if _roles_left(view).get("loyalist", 0) == 0 and not any(
            player.alive and player.identity == "loyalist" for player in view.players):
        return frozenset({"rebel"})
    return frozenset({"loyalist"})


def may_help(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> bool:
    """Whether the computer may do the seat good: one on its side more than not (itself always).  A turncoat's side is
    nobody's, but the lord it may help while a rebel lives -- his fall is its loss -- and never hurt (``is_against``).
    Every prompt of a skill of the wild kingdom that names an ally goes by this (``ai._by_hint``), and a skill whose
    whole doing is a gift to a seat is started only where there is one (``ai_wild``)."""
    if target.player_id == own.player_id:
        return True
    if own.identity == "turncoat":
        return target.identity == "lord" and _a_rebel_lives(view)
    return _team_probability(view, own, target, beliefs) > HALF


def is_against(view: ObservationView, own: ObservedPlayer, target: ObservedPlayer, beliefs) -> bool:
    """Whether the computer may hurt the seat -- by what the computer is and by what is believed of the seat (the user's
    rules of 2026-12-29 for the identity game), and by one rule where no identity is hidden.

    - A rebel goes for the lord always, and for a hidden seat only where it is believed on the rebel's side less surely
      than ``SURELY_AGAINST`` and no more than half of what a seat that has shown nothing is: where nothing is made out
      the rebels' blows go for the lord and nobody else.
    - The lord goes for a seat believed a rebel ``REBEL_SUSPECT`` surely while a rebel lives, and once none does, for
      the seat believed the turncoat ``TURNCOAT_SUSPECT`` surely.  A seat that has shown nothing is left
      alone until it shows, and a seat that struck a rebel is a loyalist or the turncoat -- not his enemy while a rebel
      lives.
    - The lord goes for the turncoat by the same measure as soon as his loyalist has fallen (then no hidden seat can be
      one): until 2026-12-29 a lord whose loyalist lay dead and whose two hidden seats had both fought the rebels --
      one of them a rebel that had taken a quiet fellow rebel for the turncoat -- waited for a rebel suspect that
      never came, and the game ran to its limit of turns.
    - A loyalist goes for a hidden seat unless it is known not to be a rebel (``LOYALIST_BAR``), and for the turncoat
      once no rebel lives; the lord never.
    - A turncoat goes for the roles ``turncoat_hunts`` names, each seat by how surely it is believed one of them
      (``HALF``); the lord only once they are alone.  Where nothing is made out it hurts nobody.
    - Where the sides are public or there are none (a duel, 斗地主, 欢乐成双): a seat is hurt where it is not on the
      computer's side at least ``SURELY_AGAINST`` surely."""
    identity = own.identity
    believed = beliefs.get(target.player_id, {})
    if identity == "rebel":
        side = _team_probability(view, own, target, beliefs)
        return side < max(SURELY_AGAINST, _quiet_share(view, own, _friendly_roles(identity)) / 2)
    if identity in {"lord", "loyalist"}:
        if target.identity in {"lord", "loyalist"}:
            return False
        if _a_rebel_lives(view):
            if believed.get("rebel", 0.0) >= (REBEL_SUSPECT if identity == "lord" else LOYALIST_BAR):
                return True
            # ...and for the turncoat made out where the loyalist has fallen: none lives and no hidden seat can be
            # one (in a table of public identities a living loyalist keeps the rebels the lord's first mark)
            return (identity == "lord" and _roles_left(view).get("loyalist", 0) == 0
                    and not any(player.alive and player.identity == "loyalist" for player in view.players)
                    and believed.get("turncoat", 0.0) >= TURNCOAT_SUSPECT)
        return believed.get("turncoat", 0.0) >= TURNCOAT_SUSPECT
    if identity == "turncoat":
        if target.identity == "lord":
            return not any(player.alive and player.player_id not in {own.player_id, target.player_id}
                           for player in view.players)
        return sum(believed.get(role, 0.0) for role in turncoat_hunts(view, beliefs)) >= HALF
    side = _team_probability(view, own, target, beliefs)
    return side < max(SURELY_AGAINST, _quiet_share(view, own, _friendly_roles(identity)) / 2)

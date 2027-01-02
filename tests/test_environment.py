"""The environments (the pack 万象天境, C01): the cards of the fourth category, the zones they stand in and what they do
at the moments of a turn (the draft v0.8.3, its rule 1.8 and its section 7; ``engine/environment.py``).

A game laid out without the pack never comes to any of this but the two virtual weathers (``test_a_game_without_the_pack_has_none_of_it``).
With it: the weather and the terrain stand over the whole table, a hazard and an aura over each character; an environment
lasts to the end of the next normal turn of the one who set it (the second, for a hazard) or of the one it stands over, a
hazard also once it made its target lose vigour; the same name is not set twice and another of the same slot takes its
place; the weather and the terrain act at the end of a character's turn, a hazard at the preparation or at the end of its
target's; 高速旋转, 除雾, 治愈铃声 and 过河拆桥 take them off; 替身 leaves a mark on its user.

Every expected value in ``FACTS`` is what ``python -m tests.test_environment --facts`` printed: on the tree the pack was
written on (2026-12-23), and again on 2027-01-03 for the cards the user gave new texts that day (the four weathers, 青草
场地, 毒菱, 黏黏网, the auras 顺风, 水流环, 光墙 and 反射壁, the tricks 治愈铃声, 除雾, 高速旋转 and 替身).  A fact is read off
the engine, never reasoned -- a change to a ruling is made in the engine, read there again, and the lines here replaced
by what it printed.  What a page shows of it is ``tests/test_environment_pages.py``; what the computer thinks of it,
``tests/test_environment_ai.py``.

The same evening the 军争 deck was merged in (``docs/RULES_CORE.md``, section 5, item 16): a game with the pack is dealt
from 182 cards now (the rules' 160 and the pack's 22), so the cards the scenes deal are others -- six of the facts were
printed again for that, and nothing of a ruling moved in them.
"""

from __future__ import annotations

import json
import sys
import unittest

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.engine.kinds import DamageKind
from pokeshark.engine import environment as environment_module
from pokeshark.engine.actions import ActionIntent
from pokeshark.engine.state import Visibility
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.skills.base import AnyGenerator, Skill
from pokeshark.table import Table, TableSetup

from tests.skill_case import (PASS, Router, SkillCase, cards, clear_hand, drive, equip, finish_turn, give, hand_count, harm, hp,
                              kinds, option, play, texts, zone)

FIVE = ("xatu", "caocao", "liubei", "guanyu", "zhangfei")
"""P1 is 预言鸟 and four standard heroes: no skill of these seats comes between a test and the environments."""
DUEL = ("xatu", "caocao")


def standing(engine) -> list:
    """What stands: each environment's slot, kind, whom it stands over and how many normal turns of its anchor are left."""
    return [[item[0], item[1], item[4], item[5]] for item in engine.environments_view()]


def vitals(engine) -> dict:
    """Of every seat: its vigour, its armour and how many cards it holds."""
    return {player.player_id: [player.hp, player.armour, hand_count(engine, player.player_id)] for player in engine.state.players}


def scene(heroes: tuple[str, ...] = DUEL) -> SkillCase:
    """A scene with the pack on and nobody holding anything (the engine is ``scene.engine``)."""
    engine = SkillCase.scene(heroes, environments=True)
    clear_hand(engine)
    return engine


def play_out(engine, route: Router | None = None) -> dict:
    """A turn played out from P1's play phase until the game stops asking: whose turn it is then and what stands."""
    finish_turn(engine, route)
    return {"turn": engine.state.turn_number, "current": engine.state.current_player_id, "phase": engine.state.phase.value,
            "standing": standing(engine), "vitals": vitals(engine)}


# -- the facts: each function reads one ruling off the engine ------------------------------------------------------------------


def facts_without_the_pack() -> dict:
    plain, packed = SkillCase.scene(DUEL), scene()
    zones = ("weather", "terrain", "P1.hazard", "P1.aura", "AI1.hazard", "AI1.aura")
    plain.set_environment("sunny", "P1")        # 日照's weather needs no pack (the pack L00)
    return {
        "plain": {"cards": len(plain.state.cards), "on": plain.environment_on(), "zones": [name for name in zones if name in plain.state.zones],
                  "standing": standing(plain), "card_packs": list(plain.state.card_packs),
                  "targets_of_a_hazard": plain.environment_targets("P1", "spikes"),
                  "cut": plain.environment_cuts("AI1", "P1", 2, None, DamageKind.SKILL)},
        "a virtual weather without the pack": {"on": plain.environment_on(), "zones": [name for name in zones if name in plain.state.zones],
                                               "standing": standing(plain), "natures": [plain.environment_nature("normal"), plain.environment_nature("thunder")],
                                               "targets_of_a_hazard": plain.environment_targets("P1", "spikes")},
        "packed": {"cards": len(packed.state.cards), "on": packed.environment_on(), "zones": [name for name in zones if name in packed.state.zones],
                   "standing": standing(packed), "card_packs": list(packed.state.card_packs)},
    }


def facts_the_weather_and_a_damage() -> dict:
    """The weathers as the user wrote them on 2027-01-03.  A card of the weather is used once and is not set again while
    it stands; under 大晴天 (and the 晴天 日照 sets) every damage is fire and its SOURCE draws a card, under 雨天 (and
    降雨's) every damage is thunder and its TARGET draws one -- the weather's nature over the card's own, nobody drawing
    for a blow nobody dealt, a target that died of the blow drawing nothing."""
    out = {}
    for kind in ("sunny_day", "rain_dance"):
        engine = scene(FIVE)
        card = give(engine, "P1", kind)[0]
        offered = [action.action_id for action in engine.available_actions("P1") if kind in action.action_id]
        played = play(engine, f"play:{kind}:{card}")
        out[kind] = {"played": played, "offered": offered, "standing": standing(engine), "card": zone(engine, card),
                     "same_again": engine.set_environment(kind, "P1"),
                     "same_again_offered": [action.action_id for action in engine.available_actions("P1") if kind in action.action_id]}
    for kind_id in ("sunny_day", "sunny", "rain_dance", "rainy"):
        engine = scene(FIVE)
        engine.set_environment(kind_id, "P1")
        before = vitals(engine)
        mark = len(texts(engine))
        harm(engine, "P1", "AI1", 1)
        plain = {"lines": texts(engine)[mark:], "hands": {seat: vitals(engine)[seat][2] - before[seat][2] for seat in ("P1", "AI1")}}
        mark = len(texts(engine))
        harm(engine, "P1", "AI1", 1, kind=DamageKind.KILL, card_id=give(engine, "P1", "sha_fire")[0], nature="fire")
        a_fire_kill = {"lines": [line for line in texts(engine)[mark:] if "属性" in line]}
        mark = len(texts(engine))
        harm(engine, "P1", "AI1", 1, kind=DamageKind.KILL, card_id=give(engine, "P1", "sha_thunder")[0], nature="thunder")
        a_thunder_kill = {"lines": [line for line in texts(engine)[mark:] if "属性" in line]}
        mark = len(texts(engine))
        held = vitals(engine)
        harm(engine, None, "AI1", 1, kind=DamageKind.LIGHTNING)
        nobodys = {"lines": texts(engine)[mark:], "hands": {seat: vitals(engine)[seat][2] - held[seat][2] for seat in ("P1", "AI1")}}
        engine = scene(FIVE)
        engine.set_environment(kind_id, "P1")
        engine._player("AI1").hp = 1
        held = vitals(engine)
        mark = len(texts(engine))
        harm(engine, "P1", "AI1", 1)
        out[kind_id] = {"a plain blow": plain, "a fire 杀": a_fire_kill, "a thunder 杀": a_thunder_kill, "nobody's blow": nobodys,
                        "the target dies": {"lines": [line for line in texts(engine)[mark:] if "摸" in line or "阵亡" in line],
                                            "P1": vitals(engine)["P1"][2] - held["P1"][2], "AI1 alive": engine._player("AI1").alive}}
    return out


def facts_how_long_they_stand() -> dict:
    engine = scene(FIVE)
    spikes, aura = give(engine, "P1", "spikes", "haze")
    play(engine, f"play:spikes:{spikes}")
    play(engine, f"play:haze:{aura}:AI1")
    engine._player("AI1").hp = 4
    turns = []
    for _ in range(4):
        mark = len(texts(engine))
        out = play_out(engine)
        turns.append({"then": out, "lines": texts(engine)[mark:]})
        if out["standing"] == [] or engine.finished:
            break
    return {"turn_set": 3, "turns": turns, "finished": engine.finished}


def facts_the_weather_at_the_end_of_a_turn() -> dict:
    """沙暴 and 雪景 at the end of each character's turn (they acted in the preparation until 2027-01-03), read off the
    table as it is then; 雨天 draws nobody where no damage is dealt.  雪景: a hand above the fewest is brought down to it
    -- or a vigour goes, as the one seat whose route says so chooses."""
    facts = {}
    for kind in ("rain_dance", "sandstorm", "snowscape"):
        engine = scene(FIVE)
        card = give(engine, "P1", kind)[0]
        play(engine, f"play:{kind}:{card}")
        engine._player("AI1").hp = 2
        engine._player("AI2").hp = 4
        engine._player("AI3").hp = 4
        give(engine, "AI2", "sha", "sha", "sha", "sha", "sha")
        before = vitals(engine)
        route = Router({"environment_snow": lambda request: "lose" if request.player_id == "AI2" else request.options[0].choice_id})
        mark = len(texts(engine))
        out = play_out(engine, route)
        facts[kind] = {"before": before, "after": out["vitals"], "lines": [line for line in texts(engine)[mark:] if kind[:4] in line or "场" in line or "天气" in line or "雪景" in line],
                       "asked": [[request.player_id, request.kind, [option.choice_id for option in request.options]]
                                 for request in route.asked if request.kind.startswith("environment")],
                       "then": [out["turn"], out["current"]], "standing": out["standing"],
                       "waiting": ([engine.pending_request.kind, engine.pending_request.title, [option.choice_id for option in engine.pending_request.options]]
                                   if engine.pending_request is not None else None)}
    return facts


def facts_the_terrain_at_the_end_of_a_turn() -> dict:
    engine = scene(FIVE)
    grassy, toxic = give(engine, "P1", "grassy_terrain", "toxic_spikes")
    play(engine, f"play:grassy_terrain:{grassy}")
    play(engine, f"play:toxic_spikes:{toxic}:AI1")
    give(engine, "AI1", "sha", "sha")
    engine._player("AI2").hp = 3
    route = Router({"environment_grassy": lambda request: request.options[-1].choice_id,
                    "environment_toxic": lambda request: request.options[0].choice_id})
    mark = len(texts(engine))
    finish_turn(engine, route)
    return {"asked": [[request.player_id, request.kind, [option.choice_id for option in request.options]]
                      for request in route.asked if request.kind.startswith("environment")],
            "lines": texts(engine)[mark:], "AI1": sorted(kinds(engine, "AI1")), "AI2": vitals(engine)["AI2"],
            "standing": standing(engine)}


def facts_misty_terrain() -> dict:
    def blows(hero: str) -> dict:
        engine = scene((hero, "caocao"))
        card = give(engine, "P1", "misty_terrain")[0]
        play(engine, f"play:misty_terrain:{card}")
        lost = []
        for amount in (2, 2, 3, 1):
            engine._player("AI1").max_hp = engine._player("AI1").hp = 10     # whole before each blow: what is lost is the blow's own
            harm(engine, "P1", "AI1", amount)
            lost.append(10 - hp(engine, "AI1"))
        return {"lost": lost, "lines": texts(engine)}

    engine = scene(FIVE)
    card = give(engine, "P1", "misty_terrain")[0]
    play(engine, f"play:misty_terrain:{card}")
    asked = [engine.environment_cuts("P1", "AI1", 3, None, DamageKind.SKILL), engine.environment_cuts("P1", "AI1", 3, None, DamageKind.SKILL),
             engine.environment_cuts("P1", "AI2", 3, None, DamageKind.SKILL), engine.environment_cuts("P1", "AI1", 1, None, DamageKind.SKILL)]
    play_out(engine)
    return {"xatu": blows("xatu"), "metagross": blows("metagross"), "asked_of_the_engine": asked,
            "after_the_turn": standing(engine), "cut_after_its_time": engine.environment_cuts("P1", "AI1", 3, None, DamageKind.SKILL)}


def facts_sticky_web() -> dict:
    """黏黏网 (the user's text of 2027-01-03): 目标计算与其他角色的距离时+1，其使用【杀】的目标数量至多为1 -- the last
    card's 杀 of a 方天画戟 names three seats as ever for anyone else, one where the web stands over the one who
    would use it."""
    engine = scene(FIVE)
    (halberd,) = equip(engine, "AI1", "halberd")
    (kill,) = give(engine, "AI1", "sha")
    before = [engine.distance("AI1", "P1"), engine.distance("P1", "AI1"), engine.distance("AI1", "AI3"), list(engine.kill_targets("AI1"))]
    engine.state.current_player_id = "AI1"
    action = next(item for item in engine.available_actions("AI1") if item.action_id.startswith("play:kill:"))
    plain = {"most": engine.action_most("AI1", action), "seats": list(engine.kill_targets("AI1", cost_card_ids=(kill,)))}
    plain["two named"] = engine.is_legal_intent(ActionIntent("AI1", kill, target_ids=tuple(plain["seats"][:2])))
    engine.state.current_player_id = "P1"
    card = give(engine, "P1", "sticky_web")[0]
    play(engine, f"play:sticky_web:{card}:AI1")
    after = [engine.distance("AI1", "P1"), engine.distance("P1", "AI1"), engine.distance("AI1", "AI3"), list(engine.kill_targets("AI1"))]
    engine.state.current_player_id = "AI1"
    action = next(item for item in engine.available_actions("AI1") if item.action_id.startswith("play:kill:"))
    webbed = {"most": engine.action_most("AI1", action), "seats": list(engine.kill_targets("AI1", cost_card_ids=(kill,))),
              "offered": [item.action_id for item in engine.available_actions("AI1") if item.action_id.startswith("play:kill:")]}
    webbed["two named"] = engine.is_legal_intent(ActionIntent("AI1", kill, target_ids=tuple(webbed["seats"][:2])))
    webbed["one named"] = engine.is_legal_intent(ActionIntent("AI1", kill, target_ids=webbed["seats"][:1]))
    return {"before": before, "after": after, "standing": standing(engine), "the halberd": {"unwebbed": plain, "webbed": webbed}}


def facts_taking_them_off() -> dict:
    """高速旋转, 除雾 and 过河拆桥 (the user's texts of 2027-01-03).  高速旋转 wants a hazard over its user: the hazard
    goes, then a character within the distance of exactly one may be dealt one damage -- the user's choice; 除雾 wants
    something to take off, names nobody, and takes the weather and the terrain off and every hazard and aura of its user
    and of the characters within the distance of one of it."""
    engine = scene(FIVE)
    spikes, haze, rock, mist, guard = give(engine, "AI2", "spikes", "haze", "stealth_rock", "mist", "safeguard")
    set_ = [engine.set_environment("spikes", "P1", "AI1", card_id=spikes), engine.set_environment("haze", "P1", "AI2", card_id=haze),
            engine.set_environment("stealth_rock", "AI1", "AI3", card_id=rock), engine.set_environment("mist", "AI2", "P1", card_id=mist),
            engine.set_environment("safeguard", "AI1", "AI4", card_id=guard), engine.set_environment("sandstorm", "AI2")]
    began = {"standing": standing(engine), "cards": where(engine, spikes, haze, rock, mist, guard)}
    spin = give(engine, "AI1", "rapid_spin")[0]
    engine.state.current_player_id = "AI1"
    spin_offered = [action.action_id for action in engine.available_actions("AI1") if "rapid" in action.action_id]
    spin_targets = engine.environment_spin_targets("AI1")
    route = Router({"environment_spin": lambda request: option(request, value="AI2")})
    mark = len(texts(engine))
    spun = play(engine, "play:rapid_spin", seat="AI1", route=route)
    after_spin = {"played": spun, "lines": texts(engine)[mark:], "standing": standing(engine), "vitals": {seat: vitals(engine)[seat] for seat in ("AI1", "AI2")},
                  "cards": where(engine, spikes, haze),
                  "asked": [[request.player_id, request.kind, request.title, request.message, [(option.choice_id, option.category) for option in request.options]]
                            for request in route.asked if request.kind.startswith("environment")]}
    engine.remove_environment("AI1", "hazard")
    give(engine, "AI1", "rapid_spin")
    no_spin = [action.action_id for action in engine.available_actions("AI1") if "rapid" in action.action_id]
    engine.state.current_player_id = "P1"
    trick = give(engine, "P1", "dismantle")[0]
    targets = [list(engine.legal_targets_for_card("P1", trick)), [list(pair) for pair in engine._interactable_areas("AI2", environment=True)],
               [list(pair) for pair in engine._interactable_areas("AI2")]]
    mark = len(texts(engine))
    route = Router({"dismantle_area": lambda request: request.options[-1].choice_id})
    dismantled = play(engine, f"play:dismantle:{trick}:AI2", route)
    after_dismantle = {"played": dismantled, "lines": texts(engine)[mark:], "standing": standing(engine), "cards": where(engine, spikes, haze),
                       "asked": [request.kind for request in route.asked]}
    fog = give(engine, "P1", "defog")[0]
    fog_offered = [action.action_id for action in engine.available_actions("P1") if "defog" in action.action_id]
    reaches = engine.environment_defog_reaches("P1")
    mark = len(texts(engine))
    fogg = play(engine, "play:defog")
    after_fog = {"played": fogg, "lines": texts(engine)[mark:], "standing": standing(engine), "cards": where(engine, rock, mist, guard),
                 "fog": zone(engine, fog)}
    return {"set": set_, "began": began, "spin_offered": spin_offered, "spin_targets": spin_targets, "after_spin": after_spin,
            "spin_with_no_hazard": no_spin, "targets": targets, "after_dismantle": after_dismantle, "fog_offered": fog_offered,
            "defog_reaches": reaches, "after_fog": after_fog,
            "fog_with_nothing_to_clear": [action.action_id for action in engine.available_actions("P1") if "defog" in action.action_id]}


def facts_psychic_terrain() -> dict:
    engine = scene(("lucario", "caocao"))
    card = give(engine, "P1", "psychic_terrain")[0]
    play(engine, f"play:psychic_terrain:{card}")
    kill, shan = give(engine, "P1", "sha", "shan")
    engine.state.current_player_id = "AI1"
    route = Router()
    mark = len(texts(engine))
    drive(engine, engine.use_as("P1", "sha", (kill,), ("AI1",)), route)
    out_of_turn = {"AI1": hp(engine, "AI1"), "card": zone(engine, kill), "lines": texts(engine)[mark:], "asked": [r.kind for r in route.asked]}
    route = Router()
    mark = len(texts(engine))
    drive(engine, engine.use_as("P1", "shan", (shan,), ("AI1",)), route)
    answer = {"card": zone(engine, shan), "lines": texts(engine)[mark:], "asked": [r.kind for r in route.asked]}
    engine.state.current_player_id = "P1"
    kill2 = give(engine, "P1", "sha")[0]
    route = Router({"flash": PASS})
    mark = len(texts(engine))
    drive(engine, engine.use_as("P1", "sha", (kill2,), ("AI1",)), route)
    return {"out_of_turn": out_of_turn, "an_answer": answer,
            "own_turn": {"AI1": hp(engine, "AI1"), "lines": texts(engine)[mark:]}}


def facts_haze() -> dict:
    def kill_at(haze: bool) -> dict:
        engine = scene(("staraptor", "caocao"))
        if haze:
            play(engine, f"play:haze:{give(engine, 'P1', 'haze')[0]}:P1")
        kill = give(engine, "P1", "sha")[0]
        before = hp(engine, "AI1")
        mark = len(texts(engine))
        play(engine, f"play:kill:{kill}:AI1", Router({"flash": PASS}))
        return {"lost": before - hp(engine, "AI1"), "lines": texts(engine)[mark:]}

    engine = scene(("aegislash", "caocao"))
    engine.gain("P1", "dunzi")
    play(engine, f"play:haze:{give(engine, 'P1', 'haze')[0]}:P1")
    kill = give(engine, "AI1", "sha")[0]
    route = Router({"dunzi": PASS, "flash": PASS})
    mark = len(texts(engine))
    drive(engine, engine.use_as("AI1", "sha", (kill,), ("P1",)), route)
    return {"intrepid": {"clear": kill_at(False), "haze": kill_at(True)},
            "shield_under_haze": {"lost": engine._player("P1").max_hp - hp(engine, "P1"), "asked": [[r.player_id, r.kind] for r in route.asked],
                                  "lines": texts(engine)[mark:]}}


def facts_heal_bell() -> dict:
    """治愈铃声, a trick since 2027-01-03 (an aura that rang at the preparation of its target until that day): used at a
    character, the cards of its judgement area and its hazard are taken off at once.  It names whom it would take
    something off, itself among them; the auras over the character stay."""
    engine = scene(FIVE)
    bell, trick, bolt, spikes, wind = give(engine, "P1", "heal_bell", "indulgence", "lightning", "spikes", "tailwind")
    play(engine, f"play:spikes:{spikes}:AI1")
    play(engine, f"play:tailwind:{wind}:AI1")
    into(engine, "AI1", (trick, bolt))
    targets = engine.environment_bell_targets("P1")
    offered = sorted(action.action_id for action in engine.available_actions("P1") if "heal_bell" in action.action_id)
    began = {"targets": targets, "offered": offered, "standing": standing(engine), "judgement": judgement_of(engine, "AI1")}
    mark = len(texts(engine))
    played = play(engine, "play:heal_bell")
    after = {"played": played, "lines": texts(engine)[mark:], "standing": standing(engine),
             "cards": where(engine, bell, trick, bolt, spikes), "AI1": vitals(engine)["AI1"],
             "offered_after": sorted(action.action_id for action in engine.available_actions("P1") if "heal_bell" in action.action_id)}
    return {"began": began, "after": after}


def facts_safeguard() -> dict:
    engine = scene(FIVE)
    guard, spikes = give(engine, "P1", "safeguard", "spikes")
    play(engine, f"play:safeguard:{guard}:AI2")
    targets = {"a_hazard_of_p1_at_ai2": engine.environment_targets("P1", "spikes"), "its_own_hazard": engine.environment_targets("AI2", "spikes"),
               "an_aura_of_p1_at_ai2": engine.environment_targets("P1", "mist")}
    trick = give(engine, "P1", "indulgence")[0]
    play(engine, f"play:indulgence:{trick}:AI2")
    route = Router({"environment_safeguard": "clear"})
    mark = len(texts(engine))
    finish_turn(engine, route)
    return {"targets": targets, "lines": texts(engine)[mark:],
            "asked": [[request.player_id, request.kind, request.message, dict(request.context)] for request in route.asked
                      if request.kind.startswith("environment")],
            "trick": zone(engine, trick), "standing": standing(engine)}


class _Taker(Skill):
    """A skill of this probe alone: at the end of its character's turn it makes that character throw away two cards of
    another's hand (what 白雾 may call off).  It is in the registry while the one fact is read and taken out again."""
    id = "probe_take"
    name = "探针"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        for _ in range(2):
            held = g.hand("AI1")
            if held:
                yield from g.discard((held[0],))


def facts_white_mist() -> dict:
    SKILLS["probe_take"] = _Taker()
    try:
        engine = scene()
        engine.gain("P1", "probe_take")
        card = give(engine, "P1", "mist")[0]
        play(engine, f"play:mist:{card}:AI1")
        give(engine, "AI1", "sha", "shan", "tao", "tao")
        began = sorted(kinds(engine, "AI1"))
        route = Router({"environment_mist": "cancel"})
        mark = len(texts(engine))
        drive(engine, engine.fire("turn_ended", player="P1"), route)
        return {"began": began, "asked": [[r.player_id, r.kind, dict(r.context)] for r in route.asked], "lines": texts(engine)[mark:],
                "after": sorted(kinds(engine, "AI1")), "spent": sorted(engine._environment_mist_done), "standing": standing(engine)}
    finally:
        SKILLS.pop("probe_take", None)


def facts_electric_terrain() -> dict:
    engine = scene()
    engine._player("P1").hp = 3
    engine.set_environment("electric_terrain", "AI1")
    give(engine, "AI1", "sha", "sha", "sha")
    held = give(engine, "P1", "tao", "draw_two", "dismantle", "sha")
    steps = []
    for card, prefix in zip(held, ("play:tao", "play:draw_two", "play:dismantle", "play:kill")):
        mark = len(texts(engine))
        played = play(engine, f"{prefix}:{card}", Router())
        steps.append([played, len(kinds(engine, "P1")), texts(engine)[mark:]])
    return {"hand": len(held), "steps": steps, "AI1": vitals(engine)["AI1"]}


def facts_what_turns_count() -> dict:
    engine = scene(FIVE)
    sun = give(engine, "P1", "sunny_day")[0]
    play(engine, f"play:sunny_day:{sun}")
    engine.extra_turn("P1")
    finish_turn(engine)
    in_extra = [engine.state.turn_number, engine.state.current_player_id, standing(engine)]
    finish_turn(engine)
    after_extra = [engine.state.turn_number, engine.state.current_player_id, standing(engine)]
    engine = scene(FIVE)
    sun = give(engine, "P1", "sunny_day")[0]
    play(engine, f"play:sunny_day:{sun}")
    engine.turn_over("P1")
    mark = len(texts(engine))
    finish_turn(engine)
    return {"in_extra_turn": in_extra, "after_extra_turn": after_extra,
            "after_skipped_turn": [engine.state.turn_number, engine.state.current_player_id, standing(engine), texts(engine)[mark:]]}


def facts_the_setter_dies() -> dict:
    engine = scene(FIVE)
    sun, spikes, mist = give(engine, "P1", "sunny_day", "spikes", "mist")
    play(engine, f"play:sunny_day:{sun}")
    play(engine, f"play:spikes:{spikes}:AI2")
    play(engine, f"play:mist:{mist}:AI1")
    began = standing(engine)
    engine._kill_player("P1", "AI2")
    setter_gone = standing(engine)
    engine._kill_player("AI2", "AI3")
    return {"began": began, "the_setter_is_gone": setter_gone, "the_target_is_gone": standing(engine)}


def facts_another_takes_its_place() -> dict:
    engine = scene(FIVE)
    spikes, second, mist, haze = give(engine, "P1", "spikes", "stealth_rock", "mist", "haze")
    play(engine, f"play:spikes:{spikes}:AI2")
    engine.state.turn_number = 4
    play(engine, f"play:stealth_rock:{second}:AI2")
    play(engine, f"play:mist:{mist}:AI2")
    play(engine, f"play:haze:{haze}:AI2")
    return {"standing": standing(engine), "spikes": zone(engine, spikes), "mist": zone(engine, mist)}


def facts_by_a_trick() -> dict:
    """Through a table, as a page sends it: the person's 过河拆桥 on a seat whose area holds two environments is a 段 of two
    places (the area, then its card), answered in one; the card goes to the discard pile and the other stays."""
    table = Table(TableSetup(mode="five_player_identity", difficulty="medium", hero="xatu", seed=20261235, hero_pool="wild+B00+C01"))
    request = table.start().request
    for _ in range(5000):
        if request is not None and request.kind == "play" and request.seat == "P1":
            break
        request = table.step(request.id, table.computer_answer(request)).request
    engine = table._engine
    view = table.view("P1")
    out = {"card_packs": view["card_packs"], "cards": len(engine.state.cards), "view": [[item[0], item[1], item[4], item[5]] for item in view["environment"]]}
    clear_hand(engine)
    other = next(player.player_id for player in engine.live_players() if player.player_id != "P1")
    trick, spikes, haze = give(engine, "P1", "dismantle", "spikes", "haze")
    engine.set_environment("spikes", "P1", other, card_id=spikes)
    engine.set_environment("haze", "P1", other, card_id=haze)

    def through(request):
        passed = 0
        while request.kind == "present":
            request = table.step(request.id, {"type": "presented"}).request
            passed += 1
        return request, passed

    table._settle()                                        # the hand was changed under the table: its request is made again
    request, _ = through(table.pending)
    action = next(item["id"] for item in request.data()["actions"] if item["id"].startswith("play:dismantle:"))
    request, passed = through(table.step(request.id, {"type": "action", "id": action}).request)
    data = request.data()
    out["question"] = [data["prompt"], data["title"], data["min"], data["max"]]
    out["options"] = [[option["id"], option["category"]] for option in data["options"]]
    out["places"] = [[place["kind"], place["least"], place["most"]] for place in data["context"]["segment"]]
    out["after"] = data["context"]["segment"][1]["after"]
    out["presents"] = passed
    request, _ = through(table.step(request.id, {"type": "choice", "ids": ["environment", f"card:{spikes}"]}).request)
    out["left"] = [[item[0], item[1], item[2]] for item in engine.environments_view() if item[4] == other]
    out["cards_after"] = [zone(engine, spikes), zone(engine, haze)]
    out["said"] = [line.text for line in engine.logs if "过河拆桥" in line.text][-1:]
    out["then"] = request.kind
    return out


def into(engine, seat: str, card_ids: tuple[str, ...]) -> None:
    """The cards are laid in the seat's judgement area as what they are (as 乐不思蜀 and 闪电 are)."""
    for card_id in card_ids:
        engine._move(card_id, engine._player(seat).judgment_zone_id, owner_id=seat, controller_id=seat, visibility=Visibility.PUBLIC)


def judgement_of(engine, seat: str) -> list:
    return sorted(engine._definition(item).name for item in engine._zone(engine._player(seat).judgment_zone_id).card_ids)


def ids(engine, seat: str) -> list:
    return sorted(action.action_id for action in engine.available_actions(seat))


def where(engine, *card_ids: str) -> list:
    return [zone(engine, card_id) for card_id in card_ids]


def facts_a_hazard_goes_once_it_took_its_toll() -> dict:
    """钉子移除时机 (2027-01-03): 两回合结束后，或因触发失去体力后.  撒菱, 隐形岩 that made its target lose a vigour, and
    毒菱 go as the loss is paid; 隐形岩 whose cost was a piece of equipment stays, and so does 黏黏网, which takes no
    vigour; what expires by turns goes as before."""
    engine = scene(FIVE)
    (rock,) = give(engine, "P1", "stealth_rock")
    play(engine, f"play:stealth_rock:{rock}:AI1")
    (shield,) = equip(engine, "AI1", "renwang_shield")
    mark = len(texts(engine))
    finish_turn(engine, Router({"environment_stealth_rock": lambda request: option(request, category="discard")}))
    paid_by_a_card = {"lines": [line for line in texts(engine)[mark:] if "隐形岩" in line], "standing": standing(engine)}
    engine = scene(FIVE)
    (rock,) = give(engine, "P1", "stealth_rock")
    play(engine, f"play:stealth_rock:{rock}:AI1")
    equip(engine, "AI1", "renwang_shield")
    mark = len(texts(engine))
    finish_turn(engine, Router({"environment_stealth_rock": lambda request: option(request, category="pass")}))
    paid_by_a_vigour = {"lines": [line for line in texts(engine)[mark:] if "隐形岩" in line], "standing": standing(engine)}
    engine = scene(FIVE)
    (web,) = give(engine, "P1", "sticky_web")
    play(engine, f"play:sticky_web:{web}:AI1")
    mark = len(texts(engine))
    out = play_out(engine)
    return {"the equipment is thrown": paid_by_a_card, "the vigour goes": paid_by_a_vigour,
            "the web": {"lines": [line for line in texts(engine)[mark:] if "黏黏网" in line], "then": [out["turn"], out["current"]], "standing": out["standing"]}}


def facts_the_auras() -> dict:
    """顺风, 水流环, 光墙 and 反射壁 (2027-01-03).  顺风: a 杀 more in the play phase of the one it stands over.  水流环: at
    the end of its target's turn, wounded and holding two cards, they may be thrown away for a vigour -- nothing is
    asked where it is whole or holds fewer than two.  光墙 takes one off a blow that is not a 杀's once a round, 反射壁
    off a 杀's (the axe's blow is the 杀's), a blow cut to nothing among them; each has spent its round where a skill
    held the blow up, and acts again in the next."""
    out = {}
    engine = scene(FIVE)
    (wind,) = give(engine, "P1", "tailwind")
    targets = engine.environment_targets("P1", "tailwind")
    play(engine, f"play:tailwind:{wind}:P1")
    kills = give(engine, "P1", "sha", "sha", "sha")
    uses = [engine._can_use_kill("P1")]
    for kill in kills:
        uses.append(play(engine, f"play:kill:{kill}:AI1", Router({"flash": PASS})))
        uses.append(engine._can_use_kill("P1"))
    out["tailwind"] = {"targets": targets, "standing": standing(engine), "uses": uses, "AI1": vitals(engine)["AI1"]}

    engine = scene(FIVE)
    (ring,) = give(engine, "P1", "aqua_ring")
    play(engine, f"play:aqua_ring:{ring}:P1")
    route = Router()
    drive(engine, engine._environment_end(engine._player("P1")), route)
    whole = [request.kind for request in route.asked]
    engine._player("P1").hp = 2
    drive(engine, engine._environment_end(engine._player("P1")), route)
    one_card = [request.kind for request in route.asked]
    cards = give(engine, "P1", "sha", "shan", "tao")
    (bow,) = equip(engine, "P1", "kirin_bow")
    route = Router({"environment_aqua_ring": lambda request: tuple(option.choice_id for option in request.options
                                                                    if option.value in (cards[0], bow))})
    mark = len(texts(engine))
    drive(engine, engine._environment_end(engine._player("P1")), route)
    out["aqua_ring"] = {"whole": whole, "no card": one_card,
                        "asked": [[request.kind, request.message, [(option.choice_id, option.category) for option in request.options],
                                  request.min_choices, request.max_choices] for request in route.asked],
                        "lines": texts(engine)[mark:], "P1": vitals(engine)["P1"], "hand": sorted(kinds(engine, "P1")),
                        "worn": sorted(kinds(engine, "P1", equipment=True)), "standing": standing(engine)}
    for kind in ("light_screen", "reflect"):
        engine = scene(FIVE)
        (card,) = give(engine, "P1", kind)
        targets = engine.environment_targets("P1", kind)
        play(engine, f"play:{kind}:{card}:AI1")
        engine._player("AI1").max_hp = engine._player("AI1").hp = 10
        blows = []
        for damage_kind, amount in ((DamageKind.KILL, 2), (DamageKind.KILL, 1), (DamageKind.SKILL, 2), (DamageKind.SKILL, 1), (DamageKind.AXE, 2)):
            before = hp(engine, "AI1")
            mark = len(texts(engine))
            harm(engine, "P1", "AI1", amount, kind=damage_kind)
            blows.append([damage_kind.value, amount, before - hp(engine, "AI1"), [line for line in texts(engine)[mark:] if CARD_KIND_BY_ID[kind].name in line or "防止" in line]])
        engine.state.round_number += 1
        before = hp(engine, "AI1")
        mark = len(texts(engine))
        harm(engine, "P1", "AI1", 2, kind=DamageKind.AXE if kind == "reflect" else DamageKind.SKILL)
        again = [before - hp(engine, "AI1"), [line for line in texts(engine)[mark:] if CARD_KIND_BY_ID[kind].name in line]]
        fresh = scene(FIVE)
        play(fresh, f"play:{kind}:{give(fresh, 'P1', kind)[0]}:AI1")
        mark = len(texts(fresh))
        harm(fresh, "P1", "AI1", 1, kind=DamageKind.SKILL if kind == "light_screen" else DamageKind.KILL)
        out[kind] = {"targets": targets, "blows": blows, "the next round": again, "standing": standing(engine),
                     "a blow of one, fresh": [CARD_KIND_BY_ID[kind].name in " ".join(texts(fresh)[mark:]),
                                              [line for line in texts(fresh)[mark:] if "防止" in line], hp(fresh, "AI1")]}
    return out


def facts_substitute() -> dict:
    """替身 (2027-01-03): used on its user alone and only while it has no mark; the user loses a vigour and has the mark.
    While it stands a trick that names the user ALONE has no effect on it -- 决斗, 过河拆桥, 顺手牵羊, 乐不思蜀, 火攻, a 铁索
    连环 that named it alone, a 借刀杀人 that would have its wielder be the user -- and such a trick is not offered the
    user as a target; a trick that names more than it is not void, but the first damage the user would take is cancelled
    and the mark goes with it; a delayed trick that lay in its judgement area before the mark is void as it is judged."""
    engine = scene(FIVE)
    before = hp(engine, "P1")
    (card,) = give(engine, "P1", "substitute")
    offered = [item for item in ids(engine, "P1") if "substitute" in item]
    mark = len(texts(engine))
    played = play(engine, "play:substitute")
    marked = {"played": played, "offered": offered, "hp": [before, hp(engine, "P1")], "has it": engine.in_state("P1", "substitute"),
              "seen": next(item.states for item in engine.observation_for("AI1").players if item.player_id == "P1"),
              "again": [item for item in ids(engine, "P1") if "substitute" in item], "lines": texts(engine)[mark:]}
    kinds_of = ("duel", "dismantle", "steal", "indulgence", "bingliang", "fire_attack", "iron_chain", "borrow_sword", "draw_two")
    held = {kind: give(engine, "AI1", kind)[0] for kind in kinds_of}
    give(engine, "AI2", "shan")
    give(engine, "AI3", "shan")
    equip(engine, "P1", "renwang_shield")
    equip(engine, "AI2", "crossbow")
    legal = {kind: list(engine.legal_targets_for_card("AI1", held[kind])) for kind in kinds_of}
    give(engine, "P1", "shan")               # the holder has a card to show: 火攻 would name it
    engine.state.current_player_id = "AI1"
    legal_at_the_play = {kind: [item for item in ids(engine, "AI1") if f"play:{kind}:" in item] for kind in kinds_of}
    # an action offered is one the rules take: nothing AI1 is offered names the holder, and all of it is a legal intent
    legal_at_the_play["offered and illegal"] = [action.action_id for action in engine.available_actions("AI1")
                                                 if not engine.is_legal_intent(action.intent)]
    engine.state.current_player_id = "P1"
    void = {}
    for kind, targets in (("duel", ("P1",)), ("dismantle", ("P1",)), ("steal", ("P1",)), ("indulgence", ("P1",)), ("fire_attack", ("P1",)),
                          ("iron_chain", ("P1",))):
        mark = len(texts(engine))
        route = Router()
        drive(engine, engine.use_as("AI1", kind, (held[kind],), targets), route)
        void[kind] = {"lines": [line for line in texts(engine)[mark:] if "替身" in line], "asked": [request.kind for request in route.asked],
                      "card": zone(engine, held[kind]), "chained": engine.in_state("P1", "chained")}
    mark = len(texts(engine))
    route = Router()
    drive(engine, engine.use_as("AI1", "iron_chain", (held["iron_chain"],), ("P1", "AI2")), route)
    two_named = {"lines": [line for line in texts(engine)[mark:] if "铁索" in line or "连环" in line or "替身" in line], "chained": [engine.in_state(seat, "chained") for seat in ("P1", "AI2")]}
    mark = len(texts(engine))
    route = Router()
    drive(engine, engine.use_as("AI1", "borrow_sword", (held["borrow_sword"],), ("P1", "AI2")), route)
    void["borrow_sword"] = {"lines": [line for line in texts(engine)[mark:] if "替身" in line], "asked": [request.kind for request in route.asked]}
    held_before = len(cards(engine, "P1"))
    mark = len(texts(engine))
    harm(engine, "AI1", "P1", 2)
    cancelled = {"lines": texts(engine)[mark:], "lost": before - 1 - hp(engine, "P1"), "has it": engine.in_state("P1", "substitute"), "kept": len(cards(engine, "P1")) == held_before}
    mark = len(texts(engine))
    harm(engine, "AI1", "P1", 1)
    landed = {"lines": texts(engine)[mark:], "lost": before - 1 - hp(engine, "P1")}
    lying = scene(FIVE)
    (trick,) = give(lying, "AI1", "indulgence")
    into(lying, "P1", (trick,))
    (mark_card,) = give(lying, "P1", "substitute")
    lying.state.current_player_id = "P1"
    play(lying, "play:substitute")
    mark = len(texts(lying))
    route = Router()
    drive(lying, lying._resolve_judgment_zone(lying._player("P1")), route)
    judged = {"lines": [line for line in texts(lying)[mark:] if "替身" in line or "乐不思蜀" in line], "asked": [request.kind for request in route.asked],
              "card": zone(lying, trick), "judgement": len(lying._zone(lying._player("P1").judgment_zone_id).card_ids), "has it": lying.in_state("P1", "substitute")}
    sweep = scene(FIVE)
    (mark_card,) = give(sweep, "P1", "substitute")
    play(sweep, "play:substitute")
    (sweep_card,) = give(sweep, "AI1", "barbarians")
    sweep.state.current_player_id = "AI1"
    mark = len(texts(sweep))
    route = Router({"barbarians_kill": PASS})
    drive(sweep, sweep.use_as("AI1", "barbarians", (sweep_card,), ()), route)
    swept = {"lines": [line for line in texts(sweep)[mark:] if "南蛮" in line or "替身" in line or "预言鸟" in line],
             "P1": [hp(sweep, "P1"), sweep.in_state("P1", "substitute")]}
    return {"marked": marked, "legal targets": legal, "offered at the play": legal_at_the_play, "void": void, "a chain that named two": two_named,
            "the blow is cancelled": cancelled, "the next blow lands": landed, "a delayed trick that lay there": judged, "a sweep is not void": swept}


def facts_the_snow_asked_of_the_person() -> dict:
    """Through a table, as a page sends it: 雪景 over the table, the person's hand above the fewest on it when its turn
    ends (the others' seats are the computer's, and answer their own choice by the computer's rule).  The person is asked
    ONE 段 -- the way, then the cards of that way -- and answers it in one: the vigour alone, or the way with as many
    cards as the hand is above the fewest."""
    out = {}
    for way in ("lose", "adjust"):
        table = Table(TableSetup(mode="five_player_identity", difficulty="medium", hero="xatu", seed=20261235, hero_pool="wild+B00+C01"),
                      pace=lambda kind: 1)
        request, steps = table.start().request, 0
        while request is not None and not (request.kind == "play" and request.seat == "P1") and steps < 5000:
            request, steps = table.step(request.id, table.computer_answer(request)).request, steps + 1
        assert request is not None and request.kind == "play" and request.seat == "P1", request
        engine = table._engine
        clear_hand(engine)
        for seat in ("AI1", "AI2", "AI3", "AI4"):
            give(engine, seat, "shan")
        mine = give(engine, "P1", "sha", "shan", "tao")       # at its hand limit: the discard phase asks nothing
        snow = next(card_id for card_id, card in engine.state.cards.items() if engine._definition(card_id).kind_id == "snowscape")

        def through(request):
            passed = 0
            while request.kind == "present":
                request = table.step(request.id, {"type": "presented"}).request
                passed += 1
            return request, passed

        engine.set_environment("snowscape", "AI2", card_id=snow)
        table._settle()                                    # the table was changed under the table: its request is made again
        request, _ = through(table.pending)
        vigour = hp(engine, "P1")
        request, _ = through(table.step(request.id, {"type": "end"}).request)
        data = request.data()
        found = {"question": [data["prompt"], data["title"], data["min"], data["max"]],
                 "options": [[option["id"], option["category"]] for option in data["options"]],
                 "places": [[place["kind"], place["least"], place["most"], place["after"]] for place in data["context"]["segment"]],
                 "message": data["message"]}
        answer = [way] if way == "lose" else [way] + [f"discard:{card_id}" for card_id in (mine[0], mine[1])]
        mark = len(engine.logs)
        request, _ = through(table.step(request.id, {"type": "choice", "ids": answer}).request)
        found["after"] = {"lines": [line.text for line in engine.logs[mark:] if "雪景" in line.text][:2],
                          "hand": sorted(kinds(engine, "P1")), "lost": vigour - hp(engine, "P1"), "then": [request.kind, request.seat],
                          "the computer's own": [line.text for line in engine.logs[mark:] if "雪景" in line.text][2:3]}
        out[way] = found
    return out


# -- the expected values: what ``python -m tests.test_environment --facts`` printed (2026-12-23; the cards the user gave new
# texts on 2027-01-03 printed again that day) -----------------------------------------------------------------------------------------------
FACTS: dict[str, str] = {
    'a_hazard_goes_once_it_took_its_toll': r'{"the equipment is thrown":{"lines":["隐形岩：曹操弃置装备区的【仁王盾】。"],"standing":[["AI1.hazard","stealth_rock","AI1",1]]},"the vigour goes":{"lines":["隐形岩：曹操失去1点体力。","【隐形岩】触发后移除，进入弃牌堆。"],"standing":[]},"the web":{"lines":[],"standing":[["AI1.hazard","sticky_web","AI1",1]],"then":[8,"P1"]}}',
    'another_takes_its_place': r'{"mist":"discard_pile","spikes":"discard_pile","standing":[["AI2.hazard","stealth_rock","AI2",2],["AI2.aura","haze","AI2",1]]}',
    'by_a_trick': r'{"after":{"environment":["card:card:spades_6_C01_1","card:card:spades_J_C01_1"],"equipment":null},"card_packs":["C01"],"cards":188,"cards_after":["discard_pile","AI3.aura"],"left":[["AI3.aura","haze","card:spades_J_C01_1"]],"options":[["equipment","equipment"],["environment","environment"],["card:card:spades_6_C01_1","card"],["card:card:spades_J_C01_1","card"]],"places":[["dismantle_area",1,1],["dismantle_visible_card",1,1]],"presents":0,"question":["dismantle_area","过河拆桥",1,2],"said":["【撒菱】被过河拆桥从沼王的区域移除，进入弃牌堆。"],"then":"play","view":[["terrain","grassy_terrain",null,1]]}',
    'electric_terrain': r'{"AI1":[3,0,2],"hand":4,"steps":[[true,3,["预言鸟使用【桃】。","预言鸟回复1点体力，当前4/4。"]],[true,4,["预言鸟使用【无中生有】。","无懈响应链结束，当前目标的锦囊效果生效。"]],[true,4,["预言鸟使用【过河拆桥】。","无懈响应链结束，当前目标的锦囊效果生效。","过河拆桥弃置曹操的【杀】。","电气场地：预言鸟使用第三张牌，摸一张牌。"]],[true,3,["预言鸟使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到预言鸟造成的1点杀伤害，体力降至3。"]]]}',
    'haze': r'{"intrepid":{"clear":{"lines":["姆克鹰使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到姆克鹰造成的2点杀伤害，体力降至2。","姆克鹰发动舍身，以此法造成了伤害，失去1点体力并摸两张牌。","姆克鹰失去1点体力（当前3）。","姆克鹰摸2张牌。"],"lost":2},"haze":{"lines":["姆克鹰使用【杀】。","【杀】已锁定曹操为实际目标。","黑雾：姆克鹰不能通过自身技能增加其造成的伤害。","曹操受到姆克鹰造成的1点杀伤害，体力降至3。","姆克鹰发动舍身，以此法造成了伤害，失去1点体力并摸两张牌。","姆克鹰失去1点体力（当前3）。","姆克鹰摸2张牌。"],"lost":1}},"shield_under_haze":{"asked":[],"lines":["曹操使用【杀】。","【杀】已锁定坚盾剑怪为实际目标。","坚盾剑怪受到曹操造成的1点杀伤害，体力降至2。"],"lost":1}}',
    'heal_bell': r'{"after":{"AI1":[4,0,0],"cards":["discard_pile","discard_pile","discard_pile","discard_pile"],"lines":["预言鸟使用【治愈铃声】。","无懈响应链结束，当前目标的锦囊效果生效。","【撒菱】被【治愈铃声】移除，进入弃牌堆。","治愈铃声：曹操的【乐不思蜀】、【闪电】、【撒菱】被移除。"],"offered_after":[],"played":true,"standing":[["AI1.aura","tailwind","AI1",1]]},"began":{"judgement":["乐不思蜀","闪电"],"offered":["play:heal_bell:card:hearts_9_C01_1:AI1"],"standing":[["AI1.hazard","spikes","AI1",2],["AI1.aura","tailwind","AI1",1]],"targets":["AI1"]}}',
    'how_long_they_stand': r'{"finished":false,"turn_set":3,"turns":[{"lines":["预言鸟的回合结束。","曹操的回合开始。","撒菱：曹操的装备区没有牌，失去1点体力。","曹操失去1点体力（当前3）。","【撒菱】触发后移除，进入弃牌堆。","曹操摸了2张牌。","曹操的回合结束。","【黑雾】到期，进入弃牌堆。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"then":{"current":"P1","phase":"play","standing":[],"turn":8,"vitals":{"AI1":[3,0,2],"AI2":[4,0,2],"AI3":[4,0,2],"AI4":[4,0,2],"P1":[4,0,2]}}}]}',
    'misty_terrain': r'{"after_the_turn":[["terrain","misty_terrain",null,1]],"asked_of_the_engine":[2,3,2,1],"cut_after_its_time":2,"metagross":{"lines":["正式对局已建立，使用160张牌组和28张环境牌包牌（万象天境）。","巨金怪使用【薄雾场地】。","【薄雾场地】置于全场的场地槽（巨金怪放置，持续至设置者放置后的下个普通回合结束）。","薄雾场地：曹操本回合首次将受到的大于1点的伤害−1，环境的减伤被抵抗。","曹操受到巨金怪造成的2点技能伤害，体力降至8。","曹操受到巨金怪造成的2点技能伤害，体力降至8。","曹操受到巨金怪造成的3点技能伤害，体力降至7。","曹操受到巨金怪造成的1点技能伤害，体力降至9。"],"lost":[2,2,3,1]},"xatu":{"lines":["正式对局已建立，使用160张牌组和28张环境牌包牌（万象天境）。","预言鸟使用【薄雾场地】。","【薄雾场地】置于全场的场地槽（预言鸟放置，持续至设置者放置后的下个普通回合结束）。","薄雾场地：曹操本回合首次将受到的大于1点的伤害−1。","曹操受到预言鸟造成的1点技能伤害，体力降至9。","曹操受到预言鸟造成的2点技能伤害，体力降至8。","曹操受到预言鸟造成的3点技能伤害，体力降至7。","曹操受到预言鸟造成的1点技能伤害，体力降至9。"],"lost":[1,2,3,1]}}',
    'psychic_terrain': r'{"an_answer":{"asked":[],"card":"discard_pile","lines":["路卡利欧使用【闪】。"]},"out_of_turn":{"AI1":4,"asked":[],"card":"discard_pile","lines":["路卡利欧使用【杀】。","【杀】已锁定曹操为实际目标。","精神场地：路卡利欧于自己的回合外造成的伤害被防止。"]},"own_turn":{"AI1":3,"lines":["路卡利欧使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到路卡利欧造成的1点杀伤害，体力降至3。"]}}',
    'safeguard': r'{"asked":[["AI2","environment_safeguard","判定前：可弃置判定区的【乐不思蜀】并移除此光环。",{"card_id":"card:spades_6_standard_1","kind":"indulgence"}]],"lines":["预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","神秘守护：刘备弃置判定区的【乐不思蜀】。","【神秘守护】发动后移除，进入弃牌堆。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"standing":[],"targets":{"a_hazard_of_p1_at_ai2":["AI1","AI4","AI3","P1"],"an_aura_of_p1_at_ai2":["AI1","AI2","AI4","AI3","P1"],"its_own_hazard":["AI1","AI2","AI4","AI3","P1"]},"trick":"discard_pile"}',
    'sticky_web': r'{"after":[2,1,3,["AI2","AI4","AI3","P1"]],"before":[1,1,2,["AI2","AI4","AI3","P1"]],"standing":[["AI1.hazard","sticky_web","AI1",2]],"the halberd":{"unwebbed":{"most":3,"seats":["AI2","AI4","AI3","P1"],"two named":true},"webbed":{"most":1,"offered":["play:kill:card:spades_7_standard_2:AI2","play:kill:card:spades_7_standard_2:AI4","play:kill:card:spades_7_standard_2:AI3","play:kill:card:spades_7_standard_2:P1"],"one named":true,"seats":["AI2","AI4","AI3","P1"],"two named":false}}}',
    'substitute': r'{"a chain that named two":{"chained":[true,true],"lines":["曹操使用【铁索连环】。","预言鸟横置武将牌，进入连环状态。","刘备横置武将牌，进入连环状态。"]},"a delayed trick that lay there":{"asked":[],"card":"discard_pile","has it":true,"judgement":0,"lines":["替身使【乐不思蜀】对预言鸟无效。"]},"a sweep is not void":{"P1":[3,false],"lines":["曹操使用【南蛮入侵】。","刘备受到曹操造成的1点南蛮入侵伤害，体力降至3。","张飞受到曹操造成的1点南蛮入侵伤害，体力降至3。","关羽受到曹操造成的1点南蛮入侵伤害，体力降至3。","替身：预言鸟取消了这次伤害，替身标记移除。"]},"legal targets":{"bingliang":["AI2"],"borrow_sword":[],"dismantle":["AI2","AI3"],"draw_two":[],"duel":["AI2","AI4","AI3"],"fire_attack":["AI2","AI3"],"indulgence":["AI2","AI4","AI3"],"iron_chain":["AI1","AI2","AI4","AI3","P1"],"steal":["AI2"]},"marked":{"again":[],"has it":true,"hp":[4,3],"lines":["预言鸟使用【替身】。","无懈响应链结束，当前目标的锦囊效果生效。","预言鸟失去1点体力（当前3）。","预言鸟获得【替身】标记。"],"offered":["play:substitute:card:diamonds_Q_C01_1"],"played":true,"seen":["substitute"]},"offered at the play":{"bingliang":["play:bingliang:card:spades_10_contention_1:AI2"],"borrow_sword":["play:borrow_sword:card:clubs_Q_standard_1:AI2:AI1","play:borrow_sword:card:clubs_Q_standard_1:AI2:AI4"],"dismantle":["play:dismantle:card:spades_3_standard_1:AI2","play:dismantle:card:spades_3_standard_1:AI3"],"draw_two":["play:draw_two:card:hearts_7_standard_2"],"duel":["play:duel:card:spades_A_standard_2:AI2","play:duel:card:spades_A_standard_2:AI3","play:duel:card:spades_A_standard_2:AI4"],"fire_attack":["play:fire_attack:card:hearts_2_contention_1:AI2","play:fire_attack:card:hearts_2_contention_1:AI3"],"indulgence":["play:indulgence:card:spades_6_standard_1:AI2","play:indulgence:card:spades_6_standard_1:AI3","play:indulgence:card:spades_6_standard_1:AI4"],"iron_chain":["play:iron_chain:card:spades_J_contention_1:AI1","play:iron_chain:card:spades_J_contention_1:AI1:AI2","play:iron_chain:card:spades_J_contention_1:AI1:AI3","play:iron_chain:card:spades_J_contention_1:AI1:AI4","play:iron_chain:card:spades_J_contention_1:AI1:P1","play:iron_chain:card:spades_J_contention_1:AI2","play:iron_chain:card:spades_J_contention_1:AI2:AI3","play:iron_chain:card:spades_J_contention_1:AI2:AI4","play:iron_chain:card:spades_J_contention_1:AI2:P1","play:iron_chain:card:spades_J_contention_1:AI3","play:iron_chain:card:spades_J_contention_1:AI3:P1","play:iron_chain:card:spades_J_contention_1:AI4","play:iron_chain:card:spades_J_contention_1:AI4:AI3","play:iron_chain:card:spades_J_contention_1:AI4:P1"],"offered and illegal":[],"steal":["play:steal:card:spades_3_standard_2:AI2"]},"the blow is cancelled":{"has it":false,"kept":true,"lines":["替身：预言鸟取消了这次伤害，替身标记移除。"],"lost":0},"the next blow lands":{"lines":["预言鸟受到曹操造成的1点技能伤害，体力降至2。"],"lost":1},"void":{"borrow_sword":{"asked":[],"lines":["替身使【借刀杀人】对预言鸟无效。"]},"dismantle":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【过河拆桥】对预言鸟无效。"]},"duel":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【决斗】对预言鸟无效。"]},"fire_attack":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【火攻】对预言鸟无效。"]},"indulgence":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【乐不思蜀】对预言鸟无效。"]},"iron_chain":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【铁索连环】对预言鸟无效。"]},"steal":{"asked":[],"card":"discard_pile","chained":false,"lines":["替身使【顺手牵羊】对预言鸟无效。"]}}}',
    'taking_them_off': r'{"after_dismantle":{"asked":["dismantle_area"],"cards":["discard_pile","discard_pile"],"lines":["预言鸟使用【过河拆桥】。","无懈响应链结束，当前目标的锦囊效果生效。","【黑雾】被过河拆桥从刘备的区域移除，进入弃牌堆。"],"played":true,"standing":[["weather","sandstorm",null,1],["AI4.aura","safeguard","AI4",1],["AI3.hazard","stealth_rock","AI3",2],["P1.aura","mist","P1",1]]},"after_fog":{"cards":["discard_pile","discard_pile","AI4.aura"],"fog":"discard_pile","lines":["预言鸟使用【除雾】。","无懈响应链结束，当前目标的锦囊效果生效。","【沙暴】被【除雾】移除，环境状态清除。","【隐形岩】被【除雾】移除，进入弃牌堆。","【白雾】被【除雾】移除，进入弃牌堆。","除雾：【沙暴】、关羽的【隐形岩】、预言鸟的【白雾】被移除。"],"played":true,"standing":[["AI4.aura","safeguard","AI4",1]]},"after_spin":{"asked":[["AI1","environment_spin","高速旋转","可对一名与你距离为1的其他角色造成1点伤害。",[["pass","pass"],["target:AI2","target"],["target:P1","target"]]]],"cards":["discard_pile","AI2.aura"],"lines":["曹操使用【高速旋转】。","无懈响应链结束，当前目标的锦囊效果生效。","【撒菱】被【高速旋转】移除，进入弃牌堆。","高速旋转：曹操对刘备造成1点伤害。","刘备受到曹操造成的1点环境伤害，体力降至3。"],"played":true,"standing":[["weather","sandstorm",null,1],["AI2.aura","haze","AI2",1],["AI4.aura","safeguard","AI4",1],["AI3.hazard","stealth_rock","AI3",2],["P1.aura","mist","P1",1]],"vitals":{"AI1":[4,0,0],"AI2":[3,0,0]}},"began":{"cards":["AI1.hazard","AI2.aura","AI3.hazard","P1.aura","AI4.aura"],"standing":[["weather","sandstorm",null,1],["AI1.hazard","spikes","AI1",2],["AI2.aura","haze","AI2",1],["AI4.aura","safeguard","AI4",1],["AI3.hazard","stealth_rock","AI3",2],["P1.aura","mist","P1",1]]},"defog_reaches":["AI1","AI3","P1"],"fog_offered":["play:defog:card:clubs_Q_C01_1"],"fog_with_nothing_to_clear":[],"set":[true,true,true,true,true,true],"spin_offered":["play:rapid_spin:card:diamonds_7_C01_1"],"spin_targets":["AI2","P1"],"spin_with_no_hazard":[],"targets":[["AI1","AI2","AI4","AI3"],[["environment","移除一项局部环境"]],[]]}',
    'the_auras': r'{"aqua_ring":{"P1":[3,0,2],"asked":[["environment_aqua_ring","若你已受伤，可以弃置两张牌，然后回复1点体力。",[["pass","pass"],["discard:card:spades_7_standard_2","discard"],["discard:card:hearts_2_standard_1","discard"],["discard:card:hearts_3_standard_1","discard"],["discard:card:hearts_5_standard_1","discard"]],2,2]],"hand":["shan","tao"],"lines":["水流环：预言鸟弃置两张牌并回复1点体力。","预言鸟回复1点体力，当前3/4。"],"no card":[],"standing":[["P1.aura","aqua_ring","P1",1]],"whole":[],"worn":["shan","tao"]},"light_screen":{"a blow of one, fresh":[true,[],4],"blows":[["kill",2,2,[]],["kill",1,1,[]],["skill",2,1,["光墙：曹操将受到的非【杀】造成的伤害−1（每轮限一次）。"]],["skill",1,1,[]],["axe",2,2,[]]],"standing":[["AI1.aura","light_screen","AI1",1]],"targets":["AI1","AI2","AI4","AI3","P1"],"the next round":[1,["光墙：曹操将受到的非【杀】造成的伤害−1（每轮限一次）。"]]},"reflect":{"a blow of one, fresh":[true,[],4],"blows":[["kill",2,1,["反射壁：曹操将受到的【杀】造成的伤害−1（每轮限一次）。"]],["kill",1,1,[]],["skill",2,2,[]],["skill",1,1,[]],["axe",2,2,[]]],"standing":[["AI1.aura","reflect","AI1",1]],"targets":["AI1","AI2","AI4","AI3","P1"],"the next round":[1,["反射壁：曹操将受到的【杀】造成的伤害−1（每轮限一次）。"]]},"tailwind":{"AI1":[2,0,0],"standing":[["P1.aura","tailwind","P1",1]],"targets":["AI1","AI2","AI4","AI3","P1"],"uses":[true,true,true,true,false,false,false]}}',
    'the_setter_dies': r'{"began":[["weather","sunny_day",null,1],["AI1.aura","mist","AI1",1],["AI2.hazard","spikes","AI2",2]],"the_setter_is_gone":[["AI1.aura","mist","AI1",1],["AI2.hazard","spikes","AI2",2]],"the_target_is_gone":[["AI1.aura","mist","AI1",1]]}',
    'the_snow_asked_of_the_person': r'{"adjust":{"after":{"hand":["tao"],"lines":["雪景：预言鸟调整手牌数变为全场最少，弃置【杀】、【闪】。"],"lost":0,"the computer\u0027s own":[],"then":["prompt","P1"]},"message":"须选择一项：调整手牌数变为当前全场最少，或失去1点体力。","options":[["adjust","discard"],["lose","damage"],["discard:card:spades_7_standard_2","discard"],["discard:card:diamonds_4_standard_1","discard"],["discard:card:hearts_3_standard_1","discard"]],"places":[["environment_snow",1,1,{"*":["adjust","lose"]}],["environment_snow:cards",2,2,{"adjust":["discard:card:spades_7_standard_2","discard:card:diamonds_4_standard_1","discard:card:hearts_3_standard_1"],"lose":null}]],"question":["environment_snow","雪景",1,3]},"lose":{"after":{"hand":["sha","shan","tao"],"lines":["雪景：预言鸟失去1点体力。"],"lost":1,"the computer\u0027s own":[],"then":["prompt","P1"]},"message":"须选择一项：调整手牌数变为当前全场最少，或失去1点体力。","options":[["adjust","discard"],["lose","damage"],["discard:card:spades_7_standard_2","discard"],["discard:card:diamonds_4_standard_1","discard"],["discard:card:hearts_3_standard_1","discard"]],"places":[["environment_snow",1,1,{"*":["adjust","lose"]}],["environment_snow:cards",2,2,{"adjust":["discard:card:spades_7_standard_2","discard:card:diamonds_4_standard_1","discard:card:hearts_3_standard_1"],"lose":null}]],"question":["environment_snow","雪景",1,3]}}',
    'the_terrain_at_the_end_of_a_turn': r'{"AI1":["bingliang","sha","sha","sha","sha_thunder"],"AI2":[4,0,2],"asked":[["P1","environment_grassy",["pass","draw"]],["AI1","environment_grassy",["pass","draw"]],["AI2","environment_grassy",["pass","draw","heal"]],["AI4","environment_grassy",["pass","draw"]],["AI3","environment_grassy",["pass","draw"]]],"lines":["青草场地：预言鸟摸一张牌。","预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","青草场地：曹操摸一张牌。","毒菱：曹操的手牌数不小于体力值，失去1点体力。","曹操失去1点体力（当前3）。","【毒菱】触发后移除，进入弃牌堆。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","青草场地：刘备回复1点体力。","刘备回复1点体力，当前4/4。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","青草场地：张飞摸一张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","青草场地：关羽摸一张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"standing":[["terrain","grassy_terrain",null,1]]}',
    'the_weather_and_a_damage': r'{"rain_dance":{"a fire 杀":{"lines":["曹操受到预言鸟造成的1点雷属性杀伤害，体力降至2。"]},"a plain blow":{"hands":{"AI1":1,"P1":0},"lines":["雨天：所有伤害均变为雷电伤害。","曹操受到预言鸟造成的1点雷属性技能伤害，体力降至3。","雨天：曹操摸一张牌。"]},"a thunder 杀":{"lines":["曹操受到预言鸟造成的1点雷属性杀伤害，体力降至1。"]},"nobody\u0027s blow":{"hands":{"AI1":-3,"P1":0},"lines":["曹操受到无来源造成的1点雷属性闪电伤害，体力降至0。","曹操阵亡，身份公开。"]},"the target dies":{"AI1 alive":false,"P1":3,"lines":["曹操阵亡，身份公开。","预言鸟击杀反贼，摸三张牌。"]}},"rainy":{"a fire 杀":{"lines":["曹操受到预言鸟造成的1点雷属性杀伤害，体力降至2。"]},"a plain blow":{"hands":{"AI1":1,"P1":0},"lines":["雨天：所有伤害均变为雷电伤害。","曹操受到预言鸟造成的1点雷属性技能伤害，体力降至3。","雨天：曹操摸一张牌。"]},"a thunder 杀":{"lines":["曹操受到预言鸟造成的1点雷属性杀伤害，体力降至1。"]},"nobody\u0027s blow":{"hands":{"AI1":-3,"P1":0},"lines":["曹操受到无来源造成的1点雷属性闪电伤害，体力降至0。","曹操阵亡，身份公开。"]},"the target dies":{"AI1 alive":false,"P1":3,"lines":["曹操阵亡，身份公开。","预言鸟击杀反贼，摸三张牌。"]}},"sunny":{"a fire 杀":{"lines":["曹操受到预言鸟造成的1点火属性杀伤害，体力降至2。"]},"a plain blow":{"hands":{"AI1":0,"P1":1},"lines":["晴天：所有伤害均变为火焰伤害。","曹操受到预言鸟造成的1点火属性技能伤害，体力降至3。","晴天：预言鸟摸一张牌。"]},"a thunder 杀":{"lines":["曹操受到预言鸟造成的1点火属性杀伤害，体力降至1。"]},"nobody\u0027s blow":{"hands":{"AI1":0,"P1":0},"lines":["晴天：所有伤害均变为火焰伤害。","曹操受到无来源造成的1点火属性闪电伤害，体力降至0。","曹操阵亡，身份公开。"]},"the target dies":{"AI1 alive":false,"P1":4,"lines":["曹操阵亡，身份公开。","预言鸟击杀反贼，摸三张牌。","晴天：预言鸟摸一张牌。"]}},"sunny_day":{"a fire 杀":{"lines":["曹操受到预言鸟造成的1点火属性杀伤害，体力降至2。"]},"a plain blow":{"hands":{"AI1":0,"P1":1},"lines":["大晴天：所有伤害均变为火焰伤害。","曹操受到预言鸟造成的1点火属性技能伤害，体力降至3。","大晴天：预言鸟摸一张牌。"]},"a thunder 杀":{"lines":["曹操受到预言鸟造成的1点火属性杀伤害，体力降至1。"]},"nobody\u0027s blow":{"hands":{"AI1":0,"P1":0},"lines":["大晴天：所有伤害均变为火焰伤害。","曹操受到无来源造成的1点火属性闪电伤害，体力降至0。","曹操阵亡，身份公开。"]},"the target dies":{"AI1 alive":false,"P1":4,"lines":["曹操阵亡，身份公开。","预言鸟击杀反贼，摸三张牌。","大晴天：预言鸟摸一张牌。"]}}}',
    'the_weather_at_the_end_of_a_turn': r'{"rain_dance":{"after":{"AI1":[2,0,2],"AI2":[4,0,4],"AI3":[4,0,2],"AI4":[4,0,2],"P1":[4,0,2]},"asked":[],"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":[],"standing":[["weather","rain_dance",null,1]],"then":[8,"P1"],"waiting":null},"sandstorm":{"after":{"AI1":[2,0,2],"AI2":[3,0,4],"AI3":[3,0,2],"AI4":[3,0,2],"P1":[3,0,2]},"asked":[],"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":["沙暴：预言鸟的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：刘备的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：张飞的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：关羽的体力值为全场最高且高于全场最低体力值，失去1点体力。"],"standing":[["weather","sandstorm",null,1]],"then":[8,"P1"],"waiting":null},"snowscape":{"after":{"AI1":[2,0,0],"AI2":[3,0,4],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,2]},"asked":[["AI1","environment_snow",["adjust","lose"]],["AI1","environment_snow:cards",["discard:card:diamonds_10_standard_1","discard:card:spades_7_contention_1"]],["AI2","environment_snow",["adjust","lose"]],["AI4","environment_snow",["adjust","lose"]],["AI4","environment_snow:cards",["discard:card:clubs_3_standard_2","discard:card:hearts_9_contention_1"]],["AI3","environment_snow",["adjust","lose"]],["AI3","environment_snow:cards",["discard:card:clubs_2_standard_2","discard:card:hearts_6_C01_1"]]],"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":["雪景：曹操调整手牌数变为全场最少，弃置【闪】、【雷杀】。","雪景：刘备失去1点体力。","雪景：张飞调整手牌数变为全场最少，弃置【杀】、【闪】。","雪景：关羽调整手牌数变为全场最少，弃置【杀】、【撒菱】。"],"standing":[["weather","snowscape",null,1]],"then":[8,"P1"],"waiting":null}}',
    'what_turns_count': r'{"after_extra_turn":[9,"P1",[["weather","sunny_day",null,1]]],"after_skipped_turn":[12,"P1",[],["预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的武将牌翻回正面，跳过这个回合。","【大晴天】到期，进入弃牌堆。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"]],"in_extra_turn":[4,"P1",[["weather","sunny_day",null,1]]]}',
    'white_mist': r'{"after":["shan","tao","tao"],"asked":[["AI1","environment_mist",{"card_id":"card:spades_7_standard_2"}]],"began":["sha","shan","tao","tao"],"lines":["白雾：曹操取消此次移动。","曹操弃置：【杀】。"],"spent":["AI1"],"standing":[["AI1.aura","mist","AI1",1]]}',
    'without_the_pack': r'{"a virtual weather without the pack":{"natures":["fire","fire"],"on":true,"standing":[["weather","sunny",null,1]],"targets_of_a_hazard":["P1","AI1"],"zones":["weather"]},"packed":{"card_packs":["C01"],"cards":188,"on":true,"standing":[],"zones":["weather","terrain","P1.hazard","P1.aura","AI1.hazard","AI1.aura"]},"plain":{"card_packs":[],"cards":160,"cut":2,"on":true,"standing":[["weather","sunny",null,1]],"targets_of_a_hazard":["P1","AI1"],"zones":["weather"]}}',
}


def facts() -> dict[str, str]:
    """Every fact as the probe prints it and the tests compare it."""
    return {name[6:]: json.dumps(read(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            for name, read in sorted(globals().items()) if name.startswith("facts_")}


class EnvironmentRuleTests(unittest.TestCase):
    def read(self, name: str) -> None:
        """What the engine says now of ``name`` is what it said when the pack was written."""
        self.maxDiff = None
        self.assertEqual(json.loads(facts()[name]), json.loads(FACTS[name]))

    def test_a_game_without_the_pack_has_none_of_it(self) -> None:
        self.read("without_the_pack")

    def test_the_weathers_turn_every_damage_to_one_nature_and_draw_for_it(self) -> None:
        self.read("the_weather_and_a_damage")

    def test_how_long_a_hazard_and_an_aura_stand(self) -> None:
        self.read("how_long_they_stand")

    def test_the_weather_at_the_end_of_a_turn(self) -> None:
        self.read("the_weather_at_the_end_of_a_turn")

    def test_a_hazard_goes_once_it_took_its_toll(self) -> None:
        self.read("a_hazard_goes_once_it_took_its_toll")

    def test_the_auras_that_serve_their_holder(self) -> None:
        self.read("the_auras")

    def test_substitute_keeps_the_tricks_that_name_it_alone_off_and_cancels_a_blow(self) -> None:
        self.read("substitute")

    def test_the_terrain_at_the_end_of_a_turn(self) -> None:
        self.read("the_terrain_at_the_end_of_a_turn")

    def test_misty_terrain_cuts_the_first_big_blow_of_a_turn_once(self) -> None:
        self.read("misty_terrain")

    def test_sticky_web_keeps_the_one_it_stands_over_further_off(self) -> None:
        self.read("sticky_web")

    def test_rapid_spin_the_dismantle_and_defog_take_them_off(self) -> None:
        self.read("taking_them_off")

    def test_psychic_terrain_holds_the_cards_that_deal_damage_outside_ones_own_turn(self) -> None:
        self.read("psychic_terrain")

    def test_an_environment_card_recasts_whatever_it_is(self) -> None:
        """重铸 is offered for every environment card (2026-12-27) and is legal however many seats its own use
        names (2026-12-31, the user's word: 黑雾点击使用时红字报错「这一步不行」-- the page sends the recast the
        card was offered, and the legality branch read the aura's missing target before it read the recast)."""
        engine = scene()
        haze, = give(engine, "P1", "haze")
        hand = hand_count(engine, "P1")
        play(engine, f"recast:{haze}")
        self.assertEqual(hand_count(engine, "P1"), hand)               # the card goes for the top of the pile
        self.assertEqual(zone(engine, haze), "discard_pile")
        self.assertTrue([line for line in texts(engine) if "重铸【黑雾】" in line],
                        [line for line in texts(engine) if "重铸" in line])

    def test_haze_keeps_a_characters_own_skills_from_raising_or_lowering_a_damage(self) -> None:
        self.read("haze")

    def test_heal_bell_takes_the_judgement_area_and_the_hazard_off(self) -> None:
        self.read("heal_bell")

    def test_safeguard_keeps_the_hazards_of_others_off_and_throws_a_delayed_trick_out(self) -> None:
        self.read("safeguard")

    def test_white_mist_calls_off_a_move_another_skill_makes_once_a_turn(self) -> None:
        self.read("white_mist")

    def test_electric_terrain_draws_a_card_at_the_third_card_of_a_play_phase(self) -> None:
        self.read("electric_terrain")

    def test_an_extra_turn_does_not_count_and_a_skipped_turn_does(self) -> None:
        self.read("what_turns_count")

    def test_the_stealth_rock_asks_where_the_equipment_area_has_a_card(self) -> None:
        # 2026-12-27, the user's word: the condition is that the area HAS a card -- it took two before
        engine = scene()
        (rock,) = give(engine, "P1", "stealth_rock")
        play(engine, f"play:stealth_rock:{rock}:AI1")
        (shield,) = equip(engine, "AI1", "renwang_shield")
        mark = len(texts(engine))
        finish_turn(engine, Router({"environment_stealth_rock": lambda request: option(request, category="discard")}))
        self.assertIn("隐形岩：曹操弃置装备区的【仁王盾】。", texts(engine)[mark:])
        self.assertNotIn("隐形岩：曹操失去1点体力。", texts(engine)[mark:])

    def test_the_stealth_rock_does_nothing_where_the_area_is_empty(self) -> None:
        engine = scene()
        (rock,) = give(engine, "P1", "stealth_rock")
        play(engine, f"play:stealth_rock:{rock}:AI1")
        mark = len(texts(engine))
        finish_turn(engine)
        self.assertEqual([line for line in texts(engine)[mark:] if "隐形岩" in line], [])

    def test_an_environment_card_recasts_for_a_fresh_card(self) -> None:
        # 2026-12-27, the user's word: 所有环境牌均可重铸 -- the 铁索连环's way, under the card's own name
        engine = scene()
        (terrain,) = give(engine, "P1", "psychic_terrain")
        (rock,) = give(engine, "P1", "stealth_rock")
        self.assertEqual(sorted(a.action_id.split(":")[0] for a in engine.available_actions("P1")
                                if terrain in a.action_id or rock in a.action_id),
                         ["play", "play", "play", "recast", "recast"])   # the use and the recast, each; the rock
                                                                         # names anyone, itself included
        before = hand_count(engine, "P1")
        mark = len(texts(engine))
        self.assertTrue(play(engine, f"recast:{terrain}"))
        self.assertEqual((zone(engine, terrain), hand_count(engine, "P1")), ("discard_pile", before))  # one for one
        self.assertIn("预言鸟重铸【精神场地】，摸一张牌。", texts(engine)[mark:])

    def test_the_weather_goes_with_its_setter_and_a_local_one_with_its_target(self) -> None:
        self.read("the_setter_dies")

    def test_another_of_the_same_slot_takes_its_place(self) -> None:
        self.read("another_takes_its_place")

    def test_the_person_removes_an_environment_by_a_trick_in_one_question(self) -> None:
        self.read("by_a_trick")

    def test_the_person_is_asked_the_snow_in_one_question(self) -> None:
        self.read("the_snow_asked_of_the_person")

    def test_the_tricks_of_the_pack_recast_whatever_they_would_do(self) -> None:
        # 可重铸 is on each trick of the pack (2027-01-03): offered whether its use is there or not -- 高速旋转 with
        # no hazard over the seat, 治愈铃声 with nothing to take off, 除雾 with nothing to clear -- as the
        # environment cards' and the 铁索连环's are; 替身, that any character alive and unmarked may use, is
        # offered its use too
        engine = scene()
        given = {kind: give(engine, "P1", kind)[0] for kind in ("heal_bell", "rapid_spin", "defog", "substitute")}
        offered = sorted(action.action_id for action in engine.available_actions("P1"))
        self.assertEqual([item for item in offered if item.startswith("recast:")], sorted(f"recast:{card}" for card in given.values()))
        self.assertEqual([item for item in offered if item.startswith("play:")],
                         ["play:substitute:card:diamonds_Q_C01_1"])                    # the use of 替身 alone
        for card in given.values():
            self.assertTrue(engine.is_legal_intent(ActionIntent("P1", card, choice="recast")))
        before = hand_count(engine, "P1")
        mark = len(texts(engine))
        self.assertTrue(play(engine, f"recast:{given['substitute']}"))
        self.assertEqual((zone(engine, given["substitute"]), hand_count(engine, "P1")), ("discard_pile", before))   # one for one
        self.assertIn("预言鸟重铸【替身】，摸一张牌。", texts(engine)[mark:])


if __name__ == "__main__":
    if "--facts" in sys.argv:
        for fact, value in facts().items():
            print(f'    "{fact}": {json.dumps(value, ensure_ascii=False)},')
    else:
        unittest.main()

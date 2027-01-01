"""The environments (the pack 万象天境, C01): the cards of the fourth category, the zones they stand in and what they do
at the moments of a turn (the draft v0.8.3, its rule 1.8 and its section 7; ``engine/environment.py``).

A game laid out without the pack never comes to any of this (``test_a_game_without_the_pack_has_none_of_it``).  With it:
the weather and the terrain stand over the whole table, a hazard and an aura over each character; an environment lasts
to the end of the next normal turn of the one who set it (the second, for a hazard) or of the one it stands over; the
same name is not set twice and another of the same slot takes its place; the weather acts in the preparation and the
terrain at the end of a turn; 高速旋转, 清除浓雾 and 过河拆桥 take them off.

Every expected value in ``FACTS`` is what ``python -m tests.test_environment --facts`` printed on the tree the pack was
written on (2026-12-23): a fact is read off the engine, never reasoned -- a change to a ruling is made in the engine,
read there again, and the lines here replaced by what it printed.  What a page shows of it is
``tests/test_environment_pages.py``; what the computer thinks of it, ``tests/test_environment_ai.py``.

The same evening the 军争 deck was merged in (``docs/RULES_CORE.md``, section 5, item 16): a game with the pack is dealt
from 182 cards now (the rules' 160 and the pack's 22), so the cards the scenes deal are others -- six of the facts were
printed again for that, and nothing of a ruling moved in them.
"""

from __future__ import annotations

import json
import sys
import unittest

from pokeshark.engine.kinds import DamageKind
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.skills.base import AnyGenerator, Skill
from pokeshark.table import Table, TableSetup

from tests.skill_case import (PASS, Router, SkillCase, clear_hand, drive, equip, finish_turn, give, hand_count, harm, hp, kinds,
                              option, play, texts, zone)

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
    return {
        "plain": {"cards": len(plain.state.cards), "on": plain.environment_on(), "zones": [name for name in zones if name in plain.state.zones],
                  "standing": standing(plain), "card_packs": list(plain.state.card_packs),
                  "targets_of_a_hazard": plain.environment_targets("P1", "spikes"),
                  "cut": plain.environment_cuts("AI1", "P1", 2, None, DamageKind.SKILL)},
        "packed": {"cards": len(packed.state.cards), "on": packed.environment_on(), "zones": [name for name in zones if name in packed.state.zones],
                   "standing": standing(packed), "card_packs": list(packed.state.card_packs)},
    }


def facts_sunny_day() -> dict:
    engine = scene()
    engine._player("P1").hp = 2
    sun, sha, shan = give(engine, "P1", "sunny_day", "sha", "shan")
    offered = [action.action_id for action in engine.available_actions("P1") if "sunny" in action.action_id]
    mark = len(texts(engine))
    played = play(engine, f"play:sunny_day:{sun}")
    after_play = {"lines": texts(engine)[mark:], "standing": standing(engine), "card": zone(engine, sun)}
    again = engine.set_environment("sunny_day", "P1")
    again_offered = [action.action_id for action in engine.available_actions("P1") if "sunny" in action.action_id]
    route = Router({"environment_sunny": lambda request: request.options[-1].choice_id})
    mark = len(texts(engine))
    finish_turn(engine, route)
    return {"offered": offered, "played": played, **after_play, "same_again": again, "same_again_offered": again_offered,
            "end_of_turn": texts(engine)[mark:],
            "asked": [[request.player_id, request.kind, request.title, request.message, [option.choice_id for option in request.options]]
                      for request in route.asked if request.kind.startswith("environment")],
            "after": {"turn": engine.state.turn_number, "current": engine.state.current_player_id, "standing": standing(engine),
                      "P1": vitals(engine)["P1"], "hand": sorted(kinds(engine, "P1"))}}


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


def facts_the_weather_in_the_preparation() -> dict:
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
        mark = len(texts(engine))
        out = play_out(engine)
        facts[kind] = {"before": before, "after": out["vitals"], "lines": [line for line in texts(engine)[mark:] if kind[:4] in line or "场" in line or "天气" in line],
                       "then": [out["turn"], out["current"]], "standing": out["standing"]}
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
    engine = scene(FIVE)
    before = [engine.distance("AI1", "P1"), engine.distance("P1", "AI1"), engine.distance("AI1", "AI3"), list(engine.kill_targets("AI1"))]
    card = give(engine, "P1", "sticky_web")[0]
    play(engine, f"play:sticky_web:{card}:AI1")
    after = [engine.distance("AI1", "P1"), engine.distance("P1", "AI1"), engine.distance("AI1", "AI3"), list(engine.kill_targets("AI1"))]
    return {"before": before, "after": after, "standing": standing(engine)}


def facts_taking_them_off() -> dict:
    engine = scene(FIVE)
    spikes, haze = give(engine, "AI2", "spikes", "haze")
    set_ = [engine.set_environment("spikes", "P1", "AI1", card_id=spikes), engine.set_environment("haze", "P1", "AI2", card_id=haze)]
    began = {"standing": standing(engine), "cards": where(engine, spikes, haze)}
    spin = give(engine, "AI1", "rapid_spin")[0]
    engine.state.current_player_id = "AI1"
    spin_offered = [action.action_id for action in engine.available_actions("AI1") if "rapid" in action.action_id]
    mark = len(texts(engine))
    spun = play(engine, "play:rapid_spin", seat="AI1")
    after_spin = {"played": spun, "lines": texts(engine)[mark:], "standing": standing(engine), "AI1": vitals(engine)["AI1"],
                  "cards": where(engine, spikes, haze)}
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
    terrain, spikes2 = give(engine, "P1", "grassy_terrain", "spikes")
    play(engine, f"play:grassy_terrain:{terrain}")
    play(engine, f"play:spikes:{spikes2}:AI3")
    fog = give(engine, "P1", "defog")[0]
    fog_offered = [action.action_id for action in engine.available_actions("P1") if "defog" in action.action_id]
    mark = len(texts(engine))
    play(engine, f"play:defog:{fog}:AI3")
    after_fog = {"standing": standing(engine), "lines": texts(engine)[mark:]}
    mark = len(texts(engine))
    fog2 = give(engine, "P1", "defog")[0]
    play(engine, f"play:defog:{fog2}")
    return {"set": set_, "began": began, "spin_offered": spin_offered, "after_spin": after_spin, "spin_with_no_hazard": no_spin,
            "targets": targets, "after_dismantle": after_dismantle, "fog_offered": fog_offered, "after_fog": after_fog,
            "after_fog2": {"standing": standing(engine), "lines": texts(engine)[mark:]},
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
    engine = scene(FIVE)
    spikes, bell = give(engine, "P1", "spikes", "heal_bell")
    play(engine, f"play:spikes:{spikes}:AI1")
    play(engine, f"play:heal_bell:{bell}:AI1")
    engine._player("AI1").hp = 3
    began = {"standing": standing(engine), "AI1": vitals(engine)["AI1"]}
    mark = len(texts(engine))
    out = play_out(engine)
    return {"began": began, "lines": texts(engine)[mark:], "standing": out["standing"], "AI1": out["vitals"]["AI1"],
            "then": [out["turn"], out["current"]]}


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


def where(engine, *card_ids: str) -> list:
    return [zone(engine, card_id) for card_id in card_ids]


# -- the expected values: what ``python -m tests.test_environment --facts`` printed (2026-12-23) --------------------------------
FACTS: dict[str, str] = {
    'another_takes_its_place': r'{"mist":"discard_pile","spikes":"discard_pile","standing":[["AI2.hazard","stealth_rock","AI2",2],["AI2.aura","haze","AI2",1]]}',
    'by_a_trick': r'{"after":{"environment":["card:card:spades_6_C01_1","card:card:spades_J_C01_1"],"equipment":["card:card:spades_5_standard_1","card:card:spades_2_contention_1"]},"card_packs":["C01"],"cards":182,"cards_after":["discard_pile","AI3.aura"],"left":[["AI3.aura","haze","card:spades_J_C01_1"]],"options":[["equipment","equipment"],["environment","environment"],["card:card:spades_5_standard_1","card"],["card:card:spades_2_contention_1","card"],["card:card:spades_6_C01_1","card"],["card:card:spades_J_C01_1","card"]],"places":[["dismantle_area",1,1],["dismantle_visible_card",1,1]],"presents":0,"question":["dismantle_area","过河拆桥",1,2],"said":["【撒菱】被过河拆桥从沼王的区域移除，进入弃牌堆。"],"then":"play","view":[["terrain","electric_terrain",null,1],["AI4.hazard","sticky_web","AI4",2],["AI2.hazard","stealth_rock","AI2",2]]}',
    'electric_terrain': r'{"AI1":[3,0,2],"hand":4,"steps":[[true,3,["预言鸟使用【桃】。","预言鸟回复1点体力，当前4/4。"]],[true,4,["预言鸟使用【无中生有】。","无懈响应链结束，当前目标的锦囊效果生效。"]],[true,4,["预言鸟使用【过河拆桥】。","无懈响应链结束，当前目标的锦囊效果生效。","过河拆桥弃置曹操的【杀】。","电气场地：预言鸟使用第三张牌，摸一张牌。"]],[true,3,["预言鸟使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到预言鸟造成的1点杀伤害，体力降至3。"]]]}',
    'haze': r'{"intrepid":{"clear":{"lines":["姆克鹰使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到姆克鹰造成的2点杀伤害，体力降至2。","姆克鹰发动舍身，以此法造成了伤害，失去1点体力并摸两张牌。","姆克鹰失去1点体力（当前3）。","姆克鹰摸2张牌。"],"lost":2},"haze":{"lines":["姆克鹰使用【杀】。","【杀】已锁定曹操为实际目标。","黑雾：姆克鹰不能通过自身技能增加其造成的伤害。","曹操受到姆克鹰造成的1点杀伤害，体力降至3。","姆克鹰发动舍身，以此法造成了伤害，失去1点体力并摸两张牌。","姆克鹰失去1点体力（当前3）。","姆克鹰摸2张牌。"],"lost":1}},"shield_under_haze":{"asked":[],"lines":["曹操使用【杀】。","【杀】已锁定坚盾剑怪为实际目标。","坚盾剑怪受到曹操造成的1点杀伤害，体力降至2。"],"lost":1}}',
    'heal_bell': r'{"AI1":[4,0,2],"began":{"AI1":[3,0,0],"standing":[["AI1.hazard","spikes","AI1",2],["AI1.aura","heal_bell","AI1",1]]},"lines":["预言鸟的回合结束。","曹操的回合开始。","【撒菱】被【治愈铃声】移除，进入弃牌堆。","【治愈铃声】发动后移除，进入弃牌堆。","治愈铃声：曹操回复1点体力。","曹操回复1点体力，当前4/4。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"standing":[],"then":[8,"P1"]}',
    'how_long_they_stand': r'{"finished":false,"turn_set":3,"turns":[{"lines":["预言鸟的回合结束。","曹操的回合开始。","撒菱：曹操的装备区没有牌，失去1点体力。","曹操失去1点体力（当前3）。","曹操摸了2张牌。","曹操的回合结束。","【黑雾】到期，进入弃牌堆。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"then":{"current":"P1","phase":"play","standing":[["AI1.hazard","spikes","AI1",1]],"turn":8,"vitals":{"AI1":[3,0,2],"AI2":[4,0,2],"AI3":[4,0,2],"AI4":[4,0,2],"P1":[4,0,2]}}},{"lines":["预言鸟的回合结束。","曹操的回合开始。","撒菱：曹操的装备区没有牌，失去1点体力。","曹操失去1点体力（当前2）。","曹操摸了2张牌。","曹操弃置2张牌：【闪】、【清除浓雾】。","曹操的回合结束。","【撒菱】到期，进入弃牌堆。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"then":{"current":"P1","phase":"play","standing":[],"turn":13,"vitals":{"AI1":[2,0,2],"AI2":[4,0,4],"AI3":[4,0,4],"AI4":[4,0,4],"P1":[4,0,4]}}}]}',
    'misty_terrain': r'{"after_the_turn":[["terrain","misty_terrain",null,1]],"asked_of_the_engine":[2,3,2,1],"cut_after_its_time":2,"metagross":{"lines":["正式对局已建立，使用160张牌组和22张环境牌包牌（万象天境）。","巨金怪使用【薄雾场地】。","【薄雾场地】置于全场的场地槽（巨金怪放置，持续至设置者放置后的下个普通回合结束）。","薄雾场地：曹操本回合首次将受到的大于1点的伤害−1，环境的减伤被抵抗。","曹操受到巨金怪造成的2点技能伤害，体力降至8。","曹操受到巨金怪造成的2点技能伤害，体力降至8。","曹操受到巨金怪造成的3点技能伤害，体力降至7。","曹操受到巨金怪造成的1点技能伤害，体力降至9。"],"lost":[2,2,3,1]},"xatu":{"lines":["正式对局已建立，使用160张牌组和22张环境牌包牌（万象天境）。","预言鸟使用【薄雾场地】。","【薄雾场地】置于全场的场地槽（预言鸟放置，持续至设置者放置后的下个普通回合结束）。","薄雾场地：曹操本回合首次将受到的大于1点的伤害−1。","曹操受到预言鸟造成的1点技能伤害，体力降至9。","曹操受到预言鸟造成的2点技能伤害，体力降至8。","曹操受到预言鸟造成的3点技能伤害，体力降至7。","曹操受到预言鸟造成的1点技能伤害，体力降至9。"],"lost":[1,2,3,1]}}',
    'psychic_terrain': r'{"an_answer":{"asked":[],"card":"discard_pile","lines":["路卡利欧使用【闪】。"]},"out_of_turn":{"AI1":4,"asked":[],"card":"discard_pile","lines":["路卡利欧使用【杀】。","【杀】已锁定曹操为实际目标。","精神场地：路卡利欧于自己的回合外造成的伤害被防止。"]},"own_turn":{"AI1":3,"lines":["路卡利欧使用【杀】。","【杀】已锁定曹操为实际目标。","曹操受到路卡利欧造成的1点杀伤害，体力降至3。"]}}',
    'safeguard': r'{"asked":[["AI2","environment_safeguard","判定前：可弃置判定区的【乐不思蜀】并移除此光环。",{"card_id":"card:spades_6_standard_1","kind":"indulgence"}]],"lines":["预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","神秘守护：刘备弃置判定区的【乐不思蜀】。","【神秘守护】发动后移除，进入弃牌堆。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"standing":[],"targets":{"a_hazard_of_p1_at_ai2":["AI1","AI4","AI3","P1"],"an_aura_of_p1_at_ai2":["AI1","AI2","AI4","AI3","P1"],"its_own_hazard":["AI1","AI2","AI4","AI3","P1"]},"trick":"discard_pile"}',
    'sticky_web': r'{"after":[2,1,3,[]],"before":[1,1,2,["AI2","P1"]],"standing":[["AI1.hazard","sticky_web","AI1",2]]}',
    'sunny_day': r'{"after":{"P1":[3,0,3],"current":"P1","hand":["negate","sha","sha"],"standing":[["weather","sunny_day",null,1]],"turn":5},"asked":[["P1","environment_sunny","大晴天","你已受伤且手牌数不小于体力值：可弃置一张手牌并回复1点体力。",["pass","discard:card:spades_7_standard_2","discard:card:hearts_2_standard_1"]]],"card":"weather","end_of_turn":["大晴天：预言鸟弃置一张手牌并回复1点体力。","预言鸟回复1点体力，当前3/4。","预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"lines":["预言鸟使用【大晴天】。","【大晴天】置于全场的天气槽（预言鸟放置，持续至设置者放置后的下个普通回合结束）。"],"offered":["play:sunny_day:card:hearts_7_C01_1"],"played":true,"same_again":false,"same_again_offered":[],"standing":[["weather","sunny_day",null,1]]}',
    'taking_them_off': r'{"after_dismantle":{"asked":["dismantle_area"],"cards":["discard_pile","discard_pile"],"lines":["预言鸟使用【过河拆桥】。","无懈响应链结束，当前目标的锦囊效果生效。","【黑雾】被过河拆桥从刘备的区域移除，进入弃牌堆。"],"played":true,"standing":[]},"after_fog":{"lines":["预言鸟使用【清除浓雾】。","无懈响应链结束，当前目标的锦囊效果生效。","【撒菱】被【清除浓雾】移除，进入弃牌堆。","清除浓雾：关羽的【撒菱】被移除。"],"standing":[["terrain","grassy_terrain",null,1]]},"after_fog2":{"lines":["预言鸟使用【清除浓雾】。","无懈响应链结束，当前目标的锦囊效果生效。","【青草场地】被【清除浓雾】移除，进入弃牌堆。"],"standing":[]},"after_spin":{"AI1":[4,0,1],"cards":["discard_pile","AI2.aura"],"lines":["曹操使用【高速旋转】。","无懈响应链结束，当前目标的锦囊效果生效。","【撒菱】被【高速旋转】移除，进入弃牌堆。","高速旋转：曹操摸一张牌。"],"played":true,"standing":[["AI2.aura","haze","AI2",1]]},"began":{"cards":["AI1.hazard","AI2.aura"],"standing":[["AI1.hazard","spikes","AI1",2],["AI2.aura","haze","AI2",1]]},"fog_offered":["play:defog:card:clubs_Q_C01_1","play:defog:card:clubs_Q_C01_1:AI3"],"fog_with_nothing_to_clear":[],"set":[true,true],"spin_offered":["play:rapid_spin:card:diamonds_7_C01_1"],"spin_with_no_hazard":[],"targets":[["AI1","AI2"],[["environment","移除一项局部环境"]],[]]}',
    'the_setter_dies': r'{"began":[["weather","sunny_day",null,1],["AI1.aura","mist","AI1",1],["AI2.hazard","spikes","AI2",2]],"the_setter_is_gone":[["AI1.aura","mist","AI1",1],["AI2.hazard","spikes","AI2",2]],"the_target_is_gone":[["AI1.aura","mist","AI1",1]]}',
    'the_terrain_at_the_end_of_a_turn': r'{"AI1":["bagua_formation","barbarians","defog","sha"],"AI2":[4,0,2],"asked":[["P1","environment_grassy",["pass","draw"]],["AI1","environment_grassy",["pass","draw"]],["AI1","environment_toxic",["discard:card:spades_7_standard_2","discard:card:spades_8_standard_1","discard:card:clubs_Q_C01_1","discard:card:clubs_7_standard_1","discard:card:clubs_2_standard_1"]],["AI2","environment_grassy",["pass","draw","heal"]],["AI4","environment_grassy",["pass","draw"]],["AI3","environment_grassy",["pass","draw"]]],"lines":["青草场地：预言鸟摸一张牌。","预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","青草场地：曹操摸一张牌。","毒菱：曹操弃置一张手牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","青草场地：刘备回复1点体力。","刘备回复1点体力，当前4/4。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","青草场地：张飞摸一张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","青草场地：关羽摸一张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"],"standing":[["terrain","grassy_terrain",null,1],["AI1.hazard","toxic_spikes","AI1",1]]}',
    'the_weather_in_the_preparation': r'{"rain_dance":{"after":{"AI1":[2,0,2],"AI2":[4,0,4],"AI3":[4,0,3],"AI4":[4,0,3],"P1":[4,0,3]},"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":["求雨：曹操的手牌数为全场最少，摸一张牌。","求雨：张飞的手牌数为全场最少，摸一张牌。","求雨：关羽的手牌数为全场最少，摸一张牌。","求雨：预言鸟的手牌数为全场最少，摸一张牌。"],"standing":[["weather","rain_dance",null,1]],"then":[8,"P1"]},"sandstorm":{"after":{"AI1":[2,0,2],"AI2":[3,0,3],"AI3":[3,0,2],"AI4":[3,0,2],"P1":[3,0,2]},"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":["沙暴：刘备的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：张飞的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：关羽的体力值为全场最高且高于全场最低体力值，失去1点体力。","沙暴：预言鸟的体力值为全场最高且高于全场最低体力值，失去1点体力。"],"standing":[["weather","sandstorm",null,1]],"then":[8,"P1"]},"snowscape":{"after":{"AI1":[2,1,2],"AI2":[4,0,4],"AI3":[4,0,2],"AI4":[4,0,2],"P1":[4,0,2]},"before":{"AI1":[2,0,0],"AI2":[4,0,5],"AI3":[4,0,0],"AI4":[4,0,0],"P1":[4,0,0]},"lines":["雪景：曹操已受伤、体力值为全场最少且没有护甲，获得1点护甲。"],"standing":[["weather","snowscape",null,1]],"then":[8,"P1"]}}',
    'what_turns_count': r'{"after_extra_turn":[9,"P1",[["weather","sunny_day",null,1]]],"after_skipped_turn":[12,"P1",[],["预言鸟的回合结束。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的武将牌翻回正面，跳过这个回合。","【大晴天】到期，进入弃牌堆。","曹操的回合开始。","曹操摸了2张牌。","曹操的回合结束。","刘备的回合开始。","刘备摸了2张牌。","刘备的回合结束。","张飞的回合开始。","张飞摸了2张牌。","张飞的回合结束。","关羽的回合开始。","关羽摸了2张牌。","关羽的回合结束。","预言鸟的回合开始。","预言鸟摸了2张牌。"]],"in_extra_turn":[4,"P1",[["weather","sunny_day",null,1]]]}',
    'white_mist': r'{"after":["shan","tao","tao"],"asked":[["AI1","environment_mist",{"card_id":"card:spades_7_standard_2"}]],"began":["sha","shan","tao","tao"],"lines":["白雾：曹操取消此次移动。","曹操弃置：【杀】。"],"spent":["AI1"],"standing":[["AI1.aura","mist","AI1",1]]}',
    'without_the_pack': r'{"packed":{"card_packs":["C01"],"cards":182,"on":true,"standing":[],"zones":["weather","terrain","P1.hazard","P1.aura","AI1.hazard","AI1.aura"]},"plain":{"card_packs":[],"cards":160,"cut":2,"on":false,"standing":[],"targets_of_a_hazard":["P1","AI1"],"zones":[]}}',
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

    def test_a_weather_is_used_once_and_acts_at_the_end_of_the_turn(self) -> None:
        self.read("sunny_day")

    def test_how_long_a_hazard_and_an_aura_stand(self) -> None:
        self.read("how_long_they_stand")

    def test_the_weather_in_the_preparation(self) -> None:
        self.read("the_weather_in_the_preparation")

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

    def test_heal_bell_takes_the_hazards_off_at_the_preparation(self) -> None:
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


if __name__ == "__main__":
    if "--facts" in sys.argv:
        for fact, value in facts().items():
            print(f'    "{fact}": {json.dumps(value, ensure_ascii=False)},')
    else:
        unittest.main()

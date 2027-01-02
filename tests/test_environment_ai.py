"""What the computer thinks of the environments (the pack 万象天境; ``engine/ai_environment.py``): what it is worth to set
one or to play a trick of the pack, and how the prompts of the environments are answered.

The values are what a probe printed in these scenes (``python -m tests.test_environment_ai --facts``).  What is pinned is
that each rule moves the value the way it says -- a hazard is worth a blow at the seat it is set on and nothing at a seat on
the computer's own side, a protecting aura the other way round, a weather is not written over one of its own side's --,
never that the numbers are the best there are: whether the computer plays better is the arena's to say, and no league was
run for this module yet (``docs/CHANGELOG.md``).  A game without the pack never asks anything here: both corpora are what
they were, which ``tests/test_corpus.py`` says.

The prompts of 2027-01-03 (the user's new texts of the pack: 雪景 asked as a 段, 水流环, the blow of 高速旋转) are read off
the engine's own requests: ``asked`` drives the rule that asks them for a seat the computer plays and writes down each
request as the engine made it and what the computer answered.
"""

from __future__ import annotations

import json
import sys
import unittest

from pokeshark.engine import ai
from pokeshark.engine import ai_environment
from pokeshark.engine.actions import ChoiceOption, DecisionRequest
from pokeshark.data.modes import Difficulty
from pokeshark.engine.state import ControlType
from pokeshark.engine.ai_beliefs import _team_probability, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, _own
from pokeshark.engine.ai_environment import environment_taken_first
from pokeshark.engine.ai_view import _visible_definition
from pokeshark.engine.environment import ENVIRONMENT_KINDS
from pokeshark.table import Table, TableSetup

from tests.skill_case import Router, SkillCase, clear_hand, drive, equip, finish_turn, give, hp, kinds, play, texts, zone
from tests.test_environment import FIVE, into, scene, vitals

WEATHER = ("sunny_day", "rain_dance", "sandstorm", "snowscape")
TERRAIN = ("electric_terrain", "grassy_terrain", "psychic_terrain", "misty_terrain")
HAZARDS = ("spikes", "stealth_rock", "toxic_spikes", "sticky_web")
AURAS = ("haze", "mist", "safeguard", "tailwind", "aqua_ring", "light_screen", "reflect")
"""The seven auras: 黑雾, which serves the one against its holder's enemies, 白雾 and 神秘守护 of the draft, and the four of
2027-01-03."""
TRICKS = ("heal_bell", "rapid_spin", "defog", "substitute")


def worth(engine, kind: str, *targets: str, by: str = "P1") -> list | None:
    """What the computer's scoring says of playing a card of the kind from the seat's hand (its origin and its value);
    None where no such play is offered."""
    card = give(engine, by, kind)[0]
    action = next((item for item in engine.available_actions(by)
                   if item.action_id.startswith(f"play:{kind}:") and tuple(item.intent.target_ids) == targets), None)
    if action is None:
        return None
    view = engine.observation_for(by)
    origin, value = ai._scored(view, action, simple_beliefs(view))
    return [origin, value]


def sides(engine, viewer: str = "P1") -> dict:
    """How likely each other seat is on the viewer's side, by the computer's simple beliefs."""
    view = engine.observation_for(viewer)
    return {player.player_id: round(_team_probability(view, _own(view), player, simple_beliefs(view)), 3)
            for player in view.players if player.player_id != viewer}


def friends(engine, viewer: str = "P1") -> tuple[str, str]:
    """The first other seat on the viewer's side and the first against it, by the computer's simple beliefs."""
    who = sides(engine, viewer)
    return (next(seat for seat, with_me in who.items() if with_me >= 0.5),
            next(seat for seat, with_me in who.items() if with_me < 0.5))


def computer(engine, seat: str) -> None:
    """The seat is the computer's own from here on (the scene makes every seat the test's): the tree's policy, at the
    simple difficulty -- the rules of the environments are one for the three, and each is asked with the simple
    computer's beliefs in ``the_prompts``."""
    engine._player(seat).control = ControlType.AI
    engine.ai_by_player[seat] = ai.make_ai_policies(engine.state.players, seed=20261211, difficulty=Difficulty.SIMPLE)[seat]
    engine.ai_issues.clear()


def asked(engine, seat: str, run) -> list:
    """``run`` is one of the engine's rules that asks ``seat``.  What comes back is, for each request it made of the
    environments' kinds, the seat, the kind, the options (their id, their category and their value), the context, and
    the computer's answer with its reason; and whether the engine had to take an answer back -- an answer the
    computer gives has to be one the request takes (a lone way out where two cards are the least, since 2027-01-03
    ``SHAPED_PROMPTS``), and the fallback's is written down as an issue the arena reports."""
    said: list = []
    real = ai_environment.environment_answer

    def noted(view, request, beliefs=None):
        answer = real(view, request, beliefs)
        said.append([request.player_id, request.kind, [[option.choice_id, option.category, option.value] for option in request.options],
                     dict(request.context or ()), answer])
        return answer

    computer(engine, seat)
    ai_environment.environment_answer = noted
    try:
        drive(engine, run)
    finally:
        ai_environment.environment_answer = real
    issues = [[issue.player_id, issue.stage, list(issue.selected), issue.reason] for issue in engine.ai_issues]
    engine.ai_issues.clear()
    return said, issues


def facts_what_a_weather_and_a_terrain_are_worth() -> dict:
    out = {}
    for kind in WEATHER + TERRAIN:
        whole, hurt, poor = scene(FIVE), scene(FIVE), scene(FIVE)
        for other in ("AI1", "AI2", "AI3", "AI4"):
            give(whole, other, "sha", "sha")
            give(hurt, other, "sha")
            give(poor, other, "sha", "sha", "sha", "sha")
        hurt._player("P1").hp = 3
        give(hurt, "P1", "sha", "sha", "shan")
        poor._player("P1").hp = 1
        out[kind] = {"whole, the others two cards each": worth(whole, kind),
                     "hurt, three cards, the others one": worth(hurt, kind),
                     "one vigour, the others four": worth(poor, kind)}
    # what stands in the slot already: not written over where its setter is on the computer's side
    engine = scene(FIVE)
    ally, foe = friends(engine)
    engine.set_environment("sandstorm", ally)
    engine.set_environment("electric_terrain", foe)
    out["a storm of an ally stands"] = {"sides": sides(engine), "rain over it": worth(engine, "rain_dance")}
    out["a terrain of a foe stands"] = {"grassy over it": worth(engine, "grassy_terrain")}
    # 大晴天 while a seat wears 藤甲 (every damage fire: the armour takes one more), and 雪景 by the hand of the computer
    armoured = scene(FIVE)
    foe = friends(armoured)[1]
    equip(armoured, foe, "tengjia")
    out["the sun over a seat in armour"] = {"sunny day": worth(armoured, "sunny_day")}
    hands = {"one card, the others four": (scene(FIVE), 1), "three cards, the others four": (scene(FIVE), 3),
             "five cards, the others four": (scene(FIVE), 5)}
    for engine, held in hands.values():
        clear_hand(engine)
        for other in ("AI1", "AI2", "AI3", "AI4"):
            give(engine, other, "sha", "sha", "sha", "sha")
        give(engine, "P1", *(["sha"] * held))
    out["the snow by the hand"] = {name: worth(engine, "snowscape") for name, (engine, _) in hands.items()}
    # 沙暴 while the computer is the strongest of the table
    strongest = scene(FIVE)
    strongest._player("P1").hp = 4
    for other in ("AI1", "AI2", "AI3", "AI4"):
        strongest._player(other).hp = 3
    tied = scene(FIVE)
    out["a storm"] = {"the computer the strongest": worth(strongest, "sandstorm"), "every seat at four": worth(tied, "sandstorm")}
    return out


def facts_what_a_hazard_and_an_aura_are_worth() -> dict:
    engine = scene(FIVE)
    ally, foe = friends(engine)
    out = {"sides": sides(engine), "ally": ally, "foe": foe}
    clear_hand(engine)
    for kind in HAZARDS:
        out[kind] = {"at the foe, nothing worn or held": worth(engine, kind, foe), "at the ally": worth(engine, kind, ally)}
    equip(engine, foe, "qinggang_sword")
    give(engine, foe, "sha", "sha", "sha")
    engine._player(foe).hp = 3
    out["the foe wears a sword, holds three, has three vigour"] = {kind: worth(engine, kind, foe) for kind in HAZARDS}
    equip(engine, foe, "bagua_formation", "dilu")
    out["... three worn"] = {"stealth_rock": worth(engine, "stealth_rock", foe), "toxic_spikes": worth(engine, "toxic_spikes", foe)}
    give(engine, foe, "tao")
    out["... four held"] = {"toxic_spikes": worth(engine, "toxic_spikes", foe)}
    # the auras, in a scene where nothing was given before them: what the hand of the computer holds is the scene's own
    fresh = scene(FIVE)
    clear_hand(fresh)
    for kind in AURAS:
        out[kind] = {"over itself": worth(fresh, kind, "P1"), "over the ally": worth(fresh, kind, ally), "over the foe": worth(fresh, kind, foe)}
    kills = scene(FIVE)
    clear_hand(kills)
    give(kills, "P1", "sha", "sha")
    out["itself holding two 杀"] = {"tailwind over itself": worth(kills, "tailwind", "P1")}
    fresh._player("P1").hp = 3
    fresh._player(ally).hp = 3
    out["itself and the ally hurt"] = {"aqua ring over itself": worth(fresh, "aqua_ring", "P1"), "aqua ring over the ally": worth(fresh, "aqua_ring", ally)}
    # what stands already: an aura is not written over
    fresh.set_environment("spikes", foe, "P1", card_id=give(fresh, "AI2", "spikes")[0])
    fresh.set_environment("mist", foe, ally, card_id=give(fresh, "AI2", "mist")[0])
    out["a hazard over itself, a fog of the foe over the ally"] = {
        "safeguard over itself": worth(fresh, "safeguard", "P1"), "mist over itself": worth(fresh, "mist", "P1"),
        "tailwind over itself": worth(fresh, "tailwind", "P1"), "mist over the ally": worth(fresh, "mist", ally),
        "safeguard over the ally": worth(fresh, "safeguard", ally), "haze over the ally": worth(fresh, "haze", ally)}
    return out


def facts_what_the_tricks_are_worth() -> dict:
    engine = scene(FIVE)
    ally, foe = friends(engine)
    out = {"sides": sides(engine), "ally": ally, "foe": foe,
           "the reach of the computer": {seat: engine.distance("P1", seat) for seat in ("AI1", "AI2", "AI4", "AI3")}}
    clear_hand(engine)
    out["nothing to do"] = {"rapid spin": worth(engine, "rapid_spin"), "defog": worth(engine, "defog"),
                            "heal bell at the ally": worth(engine, "heal_bell", ally), "substitute": worth(engine, "substitute")}
    engine._player("P1").hp = 3
    out["hurt"] = {"substitute": worth(engine, "substitute")}
    engine._player("P1").hp = 2
    out["two vigour"] = {"substitute": worth(engine, "substitute")}
    engine._player("P1").hp = 4
    cards = {kind: give(engine, "AI2", kind)[0] for kind in ("spikes", "toxic_spikes", "haze", "safeguard", "mist", "sandstorm", "grassy_terrain")}

    def standing() -> list:
        return [list(item) for item in engine.environments_view()]

    # -- 高速旋转 and 除雾: a hazard over the computer, set by the foe
    engine.set_environment("spikes", foe, "P1", card_id=cards["spikes"])
    out["a hazard over itself"] = {"standing": standing(), "rapid spin": worth(engine, "rapid_spin"), "defog": worth(engine, "defog")}
    engine.set_environment("toxic_spikes", foe, "AI3", card_id=cards["toxic_spikes"])        # a foe within the reach of one
    out["... and a hazard over the foe within reach"] = {"defog": worth(engine, "defog")}
    engine.set_environment("mist", "AI3", "AI3", card_id=cards["mist"])                       # ... that a fog of its own protects
    out["... and a fog over that foe"] = {"defog": worth(engine, "defog")}
    engine.set_environment("sandstorm", foe)
    out["... under the storm of the foe"] = {"defog": worth(engine, "defog")}
    engine.set_environment("grassy_terrain", ally)
    out["... over the field of the ally"] = {"defog": worth(engine, "defog")}
    engine.set_environment("haze", "P1", "AI3", card_id=cards["haze"])                        # a fog that hurts its holder: nothing to take off
    out["... and a 黑雾 over that foe"] = {"defog": worth(engine, "defog")}
    engine.remove_environment("P1", "hazard")
    engine.remove_environment(None, "weather")
    out["the hazards over itself and the storm gone"] = {"standing": standing(), "rapid spin": worth(engine, "rapid_spin"),
                                                       "defog": worth(engine, "defog")}
    engine.set_environment("spikes", foe, ally, card_id=cards["spikes"])                       # beyond the reach: not 除雾's
    out["... a hazard over the ally out of reach"] = {"defog": worth(engine, "defog")}
    engine.remove_environment(None, "terrain")
    out["... the field of the ally gone"] = {"defog": worth(engine, "defog")}
    engine.remove_environment(ally, "hazard")

    # -- 治愈铃声: the hazard and the judgement area of a seat on the computer's side
    engine.remove_environment("AI3", "hazard")
    engine.remove_environment("AI3", "aura")
    engine.set_environment("spikes", foe, "P1", card_id=cards["spikes"])
    engine.set_environment("toxic_spikes", foe, ally, card_id=cards["toxic_spikes"])
    out["a hazard over itself and over the ally"] = {"standing": standing(), "heal bell over itself": worth(engine, "heal_bell", "P1"),
                                                 "heal bell at the ally": worth(engine, "heal_bell", ally)}
    into(engine, ally, (give(engine, "AI2", "indulgence")[0],))
    out["... and a 乐不思蜀 over the ally"] = {"heal bell at the ally": worth(engine, "heal_bell", ally)}
    engine.remove_environment(ally, "hazard")
    out["... the hazard over the ally gone"] = {"heal bell at the ally": worth(engine, "heal_bell", ally)}
    engine.set_environment("safeguard", ally, ally, card_id=cards["safeguard"])                 # an aura is not the bell's
    out["... and a guard over the ally"] = {"heal bell at the ally": worth(engine, "heal_bell", ally)}
    engine.set_environment("toxic_spikes", ally, foe, card_id=cards["toxic_spikes"])
    out["a hazard over the foe"] = {"heal bell at the foe": worth(engine, "heal_bell", foe)}
    return out


def facts_the_prompts() -> dict:
    def answers(engine, by: str, kind: str, options: tuple, context: dict | None = None) -> list:
        """What the computer answers a request made by hand, and why."""
        request = DecisionRequest(kind, by, "t", "", tuple(ChoiceOption(*option) for option in options),
                                  min_choices=1, max_choices=1, context=tuple((context or {}).items()))
        mine = engine.observation_for(by)
        answer, reason = ai._simple_option(mine, request, simple_beliefs(mine))
        return [answer, reason]

    def card(engine, kind: str) -> str:
        return next(item for item in engine.state.cards if engine._definition(item).kind_id == kind)

    engine = scene(FIVE)
    tao, sha = card(engine, "tao"), card(engine, "sha")
    ally, foe = friends(engine)
    equip(engine, foe, "qinggang_sword")          # what 过河拆桥 at the foe finds worth most, whatever the deal
    hurt = scene(FIVE)
    hurt._player("P1").hp = 3
    out = {
        "grassy, whole": answers(engine, "P1", "environment_grassy", [("pass", "不发动", "pass"), ("draw", "摸一张牌", "draw")]),
        "grassy, hurt": answers(hurt, "P1", "environment_grassy", [("pass", "不发动", "pass"), ("draw", "摸一张牌", "draw"),
                                                                    ("heal", "回复1点体力", "heal")]),
        "mist, a 桃 would leave": answers(engine, "P1", "environment_mist", [("cancel", "取消", "cancel"), ("pass", "不取消", "pass")],
                                          {"card_id": tao}),
        "mist, a 杀 would leave": answers(engine, "P1", "environment_mist", [("cancel", "取消", "cancel"), ("pass", "不取消", "pass")],
                                          {"card_id": sha}),
        "stealth rock, nothing worn to throw": answers(engine, "P1", "environment_stealth_rock", [("lose", "失去1点体力", "pass")]),
        "stealth rock, a bow to throw or a vigour": answers(engine, "P1", "environment_stealth_rock",
                                                            [("lose", "失去1点体力", "pass"), ("discard:a", "麒麟弓", "discard", "x")]),
        "safeguard, a 乐不思蜀": answers(engine, "P1", "environment_safeguard", [("clear", "弃置", "yes"), ("pass", "不发动", "pass")],
                                      {"card_id": "x", "kind": "indulgence"}),
        "safeguard, a 闪电 at four of four": answers(engine, "P1", "environment_safeguard", [("clear", "弃置", "yes"), ("pass", "不发动", "pass")],
                                                     {"card_id": "x", "kind": "lightning"}),
        "safeguard, a 闪电 at three of four": answers(hurt, "P1", "environment_safeguard", [("clear", "弃置", "yes"), ("pass", "不发动", "pass")],
                                                      {"card_id": "x", "kind": "lightning"}),
        "dismantle_area, no environment offered": answers(engine, "P1", "dismantle_area",
                                                          [("hand", "手牌", "hand"), ("equipment", "装备", "equipment")],
                                                          {"target_id": foe}),
    }
    out["seats"] = {"sides": sides(engine), "ally": ally, "foe": foe}
    clear_hand(engine)
    cards = {kind: give(engine, "AI2", kind)[0] for kind in ("spikes", "haze", "mist")}

    def area(by: str, target: str) -> list:
        return answers(engine, by, "dismantle_area", [("hand", "手牌", "hand"), ("environment", "移除一项局部环境", "environment")],
                       {"target_id": target})

    def which(by: str, target: str) -> list:
        return answers(engine, by, "dismantle_visible_card",
                       [(f"card:{cards['spikes']}", "撒菱", "card", cards["spikes"]), (f"card:{cards['haze']}", "黑雾", "card", cards["haze"])],
                       {"target_id": target})

    engine.set_environment("spikes", foe, ally, card_id=cards["spikes"])
    engine.set_environment("haze", foe, ally, card_id=cards["haze"])
    out["a hazard and a fog over the ally"] = {"the ally is asked its area": area(ally, ally), "the foe is asked the area of the ally": area(foe, ally),
                                               "the ally is asked which": which(ally, ally), "the foe is asked which": which(foe, ally)}
    engine.remove_environment(ally, "hazard")
    engine.remove_environment(ally, "aura")
    engine.set_environment("mist", foe, ally, card_id=cards["mist"])
    out["a fog that protects over the ally"] = {"the ally is asked its area": area(ally, ally), "the foe is asked the area of the ally": area(foe, ally)}
    engine.remove_environment(ally, "aura")
    engine.set_environment("spikes", ally, foe, card_id=cards["spikes"])
    engine.set_environment("haze", ally, foe, card_id=cards["haze"])
    out["a hazard and a fog over the foe"] = {"the foe is asked its area": area(foe, foe), "the ally is asked the area of the foe": area(ally, foe),
                                              "the foe is asked which": which(foe, foe), "the ally is asked which": which(ally, foe)}
    return out


def facts_the_prompts_of_the_new_cards() -> dict:
    """雪景, 水流环 and the blow of 高速旋转, as the engine asks a seat the computer plays and as it answers."""
    # -- 雪景: the computer's hand is above the fewest on the table (one card)
    engine = scene(FIVE)
    ally, foe = friends(engine)
    out = {"seats": {"ally": ally, "foe": foe, "sides": sides(engine)}}
    clear_hand(engine)
    engine.set_environment("snowscape", "P1")
    give(engine, "P1", "tao")
    weather = engine.environment_of(None, "weather")
    hands = {"AI1": ("sha", "tao"), "AI2": ("tao", "tao", "tao", "shan"), "AI3": ("sha", "shan", "sha", "shan"), "AI4": ("sha", "sha", "sha")}
    for seat, held in hands.items():
        give(engine, seat, *held)
    engine._player("AI3").hp = 1
    engine._player("AI4").hp = 2
    out["雪景"] = {}
    for seat in hands:
        before = [hp(engine, seat), len(engine._free_hand(seat))]
        said, issues = asked(engine, seat, engine._weather_at_the_end(weather, engine._player(seat)))
        out["雪景"][f"{seat}: {len(hands[seat])} cards, {before[0]} vigour"] = {
            "asked": said, "issues": issues, "then": [hp(engine, seat), len(engine._free_hand(seat))], "lines": texts(engine)[-2:]}

    # -- 水流环: wounded, two cards for a vigour
    engine = scene(FIVE)
    ally, foe = friends(engine)
    clear_hand(engine)
    # what a card is worth kept (``ai_cards.KEPT_WORTH``: a 杀 6, a 桃 10, the last 桃 20, the last 闪 19) beside a
    # vigour (``HEAL`` 26): two cards worth less together than a vigour are thrown, the last 桃 and the last 闪 are kept
    rings = {"AI1": ("sha", "shan"), "AI2": ("tao", "shan"), "AI3": ("sha",), "AI4": ("tao", "tao")}
    for seat, held in rings.items():
        give(engine, seat, *held)
        engine._player(seat).hp = 3
        engine.set_environment("aqua_ring", seat, seat)
    out["水流环"] = {}
    for seat in rings:
        before = [hp(engine, seat), len(engine._free_hand(seat))]
        aura = engine.environment_of(seat, "aura")
        said, issues = asked(engine, seat, engine._aqua_ring_at_the_end(aura, engine._player(seat)))
        out["水流环"][f"{seat}: {len(rings[seat])} cards"] = {
            "asked": said, "issues": issues, "then": [hp(engine, seat), len(engine._free_hand(seat))],
            "lines": [line for line in texts(engine) if "水流环" in line][-2:]}
    out["水流环"]["sides"] = sides(engine)

    # -- 高速旋转: whom the blow goes at, among the seats within the distance of one
    engine = scene(FIVE)
    ally, foe = friends(engine)
    clear_hand(engine)
    out["高速旋转"] = {"sides": sides(engine),
                   "reach": {seat: {other: engine.distance(seat, other) for other in ("P1", "AI1", "AI2", "AI3", "AI4") if other != seat}
                             for seat in ("AI1", ally)}}
    for seat in ("AI1", ally):
        spin = give(engine, seat, "rapid_spin")[0]
        said, issues = asked(engine, seat, engine._environment_spin(engine._player(seat), spin))
        out["高速旋转"][f"the blow of {seat}"] = {"asked": said, "issues": issues}
    return out


# -- the expected values: what ``python -m tests.test_environment_ai --facts`` printed (2026-12-23; again on 2026-12-24,
# the pool of the wild kingdom having grown by the pack L00: the seeded scenes seat their heroes otherwise, and the
# ally and the foe the beliefs read off them are other seats -- the values are the same, the names of 大地's ask
# and of the area 过河拆桥 takes are new; and again on 2027-01-03 for the user's new texts of the pack) -----------------
FACTS: dict[str, str] = {
    'the_prompts': r'{"a fog that protects over the ally":{"the ally is asked its area":["hand","first_legal_option"],"the foe is asked the area of the ally":["environment","the_aura_off_a_seat_against_it"]},"a hazard and a fog over the ally":{"the ally is asked its area":["environment","the_hazard_off_a_seat_on_the_side"],"the ally is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"],"the foe is asked the area of the ally":["hand","the_area_worth_most"],"the foe is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"]},"a hazard and a fog over the foe":{"the ally is asked the area of the foe":["hand","the_area_worth_most"],"the ally is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"],"the foe is asked its area":["environment","the_hazard_off_a_seat_on_the_side"],"the foe is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"]},"dismantle_area, no environment offered":["equipment","the_area_worth_most"],"grassy, hurt":["draw","a_card_not_seen"],"grassy, whole":["draw","a_card_not_seen"],"mist, a 杀 would leave":["cancel","a_card_worth_keeping"],"mist, a 桃 would leave":["cancel","a_card_worth_keeping"],"safeguard, a 乐不思蜀":["clear","the_delayed_trick_thrown_out"],"safeguard, a 闪电 at four of four":["pass","a_lightning_rarely_strikes"],"safeguard, a 闪电 at three of four":["clear","the_delayed_trick_thrown_out"],"seats":{"ally":"AI2","foe":"AI1","sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"stealth rock, a bow to throw or a vigour":["discard:a","the_equipment_worth_least_kept"],"stealth rock, nothing worn to throw":["lose","nothing_to_throw_away"]}',
    'the_prompts_of_the_new_cards': r'{"seats":{"ally":"AI2","foe":"AI1","sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"水流环":{"AI1: 2 cards":{"asked":[["AI1","environment_aqua_ring",[["pass","pass",null],["discard:card:spades_7_standard_2","discard","card:spades_7_standard_2"],["discard:card:hearts_2_standard_1","discard","card:hearts_2_standard_1"]],{},[["discard:card:spades_7_standard_2","discard:card:hearts_2_standard_1"],"two_cards_for_a_vigour"]]],"issues":[],"lines":["【水流环】置于张飞的光环槽（张飞放置，持续至目标放置后的下个普通回合结束）。","水流环：曹操弃置两张牌并回复1点体力。"],"then":[4,0]},"AI2: 2 cards":{"asked":[["AI2","environment_aqua_ring",[["pass","pass",null],["discard:card:hearts_3_standard_1","discard","card:hearts_3_standard_1"],["discard:card:hearts_2_standard_2","discard","card:hearts_2_standard_2"]],{},["pass","two_cards_are_worth_more_than_the_vigour"]]],"issues":[],"lines":["【水流环】置于张飞的光环槽（张飞放置，持续至目标放置后的下个普通回合结束）。","水流环：曹操弃置两张牌并回复1点体力。"],"then":[3,2]},"AI3: 1 cards":{"asked":[],"issues":[],"lines":["【水流环】置于张飞的光环槽（张飞放置，持续至目标放置后的下个普通回合结束）。","水流环：曹操弃置两张牌并回复1点体力。"],"then":[3,1]},"AI4: 2 cards":{"asked":[["AI4","environment_aqua_ring",[["pass","pass",null],["discard:card:hearts_4_standard_1","discard","card:hearts_4_standard_1"],["discard:card:hearts_6_standard_1","discard","card:hearts_6_standard_1"]],{},[["discard:card:hearts_4_standard_1","discard:card:hearts_6_standard_1"],"two_cards_for_a_vigour"]]],"issues":[],"lines":["水流环：曹操弃置两张牌并回复1点体力。","水流环：张飞弃置两张牌并回复1点体力。"],"then":[4,0]},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"雪景":{"AI1: 2 cards, 4 vigour":{"asked":[["AI1","environment_snow",[["adjust","discard",null],["lose","damage",null]],{"extra":1,"hand":2},["adjust","the_hand_is_worth_less_than_a_vigour"]],["AI1","environment_snow:cards",[["discard:card:spades_7_standard_2","discard","card:spades_7_standard_2"],["discard:card:hearts_4_standard_1","discard","card:hearts_4_standard_1"]],{},[["discard:card:spades_7_standard_2"],"the_cards_worth_least_kept"]]],"issues":[],"lines":["【雪景】置于全场的天气槽（预言鸟放置，持续至设置者放置后的下个普通回合结束）。","雪景：曹操调整手牌数变为全场最少，弃置【杀】。"],"then":[4,1]},"AI2: 4 cards, 4 vigour":{"asked":[["AI2","environment_snow",[["adjust","discard",null],["lose","damage",null]],{"extra":3,"hand":4},["lose","what_is_thrown_away_is_worth_more_than_a_vigour"]]],"issues":[],"lines":["雪景：刘备失去1点体力。","刘备失去1点体力（当前3）。"],"then":[3,4]},"AI3: 4 cards, 1 vigour":{"asked":[["AI3","environment_snow",[["adjust","discard",null],["lose","damage",null]],{"extra":3,"hand":4},["adjust","never_the_last_vigour"]],["AI3","environment_snow:cards",[["discard:card:spades_8_standard_1","discard","card:spades_8_standard_1"],["discard:card:hearts_2_standard_2","discard","card:hearts_2_standard_2"],["discard:card:spades_8_standard_2","discard","card:spades_8_standard_2"],["discard:card:hearts_K_standard_2","discard","card:hearts_K_standard_2"]],{},[["discard:card:spades_8_standard_1","discard:card:spades_8_standard_2","discard:card:hearts_2_standard_2"],"the_cards_worth_least_kept"]]],"issues":[],"lines":["刘备失去1点体力（当前3）。","雪景：关羽调整手牌数变为全场最少，弃置【杀】、【闪】、【杀】。"],"then":[1,1]},"AI4: 3 cards, 2 vigour":{"asked":[["AI4","environment_snow",[["adjust","discard",null],["lose","damage",null]],{"extra":2,"hand":3},["adjust","the_hand_is_worth_less_than_a_vigour"]],["AI4","environment_snow:cards",[["discard:card:spades_9_standard_1","discard","card:spades_9_standard_1"],["discard:card:spades_9_standard_2","discard","card:spades_9_standard_2"],["discard:card:spades_10_standard_1","discard","card:spades_10_standard_1"]],{},[["discard:card:spades_10_standard_1","discard:card:spades_9_standard_1"],"the_cards_worth_least_kept"]]],"issues":[],"lines":["雪景：关羽调整手牌数变为全场最少，弃置【杀】、【闪】、【杀】。","雪景：张飞调整手牌数变为全场最少，弃置【杀】、【杀】。"],"then":[2,1]}},"高速旋转":{"reach":{"AI1":{"AI2":1,"AI3":2,"AI4":2,"P1":1},"AI2":{"AI1":1,"AI3":2,"AI4":1,"P1":2}},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0},"the blow of AI1":{"asked":[["AI1","environment_spin",[["pass","pass",null],["target:AI2","target","AI2"],["target:P1","target","P1"]],{},["target:AI2","the_seat_within_reach"]]],"issues":[]},"the blow of AI2":{"asked":[["AI2","environment_spin",[["pass","pass",null],["target:AI1","target","AI1"],["target:AI4","target","AI4"]],{},["pass","nobody_to_hurt"]]],"issues":[]}}}',
    'what_a_hazard_and_an_aura_are_worth': r'{"... four held":{"toxic_spikes":["cards",69]},"... three worn":{"stealth_rock":["cards",74],"toxic_spikes":["cards",69]},"a hazard over itself, a fog of the foe over the ally":{"haze over the ally":["cards",-10],"mist over itself":["cards",30],"mist over the ally":null,"safeguard over itself":["cards",25],"safeguard over the ally":["cards",-10],"tailwind over itself":["cards",20]},"ally":"AI2","aqua_ring":{"over itself":["cards",14],"over the ally":["cards",14],"over the foe":["cards",-10]},"foe":"AI1","haze":{"over itself":["cards",-10],"over the ally":["cards",-10],"over the foe":["cards",63]},"itself and the ally hurt":{"aqua ring over itself":["cards",36],"aqua ring over the ally":["cards",36]},"itself holding two 杀":{"tailwind over itself":["cards",36]},"light_screen":{"over itself":["cards",25],"over the ally":["cards",25],"over the foe":["cards",-10]},"mist":{"over itself":["cards",30],"over the ally":["cards",30],"over the foe":["cards",-10]},"reflect":{"over itself":["cards",25],"over the ally":["cards",25],"over the foe":["cards",-10]},"safeguard":{"over itself":["cards",25],"over the ally":["cards",25],"over the foe":["cards",-10]},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0},"spikes":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",73]},"stealth_rock":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",-10]},"sticky_web":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",63]},"tailwind":{"over itself":["cards",20],"over the ally":["cards",20],"over the foe":["cards",-10]},"the foe wears a sword, holds three, has three vigour":{"spikes":["cards",34],"stealth_rock":["cards",-10],"sticky_web":["cards",54],"toxic_spikes":["cards",69]},"toxic_spikes":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",53]}}',
    'what_a_weather_and_a_terrain_are_worth': r'{"a storm":{"every seat at four":["cards",14],"the computer the strongest":["cards",-10]},"a storm of an ally stands":{"rain over it":["cards",-10],"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"a terrain of a foe stands":{"grassy over it":["cards",20]},"electric_terrain":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",16],"whole, the others two cards each":["cards",16]},"grassy_terrain":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",45],"whole, the others two cards each":["cards",20]},"misty_terrain":{"hurt, three cards, the others one":["cards",30],"one vigour, the others four":["cards",30],"whole, the others two cards each":["cards",30]},"psychic_terrain":{"hurt, three cards, the others one":["cards",25],"one vigour, the others four":["cards",25],"whole, the others two cards each":["cards",25]},"rain_dance":{"hurt, three cards, the others one":["cards",26],"one vigour, the others four":["cards",26],"whole, the others two cards each":["cards",26]},"sandstorm":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",45],"whole, the others two cards each":["cards",14]},"snowscape":{"hurt, three cards, the others one":["cards",-10],"one vigour, the others four":["cards",42],"whole, the others two cards each":["cards",42]},"sunny_day":{"hurt, three cards, the others one":["cards",32],"one vigour, the others four":["cards",32],"whole, the others two cards each":["cards",32]},"the snow by the hand":{"five cards, the others four":["cards",-10],"one card, the others four":["cards",42],"three cards, the others four":["cards",42]},"the sun over a seat in armour":{"sunny day":["cards",58]}}',
    'what_the_tricks_are_worth': r'{"... a hazard over the ally out of reach":{"defog":["cards",-10]},"... and a fog over that foe":{"defog":["cards",45]},"... and a guard over the ally":{"heal bell at the ally":["cards",40]},"... and a hazard over the foe within reach":{"defog":["cards",15]},"... and a 乐不思蜀 over the ally":{"heal bell at the ally":["cards",90]},"... and a 黑雾 over that foe":{"defog":["cards",35]},"... over the field of the ally":{"defog":["cards",65]},"... the field of the ally gone":{"defog":["cards",-10]},"... the hazard over the ally gone":{"heal bell at the ally":["cards",40]},"... under the storm of the foe":{"defog":["cards",90]},"a hazard over itself":{"defog":["cards",45],"rapid spin":["cards",86],"standing":[["P1.hazard","spikes","card:spades_6_C01_1","AI1","P1",2]]},"a hazard over itself and over the ally":{"heal bell at the ally":["cards",50],"heal bell over itself":["cards",50],"standing":[["AI2.hazard","toxic_spikes","card:spades_8_C01_1","AI1","AI2",2],["P1.hazard","spikes","card:spades_6_C01_1","AI1","P1",2]]},"a hazard over the foe":{"heal bell at the foe":["cards",-10]},"ally":"AI2","foe":"AI1","hurt":{"substitute":["cards",36]},"nothing to do":{"defog":null,"heal bell at the ally":null,"rapid spin":null,"substitute":["cards",44]},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0},"the hazards over itself and the storm gone":{"defog":["cards",-10],"rapid spin":null,"standing":[["terrain","grassy_terrain",null,"AI2",null,1],["AI3.hazard","toxic_spikes","card:spades_8_C01_1","AI1","AI3",2],["AI3.aura","haze","card:spades_J_C01_1","P1","AI3",1]]},"the reach of the computer":{"AI1":1,"AI2":2,"AI3":1,"AI4":2},"two vigour":{"substitute":["cards",-10]}}',
}


def facts() -> dict[str, str]:
    return {name[6:]: json.dumps(read(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            for name, read in sorted(globals().items()) if name.startswith("facts_")}


class EnvironmentAiTests(unittest.TestCase):
    def read(self, name: str) -> None:
        """What the computer says now of ``name`` is what it said when the pack was written."""
        self.maxDiff = None
        self.assertEqual(json.loads(facts()[name]), json.loads(FACTS[name]))

    def test_what_a_weather_and_a_terrain_are_worth(self) -> None:
        self.read("what_a_weather_and_a_terrain_are_worth")

    def test_what_a_hazard_and_an_aura_are_worth(self) -> None:
        self.read("what_a_hazard_and_an_aura_are_worth")

    def test_what_the_tricks_are_worth(self) -> None:
        self.read("what_the_tricks_are_worth")

    def test_how_the_prompts_are_answered(self) -> None:
        self.read("the_prompts")

    def test_how_the_prompts_of_the_new_cards_are_answered(self) -> None:
        self.read("the_prompts_of_the_new_cards")


if __name__ == "__main__":
    if "--facts" in sys.argv:
        for fact, value in facts().items():
            print(f'    "{fact}": {json.dumps(value, ensure_ascii=False)},')
    else:
        unittest.main()

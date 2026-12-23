"""What the computer thinks of the environments (the pack 万象天境; ``engine/ai_environment.py``): what it is worth to set
one, and how the prompts of the environments are answered.

The values are what a probe printed in these scenes (``python -m tests.test_environment_ai --facts``).  What is pinned is
that each rule moves the value the way it says -- a hazard is worth a blow at the seat it is set on and nothing at a seat on
the computer's own side, a protecting aura the other way round, a weather is not written over one of its own side's --,
never that the numbers are the best there are: whether the computer plays better is the arena's to say, and no league was
run for this module yet (``docs/CHANGELOG.md``).  A game without the pack never asks anything here: both corpora are what
they were, which ``tests/test_corpus.py`` says.
"""

from __future__ import annotations

import json
import sys
import unittest

from pokeshark.engine import ai
from pokeshark.engine.actions import ChoiceOption, DecisionRequest
from pokeshark.engine.ai_beliefs import _team_probability, simple_beliefs
from pokeshark.engine.ai_cards import DECLINED, _own
from pokeshark.engine.ai_environment import environment_taken_first
from pokeshark.engine.ai_view import _visible_definition
from pokeshark.engine.environment import ENVIRONMENT_KINDS
from pokeshark.table import Table, TableSetup

from tests.skill_case import Router, SkillCase, clear_hand, drive, equip, finish_turn, give, hp, kinds, play, texts, zone
from tests.test_environment import FIVE, scene, vitals

WEATHER = ("sunny_day", "rain_dance", "sandstorm", "snowscape")
TERRAIN = ("electric_terrain", "grassy_terrain", "psychic_terrain", "misty_terrain")
HAZARDS = ("spikes", "stealth_rock", "toxic_spikes", "sticky_web")
AURAS = ("haze", "mist", "safeguard", "heal_bell")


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
    return out


def friends(engine, viewer: str = "P1") -> tuple[str, str]:
    """The first other seat on the viewer's side and the first against it, by the computer's simple beliefs."""
    who = sides(engine, viewer)
    return (next(seat for seat, with_me in who.items() if with_me >= 0.5),
            next(seat for seat, with_me in who.items() if with_me < 0.5))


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
    for kind in AURAS:
        out[kind] = {"over itself": worth(engine, kind, "P1"), "over the ally": worth(engine, kind, ally), "over the foe": worth(engine, kind, foe)}
    engine.set_environment("spikes", foe, "P1", card_id=give(engine, "AI2", "spikes")[0])
    out["a hazard over itself"] = {"heal bell over itself": worth(engine, "heal_bell", "P1"), "safeguard over itself": worth(engine, "safeguard", "P1"),
                                   "mist over itself": worth(engine, "mist", "P1")}
    engine.set_environment("mist", foe, ally, card_id=give(engine, "AI2", "mist")[0])
    out["a fog over the ally"] = {"heal bell over the ally": worth(engine, "heal_bell", ally), "mist over the ally": worth(engine, "mist", ally),
                                  "haze over the ally": worth(engine, "haze", ally)}
    return out


def facts_what_taking_them_off_is_worth() -> dict:
    engine = scene(FIVE)
    ally, foe = friends(engine)
    out = {"sides": sides(engine), "ally": ally, "foe": foe}
    clear_hand(engine)
    out["nothing to clear"] = {"rapid spin": worth(engine, "rapid_spin"), "defog, the terrain": worth(engine, "defog"),
                               "defog at the foe": worth(engine, "defog", foe)}
    engine.set_environment("spikes", foe, "P1", card_id=give(engine, "AI2", "spikes")[0])
    out["a hazard over itself"] = {"rapid spin": worth(engine, "rapid_spin")}
    engine.set_environment("haze", "P1", foe, card_id=give(engine, "AI2", "haze")[0])
    engine.set_environment("safeguard", foe, ally, card_id=give(engine, "AI2", "safeguard")[0])
    out["a fog over the foe, a guard over the ally"] = {"defog at the foe": worth(engine, "defog", foe), "defog at the ally": worth(engine, "defog", ally),
                                                       "defog with no terrain": worth(engine, "defog")}
    engine.set_environment("electric_terrain", foe)
    out["a terrain of the foe"] = {"defog the terrain": worth(engine, "defog")}
    engine.remove_environment(None, "terrain")
    engine.set_environment("grassy_terrain", ally)
    out["a terrain of the ally"] = {"defog the terrain": worth(engine, "defog")}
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
        "sunny": answers(engine, "P1", "environment_sunny",
                         [("discard:a", "弃置", "discard", tao), ("discard:b", "弃置", "discard", sha), ("pass", "不弃置", "pass")]),
        "sunny, nothing to throw": answers(engine, "P1", "environment_sunny", [("pass", "不弃置", "pass")]),
        "grassy, whole": answers(engine, "P1", "environment_grassy", [("pass", "不发动", "pass"), ("draw", "摸一张牌", "draw")]),
        "grassy, hurt": answers(hurt, "P1", "environment_grassy", [("pass", "不发动", "pass"), ("draw", "摸一张牌", "draw"),
                                                                    ("heal", "回复1点体力", "heal")]),
        "toxic": answers(engine, "P1", "environment_toxic", [("discard:a", "弃置", "discard", tao), ("discard:b", "弃置", "discard", sha)]),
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
        "sunny, 大地 offered": answers(engine, "P1", "environment_sunny",
                                      [("pass", "不弃置", "pass"), ("discard:a", "弃置", "discard", tao),
                                       ("dadi", "不弃置手牌，回复1点体力（固拉多的大地）", "heal")]),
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


# -- the expected values: what ``python -m tests.test_environment_ai --facts`` printed (2026-12-23; again on 2026-12-24,
# the pool of the wild kingdom having grown by the pack L00: the seeded scenes seat their heroes otherwise, and the
# ally and the foe the beliefs read off them are other seats -- the values are the same, the names of 大地's ask
# and of the area 过河拆桥 takes are new) ----------------------------------------------------------------------------------
FACTS: dict[str, str] = {
    'the_prompts': r'{"a fog that protects over the ally":{"the ally is asked its area":["hand","first_legal_option"],"the foe is asked the area of the ally":["environment","the_aura_off_a_seat_against_it"]},"a hazard and a fog over the ally":{"the ally is asked its area":["environment","the_hazard_off_a_seat_on_the_side"],"the ally is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"],"the foe is asked the area of the ally":["hand","the_area_worth_most"],"the foe is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"]},"a hazard and a fog over the foe":{"the ally is asked the area of the foe":["hand","the_area_worth_most"],"the ally is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"],"the foe is asked its area":["environment","the_hazard_off_a_seat_on_the_side"],"the foe is asked which":["card:card:spades_6_C01_1","the_environment_worth_taking_first"]},"dismantle_area, no environment offered":["equipment","the_area_worth_most"],"grassy, hurt":["draw","a_card_not_seen"],"grassy, whole":["draw","a_card_not_seen"],"mist, a 杀 would leave":["cancel","a_card_worth_keeping"],"mist, a 桃 would leave":["cancel","a_card_worth_keeping"],"safeguard, a 乐不思蜀":["clear","the_delayed_trick_thrown_out"],"safeguard, a 闪电 at four of four":["pass","a_lightning_rarely_strikes"],"safeguard, a 闪电 at three of four":["clear","the_delayed_trick_thrown_out"],"seats":{"ally":"AI2","foe":"AI1","sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"stealth rock, a bow to throw or a vigour":["discard:a","the_equipment_worth_least_kept"],"stealth rock, nothing worn to throw":["lose","nothing_to_throw_away"],"sunny":["discard:b","the_card_worth_least_kept"],"sunny, nothing to throw":["pass","nothing_to_throw_away"],"sunny, 大地 offered":["dadi","the_vigour_for_no_card"],"toxic":["discard:b","the_card_worth_least_kept"]}',
    'what_a_hazard_and_an_aura_are_worth': r'{"... four held":{"toxic_spikes":["cards",64]},"... three worn":{"stealth_rock":["cards",74],"toxic_spikes":["cards",64]},"a fog over the ally":{"haze over the ally":["cards",-10],"heal bell over the ally":["cards",-10],"mist over the ally":null},"a hazard over itself":{"heal bell over itself":["cards",60],"mist over itself":["cards",30],"safeguard over itself":["cards",25]},"ally":"AI2","foe":"AI1","haze":{"over itself":["cards",-10],"over the ally":["cards",-10],"over the foe":["cards",54]},"heal_bell":{"over itself":["cards",15],"over the ally":["cards",15],"over the foe":["cards",-10]},"mist":{"over itself":["cards",30],"over the ally":["cards",30],"over the foe":["cards",-10]},"safeguard":{"over itself":["cards",25],"over the ally":["cards",25],"over the foe":["cards",-10]},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0},"spikes":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",73]},"stealth_rock":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",-10]},"sticky_web":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",63]},"the foe wears a sword, holds three, has three vigour":{"spikes":["cards",34],"stealth_rock":["cards",-10],"sticky_web":["cards",54],"toxic_spikes":["cards",64]},"toxic_spikes":{"at the ally":["cards",-10],"at the foe, nothing worn or held":["cards",48]}}',
    'what_a_weather_and_a_terrain_are_worth': r'{"a storm of an ally stands":{"rain over it":["cards",-10],"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}},"a terrain of a foe stands":{"grassy over it":["cards",20]},"electric_terrain":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",16],"whole, the others two cards each":["cards",16]},"grassy_terrain":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",45],"whole, the others two cards each":["cards",20]},"misty_terrain":{"hurt, three cards, the others one":["cards",30],"one vigour, the others four":["cards",30],"whole, the others two cards each":["cards",30]},"psychic_terrain":{"hurt, three cards, the others one":["cards",25],"one vigour, the others four":["cards",25],"whole, the others two cards each":["cards",25]},"rain_dance":{"hurt, three cards, the others one":["cards",10],"one vigour, the others four":["cards",55],"whole, the others two cards each":["cards",55]},"sandstorm":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",45],"whole, the others two cards each":["cards",14]},"snowscape":{"hurt, three cards, the others one":["cards",55],"one vigour, the others four":["cards",55],"whole, the others two cards each":["cards",12]},"sunny_day":{"hurt, three cards, the others one":["cards",45],"one vigour, the others four":["cards",14],"whole, the others two cards each":["cards",14]}}',
    'what_taking_them_off_is_worth': r'{"a fog over the foe, a guard over the ally":{"defog at the ally":["cards",-10],"defog at the foe":["cards",35],"defog with no terrain":null},"a hazard over itself":{"rapid spin":["cards",70]},"a terrain of the ally":{"defog the terrain":["cards",-10]},"a terrain of the foe":{"defog the terrain":["cards",45]},"ally":"AI2","foe":"AI1","nothing to clear":{"defog at the foe":null,"defog, the terrain":null,"rapid spin":null},"sides":{"AI1":0,"AI2":1.0,"AI3":0,"AI4":0}}',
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

    def test_what_taking_them_off_is_worth(self) -> None:
        self.read("what_taking_them_off_is_worth")

    def test_how_the_prompts_are_answered(self) -> None:
        self.read("the_prompts")


if __name__ == "__main__":
    if "--facts" in sys.argv:
        for fact, value in facts().items():
            print(f'    "{fact}": {json.dumps(value, ensure_ascii=False)},')
    else:
        unittest.main()

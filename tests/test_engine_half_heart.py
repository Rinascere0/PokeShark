"""The opening choice of the draft's 半心 (v0.8.3, its rule 1.3): a hero that carries one chooses -- one armour,
or one more of vigour上限 -- before the first turn, and the choice is gone once made.  What the computer answers
here is its own rule (``ai_answers``): the armour, whatever the difficulty.  What a hero without the 半心 is
asked: nothing -- no game of today's tables that seats none sees a line of it."""

from __future__ import annotations

import unittest

from pokeshark.data.heroes import HERO_BY_ID, SKILLS, STANDARD_HEROES, WILD_HEROES
from pokeshark.table import Table, TableSetup
from tests.scripted_player import ScriptedPlayer

HALF_HEART_SEED = 20261223          # duel: kartana (P1) and kingdra (AI1), only P1 carries the 半心
PLAIN_SEED = 20261268               # duel: excadrill and chandelure -- the 半心 sits at the AI seat (2026-12-24: the
                                    # pool of the wild kingdom grew by the thirteen legends, and seed 20261224, which
                                    # dealt 美洛耶塔, deals 轮滑士 now; this one keeps its armour past the first stop)
NO_HALF_HEART_SEED = 20261222       # duel: excadrill and accelgor, neither carries one (20261223 until 2026-12-24)

ARMOUR = "armor"
MAX_HP = "max_hp"


def opening(hero: str, seed: int) -> tuple[Table, ScriptedPlayer]:
    """A duel laid out and started: the table stands wherever its opening asks stop it."""
    table = Table(TableSetup(mode="duel", seed=seed, hero=hero, hero_pool="wild"))
    table.start()
    return table, ScriptedPlayer(seed=seed)


def the_half_heart_ask(table: Table):
    """The opening's ask, where the stop is one: the kind, the title, the two options."""
    request = table.pending
    assert request is not None and request.kind == "prompt", f"the opening stops at {request and request.kind}"
    assert request.title == "半心", request.title
    return request


class HalfHeartOpeningTests(unittest.TestCase):
    def test_the_person_is_asked_once_and_the_armour_route_lands(self) -> None:
        table, player = opening("kartana", HALF_HEART_SEED)
        request = the_half_heart_ask(table)
        self.assertEqual(request.seat, "P1")
        self.assertEqual([(o["id"], o["label"], o["category"]) for o in request.options],
                         [(ARMOUR, "获得1点护甲", "yes"), (MAX_HP, "增加1点体力上限", "yes")])
        self.assertEqual(request.min_choices, 1)
        self.assertEqual(request.max_choices, 1)
        table.step(request.id, {"type": "choice", "ids": [ARMOUR]})
        p1 = table._engine._player("P1")
        self.assertEqual((p1.hp, p1.max_hp, p1.armour), (3, 3, 1))
        self.assertEqual(p1.flags.get("half_heart_choice"), ARMOUR)
        self.assertIn("半心：纸御剑 获得1点护甲（护甲 1）。", [e.text for e in table._engine.logs])
        # the ask is gone: the game goes on and never asks it again
        seen = []
        while table.pending is not None:
            request = table.pending
            seen.append(request.kind)
            table.step(request.id, player.decide(request, table.view(request.seat) if request.seat else None))
        self.assertEqual([e.text for e in table._engine.logs if e.text.startswith("半心")],
                         ["半心：纸御剑 获得1点护甲（护甲 1）。"], "the opening asked once and settled once")
        self.assertTrue(table.pending is None and seen, "the game went on past the opening")

    def test_the_max_hp_route_starts_the_hero_already_hurt(self) -> None:
        table, player = opening("kartana", HALF_HEART_SEED)
        request = the_half_heart_ask(table)
        table.step(request.id, {"type": "choice", "ids": [MAX_HP]})
        p1 = table._engine._player("P1")
        self.assertEqual((p1.hp, p1.max_hp, p1.armour), (3, 4, 0), "the dealt vigour stays: an already-hurt hero")
        self.assertEqual(p1.flags.get("half_heart_choice"), MAX_HP)
        self.assertIn("半心：纸御剑 增加1点体力上限（体力 3/4）。", [e.text for e in table._engine.logs])

    def test_the_computer_takes_the_armour(self) -> None:
        # the computer's asks are answered inside the engine (the table stops for the person's seat alone):
        # the opening's own stop here is P1's play, with the computer's seat already settled behind it
        table, player = opening("excadrill", PLAIN_SEED)
        while table.pending is not None:
            request = table.pending
            if request.kind == "prompt" and request.title == "半心":
                self.fail("the person was asked a 半心 the hero does not carry")
            table.step(request.id, player.decide(request, table.view(request.seat) if request.seat else None))
            break
        ai1 = table._engine._player("AI1")
        self.assertEqual(ai1.hero_id, "chandelure")
        self.assertEqual((ai1.hp, ai1.max_hp, ai1.armour), (3, 3, 1))
        self.assertEqual(ai1.flags.get("half_heart_choice"), ARMOUR)
        self.assertEqual(table._engine._player("P1").flags.get("half_heart_choice"), None)

    def test_a_table_that_seats_no_half_heart_is_never_asked(self) -> None:
        table, player = opening("excadrill", NO_HALF_HEART_SEED)
        seen = []
        while table.pending is not None:
            request = table.pending
            seen.append((request.kind, getattr(request, "title", "")))
            table.step(request.id, player.decide(request, table.view(request.seat) if request.seat else None))
        self.assertNotIn(("prompt", "半心"), seen)
        self.assertEqual([e.text for e in table._engine.logs if "半心" in e.text], [])
        for seat in ("P1", "AI1"):
            p = table._engine._player(seat)
            self.assertIsNone(p.flags.get("half_heart_choice"))

    def test_a_recorded_game_replays_through_the_same_ask(self) -> None:
        table, player = opening("kartana", HALF_HEART_SEED)
        request = the_half_heart_ask(table)
        table.step(request.id, {"type": "choice", "ids": [MAX_HP]})
        while table.pending is not None:
            r = table.pending
            table.step(r.id, player.decide(r, table.view(r.seat) if r.seat else None))
        again = Table.replay(table.record)
        while again.pending is not None:
            r = again.pending
            again.step(r.id, player.decide(r, again.view(r.seat) if r.seat else None))
        self.assertEqual(table.result.outcome, again.result.outcome)
        self.assertEqual(table._engine._player("P1").flags.get("half_heart_choice"),
                         again._engine._player("P1").flags.get("half_heart_choice"))


class TheDataTests(unittest.TestCase):
    """What the tables hold: the draft's eleven, no other; a region for every hero of the wild kingdom and none
    for the standard ones; the rat renamed."""

    def test_the_eleven_of_the_draft_and_no_other(self) -> None:
        self.assertEqual(sorted(h.name for h in WILD_HEROES if h.half_heart),
                         sorted(["水晶灯火灵", "皮可西", "洛托姆", "波克基斯", "玛狃拉", "宝石海星",
                                 "烈箭隼", "沙奈朵", "百变怪", "纸御剑", "美洛耶塔"]))
        self.assertEqual([h.name for h in STANDARD_HEROES if h.half_heart], [])
        for hero in WILD_HEROES:
            if hero.half_heart:
                self.assertEqual(hero.base_hp, 3, hero.name)

    def test_every_hero_of_the_wild_kingdom_has_a_region_and_the_standard_ones_have_none(self) -> None:
        from pokeshark.data.heroes import Region
        self.assertEqual({hero.region for hero in WILD_HEROES}, set(Region))
        self.assertTrue(all(hero.region is not None for hero in WILD_HEROES))
        self.assertTrue(all(hero.region is None for hero in STANDARD_HEROES))

    def test_the_regions_the_draft_gives(self) -> None:
        for hero_id, region in (("kartana", "阿罗拉"), ("mew", "关都"), ("pachirisu", "卡洛斯"),
                                ("mudsdale", "阿罗拉"), ("excadrill", "合众"), ("shaymin", "神奥"),
                                ("blaziken", "丰缘"), ("keldeo", "合众")):
            self.assertEqual(HERO_BY_ID[hero_id].region.value, region, hero_id)

    def test_the_rat_is_the_dedenne_now(self) -> None:
        hero = HERO_BY_ID["pachirisu"]
        self.assertEqual((hero.name, hero.region.value, hero.armour, hero.base_hp), ("咚咚鼠", "卡洛斯", 0, 4))
        self.assertEqual([skill.name for skill in SKILLS if skill.hero_id == "pachirisu"],
                         ["颊囊"], "the id and the skill stay what they were")


if __name__ == "__main__":
    unittest.main()

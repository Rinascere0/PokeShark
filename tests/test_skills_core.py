"""The framework the skills of the wild kingdom are written with, tried through what it does for any skill: what the
engine keeps for them (skills had, gained and lost; how often one was used; what is true of a hero and until when;
states; piles over a card; a card marked 切裂), how a turn can be turned over, added and cut short, that a skill
does not hear of what it does itself, what happens as the game begins, and how a skill asks.

The skills of one hero are in ``tests/test_skill_<hero>.py``; ``docs/SKILLS.md`` says how a skill is written.
"""
from __future__ import annotations

import unittest

from pokeshark.data.marks import PILES, STATES
from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.state import GamePhase, Visibility, ZoneKind

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, asked, drive, option


class SkillsHadTests(SkillCase):
    def test_a_gained_skill_is_the_heros_and_an_active_one_is_a_button_at_once(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.assertEqual(engine.skills_of("P1"), ("jianxiong", "hujia"))
        mark = len(self.texts(engine))
        engine.gain("P1", "zhencang")
        self.assertEqual(engine.skills_of("P1"), ("jianxiong", "hujia", "zhencang"))
        self.told(engine, mark, "曹操获得【珍藏】")
        engine.gain("P1", "zashua")
        self.assertIn("skill:zashua:AI1", self.action_ids(engine))

    def test_a_skill_is_lost_and_may_be_gained_again(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.gain("P1", "zhencang")
        mark = len(self.texts(engine))
        engine.lose("P1", "jianxiong")              # one of the standard heroes': the engine's own, named as the data names it
        self.assertEqual(engine.skills_of("P1"), ("hujia", "zhencang"))
        engine.lose("P1", "zhencang")
        self.assertEqual(engine.skills_of("P1"), ("hujia",))
        self.told(engine, mark, "曹操失去【奸雄】", "曹操失去【珍藏】")
        engine.gain("P1", "zhencang")
        self.assertEqual(engine.skills_of("P1"), ("hujia", "zhencang"))

    def test_losing_what_is_not_had_says_nothing(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        mark = len(self.texts(engine))
        engine.lose("P1", "zhencang")
        self.assertEqual(engine.skills_of("P1"), ("jianxiong", "hujia"))
        self.assertEqual(self.lines(engine, mark), [])
        self.assertNotIn("skills", engine._player("P1").flags)

    def test_a_skill_gained_until_the_turn_ends_is_gone_when_it_does(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        engine.gain("P1", "qingshen", until=("turn", engine.state.turn_number))
        self.assertIn("qingshen", engine.skills_of("P1"))
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router(default=PASS))
        self.assertNotIn("qingshen", engine.skills_of("P1"))
        self.told(engine, mark, "曹操不再拥有【轻身】")

    def test_the_standard_heros_skills_cannot_be_gained(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        with self.assertRaises(ValueError):
            engine.gain("P1", "jianxiong")


class HowOftenTests(SkillCase):
    def test_a_use_counts_in_the_game_the_turn_and_the_play_phase(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.count_use("P1", "xuqi", "turn", "play")
        self.assertEqual(engine.times_used("P1", "xuqi", "game"), 1)
        self.assertEqual(engine.times_used("P1", "xuqi", "turn"), 1)
        self.assertEqual(engine.times_used("P1", "xuqi", "play"), 1)
        engine._play_serial += 1                     # the play phase is over
        self.assertEqual(engine.times_used("P1", "xuqi", "play"), 0)
        self.assertEqual(engine.times_used("P1", "xuqi", "turn"), 1)
        engine.state.turn_number += 1                # the turn is over
        self.assertEqual(engine.times_used("P1", "xuqi", "turn"), 0)
        self.assertEqual(engine.times_used("P1", "xuqi", "game"), 1)
        self.assertEqual(engine.times_used("AI1", "xuqi", "game"), 0)

    def test_a_limited_skill_is_once_in_a_game_until_it_is_reset(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        limited = SKILLS["dahan"]
        self.assertEqual(engine.scope_of(limited), "game")
        self.assertEqual(engine.scope_of(SKILLS["zashua"]), "")
        self.assertFalse(engine.spent("P1", "dahan"))
        self.assertTrue(engine.may_use("P1", limited))
        engine.count_use("P1", "dahan", "game")
        self.assertTrue(engine.spent("P1", "dahan"))
        self.assertFalse(engine.may_use("P1", limited))
        mark = len(self.texts(engine))
        engine.reset_use("P1", "dahan")
        self.assertFalse(engine.spent("P1", "dahan"))
        self.told(engine, mark, "曹操重置大喊")


class WhatIsTrueOfAHeroTests(SkillCase):
    def test_what_is_kept_until_the_turn_ends_is_kept_no_longer_then(self) -> None:
        engine = self.scene(("caocao", "guanyu"))        # a hero that gained and lost no skill: there is nothing of skills to expire
        self.clear_hand(engine, "P1", "AI1")
        engine.set_flag("P1", "kept", 3)
        engine.set_flag("P1", "for_now", True, until="turn")
        self.assertEqual(engine.flag("P1", "kept"), 3)
        self.assertTrue(engine.flag("P1", "for_now"))
        self.assertEqual(engine.flag("P1", "never_set", "none"), "none")
        engine.set_flag("P1", "kept", None)              # nothing: it is no longer kept
        self.assertIsNone(engine.flag("P1", "kept"))
        self.finish_turn(engine, Router(default=PASS))
        self.assertIsNone(engine.flag("P1", "for_now"))
        self.assertEqual(engine._player("P1").flags, {})

    def test_a_state_is_shown_and_unshown_and_has_to_be_one_the_data_knows(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.set_state("P1", "wish", True)
        self.assertTrue(engine.in_state("P1", "wish"))
        self.assertEqual(engine._player("P1").flags, {"states": ["wish"]})
        engine.set_state("P1", "wish", False)
        self.assertFalse(engine.in_state("P1", "wish"))
        self.assertEqual(engine._player("P1").flags, {})
        self.assertIn("wish", STATES)
        with self.assertRaises(ValueError):
            engine.set_state("P1", "nowhere")


class TheTurnTests(SkillCase):
    def test_a_card_turned_over_skips_its_next_turn(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        mark = len(self.texts(engine))
        engine.turn_over("P1")
        self.assertTrue(engine.is_turned_over("P1"))
        self.told(engine, mark, "曹操的武将牌翻面")
        self.finish_turn(engine, Router(default=PASS))
        self.assertFalse(engine.is_turned_over("P1"))
        self.assertEqual((engine.state.current_player_id, engine.state.turn_number), ("P1", 6))
        lines = self.lines(engine, mark)
        self.assertEqual([line for line in lines if "回合开始" in line], ["关羽的回合开始。", "关羽的回合开始。", "曹操的回合开始。"])
        self.assertIn("曹操的武将牌翻回正面，跳过这个回合。", lines)

    def test_an_extra_turn_comes_right_after_the_heros_own(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        engine.extra_turn("P1")
        self.assertEqual(engine._extra_turns, ["P1"])
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router(default=PASS))
        self.assertEqual(engine._extra_turns, [])
        self.assertEqual((engine.state.current_player_id, engine.state.turn_number), ("P1", 4))
        self.told(engine, mark, "曹操的回合结束", "曹操的回合开始", "曹操摸了2张牌")
        self.assertNotIn("关羽", "".join(self.lines(engine, mark)))

    def test_an_extra_play_phase_comes_after_the_one_going_on(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "sha")
        serial = engine._play_serial
        engine.extra_play_phase("P1")
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router(default=PASS))
        self.assertIs(engine.state.phase, GamePhase.PLAY)
        self.assertEqual(engine.state.current_player_id, "P1")
        self.assertEqual(engine.state.turn_number, 3)
        self.assertEqual(engine._play_serial, serial + 1)
        self.assertIn("曹操执行一个额外的出牌阶段。", self.lines(engine, mark))
        self.assertNotIn("曹操的回合结束。", self.lines(engine, mark))
        mark = len(self.texts(engine))
        self.finish_turn(engine, Router(default=PASS))       # the second time the turn really ends
        self.told(engine, mark, "曹操的回合结束", "关羽的回合开始")

    def test_a_turn_ended_at_once_skips_what_is_left_of_it(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "tao", "tao", "tao", "tao", "tao", "tao")     # more than it may keep: a discard phase would ask
        engine._player("P1").hp = 2
        mark = len(self.texts(engine))
        engine.end_turn_now()
        self.finish_turn(engine, Router(default=PASS))
        self.assertEqual(engine._player("P1").hp, 2)
        self.assertEqual((engine.state.current_player_id, engine.state.turn_number), ("P1", 5))
        self.told(engine, mark, "曹操的回合立即结束", "曹操的回合结束", "关羽的回合开始", "曹操的回合开始")
        self.assertNotIn("曹操弃置", "".join(self.lines(engine, mark)))


class PileTests(SkillCase):
    def test_a_card_laid_over_a_card_is_a_pile_of_the_heros_own(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine)
        card = self.give(engine, "P1", "tao")[0]
        self.assertEqual(engine.pile("P1", "mud"), ())
        self.assertEqual(engine.piles_of("P1"), ())
        drive(engine, engine.to_pile("P1", "mud", card))
        self.assertEqual(engine.pile("P1", "mud"), (card,))
        self.assertEqual(engine.piles_of("P1"), (("mud", (card,)),))
        self.assertEqual(engine.with_pile("mud"), (("P1", (card,)),))
        self.assertEqual(kinds_of_zone(engine, "P1.mud"), ["tao"])
        self.assertEqual(engine.state.zones["P1.mud"].kind, ZoneKind.PILE)
        self.assertEqual(engine.state.zones["P1.mud"].owner_id, "P1")
        self.assertEqual(self.cards(engine, "P1"), [])
        self.assertEqual(engine.pile("AI1", "mud"), ())
        self.assertIn("mud", PILES)
        drive(engine, engine.discard(engine.pile("P1", "mud")))
        self.assertEqual(engine.piles_of("P1"), (("mud", ()),))

    def test_a_pile_may_be_laid_face_down_where_only_one_player_looks(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine)
        card = self.give(engine, "P1", "shan")[0]
        drive(engine, engine.to_pile("AI1", "doom", card, face_down=True, seen_by="P1"))
        card_state = engine.state.cards[card]
        self.assertEqual(card_state.visibility, Visibility.OWNER_ONLY)
        self.assertEqual((card_state.owner_id, card_state.controller_id, card_state.zone_id), ("P1", "AI1", "AI1.doom"))
        self.assertEqual(engine.pile("AI1", "doom"), (card,))
        other = self.give(engine, "P1", "shan")[0]
        drive(engine, engine.to_pile("AI1", "doom", other, face_down=True))
        self.assertEqual(engine.state.cards[other].visibility, Visibility.HIDDEN)
        self.assertIsNone(engine.state.cards[other].owner_id)


class CutTests(SkillCase):
    def test_a_marked_card_is_not_lost_while_its_holder_lives(self) -> None:
        engine = self.scene(("kingler", "guanyu"))
        self.clear_hand(engine, "P1", "AI1")
        card = self.give(engine, "AI1", "sha")[0]
        engine.cut("AI1", card)
        self.assertTrue(engine.is_cut("AI1", card))
        self.assertTrue(engine.in_state("AI1", "cut"))
        self.assertEqual(engine.flag("AI1", "cut_card"), card)
        mark = len(self.texts(engine))
        engine._move(card, "discard_pile", owner_id=None, controller_id=None, visibility=Visibility.PUBLIC)
        self.assertEqual(self.zone(engine, card), "AI1.hand")
        self.assertEqual(self.lines(engine, mark), ["关羽的牌处于【切裂】状态，不能失去。"])
        engine.uncut("AI1")
        self.assertFalse(engine.is_cut("AI1", card))
        self.assertEqual(engine._player("AI1").flags, {})
        engine._move(card, "discard_pile", owner_id=None, controller_id=None, visibility=Visibility.PUBLIC)
        self.assertEqual(self.zone(engine, card), "discard_pile")


class HearingTests(SkillCase):
    def test_a_skill_does_not_hear_of_what_it_does_itself(self) -> None:
        engine = self.scene(("aipom", "guanyu"))            # 珍藏: a card of the hero's that is thrown away may be taken, for a card thrown away
        self.clear_hand(engine, "P1", "AI1")
        self.give(engine, "P1", "tao", "shan", "sha")
        self.give(engine, "AI1", "dismantle")
        route = Router({"nullification": PASS, "dismantle_area": lambda request: option(request, value="hand"),
                        "dismantle_visible_card": FIRST, "zhencang": YES, "zhencang:discard": FIRST})
        self.it_is_the_turn_of(engine, "AI1")
        self.acted(engine, "play:dismantle", route, seat="AI1")
        self.assertEqual([kind for seat, kind in asked(route) if "zhencang" in kind], ["zhencang", "zhencang:discard"])
        self.assertEqual(self.hand_count(engine, "P1"), 2)       # one thrown away, taken back, and one thrown away for it


class GameBeginTests(SkillCase):
    def test_what_a_skill_does_as_the_game_begins_is_done_as_the_engine_is_made(self) -> None:
        engine = self.scene(("aegislash", "guanyu"))            # the game begins with 盾姿
        self.assertEqual(engine.skills_of("P1"), ("zhanzi", "yingqiu", "dunzi"))
        self.assertIn("坚盾剑怪获得【盾姿】。", self.texts(engine))
        self.assertEqual(self.texts(engine).index("正式对局已建立，使用108张标准牌组。"),
                         len(self.texts(engine)) - 2)

    def test_a_hero_without_a_disguise_has_only_its_own_skills(self) -> None:
        engine = self.laid("guanyu")                           # a standard hero: its skills are the engine's own, written nowhere in the framework
        self.assertEqual(engine.skills_of("P1"), ("wusheng",))
        self.assertEqual([skill_id for skill_id in engine.skills_of("P1") if skill_id in SKILLS], [])


class JudgementTests(SkillCase):
    def test_a_judgement_turns_the_top_card_and_leaves_it_to_be_settled(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.clear_hand(engine)
        self.top(engine, "sha", suit="spades")
        mark = len(self.texts(engine))
        card = drive(engine, engine.judge("P1", "测试"))
        self.assertEqual(self.name_of(engine.card_kind(card)), "杀")
        self.assertEqual(self.zone(engine, card), "resolving")      # it lies there for the skill that judged: it keeps it or settles it
        self.assertEqual(self.lines(engine, mark), ["曹操进行测试判定，翻开【杀】（spades:7）。"])
        drive(engine, engine._settle_judgment("P1", card))
        self.assertEqual(self.zone(engine, card), "discard_pile")


class AskingTests(SkillCase):
    def test_a_yes_is_asked_in_the_skills_name_or_in_ask_of_it(self) -> None:
        engine = self.scene(("caocao", "guanyu"))              # 曹操 has not 珍藏: it is asked in ask of it
        skill = SKILLS["zhencang"]
        self.clear_hand(engine)
        route = Router({"ask:zhencang": PASS})
        self.assertFalse(drive(engine, engine.ask_yes(skill, "P1", "要不要？", want=False), route))
        request = route.asked[0]
        self.assertEqual((request.player_id, request.kind, request.title), ("P1", "ask:zhencang", "珍藏"))
        self.assertEqual(dict(request.context)["ai"], {"want": False})
        self.assertEqual([item.choice_id for item in request.options], ["yes", "pass"])
        engine.gain("P1", "zhencang")
        self.assertTrue(drive(engine, engine.ask_yes(skill, "P1", "要不要？"), Router({"zhencang": YES})))

    def test_cards_are_asked_with_what_the_choice_is_for(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        skill = SKILLS["zhencang"]
        self.clear_hand(engine)
        self.give(engine, "P1", "tao", "shan", "sha")
        route = Router({"zhencang:discard": lambda request: option(request, words="闪")})
        chosen = drive(engine, engine.ask_cards("P1", f"{skill.id}:discard", skill.name, "弃一张。", self.cards(engine, "P1"),
                                                category="discard", pick="least"), route)
        self.assertEqual([self.name_of(engine.card_kind(card)) for card in chosen], ["闪"])
        request = route.asked[-1]
        self.assertEqual((request.min_choices, request.max_choices), (1, 3))
        self.assertEqual(dict(request.context)["ai"], {"pick": "least", "categories": ["discard"], "optional": False})
        self.assertEqual([(item.category, item.value) for item in request.options], [("discard", card) for card in self.cards(engine, "P1")])

    def test_one_of_several_things_is_chosen_or_the_first_is_taken(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        skill = SKILLS["zhencang"]
        choices = (("a", "甲", "x"), ("b", "乙", "y"))
        self.assertEqual(drive(engine, engine.ask_one("P1", "ask:zhencang:one", skill.name, "选一项。", choices), Router({"ask:zhencang:one": "b"})), "b")
        self.assertEqual(drive(engine, engine.ask_one("P1", "ask:zhencang:one", skill.name, "选一项。", choices), Router()), "a")
        self.assertIsNone(drive(engine, engine.ask_one("P1", "ask:zhencang:one", skill.name, "选一项。", ()), Router()))

    def test_seats_are_chosen_or_passed(self) -> None:
        engine = self.scene(("caocao", "guanyu", "zhangfei", "lvbu", "zhaoyun"))
        skill = SKILLS["zhencang"]
        seats = engine.seats(others_of="P1")
        route = Router({"ask:zhencang:seat": lambda request: option(request, value="AI1")})
        self.assertEqual(drive(engine, engine.ask_seats("P1", f"ask:{skill.id}:seat", skill.name, "选一名。", seats, optional=True, word="不选"), route), ("AI1",))
        self.assertEqual([(item.category, item.value) for item in route.asked[-1].options][1:2], [("target", "AI1")])
        route = Router({"ask:zhencang:seat": PASS})
        self.assertEqual(drive(engine, engine.ask_seats("P1", f"ask:{skill.id}:seat", skill.name, "选一名。", seats, optional=True, word="不选"), route), ())

    def test_the_name_of_a_prompt_says_whose_skill_it_is_and_what_step(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        skill = SKILLS["zhencang"]
        self.assertEqual(engine.prompt_of(skill, "P1"), "ask:zhencang")               # not the hero's: asked in ask of it
        engine.gain("P1", "zhencang")
        self.assertEqual(engine.prompt_of(skill, "P1"), "zhencang")
        self.assertEqual(engine.prompt_of(skill, "P1", step="put"), "zhencang:put")
        self.assertEqual(engine.prompt_of(skill, "AI1", as_other=True, step="cost"), "ask:zhencang:cost")
        self.assertEqual(engine.prompt_of(skill, "AI1", as_other=True), "ask:zhencang")


class ToggleTests(SkillCase):
    """A 转换技's side (the design draft's 1.1): ``yang`` first, the other after each switch the skill makes
    where its resolution ran to the end; the skill carries a toggle that travels with a marker (中毒 with
    【毒】) across itself.  Values from the probe (/tmp/toggle_probe.py)."""

    def test_it_starts_on_yang_and_switches_to_the_other_side(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.assertEqual(engine.toggle_side("P1", "poison"), "yang")
        self.assertEqual(engine.switch_toggle("P1", "poison"), "yin")
        self.assertEqual(engine.toggle_side("P1", "poison"), "yin")
        engine.switch_toggle("P1", "poison")
        engine.switch_toggle("P1", "poison")
        self.assertEqual(engine.toggle_side("P1", "poison"), "yin")

    def test_keys_and_players_are_independent(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.switch_toggle("P1", "poison")
        self.assertEqual(engine.toggle_side("P1", "dance"), "yang")
        self.assertEqual(engine.toggle_side("AI1", "poison"), "yang")
        self.assertEqual(engine._player("P1").flags, {"toggle:poison": "yin"})


class CountersTests(SkillCase):
    """What a growing skill of the draft counts with: charge points (蓄力技 X/Y), a parameter that grows for the
    game (机巧's X and Y), and what it saw since the last end phase closed (厚脂's windows).  Values from the
    probe (/tmp/counters_probe.py)."""

    def test_charges_come_up_to_their_cap_and_are_spent_only_where_they_are_there(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.add_charges("P1", "accel", 3, cap=3)
        self.assertEqual(engine.charges("P1", "accel"), 3)
        engine.add_charges("P1", "accel", 2, cap=3)
        self.assertEqual(engine.charges("P1", "accel"), 3)
        self.assertTrue(engine.spend_charges("P1", "accel", 2))
        self.assertEqual(engine.charges("P1", "accel"), 1)
        self.assertFalse(engine.spend_charges("P1", "accel", 5))
        self.assertEqual(engine.charges("P1", "accel"), 1)

    def test_a_parameter_grows_for_the_game_and_stops_at_its_cap(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        self.assertEqual(engine.parameter("P1", "jiqiao.x"), 1)
        self.assertEqual(engine.grow_parameter("P1", "jiqiao.x"), 2)
        engine.grow_parameter("P1", "jiqiao.x", 5, cap=3)
        self.assertEqual(engine.parameter("P1", "jiqiao.x"), 3)

    def test_what_was_seen_counts_until_the_next_end_phase_closes(self) -> None:
        engine = self.scene(("caocao", "guanyu"))
        engine.mark_since_end("P1", "sha_targeted")
        self.assertTrue(engine.since_end("P1", "sha_targeted"))     # the first window runs from the game's start
        self.finish_turn(engine, Router())                          # the cycle closes an end phase
        self.assertFalse(engine.since_end("P1", "sha_targeted"))
        engine.mark_since_end("P1", "sha_targeted")
        self.finish_turn(engine, Router())                          # a fresh mark does not survive its own cycle's close
        self.assertFalse(engine.since_end("P1", "sha_targeted"))


def kinds_of_zone(engine: GameEngine, zone_id: str) -> list[str]:
    return [engine.card_kind(card_id) for card_id in engine.state.zones[zone_id].card_ids]


if __name__ == "__main__":
    unittest.main()

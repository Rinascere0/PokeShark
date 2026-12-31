"""The skills of 劈斩司令 (bisharp): 突袭."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.data.modes import Difficulty
from pokeshark.engine.match import create_match, resolve_roster
from pokeshark.engine.state import ControlType, GamePhase

from tests.skill_case import LEAST, PASS, Router, SkillCase, option

DUEL = ("bisharp", "caocao")
"""The scene of two: 劈斩司令 and 曹操."""

ARENA = ("caocao", "bisharp", "hawlucha", "aipom", "xatu", "delphox")
"""The arena's scene: 曹操 mounts first, 劈斩司令 waits on the bench and takes the seat when 曹操 falls."""


def mounted_scene() -> "object":
    """An arena scene where 劈斩司令 has just mounted from the bench (the seat's first hero fell): the state
    stands in P1's play phase, every seat the test's to play."""
    from tests.skill_case import give as _give, clear_hand as _clear

    roster = resolve_roster(mode_id="arena", player_hero_id=None, seed=555, difficulty=Difficulty.MEDIUM,
                            hero_pool="wild+B00", hero_ids=ARENA,
                            identities={"P1": "opposing_side", "AI1": "opposing_side"}, opening_seat="P1")
    state = create_match(roster)
    by_id = {player.player_id: player for player in state.players}
    for player in state.players:
        player.control = ControlType.HUMAN if player.player_id == "P1" else ControlType.AI
    engine = SkillCase.scene.__func__.__self__ if False else None   # scene() lays its own roster: build this one by hand
    engine = _engine_of(state)
    first = by_id["P1"]
    assert first.hero_id == "caocao" and first.bench_hero_ids == ("bisharp", "hawlucha")
    engine._mount_next("P1")                   # 曹操 falls, 劈斩司令 takes the seat: the listeners must follow
    assert first.hero_id == "bisharp"
    state.current_player_id = "P1"
    state.phase = GamePhase.PLAY
    state.turn_number = 3
    _clear(engine)
    _give(engine, "P1", "sha", "tao")
    return engine, by_id


def _engine_of(state):
    from tests.skill_case import Passive
    engine = SkillCase and __import__("tests.skill_case", fromlist=["Passive"]).Passive  # noqa: F401 (kept readable below)
    from tests.skill_case import Passive as _Passive
    built = __import__("pokeshark.engine.gameplay", fromlist=["GameEngine"]).GameEngine(
        state, ai=_Passive(), ai_by_player={p.player_id: _Passive() for p in state.players})
    built._play_serial += 1
    return built


class TuxiTests(SkillCase):
    def test_no_common_card_the_kill_is_raised_or_free(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao")
        theirs = self.give(engine, "AI1", "sha", "tao")
        engine._player("AI1").hp = 4
        mark = len(self.texts(engine))
        words = []

        def raised(request) -> str:
            words.append(request.message)
            return "raise"

        route = Router({"mixuan:cards": LEAST, "mixuan:theirs": lambda request: option(request, value=theirs[1]),
                        "mixuan:free": raised})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 2)                  # the 杀 was not answered and came in raised
        self.assertEqual([(r.player_id, r.kind) for r in route.asked], [    # the two cards are the question: no 是否发动 before it
            ("P1", "mixuan:cards"), ("P1", "mixuan:mine"),
            ("AI1", "mixuan:theirs"), ("P1", "mixuan:free"), ("AI1", "jianxiong")])
        self.assertEqual(words, ["双方没有共同选择的牌。"])           # the buttons say the two: the message said them again
        self.assertEqual(self.hand_count(engine, "AI1"), 1)          # the target discarded the card it picked
        self.told(engine, mark, "劈斩司令发动突袭，与曹操各秘密选择了牌。", "劈斩司令发动突袭，此杀伤害+1。")

    def test_one_common_card_the_hero_takes_what_the_target_did_not_pick(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        theirs = self.give(engine, "AI1", "sha", "tao")
        engine._player("AI1").hp = 4
        mark = len(self.texts(engine))
        route = Router({"mixuan:cards": LEAST, "mixuan:mine": lambda request: tuple(o.choice_id for o in request.options),
                        "mixuan:theirs": lambda request: option(request, value=theirs[0])})
        self.acted(engine, "play:kill", route)
        # both picked on the hero's side, the target one: one card in common, the other of the two comes over
        self.assertEqual(self.hp(engine, "AI1"), 3)                  # the kill went through as it was
        self.assertEqual(self.hand_count(engine, "P1"), 1)           # the card the target did not pick
        self.told(engine, mark, "劈斩司令发动突袭，与曹操各秘密选择了牌。", "劈斩司令发动突袭，获得自己选择且未被其选择的牌")

    def test_two_common_cards_the_kill_is_void_and_the_phase_ends(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha", "tao", "tao")
        self.give(engine, "AI1", "sha", "tao")
        engine._player("AI1").hp = 4
        mark = len(self.texts(engine))
        route = Router({"mixuan:cards": LEAST, "mixuan:mine": lambda request: tuple(o.choice_id for o in request.options),
                        "mixuan:theirs": lambda request: tuple(o.choice_id for o in request.options)})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 4)                  # the 杀 was void: nothing came of it
        self.assertTrue(engine._play_ending)                        # the flag ends the phase in the engine's play loop
        self.told(engine, mark, "劈斩司令发动突袭，此杀无效，立即结束出牌阶段。")

    def test_once_a_play_phase_and_only_at_a_target_with_two_cards(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")                      # two cards: the ask comes
        self.acted(engine, "play:kill", Router({"mixuan:cards": LEAST, "mixuan:free": "pass"}))
        self.assertEqual(engine.times_used("P1", "mixuan", "play"), 1)   # used once in the play phase
        self.assertFalse([item for item in self.action_ids(engine) if item.startswith("play:kill")])
        engine = self.scene(DUEL)                                     # one card on the target: not offered
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        route = Router({"mixuan:cards": LEAST})
        self.acted(engine, "play:kill", route)
        self.assertEqual([r.kind for r in route.asked if r.kind == "mixuan:cards"], [])

    def test_saying_no_leaves_the_kill_ordinary(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao", "shan")
        mark = len(self.texts(engine))
        route = Router({"mixuan:cards": PASS, "flash": lambda request: option(request, words="闪")})
        self.acted(engine, "play:kill", route)
        self.assertEqual(self.hp(engine, "AI1"), 4)                  # the 闪 answered as ever
        self.assertEqual([(r.player_id, r.kind) for r in route.asked if r.kind == "mixuan:cards"], [("P1", "mixuan:cards")])
        self.assertEqual(engine.times_used("P1", "mixuan", "play"), 0)    # 不发动: the use of the phase is not spent
        self.assertEqual(self.lines(engine, mark),
                           ["劈斩司令使用【杀】。", "【杀】已锁定曹操为实际目标。", "曹操打出或视为打出【闪】。"])

    def test_the_bench_mount_hears_the_new_hero_s_skills(self) -> None:
        """擂台: a hero that mounted from the bench is heard at its timings (2026-12-31: until the listeners were
        marked dirty at the mount, 突袭 never asked -- the table still held 曹操's skills)."""
        engine, by_id = mounted_scene()
        self.clear_hand(engine)
        self.give(engine, "P1", "sha")                 # the mount kept the player's hand; this scene deals one card
        theirs = self.give(engine, "AI1", "tao", "shan")
        engine._player("AI1").hp = 4
        mark = len(self.texts(engine))
        route = Router({"mixuan:cards": LEAST, "mixuan:mine": lambda request: tuple(o.choice_id for o in request.options),
                        "mixuan:theirs": lambda request: option(request, value=theirs[0])})
        self.acted(engine, "play:kill", route)
        self.assertEqual([(r.player_id, r.kind) for r in route.asked][:2],
                         [("P1", "mixuan:cards"), ("P1", "mixuan:mine")])
        self.assertEqual(self.hand_count(engine, "P1"), 1)     # the card the target did not pick

    def state_phase(self, engine):
        return engine.state.phase

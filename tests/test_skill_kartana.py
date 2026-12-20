"""The skills of 纸御剑 (kartana): 纸御, which feeds on the 杀 and thickens the rest; 剑刃, the paid kill whose targets answer."""

from __future__ import annotations

from pokeshark.data.modes import Difficulty
from pokeshark.engine.ai import _by_hint, make_ai_policies
from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("kartana", "caocao")
"""The duel: 曹操 across the hero, so a 杀 of the hand can be driven at it."""

FIVE = ("kartana", "guanyu", "zhangfei", "zhaoyun", "lvbu")
"""The table of five: 关羽 and 赵云 within reach of the hero's 杀."""


class PaperTests(SkillCase):
    def test_a_sha_s_damage_draws_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        self.drive(engine, engine.use_as("AI1", "sha", (), ("P1",)), Router())
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (2, 1))
        self.told(engine, mark, "纸御剑受到曹操造成的1点杀伤害，体力降至2。", "纸御剑摸1张牌。")

    def test_a_skill_s_damage_is_one_heavier_and_draws_nothing(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        mark = len(self.texts(engine))
        self.harm(engine, "AI1", "P1", 1, Router())
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "P1")), (1, 0))
        self.told(engine, mark, "纸御剑发动纸御，纸御：此伤害+1。", "纸御剑受到曹操造成的2点技能伤害，体力降至1。")


class JianrenTests(SkillCase):
    """剑刃 asks once (2026-12-20, the user's word): the card to throw away is the question -- no 是否发动 before it,
    取消 leaves the skill alone -- and what is chosen then is one of three buttons that answer as they are clicked:
    the blow made heavier, the blow not counted, or 背水 (the two together, whose price is asked of nobody).  No
    button says the draft's ①."""

    COST = "jianren:cost"
    WHAT = "jianren:what"
    LABELS = (("boost", "此杀对其中一名目标伤害+1", "branch", None, ""),
              ("uncounted", "此杀不计次数（次数用尽亦可）", "branch", None, ""),
              ("both", "背水", "branch", None,
               "两项都执行。背水（每回合限一次）：此杀结算后，其存活目标可依次视为对你使用无距离限制且不计次数的【杀】。"))

    def cost_is_the_question(self, request) -> None:
        """The one prompt the skill opens with: the card to throw away, or 不发动 -- nothing else, and one card at the
        most (until 2026-12-20 every other card could be thrown away with it: ``ask_cards`` took every card offered
        where ``most`` was not said)."""
        self.assertEqual((request.kind, request.title, request.message), (
            "jianren:cost", "剑刃", "弃置一张其他牌，然后选择一项：此杀对其中一名目标伤害+1，或此杀不计次数（次数用尽亦可）。"))
        self.assertEqual((request.min_choices, request.max_choices, request.options[0].choice_id, request.options[0].label),
                         (0, 1, "pass", "不发动"))
        self.assertEqual(request.options[0].category, "pass")

    def test_the_paid_boost(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({"jianren:cost": lambda request: option(request, words="桃"),
                        "jianren:what": "boost", "jianren:target": "target:AI1"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        # one confirmation: the card.  Only ①: no 背水 and no answer of the target's -- it needs both branches (2026-12-18)
        self.assertEqual(self.asked(route), [("P1", "jianren:cost"), ("P1", "jianren:what"), ("P1", "jianren:target")])
        self.cost_is_the_question(route.asked[0])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1"), self.kinds(engine, "P1")), (2, 3, []))
        self.assertEqual(engine.times_used("P1", "jianren:uses", "turn"), 1)
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀对关羽伤害+1。",
                  "关羽受到纸御剑造成的2点杀伤害，体力降至2。")

    def test_the_cost_declined_is_the_skill_not_used(self) -> None:
        """取消 at the card (the way to choose nothing) asks nothing more: no buttons, no target, and the use is not counted."""
        for answer in (None, PASS):
            engine = self.scene(FIVE)
            self.clear_hand(engine, "P1")
            self.give(engine, "P1", "sha", "tao", "shan")
            mark = len(self.texts(engine))
            route = Router({} if answer is None else {self.COST: answer})
            self.play(engine, self.kill_at(engine, "AI1"), route)
            self.assertEqual(self.asked(route), [("P1", self.COST)])
            self.assertEqual((self.hp(engine, "AI1"), self.kinds(engine, "P1"), engine.times_used("P1", "jianren:uses", "turn")),
                             (3, ["tao", "shan"], 0))
            self.assertEqual(engine.times_played_kill("P1"), 1)
            self.assertEqual([line for line in self.lines(engine, mark) if "剑刃" in line], [])

    def test_one_card_is_thrown_away_however_many_there_are(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao", "shan")
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: "uncounted"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.kinds(engine, "P1"), ["shan"])
        self.assertEqual(route.asked[0].max_choices, 1)
        # a second card on top of the one is more than the rules ask for: the engine refuses it before anything moves
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao", "shan")
        route = Router({self.COST: lambda request: tuple(item.choice_id for item in request.options if item.category == "discard"),
                        self.WHAT: "uncounted"})
        with self.assertRaisesRegex(ValueError, "incorrect number of choices"):
            self.play(engine, self.kill_at(engine, "AI1"), route)
        # the 杀 itself has left the hand already: it is being resolved
        self.assertEqual((self.kinds(engine, "P1"), engine.pending_request.kind, self.asked(route)),
                         (["tao", "shan"], self.COST, [("P1", self.COST)]))

    def test_the_computer_pays_the_cost_with_the_card_worth_the_least_kept(self) -> None:
        """``want`` on the prompt (2026-12-20): asked for the card or 不发动, the computer of every difficulty pays with
        the card worth the least kept -- the 闪, never the 桃 -- and goes on to what was bought.  The same prompt
        written ``optional`` without ``want``, as every optional prompt was until that day, it answers with nothing:
        the skill would never have been used by a computer's seat."""
        for difficulty in (Difficulty.SIMPLE, Difficulty.MEDIUM, Difficulty.HARD):
            with self.subTest(difficulty=difficulty):
                engine = self.scene(FIVE)
                self.clear_hand(engine, "P1")
                self.give(engine, "P1", "sha", "tao", "shan")
                policies = make_ai_policies(engine.state.players, seed=20261220, difficulty=difficulty)
                seen: list = []

                def by_computer(request):
                    seen.append((request, engine.observation_for("P1")))       # the view as the prompt stands: nothing has moved
                    return policies["P1"].choose_option(engine.observation_for("P1"), request)

                route = Router({self.COST: by_computer, self.WHAT: "uncounted"})
                self.play(engine, self.kill_at(engine, "AI1"), route)
                self.assertEqual((self.kinds(engine, "P1"), self.asked(route)),
                                 (["tao"], [("P1", self.COST), ("P1", self.WHAT)]))
                request, view = seen[0]
                hint = dict(request.context)["ai"]
                # said as ``use`` with the count, never as ``want``: a computer that knows no ``use`` (the frozen one the page
                # tests play by) goes by ``pick`` and the count, and takes the card it took when the cost was a prompt of its own
                self.assertEqual(hint, {"pick": "least", "categories": ["discard"], "optional": True, "use": True, "count": 1})
                self.assertEqual(_by_hint(view, request, hint), "discard:card:hearts_2_standard_1")
                self.assertEqual(_by_hint(view, request, dict(hint, use=False)), "pass")
                before_today = {key: value for key, value in hint.items() if key not in ("use", "count")}
                self.assertEqual(_by_hint(view, request, before_today), ())

    def test_the_uncounted_kill_alone_stays_without_the_backwater(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: "uncounted"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", self.COST), ("P1", self.WHAT)])
        self.assertEqual((self.hp(engine, "AI1"), self.hp(engine, "P1")), (3, 3))
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀不计次数。",
                  "关羽受到纸御剑造成的1点杀伤害，体力降至3。")

    def what_is_asked(self, request, backwater=True) -> None:
        """The three buttons: what each does, and never the draft's ① (2026-12-20, the user's word); the third is 背水,
        saying at length what it will cost.  Without the turn's backwater there are two."""
        self.assertEqual((request.kind, request.title, request.min_choices, request.max_choices), (self.WHAT, "剑刃", 1, 1))
        self.assertEqual(request.message, "选择一项。" + ("背水则两项都执行。" if backwater else ""))
        shown = tuple((item.choice_id, item.label, item.category, item.value, item.tip) for item in request.options)
        self.assertEqual(shown, self.LABELS if backwater else self.LABELS[:2])
        for _, label, _, _, _ in shown:
            self.assertNotRegex(label, "[①②③④]")

    def test_the_backwater_button_runs_both_and_asks_nobody(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: "both", "jianren:target": "target:AI1"})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        # 背水 chosen: both branches run, the price is declared with no question of the hero's (until 2026-12-20 a
        # 是否背水 came here), and the target is asked at the resolution (declined: no key of its own)
        self.assertEqual(self.asked(route), [("P1", self.COST), ("P1", self.WHAT), ("P1", "jianren:target"), ("AI1", "ask:jianren")])
        self.what_is_asked(route.asked[1])
        self.assertEqual((self.hp(engine, "AI1"), engine.times_played_kill("P1"), engine.times_used("P1", "jianren:beishui", "turn")),
                         (2, 0, 1))
        self.told(engine, mark, "纸御剑发动剑刃，弃置【桃】。", "纸御剑发动剑刃，剑刃：此杀对关羽伤害+1。",
                  "纸御剑发动剑刃，剑刃：此杀不计次数。", "纸御剑发动剑刃，背水：此杀结算后，其存活目标可依次视为对其使用【杀】。")
        self.assertEqual(engine.flag("P1", "jianren_back"), None)       # spent by the resolution it was kept for

    def test_the_backwater_is_a_button_only_while_the_turn_s_is_not_spent(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "sha", "tao", "tao")
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: lambda request: option(request, words="背水")})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.what_is_asked(route.asked[1], backwater=True)
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: "uncounted"})
        self.play(engine, self.kill_at(engine, "AI3"), route)
        # the second use of the turn: 背水 was taken already, so both cannot be chosen any more -- two buttons
        self.what_is_asked(route.asked[1], backwater=False)
        self.assertEqual(engine.times_used("P1", "jianren:uses", "turn"), 2)
        self.assertEqual(engine.flag("P1", "jianren_back"), None)

    def test_without_another_card_nothing_is_declared(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        route = Router()
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(self.hp(engine, "AI1"), 3)

    def test_an_uncounted_kill_frees_one_more(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha", "sha", "tao", "tao")
        mark = len(self.texts(engine))
        route = Router({self.WHAT: "uncounted", self.COST: lambda request: option(request, words="桃")})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", self.COST), ("P1", self.WHAT)])
        self.assertEqual((engine.times_played_kill("P1"), self.kinds(engine, "P1")), (0, ["sha", "tao"]))
        self.told(engine, mark, "纸御剑发动剑刃，剑刃：此杀不计次数。")
        route = Router()
        self.play(engine, self.kill_at(engine, "AI3"), route)
        self.assertEqual(engine.times_played_kill("P1"), 1)
        self.assertEqual(self.hp(engine, "AI3"), 3)
        self.assertEqual([item for item in self.action_ids(engine) if "kill" in item], [])   # the turn's kills are spent

    def test_the_targets_may_answer_by_the_backwater(self) -> None:
        engine = self.scene(FIVE)
        self.clear_hand(engine, "P1")
        self.clear_hand(engine, "AI1")
        self.give(engine, "P1", "sha", "tao")
        mark = len(self.texts(engine))
        route = Router({self.COST: lambda request: option(request, words="桃"), self.WHAT: "both", "jianren:target": "target:AI1",
                        "AI1:ask:jianren": YES})
        self.play(engine, self.kill_at(engine, "AI1"), route)
        self.assertEqual(self.asked(route), [("P1", self.COST), ("P1", self.WHAT), ("P1", "jianren:target"), ("AI1", "ask:jianren")])
        self.assertEqual((self.hp(engine, "P1"), self.hp(engine, "AI1")), (2, 2))
        self.told(engine, mark, "关羽发动剑刃，视为使用【杀】对纸御剑。",
                  "纸御剑受到关羽造成的1点杀伤害，体力降至2。", "纸御剑摸1张牌。")

    def kill_at(self, engine, seat_target):
        return next(item for item in self.action_ids(engine) if "kill" in item and item.endswith(":" + seat_target))

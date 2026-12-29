"""The skill of 梦幻 (mew): 动指, the chain that reads the top of the draw pile by category."""

from __future__ import annotations

from tests.skill_case import YES, Router, SkillCase, option

DUEL = ("mew", "caocao")


class DongzhiTests(SkillCase):
    def test_the_chain_uses_a_new_kind_and_discards_a_recorded_one(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI1")
        self.give(engine, "AI1", "tao")
        self.top(engine, "dismantle", "negate", "tao")
        mark = len(self.texts(engine))
        route = Router({"dongzhi": "yes", "dongzhi:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.asked(route), [("AI1", "jianxiong"), ("P1", "dongzhi"), ("P1", "dongzhi:target"),
                                             ("P1", "dismantle_area")])
        self.assertEqual(self.hp(engine, "AI1"), 3)
        self.assertEqual(self.kinds(engine, "AI1"), [])   # the chain's dismantle ate the one hand card it had
        self.assertEqual([line for line in self.lines(engine, mark) if "动指" in line or "亮出" in line], [
            "亮出牌堆顶1张牌：【过河拆桥】（spades:3）。",
            "梦幻发动动指，动指：记录过河拆桥的类别并使用之。",
            "梦幻发动动指，使用【过河拆桥】。",
            "亮出牌堆顶1张牌：【无懈可击】（spades:J）。",
            "梦幻发动动指，动指：无懈可击的类别已记录，弃置。",
        ])

    def test_an_unusable_card_is_given_to_a_seat(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "tao")
        engine._player("P1").hp = engine._player("P1").max_hp - 1     # wounded so the 桃 may be used
        self.top(engine, "shan")
        route = Router({"dongzhi": "yes", "dongzhi:give": "first"})
        self.assertTrue(self.play(engine, "play:tao", route))
        self.assertEqual(self.asked(route), [("P1", "dongzhi"), ("P1", "dongzhi:give")])
        self.assertEqual(self.kinds(engine, "P1")[-1], "shan")
        self.assertIn("梦幻发动动指，动指：闪不可使用。", self.texts(engine))

    def test_the_chain_kill_ignores_the_spent_limit_of_the_phase(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        self.top(engine, "sha")
        route = Router({"dongzhi": "yes", "dongzhi:target": "first"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(self.hp(engine, "AI1"), 2)          # the 杀 and the chain's 杀, one each
        self.assertIn("梦幻发动动指，动指：记录杀的类别并使用之。", self.texts(engine))

    def test_it_is_asked_once_a_play_phase_and_may_be_declined(self) -> None:
        engine = self.scene(DUEL)
        self.give(engine, "P1", "sha", "sha")
        route = Router({"dongzhi": "pass"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual(sum(1 for request in route.asked if request.kind == "dongzhi"), 1)
        card_id = [card for card in self.cards(engine, "P1") if engine.card_kind(card) == "sha"][0]
        self.drive(engine, engine.use_as("P1", "sha", (card_id,), ("AI1",)), route)
        self.assertEqual(sum(1 for request in route.asked if request.kind == "dongzhi"), 1)

    def test_a_hazard_of_the_chain_is_set_where_it_may_be_set(self) -> None:
        """A hazard revealed by the chain (the pack 万象天境): it may be used, and whom it stands over is its own
        question (``usable_now`` says of a hazard whether there is whom it may be set on)."""
        engine = self.scene(DUEL, environments=True)
        self.give(engine, "P1", "sha")
        self.give(engine, "AI1", "tao")
        self.give(engine, "AI1", "shan")
        spikes, tao = self.top(engine, "spikes", "tao")
        mark = len(self.texts(engine))
        route = Router({"AI1:flash": "pass", "dongzhi": "yes", "dongzhi:target": "target:AI1",
                        "dongzhi:give": "target:P1"})
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual([request.kind for request in route.asked],
                         ["flash", "jianxiong", "dongzhi", "dongzhi:target", "dongzhi:give"])
        self.assertEqual([(option.choice_id, option.label) for option in route.asked[3].options],
                         [("target:P1", "梦幻"), ("target:AI1", "曹操")])
        self.assertEqual([item[:5] for item in engine.environments_view()],
                         [("AI1.hazard", "spikes", spikes, "P1", "AI1")])
        self.assertEqual(self.zone(engine, tao), "P1.hand")           # the 桃 of a full hand is not usable: it was given
        self.assertEqual([line for line in self.lines(engine, mark) if "动指" in line or "亮出" in line], [
            "亮出牌堆顶1张牌：【撒菱】（spades:6）。",       # the first 撒菱 of the draw pile: ♠6 on the deck of 182 (the pack's two tricks two each, 2026-12-27)
            "梦幻发动动指，动指：记录撒菱的类别并使用之。",
            "梦幻发动动指，使用【撒菱】。",
            "亮出牌堆顶1张牌：【桃】（hearts:4）。",
            "梦幻发动动指，动指：桃不可使用。"])


class ShizuTests(SkillCase):
    """始祖 (the pack L00): the second category's resolution shows the top of the pile."""

    def test_the_second_category_shows_and_the_holder_takes_the_shown_card(self) -> None:
        engine = self.scene(("mewtwo", "mew", "caocao", "caocao", "caocao"))
        engine.designate_leader("AI1")           # 梦幻 at AI1 holds 始祖
        self.clear_hand(engine, "P1")
        self.give(engine, "P1", "dismantle")
        self.give(engine, "P1", "sha")
        self.clear_hand(engine, "AI2")
        self.give(engine, "AI2", "shan")         # what the 过河拆桥 dismantles
        shown = self.top(engine, "tao")[0]       # 基本牌: the second category, already used
        mark = len(self.texts(engine))
        route = Router({
            "sha_target": lambda r: option(r, value="AI2"),
            "ask:shizu": YES,
        })
        self.assertTrue(self.play(engine, "play:dismantle", route))
        self.assertTrue(self.play(engine, "play:kill", route))
        self.assertEqual([line for line in self.lines(engine, mark) if "始祖" in line or "亮出" in line], [
            "亮出牌堆顶1张牌：【桃】（hearts:4）。",       # the first 桃 of the draw pile: ♥4 since the 军争篇 merged in
            "梦幻发动始祖，【桃】的类别本阶段已使用，梦幻获得此牌。"])
        self.assertIn(shown, self.cards(engine, "AI1"))
        self.assertEqual(engine.times_used("AI1", "shizu", "round"), 1)

    def test_a_revealed_trick_that_names_a_seat_is_asked_whom_and_used_there(self) -> None:
        """The tricks of the 军争篇 that name a seat (兵粮寸断, 火攻, 铁索连环) may be shown since 2026-12-23; the seat that
        uses one at once is asked whom it goes at, the way 动指 asks (PENDING 143, fixed 2026-12-29).  Until then this place
        knew the five older tricks alone: a revealed 火攻 or 兵粮寸断 gave the engine no target and the settlement came
        apart on ``targets[0]`` of nothing, and a revealed 铁索连环 was used at nobody.  The values are what
        ``tmp/probe/shizu_expect5.py`` of the round's folder printed."""
        scene = ("mewtwo", "mew", "caocao", "caocao", "caocao")
        for kind, target, asked, offered, lines, lies in (
            ("fire_attack", "AI2",
             [("P1", "ask:shizu"), ("P1", "ask:shizu"), ("P1", "ask:shizu:target"), ("AI2", "fire_attack_show"),
              ("P1", "fire_attack_discard"), ("AI2", "jianxiong")],
             ["AI1", "AI2", "AI4", "AI3"],
             ["亮出牌堆顶1张牌：【火攻】（hearts:2）。", "超梦发动始祖，立即使用【火攻】。", "超梦发动始祖，使用【火攻】。",
              "超梦弃置【桃】，曹操受到1点火焰伤害。", "曹操受到超梦造成的1点火属性火攻伤害，体力降至3。"],
             "discard_pile"),
            ("bingliang", "AI3",                                 # the delayed trick reaches a distance of one: AI1 and AI3 are offered
             [("P1", "ask:shizu"), ("P1", "ask:shizu"), ("P1", "ask:shizu:target")],
             ["AI1", "AI3"],
             ["亮出牌堆顶1张牌：【兵粮寸断】（spades:10）。", "超梦发动始祖，立即使用【兵粮寸断】。", "超梦发动始祖，使用【兵粮寸断】。"],
             "AI3.judgment"),
            ("iron_chain", "AI2",                                # the chain names any seat, the user's own among them
             [("P1", "ask:shizu"), ("P1", "ask:shizu"), ("P1", "ask:shizu:target")],
             ["P1", "AI1", "AI2", "AI4", "AI3"],
             ["亮出牌堆顶1张牌：【铁索连环】（spades:J）。", "超梦发动始祖，立即使用【铁索连环】。", "超梦发动始祖，使用【铁索连环】。"],
             "discard_pile"),
        ):
            with self.subTest(kind=kind):
                engine = self.scene(scene)
                engine.designate_leader("AI1")           # 梦幻 at AI1 holds 始祖
                self.clear_hand(engine, "P1")
                self.give(engine, "P1", "qinggang_sword", "sha")
                heart = self.give(engine, "P1", "tao", suit="hearts")[0]      # what the 火攻 is fed with
                shown = self.top(engine, kind)[0]       # a category the phase has not used: used at once
                self.clear_hand(engine, "AI2")
                self.give(engine, "AI2", "shan")        # a heart: what the 火攻 shows
                mark = len(self.texts(engine))
                route = Router({
                    "ask:shizu": YES,
                    "ask:shizu:target": lambda r: option(r, value=target),
                    "fire_attack_discard": lambda r: option(r, value=heart),
                })
                self.assertTrue(self.play(engine, "equip:qinggang_sword", route))      # 装备牌: the first category
                self.assertTrue(self.play(engine, "play:kill", route))                 # 基本牌: the second -- 始祖 is asked
                self.assertEqual(self.asked(route), asked)
                self.assertEqual([option.value for request in route.asked if request.kind == "ask:shizu:target"
                                  for option in request.options], offered)
                self.assertEqual([line for line in self.lines(engine, mark) if "始祖" in line or "亮出" in line
                                  or f"【{kind}】" in line or "火攻" in line or "火焰伤害" in line], lines)
                self.assertEqual(self.zone(engine, shown), lies)
                self.assertEqual((self.hp(engine, "AI2"), engine.in_state("AI2", "chained")),
                                 (3, False) if kind == "fire_attack" else (4, kind == "iron_chain"))
                self.assertEqual(engine.times_used("AI1", "shizu", "round"), 1)

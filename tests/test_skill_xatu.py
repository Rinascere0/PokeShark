"""The skills of 预言鸟 (xatu): 预知."""

from __future__ import annotations

from tests.skill_case import PASS, YES, Router, SkillCase, option

DUEL = ("xatu", "caocao")


class YuzhiTests(SkillCase):
    def test_a_card_of_the_declared_sort_is_given_away_and_the_rest_thrown_away(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        tao, sha = self.top(engine, "tao", "sha")
        mark = len(self.texts(engine))
        route = Router({"yuzhi:say": "basic", "yuzhi:give": lambda request: option(request, words="桃"),
                        "yuzhi:to": "target:AI1", "ask:yuzhi": PASS, "yuzhi:rest": "discard"})
        self.acted(engine, "skill:yuzhi", route)
        self.assertEqual(self.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:give"),
                                             ("P1", "yuzhi:to"), ("AI1", "ask:yuzhi"), ("P1", "yuzhi:rest")])
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])                      # of two that match, the 桃 was given
        self.assertEqual((self.zone(engine, tao), self.zone(engine, sha)), ("AI1.hand", "discard_pile"))
        self.told(engine, mark, "亮出牌堆顶2张牌", "预言鸟发动预知，声明基本牌", "将【桃】（hearts:4）交给曹操")
        self.assertNotIn("skill:yuzhi", self.action_ids(engine))                  # once a play phase

    def test_the_player_that_gets_the_card_may_use_it_at_once(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        duel, tao = self.top(engine, "duel", "tao")
        mark = len(self.texts(engine))
        route = Router({"yuzhi:say": "trick", "yuzhi:to": "target:AI1", "ask:yuzhi": YES,
                        "ask:yuzhi:use": "target:P1", "yuzhi:rest": "top"})
        self.acted(engine, "skill:yuzhi", route)
        self.assertEqual(self.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"),
                                             ("AI1", "ask:yuzhi"), ("AI1", "ask:yuzhi:use"), ("P1", "yuzhi:rest")])
        self.assertEqual((self.hp(engine, "P1"), self.hand_count(engine, "AI1")), (3, 0))     # the 决斗 was used at it
        self.assertEqual((self.zone(engine, duel), self.zone(engine, tao)), ("discard_pile", "draw_pile"))
        self.told(engine, mark, "声明锦囊牌", "将【决斗】（spades:A）交给曹操", "曹操使用【决斗】", "将【桃】（hearts:4）置于牌堆顶")

    def test_it_may_keep_the_card_for_itself_and_use_it(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        _ids = self.top(engine, "draw_two", "tao", "steal", "duel")   # the pair below: what the card's use draws
        draw_two, tao = _ids[0], _ids[1]
        mark = len(self.texts(engine))
        route = Router({"yuzhi:say": "trick", "yuzhi:to": "target:P1", "ask:yuzhi": YES,
                        "yuzhi:rest": "top"})
        self.acted(engine, "skill:yuzhi", route)
        self.assertEqual(self.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:to"),
                                             ("P1", "ask:yuzhi"), ("P1", "yuzhi:rest")])
        # it drew two for the card it used on the spot
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "steal", "duel"])
        self.assertEqual((self.zone(engine, draw_two), self.zone(engine, tao)), ("discard_pile", "draw_pile"))
        self.told(engine, mark, "将【无中生有】（hearts:7）交给预言鸟", "预言鸟使用【无中生有】")

    def test_where_nothing_matches_each_card_goes_to_the_top_or_the_discard_pile_as_said(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        tao, sha = self.top(engine, "tao", "sha")
        mark = len(self.texts(engine))
        picks = iter(["discard", "top"])
        route = Router({"yuzhi:say": "equipment", "yuzhi:rest": lambda request: next(picks)})
        self.acted(engine, "skill:yuzhi", route)
        self.assertEqual(self.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:rest"), ("P1", "yuzhi:rest")])
        self.assertEqual((self.zone(engine, tao), self.zone(engine, sha)), ("discard_pile", "draw_pile"))
        self.assertEqual(self.hand_count(engine, "AI1"), 0)
        self.told(engine, mark, "声明装备牌", "将【杀】（spades:7）置于牌堆顶")

    def test_declining_to_give_leaves_the_matching_cards_to_be_put_back(self) -> None:
        engine = self.scene(DUEL)
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        tao, sha = self.top(engine, "tao", "sha")
        mark = len(self.texts(engine))
        route = Router({"yuzhi:say": "basic", "yuzhi:to": PASS, "yuzhi:rest": "top"})
        self.acted(engine, "skill:yuzhi", route)
        self.assertEqual(self.asked(route), [("P1", "yuzhi:say"), ("P1", "yuzhi:give"),
                                             ("P1", "yuzhi:rest"), ("P1", "yuzhi:rest")])
        self.assertEqual((self.zone(engine, tao), self.zone(engine, sha)), ("draw_pile", "draw_pile"))
        self.assertEqual(self.hand_count(engine, "AI1"), 0)
        self.told(engine, mark, "预言鸟发动预知，将【桃】（hearts:4）、【杀】（spades:7）置于牌堆顶")

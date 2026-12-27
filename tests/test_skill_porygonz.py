"""The skills of 3D龙Z (porygonz): 下载 and 分析."""

from __future__ import annotations

from pokeshark.engine.gameplay import GameEngine
from pokeshark.engine.state import Visibility

from tests.skill_case import FIRST, PASS, YES, Router, SkillCase, option, seated

TABLE = ("porygonz", "guanyu", "lvbu", "machao", "zhaoyun")
"""The table of the scenes: 3D龙Z with its neighbours (关羽, 马超) in reach and 吕布, 赵云 across."""


class XiazaiTests(SkillCase):
    def test_a_hero_out_of_reach_with_more_hand_cards_than_equipment_loses_a_hand_card(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "AI2", "tao", "duel")
        route = Router({"xiazai:target": lambda request: option(request, value="AI2"), "fenxi:card": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.kinds(engine, "P1"), ["tao"])                  # one of the two, at random
        self.assertEqual(self.kinds(engine, "AI2"), ["duel"])
        self.assertEqual(self.asked(route), [("P1", "xiazai:target"), ("P1", "fenxi:card")])
        self.told(engine, 0, "3D龙Z发动下载，获得吕布一张手牌。")

    def test_a_hero_out_of_reach_with_no_more_hand_cards_than_equipment_loses_an_equipment_the_hero_picks(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "AI2", "duel")
        bagua = self.equip(engine, "AI2", "bagua_formation")[0]
        route = Router({"xiazai:target": lambda request: option(request, value="AI2"),
                        "xiazai:card": lambda request: option(request, value=bagua), "fenxi:card": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.kinds(engine, "P1", equipment=True), ["bagua_formation"])
        self.assertEqual(self.kinds(engine, "AI2", equipment=True), ["duel"])
        self.assertEqual(self.asked(route), [("P1", "xiazai:target"), ("P1", "xiazai:card"),
                                             ("P1", "fenxi:card")])
        self.told(engine, 0, "3D龙Z发动下载，获得吕布的【八卦阵】（spades:2）。")

    def test_the_person_s_whole_segment_where_no_card_place_is_laid_takes_the_hand(self) -> None:
        """The person's 段 asked whole (as a table seats the game): where the hero it names holds more hand cards
        than equipment the cards' place is not laid, and the answer is the seat alone -- read as such (2026-12-24:
        until then it was unpacked as two places and the answer came apart on the one the 段 did not lay)."""
        engine = seated(self.scene(TABLE))
        self.clear_hand(engine)
        self.give(engine, "AI2", "tao", "duel")
        route = Router({"xiazai:target": lambda request: option(request, value="AI2")})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xiazai:target"), ("P1", "fenxi:card")])
        self.assertEqual((self.kinds(engine, "P1"), self.kinds(engine, "AI2")), (["tao"], ["duel"]))
        self.told(engine, 0, "3D龙Z发动下载，获得吕布一张手牌。")

    def test_saying_no_takes_nothing(self) -> None:
        engine = self.scene(TABLE)
        self.clear_hand(engine)
        self.give(engine, "AI2", "tao", "duel")
        route = Router({"xiazai:target": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xiazai:target")])
        self.assertEqual(self.hand_count(engine, "P1"), 0)
        self.assertEqual(self.kinds(engine, "AI2"), ["tao", "duel"])

    def test_a_neighbour_is_a_target_too_the_range_condition_is_gone(self) -> None:
        """2026-12-27, the user's word (去掉范围条件): the skill named a seat outside the attack range alone, and in
        a three-seat game both other seats stand a distance 1 away and inside the bare range -- the ask almost never
        came (docs/PENDING_ISSUES.md 135).  Now any other seat that holds a card may be named: in a duel the
        neighbour is asked for and loses a hand card."""
        engine = self.scene(("porygonz", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "AI1", "tao", "duel")
        route = Router({"xiazai:target": FIRST, "fenxi:card": PASS})
        self.fired(engine, "preparation", "P1", route)
        self.assertEqual(self.asked(route), [("P1", "xiazai:target"), ("P1", "fenxi:card")])
        self.assertEqual(self.kinds(engine, "AI1"), ["tao"])                 # one of the two, at random
        self.told(engine, 0, "3D龙Z发动下载，获得关羽一张手牌。")


def pin_top(engine, *kinds: str) -> list[str]:
    """The top of the draw pile is exactly these kinds, first drawn first (``top`` cannot repeat a kind:
    it picks the same instance twice)."""
    draw = engine._zone("draw_pile").card_ids
    picked = []
    for kind in kinds:
        picked.append(next(cid for cid in draw if cid not in picked and engine.card_kind(cid) == kind))
    for cid in picked:
        draw.remove(cid)
    draw[0:0] = picked
    return picked


class FenxiTests(SkillCase):
    def marked(self) -> tuple[GameEngine, Router]:
        """3D龙Z draws two cards by 无中生有 and lays its spade 杀, face down, over 关羽."""
        engine = self.scene(("porygonz", "guanyu"))
        self.clear_hand(engine)
        spade = self.give(engine, "P1", "sha", suit="spades")[0]
        self.give(engine, "P1", "draw_two", "draw_two")
        self.clear_hand(engine, "AI1")                            # before the pin: a dealt card of its hand must not eat one
        pin_top(engine, "steal", "duel", "sha", "sha")            # both pairs the two 无中生有 draw are pinned
        route = Router({"fenxi:card": lambda request: option(request, value=spade),
                        "fenxi:target": lambda request: option(request, value="AI1")})
        self.acted(engine, "play:draw_two", route)
        return engine, route

    def test_a_card_obtained_outside_the_draw_phase_is_laid_face_down_over_another_hero_one_a_hero(self) -> None:
        engine, route = self.marked()
        self.assertEqual(self.kinds(engine, "P1"), ["draw_two", "steal", "duel"])    # the two drawn; the 杀 was laid
        self.assertEqual(self.asked(route), [("P1", "fenxi:card"), ("P1", "fenxi:target")])
        mark = self.pile(engine, "AI1", "analysis")[0]
        self.assertEqual(self.suit_of(engine, mark), "spades")
        self.assertEqual(engine.state.cards[mark].owner_id, "P1")          # seen by 3D龙Z alone
        self.assertEqual(engine.state.cards[mark].visibility, Visibility.OWNER_ONLY)
        self.told(engine, 0, "3D龙Z使用【无中生有】。", "3D龙Z发动分析，将一张手牌背面朝上置于关羽的武将牌上方。")
        route = Router({"fenxi:card": FIRST})
        self.acted(engine, "play:draw_two", route)                         # the only other hero carries a mark already
        self.assertEqual(self.asked(route), [])                            # one mark a hero: not asked
        self.assertEqual(self.kinds(engine, "P1"), ["steal", "duel", "sha", "sha"])
        self.assertEqual(len(self.pile(engine, "AI1", "analysis")), 1)

    def test_a_card_of_the_same_suit_used_by_the_marked_hero_is_void_and_the_mark_goes(self) -> None:
        engine, _ = self.marked()
        self.clear_hand(engine, "AI1")
        kill = self.give(engine, "AI1", "sha", suit="spades")[0]
        self.give(engine, "P1", "shan")
        self.top(engine, "steal", "duel")                         # the pair the 无中生有 draws is pinned
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"fenxi": YES})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.hp(engine, "P1"), 3)                          # it never came to the 闪
        self.assertEqual(self.kinds(engine, "P1"), ["draw_two", "steal", "duel", "shan"])
        self.assertEqual(self.asked(route), [("P1", "fenxi")])
        self.assertEqual(self.pile(engine, "AI1", "analysis"), ())
        self.told(engine, mark, "关羽使用【杀】。", "3D龙Z发动分析，令【杀】（spades:8）失效，弃置关羽武将牌上方的牌。", "【杀】失效。")

    def test_a_card_of_another_suit_goes_on_as_any_card_and_the_draw_phase_is_not_heard(self) -> None:
        engine, _ = self.marked()
        self.clear_hand(engine, "AI1")
        kill = self.give(engine, "AI1", "sha", suit="hearts")[0]
        self.give(engine, "P1", "shan")
        self.top(engine, "steal", "duel")                         # the pair the 无中生有 draws is pinned
        self.it_is_the_turn_of(engine, "AI1")
        mark = len(self.texts(engine))
        route = Router({"flash": FIRST})
        self.acted(engine, f"play:kill:{kill}:P1", route, seat="AI1")
        self.assertEqual(self.asked(route), [("P1", "flash")])             # 分析 is not asked
        self.assertEqual(self.kinds(engine, "P1"), ["draw_two", "steal", "duel"])
        self.assertEqual(len(self.pile(engine, "AI1", "analysis")), 1)     # the mark stays
        self.told(engine, mark, "关羽使用【杀】。", "【杀】已锁定3D龙Z为实际目标。", "3D龙Z打出或视为打出【闪】。")
        engine = self.scene(("porygonz", "guanyu"))
        self.clear_hand(engine)
        self.give(engine, "P1", "tao")
        pin_top(engine, "shan", "shan", "sha", "sha")             # the pair the draw phase takes; the pair before feeds the other turn
        route = Router({"xiazai:target": PASS})
        mark = len(self.texts(engine))
        self.finish_turn(engine, route)                                    # its next turn, the draw phase included
        # 下载 asks at the preparation now the range condition is gone (2026-12-27); declined here, it takes nothing
        self.assertEqual(self.asked(route), [("P1", "xiazai:target")])
        self.assertEqual(self.kinds(engine, "P1"), ["tao", "sha", "sha"])  # two drawn there, none laid
        self.told(engine, mark, "3D龙Z的回合结束。", "3D龙Z的回合开始。", "3D龙Z摸了2张牌。")

    def test_two_marks_in_all_laid_one_a_turn_and_the_holders_turn_end_clears_it(self) -> None:
        engine = self.scene(("porygonz", "guanyu", "simayi", "lvbu", "machao"))
        self.clear_hand(engine)
        first = self.give(engine, "P1", "sha", suit="spades")[0]
        second = self.give(engine, "P1", "shan", suit="hearts")[0]
        self.give(engine, "P1", "draw_two", "draw_two")
        self.clear_hand(engine, "AI1")
        route = Router({"fenxi:card": lambda request: option(request, value=first),
                        "fenxi:target": lambda request: option(request, value="AI1")})
        self.acted(engine, "play:draw_two", route)
        self.assertEqual(len(self.pile(engine, "AI1", "analysis")), 1)
        # once a turn: the same turn's next gain lays no mark
        route = Router({"fenxi:card": lambda request: option(request, value=second),
                        "fenxi:target": lambda request: option(request, value="AI2")})
        self.drive(engine, engine.obtain("P1", self.give(engine, "AI3", "tao")), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(len(self.pile(engine, "AI2", "analysis")), 0)
        # the next turn lays the second and last mark
        engine.state.turn_number += 1
        route = Router({"fenxi:card": lambda request: option(request, value=second),
                        "fenxi:target": lambda request: option(request, value="AI2")})
        self.drive(engine, engine.obtain("P1", self.give(engine, "AI3", "tao")), route)
        self.assertEqual(len(self.pile(engine, "AI2", "analysis")), 1)
        # 合计两张: no third mark however many cards are gained
        engine.state.turn_number += 1
        route = Router({"fenxi:card": FIRST})
        self.drive(engine, engine.obtain("P1", self.give(engine, "AI3", "tao")), route)
        self.assertEqual(self.asked(route), [])
        self.assertEqual(len(self.pile(engine, "AI3", "analysis")), 0)
        # the holder's turn end clears its 码
        mark = len(self.texts(engine))
        route = Router()
        self.fired(engine, "turn_ended", "AI1", route)                     # the holder's turn ends
        self.assertEqual(self.pile(engine, "AI1", "analysis"), ())
        self.assertEqual(len(self.pile(engine, "AI2", "analysis")), 1)     # the other holder keeps its own
        self.told(engine, mark, "3D龙Z发动分析，弃置关羽武将牌上方的牌。")

"""3D龙Z (porygonz)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

ANALYSIS = "analysis"


@register
class Xiazai(Skill):
    """下载: 回合开始阶段，你可指定一名你攻击距离以外的角色。若其手牌数大于装备区牌数，你获得其一张手牌；
    否则，你获得其装备区一张牌。"""

    id = "xiazai"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        """Whom, then their card where the two swap a slot, as the text says (2026-12-22, the user's rule: 遵从技能
        的顺序逻辑): for the person both in one 段 -- the seat, their card in the tray where its equipment is what
        the skill takes, 确定 -- and 取消 before that and nothing was taken.  Where the hand is what is taken (the
        hand's cards outnumber the equipment's) the card is drawn at random and there is no place for it.  A
        computer seat is asked whom (its way to choose none) and then the card, as it always was.  **2026-12-27,
        the user's word (去掉范围条件)**: the range condition is gone -- in a three-seat game both other seats stand
        a distance 1 away and inside the bare attack range, so the skill as written almost never had a target; now
        any other seat that holds a card may be named."""
        far = tuple(seat for seat in g.seats(others_of=ev.who) if g.hand(seat) or g.equipment(seat))
        if not far:
            return
        try:
            answer = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(f"{self.id}:target", self.name,
                           "回合开始阶段，可以指定一名其他角色：其手牌数大于装备区牌数则获得其一张手牌，否则获得其装备区一张牌。",
                           far, pick="enemy", asked={"optional": True, "want": True}),
                Slot.cards(f"{self.id}:card", self.name,
                           lambda before, named: f"获得{g.name(before[0][0])}装备区的一张牌。" if before and before[0] else "",
                           lambda before, named: None if not before or not before[0]
                           or (len(g.hand(before[0][0])) > len(g.equipment(before[0][0])) and g.hand(before[0][0]))
                           else g.equipment(before[0][0]),
                           category="take", pick="most"),
            )
        except Declined:
            return                                              # the person's 取消: nothing was taken
        seat = answer[0]
        chosen = answer[1] if len(answer) > 1 else ()      # the cards' place is laid only where it offers something
        if not seat:
            return                                              # the computer's way to choose none
        holder = seat[0]
        if len(g.hand(holder)) > len(g.equipment(holder)) and g.hand(holder):
            g.say(self, ev.who, f"获得{g.name(holder)}一张手牌", private=True)
            yield from g.obtain(ev.who, (g.state.random_stream.choice(g.hand(holder)),))
        elif chosen:
            g.say(self, ev.who, f"获得{g.name(holder)}的{g.card_word(chosen[0])}", (chosen[0],))
            yield from g.obtain(ev.who, chosen)


@register
class Fenxi(Skill):
    """分析: 每回合限一次，摸牌阶段外获得牌后，你可将一张手牌背面置于其他角色处，称为【码】（每人一张，
    合计两张）。其使用或打出同花色牌时，你可弃置【码】令此牌无效。其结束回合时弃置其【码】。"""

    id = "fenxi"

    def _laid(self, g, player_id: str) -> int:
        return sum(len(cards) for _, cards in g.with_pile(ANALYSIS))

    def on_cards_obtained(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, the seat, 确定 -- and 取消 before that and nothing was laid.  A computer seat is
        asked the card (its way to choose nothing among its options) and then whom, as it always was: the seat's
        place is not on the way where no card was laid."""
        if (ev.how == "draw_phase" or not g.hand(ev.who) or g.times_used(ev.who, self.id, "turn")
                or self._laid(g, ev.who) >= 2):
            return
        seats = tuple(seat for seat in g.seats(others_of=ev.who) if not g.pile(seat, ANALYSIS))
        if not seats:
            return
        try:
            answer = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:card", self.name, "可将一张手牌背面置于一名其他角色处，称为【码】（每人一张，合计两张）。",
                           g.hand(ev.who), category="put", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.seats(f"{self.id}:target", self.name, "置于一名其他武将牌上方。",
                           lambda before, named: seats if before and before[0] else None, pick="enemy"),
            )
        except Declined:
            return                                              # the person's 取消: nothing was laid
        card_id = answer[0]
        seat = answer[1] if len(answer) > 1 else ()        # the seat's place is laid only where a card was chosen
        if not card_id:
            return                                              # the computer's 不发动: the turn's use is not spent
        g.count_use(ev.who, self.id, "turn")
        if card_id and seat:
            g.say(self, ev.who, f"将一张手牌背面朝上置于{g.name(seat[0])}的武将牌上方")
            yield from g.to_pile(seat[0], ANALYSIS, card_id, face_down=True, seen_by=ev.who)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        """The holder's turn ends: its 码 goes to the discard pile."""
        seat = ev.player
        if seat == ev.who or g.finished or not g.alive(seat):
            return
        marks = g.pile(seat, ANALYSIS)
        if marks:
            g.say(self, ev.who, f"弃置{g.name(seat)}武将牌上方的牌", marks)
            yield from g.discard(marks)

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if ev.player == ev.who or not ev.cards:
            return
        marks = tuple(card_id for card_id in g.pile(ev.player, ANALYSIS)
                      if g.card_suit(card_id) == g.card_suit(ev.cards[0]))
        if not marks:
            return
        if (yield from g.ask_yes(self, ev.who, f"{g.name(ev.player)}使用或打出的牌与其武将牌上方的牌花色相同；可以令此牌失效，然后弃置其上方的牌。")):
            g.say(self, ev.who, f"令{g.card_word(ev.cards[0])}失效，弃置{g.name(ev.player)}武将牌上方的牌", marks)
            yield from g.discard(marks)
            ev.void = True

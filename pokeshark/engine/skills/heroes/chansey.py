"""吉利蛋 (chansey)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Qiyuan(Skill):
    """祈愿: 结束阶段，你可弃置一张红色牌，令一名角色获得【愿】（每人一枚）。其下个准备阶段移除【愿】：
    期间累计减少至少2点体力，则回复1点体力并摸一张牌；否则摸两张牌。"""

    id = "qiyuan"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, the seat, 确定 -- and 取消 before that and the wish was not made.  A computer
        seat is asked the card (its way to choose nothing among its options) and then whom, as it always was: the
        seat's place is not on the way where no card was paid."""
        if ev.player != ev.who:
            return
        red = tuple(card_id for card_id in g.areas(ev.who) if g.color(card_id) == "red")
        targets = tuple(seat for seat in g.seats() if not g.in_state(seat, "wish"))
        if not red or not targets:
            return
        try:
            answer = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:cost", self.name,
                           "结束阶段，可以弃置一张红色牌，令一名角色获得【愿】：其下个准备阶段移除之，期间累计减少至少2点体力，则回复1点体力并摸一张牌；否则摸两张牌。",
                           red, category="discard", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.seats(f"{self.id}:target", self.name, "令一名角色获得【愿】。",
                           lambda before, named: targets if before and before[0] else None, pick="ally"),
            )
        except Declined:
            return                                              # the person's 取消: the wish was not made
        card = answer[0]
        seat = answer[1] if len(answer) > 1 else ()        # the seat's place is laid only where a card was chosen
        if not card:
            return                                              # the computer's 不发动
        if not seat or g.finished:
            return
        yield from g.discard_of(ev.who, (card[0],), self)
        g.say(self, ev.who, f"{g.name(seat[0])}获得【愿】")
        g.set_flag(seat[0], "qiyuan", (ev.who, g.hp_of(seat[0])))
        g.set_state(seat[0], "wish", True)

    def on_turn_started(self, g, ev) -> AnyGenerator:
        """The wish settles as the holder's turn begins -- a breath before the preparation (the engine's
        preparation timing reaches only the holder's own skills, so the hearing one is this)."""
        asked = g.flag(ev.player, "qiyuan")
        if not asked:
            return
        g.set_flag(ev.player, "qiyuan", None)
        g.set_state(ev.player, "wish", False)
        g.say(self, asked[0], f"移除{g.name(ev.player)}的【愿】")
        if asked[1] - g.hp_of(ev.player) >= 2:
            g.say(self, asked[0], f"{g.name(ev.player)}累计减少了至少2点体力，回复1点体力并摸一张牌")
            yield from g.heal(ev.player, 1)
            if not g.finished:
                yield from g.draw(ev.player, 1, self.name)
        else:
            g.say(self, asked[0], f"{g.name(ev.player)}没有累计减少至少2点体力，摸两张牌")
            yield from g.draw(ev.player, 2, self.name)


@register
class Zhiyu(Skill):
    """治愈: 每轮限一次，拥有你的【愿】的角色进入濒死时，你可移除其【愿】，令其回复1点体力。"""

    id = "zhiyu"

    def rescue_option(self, g, dying_id: str, player_id: str) -> tuple[str, str] | None:
        """The rescue the skill offers where the dying player holds the 【愿】 and the round's one is not spent."""
        if not g.in_state(dying_id, "wish") or g.times_used(player_id, self.id, "round"):
            return None
        return ("zhiyu", f"治愈：移除其【愿】，令其回复1点体力")

    def rescue_apply(self, g, dying_id: str, player_id: str) -> AnyGenerator:
        g.count_use(player_id, self.id, "round")
        g.set_flag(dying_id, "qiyuan", None)
        g.set_state(dying_id, "wish", False)
        g.say(self, player_id, f"移除{g.name(dying_id)}的【愿】，回复1点体力")
        yield from g.heal(dying_id, 1)

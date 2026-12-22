"""花疗环环 (comfey)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


def wounded(g, hero_id: str, *, others_of: str | None = None) -> tuple[str, ...]:
    """The seats whose vigour is below what it may be (only others where ``others_of`` is named)."""
    seats = g.seats(others_of=others_of) if others_of else g.seats()
    return tuple(seat for seat in seats if g.alive(seat) and g.hp_of(seat) < g.max_hp_of(seat))


@register
class Yaowen(Skill):
    """妖吻: 对其他角色造成伤害后，你可令其选择：交给你一张牌，或令你指定的一名已受伤角色回复1点体力。
    结束阶段，若本回合未造成伤害，你可弃置一张红色牌，令一名其他角色回复1点体力。"""

    id = "yaowen"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source == ev.who:
            g.set_flag(ev.who, "yaowen_dealt", True, until="turn")
        for _ in range(int(ev.amount)):
            if not g.alive(ev.target) or not g.alive(ev.who) or g.finished:
                return
            hurt = wounded(g, ev.who)
            choices = [("give", f"交给{g.name(ev.who)}一张牌", "give")]
            if hurt:
                choices.append(("heal", f"令{g.name(ev.who)}指定的一名已受伤角色回复1点体力", "heal"))
            if not (yield from g.ask_yes(self, ev.who, f"对{g.name(ev.target)}造成了伤害；可以令其选择：交给你一张牌，或令你指定的一名已受伤角色回复1点体力。",
                                         want=bool(hurt))):
                continue
            taken = yield from g.ask_one(ev.target, g.prompt_of(self, ev.target, step="choose"), self.name, "选择一项执行。",
                                         tuple(choices), pick="heal")
            if taken == "heal":
                seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="heal"), self.name,
                                              "指定一名已受伤角色回复1点体力。", wounded(g, ev.who), pick="ally")
                if seat:
                    yield from g.heal(seat[0], 1)
            elif g.areas(ev.target):
                given = yield from g.ask_cards(ev.target, g.prompt_of(self, ev.target, step="give"), self.name,
                                               f"交给{g.name(ev.who)}一张牌。", g.areas(ev.target), category="give", pick="least")
                yield from g.obtain(ev.who, given)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, the seat, 确定 -- and 取消 before that and nothing was paid.  A computer seat is
        asked the card (its way to choose nothing among its options) and then whom, as it always was: the seat's
        place is not on the way where no card was paid."""
        if ev.player != ev.who or g.flag(ev.who, "yaowen_dealt"):
            return
        reds = g.cards_of(ev.who, color="red")
        others = wounded(g, ev.who, others_of=ev.who)
        if not reds or not others:
            return
        try:
            given, seat = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:cost", self.name, "本回合没有造成过伤害；可以弃置一张红色牌，令一名其他角色回复1点体力。",
                           reds, category="discard", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.seats(f"{self.id}:heal", self.name, "令一名其他角色回复1点体力。",
                           lambda before, named: others if before and before[0] else None, pick="ally"),
            )
        except Declined:
            return                                              # the person's 取消: nothing was paid
        if not given:
            return                                              # the computer's 不发动
        if not seat:
            return
        yield from g.discard_of(ev.who, given, self)
        g.say(self, ev.who, f"弃置一张红色牌，令{g.name(seat[0])}回复1点体力", given)
        yield from g.heal(seat[0], 1)

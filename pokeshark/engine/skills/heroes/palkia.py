"""帕路奇亚 (palkia): 裂空 and 亚空 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

MARKS = "liekong_marks"
"""The seats 裂空 keeps at a distance of 1 until their holder's next turn begins: a flag, read by the distance
query, replaced at the preparation."""


def _holder(g, skill_id: str) -> str | None:
    return next((seat for seat in g.seats() if skill_id in g.skills_of(seat)), None)


@register
class Liekong(Skill):
    """裂空: 准备阶段，你可选择至多两名其他角色，直至你下个回合开始，你计算与这些角色的距离视为1。当你对
    这些角色使用牌指定其为唯一目标时，你摸一张牌。"""

    id = "liekong"

    def on_preparation(self, g, ev) -> AnyGenerator:
        seat = ev.who
        g.set_flag(seat, MARKS, None)     # the marks last until the turn begins again: here they are taken back
        seats = tuple(item for item in g.seats(others_of=seat) if g.alive(item))
        if not seats:
            return
        chosen = yield from g.ask_seats(seat, g.prompt_of(self, seat, step="mark"), self.name,
                                        "可选择至多两名其他角色：至你下个回合开始，你与其距离视为1。", seats,
                                        least=0, most=2, optional=True, pick="enemy")
        if chosen:
            g.set_flag(seat, MARKS, tuple(chosen))
            g.say(self, seat, f"与{'、'.join(g.name(item) for item in chosen)}的距离视为1")

    def mod_distance(self, g, ev):
        marks = g.flag(ev.source, MARKS, ()) or ()
        if ev.source == ev.who and ev.target in marks and int(ev.value) > 1:
            return 1
        return ev.value

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if getattr(ev, "how", "") != "use" or not g.has(ev.player, "liekong"):
            return
        marks = g.flag(ev.player, MARKS, ()) or ()
        targets = tuple(getattr(ev, "targets", ()) or ())
        if len(targets) != 1 or targets[0] not in marks or not g.alive(ev.player):
            return
        g.say(self, ev.player, f"对{g.name(targets[0])}使用牌指定其为唯一目标，摸一张牌")
        yield from g.draw(ev.player, 1, self.name)


@register
class Yakong(Skill):
    """亚空: 每轮限一次，当与你距离不大于1的角色成为伤害牌的唯一目标时，你可弃置一张牌，将目标转移至另一名
    与你距离不大于1的合法角色。若转移后目标为你，此技能视为没有发动过。

    The retarget is ``said.target`` of ``card_targeted``, the way 魔装 turns a card (the 杀's own fire reads it
    back since this pack).  The legality of the new seat is the seat's being alive, not the card's user, and not
    the one it leaves.  The draft marks no 传说技 here: any Palkia acts, a leader is not asked."""

    id = "yakong"
    limit = "round"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if getattr(ev, "kind", "") not in ("sha", "duel"):
            return
        if not g.alive(ev.source) or not g.alive(ev.target) or ev.target == ev.source:
            return
        holder = _holder(g, "yakong")
        if holder is None or g.times_used(holder, self.id, "round"):
            return
        if holder == ev.target or not g.alive(holder) or g.distance(holder, ev.target) > 1:
            return
        others = tuple(seat for seat in g.seats()
                       if g.alive(seat) and seat not in (ev.target, ev.source)
                       and g.distance(holder, seat) <= 1)
        if not others:
            return
        cards = tuple(g.hand(holder)) + tuple(g.equipment(holder))
        if not cards:
            return
        try:
            card, seats = yield from g.ask_segment(
                self, holder,
                # the context tells the computer's rule for the card's place at whom the card is aimed and by whom
                # (``ai_wild._yakong_card``): it is asked for the card BEFORE the place of the seat, and has to know
                # whether any seat the card may be turned on to is one it may hurt (2026-12-29)
                Slot.cards(f"{self.id}:card", self.name, "弃置一张牌，将目标转移。", cards, category="use", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True},
                           context={"target_id": ev.target, "source_id": ev.source}),
                Slot.seats(f"{self.id}:seat", self.name, "转移至另一名与你距离不大于1的角色。",
                           lambda before, named: others if before and before[0] else None, pick="enemy", holds=True))
        except Declined:
            return                          # the person's 取消: nothing was paid and the use is not spent
        if not card or not seats:
            return                          # the computer's 不发动
        chosen = seats[0]
        g.say(self, holder, f"弃置【{g.kind_name(g.card_kind(card[0]))}】，将目标转移至{g.name(chosen)}", (card[0],))
        yield from g.discard((card[0],))
        ev.target = chosen                  # the fire reads it back where the card is resolved
        if chosen != holder:
            g.count_use(holder, self.id, "round")
        else:
            g.say(self, holder, "转移后目标为自己，此技能视为没有发动过")

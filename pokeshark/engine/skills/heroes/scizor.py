"""巨钳螳螂 (scizor)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

SWAP_OF = {"sha": "duel", "duel": "sha", "shan": "negate", "negate": "shan",
           "tao": "peach_garden", "peach_garden": "tao"}
"""What a card is swapped with: 杀 with 决斗, 闪 with 无懈可击, 桃 with 桃园结义."""

GROUP_OF = {kind: f"jishi:{index}" for index, kinds in
            enumerate((("sha", "duel"), ("shan", "negate"), ("tao", "peach_garden")))
            for kind in kinds}
"""Which pair a card belongs to: the pair is what 每组限一次 counts."""


def _swappable(kind_id: str) -> str:
    """The kind a card is swapped by: a 杀 of any of its kinds is the 杀 of its pair (火杀 and 雷杀 since
    2026-12-24, PENDING 125 -- they may be the 决斗, and a 决斗 asked as a 杀 may be answered with them)."""
    return "sha" if is_kill_kind(kind_id) else kind_id


@register
class Jishi(Skill):
    """技师: 你可将【杀】与【决斗】、【闪】与【无懈可击】、【桃】与【桃园结义】互相转化使用或打出。
    每组每回合限一次。以此法使用的【杀】不可被【闪】响应。"""

    id = "jishi"
    offensive = True

    def _left(self, g, player_id: str, card_id: str) -> bool:
        return g.times_used(player_id, GROUP_OF[_swappable(g.card_kind(card_id))], "turn") == 0

    def uses_as(self, g, player_id: str, card_id: str) -> tuple[str, ...]:
        kind = _swappable(g.card_kind(card_id))
        if kind in ("sha", "duel", "tao", "peach_garden") and self._left(g, player_id, card_id):
            return (SWAP_OF[kind],)
        return ()

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        source = SWAP_OF.get(kind)
        if source is None:
            return ()
        return tuple((card_id, f"{g.card_word(card_id)}当【{g.kind_name(kind)}】{'使用' if kind == 'tao' else '打出'}")
                     for card_id in g.areas(player_id) if _swappable(g.card_kind(card_id)) == source and self._left(g, player_id, card_id))

    def on_card_committed(self, g, ev) -> None:
        if ev.by == self.id and ev.cards:
            g.count_use(ev.who, GROUP_OF[_swappable(g.card_kind(ev.cards[0]))], "turn")
            g.set_flag(ev.who, "jishi_card", ev.cards[0], until="turn")

    def is_unavoidable(self, g, ev) -> bool:
        """The kill the skill used (a 决斗 card as the 杀) cannot be answered with a 闪."""
        return (ev.source == ev.who and ev.kind == "sha" and bool(ev.cards)
                and g.flag(ev.who, "jishi_card") == ev.cards[0])

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, GROUP_OF[_swappable(g.card_kind(card_id))], "turn")
        return card_id
        yield  # noqa: RUF029


@register
class Feidan(Skill):
    """飞弹: 限定技，准备阶段，你可弃置一张牌，对攻击范围内一名体力不大于你的其他角色造成1点伤害，
    然后结束回合。若其因此死亡，重置此技能。"""

    id = "feidan"
    kind = "limited"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, a seat, 确定 -- and 取消 before that and the skill was not used.  A computer
        seat is asked the card (its way to choose nothing among its options) and then whom, as it always was: the
        seat's place is not on the way where no card was paid."""
        if g.spent(ev.who, self.id) or not g.areas(ev.who):
            return
        targets = tuple(seat for seat in g.seats(others_of=ev.who) if g.in_attack_range(ev.who, seat)
                        and g.hp_of(seat) <= g.hp_of(ev.who))
        if not targets:
            return
        try:
            lost, seat = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:cost", self.name,
                           "准备阶段，可以弃一张牌，对攻击范围内一名体力不大于你的角色造成1点伤害，然后立即结束回合。",
                           g.areas(ev.who), category="discard", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.seats(f"{self.id}:target", self.name, "对一名体力不大于你的角色造成1点伤害。",
                           lambda before, named: targets if before and before[0] else None, pick="enemy"),
            )
        except Declined:
            return                                              # the person's 取消: the skill was not used
        if not lost:
            return                                              # the computer's 不发动: the awakening is not spent
        g.awaken(ev.who, self)
        yield from g.discard_of(ev.who, lost, self)
        died = True
        if seat and g.alive(seat[0]):
            died = not (yield from g.damage(ev.who, seat[0], 1, skill=self))
        g.end_turn_now()
        if died:
            g.reset_use(ev.who, self.id)

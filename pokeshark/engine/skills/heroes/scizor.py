"""巨钳螳螂 (scizor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

SWAPS = {"sha": "duel", "duel": "sha", "shan": "negate", "negate": "shan", "tao": "peach_garden", "peach_garden": "tao"}
"""What a card is swapped with: 杀 with 决斗, 闪 with 无懈可击, 桃 with 桃园结义."""


@register
class Jishi(Skill):
    """技师: 你可将以下对应的牌交换使用或打出：【杀】-【决斗】，【闪】-【无懈可击】，【桃】-【桃园结义】，
    每种交换方式每阶段限一次。你以此法使用或打出的牌不可被【闪】或【无懈可击】响应。"""

    id = "jishi"
    unanswerable = True
    offensive = True
    is_card_unanswerable = Skill.is_card_unanswerable

    def _left(self, g, player_id: str, card_id: str) -> bool:
        return g.times_used(player_id, f"{self.id}:{SWAPS[g.card_kind(card_id)]}", "play") == 0

    def uses_as(self, g, player_id: str, card_id: str) -> tuple[str, ...]:
        if g.card_kind(card_id) in ("sha", "tao") and self._left(g, player_id, card_id):
            return (SWAPS[g.card_kind(card_id)],)
        return ()

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        source = {value: key for key, value in SWAPS.items()}.get(kind)
        if source is None:
            return ()
        return tuple((card_id, f"{g.card_word(card_id)}当【{g.kind_name(kind)}】{'使用' if kind == 'tao' else '打出'}")
                     for card_id in g.areas(player_id) if g.card_kind(card_id) == source and self._left(g, player_id, card_id))

    def on_card_committed(self, g, ev) -> None:
        if ev.by == self.id and ev.cards:
            g.count_use(ev.who, f"{self.id}:{SWAPS[g.card_kind(ev.cards[0])]}", "play")
            g.set_flag(ev.who, "jishi_card", ev.cards[0], until="turn")

    def is_kill_unanswerable(self, g, ev) -> bool:
        """The 杀 the player has to give for the skill's 决斗 or 南蛮入侵 is an answer too, and may not be given."""
        return ev.source == ev.who and ev.card is not None and g.flag(ev.who, "jishi_card") == ev.card

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, f"{self.id}:{SWAPS[g.card_kind(card_id)]}", "play")
        return card_id
        yield  # noqa: RUF029


@register
class Feidan(Skill):
    """飞弹: 限定技，准备阶段，你可弃一张牌并对攻击范围内一名体力不大于你的角色造成一点伤害，然后立即
    结束回合。若目标因此死亡，则重置该技能。"""

    id = "feidan"
    kind = "limited"
    offensive = True

    def on_preparation(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id) or not g.areas(ev.who):
            return
        targets = tuple(seat for seat in g.seats(others_of=ev.who) if g.in_attack_range(ev.who, seat)
                        and g.hp_of(seat) <= g.hp_of(ev.who))
        if not targets:
            return
        if not (yield from g.ask_yes(self, ev.who, "准备阶段，可以弃一张牌，对攻击范围内一名体力不大于你的角色造成1点伤害，然后立即结束回合。")):
            return
        g.awaken(ev.who, self)
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name, "弃一张牌。", g.areas(ev.who),
                                      category="discard", pick="least")
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                      "对一名体力不大于你的角色造成1点伤害。", targets, pick="enemy")
        yield from g.discard_of(ev.who, lost, self)
        died = True
        if seat and g.alive(seat[0]):
            died = not (yield from g.damage(ev.who, seat[0], 1, skill=self))
        g.end_turn_now()
        if died:
            g.reset_use(ev.who, self.id)

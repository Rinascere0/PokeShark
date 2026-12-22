"""比克提尼 (victini): 热焰 pays a fresh price each game for its fire; 胜星 turns the prices paid into draws."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Reyan(Skill):
    """热焰: 出牌阶段限一次，你可选择本局未选择过的一项：①弃置一张牌；②失去1点体力；③翻面。
    然后对一名其他角色造成1点火焰伤害。若其因此死亡，你摸两张牌。"""

    id = "reyan"
    offensive = True
    ai_value = 46

    def ready(self, g, player_id: str) -> bool:
        return (not g.times_used(player_id, "reyan:use", "play") and g.alive(player_id)
                and len(g.flag(player_id, "reyan_taken") or ()) < 3
                and any(seat for seat in g.seats(others_of=player_id) if g.alive(seat)))

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if g.alive(seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if target_id is None or not g.alive(target_id) or g.times_used(player_id, "reyan:use", "play"):
            return
        taken = tuple(g.flag(player_id, "reyan_taken") or ())
        options = tuple((key, word, "pay") for key, word in
                        (("discard", "弃置一张牌"), ("vigour", "失去1点体力"), ("turn", "翻面"))
                        if key not in taken)
        if not options:
            return
        price = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="price"), self.name,
                                     "选择本局未选择过的一项。", options, pick=options[0][0])
        # counted once the price is chosen, not before the question: 取消 at it (the person's way out of a skill its
        # button started, 2026-12-21) spends no use
        g.count_use(player_id, "reyan:use", "play")
        g.set_flag(player_id, "reyan_taken", taken + (price,))
        if price == "discard":
            mine = g.areas(player_id)
            if mine:
                lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="cost"), self.name,
                                              "弃置一张牌。", mine, category="discard", pick="least")
                yield from g.discard_of(player_id, lost, self)
        elif price == "vigour":
            yield from g.lose_hp(player_id, 1, self.name)
            if g.finished or not g.alive(player_id):
                return
        else:
            g.turn_over(player_id)
        g.say(self, player_id, f"热焰：对{g.name(target_id)}造成1点火焰伤害")
        died = not (yield from g.damage(player_id, target_id, 1, skill=self, nature="fire"))
        if died and not g.finished and g.alive(player_id):
            yield from g.draw(player_id, 2, self.name)


@register
class Shengxing(Skill):
    """胜星: 出牌阶段限一次，你可失去1点体力或减1点体力上限，令至多X名角色各摸一张牌
    （X为【热焰】已选择的选项数）。"""

    id = "shengxing"

    def ready(self, g, player_id: str) -> bool:
        return not g.times_used(player_id, "shengxing:use", "play") and bool(g.flag(player_id, "reyan_taken"))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if g.times_used(player_id, "shengxing:use", "play"):
            return
        x = len(g.flag(player_id, "reyan_taken") or ())
        g.count_use(player_id, "shengxing:use", "play")
        paid = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="pay"), self.name, "选择一项。",
                                    (("vigour", "失去1点体力", "pay"), ("max", "减1点体力上限", "pay")), pick="max")
        if paid == "vigour":
            yield from g.lose_hp(player_id, 1, self.name)
            if g.finished or not g.alive(player_id):
                return
        else:
            g.reduce_max_hp(player_id, 1)
        targets = tuple(seat for seat in g.seats() if g.alive(seat))
        seats = yield from g.ask_seats(player_id, g.prompt_of(self, player_id, step="target"), self.name,
                                       f"令至多{min(x, len(targets))}名角色各摸一张牌。", targets,
                                       least=1, most=min(x, len(targets)), pick="ally")
        for seat in seats:
            yield from g.draw(seat, 1, self.name)

"""比克提尼 (victini): 热焰 pays a fresh price each game for its fire; 胜星 turns the prices paid into draws."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Reyan(Skill):
    """热焰: 出牌阶段限一次，你可选择本局未选择过的一项：①弃置一张牌；②失去1点体力；③翻面。
    然后对一名其他角色造成1点火焰伤害。若其因此死亡，你摸两张牌。"""

    id = "reyan"
    opens = True                             # the button opens it; its 段 asks the price, the card, the seats
    offensive = True
    ai_value = 46

    def ready(self, g, player_id: str) -> bool:
        return (not g.times_used(player_id, "reyan:use", "play") and g.alive(player_id)
                and len(g.flag(player_id, "reyan_taken") or ()) < 3
                and any(seat for seat in g.seats(others_of=player_id) if g.alive(seat)))

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if g.alive(seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The price, the card where the price is 弃置一张牌, and whom, as the text says (2026-12-21, the user's
        rule: 遵从技能的顺序逻辑): for the person all in one 段 -- 点「热焰」, the price, the card, a seat, 确定 --
        and 取消 before that and nothing was paid.  A computer names the seat with the button, as it always did,
        and is asked the price and the card; the use is counted once the price is chosen (取消 spends no use,
        2026-12-21)."""
        if g.times_used(player_id, "reyan:use", "play") or (target_id is not None and not g.alive(target_id)):
            return
        taken = tuple(g.flag(player_id, "reyan_taken") or ())
        options = tuple((key, word, "pay") for key, word in
                        (("discard", "弃置一张牌"), ("vigour", "失去1点体力"), ("turn", "翻面"))
                        if key not in taken)
        if not options:
            return
        (price, lost, seats) = yield from g.ask_segment(
            self, player_id,
            Slot.one(f"{self.id}:price", self.name, "选择本局未选择过的一项。", options, pick=options[0][0]),
            Slot.cards(f"{self.id}:cost", self.name, "弃置一张牌。",
                       lambda before, named: g.areas(player_id) if before and before[0] == ("discard",) else None,
                       category="discard", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此火焰伤害的目标。",
                       lambda before, named: self.targets(g, player_id), holds=True),
            seats=(target_id,) if target_id else ())
        if not price or not seats:
            return
        g.count_use(player_id, "reyan:use", "play")
        g.set_flag(player_id, "reyan_taken", taken + (price[0],))
        if price[0] == "discard":
            if lost:
                yield from g.discard_of(player_id, lost, self)
        elif price[0] == "vigour":
            yield from g.lose_hp(player_id, 1, self.name)
            if g.finished or not g.alive(player_id):
                return
        else:
            g.turn_over(player_id)
        g.say(self, player_id, f"热焰：对{g.name(seats[0])}造成1点火焰伤害")
        died = not (yield from g.damage(player_id, seats[0], 1, skill=self, nature="fire"))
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
        seats = yield from self._star_target(g, player_id, x, targets)
        for seat in seats:
            yield from g.draw(seat, 1, self.name)

    def _star_target(self, g, player_id: str, x: int, targets: tuple[str, ...]) -> AnyGenerator:
        """Whom the payment draws for, as one 段 of its own (2026-12-22, the user's rule: the choice after the
        payment is the 段 the 分水岭 leaves, asked 点名牌 → 确定; the payment has happened, so the 段 has no
        取消).  A computer seat is asked the seat as it always was."""
        (seats,) = yield from g.ask_segment(
            self, player_id,
            Slot.seats(g.prompt_of(self, player_id, step="target"), self.name,
                       f"令至多{min(x, len(targets))}名角色各摸一张牌。", targets,
                       least=1, most=min(x, len(targets)), pick="ally"),
            cancel=False,
        )
        return seats

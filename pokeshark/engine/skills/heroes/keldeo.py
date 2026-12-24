"""凯鲁迪欧 (keldeo)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Shenjian(Skill):
    """神剑: 使用【杀】指定目标后，你可令其中任意名目标改为打出【杀】而非【闪】响应此杀。
    每回合限一次，此法使用的【杀】造成过伤害后，你可摸一张牌。"""

    id = "shenjian"
    offensive = True

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or not is_kill_kind(ev.kind) or ev.how != "use" or not ev.targets
                or g.times_used(ev.who, "shenjian:mark", "turn") or not g.alive(ev.who)):
            return
        try:
            (chosen,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name,
                           "可以令其中任意名目标改以【杀】而非【闪】响应此【杀】。", ev.targets, least=1,
                           most=len(ev.targets), pick="enemy", asked={"optional": True, "want": True}),
            )
        except Declined:
            return                                      # 不发动: the turn's use is not spent
        if not chosen:
            return                                      # 不发动: the turn's use is not spent
        g.count_use(ev.who, "shenjian:mark", "turn")
        g.set_flag(ev.who, "shenjian_armed", True, until="resolution")
        for seat in chosen:
            g.set_flag(seat, "shenjian_mark", True, until="resolution")
            g.say(self, ev.who, f"神剑：{g.name(seat)}改以【杀】响应")

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or not g.flag(ev.who, "shenjian_armed")
                or g.times_used(ev.who, "shenjian:draw", "turn") or not g.alive(ev.who)):
            return
        g.count_use(ev.who, "shenjian:draw", "turn")
        if not (yield from g.ask_yes(self, ev.who, "此法使用的【杀】造成过伤害；可以摸一张牌。")):
            return
        yield from g.draw(ev.who, 1, self.name)

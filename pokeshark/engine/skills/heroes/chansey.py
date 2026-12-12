"""吉利蛋 (chansey)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Qiyuan(Skill):
    """祈愿: 回合结束时，你可以弃置一张红色基本牌并指定任意一名角色。该角色下一个回合开始时，若其在此期间
    共减少1点体力或以下，则摸一张牌；否则，回复一点体力。"""

    id = "qiyuan"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who:
            return
        red = g.cards_of(ev.who, category="basic", color="red")
        if not red:
            return
        if not (yield from g.ask_yes(self, ev.who, "回合结束时，可以弃置一张红色基本牌并指定一名角色：其下个回合开始时，若在此期间共减少1点体力或以下，摸一张牌；否则，回复一点体力。")):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name, "弃置一张红色基本牌。", red,
                                      category="discard", pick="least")
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name, "指定一名角色。",
                                      g.seats(), pick="ally")
        yield from g.discard_of(ev.who, lost, self)
        if seat:
            g.say(self, ev.who, f"祈愿{g.name(seat[0])}")
            g.set_flag(seat[0], "qiyuan", (ev.who, g.hp_of(seat[0])))
            g.set_state(seat[0], "wish", True)

    def on_turn_started(self, g, ev) -> AnyGenerator:
        asked = g.flag(ev.player, "qiyuan")
        if not asked or asked[0] != ev.who:
            return
        g.set_flag(ev.player, "qiyuan", None)
        g.set_state(ev.player, "wish", False)
        g.say(self, asked[0], f"{g.name(ev.player)}的祈愿结算")
        if asked[1] - g.hp_of(ev.player) <= 1:
            yield from g.draw(ev.player, 1, self.name)
        else:
            yield from g.heal(ev.player, 1)

"""宝石海星 (starmie)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Xunxing(Skill):
    """迅星: 锁定技，出牌阶段，当你使用【杀】时，若为你于该阶段使用的第一张牌则此【杀】不可被闪避。"""

    id = "xunxing"
    kind = "locked"

    def on_card_committed(self, g, ev) -> None:
        if ev.player == ev.who and g.in_own_turn(ev.who) and g.state.phase is GamePhase.PLAY:
            g.count_use(ev.who, "xunxing:cards", "play")

    def is_unavoidable(self, g, ev) -> bool:
        return (ev.source == ev.who and ev.kind == "sha" and g.in_own_turn(ev.who)
                and g.state.phase is GamePhase.PLAY and g.times_used(ev.who, "xunxing:cards", "play") == 1)


@register
class Faguang(Skill):
    """发光: 回合开始阶段，你可展示所有手牌，然后令攻击范围内所有角色选择一项执行：1.对你使用一张【杀】
    2.令你摸一张牌 3.获得你一张手牌并视为你对其使用一张【杀】。"""

    id = "faguang"

    def on_preparation(self, g, ev) -> AnyGenerator:
        if not g.hand(ev.who) or not (yield from g.ask_yes(self, ev.who, "回合开始阶段，可以展示所有手牌，令攻击范围内所有角色选择一项执行。")):
            return
        yield from g.show_hand(ev.who)
        for seat in g.seats(others_of=ev.who):
            if not g.alive(seat) or not g.alive(ev.who) or not g.in_attack_range(ev.who, seat):
                continue
            choices = []
            kills = tuple(card_id for card_id in g.cards_of(seat, kinds=("sha",), equipment=False)
                          if g.is_kill_target(seat, ev.who, card_id))
            if kills:
                choices.append(("sha", f"对{g.name(ev.who)}使用一张【杀】", "sha"))
            choices += [("draw", f"令{g.name(ev.who)}摸一张牌", "draw"),
                        ("take", f"获得{g.name(ev.who)}一张手牌，并视为对其使用一张【杀】", "take")]
            taken = yield from g.ask_one(seat, g.prompt_of(self, seat, step="choose"), self.name, "选择一项执行。",
                                         tuple(choices), pick="first")
            if taken == "sha" and kills:
                card_id = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="sha"), self.name,
                                                 f"对{g.name(ev.who)}使用一张【杀】。", kills, category="use", pick="least")
                if card_id:
                    yield from g.use_card(seat, card_id[0], (ev.who,))
            elif taken == "draw":
                yield from g.draw(ev.who, 1, self.name)
            elif taken == "take" and g.hand(ev.who) and g.alive(ev.who):
                given = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="take"), self.name,
                                               f"获得{g.name(ev.who)}的一张手牌。", g.hand(ev.who), category="take", pick="most")
                if given:
                    yield from g.obtain(seat, given)
                    if g.alive(ev.who) and g.alive(seat):
                        yield from g.use_as(seat, "sha", (), (ev.who,), skill=self, said=False)

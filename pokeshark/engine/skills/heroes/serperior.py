"""君主蛇 (serperior)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

NOT_A_LOSS = ("used", "played", "shown")
"""How a card left that is not losing it for 孤僻: used, played, or shown and taken back."""

CAP = 2
"""Each of the two effects acts at most twice a turn (the draft's 各效果每回合限两次)."""


def _under_cap(g, player_id: str, effect: str) -> bool:
    used = g.flag(player_id, f"gupi_{effect}") or 0
    return used < CAP


def _count(g, player_id: str, effect: str) -> None:
    used = g.flag(player_id, f"gupi_{effect}") or 0
    g.set_flag(player_id, f"gupi_{effect}", used + 1, until="turn")


@register
class Gupi(Skill):
    """孤僻: 锁定技，回合外，每次获得牌后弃置两张牌；每次不因使用或打出而失去牌后摸两张牌。各效果每回合
    限两次，且不因本技能产生的牌移动触发。
    The skill hears nothing of its own doing (the framework mutes a skill for its own timings), so the draws
    its losses bring and the discards its gains bring never feed it again."""

    id = "gupi"
    kind = "locked"

    def on_cards_obtained(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who) or not _under_cap(g, ev.who, "gain"):
            return
        mine = g.areas(ev.who)
        if not mine:
            return
        _count(g, ev.who, "gain")
        count = min(2, len(mine))
        lost = yield from g.ask_cards(ev.who, f"{self.id}:discard", self.name, f"回合外获得了牌；须弃置{count}张牌。", mine,
                                      least=count, most=count, category="discard", pick="least")
        g.say(self, ev.who, f"回合外获得牌，弃置{count}张牌")
        yield from g.discard_of(ev.who, lost)

    def on_card_left(self, g, ev) -> AnyGenerator:
        if g.in_own_turn(ev.who) or ev.how in NOT_A_LOSS or not _under_cap(g, ev.who, "loss"):
            return
        _count(g, ev.who, "loss")
        g.say(self, ev.who, f"失去{g.named(ev.cards)}，摸两张牌")
        yield from g.draw(ev.who, 2, self.name)

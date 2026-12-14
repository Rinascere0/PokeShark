"""迅捷虫 (accelgor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase

SAME_CAP = 2
"""How many cards after the first may be unanswerable for being of its category (the draft's 前两张)."""


@register
class Zhuanai(Skill):
    """专爱: 出牌阶段开始时，你可进入专爱状态至阶段结束：本阶段前两张与首张牌类别相同的牌，若仅有一个
    目标，则不可被响应；使用或打出其他类别的牌须额外弃置一张手牌。"""

    id = "zhuanai"

    def on_play_started(self, g, ev) -> AnyGenerator:
        # the play phase's start is only the owner's (only=), so nobody else hears it
        if not (yield from g.ask_yes(self, ev.who, "出牌阶段开始时，可进入专爱状态至阶段结束：本阶段前两张与首张牌类别相同的牌，仅有一个目标则不可被响应；其他类别的牌须额外弃置一张手牌。", want=True)):
            return
        g.set_flag(ev.who, "zhuanai", True, until="play")
        g.set_state(ev.who, "fanatic", True)
        g.say(self, ev.who, "进入专爱状态：本阶段前两张与首张牌类别相同的牌，仅有一个目标则不可被响应，其他类别的牌须额外弃置一张手牌")

    def on_play_ended(self, g, ev) -> None:
        g.set_state(ev.who, "fanatic", False)

    @staticmethod
    def _frame(g, ev) -> str | None:
        """``first``, ``same``, ``other`` or ``none``: how the card the player commits in its play phase stands to
        the first card of the phase (kept whether the skill was started or not: the first card is the first card)."""
        if ev.player != ev.who or not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY or not ev.cards:
            return None
        kind = g.card_category(ev.cards[0])
        first = g.flag(ev.who, "zhuanai_first")
        if first is None:
            g.set_flag(ev.who, "zhuanai_first", kind, until="play")
            return "first"
        return ("same" if kind == first else "other") if g.flag(ev.who, "zhuanai") else "none"

    def on_card_committed(self, g, ev) -> None:
        """Every card the player uses is written down with how it stands and how many it names; a card answered
        inside another's resolution (a 无懈可击 in a 决斗) lies above it, and goes first."""
        how = self._frame(g, ev)
        if how is None:
            return
        if how == "same":
            index = int(g.flag(ev.who, "zhuanai_same") or 0) + 1
            g.set_flag(ev.who, "zhuanai_same", index, until="play")
        else:
            index = 0
        stack = list(g.flag(ev.who, "zhuanai_stack") or ())
        stack.append((ev.cards[0], how, len(ev.targets or ()), index))
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if how == "same" and self._covered(g, ev.who):
            g.say(self, ev.who, "此牌与第一张牌类型相同且仅有一个目标，不可被响应")

    def _covered(self, g, player_id: str) -> bool:
        """The card above is one of the first two of its category after the first, and names one target alone.
        The index was counted at its commit: the stack only holds what is still being resolved."""
        stack = g.flag(player_id, "zhuanai_stack") or ()
        if not stack:
            return False
        _, how, targets, index = stack[-1]
        return how == "same" and 0 < index <= SAME_CAP and targets == 1

    def _live(self, g, player_id: str) -> bool:
        stack = g.flag(player_id, "zhuanai_stack") or ()
        return bool(stack) and stack[-1][1] == "same"

    def is_card_unanswerable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who) and self._covered(g, ev.who)

    def is_unavoidable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who) and self._covered(g, ev.who)

    def is_kill_unanswerable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who) and self._covered(g, ev.who)

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not ev.cards:
            return
        stack = list(g.flag(ev.who, "zhuanai_stack") or ())
        how = stack.pop()[1] if stack and stack[-1][0] == ev.cards[0] else None
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if how == "other" and g.flag(ev.who, "zhuanai") and g.hand(ev.who) and g.alive(ev.who):
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="owe"), self.name,
                                          "此牌与第一张牌类型不同；须额外弃置一张手牌。", g.hand(ev.who),
                                          category="discard", pick="least")
            yield from g.discard_of(ev.who, lost, self)

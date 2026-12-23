"""迅捷虫 (accelgor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase

SAME_CAP = 2
"""How many cards of the first card's category -- the first card itself counted -- may be unanswerable (the draft's 前两张)."""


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
        the first card of the phase (kept whether the skill was started or not: the first card is the first card).
        ``first`` is a covered card in its own right since the user's word of 2026-12-22: the first card is of its
        own category, so the draft's 前两张 count from it, and a covered card is one no seat may answer in any form
        (a 闪 of the hand, a judgement of the 八卦阵, the 护驾, the 无懈可击, the 杀 of a duel)."""
        if ev.player != ev.who or not g.in_own_turn(ev.who) or g.state.phase is not GamePhase.PLAY or not ev.cards:
            return None
        kind = g.card_category(ev.cards[0])
        first = g.flag(ev.who, "zhuanai_first")
        if first is None:
            g.set_flag(ev.who, "zhuanai_first", kind, until="play")
            return "first" if g.flag(ev.who, "zhuanai") else "none"
        if not g.flag(ev.who, "zhuanai"):
            return "none"
        return "same" if kind == first else "other"

    def on_card_committed(self, g, ev) -> None:
        """Every card the player uses is written down with how it stands and how many it names; a card answered
        inside another's resolution (a 无懈可击 in a 决斗) lies above it, and goes first."""
        how = self._frame(g, ev)
        if how is None:
            return
        if how in ("first", "same"):
            index = int(g.flag(ev.who, "zhuanai_same") or 0) + 1
            g.set_flag(ev.who, "zhuanai_same", index, until="play")
        else:
            index = 0
        stack = list(g.flag(ev.who, "zhuanai_stack") or ())
        stack.append((ev.cards[0], how, len(ev.targets or ()), index))
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if self._covered(g, ev.who):
            if how == "first":
                g.say(self, ev.who, "此牌是本阶段首张牌且仅有一个目标，不可被响应")
            else:
                g.say(self, ev.who, "此牌与第一张牌类型相同且仅有一个目标，不可被响应")

    def _covered(self, g, player_id: str) -> bool:
        """The card above is the phase's first, or one of the first two of its category, and names one target alone.
        The index was counted at its commit: the stack holds what is being resolved and what a question within it
        is still open for."""
        stack = g.flag(player_id, "zhuanai_stack") or ()
        if not stack:
            return False
        _, how, targets, index = stack[-1]
        return how in ("first", "same") and 0 < index <= SAME_CAP and targets == 1

    def _live(self, g, player_id: str) -> bool:
        stack = g.flag(player_id, "zhuanai_stack") or ()
        return bool(stack) and stack[-1][1] in ("first", "same")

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
        index = next((i for i in range(len(stack) - 1, -1, -1) if stack[i][0] == ev.cards[0]), None)
        how = None
        if index is not None:
            if any(entry[1] != "kept" for entry in stack[:index]):
                # a card used or answered inside another's resolution (the 杀 of a duel, of a borrowed sword) has
                # its question asked after it was committed and resolved: its entry stays on the stack till the
                # resolution it lies in ends, and that one's resolve takes it and everything above.  Only the top
                # is ever read, so what is kept is inert; the flags end with the phase all the same.
                if stack[index][1] == "other":
                    how = "other"           # the extra card is owed as the card settles, its question open
                    stack[index] = (stack[index][0], "kept", stack[index][2], stack[index][3])
            else:
                how = stack[index][1]       # the resolution is closed: it and what lay above go
                del stack[index:]
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if how == "other" and g.flag(ev.who, "zhuanai") and g.hand(ev.who) and g.alive(ev.who):
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="owe"), self.name,
                                          "此牌与第一张牌类型不同；须额外弃置一张手牌。", g.hand(ev.who),
                                          category="discard", pick="least")
            yield from g.discard_of(ev.who, lost, self)

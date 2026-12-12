"""迅捷虫 (accelgor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Zhuanai(Skill):
    """专爱: 出牌阶段，你可以获得如下效果直到阶段结束：若你使用或打出的牌与此阶段使用的第一张牌类型相同，
    此牌不可被响应；否则，你须额外弃一张牌。"""

    id = "zhuanai"
    limit = "play"

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        g.set_flag(player_id, "zhuanai", True, until="play")
        g.set_state(player_id, "fanatic", True)
        g.say(self, player_id, "本阶段使用或打出的牌与此阶段使用的第一张牌类型相同则不可被响应，否则须额外弃一张牌")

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
        """Every card the player uses is written down with how it stands; a card answered inside another's
        resolution (a 无懈可击 in a 决斗) lies above it, and goes first."""
        how = self._frame(g, ev)
        if how is None:
            return
        stack = list(g.flag(ev.who, "zhuanai_stack") or ())
        stack.append((ev.cards[0], how))
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if how == "same":
            g.say(self, ev.who, f"此牌与第一张牌类型相同，不可被响应")

    def _live(self, g, player_id: str) -> bool:
        stack = g.flag(player_id, "zhuanai_stack") or ()
        return bool(stack) and stack[-1][1] == "same"

    def is_card_unanswerable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who)

    def is_unavoidable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who)

    def is_kill_unanswerable(self, g, ev) -> bool:
        return ev.source == ev.who and self._live(g, ev.who)

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not ev.cards:
            return
        stack = list(g.flag(ev.who, "zhuanai_stack") or ())
        how = stack.pop()[1] if stack and stack[-1][0] == ev.cards[0] else None
        g.set_flag(ev.who, "zhuanai_stack", stack, until="play")
        if how == "other" and g.flag(ev.who, "zhuanai") and g.areas(ev.who) and g.alive(ev.who):
            owed = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="owe"), self.name,
                                          "此牌与第一张牌类型不同；须额外弃一张牌。", g.areas(ev.who),
                                          category="discard", pick="least")
            yield from g.discard_of(ev.who, owed, self)

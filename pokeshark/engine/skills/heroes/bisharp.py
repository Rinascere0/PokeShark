"""劈斩司令 (bisharp)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Tuxi(Skill):
    """突袭: 出牌阶段限一次，当你使用【杀】指定唯一目标时，你可选择其两张牌，双方各秘密选择其中至少一张。
    其弃置自己选择的牌。若双方共同选择的牌数为0，你可令此杀伤害+1或不可被响应；为1，你获得自己选择且
    未被其选择的牌（若有）；为2，此杀无效，你立即结束本阶段。"""

    id = "mixuan"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or ev.kind != "sha" or not g.in_own_turn(ev.who)
                or g.state.phase is not GamePhase.PLAY or g.times_used(ev.who, self.id, "play")):
            return
        cards = tuple(g.hand(ev.target)) + tuple(g.equipment(ev.target))
        if len(cards) < 2:
            return
        # which two of their cards, and which of them I pick in secret: one 段 -- 取消 is the skill not used (the
        # two cards are the question: exactly two, or 不发动 where it is asked one after the other)
        try:
            chosen, mine = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:cards", self.name,
                           f"可以使用突袭：选择{g.name(ev.target)}的两张牌，双方各秘密选择其中至少一张。", cards,
                           category="name", least=2, most=2,
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.cards(f"{self.id}:mine", self.name, "秘密选择其中至少一张。",
                           lambda before, named: tuple(before[0]) if before else None,
                           category="pick", least=1, most=2))
        except Declined:
            return
        if g.finished or len(chosen) < 2:
            return
        g.count_use(ev.who, self.id, "play")
        theirs = yield from g.ask_cards(ev.target, f"{self.id}:theirs", self.name,
                                        f"{g.name(ev.who)}使用了突袭：秘密选择其中至少一张。",
                                        tuple(chosen), category="pick", least=1, most=2)
        if g.finished:
            return
        g.say(self, ev.who, f"与{g.name(ev.target)}各秘密选择了牌")
        common = len(set(mine) & set(theirs))
        if theirs:
            g.say(self, ev.who, f"{g.name(ev.target)}弃置其选择的牌", tuple(theirs))
            yield from g.discard_of(ev.target, tuple(theirs), skill=self)
        if g.finished:
            return
        if common >= 2:
            g.set_flag(ev.who, "mixuan_kill", ("void", ev.cards[0] if ev.cards else None), until="play")
            g.say(self, ev.who, "此杀无效，立即结束出牌阶段")
            g.end_play_now()
        elif common == 1:
            won = tuple(card_id for card_id in mine if card_id not in theirs)
            if won:
                g.say(self, ev.who, f"获得自己选择且未被其选择的牌", won)
                yield from g.obtain(ev.who, won, self.name)
        else:
            taken = yield from g.ask_one(ev.who, f"{self.id}:free", self.name,
                                         "双方没有共同选择的牌：可令此杀伤害+1，或不可被响应。", (
                                             ("raise", "此杀伤害+1", "raise"), ("free", "此杀不可被响应", "free"),
                                             ("pass", "不用", "pass")), pick="most")
            if taken == "raise":
                g.set_flag(ev.who, "mixuan_kill", ("raise", ev.cards[0] if ev.cards else None), until="play")
                g.say(self, ev.who, "此杀伤害+1")
            elif taken == "free":
                g.set_flag(ev.who, "mixuan_kill", ("free", ev.cards[0] if ev.cards else None), until="play")
                g.say(self, ev.who, "此杀不可被响应")

    def on_card_committed(self, g, ev) -> None:
        """The mark is the one of the card being resolved: a new card clears the last one's."""
        if ev.player != ev.who:
            return
        if g.flag(ev.who, "mixuan_kill"):
            g.set_flag(ev.who, "mixuan_kill", None)

    def mod_damage_amount(self, g, ev) -> int:
        marked = g.flag(ev.who, "mixuan_kill")
        if ev.source != ev.who or not marked or marked[1] is None or not ev.cards or marked[1] != ev.cards[0]:
            return ev.value
        if marked[0] == "raise":
            return int(ev.value) + 1
        if marked[0] == "void":
            return 0
        return ev.value

    def is_unavoidable(self, g, ev) -> bool:
        marked = g.flag(ev.who, "mixuan_kill")
        return (ev.source == ev.who and marked is not None and marked[0] in ("free", "void")
                and marked[1] is not None and bool(ev.cards) and marked[1] == ev.cards[0])

"""宝石海星 (starmie)."""

from __future__ import annotations

from pokeshark.data.cards import SHA_KINDS, is_kill_kind
from pokeshark.engine.segments import Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Xunxing(Skill):
    """迅星: 锁定技，若出牌阶段首张使用牌为【杀】，此杀不可被【闪】响应。"""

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
    """发光: 准备阶段，你可展示所有手牌，令攻击范围内至多三名其他角色依次选择：①对你使用【杀】；
    ②令你摸一张牌；③获得你一张手牌，然后你视为对其使用【杀】。"""

    id = "faguang"

    def on_preparation(self, g, ev) -> AnyGenerator:
        if not g.hand(ev.who):
            return
        reach = tuple(seat for seat in g.seats(others_of=ev.who) if g.in_attack_range(ev.who, seat))
        named = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="who"), self.name,
                                       "准备阶段，可以展示所有手牌，令攻击范围内至多三名其他角色依次选择。", reach,
                                       optional=True, most=3, pick="most", want=True)
        if not named:
            return                                      # 不发动: the hand is not shown
        yield from g.show_hand(ev.who)
        for seat in named:
            if not g.alive(seat) or not g.alive(ev.who):
                continue
            yield from self._one_chooser(g, ev, seat)

    def _one_chooser(self, g, ev, seat: str) -> AnyGenerator:
        """What one named seat takes: its choice and, on two of the ways, which card -- one 段, and nothing to be
        got out of it, for the seat is to take one of what is offered.  The two card places stand apart: a 杀 is
        used, a hand card taken, and the two go by different words.  The seat holds the skill not: its prompts are
        named ask:发光 (prompt_of)."""
        choices = []
        kills = tuple(card_id for card_id in g.cards_of(seat, kinds=SHA_KINDS, equipment=False)
                      if g.is_kill_target(seat, ev.who, card_id))
        if kills:
            choices.append(("sha", f"对{g.name(ev.who)}使用一张【杀】", "sha"))
        choices += [("draw", f"令{g.name(ev.who)}摸一张牌", "draw")]
        if g.hand(ev.who):                # nothing to gain where the ones before took the hero's last card
            choices.append(("take", f"获得{g.name(ev.who)}一张手牌，然后其视为对你使用一张【杀】", "take"))
        taken, used, gained = yield from g.ask_segment(
            self, seat,
            # pick="side": the hint ranks nothing here -- the chooser's answer is the ai_wild rule's, by whose
            # side the hero stands on (2026-12-24: the hint's first choice struck the hero for a friend that
            # held a 杀, and let an enemy without one off)
            Slot.one(g.prompt_of(self, seat, step="choose"), self.name, "选择一项执行。", tuple(choices),
                     pick="side"),
            Slot.cards(g.prompt_of(self, seat, step="sha"), self.name, f"对{g.name(ev.who)}使用一张【杀】。",
                       lambda before, named: kills if before and before[0][0] == "sha" else None,
                       category="use", pick="least"),
            Slot.cards(g.prompt_of(self, seat, step="take"), self.name, f"获得{g.name(ev.who)}的一张手牌。",
                       lambda before, named: g.hand(ev.who) if before and before[0][0] == "take" else None,
                       category="take", pick="most"),
            cancel=False)
        if taken and taken[0] == "sha" and used:
            yield from g.use_card(seat, used[0], (ev.who,))
        elif taken and taken[0] == "draw":
            yield from g.draw(ev.who, 1, self.name)
        elif taken and taken[0] == "take" and gained:
            # the draft's ③: the chooser gains a card of the hero's hand, and then the HERO is deemed to use a 杀 at
            # the chooser.  Until 2026-12-16 the 杀 went the other way round (the chooser was deemed to use one at
            # the hero), and the line of the choice said so too.
            yield from g.obtain(seat, gained)
            if g.alive(ev.who) and g.alive(seat):
                yield from g.use_as(ev.who, "sha", (), (seat,), skill=self)

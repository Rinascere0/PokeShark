"""哲尔尼亚斯 (xerneas): 地控, the locked 妖精, and the legendary 永生 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, register

LIFE = "life"
"""The pile over the hero's card the 【生】 lie in (``data/marks.py``)."""

USED = "dikong_used"
"""Which of 地控's three choices the round has seen, as their numbers on a flag; cleared where the round begins."""


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


def _holder(g, skill_id: str) -> str | None:
    return next((seat for seat in g.seats() if skill_id in g.skills_of(seat)), None)


@register
class Dikong(Skill):
    """地控: 结束阶段，你可将至多三张牌置为【生】。在合理的时机，你可以弃置一张【生】，发动本轮未被选择的
    一项：1. 对一名濒死角色使用一张【桃】；2. 令命中的【杀】伤害+1；3. 令失去手牌的角色摸两张牌。

    The moments are the engine's: a dying seat of the table (``any_dying``), the 杀 that was not dodged
    (``card_hit``), and the hand cards the discard phase throws away (``hand_lost``)."""

    id = "dikong"

    def on_round_started(self, g, ev) -> None:
        for seat in g.seats():
            if g.has(seat, "dikong"):
                g.set_flag(seat, USED, None)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        seat = ev.player
        if not g.has(seat, "dikong") or not g.alive(seat):
            return
        every = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if not every:
            return
        # one to three, or the way out (``docs/CHANGELOG.md``): a card asked for none of would be chosen by nobody
        # -- the computer names none where the least is none -- and choosing none here is not setting any
        cards = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="life"), self.name,
                                       "可将至多三张牌置为【生】。", every, least=1, most=min(3, len(every)),
                                       optional=True, word="不置入", category="put", pick="least", want=True)
        if cards:
            g.say(self, seat, f"将{len(cards)}张牌置为【生】", tuple(cards))
            yield from g.to_pile(seat, LIFE, tuple(cards))

    def _spend_life(self, g, seat: str) -> AnyGenerator:
        life = g.pile(seat, LIFE)
        if not life:
            return None
        paid = life[0]
        g.say(self, seat, "弃置一张【生】", (paid,))
        yield from g.discard(paid)
        return paid

    def _may(self, g, seat: str, which: int) -> bool:
        return which not in (g.flag(seat, USED, ()) or ())

    def _mark(self, g, seat: str, which: int) -> None:
        used = tuple(g.flag(seat, USED, ()) or ())
        g.set_flag(seat, USED, (*used, which))

    def on_any_dying(self, g, ev) -> AnyGenerator:
        holder = _holder(g, "dikong")
        if holder is None or not g.alive(holder) or not self._may(g, holder, 1):
            return
        dying = ev.seat
        if g._player(dying).hp > 0:
            return                       # saved already by one that answered before (no seat is `alive` at 0)
        taos = [item for item in g.hand(holder) if g.card_kind(item) == "tao"]
        if not taos:
            return
        if not (yield from g.ask_yes(self, holder, f"可弃置一张【生】，对{g.name(dying)}使用一张【桃】。")):
            return
        if (yield from self._spend_life(g, holder)) is None:
            return
        self._mark(g, holder, 1)
        tao = taos[0]
        g.say(self, holder, f"对{g.name(dying)}使用一张【桃】", (tao,))
        yield from g.discard(tao)
        yield from g.heal(dying, 1, reason="tao", source_id=holder)

    def on_card_hit(self, g, ev) -> AnyGenerator:
        holder = _holder(g, "dikong")
        if holder is None or not g.alive(holder) or not self._may(g, holder, 2):
            return
        if not g.alive(ev.target):
            return
        if not (yield from g.ask_yes(self, holder, f"可弃置一张【生】，令此【杀】对{g.name(ev.target)}的伤害+1。")):
            return
        if (yield from self._spend_life(g, holder)) is None:
            return
        self._mark(g, holder, 2)
        ev.bonus = int(getattr(ev, "bonus", 0)) + 1

    def on_hand_lost(self, g, ev) -> AnyGenerator:
        holder = _holder(g, "dikong")
        if holder is None or not g.alive(holder) or not self._may(g, holder, 3):
            return
        seat = ev.player
        if not ev.count or not g.alive(seat):
            return
        if not (yield from g.ask_yes(self, holder, f"可弃置一张【生】，令{g.name(seat)}摸两张牌。")):
            return
        if (yield from self._spend_life(g, holder)) is None:
            return
        self._mark(g, holder, 3)
        yield from g.draw(seat, 2, self.name)


@register
class Yaojing(Skill):
    """妖精: 锁定技，准备阶段，若有【生】，你弃置所有【生】，然后选择一项：①摸等量的牌；②令至多等量的
    已受伤角色各回复1点体力。"""

    id = "yaojing"
    kind = "locked"

    def on_preparation(self, g, ev) -> AnyGenerator:
        seat = ev.who
        life = g.pile(seat, LIFE)
        if not life:
            return
        count = len(life)
        g.say(self, seat, f"弃置所有【生】（{count}张）", life)
        yield from g.discard(life)
        wounded = tuple(s for s in g.seats()
                        if g.alive(s) and g._player(s).hp < g._player(s).max_hp)
        options = (("draw", f"①摸{count}张牌", "draw"),)
        if wounded:
            options += (("heal", "②令已受伤角色各回复1点体力", "heal"),)
        answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="choose"), self.name,
                                      "选择一项。", options)
        if answer != "heal" or not wounded:
            yield from g.draw(seat, count, self.name)
            return
        chosen = yield from g.ask_seats(seat, g.prompt_of(self, seat, step="heal"), self.name,
                                        f"令至多{count}名已受伤角色各回复1点体力。", wounded,
                                        least=1, most=count, optional=True, pick="ally")
        for other in chosen or ():
            if g.alive(other) and g._player(other).hp < g._player(other).max_hp:
                yield from g.heal(other, 1, reason="skill")


@register
class Yongsheng(Skill):
    """永生 (传说技): 每轮限一次，其他卡洛斯角色结束阶段，其可将一张手牌置为你的【生】。若你因此拥有至少
    两张【生】，其回复1点体力。"""

    id = "yongsheng"
    kind = "legendary"
    limit = "round"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        holder = _holder(g, "yongsheng")
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.player
        if seat == holder or not g.alive(seat) or not g.alive(holder) or not _same_region(g, seat, holder):
            return
        hand = g.hand(seat)
        if not hand:
            return
        placed = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="place"), self.name,
                                        f"可将一张手牌置为{g.name(holder)}的【生】。", hand,
                                        category="put", pick="least", optional=True, word="不置入", want=True)
        if not placed:
            return
        card = placed[0]
        g.count_use(holder, self.id, "round")
        g.say(self, seat, f"将【{g.kind_name(g.card_kind(card))}】置为{g.name(holder)}的【生】", (card,))
        yield from g.to_pile(holder, LIFE, (card,))
        if len(g.pile(holder, LIFE)) >= 2 and g.alive(seat):
            yield from g.heal(seat, 1, reason="skill")

"""天蝎王 (gliscor)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

DU = "du"
SIDES = ("yang", "yin")


def side_of(g, player_id: str) -> str:
    return g.flag(player_id, "zhongdu_side") or "yang"


def _move_du(g, skill, frm: str, to: str) -> None:
    """The 毒 goes to another character: the state, the side and the 中毒 skill with it."""
    side = side_of(g, frm)
    g.set_state(frm, DU, False)
    g.set_flag(frm, "zhongdu_side", None)
    g.set_state(to, DU, True)
    g.set_flag(to, "zhongdu_side", side)
    if "zhongdu" in g.skills_of(frm):
        g.lose(frm, "zhongdu")
    g.gain(to, "zhongdu", quiet=True)


@register
class Duci(Skill):
    """毒刺: 游戏开始时，你获得唯一的【毒】，初始为阳。每回合限一次，对其他角色造成或受到其造成的伤害后，
    可将【毒】转移给该角色；若其已有【毒】，可收回至自己。持有者拥有【中毒】。"""

    id = "duci"

    def on_game_started(self, g, ev) -> None:
        if not g.in_state(ev.who, DU):
            g.set_state(ev.who, DU, True)
            g.set_flag(ev.who, "zhongdu_side", "yang")

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        # the hero dealt it: the other character is the event's target
        if ev.source != ev.who:
            return
        yield from self._at(g, ev, ev.target)

    def on_damaged(self, g, ev) -> AnyGenerator:
        # the hero took it (only=, so ev.who is the target): the other character is the source
        if ev.source in (None, ev.who):
            return
        yield from self._at(g, ev, ev.source)

    def _at(self, g, ev, other: str | None) -> AnyGenerator:
        if (other is None or not g.alive(other) or not g.alive(ev.who)
                or g.times_used(ev.who, self.id, "turn") or g.finished):
            return
        holds = g.in_state(other, DU)
        if not holds and not (yield from g.ask_yes(self, ev.who, f"可将【毒】转移给{g.name(other)}，其拥有【中毒】。")):
            return
        if holds and not (yield from g.ask_yes(self, ev.who, f"{g.name(other)}已有【毒】；可收回至自己。")):
            return
        g.count_use(ev.who, self.id, "turn")
        _move_du(g, self, ev.who if not holds else other, other if not holds else ev.who)
        g.say(self, ev.who, f"将【毒】{'收回至自己' if holds else '转移给' + g.name(other)}")


@register
class Zhongdu(Skill):
    """中毒: 锁定技，转换技，准备阶段，阳：弃置一张手牌，否则失去1点体力；阴：弃置一张装备区的牌，
    否则失去1点体力。
    The 毒疗 of the holder replaces the whole effect (the draft's 你的【中毒】改为).  The sides switch after
    the skill resolved, as the draft's 转换技 says."""

    id = "zhongdu"
    kind = "locked"

    def on_preparation(self, g, ev) -> AnyGenerator:
        # the engine fires the preparation with ``only=``: the holder's alone; the test helper fires it for
        # every holder at once, and only one character can hold the 【毒】
        if not g.in_state(ev.who, DU):
            return
        side = side_of(g, ev.who)
        heal = "duliao" in g.skills_of(ev.who)
        if heal:
            yield from self._healed(g, ev.who, side)
        else:
            yield from self._plain(g, ev.who, side)
        g.set_flag(ev.who, "zhongdu_side", SIDES[(SIDES.index(side) + 1) % 2])

    def _plain(self, g, player_id: str, side: str) -> AnyGenerator:
        word = "阳" if side == "yang" else "阴"
        zone, what = (g.hand(player_id), "手牌") if side == "yang" else (g.equipment(player_id), "装备区的牌")
        lost = None
        if zone:
            lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="pay"), self.name,
                                          f"【中毒】（{word}）：弃置一张{what}，否则失去1点体力。",
                                          zone, category="discard", optional=True, word="失去1点体力", pick="least")
        if lost:
            g.say(self, player_id, f"{word}：弃置{g.named(lost)}")
            yield from g.discard_of(player_id, lost)
        else:
            g.say(self, player_id, f"{word}：失去1点体力")
            yield from g.lose_hp(player_id, 1, self.name)

    def _healed(self, g, player_id: str, side: str) -> AnyGenerator:
        heal = g.skill_named("duliao")
        if side == "yang":
            g.say(heal, player_id, "【中毒】（阳）：摸一张牌")
            yield from g.draw(player_id, 1, self.name)
            return
        wears = tuple(card_id for seat in g.seats(others_of=player_id) for card_id in g.equipment(seat))
        if wears and (yield from g.ask_yes(heal, player_id, "【中毒】（阴）：可获得其他角色的一张装备牌。")):
            taken = yield from g.ask_cards(player_id, g.prompt_of(heal, player_id, step="take"), heal.name,
                                           "获得其一张装备牌。", wears, category="take", pick="least")
            if taken:
                g.say(heal, player_id, f"获得{g.card_word(taken[0])}", (taken[0],))
                yield from g.obtain(player_id, taken)
                return
        g.say(heal, player_id, "【中毒】（阴）：无合法装备牌，失去1点体力")
        yield from g.lose_hp(player_id, 1, self.name)


@register
class Duliao(Skill):
    """毒疗: 锁定技，你的【中毒】改为：阳，摸一张牌；阴，获得其他角色的一张装备牌。无合法装备牌时仍失去
    1点体力。  It does not act of itself: the 中毒 above reads it (the draft's 你的【中毒】改为)."""

    id = "duliao"
    kind = "locked"

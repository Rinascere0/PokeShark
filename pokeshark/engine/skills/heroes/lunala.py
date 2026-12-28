"""露奈雅拉 (lunala): 影盾, 影光, and the legendary 月轮 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region



@register
class Yingdun(Skill):
    """影盾: 锁定技，每轮首次将受到伤害时，若你未受伤，此伤害-1；若伤害因此被防止，你摸一张牌。"""

    id = "yingdun"
    kind = "locked"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        # the whole skill lives here: a damage brought to nothing is "prevented" before the engine's word, and the
        # per-seat `damaged` timing never hears one -- so the draw on the prevention is made at the same moment
        if ev.target != ev.who or g.times_used(ev.who, self.id, "round"):
            return
        if ev.prevented or int(ev.amount) <= 0:
            return
        me = g._player(ev.who)
        if me.hp < me.max_hp:
            return                        # 未受伤: the skill is the unwounded Lunala's
        g.count_use(ev.who, self.id, "round")
        ev.amount = int(ev.amount) - 1
        if int(ev.amount) <= 0:
            g.say(self, ev.who, "伤害被防止，摸一张牌")
            yield from g.draw(ev.who, 1, self.name)


@register
class Yingguang(Skill):
    """影光: 出牌阶段限一次，你可将一张黑色牌当【决斗】使用。此牌结算后，若你已受伤，你回复1点体力。"""

    id = "yingguang"
    limit = "play"
    """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the user's
    report of 盖欧卡's 根源 of the same shape)."""
    opens = True
    offensive = True
    ai_feature = "duel"

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not [item for item in g.hand(player_id) if g.color(item) == "black"]:
            return ()
        return g.seats(others_of=player_id)

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        blacks = [item for item in g.hand(player_id) if g.color(item) == "black"]
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "将一张黑色牌当【决斗】使用。", blacks, category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此【决斗】的目标。", lambda before, named: self.targets(g, player_id),
                       holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats:
            return
        yield from g.use_as(player_id, "duel", card[0], (seats[0],), skill=self)
        me = g._player(player_id)
        if me.hp < me.max_hp:
            g.say(self, player_id, "已受伤，回复1点体力")
            yield from g.heal(player_id, 1, reason="skill")


@register
class Yuelun(Skill):
    """月轮 (传说技): 每轮限一次，其他阿罗拉角色在其回合外使用或打出黑色牌后，其可摸一张牌，然后交给你一张牌。"""

    id = "yuelun"
    kind = "legendary"
    limit = "round"

    def on_card_committed(self, g, ev) -> AnyGenerator:
        holder = next((seat for seat in g.seats() if "yuelun" in g.skills_of(seat)), None)
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.player
        if seat == holder or seat == g.state.current_player_id or not g.alive(seat):
            return
        if ev.how not in ("use", "respond") or not ev.cards:
            return
        if not _same_region(g, seat, holder):
            return
        if not any(g.color(card_id) == "black" for card_id in ev.cards):
            return                       # a black card among those the seat used or played out of its turn
        if not (yield from g.ask_yes(self, seat, f"在回合外使用了黑色牌：可摸一张牌，然后交给{g.name(holder)}一张。")):
            return
        g.count_use(holder, self.id, "round")
        g.say(self, seat, f"在回合外使用了黑色牌：摸一张牌，然后交给{g.name(holder)}一张")
        yield from g.draw(seat, 1, self.name)
        hand = g.hand(seat)
        if not hand:
            return
        paid = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="give"), self.name,
                                      f"交给{g.name(holder)}一张手牌。", hand, category="give", pick="least")
        if paid:
            yield from g.obtain(holder, (paid[0],))

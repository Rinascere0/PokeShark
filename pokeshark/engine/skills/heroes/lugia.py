"""洛奇亚 (lugia): 深鳞, 气旋, and the legendary 海神 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


@register
class Shenlin(Skill):
    """深鳞: 锁定技，每轮限一次，若你未受伤，你将受到的伤害-1。"""

    id = "shenlin"
    kind = "locked"

    def mod_damage_amount(self, g, ev):
        if ev.target != ev.who or g.times_used(ev.who, self.id, "round"):
            return ev.value
        if int(ev.value) <= 0:
            return ev.value               # a query of the amount: nothing here of whether it is prevented
        me = g._player(ev.who)
        if me.hp < me.max_hp:
            return ev.value               # 未受伤: the skill is the unwounded Lugia's
        g.count_use(ev.who, self.id, "round")
        return int(ev.value) - 1


@register
class Qixuan(Skill):
    """气旋: 出牌阶段限一次，你可弃置一张黑色牌，视为对至多两名其他角色使用一张无距离限制且不计次数的
    【杀】。若本轮已发动【深鳞】，此杀结算后你摸一张牌。"""

    id = "qixuan"
    opens = True
    offensive = True
    ai_feature = "kill"

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not [item for item in g.hand(player_id) if g.color(item) == "black"]:
            return ()
        return g.seats(others_of=player_id)

    def most_targets(self, g, player_id: str) -> int:
        return 2

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        yield from self._use(g, player_id, (target_id,) if target_id else ())

    def use_seats(self, g, player_id: str, target_ids: tuple[str, ...]) -> AnyGenerator:
        """The seats came named with the action (the two of them, from the first click): none more is asked."""
        yield from self._use(g, player_id, tuple(dict.fromkeys(target_ids)))

    def _use(self, g, player_id: str, named: tuple[str, ...]) -> AnyGenerator:
        blacks = [item for item in g.hand(player_id) if g.color(item) == "black"]
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "弃置一张黑色牌，视为【杀】。", blacks, category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此【杀】的一至两名目标（无距离限制）。", self.targets(g, player_id),
                       pick="enemy", least=1, most=2, holds=True),
            seats=named)
        if not card or not seats:
            return
        chosen = tuple(seat for seat in seats if g.alive(seat))
        if not chosen:
            return
        g.say(self, player_id, f"弃置【{g.kind_name(g.card_kind(card[0]))}】，视为对{len(chosen)}名角色使用【杀】", (card[0],))
        fired = g.times_used(player_id, "shenlin", "round")
        yield from g.use_as(player_id, "sha", card[0], chosen, skill=self, counted=False)
        if fired and g.alive(player_id):
            yield from g.draw(player_id, 1, self.name)


@register
class Haishen(Skill):
    """海神 (传说技): 每轮限一次，其他城都角色将受到伤害时，你可弃置一张牌令伤害-1。若伤害因此被防止，
    其摸一张牌。"""

    id = "haishen"
    kind = "legendary"
    limit = "round"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        holder = next((seat for seat in g.seats() if "haishen" in g.skills_of(seat)), None)
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.target
        if seat == holder or not g.alive(seat) or ev.prevented or int(ev.amount) <= 0:
            return
        if not _same_region(g, seat, holder):
            return
        every = tuple(g.hand(holder)) + tuple(g.equipment(holder))
        if not every:
            return
        if not (yield from g.ask_yes(self, holder, f"可弃置一张牌，令{g.name(seat)}受到的伤害-1。")):
            return
        g.count_use(holder, self.id, "round")
        answer = yield from g.ask_one(holder, g.prompt_of(self, holder, step="pay"), self.name, "弃置一张牌。",
                                      tuple((f"pay:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard")
                                            for item in every))
        if not (isinstance(answer, str) and answer.startswith("pay:")):
            return                      # nothing else the ask may answer: treat any other word as a pass
        paid = answer.removeprefix("pay:")
        g.say(self, holder, f"弃置【{g.kind_name(g.card_kind(paid))}】，{g.name(seat)}受到的伤害-1", (paid,))
        yield from g.discard(paid)
        ev.amount = int(ev.amount) - 1
        if int(ev.amount) <= 0:
            # brought to nothing here is a prevented damage: the engine's word for one never reaches the
            # `damaged` timings, so the target's draw is made at the same moment (a damage another skill would
            # floor back up is not seen -- accepted, the floors are rare)
            g.say(self, holder, f"{g.name(seat)}受到的伤害被防止，其摸一张牌")
            yield from g.draw(seat, 1, self.name)

"""凤王 (hooh): 圣火, the limited 涅槃, and the legendary 虹羽 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, register


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


@register
class Shenghuo(Skill):
    """圣火: 每回合限一次，当你使用【杀】指定目标后，你可令此杀改为火【杀】。若此杀造成过伤害，你回复1点
    体力；若你未受伤，改为摸一张牌。"""

    id = "shenghuo"
    limit = "turn"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.kind != "sha" or ev.source != ev.who or not g.alive(ev.who)
                or g.times_used(ev.who, self.id, "turn")):
            return
        if not (yield from g.ask_yes(self, ev.who, "可令此【杀】改为火【杀】：造成过伤害后回复1点体力，未受伤则改为摸一张牌。")):
            return
        g.count_use(ev.who, self.id, "turn")
        g.set_flag(ev.who, "shenghuo", ev.target, until="turn")
        g.say(self, ev.who, "此【杀】改为火【杀】")

    def mod_damage_nature(self, g, ev):
        if ev.source == ev.who and g.flag(ev.who, "shenghuo") == ev.target:
            return "fire"
        return ev.value

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source != ev.who or g.flag(ev.who, "shenghuo") != ev.target:
            return
        g.set_flag(ev.who, "shenghuo_hit", True, until="turn")

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or ev.kind != "sha" or not g.flag(ev.who, "shenghuo"):
            return
        if g.flag(ev.who, "shenghuo_hit"):
            if g._player(ev.who).hp < g._player(ev.who).max_hp:
                g.say(self, ev.who, "此【杀】造成过伤害，回复1点体力")
                yield from g.heal(ev.who, 1, reason="skill")
            else:
                g.say(self, ev.who, "此【杀】造成过伤害，摸一张牌")
                yield from g.draw(ev.who, 1, self.name)


@register
class Niepan(Skill):
    """涅槃: 限定技，进入濒死时，你可弃置所有手牌及装备牌，将体力回复至2点，然后摸两张牌。"""

    id = "niepan"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, "濒死时，可弃置所有手牌及装备牌，将体力回复至2点，然后摸两张牌。")):
            return
        g.awaken(ev.who, self)
        every = tuple(g.hand(ev.who)) + tuple(g.equipment(ev.who))
        if every:
            g.say(self, ev.who, f"弃置{len(every)}张牌", every)
            yield from g.discard(every)
        g.set_hp(ev.who, 2)              # back from the brink before the draws
        g.say(self, ev.who, "体力回复至2点")
        yield from g.draw(ev.who, 2, self.name)


@register
class Hongyu(Skill):
    """虹羽 (传说技，限定技): 其他城都角色进入濒死时，你可失去1点体力，令其将体力回复至1点并摸一张牌。"""

    id = "hongyu"
    kind = "legendary"

    def on_any_dying(self, g, ev) -> AnyGenerator:
        # the whole table hears another seat's dying (the per-seat `dying` carries its seat alone)
        holder = next((seat for seat in g.seats() if "hongyu" in g.skills_of(seat)), None)
        if holder is None or not g.leads(holder) or g.spent(holder, self.id):
            return
        seat = ev.seat
        if seat == holder or not _same_region(g, seat, holder):
            return
        if not (yield from g.ask_yes(self, holder, f"可失去1点体力，令{g.name(seat)}将体力回复至1点并摸一张牌。")):
            return
        g.awaken(holder, self)
        g.say(self, holder, f"失去1点体力，令{g.name(seat)}回复至1点")
        yield from g.lose_hp(holder, 1, reason="skill")
        if not g.alive(holder):
            return                       # the cost may fell the holder: their own dying runs first
        g.set_hp(seat, 1)
        yield from g.draw(seat, 1, self.name)

"""顿甲 (donphan)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


def in_range(g, player_id: str) -> tuple[str, ...]:
    return tuple(seat for seat in g.seats(others_of=player_id) if g.in_attack_range(player_id, seat))


@register
class Dizhen(Skill):
    """地震: 限定技，出牌阶段，你可以令攻击范围内所有其他角色受到一点无来源的伤害，然后若其中有角色体力
    比你少，你须减一点体力。  After 坚硬 went off any of them may be left out, and the one of them with the most
    vigour takes 2."""

    id = "dizhen"
    kind = "limited"
    offensive = True

    def ready(self, g, player_id: str) -> bool:
        return bool(in_range(g, player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        targets = in_range(g, player_id)
        boosted = bool(g.flag(player_id, "dizhen_more"))
        g.set_flag(player_id, "dizhen_more", None)
        if boosted and len(targets) > 1:
            spared = yield from g.ask_seats(player_id, g.prompt_of(self, player_id, step="spare"), self.name,
                                            "可以取消任意名目标。", targets, least=0, most=len(targets), pick="ally",
                                            word="不取消")
            targets = tuple(seat for seat in targets if seat not in spared)
        g.say(self, player_id, "令攻击范围内的角色受到无来源的伤害")
        weaker = any(g.hp_of(seat) < g.hp_of(player_id) for seat in targets)   # 发动时: who is weaker now
        strongest = max((g.hp_of(seat) for seat in targets), default=0)
        two = next((seat for seat in targets if g.hp_of(seat) == strongest), None)        # one of the strongest
        for seat in g.seats(others_of=player_id):
            if seat in targets and g.alive(seat):
                yield from g.damage(None, seat, 2 if boosted and seat == two else 1, skill=self)
            if g.finished:
                return
        if weaker and g.alive(player_id):
            yield from g.lose_hp(player_id, 1, self.id)


@register
class Jianying(Skill):
    """坚硬: 限定技，当你将受到一次不小于你体力值的伤害时，你可取消之，将体力降为1，并对伤害来源造成同样
    的伤害。然后重置【地震】，并且【地震】可以取消任意名目标，目标中体力最多的角色将受到2点伤害。"""

    id = "jianying"
    kind = "limited"
    offensive = True

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or g.spent(ev.who, self.id) or int(ev.amount) < g.hp_of(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, f"将受到{ev.amount}点伤害；可以取消之，将体力降为1，并对伤害来源造成同样的伤害。")):
            return
        g.awaken(ev.who, self)
        amount, source = int(ev.amount), ev.source
        g.say(self, ev.who, "取消这次伤害，将体力降为1，重置【地震】")
        ev.prevented = True
        g.set_hp(ev.who, 1)
        g.reset_use(ev.who, "dizhen")
        g.set_flag(ev.who, "dizhen_more", True)
        if source is not None and source != ev.who and g.alive(source):
            yield from g.damage(ev.who, source, amount, skill=self)

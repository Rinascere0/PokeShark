"""齿轮怪 (klinklang)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

CHI = "chi"


def teeth_of(g, player_id: str) -> int:
    return int(g.flag(player_id, "chi") or 0)


@register
class Huandang(Skill):
    """换挡: 锁定技，游戏开始时获得两个【齿】。准备阶段，若【齿】不少于2，你可执行一个额外出牌阶段；
    若不少于1，你摸一张牌。"""

    id = "huandang"
    kind = "locked"

    def on_game_started(self, g, ev) -> None:
        if not g.in_state(ev.who, CHI):
            g.set_state(ev.who, CHI, True)
            g.set_flag(ev.who, "chi", 2)

    def on_preparation(self, g, ev) -> AnyGenerator:
        teeth = teeth_of(g, ev.who)
        if teeth >= 2 and (yield from g.ask_yes(self, ev.who, "【齿】不少于2；可执行一个额外出牌阶段。")):
            g.extra_play_phase(ev.who)
            g.say(self, ev.who, "执行一个额外出牌阶段")
        if teeth >= 1:
            g.say(self, ev.who, "【齿】不少于1，摸一张牌")
            yield from g.draw(ev.who, 1, self.name)


@register
class Feipan(Skill):
    """飞盘: 出牌阶段，你可移除任意数量的【齿】（至少一个），对一名其他角色造成等量伤害。"""

    id = "feipan"
    offensive = True
    ai_value = 40

    def ready(self, g, player_id: str) -> bool:
        return teeth_of(g, player_id) >= 1

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return g.seats(others_of=player_id) if teeth_of(g, player_id) >= 1 else ()

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        teeth = teeth_of(g, player_id)
        if teeth < 1 or target_id is None or not g.alive(target_id):
            return
        taken = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="how"), self.name,
                                     "移除几枚【齿】？", tuple((str(n), f"{n}枚【齿】", "how") for n in range(1, teeth + 1)),
                                     pick=str(teeth))
        count = int(taken) if str(taken).isdigit() else 1
        if not 1 <= count <= teeth:
            count = 1
        g.set_flag(player_id, "chi", teeth - count)
        if teeth - count < 1:
            g.set_state(player_id, CHI, False)
        g.say(self, player_id, f"移除{count}枚【齿】，对{g.name(target_id)}造成{count}点伤害")
        yield from g.damage(player_id, target_id, count, skill=self)

"""齿轮怪 (klinklang)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

CHI = "chi"


def teeth_of(g, player_id: str) -> int:
    return int(g.flag(player_id, "chi") or 0)


@register
class Huandang(Skill):
    """换挡: 锁定技，游戏开始时获得两个【齿】。准备阶段，若【齿】不少于2，你可执行一个额外出牌阶段；
    若不少于1，你摸一张牌。

    The draft's 准备阶段 is the turn's beginning: the draw comes first, then the extra play phase, and the
    turn's own judgement, draw and play follow it (2026-12-18, the user's word: 先摸1牌，然后额外的出牌阶段，
    然后正式的判定、摸牌、出牌。即准备阶段，是回合开始阶段的意思).  Until today the queued extra play was
    silently dropped -- the engine's guard read the play phase only -- and no extra play ever came."""

    id = "huandang"
    kind = "locked"

    def on_game_started(self, g, ev) -> None:
        if not g.in_state(ev.who, CHI):
            g.set_state(ev.who, CHI, True)
            g.set_flag(ev.who, "chi", 2)

    def on_preparation(self, g, ev) -> AnyGenerator:
        teeth = teeth_of(g, ev.who)
        # the running order is the draft's as the user read it (2026-12-18): draw one first, then the extra play
        # phase -- so the queue is made after the draw, though the question is asked before either
        wants_play = teeth >= 2 and (yield from g.ask_yes(self, ev.who, "【齿】不少于2；可执行一个额外出牌阶段。"))
        if teeth >= 1:
            g.say(self, ev.who, "【齿】不少于1，摸一张牌")
            yield from g.draw(ev.who, 1, self.name)
        if wants_play:
            g.extra_play_phase(ev.who)
            g.say(self, ev.who, "执行一个额外出牌阶段")


@register
class Feipan(Skill):
    """飞盘: 出牌阶段，你可移除任意数量的【齿】（至少一个），对一名其他角色造成等量伤害。"""

    id = "feipan"
    opens = True                             # the button opens it; its 段 asks how many, then the seats
    offensive = True
    ai_value = 40

    def ready(self, g, player_id: str) -> bool:
        return teeth_of(g, player_id) >= 1

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return g.seats(others_of=player_id) if teeth_of(g, player_id) >= 1 else ()

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """How many teeth and whom, as the text says (2026-12-21, the user's rule: 遵从技能的顺序逻辑): for the
        person both in one 段 -- 点「飞盘」, the teeth, a seat, 确定 -- and 取消 before that and nothing came off.
        A computer names the seat with the button, as it always did, and is asked how many."""
        teeth = teeth_of(g, player_id)
        if teeth < 1 or (target_id is not None and not g.alive(target_id)):
            return
        taken, seats = yield from g.ask_segment(
            self, player_id,
            Slot.one(f"{self.id}:how", self.name, "移除几枚【齿】？",
                     tuple((str(n), f"{n}枚【齿】", "how") for n in range(1, teeth + 1)), pick=str(teeth)),
            Slot.seats(f"{self.id}:seat", self.name, "选择此伤害的目标。", lambda before, named: self.targets(g, player_id),
                       holds=True),
            seats=(target_id,) if target_id else ())
        if not taken or not seats:
            return
        count = int(taken[0]) if str(taken[0]).isdigit() else 1
        if not 1 <= count <= teeth:
            count = 1
        g.set_flag(player_id, "chi", teeth - count)
        if teeth - count < 1:
            g.set_state(player_id, CHI, False)
        g.say(self, player_id, f"移除{count}枚【齿】，对{g.name(seats[0])}造成{count}点伤害")
        yield from g.damage(player_id, seats[0], count, skill=self)

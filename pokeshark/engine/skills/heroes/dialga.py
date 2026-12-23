"""帝牙卢卡 (dialga): 时光, 回溯, and the legendary 时律 (the pack L00).

时光 and 回溯 are the engine's own windows: the turn turns a phase into the one before it, and the skip of the
draw is a flag the draw reads (``engine/gameplay.py``) -- the phases are the turn engine's own sequence, and no
timing stands between them.  The skill of the data carries neither handler nor button; the windows are asked
where the phase begins."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, register


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


def _holder(g, skill_id: str) -> str | None:
    return next((seat for seat in g.seats() if skill_id in g.skills_of(seat)), None)


@register
class Shiguang(Skill):
    """时光: 每轮限一次，当你将执行某个阶段时，你可改为执行其上一个阶段。"""

    id = "shiguang"
    limit = "round"


@register
class Huisu(Skill):
    """回溯: 每轮限一次，当你将受到伤害时，你可令此伤害-1，然后跳过下个摸牌阶段。"""

    id = "huisu"
    limit = "round"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.prevented or int(ev.amount) <= 0:
            return
        if g.times_used(ev.who, self.id, "round"):
            return
        if not (yield from g.ask_yes(self, ev.who, "可令此伤害-1，然后跳过下个摸牌阶段。")):
            return
        g.count_use(ev.who, self.id, "round")
        ev.amount = int(ev.amount) - 1
        g.set_flag(ev.who, "huisu_skip_draw", True)


@register
class Shilv(Skill):
    """时律 (传说技): 每轮限一次，其他神奥角色结束阶段，其可弃置一张牌，令你选择：①其立即执行一个额外出牌
    阶段；②你与其各摸一张牌。

    The extra play goes on the engine's own queue, taken where the seat's next turn begins (the queue is
    consumed there; a play asked for at the end phase has no phase of its own to run in)."""

    id = "shilv"
    kind = "legendary"
    limit = "round"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        holder = _holder(g, "shilv")
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.player
        if seat == holder or not g.alive(seat) or not g.alive(holder) or not _same_region(g, seat, holder):
            return
        every = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if not every:
            return
        answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="pay"), self.name,
                                      "可弃置一张牌。",
                                      tuple((f"pay:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard")
                                            for item in every) + (("pass", "不发动", "pass"),))
        if not (isinstance(answer, str) and answer.startswith("pay:")):
            return
        paid = answer.removeprefix("pay:")
        g.count_use(holder, self.id, "round")
        g.say(self, seat, f"弃置【{g.kind_name(g.card_kind(paid))}】", (paid,))
        yield from g.discard(paid)
        choice = yield from g.ask_one(holder, g.prompt_of(self, holder, step="choose"), self.name,
                                      "选择其一。",
                                      (("extra", f"①{g.name(seat)}执行一个额外出牌阶段", "first"),
                                       ("draw", "②你与其各摸一张牌", "first")))
        if choice == "extra":
            g.say(self, holder, f"{g.name(seat)}将于下个回合开始时执行一个额外出牌阶段")
            g.extra_play_phase(seat)
        elif choice == "draw":
            yield from g.draw(holder, 1, self.name)
            if g.alive(seat):
                yield from g.draw(seat, 1, self.name)

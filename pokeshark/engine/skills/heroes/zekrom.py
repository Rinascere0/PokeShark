"""捷克罗姆 (zekrom): the mission 理想, 雷击, and the legendary 信念 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

MARKS = "lixiang_marks"
"""The 梦 of 理想, as a count (a flag): gained by the draw of the preparation, spent one at a damage or a card
use, lost with the skill where any are left at the turn's end.  The state ``dream`` rides on it so a page shows
the mark; how many are on is in the log lines."""

FIRED = "lixiang_fired"
"""理想 was activated this turn (the preparation drew): 雷击's 杀 then does not count toward the limit."""

TASK = "xinian_task"
DONE = "xinian_done"
"""The task 信念 laid on another Unova seat this turn, and that the seat has done it (kept only once it has: a
flag holds nothing that is false).  Cleared where the seat's turn ends, either way."""


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


def _holder(g, skill_id: str) -> str | None:
    return next((seat for seat in g.seats() if skill_id in g.skills_of(seat)), None)


def _set_marks(g, seat: str, value: int) -> None:
    g.set_flag(seat, MARKS, max(0, int(value)))
    if value > 0:
        g.set_state(seat, "dream", True)
    else:
        g.set_state(seat, "dream", False)


@register
class Lixiang(Skill):
    """理想: 使命技：准备阶段，你可以将手牌摸至上限，然后获得X个“梦”标记（X为摸牌数量）。当你造成伤害，
    或使用牌时，弃置一个“梦”标记。失败：回合结束时，若你有“梦”标记，失去【理想】。

    The draft's 使用第x张牌 names an x the revised text has no list for: read as every use spending one 梦
    (``docs/CHANGELOG.md``)."""

    id = "lixiang"
    kind = "mission"

    def on_preparation(self, g, ev) -> AnyGenerator:
        seat = ev.who
        cap = int(g.modify("hand_limit", g._player(seat).hp, player=seat))
        missing = cap - len(g.hand(seat))
        if missing <= 0:
            return
        if not (yield from g.ask_yes(self, seat, f"可将手牌摸至上限（{missing}张），然后获得等量的“梦”标记。")):
            return
        drawn = yield from g.draw(seat, missing, self.name)
        gained = len(drawn) if isinstance(drawn, tuple) else missing
        g.set_flag(seat, FIRED, True, until="turn")
        _set_marks(g, seat, int(g.flag(seat, MARKS, 0)) + gained)
        g.say(self, seat, f"获得{gained}个“梦”标记（现有{g.flag(seat, MARKS, 0)}个）")

    def _spend(self, g, seat: str, why: str) -> None:
        marks = int(g.flag(seat, MARKS, 0))
        if marks <= 0:
            return
        _set_marks(g, seat, marks - 1)
        g.say(self, seat, f"弃置一个“梦”标记（余{marks - 1}个）：{why}")

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who and g.has(ev.who, "lixiang"):
            self._spend(g, ev.who, "造成伤害")

    def on_card_committed(self, g, ev) -> None:
        if getattr(ev, "how", "") != "use" or not g.has(ev.player, "lixiang"):
            return
        self._spend(g, ev.player, "使用牌")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if not g.has(ev.player, "lixiang"):
            return
        marks = int(g.flag(ev.player, MARKS, 0))
        if marks <= 0:
            return
        g.say(self, ev.player, f"回合结束仍有{marks}个“梦”标记，失去【理想】")
        g.lose(ev.player, "lixiang")
        _set_marks(g, ev.player, 0)


@register
class Leiji(Skill):
    """雷击: 出牌阶段限一次，你可将一张黑色牌当雷【杀】使用。若本回合已发动【理想】，此杀不计入使用次数。"""

    id = "leiji"
    limit = "play"
    """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the user's
    report of 盖欧卡's 根源 of the same shape)."""
    opens = True
    offensive = True
    ai_feature = "kill"

    def ready(self, g, player_id: str) -> bool:
        # how often it was used is the engine's bookkeeping (``may_use``), not this answer's
        return bool([item for item in g.hand(player_id) if g.color(item) == "black"])

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return g.seats(others_of=player_id)

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        blacks = [item for item in g.hand(player_id) if g.color(item) == "black"]
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "将一张黑色牌当雷【杀】使用。", blacks, category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此【杀】的目标。", self.targets(g, player_id),
                       pick="enemy", holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats or not g.alive(seats[0]):
            return
        counted = not g.flag(player_id, FIRED)
        yield from g.use_as(player_id, "sha", card[0], (seats[0],), skill=self, nature="thunder", counted=counted)


@register
class Xinian(Skill):
    """信念 (传说技): 每轮限一次，其他合众角色准备阶段，其可选择【理想】中的一项作为本回合任务。若其于回合
    结束时完成任务，你与其各摸一张牌。

    理想's two items are acts that would spend a 梦 (a blow, a card used); the seat has no 梦 of its own, so the
    task is the act alone (``docs/CHANGELOG.md``).  The seat's doing of it is heard where the whole table hears
    it: the damage on ``regional_damage``, the use on ``card_committed``."""

    id = "xinian"
    kind = "legendary"
    limit = "round"

    def on_turn_started(self, g, ev) -> AnyGenerator:
        # the seat's preparation phase is heard as its turn begins -- a breath before it (the engine's preparation
        # timing reaches the seat's own skills only, so the hearing one is this; 时光's second preparation is not
        # a second ask)
        holder = _holder(g, "xinian")
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.player
        if seat == holder or not g.alive(seat) or not _same_region(g, seat, holder):
            return
        answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="task"), self.name,
                                      "可选择一项作为本回合任务。",
                                      (("task_damage", "任务①：本回合造成伤害", "task"),
                                       ("task_use", "任务②：本回合使用一张牌", "task")),
                                      pick="first", optional=True, word="不接受", want=True)
        if answer not in ("task_damage", "task_use"):
            return
        g.count_use(holder, self.id, "round")
        g.set_flag(seat, TASK, answer)
        g.say(self, seat, "接受任务：本回合" + ("造成伤害" if answer == "task_damage" else "使用一张牌"))

    def on_regional_damage(self, g, ev) -> None:
        if not ev.source or g.flag(ev.source, TASK) != "task_damage" or g.flag(ev.source, DONE):
            return
        g.set_flag(ev.source, DONE, True)
        g.say(self, ev.source, "完成了任务：造成伤害")

    def on_card_committed(self, g, ev) -> None:
        if getattr(ev, "how", "") != "use" or g.flag(ev.player, TASK) != "task_use" or g.flag(ev.player, DONE):
            return
        g.set_flag(ev.player, DONE, True)
        g.say(self, ev.player, "完成了任务：使用一张牌")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        seat = ev.player
        task = g.flag(seat, TASK)
        if task is None:
            return
        holder = _holder(g, "xinian")
        done = bool(g.flag(seat, DONE))
        g.set_flag(seat, TASK, None)
        g.set_flag(seat, DONE, None)
        if holder is None or not done or not g.alive(holder) or not g.alive(seat):
            return
        g.say(self, holder, f"{g.name(seat)}于回合结束完成了任务，各摸一张牌")
        yield from g.draw(holder, 1, self.name)
        yield from g.draw(seat, 1, self.name)

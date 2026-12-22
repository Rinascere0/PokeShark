"""艾路雷朵 (gallade): 不屈, the limited end phase that buys an extra turn; 正义, which takes a trick's place."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

SOLO_TRICKS = ("indulgence", "duel", "dismantle", "steal")
"""The delayed and damage tricks that name one target (正义): the AoE tricks name everyone and 借刀杀人 two seats."""


@register
class Bufqu(Skill):
    """不屈: 限定技，结束阶段，若本回合满足任一条件，可执行对应效果：①未摸牌，摸两张牌；②未使用牌，
    可对一名其他角色造成1点伤害。乘势：当前回合结束后，可执行一个额外回合。

    The conditions read the turn's counts (the draw phase's and the cards' own bookkeeping); 乘势 is the
    convention's extra turn where either branch ran."""

    id = "buqu"
    kind = "limited"

    def on_cards_obtained(self, g, ev) -> None:
        if getattr(ev, "how", None) == "draw":
            g.count_use(ev.who, "buqu:drew", "turn")     # 不屈's ①: what the turn drew (its own draws only)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who) or g.spent(ev.who, self.id):
            return
        drew = g.times_used(ev.who, "buqu:drew", "turn")
        used = g.used_any_card(ev.who)
        branches = []
        if not drew:
            branches.append(("draw", "摸两张牌", "branch", "本回合未摸牌：摸两张牌"))
        if not used:
            branches.append(("hurt", "对一名其他角色造成1点伤害", "branch", "本回合未使用牌：对一名其他角色造成1点伤害"))
        if not branches:
            return
        # a button says what the option does and never the draft's ① (2026-12-20, the user's word); the condition it
        # answers is the tip of the button
        said = "本回合" + "、".join(tip for _, _, _, tip in branches) + "；可以执行对应效果。"
        targets = tuple(seat for seat in g.seats(others_of=ev.who) if g.alive(seat))
        struck = ()
        if len(branches) == 2:
            # which of the two, and (on the way of the blow) whom: one 段 for the person (2026-12-22, the user's
            # rule: 遵从技能的顺序逻辑) -- the choice (a button on the line), the seat, 确定 -- and 取消 before that
            # and the one use of the skill is kept.  A computer seat is asked the choice (its way to choose nothing
            # among its options) and then whom, as it always was: the seat's place is not on the way of the draw.
            try:
                taken, struck = yield from g.ask_segment(
                    self, ev.who,
                    Slot.one(f"{self.id}:what", self.name, said,
                             tuple((key, word, kind, tip) for key, word, kind, tip in branches), pick=branches[0][0],
                             out=("pass", "不发动", "pass"), asked={"optional": True, "want": True}),
                    Slot.seats(f"{self.id}:target", self.name, "对一名其他角色造成1点伤害。",
                               lambda before, named: targets if before and before[0] and before[0][0] == "hurt" else None,
                               pick="enemy"),
                )
            except Declined:
                return                                  # the person's 取消: the one use of the skill is kept
            taken = taken[0] if taken else None
            if not taken:
                return                                  # the computer's 不发动: the one use of the skill is kept
        elif branches[0][0] == "hurt":
            # one thing to do and a seat to name: the seat is the question
            if not targets:
                return
            taken = "hurt"
            struck = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name, said, targets,
                                            least=1, most=1, pick="enemy", optional=True, want=True)
            if not struck:
                return                                  # 不发动: the one use of the skill is kept
        else:
            # one thing to do and nothing left to choose: yes or no, and yes goes straight to it
            if not (yield from g.ask_yes(self, ev.who, said)):
                return
            taken = "draw"
        g.awaken(ev.who, self)
        if taken == "draw":
            yield from g.draw(ev.who, 2, self.name)
        else:
            if targets and not struck:
                struck = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                                "对一名其他角色造成1点伤害。", targets, least=1, most=1, pick="enemy")
            if struck:
                yield from g.damage(ev.who, struck[0], 1, skill=self)
        if g.alive(ev.who) and not g.finished:
            g.extra_turn(ev.who)
            g.say(self, ev.who, "乘势：当前回合结束后，执行一个额外回合")


@register
class Zhengyi(Skill):
    """正义: 每轮限两次，同一回合限一次。其他角色成为延时或伤害锦囊的唯一目标时，若你可成为其目标，
    可摸一张牌并代替之。此牌使用结算后，可视为对使用者使用无距离限制且不计次数的【杀】。"""

    id = "zhengyi"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.source is None or ev.source == ev.who or ev.target == ev.who or ev.kind not in SOLO_TRICKS
                or g.times_used(ev.who, f"{self.id}:round", "round") >= 2
                or g.times_used(ev.who, f"{self.id}:turn", "turn")
                or not g.alive(ev.who) or g.finished):
            return
        if ev.target not in g.card_targets(ev.who, ev.kind):
            return                                   # gallade could not be its target
        if not (yield from g.ask_yes(self, ev.who, "可摸一张牌，代替其成为此牌的目标。")):
            return
        g.count_use(ev.who, f"{self.id}:round", "round")
        g.count_use(ev.who, f"{self.id}:turn", "turn")
        yield from g.draw(ev.who, 1, self.name)
        g.set_flag(ev.who, "zhengyi_user", ev.source, until="resolution")
        g.set_flag(ev.who, "zhengyi_kind", ev.kind, until="resolution")
        g.say(self, ev.who, f"正义：代替{g.name(ev.target)}成为此牌的目标")
        ev.target = ev.who

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != g.flag(ev.who, "zhengyi_user") or ev.kind != g.flag(ev.who, "zhengyi_kind") or g.finished:
            return
        g.set_flag(ev.who, "zhengyi_user", None)
        g.set_flag(ev.who, "zhengyi_kind", None)
        if not g.alive(ev.who) or not g.alive(ev.player):
            return
        if not (yield from g.ask_yes(self, ev.who, f"可视为对{g.name(ev.player)}使用无距离限制且不计次数的【杀】。")):
            return
        yield from g.use_as(ev.who, "sha", (), (ev.player,), skill=self, counted=False)

"""纸御剑 (kartana): 纸御, which feeds on the 杀 and thickens the rest; 剑刃, the paid kill whose targets answer."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Paper(Skill):
    """纸御: 锁定技，受到普通【杀】造成的伤害后，摸一张牌；将受到其他伤害时，伤害+1。

    A 普通【杀】 is a damage of the kind the 杀 deals (``kind`` is ``sha``); every other damage -- skills,
    the tricks, the delayed ones -- comes one heavier."""

    id = "paper"
    kind = "locked"

    def on_damaged(self, g, ev) -> AnyGenerator:
        # the timing is fired at the target alone (only=), so ev.who is the one hurt; the rescue has settled
        if ev.kind == "sha" and g.alive(ev.who) and not g.finished:
            yield from g.draw(ev.who, 1, self.name)

    def mod_damage_amount(self, g, ev) -> int:
        if ev.target != ev.who or ev.kind == "sha":
            return ev.value
        g.say(self, ev.who, "纸御：此伤害+1")
        return ev.value + 1


BACKWATER = "背水（每回合限一次）：此杀结算后，其存活目标可依次视为对你使用无距离限制且不计次数的【杀】。"
"""What 背水 will cost, as the draft words it: the tip of the button named 背水."""


@register
class Jianren(Skill):
    """剑刃: 出牌阶段每回合限两次，声明使用【杀】时，可弃置一张其他牌并选择一项或两项：①对其中一名
    目标伤害+1；②此杀不计次数（次数用尽亦可）。背水（每回合限一次）：此杀结算后，其存活目标可依次
    视为对你使用无距离限制且不计次数的普通【杀】。

    The skill hears the 杀 at ``card_committed``, before the engine counts it: ② leaves the flag the count
    reads.  The card thrown away is the question (2026-12-20, the user's word: 先问是否发动、再问弃哪张 is
    one confirmation too many): it is chosen and confirmed once, and 取消 leaves the skill alone, as the 贯石斧
    asks -- nothing is asked before it.  What is chosen then is one of three buttons, each answering as it is
    clicked: ①, ② or **背水** -- the two together, whose price comes with them and is asked of nobody (the draft's
    背水: 支付所列代价，改为依次执行两个选项; until 2026-12-20 ①和② was an answer of its own and 背水 a question
    after it).  背水 is among the buttons only while the turn's one is not spent, and then both can no longer be
    chosen: choosing the two *is* 背水.  A button says what it does and never the draft's ① (the user's word of the
    same day); the word 背水 says at length what it will cost in its tip.  The backwater runs at the 杀's
    ``card_resolved``, its surviving targets asked in seat order."""

    id = "jianren"
    offensive = True

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or not is_kill_kind(ev.kind) or ev.how != "use" or not ev.targets
                or g.times_used(ev.who, "jianren:uses", "turn") >= 2 or not g.alive(ev.who) or g.finished
                or not g.areas(ev.who)):
            return
        if g.opens_for(ev.who):
            # the person: the price, the branch and (on two of the branches) the target are one 段, and the card
            # is thrown away at its 确定 -- 取消 leaves the skill alone.  A computer seat is asked as it was
            # before there were 段: the card thrown away stands between the two questions, and that order is
            # what the recorded games hold.
            choices = [("boost", "此杀对其中一名目标伤害+1", "branch"),
                       ("uncounted", "此杀不计次数（次数用尽亦可）", "branch")]
            backwater = not g.times_used(ev.who, "jianren:beishui", "turn") and g.alive(ev.who)
            if backwater:
                choices.append(("both", "背水", "branch", "两项都执行。" + BACKWATER))
            try:
                lost, taken, seat = yield from g.ask_segment(
                    self, ev.who,
                    Slot.cards(g.prompt_of(self, ev.who, step="cost"), self.name,
                               "弃置一张其他牌，然后选择一项：此杀对其中一名目标伤害+1，或此杀不计次数（次数用尽亦可）。",
                               g.areas(ev.who), most=1, category="discard", pick="least",
                               asked={"optional": True, "word": "不发动", "want": True}),
                    Slot.one(g.prompt_of(self, ev.who, step="what"), self.name,
                             "选择一项。" + ("背水则两项都执行。" if backwater else ""), tuple(choices),
                             pick="boost"),
                    Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name, "伤害+1的目标。",
                               lambda before, named: ev.targets
                               if len(before) > 1 and before[1][0] in ("boost", "both") else None,
                               pick="enemy"))
            except Declined:
                return
            if not lost:
                return
            g.count_use(ev.who, "jianren:uses", "turn")
            yield from g.discard_of(ev.who, lost, self)
            if taken and taken[0] in ("boost", "both") and seat:
                g.set_flag(ev.who, "jianren_boost", seat[0], until="resolution")
                g.say(self, ev.who, f"剑刃：此杀对{g.name(seat[0])}伤害+1")
            if taken and taken[0] in ("uncounted", "both"):
                g.spare_kill(ev.who)
                g.say(self, ev.who, "剑刃：此杀不计次数")
            if taken and taken[0] == "both" and backwater and g.alive(ev.who):
                # 背水 was chosen among the buttons: its price is paid with no question (2026-12-20, the user's word)
                g.count_use(ev.who, "jianren:beishui", "turn")
                g.set_flag(ev.who, "jianren_back", True, until="resolution")
                g.say(self, ev.who, "背水：此杀结算后，其存活目标可依次视为对其使用【杀】")
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                      "弃置一张其他牌，然后选择一项：此杀对其中一名目标伤害+1，或此杀不计次数（次数用尽亦可）。",
                                      g.areas(ev.who), most=1, category="discard", pick="least", optional=True, word="不发动",
                                      want=True)
        if not lost:
            return
        g.count_use(ev.who, "jianren:uses", "turn")
        yield from g.discard_of(ev.who, lost, self)
        choices = [("boost", "此杀对其中一名目标伤害+1", "branch"),
                   ("uncounted", "此杀不计次数（次数用尽亦可）", "branch")]
        backwater = not g.times_used(ev.who, "jianren:beishui", "turn") and g.alive(ev.who)
        if backwater:
            choices.append(("both", "背水", "branch", "两项都执行。" + BACKWATER))
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="what"), self.name,
                                     "选择一项。" + ("背水则两项都执行。" if backwater else ""), tuple(choices), pick="boost")
        if taken in ("boost", "both"):
            seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                          "伤害+1的目标。", ev.targets, least=1, most=1, pick="enemy")
            if seat:
                g.set_flag(ev.who, "jianren_boost", seat[0], until="resolution")
                g.say(self, ev.who, f"剑刃：此杀对{g.name(seat[0])}伤害+1")
        if taken in ("uncounted", "both"):
            g.spare_kill(ev.who)
            g.say(self, ev.who, "剑刃：此杀不计次数")
        if taken != "both" or not backwater or not g.alive(ev.who):
            return
        # 背水 was chosen among the buttons: its price is paid with no question (2026-12-20, the user's word)
        g.count_use(ev.who, "jianren:beishui", "turn")
        g.set_flag(ev.who, "jianren_back", True, until="resolution")
        g.say(self, ev.who, "背水：此杀结算后，其存活目标可依次视为对其使用【杀】")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or g.flag(ev.who, "jianren_boost") != ev.target:
            return ev.value
        return ev.value + 1

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not is_kill_kind(ev.kind) or not g.flag(ev.who, "jianren_back") or g.finished:
            return
        g.set_flag(ev.who, "jianren_back", None)
        g.set_flag(ev.who, "jianren_boost", None)
        for seat in ev.targets:
            if not g.alive(seat) or not g.alive(ev.who) or g.finished:
                continue
            if not (yield from g.ask_yes(self, seat, f"可视为对{g.name(ev.who)}使用无距离限制且不计次数的【杀】。",
                                         as_other=True)):
                continue
            yield from g.use_as(seat, "sha", (), (ev.who,), skill=self, counted=False)

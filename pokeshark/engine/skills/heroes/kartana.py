"""纸御剑 (kartana): 纸御, which feeds on the 杀 and thickens the rest; 剑刃, the paid kill whose targets answer."""

from __future__ import annotations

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


@register
class Jianren(Skill):
    """剑刃: 出牌阶段每回合限两次，声明使用【杀】时，可弃置一张其他牌并选择一项或两项：①对其中一名
    目标伤害+1；②此杀不计次数（次数用尽亦可）。背水（每回合限一次）：此杀结算后，其存活目标可依次
    视为对你使用无距离限制且不计次数的普通【杀】。

    The skill hears the 杀 at ``card_committed``, before the engine counts it: ② leaves the flag the count
    reads.  The two branches are one ask of three answers -- ①, ②, or both (2026-12-17, the user's word:
    the two may be chosen together, and the 背水 stays its own question after them).  The 背水 is reached only
    where both branches were declared (2026-12-18, the user's word: 应该两项都选才会触发); it runs at the
    杀's ``card_resolved``, its surviving targets asked in seat order."""

    id = "jianren"
    offensive = True

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or ev.kind != "sha" or ev.how != "use" or not ev.targets
                or g.times_used(ev.who, "jianren:uses", "turn") >= 2 or not g.alive(ev.who) or g.finished
                or not g.areas(ev.who)):
            return
        if not (yield from g.ask_yes(self, ev.who, "可弃置一张其他牌：①对其中一名目标伤害+1；②此杀不计次数（次数用尽亦可）。")):
            return
        g.count_use(ev.who, "jianren:uses", "turn")
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                      "弃置一张其他牌。", g.areas(ev.who), category="discard", pick="least")
        yield from g.discard_of(ev.who, lost, self)
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="what"), self.name, "选择一项或两项。",
                                     (("boost", "①对其中一名目标伤害+1", "branch"),
                                      ("uncounted", "②此杀不计次数（次数用尽亦可）", "branch"),
                                      ("both", "①和②", "branch")),
                                     pick="boost")
        if taken in ("boost", "both"):
            seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                          "伤害+1的目标。", ev.targets, least=1, most=1, pick="enemy")
            if seat:
                g.set_flag(ev.who, "jianren_boost", seat[0], until="resolution")
                g.say(self, ev.who, f"剑刃：此杀对{g.name(seat[0])}伤害+1")
        if taken in ("uncounted", "both"):
            g.spare_kill(ev.who)
            g.say(self, ev.who, "剑刃：此杀不计次数")
        # 背水 only where BOTH branches were declared (2026-12-18, the user's word: 应该两项都选才会触发 -- one
        # item alone, ① or ②, never reaches it; until today the question came after any declaration)
        if taken != "both" or g.times_used(ev.who, "jianren:beishui", "turn") or not g.alive(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "背水（每回合限一次）：此杀结算后，其存活目标可依次视为对你使用无距离限制且不计次数的【杀】。")):
            return
        g.count_use(ev.who, "jianren:beishui", "turn")
        g.set_flag(ev.who, "jianren_back", True, until="resolution")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or g.flag(ev.who, "jianren_boost") != ev.target:
            return ev.value
        return ev.value + 1

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or ev.kind != "sha" or not g.flag(ev.who, "jianren_back") or g.finished:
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

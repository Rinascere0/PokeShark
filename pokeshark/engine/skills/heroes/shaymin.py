"""雪米 (shaymin): 辉光, the judged gift or blow; 感恩, the mission that deepens it."""

from __future__ import annotations

from pokeshark.engine.segments import Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register

RED = ("hearts", "diamonds")
"""The red suits (a judgement of theirs feeds 滋养's gain)."""


@register
class Huiguang(Skill):
    """辉光: 出牌阶段限一次，你可选择一项并判定，然后指定一名角色执行对应效果：
    滋养：其摸一张牌，若为红色，其获得判定牌。
    绽放：若为黑色，视为你对其使用一张【杀】。

    The choice, the judgement and the seat are asked in that order (the draft names the seat last), so the
    skill names no seat when started.  感恩's settlement lays a flag (``ganen_sha`` / ``ganen_heal``) that adds
    the mission's appendage to the branch taken; the flags hold for the rest of the game."""

    id = "huiguang"
    offensive = True
    limit = "play"

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if g.finished or not g.alive(player_id):
            return
        taken = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="what"), self.name, "选择一项。",
                                     (("ziyang", "滋养", "branch"), ("zhankai", "绽放", "branch")), pick="ziyang")
        card = yield from g.judge(player_id, self.name)
        if card is None or g.finished:
            return
        targets = tuple(seat for seat in g.seats(others_of=player_id) if g.alive(seat))
        if not targets:
            return
        seat = yield from self._one_target(g, player_id, taken, targets)
        if not seat:
            return
        who = seat[0]
        suit = g.card_suit(card)
        if taken == "ziyang":
            yield from g.draw(who, 1, self.name)
            g.count_use(player_id, "huiguang:cards", "game")
            if suit in RED:
                g.say(self, player_id, f"辉光：判定为红色，{g.name(who)}获得判定牌")
                yield from g.obtain(who, (card,))
                g.count_use(player_id, "huiguang:cards", "game")
            if g.flag(player_id, "ganen_heal") and suit == "hearts" and g.alive(who):
                g.say(self, player_id, f"辉光：判定为红桃，{g.name(who)}回复1点体力")
                yield from g.heal(who, 1)
            return
        blows = 0
        if suit not in RED:
            blows = 1
        if g.flag(player_id, "ganen_sha") and suit in RED:
            blows = 2
        if not blows:
            return
        g.say(self, player_id, f"辉光：视为对{g.name(who)}使用{blows}张【杀】")
        for _ in range(blows):
            if g.finished or not g.alive(who):
                break
            stood = g.hp_of(who)
            yield from g.use_as(player_id, "sha", (), (who,), skill=self)
            dealt = min(stood - g.hp_of(who), stood)
            for _ in range(dealt):
                g.count_use(player_id, "huiguang:damage", "game")


    def _one_target(self, g, player_id: str, taken: str, targets: tuple[str, ...]) -> AnyGenerator:
        """Whom the judged card's branch works on, as one 段 of its own (2026-12-22, the user's rule: the choice
        after the judge is the 段 the 分水岭 leaves, asked 点名牌 → 确定; the branch and the judge have happened,
        so the 段 has no 取消).  A computer seat is asked the seat as it always was."""
        (seat,) = yield from g.ask_segment(
            self, player_id,
            Slot.seats(g.prompt_of(self, player_id, step="target"), self.name,
                       "指定一名角色执行对应效果。", targets, least=1, most=1,
                       pick="ally" if taken == "ziyang" else "enemy"),
            cancel=False,
        )
        return seat


@register
class Ganen(Skill):
    """感恩: 使命技。
    成功：准备阶段，若你已通过【辉光】造成至少2点伤害，你须减1点体力上限并获得【天恩】，
    为「绽放」追加：若为红色，视为你对其使用两张【杀】。
    失败：准备阶段，若你已通过【辉光】令角色累计获得至少五张牌，为「滋养」追加：若为红桃，其回复1点体力。

    The mission is checked at the hero's preparation: success first, the failure branch only where the success
    condition does not hold.  It settles once (the engine's awaken bookkeeping); the flag laid here adds the
    appendage to the branch 辉光 takes for the rest of the game.  The damage dealt by 辉光's deemed blows is
    counted in the skill itself -- a skill does not hear what it does -- by comparing the target's vigour."""

    id = "ganen"
    kind = "mission"

    def on_preparation(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id) or g.finished or not g.alive(ev.who):
            return
        if g.times_used(ev.who, "huiguang:damage", "game") >= 2:
            g.awaken(ev.who, self)
            g.say(self, ev.who, "感恩：使命成功，减1点体力上限，获得【天恩】")
            g.reduce_max_hp(ev.who, 1)
            g.gain(ev.who, "tianen")
            g.set_flag(ev.who, "ganen_sha", True)
        elif g.times_used(ev.who, "huiguang:cards", "game") >= 5:
            g.awaken(ev.who, self)
            g.say(self, ev.who, "感恩：使命失败，为滋养追加：若为红桃，其回复1点体力")
            g.set_flag(ev.who, "ganen_heal", True)

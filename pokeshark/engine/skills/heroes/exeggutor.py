"""椰蛋树 (exeggutor): 炸蛋, the charged deemed strike; 收获, which feeds the charge from every blow."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Zhadan(Skill):
    """炸蛋: 蓄力技（3/3），出牌阶段限一次，你可消耗1点蓄力，视为使用一张无距离限制的【杀】或【决斗】。
    当你的蓄力点降至0时，你回复1点体力；升至3时，你摸一张牌。

    The charges are given at game_started (加速's convention); the deemed use counts toward the limits of
    its kind (the draft says no 不计次数).  The thresholds are checked where the charge moves: the heal at
    the spend of 炸蛋, the draw at the gain of 收获."""

    id = "zhadan"
    offensive = True
    limit = "play"

    def on_game_started(self, g, ev) -> None:
        g.add_charges(ev.who, self.id, 3, cap=3)

    def ready(self, g, player_id: str) -> bool:
        return (g.charges(player_id, self.id) >= 1 and g.alive(player_id)
                and any(seat for seat in g.seats(others_of=player_id) if g.alive(seat)))

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if g.alive(seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        # the framework has counted the use already (run_skill counts before use): only what it takes is checked here
        if g.charges(player_id, self.id) < 1 or target_id is None or not g.alive(target_id):
            return
        if not g.spend_charges(player_id, self.id, 1):
            return
        kind = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="card"), self.name,
                                    "视为使用哪一张？", (("sha", "【杀】", "branch"), ("duel", "【决斗】", "branch")), pick="sha")
        g.say(self, player_id, f"炸蛋：视为使用无距离限制的【{CARD_NAME[kind]}】对{g.name(target_id)}")
        yield from g.use_as(player_id, kind, (), (target_id,), skill=self)
        if g.charges(player_id, self.id) == 0 and g.alive(player_id) and not g.finished:
            g.say(self, player_id, "炸蛋：蓄力降至0，回复1点体力")
            yield from g.heal(player_id, 1)


@register
class Shouhuo(Skill):
    """收获: 锁定技，每回合各限一次，当你造成或受到伤害后，若蓄力未满且有手牌，你须弃置一张手牌，
    然后获得1点蓄力。"""

    id = "shouhuo"
    kind = "locked"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or g.finished or g.times_used(ev.who, "shouhuo:deal", "turn"):
            return
        yield from self._feed(g, ev.who, "shouhuo:deal")

    def on_damaged(self, g, ev) -> AnyGenerator:
        if g.finished or g.times_used(ev.who, "shouhuo:take", "turn"):
            return
        yield from self._feed(g, ev.who, "shouhuo:take")

    def _feed(self, g, who, mark) -> AnyGenerator:
        if not g.alive(who) or g.charges(who, "zhadan") >= 3 or not g.hand(who):
            return
        g.count_use(who, mark, "turn")
        lost = yield from g.ask_cards(who, g.prompt_of(self, who, step="cost"), self.name,
                                      "弃置一张手牌，获得1点蓄力。", g.hand(who), category="discard", pick="least")
        yield from g.discard_of(who, lost, self)
        g.add_charges(who, "zhadan", 1, cap=3)
        g.say(self, who, f"收获：获得1点蓄力（{g.charges(who, 'zhadan')}/3）")
        if g.charges(who, "zhadan") == 3 and g.alive(who) and not g.finished:
            g.say(self, who, "炸蛋：蓄力升至3，摸一张牌")
            yield from g.draw(who, 1, self.name)


CARD_NAME = {"sha": "杀", "duel": "决斗"}
